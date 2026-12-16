// T04: fn_execucao_programacao e views do painel. Dados só fictícios.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { novoBanco, comoPapel } from './banco.mjs';

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const fn = (db, ref) => comoPapel(db, 'anon', 'select * from public.fn_execucao_programacao($1::timestamptz) order by id', [ref]);
const ins = (db, d, eq, obra, extra = '') =>
  db.exec(`insert into public.programacao (data, equipe, obra, colunas ${extra ? ', removida_em' : ''}) values ('${d}', '${eq}', '${obra}', '{}' ${extra ? ', ' + extra : ''})`);

test('(a) R3: Aguardando até 07:59, Não executada às 08:00 do dia seguinte', async () => {
  const db = await novoBanco();
  await ins(db, '2026-12-10', 'EQ 01', 'A1');
  let r = await fn(db, '2026-12-11 07:59:00-03');
  assert.equal(r.ok, true, r.erro?.message);
  assert.equal(r.linhas[0].status, 'Aguardando');
  r = await fn(db, '2026-12-11 08:00:00-03');
  assert.equal(r.linhas[0].status, 'Não executada');
  assert.equal(r.linhas[0].motivo_id, null);
  assert.equal(r.linhas[0].origem, 'automático');
  assert.equal(r.linhas[0].observacao, '');
});

test('(b) data futura é Aguardando', async () => {
  const db = await novoBanco();
  await ins(db, '2026-12-20', 'EQ 01', 'F1');
  const r = await fn(db, '2026-12-14 12:00:00-03');
  assert.equal(r.linhas[0].status, 'Aguardando');
});

test('(c) R8 vigência de fiscal e P9', async () => {
  const db = await novoBanco();
  await db.exec(`insert into public.fiscais (nome) values ('Fiscal A'), ('Fiscal B')`);
  await db.exec(`insert into public.equipe_fiscal (equipe, fiscal_id, inicio, fim) values
    ('EQ 05', 1, '2026-06-02', '2026-11-29'), ('EQ 05', 2, '2026-11-30', null),
    ('EQ 01', 1, '2026-06-02', null)`);
  await ins(db, '2026-11-29', 'EQ 05', 'C1');
  await ins(db, '2026-11-30', 'EQ 05', 'C2');
  await ins(db, '2026-12-01', 'EQ 03', 'C3'); // sem vigência
  await ins(db, '2026-06-01', 'EQ 01', 'C4'); // antes da vigência (P9)
  const r = await fn(db, '2026-12-14 12:00:00-03');
  const por = Object.fromEntries(r.linhas.map((l) => [l.obra, l.fiscal_id]));
  assert.deepEqual(por, { C1: 1, C2: 2, C3: null, C4: null });
});

test('(d) D9 e R1: posterior ignora removidas; removidas não aparecem', async () => {
  const db = await novoBanco();
  await ins(db, '2026-12-01', 'EQ 01', 'D1');
  await ins(db, '2026-12-03', 'EQ 02', 'D1');
  await ins(db, '2026-12-02', 'EQ 03', 'D2');
  await ins(db, '2026-12-05', 'EQ 03', 'D2', 'now()'); // removida
  let r = await fn(db, '2026-12-14 12:00:00-03');
  const k = (o, d) => r.linhas.find((l) => l.obra === o && l.data.toISOString?.().slice(0, 10) === d || (l.obra === o && String(l.data).startsWith(d)));
  assert.equal(r.linhas.length, 3);
  assert.equal(k('D1', '2026-12-01').tem_programacao_posterior, true);
  assert.equal(k('D1', '2026-12-03').tem_programacao_posterior, false);
  assert.equal(k('D2', '2026-12-02').tem_programacao_posterior, false);
});

test('(e) v_painel_meta', async () => {
  const db = await novoBanco();
  let r = await comoPapel(db, 'anon', 'select * from public.v_painel_meta');
  assert.equal(r.ok, true, r.erro?.message);
  assert.equal(r.linhas.length, 1);
  assert.equal(r.linhas[0].ultima_atualizacao, null);
  assert.equal(r.linhas[0].ultima_sincronizacao, null);
  assert.deepEqual(r.linhas[0].ultima_sincronizacao_erros, []);
  assert.match(r.linhas[0].agora, /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d-03:00$/);

  await db.exec(`insert into public.sincronizacoes (origem, status, inicio, fim, total_linhas)
    values ('apps-script', 'ok', '2026-12-14 10:00:00-03', '2026-12-14 10:01:00-03', 5),
           ('apps-script', 'erro', '2026-12-14 13:00:00-03', '2026-12-14 13:00:05-03', 5),
           ('teste', 'ok', '2026-12-14 14:00:00-03', '2026-12-14 14:01:00-03', 5),
           ('teste', 'erro', '2026-12-14 15:00:00-03', '2026-12-14 15:00:05-03', 1)`);
  await db.exec(`insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem) values
    (2, 'aviso', 'LINHA_DUPLICADA', 3, 'dup'), (2, 'erro', 'X', 9, 'e9'), (2, 'erro', 'Y', 4, 'e4'),
    (1, 'erro', 'Z', 1, 'outra sincronização'), (4, 'erro', 'CABECALHO_DIFERENTE', null, 'teste do aviso')`);
  r = await comoPapel(db, 'anon', 'select * from public.v_painel_meta');
  assert.equal(r.ok, true, r.erro?.message);
  const m = r.linhas[0];
  // As de origem 'teste' (14:00 ok e 15:00 erro) são ignoradas: não são a última atualização nem a última sincronização.
  assert.equal(m.ultima_atualizacao, '2026-12-14T10:01:00-03:00');
  assert.equal(m.ultima_sincronizacao.origem, 'apps-script');
  assert.equal(m.ultima_sincronizacao.status, 'erro');
  assert.equal(m.ultima_sincronizacao.id, 2);
  assert.equal(m.ultima_sincronizacao.inicio, '2026-12-14T13:00:00-03:00');
  assert.deepEqual(m.ultima_sincronizacao_erros.map((e) => e.codigo), ['Y', 'X', 'LINHA_DUPLICADA']);
  assert.ok(m.agora.endsWith('-03:00'));

  // Só sincronizações de teste: nada de última atualização nem de última sincronização.
  await db.exec(`delete from public.sincronizacao_erros where sincronizacao_id in (1, 2);
                 delete from public.sincronizacoes where id in (1, 2)`);
  r = await comoPapel(db, 'anon', 'select * from public.v_painel_meta');
  assert.equal(r.linhas[0].ultima_atualizacao, null);
  assert.equal(r.linhas[0].ultima_sincronizacao, null);
  assert.deepEqual(r.linhas[0].ultima_sincronizacao_erros, []);
});

test('v_painel_equipes e acesso anon às views', async () => {
  const db = await novoBanco();
  await db.exec(`insert into public.fiscais (nome) values ('Fiscal A')`);
  await db.exec(`insert into public.equipe_fiscal (equipe, fiscal_id, inicio) values ('EQ 01', 1, '2026-06-02')`);
  await ins(db, '2026-12-10', 'EQ 02', 'E1');
  await ins(db, '2026-12-10', 'EQ 03', 'E2', 'now()'); // só removida: fora
  const r = await comoPapel(db, 'anon', 'select * from public.v_painel_equipes order by prefixo');
  assert.equal(r.ok, true, r.erro?.message);
  assert.deepEqual(r.linhas.map((l) => l.prefixo), ['EQ 01', 'EQ 02']);
  assert.deepEqual(r.linhas[0], { prefixo: 'EQ 01', polo: 'CENTRO', ativa: true });
  const v = await comoPapel(db, 'anon', 'select count(*)::int n from public.v_execucao_programacao');
  assert.equal(v.ok, true, v.erro?.message);
  assert.equal(v.linhas[0].n, 1);
  // sem escrita nas views
  const w = await comoPapel(db, 'anon', `delete from public.v_painel_equipes`);
  assert.equal(w.erro?.code, '42501');
});

test('(f) contrato fictício da F1: fiscal, posterior e status automático', async () => {
  const src = readFileSync(join(raiz, 'web', 'ficticio', 'dados_ficticios.js'), 'utf8');
  const D = JSON.parse(src.slice(src.indexOf('=') + 1).trim().replace(/;\s*$/, ''));
  const db = await novoBanco();
  for (const e of D.equipes) {
    await db.query(`insert into public.equipes (equipe, regional, cadastrada) values ($1,$2,$3) on conflict (equipe) do nothing`, [e.prefixo, e.polo, e.ativa]);
  }
  const idPorF = {};
  for (const f of D.fiscais) {
    const r = await db.query('insert into public.fiscais (nome) values ($1) returning id', [f.nome]);
    idPorF[f.id] = r.rows[0].id;
  }
  const fPorId = Object.fromEntries(Object.entries(idPorF).map(([k, v]) => [v, k]));
  for (const v of D.vigencias) {
    await db.query('insert into public.equipe_fiscal (equipe, fiscal_id, inicio, fim) values ($1,$2,$3,$4)', [v.equipe, idPorF[v.fiscal], v.inicio, v.fim]);
  }
  const idPorChave = {};
  for (const p of D.programacao) {
    const r = await db.query(
      'insert into public.programacao (data, equipe, obra, colunas) values ($1,$2,$3,$4::jsonb) returning id',
      [p.data, p.equipe, p.obra, JSON.stringify(p.prog)]);
    idPorChave[`${p.data}|${p.equipe}|${p.obra}`] = r.rows[0].id;
  }
  const r = await comoPapel(db, 'anon', `select * from public.fn_execucao_programacao('${D.meta.referencia}'::timestamptz)`);
  assert.equal(r.ok, true, r.erro?.message);
  assert.equal(r.linhas.length, D.programacao.length);
  const porId = new Map(r.linhas.map((l) => [Number(l.id), l]));
  let divFiscal = 0, divPost = 0, divStatus = 0, auto = 0;
  for (const p of D.programacao) {
    const l = porId.get(Number(idPorChave[`${p.data}|${p.equipe}|${p.obra}`]));
    assert.ok(l, `linha ausente ${p.id}`);
    if ((l.fiscal_id == null ? null : fPorId[l.fiscal_id]) !== p.fiscal) divFiscal++;
    if (l.tem_programacao_posterior !== p.tem_programacao_posterior) divPost++;
    if (p.origem === 'automático') {
      auto++;
      if (l.status !== p.status) divStatus++;
    }
  }
  console.log(`# (f) linhas=${D.programacao.length} automaticas=${auto} divFiscal=${divFiscal} divPosterior=${divPost} divStatus=${divStatus}`);
  assert.ok(auto > 0);
  assert.equal(divFiscal, 0);
  assert.equal(divPost, 0);
  assert.equal(divStatus, 0);
});
