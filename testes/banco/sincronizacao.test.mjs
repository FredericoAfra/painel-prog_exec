// T03 — funções da sincronização da programação (supabase/migrations/20261215120100_f2_sincronizacao.sql).
// Chamadas como service_role (papel da função serverless); equipes 'EQ 01'..'EQ 06' do stub; dados só fictícios.
import test from 'node:test';
import assert from 'node:assert/strict';
import { novoBanco, comoPapel } from './banco.mjs';

const db = await novoBanco();

// Cabeçalho como no template (linha 2): 'DESCRIÇÃO ' e 'LOCALIDADE ' com espaço no fim.
const CABECALHO = ['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP', 'DESCRIÇÃO ', 'LOCALIDADE ',
  'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];
const FUNCOES = ['prog_sinc_iniciar', 'prog_sinc_lote', 'prog_sinc_concluir'];

// Zera só o que a sincronização grava (o banco é um por arquivo: criar um por caso é lento).
async function zerar() {
  await db.exec(`truncate public.sincronizacao_erros, public.programacao, public.sincronizacoes, public.equipe_alias restart identity`);
}

async function rpc(nome, p, papel = 'service_role') {
  const r = await comoPapel(db, papel, `select public.${nome}($1::jsonb) as r`, [JSON.stringify(p)]);
  if (papel === 'service_role') {
    assert.equal(r.ok, true, `${nome} lançou: ${r.erro?.code} ${r.erro?.message}`);
    const res = r.linhas[0].r;
    assert.equal(typeof res.ok, 'boolean', `${nome} sem ok: ${JSON.stringify(res)}`);
    return res;
  }
  return r;
}

// Chamada com o JSON em texto (para números que o JS não representa exatamente, como ids além de 2^53).
async function rpcTexto(nome, json) {
  const r = await comoPapel(db, 'service_role', `select public.${nome}($1::jsonb) as r`, [json]);
  assert.equal(r.ok, true, `${nome} lançou: ${r.erro?.code} ${r.erro?.message}`);
  return r.linhas[0].r;
}

function linha(n, data, equipe, nota, extra = {}) {
  return {
    linha: n, data, equipe, nota,
    colunas: {
      DATA: data, SEMANA: '50', NOTA: nota, STATUS: 'LIBERADA', POSTE: '', 'INTERVENÇAO': '', PEP: 'PEP-FICT',
      'DESCRIÇÃO ': 'Obra fictícia', 'LOCALIDADE ': 'Cidade Fictícia', EQUIPE: equipe,
      'CLIENTES ATENDIDOS': '0', 'OBSERVAÇÃO': '', ...extra,
    },
  };
}

// n linhas válidas: notas 'N0001'.., equipes EQ 01..EQ 06 em rodízio, data 2026-12-10.
function linhas(n, inicio = 1) {
  return Array.from({ length: n }, (_, i) => {
    const k = inicio + i;
    return linha(k + 2, '2026-12-10', `EQ 0${(k % 6) + 1}`, `N${String(k).padStart(4, '0')}`);
  });
}

// Sincronização completa: iniciar → lotes de até 500 → concluir. Origem padrão: a real (apps-script).
async function sincronizar(ls, { total = ls.length, lotes = null, origem = 'apps-script' } = {}) {
  const ini = await rpc('prog_sinc_iniciar', { cabecalho: CABECALHO, total_linhas: total, origem });
  assert.equal(ini.ok, true, JSON.stringify(ini));
  const partes = lotes ?? (() => { const a = []; for (let i = 0; i < ls.length; i += 500) a.push(ls.slice(i, i + 500)); return a; })();
  const res = [];
  for (const parte of partes) res.push(await rpc('prog_sinc_lote', { id: ini.id, linhas: parte }));
  const fim = await rpc('prog_sinc_concluir', { id: ini.id });
  return { id: ini.id, lotes: res, fim };
}

const um = async (sql, params) => (await db.query(sql, params)).rows[0];
const contar = async (onde = 'true') => (await um(`select count(*)::int as n from public.programacao where ${onde}`)).n;

test('(1) duas sincronizações iguais seguidas: a 2ª não insere, não atualiza, não remove (não duplica)', async () => {
  await zerar();
  const ls = linhas(30);
  const a = await sincronizar(ls);
  assert.deepEqual(a.lotes[0], { ok: true, recebidas: 30, gravadas: 30, erros: 0, avisos: 0 });
  assert.equal(a.fim.status, 'ok');
  assert.equal(a.fim.inseridas, 30);
  assert.equal(await contar(), 30);

  const b = await sincronizar(ls);
  assert.equal(b.fim.ok, true);
  assert.equal(b.fim.status, 'ok');
  assert.deepEqual([b.fim.inseridas, b.fim.atualizadas, b.fim.restauradas, b.fim.removidas], [0, 0, 0, 0]);
  assert.equal(await contar(), 30);
  // Todas as linhas passam a apontar a última sincronização em que foram vistas.
  assert.equal(await contar(`sincronizacao_id = ${b.id}`), 30);

  // Registro da sincronização com contadores coerentes.
  const s = await um(`select status, origem, total_linhas, recebidas, inseridas, erros, avisos, fim is not null as tem_fim
                        from public.sincronizacoes where id = $1`, [b.id]);
  assert.deepEqual(s, { status: 'ok', origem: 'apps-script', total_linhas: 30, recebidas: 30, inseridas: 0, erros: 0, avisos: 0, tem_fim: true });
});

test('(1) linha gravada: equipe/obra/semana/localidade e colunas com nomes sem espaços nas pontas', async () => {
  await zerar();
  await sincronizar([linha(3, '2026-12-10', 'eq 01 ', ' 12345 ')]);
  const r = await um(`select data::text, equipe, obra, semana, localidade, linha_origem, colunas, removida_em from public.programacao`);
  assert.equal(r.data, '2026-12-10');
  assert.equal(r.equipe, 'EQ 01');
  assert.equal(r.obra, '12345');
  assert.equal(r.semana, '50');
  assert.equal(r.localidade, 'Cidade Fictícia');
  assert.equal(r.linha_origem, 3);
  assert.equal(r.removida_em, null);
  assert.deepEqual(Object.keys(r.colunas).sort(), CABECALHO.map((c) => c.trim()).sort());
  assert.equal(r.colunas['DESCRIÇÃO'], 'Obra fictícia');
});

test('(1) mudança de coluna ou de linha de origem → atualizada; sem mudança → nada', async () => {
  await zerar();
  await sincronizar([linha(3, '2026-12-10', 'EQ 01', 'A1'), linha(4, '2026-12-10', 'EQ 02', 'A2'), linha(5, '2026-12-10', 'EQ 03', 'A3')]);
  const b = await sincronizar([
    linha(3, '2026-12-10', 'EQ 01', 'A1', { 'OBSERVAÇÃO': 'mudou', 'LOCALIDADE ': 'Outra Cidade' }),
    linha(9, '2026-12-10', 'EQ 02', 'A2'), // só a linha da planilha mudou
    linha(5, '2026-12-10', 'EQ 03', 'A3'),
  ]);
  assert.deepEqual([b.fim.inseridas, b.fim.atualizadas, b.fim.restauradas, b.fim.removidas], [0, 2, 0, 0]);
  const r = await um(`select colunas->>'OBSERVAÇÃO' as obs, localidade from public.programacao where obra = 'A1'`);
  assert.deepEqual(r, { obs: 'mudou', localidade: 'Outra Cidade' });
  assert.equal((await um(`select linha_origem from public.programacao where obra = 'A2'`)).linha_origem, 9);
  assert.equal(await contar(), 3);
});

test('(1) idempotência: o mesmo lote enviado duas vezes na mesma sincronização não duplica linhas', async () => {
  await zerar();
  const ls = linhas(10);
  const ini = await rpc('prog_sinc_iniciar', { cabecalho: CABECALHO, total_linhas: 10, origem: 'apps-script' });
  const l1 = await rpc('prog_sinc_lote', { id: ini.id, linhas: ls });
  const l2 = await rpc('prog_sinc_lote', { id: ini.id, linhas: ls });
  assert.deepEqual(l1, { ok: true, recebidas: 10, gravadas: 10, erros: 0, avisos: 0 });
  assert.deepEqual(l2, { ok: true, recebidas: 10, gravadas: 0, erros: 0, avisos: 10 });
  assert.equal(await contar(), 10);
  // Recebidas (20) ≠ total (10): a repetição não passa despercebida e nada é removido.
  const fim = await rpc('prog_sinc_concluir', { id: ini.id });
  assert.equal(fim.status, 'incompleta');
  assert.equal(fim.removidas, 0);
});

test('(2) cabeçalho do template aceito; sem NOTA → CABECALHO_DIFERENTE e nenhuma linha gravada', async () => {
  await zerar();
  // Aceito com os espaços do template e vazios no fim.
  const ok = await rpc('prog_sinc_iniciar', { cabecalho: [...CABECALHO, '', '  '], total_linhas: 0, origem: 'apps-script' });
  assert.deepEqual(ok, { ok: true, id: ok.id });
  assert.equal(typeof ok.id, 'number');
  await rpc('prog_sinc_concluir', { id: ok.id });

  const semNota = CABECALHO.filter((c) => c !== 'NOTA');
  const r = await rpc('prog_sinc_iniciar', { cabecalho: semNota, total_linhas: 2, origem: 'apps-script' });
  assert.equal(r.ok, false);
  assert.equal(r.codigo, 'CABECALHO_DIFERENTE');
  assert.equal(typeof r.id, 'number');
  assert.match(r.mensagem, /Faltando: NOTA\./);
  assert.match(r.mensagem, /Sobrando: nenhuma\./);

  const s = await um(`select status, erros, fim is not null as tem_fim from public.sincronizacoes where id = $1`, [r.id]);
  assert.deepEqual(s, { status: 'erro', erros: 1, tem_fim: true });
  const e = await um(`select gravidade, codigo, linha from public.sincronizacao_erros where sincronizacao_id = $1`, [r.id]);
  assert.deepEqual(e, { gravidade: 'erro', codigo: 'CABECALHO_DIFERENTE', linha: null });

  // A sincronização recusada não aceita lote: nada é gravado.
  const l = await rpc('prog_sinc_lote', { id: r.id, linhas: linhas(2) });
  assert.equal(l.ok, false);
  assert.equal(l.codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal(await contar(), 0);
});

test('(2) cabeçalho: coluna a mais, repetida, com til em INTERVENÇÃO ou minúscula → CABECALHO_DIFERENTE', async () => {
  await zerar();
  const casos = [
    [[...CABECALHO, 'EXTRA'], /Sobrando: EXTRA\./],
    [[...CABECALHO, 'NOTA'], /Repetidas: NOTA\./],
    [CABECALHO.map((c) => (c === 'INTERVENÇAO' ? 'INTERVENÇÃO' : c)), /Faltando: INTERVENÇAO\. Sobrando: INTERVENÇÃO\./],
    [CABECALHO.map((c) => (c === 'NOTA' ? 'nota' : c)), /Faltando: NOTA\. Sobrando: nota\./],
    [['DATA', '', ...CABECALHO.slice(1)], /Sobrando: \(coluna sem nome\)\./], // vazio no meio não é descartado
    [['TESTE'], /Faltando: .*NOTA/],
  ];
  for (const [cab, re] of casos) {
    const r = await rpc('prog_sinc_iniciar', { cabecalho: cab, total_linhas: 1, origem: 'teste' });
    assert.equal(r.codigo, 'CABECALHO_DIFERENTE', JSON.stringify(cab));
    assert.match(r.mensagem, re);
  }
  assert.equal((await um(`select count(*)::int as n from public.sincronizacoes where status = 'erro'`)).n, casos.length);
});

test('(3) EQ 99 → EQUIPE_DESCONHECIDA e as outras do lote gravadas; alias da programação resolve', async () => {
  await zerar();
  await db.exec(`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', 'EQUIPE 1', 'EQ 01'),
                                                                           ('telegram', 'EQUIPE 2', 'EQ 02')`);
  const ls = [
    linha(3, '2026-12-10', 'EQ 02', 'B1'),
    linha(4, '2026-12-10', 'EQ 99', 'B2'),
    linha(5, '2026-12-10', ' equipe 1 ', 'B3'), // alias (maiúsculas, sem espaços nas pontas)
    linha(6, '2026-12-10', 'EQUIPE 2', 'B4'), // alias de outra fonte não vale
    linha(7, '2026-12-10', '', 'B5'),
  ];
  const s = await sincronizar(ls);
  assert.deepEqual(s.lotes[0], { ok: true, recebidas: 5, gravadas: 2, erros: 3, avisos: 0 });
  assert.equal(s.fim.status, 'ok_com_erros');
  assert.deepEqual(s.fim.erros_lista.map((e) => [e.codigo, e.linha]),
    [['EQUIPE_DESCONHECIDA', 4], ['EQUIPE_DESCONHECIDA', 6], ['EQUIPE_DESCONHECIDA', 7]]);
  assert.match(s.fim.erros_lista[0].mensagem, /EQUIPE "EQ 99"/);
  const g = (await db.query(`select obra, equipe from public.programacao order by obra`)).rows;
  assert.deepEqual(g, [{ obra: 'B1', equipe: 'EQ 02' }, { obra: 'B3', equipe: 'EQ 01' }]);
  // dados = a linha recebida, para o painel mostrar os valores.
  const d = await um(`select dados from public.sincronizacao_erros where linha = 4`);
  assert.deepEqual(d.dados, ls[1]);
});

test('(4) DATA_INVALIDA para data inexistente ou fora do formato; NOTA_INVALIDA para nota vazia', async () => {
  await zerar();
  const ruins = ['2026-02-30', '2026-02-31', '2026-02-29', '2100-02-29', '2026-13-01', '2026-04-31', '2026-00-10',
    '2026-12-00', '10/12/2026', '2026-12-1', ' 2026-12-10', '2026-12-10T00:00', '', null, 20261210];
  const boas = ['2028-02-29', '2000-02-29', '2026-12-31'];
  const ls = [
    ...ruins.map((d, i) => linha(10 + i, d, 'EQ 01', `D${i}`)),
    ...boas.map((d, i) => linha(50 + i, d, 'EQ 01', `OK${i}`)),
    linha(60, '2026-12-10', 'EQ 01', '  '),
    linha(61, '2026-12-10', 'EQ 01', null),
    linha(62, '2026-02-30', 'EQ 99', ''), // três erros na mesma linha: todos registrados
  ];
  const s = await sincronizar(ls);
  const l = s.lotes[0];
  assert.equal(l.recebidas, ls.length);
  assert.equal(l.gravadas, boas.length);
  assert.equal(l.erros, ruins.length + 2 + 3);
  const e = (await db.query(`select codigo, linha, mensagem from public.sincronizacao_erros order by linha, id`)).rows;
  assert.deepEqual(e.filter((x) => x.codigo === 'DATA_INVALIDA').map((x) => x.linha),
    [...ruins.map((_, i) => 10 + i), 62]);
  assert.deepEqual(e.filter((x) => x.codigo === 'NOTA_INVALIDA').map((x) => x.linha), [60, 61, 62]);
  assert.deepEqual(e.filter((x) => x.linha === 62).map((x) => x.codigo), ['DATA_INVALIDA', 'NOTA_INVALIDA', 'EQUIPE_DESCONHECIDA']);
  assert.match(e.find((x) => x.linha === 10).mensagem, /DATA "2026-02-30" inválida/);
  assert.match(e.find((x) => x.linha === 18).mensagem, /DATA "10\/12\/2026" inválida/);
  const datas = (await db.query(`select data::text as d from public.programacao order by data`)).rows.map((x) => x.d);
  assert.deepEqual(datas, ['2000-02-29', '2026-12-31', '2028-02-29']);
});

test('(5) linha que some → removida_em e continua na tabela; volta → restaurada', async () => {
  await zerar();
  const ls = linhas(10);
  await sincronizar(ls);
  const sumiu = ls[3].nota;

  const b = await sincronizar(ls.filter((x) => x.nota !== sumiu));
  assert.equal(b.fim.status, 'ok');
  assert.equal(b.fim.removidas, 1);
  assert.equal(await contar(), 10); // nada apagado (D6)
  const r = await um(`select removida_em is not null as removida from public.programacao where obra = $1`, [sumiu]);
  assert.equal(r.removida, true);
  assert.equal(await contar('removida_em is null'), 9);

  // Sincronização seguinte sem ela: já removida, não conta de novo.
  const c = await sincronizar(ls.filter((x) => x.nota !== sumiu));
  assert.equal(c.fim.removidas, 0);

  const d = await sincronizar(ls);
  assert.deepEqual([d.fim.inseridas, d.fim.atualizadas, d.fim.restauradas, d.fim.removidas], [0, 0, 1, 0]);
  assert.equal(await contar('removida_em is null'), 10);
  assert.equal(await contar(), 10);
});

test('(6) recebidas < total → incompleta, erro SINCRONIZACAO_INCOMPLETA e nada removido', async () => {
  await zerar();
  const ls = linhas(10);
  await sincronizar(ls);
  const s = await sincronizar(ls.slice(0, 4), { total: 10 });
  assert.equal(s.fim.ok, true);
  assert.equal(s.fim.status, 'incompleta');
  assert.equal(s.fim.removidas, 0);
  assert.deepEqual(s.fim.erros_lista.map((e) => e.codigo), ['SINCRONIZACAO_INCOMPLETA']);
  assert.match(s.fim.erros_lista[0].mensagem, /Recebidas 4 de 10/);
  assert.equal(await contar('removida_em is null'), 10);
  const r = await um(`select status, fim is not null as tem_fim, erros from public.sincronizacoes where id = $1`, [s.id]);
  assert.deepEqual(r, { status: 'incompleta', tem_fim: true, erros: 1 });
});

test('(7) sumir 25 de 100 ativas → remocao_bloqueada e nada removido; sumir 5 de 100 → removidas 5', async () => {
  await zerar();
  const ls = linhas(100);
  await sincronizar(ls);
  assert.equal(await contar('removida_em is null'), 100);

  const b = await sincronizar(ls.slice(0, 75));
  assert.equal(b.fim.status, 'remocao_bloqueada');
  assert.equal(b.fim.removidas, 0);
  assert.deepEqual(b.fim.erros_lista.map((e) => e.codigo), ['REMOCAO_EM_MASSA']);
  assert.match(b.fim.erros_lista[0].mensagem, /25 de 100/);
  assert.equal(await contar('removida_em is null'), 100);

  const c = await sincronizar(ls.slice(0, 95));
  assert.equal(c.fim.status, 'ok');
  assert.equal(c.fim.removidas, 5);
  assert.equal(await contar('removida_em is null'), 95);
  assert.equal(await contar(), 100);
});

test('(7) limites: bloqueia só com mais de 20 E mais de 10% (exatamente 10% remove; 10% + 1 linha bloqueia)', async () => {
  for (const [ativas, some, status] of [
    [300, 21, 'ok'], // 7%
    [200, 21, 'remocao_bloqueada'], // 10,5%
    [100, 20, 'ok'], // 20%, mas não passa de 20 linhas
    [300, 30, 'ok'], // exatamente 10%
    [300, 31, 'remocao_bloqueada'], // 10,33%
    [210, 21, 'ok'], // exatamente 10% com 21 linhas
    [209, 21, 'remocao_bloqueada'], // 10,05%
  ]) {
    await zerar();
    const ls = linhas(ativas);
    await sincronizar(ls);
    const s = await sincronizar(ls.slice(0, ativas - some));
    assert.equal(s.fim.status, status, `${some} de ${ativas}`);
    assert.equal(s.fim.removidas, status === 'ok' ? some : 0);
  }
});

test('(8) anon e authenticated não executam as 3 funções (42501); service_role sim; sem EXECUTE para PUBLIC', async () => {
  await zerar();
  const p = { cabecalho: CABECALHO, total_linhas: 0, origem: 'teste', id: 1, linhas: [] };
  // Papel sem nenhum grant próprio: só herda o que PUBLIC tem (prova o revoke from public).
  await db.exec(`create role qualquer_papel nologin; grant usage on schema public to qualquer_papel`);
  for (const papel of ['anon', 'authenticated', 'qualquer_papel']) {
    for (const f of FUNCOES) {
      const r = await rpc(f, p, papel);
      assert.equal(r.ok, false, `${papel} executou ${f}`);
      assert.equal(r.erro.code, '42501', `${papel} ${f} → ${r.erro.code} ${r.erro.message}`);
      assert.match(r.erro.message, /permission denied for function/);
    }
  }
  assert.equal(await contar(), 0);
  assert.equal((await um(`select count(*)::int as n from public.sincronizacoes`)).n, 0);

  const ini = await rpc('prog_sinc_iniciar', p);
  assert.equal(ini.ok, true);

  const f = (await db.query(`
    select p.proname, p.prosecdef, p.proconfig, p.proacl is not null as tem_acl,
           exists (select 1 from aclexplode(p.proacl) a where a.grantee = 0) as publico,
           has_function_privilege('service_role', p.oid, 'EXECUTE') as service,
           has_function_privilege('anon', p.oid, 'EXECUTE') as anon,
           has_function_privilege('authenticated', p.oid, 'EXECUTE') as auth
      from pg_proc p join pg_namespace n on n.oid = p.pronamespace
     where n.nspname = 'public' and p.proname like 'prog\\_sinc\\_%' order by p.proname`)).rows;
  assert.deepEqual(f.map((x) => x.proname), [...FUNCOES].sort());
  for (const x of f) {
    assert.equal(x.prosecdef, false, `${x.proname} não é security invoker`);
    assert.deepEqual(x.proconfig, ['search_path=public']);
    assert.equal(x.tem_acl, true, `${x.proname} com ACL padrão (PUBLIC executa)`);
    assert.equal(x.publico, false, `${x.proname} executável por PUBLIC`);
    assert.deepEqual([x.service, x.anon, x.auth], [true, false, false], x.proname);
  }
});

test('(9) chave repetida no mesmo lote → 1 linha gravada + 1 aviso LINHA_DUPLICADA (vale a primeira)', async () => {
  await zerar();
  const ls = [
    linha(3, '2026-12-10', 'EQ 01', 'R1', { 'OBSERVAÇÃO': 'primeira' }),
    linha(4, '2026-12-10', 'eq 01', 'R1', { 'OBSERVAÇÃO': 'segunda' }), // mesma chave depois de normalizar
    linha(5, '2026-12-10', 'EQ 02', 'R1'), // outra equipe: outra linha (D8)
  ];
  const s = await sincronizar(ls);
  assert.deepEqual(s.lotes[0], { ok: true, recebidas: 3, gravadas: 2, erros: 0, avisos: 1 });
  assert.equal(s.fim.status, 'ok'); // aviso não é erro
  assert.equal(s.fim.avisos, 1);
  assert.deepEqual(s.fim.erros_lista, []); // erros_lista não traz avisos
  assert.equal(await contar(`obra = 'R1' and equipe = 'EQ 01'`), 1);
  const r = await um(`select colunas->>'OBSERVAÇÃO' as obs, linha_origem from public.programacao where obra = 'R1' and equipe = 'EQ 01'`);
  assert.deepEqual(r, { obs: 'primeira', linha_origem: 3 });
  const a = await um(`select gravidade, codigo, linha, mensagem from public.sincronizacao_erros`);
  assert.equal(a.gravidade, 'aviso');
  assert.equal(a.codigo, 'LINHA_DUPLICADA');
  assert.equal(a.linha, 4);
  assert.match(a.mensagem, /10\/12\/2026.*EQ 01.*R1.*linha 3/);

  // Repetição entre lotes da mesma sincronização também é aviso.
  const t = await sincronizar([], { total: 2, lotes: [[linha(3, '2026-12-11', 'EQ 03', 'R2')], [linha(9, '2026-12-11', 'EQ 03', 'R2')]] });
  assert.deepEqual(t.lotes.map((x) => x.avisos), [0, 1]);
  assert.equal(await contar(`obra = 'R2'`), 1);
});

test('(10) duas iniciar seguidas → a 2ª EM_ANDAMENTO; após 30 min a antiga vira abandonada', async () => {
  await zerar();
  const p = { cabecalho: CABECALHO, total_linhas: 1, origem: 'apps-script' };
  const a = await rpc('prog_sinc_iniciar', p);
  assert.equal(a.ok, true);
  const b = await rpc('prog_sinc_iniciar', p);
  assert.equal(b.ok, false);
  assert.equal(b.codigo, 'EM_ANDAMENTO');
  assert.match(b.mensagem, new RegExp(`sincronização ${a.id} está em andamento`));
  assert.equal((await um(`select count(*)::int as n from public.sincronizacoes`)).n, 1);

  // 29 min: ainda bloqueia. 30 min: abandonada e a nova começa.
  await db.query(`update public.sincronizacoes set inicio = now() - interval '29 minutes' where id = $1`, [a.id]);
  assert.equal((await rpc('prog_sinc_iniciar', p)).codigo, 'EM_ANDAMENTO');
  await db.query(`update public.sincronizacoes set inicio = now() - interval '30 minutes' where id = $1`, [a.id]);
  const c = await rpc('prog_sinc_iniciar', p);
  assert.equal(c.ok, true);
  const r = await um(`select status, fim is not null as tem_fim from public.sincronizacoes where id = $1`, [a.id]);
  assert.deepEqual(r, { status: 'abandonada', tem_fim: true });
  // A abandonada não aceita mais lote nem conclusão.
  assert.equal((await rpc('prog_sinc_lote', { id: a.id, linhas: linhas(1) })).codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal((await rpc('prog_sinc_concluir', { id: a.id })).codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal(await contar(), 0);
});

test('contrato: id inexistente, concluir duas vezes e parâmetros malformados devolvem ok:false com código', async () => {
  await zerar();
  assert.equal((await rpc('prog_sinc_lote', { id: 999, linhas: [] })).codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal((await rpc('prog_sinc_concluir', { id: 999 })).codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal((await rpc('prog_sinc_lote', { linhas: [] })).codigo, 'SINCRONIZACAO_INVALIDA');
  assert.equal((await rpc('prog_sinc_concluir', { id: 'x' })).codigo, 'SINCRONIZACAO_INVALIDA');
  for (const p of [{}, { cabecalho: CABECALHO, total_linhas: -1, origem: 'teste' },
    { cabecalho: CABECALHO, total_linhas: 1, origem: 'outra' }, { cabecalho: 'DATA', total_linhas: 1, origem: 'teste' }]) {
    const r = await rpc('prog_sinc_iniciar', p);
    assert.deepEqual([r.ok, r.codigo], [false, 'PARAMETROS_INVALIDOS'], JSON.stringify(p));
  }
  assert.equal((await um(`select count(*)::int as n from public.sincronizacoes`)).n, 0);

  const s = await sincronizar(linhas(2));
  assert.equal(s.fim.status, 'ok');
  assert.equal((await rpc('prog_sinc_concluir', { id: s.id })).codigo, 'SINCRONIZACAO_INVALIDA');

  // Lote malformado: recusado inteiro, nada contado (a sincronização terminará incompleta).
  const ini = await rpc('prog_sinc_iniciar', { cabecalho: CABECALHO, total_linhas: 1, origem: 'teste' });
  for (const ls of [null, [1], [{ linha: 3, data: '2026-12-10', equipe: 'EQ 01', nota: 'X' }]]) {
    const r = await rpc('prog_sinc_lote', { id: ini.id, linhas: ls });
    assert.deepEqual([r.ok, r.codigo], [false, 'PARAMETROS_INVALIDOS'], JSON.stringify(ls));
  }
  assert.equal((await um(`select recebidas from public.sincronizacoes where id = $1`, [ini.id])).recebidas, 0);
});

test('concluir: erros_lista com até 50 erros, só gravidade erro, ordenada por linha; erros soma todos', async () => {
  await zerar();
  const ls = [];
  for (let i = 60; i >= 1; i--) ls.push(linha(i + 2, '2026-12-10', 'EQ 99', `E${i}`)); // fora de ordem
  ls.push(linha(100, '2026-12-10', 'EQ 01', 'OK'), linha(101, '2026-12-10', 'EQ 01', 'OK'));
  const s = await sincronizar(ls);
  assert.equal(s.fim.status, 'ok_com_erros');
  assert.equal(s.fim.erros, 60);
  assert.equal(s.fim.avisos, 2); // LINHA_DUPLICADA + REMOCAO_ADIADA (avisos não entram em erros_lista)
  assert.equal(s.fim.erros_lista.length, 50);
  assert.deepEqual(s.fim.erros_lista.map((e) => e.linha), Array.from({ length: 50 }, (_, i) => i + 3));
  assert.ok(s.fim.erros_lista.every((e) => e.codigo === 'EQUIPE_DESCONHECIDA' && Object.keys(e).sort().join() === 'codigo,linha,mensagem'));
});

// ---------------------------------------------------------------------------
// Proteções contra perder linhas válidas por uma sincronização ruim (correção da T03).
// ---------------------------------------------------------------------------

// Passo 3 do apps-script/LEIAME.md (aceite manual de remoção em massa legítima), lido do próprio LEIAME: o teste
// prova o texto que o responsável vai colar no SQL Editor.
const LEIAME = (await import('node:fs')).readFileSync(new URL('../../apps-script/LEIAME.md', import.meta.url), 'utf8');
const BLOCO_ACEITE = [...LEIAME.matchAll(/```sql\n([\s\S]*?)```/g)].map((m) => m[1]).find((s) => /do \$\$/.test(s));
const CONFERE_ACEITE = [...LEIAME.matchAll(/```sql\n([\s\S]*?)```/g)].map((m) => m[1]).find((s) => /as q;/.test(s));
const trocar = (sql, id, n, q) => sql.replaceAll('<ID>', String(id)).replaceAll('<N>', String(n)).replaceAll('<Q>', String(q));
async function aceitarRemocao(id, n, q) {
  const conf = await um(trocar(CONFERE_ACEITE, id));
  assert.deepEqual([Number(conf.n), Number(conf.q)], [n, q], 'consulta de conferência do passo 3');
  await db.exec(trocar(BLOCO_ACEITE, id, n, q));
}

const avisosAdiados = async (id) => (await db.query(
  `select gravidade, linha, mensagem from public.sincronizacao_erros where sincronizacao_id = $1 and codigo = 'REMOCAO_ADIADA'`, [id])).rows;

test('P1: equipe sai de public.equipes → EQUIPE_DESCONHECIDA, ok_com_erros, removidas 0 e REMOCAO_ADIADA', async () => {
  await zerar();
  const ls = linhas(31); // 5 ou 6 linhas por equipe
  await sincronizar(ls);
  const daEq06 = ls.filter((x) => x.equipe === 'EQ 06').length;
  await db.exec(`create table public._eq06 as select * from public.equipes where equipe = 'EQ 06';
                 delete from public.equipes where equipe = 'EQ 06'`);
  try {
    // A linha 31 também sumiu de verdade da planilha: ainda assim nada é removido nesta sincronização.
    const b = await sincronizar(ls.slice(0, 30));
    assert.equal(b.fim.status, 'ok_com_erros');
    assert.equal(b.fim.removidas, 0);
    assert.equal(b.fim.erros, ls.slice(0, 30).filter((x) => x.equipe === 'EQ 06').length);
    assert.ok(b.fim.erros >= 5 && b.fim.erros <= daEq06);
    assert.ok(b.fim.erros_lista.every((e) => e.codigo === 'EQUIPE_DESCONHECIDA')); // o aviso não vai para erros_lista
    assert.equal(await contar('removida_em is null'), 31);
    const a = await avisosAdiados(b.id);
    assert.equal(a.length, 1);
    assert.equal(a[0].gravidade, 'aviso');
    assert.equal(a[0].linha, null);
    assert.match(a[0].mensagem, /próxima sincronização sem erros/);
    assert.equal(b.fim.avisos, 1);
  } finally {
    await db.exec(`insert into public.equipes select * from public._eq06; drop table public._eq06`);
  }
  // Próxima sincronização limpa: agora a linha que sumiu é removida.
  const c = await sincronizar(ls.slice(0, 30));
  assert.equal(c.fim.status, 'ok');
  assert.equal(c.fim.removidas, 1);
  assert.equal(await contar('removida_em is null'), 30);
  assert.deepEqual(await avisosAdiados(c.id), []);
});

test('P2: DATA vira texto inválido → DATA_INVALIDA, removidas 0 (a linha antiga segue ativa)', async () => {
  await zerar();
  const ls = linhas(10);
  await sincronizar(ls);
  const ruim = ls.map((x, i) => (i === 3 ? { ...x, data: 'quarta-feira' } : x));
  const b = await sincronizar(ruim);
  assert.equal(b.fim.status, 'ok_com_erros');
  assert.equal(b.fim.removidas, 0);
  assert.deepEqual(b.fim.erros_lista.map((e) => [e.codigo, e.linha]), [['DATA_INVALIDA', ls[3].linha]]);
  assert.equal(await contar('removida_em is null'), 10);
  assert.equal((await avisosAdiados(b.id)).length, 1);
  const s = await um(`select status, removidas, avisos, erros from public.sincronizacoes where id = $1`, [b.id]);
  assert.deepEqual(s, { status: 'ok_com_erros', removidas: 0, avisos: 1, erros: 1 });
});

test('P5: aba trocada (100 ativas; outra aba com 900 linhas novas) → remocao_bloqueada; denominador = ativas antes', async () => {
  await zerar();
  await sincronizar(linhas(100));
  const b = await sincronizar(linhas(900, 1001));
  assert.equal(b.fim.status, 'remocao_bloqueada');
  assert.equal(b.fim.inseridas, 900);
  assert.equal(b.fim.removidas, 0);
  assert.match(b.fim.erros_lista[0].mensagem, /100 de 100 linhas ativas/);
  assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);

  // Removidas que voltam também ficam fora do denominador: 25 ativas, 300 removidas que voltam e as 25 somem.
  await zerar();
  await sincronizar(linhas(325));
  await db.exec(`update public.programacao set removida_em = now() where obra > 'N0025'`);
  const c = await sincronizar(linhas(300, 26));
  assert.equal(c.fim.status, 'remocao_bloqueada'); // 25 de 25 ativas antes; com o denominador 325 removeria
  assert.deepEqual([c.fim.restauradas, c.fim.removidas, c.fim.quarentena], [0, 0, 300]); // pendentes, fora do painel
  assert.match(c.fim.erros_lista[0].mensagem, /25 de 25 linhas ativas/);
  assert.equal(await contar('removida_em is null'), 25);
  // A mesma planilha de novo continua bloqueada (é a mesma forma da aba antiga do F3: só o responsável distingue)
  // e as 25 seguem ativas; o aceite manual do LEIAME (passo 3) resolve, e a rodada seguinte termina ok.
  const d = await sincronizar(linhas(300, 26));
  assert.equal(d.fim.status, 'remocao_bloqueada');
  assert.deepEqual([d.fim.restauradas, d.fim.removidas, d.fim.quarentena], [0, 0, 300]);
  assert.equal(await contar('removida_em is null'), 25);
  await aceitarRemocao(d.id, 25, 300);
  assert.equal(await contar('removida_em is null'), 300);
  const e = await sincronizar(linhas(300, 26));
  assert.equal(e.fim.status, 'ok');
  assert.deepEqual([e.fim.inseridas, e.fim.restauradas, e.fim.removidas, e.fim.quarentena], [0, 0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 300);
  assert.equal(await contar(), 325); // nada apagado (D6)
});

// ---------------------------------------------------------------------------
// Quarentena da aba trocada: bloqueada, as linhas que a sincronização INSERIU recebem removida_em.
// ---------------------------------------------------------------------------

const errosDe = async (id, codigo) => (await db.query(
  `select mensagem, dados from public.sincronizacao_erros where sincronizacao_id = $1 and codigo = $2`, [id, codigo])).rows;

test('S1: aba errada (900) → bloqueada com 900 em quarentena e 100 ativas; sync boa depois → ok, sem bloqueio permanente', async () => {
  await zerar();
  const boas = linhas(100); // N0001..N0100
  await sincronizar(boas);

  const ruim = await sincronizar(linhas(900, 1001)); // N1001..N1900: outra aba
  assert.equal(ruim.fim.status, 'remocao_bloqueada');
  assert.equal(ruim.fim.inseridas, 900);
  assert.equal(ruim.fim.removidas, 0);
  assert.equal(ruim.fim.quarentena, 900);
  assert.equal(await contar('removida_em is null'), 100);
  assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);
  assert.equal(await contar(`removida_em is not null and obra > 'N1000'`), 900);
  assert.equal(await contar(), 1000); // nada apagado (D6)
  // Denominador = ativas antes (100), calculado antes da quarentena; mensagem e dados registram a quarentena.
  const [e] = await errosDe(ruim.id, 'REMOCAO_EM_MASSA');
  assert.match(e.mensagem, /100 de 100 linhas ativas/);
  assert.match(e.mensagem, /Quarentena: 900 linha\(s\)/);
  assert.deepEqual(e.dados, { candidatas: 100, ativas_antes: 100, quarentena: 900 });
  assert.match(ruim.fim.erros_lista[0].mensagem, /Quarentena: 900/);

  // Aba certa de volta: as mesmas 100 → ok, nada removido, as 900 continuam removidas.
  const boa = await sincronizar(boas);
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.inseridas, boa.fim.atualizadas, boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena],
    [0, 0, 0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 100);
  assert.equal(await contar(`removida_em is not null and obra > 'N1000'`), 900);

  // E segue normal: remover 5 de 100 remove.
  const depois = await sincronizar(boas.slice(0, 95));
  assert.equal(depois.fim.status, 'ok');
  assert.equal(depois.fim.removidas, 5);
});

test('S2: bloqueada → novas e removidas que voltam ficam em quarentena (atualizada segue ativa); a sync boa as ativa', async () => {
  await zerar();
  const base = linhas(101); // N0001..N0101
  await sincronizar(base);
  await sincronizar(base.slice(0, 100)); // N0101 sai (1 linha: removida)
  assert.equal(await contar('removida_em is null'), 100);

  const mudada = linha(3, '2026-12-10', base[0].equipe, 'N0001', { 'OBSERVAÇÃO': 'aba errada' }); // atualizada
  const legitima = linha(5000, '2026-12-12', 'EQ 01', 'LEG1'); // nova e legítima, também na aba certa
  const ruim = await sincronizar([...linhas(900, 1001), base[100], mudada, legitima]);
  assert.equal(ruim.fim.status, 'remocao_bloqueada');
  assert.deepEqual([ruim.fim.inseridas, ruim.fim.atualizadas, ruim.fim.restauradas, ruim.fim.removidas, ruim.fim.quarentena],
    [901, 1, 0, 0, 902]);
  // Denominador: 100 ativas antes (não 1002 de agora nem o que sobra depois da quarentena).
  assert.match(ruim.fim.erros_lista[0].mensagem, /99 de 100 linhas ativas/);
  assert.equal(await contar('removida_em is null'), 100); // só as antigas; N0101 não volta numa sync bloqueada
  assert.equal(await contar(`removida_em is null and obra = 'N0001'`), 1);
  assert.equal(await contar(`quarentena and obra in ('N0101', 'LEG1')`), 2);

  // Sync boa (aba certa com as 101 e a legítima): N0101 e LEG1 voltam (restauradas); as 900 continuam removidas.
  const boa = await sincronizar([...base, legitima]);
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.inseridas, boa.fim.atualizadas, boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena],
    [0, 1, 2, 0, 0]);
  assert.equal(await contar('removida_em is null'), 102);
  assert.equal(await contar(`removida_em is not null and obra > 'N1000'`), 900);
});

// ---------------------------------------------------------------------------
// Quarentena persistente: a aba errada que continua por várias execuções nunca é restaurada nem tira as certas.
// ---------------------------------------------------------------------------

// Lógica do e-mail do Apps Script (a mesma que roda lá), para provar o aviso de ponta a ponta.
const { default: vm } = await import('node:vm');
const { readFileSync } = await import('node:fs');
const L = {};
vm.createContext(L);
vm.runInContext(readFileSync(new URL('../../apps-script/Logica.gs', import.meta.url), 'utf8'), L);

const naView = async () => (await um(`select count(*)::int as n from public.v_execucao_programacao`)).n;

// Uma execução ruim (aba errada): bloqueada, nada removido, e-mail com a quarentena; as certas seguem ativas.
async function execucaoRuim(erradas, { boas, primeira }) {
  const r = await sincronizar(erradas);
  const n = erradas.length;
  assert.equal(r.fim.status, 'remocao_bloqueada');
  assert.deepEqual([r.fim.inseridas, r.fim.restauradas, r.fim.removidas, r.fim.quarentena],
    [primeira ? n : 0, 0, 0, n]);
  assert.match(r.fim.erros_lista[0].mensagem, new RegExp(`${boas} de ${boas} linhas ativas`));
  assert.match(r.fim.erros_lista[0].mensagem, new RegExp(`Quarentena: ${n} linha\\(s\\)`));
  const email = L.deveEnviarEmail(r.fim, '');
  assert.equal(email.enviar, true);
  assert.match(L.textoEmail(r.fim, '').corpo, new RegExp(`^Quarentena: ${n} linha\\(s\\)`, 'm'));
  assert.equal(await contar('removida_em is null'), boas);
  assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), boas);
  assert.equal(await contar(`quarentena and removida_em is not null and obra > 'N1000'`), n);
  assert.equal(await naView(), boas); // o painel nunca conta linhas em quarentena
  return r;
}

test('S3: 100 certas + aba errada (900) por 1, 2, 3 e 4 execuções seguidas → sempre bloqueada; depois a boa → ok', async () => {
  const boas = linhas(100); // N0001..N0100
  const erradas = linhas(900, 1001); // N1001..N1900
  for (const vezes of [1, 2, 3, 4]) {
    await zerar();
    await sincronizar(boas);
    for (let i = 1; i <= vezes; i++) await execucaoRuim(erradas, { boas: 100, primeira: i === 1 });
    const boa = await sincronizar(boas);
    assert.equal(boa.fim.status, 'ok', `${vezes} ruim(ns)`);
    assert.deepEqual([boa.fim.inseridas, boa.fim.atualizadas, boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena],
      [0, 0, 0, 0, 0], `${vezes} ruim(ns)`);
    assert.equal(L.deveEnviarEmail(boa.fim, '').enviar, false);
    assert.equal(await contar('removida_em is null'), 100);
    assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);
    assert.equal(await contar(`removida_em is not null and obra > 'N1000'`), 900); // seguem fora
    assert.equal(await contar(), 1000); // nada apagado (D6)
    assert.equal(await naView(), 100);
  }
});

test('S4: aba errada menor que a certa (50 linhas) por 3 execuções → sempre bloqueada; depois a boa → ok', async () => {
  await zerar();
  const boas = linhas(100);
  const erradas = linhas(50, 1001);
  await sincronizar(boas);
  for (let i = 1; i <= 3; i++) await execucaoRuim(erradas, { boas: 100, primeira: i === 1 });
  const boa = await sincronizar(boas);
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena], [0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 100);
  assert.equal(await contar(`removida_em is not null and obra > 'N1000'`), 50);
});

test('S5: liberação da quarentena só em sincronização completa que não seria bloqueada e com a chave presente', async () => {
  await zerar();
  const boas = linhas(100);
  const erradas = linhas(900, 1001);
  await sincronizar(boas);
  await execucaoRuim(erradas, { boas: 100, primeira: true });

  // Incompleta com a aba errada: não libera (devolve as 900 que viu em quarentena).
  const inc = await sincronizar(erradas, { total: 901 });
  assert.equal(inc.fim.status, 'incompleta');
  assert.deepEqual([inc.fim.restauradas, inc.fim.removidas, inc.fim.quarentena], [0, 0, 900]);
  assert.equal(await contar('removida_em is null'), 100);

  // Aba errada com 1 erro de linha: ok_com_erros, mas a regra bloquearia (100 de 100) → não libera.
  const err = await sincronizar([...erradas, linha(5000, '2026-12-10', 'EQ 99', 'X')]);
  assert.equal(err.fim.status, 'ok_com_erros');
  assert.deepEqual([err.fim.restauradas, err.fim.removidas, err.fim.quarentena], [0, 0, 900]);
  assert.equal(await contar('removida_em is null'), 100);
  assert.equal(await contar('quarentena'), 900);

  // Aba certa + N1001 (agora legítima) + 1 erro de linha: passaria na regra → só N1001 sai da quarentena.
  const legit = erradas[0];
  const certa = await sincronizar([...boas, legit, linha(5000, '2026-12-10', 'EQ 99', 'X')]);
  assert.equal(certa.fim.status, 'ok_com_erros');
  assert.deepEqual([certa.fim.inseridas, certa.fim.restauradas, certa.fim.removidas, certa.fim.quarentena], [0, 1, 0, 0]);
  assert.equal(await contar('removida_em is null'), 101);
  assert.equal(await contar(`removida_em is null and not quarentena and obra = 'N1001'`), 1);
  assert.equal(await contar('quarentena'), 899);

  // Sincronização boa seguinte: N1001 conta como ativa normal; as 899 seguem fora.
  const boa = await sincronizar([...boas, legit]);
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.inseridas, boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena], [0, 0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 101);
  assert.equal(await naView(), 101);
});

test('linhas novas: ativadas em sync ok e ok_com_erros que passaria na regra; incompleta as deixa pendentes até a próxima', async () => {
  await zerar();
  const a = await sincronizar(linhas(30)); // carga inicial: 0 ativas antes, nada a remover
  assert.equal(a.fim.status, 'ok');
  assert.equal(a.fim.quarentena, 0);
  const b = await sincronizar(linhas(60)); // 30 novas (100% de crescimento), nada some
  assert.equal(b.fim.status, 'ok');
  assert.deepEqual([b.fim.inseridas, b.fim.restauradas, b.fim.quarentena], [30, 0, 0]); // novas não contam como restauradas
  assert.equal(await contar('removida_em is null'), 60);

  const c = await sincronizar([...linhas(70), linha(999, '2026-12-10', 'EQ 99', 'ERRO')]);
  assert.equal(c.fim.status, 'ok_com_erros');
  assert.deepEqual([c.fim.inseridas, c.fim.quarentena], [10, 0]);
  assert.equal(await contar('removida_em is null'), 70);

  const d = await sincronizar(linhas(80), { total: 90 });
  assert.equal(d.fim.status, 'incompleta');
  assert.deepEqual([d.fim.inseridas, d.fim.quarentena, d.fim.removidas], [10, 10, 0]);
  assert.match(d.fim.erros_lista[0].mensagem, /ficam em quarentena/);
  assert.equal(await contar('removida_em is null'), 70);
  assert.deepEqual(await errosDe(d.id, 'REMOCAO_EM_MASSA'), []);
  const e = await sincronizar(linhas(80)); // completa: as 10 pendentes entram (restauradas: já existiam)
  assert.equal(e.fim.status, 'ok');
  assert.deepEqual([e.fim.inseridas, e.fim.restauradas, e.fim.removidas, e.fim.quarentena], [0, 10, 0, 0]);
  assert.equal(await contar('removida_em is null'), 80);
});

// ---------------------------------------------------------------------------
// Causa raiz (4ª rodada): só sincronização confirmada muda o conjunto de ativas. Nenhuma rodada ruim (incompleta,
// ok_com_erros que seria bloqueada, bloqueada) ativa linha, então nenhuma entra no denominador da seguinte.
// ---------------------------------------------------------------------------

test('B2: aba errada (2000) com 1 erro de linha → ok_com_erros sem ativar nada; sem o erro → bloqueada; as 100 certas ficam', async () => {
  await zerar();
  const boas = linhas(100);
  await sincronizar(boas);
  const erradas = linhas(2000, 1001);
  const comErro = [{ ...erradas[0], equipe: 'EQ 99' }, ...erradas.slice(1)];
  const r1 = await sincronizar(comErro);
  assert.equal(r1.fim.status, 'ok_com_erros');
  assert.deepEqual([r1.fim.inseridas, r1.fim.removidas, r1.fim.quarentena], [1999, 0, 1999]);
  assert.equal(await contar('removida_em is null'), 100);
  const [adiada] = await avisosAdiados(r1.id);
  assert.match(adiada.mensagem, /marcaria 100 de 100 linhas ativas.*quarentena/);
  assert.match(L.textoEmail(r1.fim, '').corpo, /^Quarentena: 1999 linha\(s\)/m);
  const r2 = await sincronizar(erradas);
  assert.equal(r2.fim.status, 'remocao_bloqueada');
  assert.deepEqual([r2.fim.inseridas, r2.fim.removidas, r2.fim.quarentena], [1, 0, 2000]);
  assert.match(r2.fim.erros_lista[0].mensagem, /100 de 100 linhas ativas/);
  assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);
  assert.equal(await naView(), 100);
  for (let i = 0; i < 2; i++) {
    const boa = await sincronizar(boas);
    assert.equal(boa.fim.status, 'ok');
    assert.deepEqual([boa.fim.inseridas, boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena], [0, 0, 0, 0]);
    assert.equal(await contar('removida_em is null'), 100);
  }
  assert.equal(await contar(), 2100); // nada apagado (D6)
});

test('C: aba errada incompleta (1000 de 1500) → nada ativado; depois completa → bloqueada; a boa → ok com as 100', async () => {
  await zerar();
  const boas = linhas(100);
  await sincronizar(boas);
  const erradas = linhas(1500, 1001);
  const inc = await sincronizar([], { total: 1500, lotes: [erradas.slice(0, 500), erradas.slice(500, 1000)] });
  assert.equal(inc.fim.status, 'incompleta');
  assert.deepEqual([inc.fim.inseridas, inc.fim.removidas, inc.fim.quarentena], [1000, 0, 1000]);
  assert.equal(await contar('removida_em is null'), 100);
  const comp = await sincronizar(erradas);
  assert.equal(comp.fim.status, 'remocao_bloqueada');
  assert.deepEqual([comp.fim.removidas, comp.fim.quarentena], [0, 1500]);
  assert.match(comp.fim.erros_lista[0].mensagem, /100 de 100 linhas ativas/);
  assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);
  const boa = await sincronizar(boas);
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.restauradas, boa.fim.removidas, boa.fim.quarentena], [0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 100);
  assert.equal(await naView(), 100);
});

test('F3: removidas comuns voltam numa aba antiga → bloqueada sem reativá-las, por 2 rodadas; as 100 certas ficam', async () => {
  await zerar();
  await sincronizar(linhas(1100));
  const perde = await sincronizar(linhas(100));
  assert.equal(perde.fim.status, 'remocao_bloqueada');
  await aceitarRemocao(perde.id, 1000, 0); // remoção legítima aceita pelo responsável (passo 3)
  assert.equal(await contar('removida_em is null'), 100);
  const antiga = linhas(1000, 101).map((x, i) => ({ ...x, linha: i + 3 }));
  for (let i = 0; i < 2; i++) {
    const r = await sincronizar(antiga);
    assert.equal(r.fim.status, 'remocao_bloqueada', `rodada ${i + 1}`);
    assert.deepEqual([r.fim.restauradas, r.fim.removidas, r.fim.quarentena], [0, 0, 1000]);
    assert.match(r.fim.erros_lista[0].mensagem, /100 de 100 linhas ativas/);
    assert.equal(await contar('removida_em is null'), 100);
    assert.equal(await contar(`removida_em is null and obra <= 'N0100'`), 100);
  }
  const boa = await sincronizar(linhas(100));
  assert.equal(boa.fim.status, 'ok');
  assert.deepEqual([boa.fim.restauradas, boa.fim.removidas], [0, 0]);
  assert.equal(await contar('removida_em is null'), 100);
});

test('D: remoção em massa legítima com 5 linhas novas → bloqueada; o aceite do LEIAME remove 70 e ativa as 5', async () => {
  await zerar();
  const base = linhas(100);
  await sincronizar(base);
  const nova = [...base.slice(0, 30), ...Array.from({ length: 5 }, (_, i) => linha(40 + i, '2026-12-11', 'EQ 01', `NV${i}`))];
  const b1 = await sincronizar(nova);
  assert.equal(b1.fim.status, 'remocao_bloqueada');
  assert.deepEqual([b1.fim.inseridas, b1.fim.removidas, b1.fim.quarentena], [5, 0, 5]);
  const b2 = await sincronizar(nova);
  assert.equal(b2.fim.status, 'remocao_bloqueada');
  assert.match(b2.fim.erros_lista[0].mensagem, /70 de 100 linhas ativas.*Quarentena: 5 linha/);

  // Guardas: N errado, Q errado e sincronização que não é a mais recente → erro e nada muda.
  const ativas = async () => (await db.query(`select id from public.programacao where removida_em is null order by id`)).rows;
  const antes = await ativas();
  for (const [id, n, q] of [[b2.id, 69, 5], [b2.id, 70, 4], [b1.id, 70, 5]]) {
    await assert.rejects(db.exec(trocar(BLOCO_ACEITE, id, n, q)), /nada foi aplicado/, `${id} ${n} ${q}`);
    assert.deepEqual(await ativas(), antes);
  }
  // Origem teste depois da bloqueada não atrapalha; uma real depois dela, sim.
  await sincronizar(nova, { origem: 'teste' });
  await aceitarRemocao(b2.id, 70, 5);
  assert.equal(await contar('removida_em is null'), 35);
  assert.equal(await contar(`removida_em is null and obra like 'NV%'`), 5);
  assert.equal(await contar('quarentena'), 0);
  const c = await sincronizar(nova);
  assert.equal(c.fim.status, 'ok');
  assert.deepEqual([c.fim.inseridas, c.fim.restauradas, c.fim.removidas, c.fim.quarentena], [0, 0, 0, 0]);
  assert.equal(await contar('removida_em is null'), 35);
  assert.equal(await contar(), 105); // nada apagado (D6)
  await assert.rejects(db.exec(trocar(BLOCO_ACEITE, b2.id, 0, 0)), /não é a mais recente/);
});

test('P6: origem teste com 15 ativas não remove nada, não grava e não conta como última atualização', async () => {
  await zerar();
  const ls = linhas(15);
  const real = await sincronizar(ls);
  const antes = (await db.query(`select * from public.programacao order by id`)).rows;
  const meta = async () => (await comoPapel(db, 'anon', 'select ultima_atualizacao, ultima_sincronizacao from public.v_painel_meta')).linhas[0];
  const metaAntes = await meta();
  assert.equal(metaAntes.ultima_sincronizacao.id, real.id);

  // Teste vazio e completo: pela regra antiga removeria as 15 (≤ 20).
  const t = await sincronizar([], { origem: 'teste' });
  assert.equal(t.fim.status, 'ok');
  assert.equal(t.fim.removidas, 0);

  // Teste com linha mudada, nova, com erro e repetida: só valida e reporta.
  const t2 = await sincronizar([
    linha(3, '2026-12-10', 'EQ 02', 'N0001', { 'OBSERVAÇÃO': 'mudou' }),
    linha(4, '2026-12-11', 'EQ 01', 'NOVA'),
    linha(5, '2026-12-11', 'EQ 99', 'X'),
    linha(6, '2026-12-11', 'eq 01', 'NOVA'),
  ], { origem: 'teste' });
  assert.deepEqual(t2.lotes[0], { ok: true, recebidas: 4, gravadas: 0, erros: 1, avisos: 1 });
  assert.equal(t2.fim.status, 'ok_com_erros');
  assert.deepEqual([t2.fim.inseridas, t2.fim.atualizadas, t2.fim.restauradas, t2.fim.removidas], [0, 0, 0, 0]);
  assert.deepEqual(t2.fim.erros_lista.map((e) => [e.codigo, e.linha]), [['EQUIPE_DESCONHECIDA', 5]]);
  const dup = await um(`select codigo, linha, mensagem from public.sincronizacao_erros where sincronizacao_id = $1 and gravidade = 'aviso'`, [t2.id]);
  assert.equal(dup.codigo, 'LINHA_DUPLICADA');
  assert.equal(dup.linha, 6);
  assert.match(dup.mensagem, /linha 4/);

  // Teste incompleto: incompleta, nada removido.
  const t3 = await sincronizar(ls.slice(0, 3), { origem: 'teste', total: 15 });
  assert.equal(t3.fim.status, 'incompleta');

  assert.deepEqual((await db.query(`select * from public.programacao order by id`)).rows, antes);
  assert.deepEqual(await meta(), metaAntes);
});

test('P4: lote repetido + lote perdido (recebidas = total) → incompleta pelos números de linha distintos', async () => {
  await zerar();
  const ls = linhas(4);
  await sincronizar(ls);
  const s = await sincronizar([], { total: 4, lotes: [ls.slice(0, 2), ls.slice(0, 2)] });
  assert.equal(s.fim.status, 'incompleta');
  assert.equal(s.fim.removidas, 0);
  assert.match(s.fim.erros_lista[0].mensagem, /Recebidas 4 de 4 linhas esperadas \(2 números de linha distintos\)/);
  assert.equal(await contar('removida_em is null'), 4);

  // Mesmo número de linha para duas chaves diferentes também não é completa.
  const r = await sincronizar([ls[0], ls[1], { ...ls[2], linha: ls[0].linha }, ls[3]]);
  assert.equal(r.fim.status, 'incompleta');
  assert.equal(await contar('removida_em is null'), 4);

  // Linhas com erro contam pelo número (rastro em sincronizacao_erros): completa, mas com erro → nada removido.
  const e = await sincronizar([...ls.slice(0, 3), { ...ls[3], equipe: 'EQ 99' }]);
  assert.equal(e.fim.status, 'ok_com_erros');
  assert.equal(e.fim.removidas, 0);
});

test('P4 teste: origem teste confere só a contagem (limitação documentada) e nunca grava nem remove', async () => {
  await zerar();
  const ls = linhas(4);
  await sincronizar(ls);
  const antes = (await db.query(`select * from public.programacao order by id`)).rows;
  // Lote repetido + lote perdido: recebidas = total. Sem rastro dos números de linha no teste, termina 'ok'.
  const t = await sincronizar([], { origem: 'teste', total: 4, lotes: [ls.slice(0, 2), ls.slice(0, 2)] });
  assert.equal(t.fim.status, 'ok');
  assert.equal(t.fim.removidas, 0);
  const s = await um(`select mensagem from public.sincronizacoes where id = $1`, [t.id]);
  assert.match(s.mensagem, /no teste os números de linha distintos não são conferidos/);
  // Contagem diferente: incompleta, e a mensagem não inventa um número de linhas distintas.
  const i = await sincronizar([], { origem: 'teste', total: 5, lotes: [ls.slice(0, 2), ls.slice(0, 2)] });
  assert.equal(i.fim.status, 'incompleta');
  assert.match(i.fim.erros_lista[0].mensagem, /Recebidas 4 de 5 linhas esperadas \(números de linha distintos não conferidos na origem teste\)/);
  const d = await um(`select dados from public.sincronizacao_erros where sincronizacao_id = $1 and codigo = 'SINCRONIZACAO_INCOMPLETA'`, [i.id]);
  assert.equal(d.dados.linhas_distintas, null);
  // A mesma situação na origem real é incompleta (contraprova) e nada muda na programação.
  const r = await sincronizar([], { total: 4, lotes: [ls.slice(0, 2), ls.slice(0, 2)] });
  assert.equal(r.fim.status, 'incompleta');
  assert.deepEqual((await db.query(`select * from public.programacao order by id`)).rows.map((x) => ({ ...x, sincronizacao_id: null })),
    antes.map((x) => ({ ...x, sincronizacao_id: null })));
});

test('limites: lote acima de 500, id fora de bigint e linha fora de int → códigos, sem exceção e sem gravar', async () => {
  await zerar();
  const ini = await rpc('prog_sinc_iniciar', { cabecalho: CABECALHO, total_linhas: 501, origem: 'apps-script' });
  const l = await rpc('prog_sinc_lote', { id: ini.id, linhas: linhas(501) });
  assert.deepEqual([l.ok, l.codigo], [false, 'PARAMETROS_INVALIDOS']);
  assert.match(l.mensagem, /501 linhas.*500/);
  assert.equal((await um(`select recebidas from public.sincronizacoes where id = $1`, [ini.id])).recebidas, 0);
  assert.equal(await contar(), 0);

  // linha: inteiro de 1 a 2147483647; fora disso o lote inteiro é recusado.
  for (const n of [2147483648, 99999999999, 1e30, 0, -1, 3.5, '3', null, undefined]) {
    const ls = [linha(3, '2026-12-10', 'EQ 01', 'OK1'), { ...linha(4, '2026-12-10', 'EQ 01', 'OK2'), linha: n }];
    const r = await rpc('prog_sinc_lote', { id: ini.id, linhas: ls });
    assert.deepEqual([r.ok, r.codigo], [false, 'PARAMETROS_INVALIDOS'], `linha ${n}`);
  }
  assert.equal(await contar(), 0);
  const maior = await rpc('prog_sinc_lote', { id: ini.id, linhas: [linha(2147483647, '2026-12-10', 'EQ 01', 'MAX')] });
  assert.equal(maior.gravadas, 1);
  // 500 linhas passam (limite inclusivo).
  const quinhentas = await rpc('prog_sinc_lote', { id: ini.id, linhas: linhas(500) });
  assert.equal(quinhentas.recebidas, 500);
  await rpc('prog_sinc_concluir', { id: ini.id });

  // id: inteiro positivo que caiba em bigint; fora disso SINCRONIZACAO_INVALIDA (nunca exceção).
  for (const id of ['9223372036854775808', '99999999999999999999', '1e30', '0', '-1', '1.5', '"1"', 'null']) {
    for (const f of ['prog_sinc_lote', 'prog_sinc_concluir']) {
      const r = await rpcTexto(f, `{"id": ${id}, "linhas": []}`);
      assert.deepEqual([r.ok, r.codigo], [false, 'SINCRONIZACAO_INVALIDA'], `${f} id ${id}`);
    }
  }
  const max = await rpcTexto('prog_sinc_concluir', '{"id": 9223372036854775807}');
  assert.deepEqual([max.ok, max.codigo], [false, 'SINCRONIZACAO_INVALIDA']);
  assert.match(max.mensagem, /9223372036854775807 não existe/);
});

test('a migração não apaga linhas de programacao (D6) e cria só as 3 funções novas', async () => {
  const { readFileSync } = await import('node:fs');
  const sql = readFileSync(new URL('../../supabase/migrations/20261215120100_f2_sincronizacao.sql', import.meta.url), 'utf8');
  assert.doesNotMatch(sql, /delete\s+from\s+(public\.)?programacao/i);
  assert.doesNotMatch(sql, /truncate/i);
  assert.doesNotMatch(sql, /alter\s+default\s+privileges/i);
  for (const f of FUNCOES) {
    assert.match(sql, new RegExp(`revoke execute on function public\\.${f}\\(jsonb\\) from public, anon, authenticated;`));
    assert.match(sql, new RegExp(`grant execute on function public\\.${f}\\(jsonb\\) to service_role;`));
  }
  assert.equal((sql.match(/create (or replace )?function/gi) || []).length, 3);
});
