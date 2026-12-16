// T02 — tabelas da F2, RLS e permissões (supabase/migrations/20261215120000_f2_tabelas.sql).
// Dados só fictícios (EQ 01, "Fiscal A"...).
import test from 'node:test';
import assert from 'node:assert/strict';
import { novoBanco, comoPapel } from './banco.mjs';

const db = await novoBanco();
const soStub = await novoBanco({ migracoes: false });

const TABELAS = ['fiscais', 'equipe_fiscal', 'equipe_alias', 'motivos', 'sincronizacoes', 'sincronizacao_erros', 'programacao'];
const LEITURA_PUBLICA = ['fiscais', 'equipe_fiscal', 'motivos', 'programacao', 'sincronizacoes', 'sincronizacao_erros'];
const PAPEIS = ['anon', 'authenticated'];

// Copiado de PRD.md › "Lista inicial de motivos de não execução".
const MOTIVOS_PRD = [
  'Chuva ou condição climática',
  'Falta de material',
  'Sem desligamento ou autorização da concessionária',
  'Acesso negado ou cliente ausente',
  'Equipe desviada para emergência',
  'Veículo ou equipamento com defeito',
  'Equipe incompleta',
  'Obra reprogramada pela fiscalização',
  'Problema de projeto ou campo divergente',
  'Outros (observação obrigatória)',
];

// Escritas que, sem a revogação, passariam ou falhariam por outro motivo (restrição): só 42501 prova a permissão.
const ESCRITAS = {
  fiscais: [`insert into public.fiscais (nome) values ('Fiscal Anon')`],
  equipe_fiscal: [`insert into public.equipe_fiscal (equipe, fiscal_id, inicio) values ('EQ 06', 1, date '2026-06-02')`],
  equipe_alias: [`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', 'X', 'EQ 01')`],
  motivos: [`insert into public.motivos (id, nome) values (99, 'Motivo anon')`],
  sincronizacoes: [`insert into public.sincronizacoes (origem, status) values ('teste', 'ok')`],
  sincronizacao_erros: [`insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, mensagem) values (1, 'erro', 'X', 'x')`],
  programacao: [`insert into public.programacao (data, equipe, obra, colunas) values (date '2026-12-10', 'EQ 01', '1', '{}')`],
};

// Coluna comum (não identity) de cada tabela, para o update de teste.
const COLUNA_TEXTO = {
  fiscais: 'nome', equipe_fiscal: 'equipe', equipe_alias: 'equipe', motivos: 'nome',
  sincronizacoes: 'mensagem', sincronizacao_erros: 'mensagem', programacao: 'obra',
};

async function retrato(banco) {
  const colunas = await banco.query(`
    select column_name, data_type, is_nullable, column_default, ordinal_position
      from information_schema.columns
     where table_schema = 'public' and table_name = 'equipes'
     order by ordinal_position`);
  const acl = await banco.query(`
    select coalesce(array_to_string(relacl, ','), '') as acl, relrowsecurity, relforcerowsecurity
      from pg_class where oid = 'public.equipes'::regclass`);
  const politicas = await banco.query(`
    select policyname, cmd, roles::text as roles, qual from pg_policies
     where schemaname = 'public' and tablename = 'equipes' order by policyname`);
  const restricoes = await banco.query(`
    select conname, contype, pg_get_constraintdef(oid) as def from pg_constraint
     where conrelid = 'public.equipes'::regclass order by conname`);
  const gatilhos = await banco.query(`
    select tgname from pg_trigger where tgrelid = 'public.equipes'::regclass order by tgname`);
  const dados = await banco.query(`select * from public.equipes order by equipe`);
  return {
    colunas: colunas.rows, acl: acl.rows, politicas: politicas.rows,
    restricoes: restricoes.rows, gatilhos: gatilhos.rows, dados: dados.rows,
  };
}

test('(a) as 7 tabelas existem com RLS ligado', async () => {
  const r = await db.query(`
    select c.relname, c.relrowsecurity from pg_class c join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public' and c.relkind = 'r' and c.relname = any($1::text[]) order by c.relname`, [TABELAS]);
  assert.deepEqual(r.rows.map((x) => x.relname), [...TABELAS].sort());
  for (const x of r.rows) assert.equal(x.relrowsecurity, true, `RLS desligado em ${x.relname}`);
});

test('(a) permissões: anon/authenticated só select nas 6 públicas; nada em equipe_alias; service_role grava', async () => {
  for (const papel of PAPEIS) {
    for (const t of TABELAS) {
      const r = await db.query(`
        select has_table_privilege($1, $2, 'SELECT') as sel,
               has_table_privilege($1, $2, 'INSERT') as ins,
               has_table_privilege($1, $2, 'UPDATE') as upd,
               has_table_privilege($1, $2, 'DELETE') as del,
               has_table_privilege($1, $2, 'TRUNCATE') as trn,
               has_table_privilege($1, $2, 'REFERENCES') as ref,
               has_table_privilege($1, $2, 'TRIGGER') as trg`, [papel, `public.${t}`]);
      const p = r.rows[0];
      assert.equal(p.sel, LEITURA_PUBLICA.includes(t), `${papel} select em ${t}`);
      for (const k of ['ins', 'upd', 'del', 'trn', 'ref', 'trg']) assert.equal(p[k], false, `${papel} ${k} em ${t}`);
    }
  }
  for (const t of TABELAS) {
    const r = await db.query(`select has_table_privilege('service_role', $1, 'INSERT') as ins`, [`public.${t}`]);
    assert.equal(r.rows[0].ins, true, `service_role insert em ${t}`);
  }
});

test('(a) políticas: só leitura_publica (select) nas 6 públicas; nenhuma de escrita; nenhuma em equipe_alias', async () => {
  const r = await db.query(`
    select tablename, policyname, cmd, roles::text as roles from pg_policies
     where schemaname = 'public' and tablename = any($1::text[]) order by tablename`, [TABELAS]);
  assert.deepEqual(r.rows.map((x) => x.tablename), [...LEITURA_PUBLICA].sort());
  for (const x of r.rows) {
    assert.equal(x.policyname, 'leitura_publica');
    assert.equal(x.cmd, 'SELECT');
    assert.equal(x.roles, '{anon,authenticated}');
  }
});

test('(a) sequências e função do gatilho sem permissão para anon/authenticated', async () => {
  const seqs = ['fiscais_id_seq', 'equipe_fiscal_id_seq', 'sincronizacoes_id_seq', 'sincronizacao_erros_id_seq', 'programacao_id_seq'];
  for (const papel of PAPEIS) {
    for (const s of seqs) {
      const r = await db.query(`select has_sequence_privilege($1, $2, 'USAGE') as u, has_sequence_privilege($1, $2, 'UPDATE') as up`, [papel, `public.${s}`]);
      assert.equal(r.rows[0].u, false, `${papel} usage em ${s}`);
      assert.equal(r.rows[0].up, false, `${papel} update em ${s}`);
    }
    const f = await db.query(`select has_function_privilege($1, 'public.equipe_fiscal_sem_sobreposicao()', 'EXECUTE') as e`, [papel]);
    assert.equal(f.rows[0].e, false, `${papel} execute na função do gatilho`);
  }
});

test('(b) anon e authenticated: select nas públicas ok; equipe_alias negado (42501)', async () => {
  for (const papel of PAPEIS) {
    for (const t of LEITURA_PUBLICA) {
      const r = await comoPapel(db, papel, `select count(*)::int as n from public.${t}`);
      assert.equal(r.ok, true, `${papel} select em ${t}: ${r.erro?.message}`);
    }
    const p = await comoPapel(db, papel, 'select * from public.programacao limit 1');
    assert.equal(p.ok, true);
    const a = await comoPapel(db, papel, 'select * from public.equipe_alias');
    assert.equal(a.ok, false, `${papel} leu equipe_alias`);
    assert.equal(a.erro.code, '42501');
  }
});

test('(b) anon e authenticated: insert, update, delete e truncate negados (42501) nas 7', async () => {
  for (const papel of PAPEIS) {
    for (const t of TABELAS) {
      const comandos = [
        ...ESCRITAS[t],
        `update public.${t} set ${COLUNA_TEXTO[t]} = ${COLUNA_TEXTO[t]}`,
        `delete from public.${t}`,
        `truncate public.${t}`,
      ];
      for (const sql of comandos) {
        const r = await comoPapel(db, papel, sql);
        assert.equal(r.ok, false, `${papel} conseguiu: ${sql}`);
        assert.equal(r.erro.code, '42501', `${papel} ${sql} → ${r.erro.code} ${r.erro.message}`);
        // A RLS também dá 42501 ("violates row-level security"); aqui tem de barrar a permissão, antes da RLS.
        assert.match(r.erro.message, /permission denied/, `${papel} ${sql} → ${r.erro.message}`);
      }
    }
  }
  // Nada foi gravado.
  const n = await db.query(`select (select count(*) from public.fiscais where nome = 'Fiscal Anon')::int as f,
                                   (select count(*) from public.motivos)::int as m`);
  assert.deepEqual(n.rows[0], { f: 0, m: 10 });
});

test('(b) a migração não traz dados além dos 10 motivos', async () => {
  const banco = await novoBanco();
  for (const t of TABELAS.filter((x) => x !== 'motivos')) {
    const r = await banco.query(`select count(*)::int as n from public.${t}`);
    assert.equal(r.rows[0].n, 0, `${t} não nasce vazia`);
  }
});

test('(c) motivos: 10 linhas com os nomes do PRD; só o 10 exige observação', async () => {
  const r = await db.query('select id, nome, exige_observacao, ativo from public.motivos order by id');
  assert.deepEqual(r.rows.map((x) => x.id), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  assert.deepEqual(r.rows.map((x) => x.nome), MOTIVOS_PRD);
  assert.deepEqual(r.rows.filter((x) => x.exige_observacao).map((x) => x.id), [10]);
  assert.ok(r.rows.every((x) => x.ativo));
  const anon = await comoPapel(db, 'anon', 'select count(*)::int as n from public.motivos');
  assert.equal(anon.linhas[0].n, 10);
});

test('(d) gatilho: vigências sobrepostas da mesma equipe são rejeitadas (R8)', async () => {
  await db.exec(`insert into public.fiscais (nome) values ('Fiscal A'), ('Fiscal B')`);
  const ids = Object.fromEntries((await db.query(`select nome, id from public.fiscais`)).rows.map((x) => [x.nome, x.id]));
  const ins = (eq, fiscal, ini, fim) => db.query(
    'insert into public.equipe_fiscal (equipe, fiscal_id, inicio, fim) values ($1, $2, $3, $4) returning id',
    [eq, ids[fiscal], ini, fim]);

  const primeira = (await ins('EQ 01', 'Fiscal A', '2026-06-02', null)).rows[0].id;

  // Segunda vigência aberta sobre a primeira, ainda aberta → falha com check_violation.
  await assert.rejects(ins('EQ 01', 'Fiscal B', '2026-11-30', null), (e) => e.code === '23514');

  // Fechar a primeira na véspera e abrir a segunda → passa.
  await db.query(`update public.equipe_fiscal set fim = date '2026-11-29' where id = $1`, [primeira]);
  const segunda = (await ins('EQ 01', 'Fiscal B', '2026-11-30', null)).rows[0].id;

  // Fim inclusivo: começar no mesmo dia do fim da anterior conflita.
  await assert.rejects(ins('EQ 01', 'Fiscal A', '2026-06-01', '2026-06-02'), (e) => e.code === '23514');
  // Antes da primeira, sem encostar → passa.
  await ins('EQ 01', 'Fiscal A', '2026-01-01', '2026-06-01');
  // UPDATE que reabre a primeira (fim nulo) volta a sobrepor → falha.
  await assert.rejects(db.query(`update public.equipe_fiscal set fim = null where id = $1`, [primeira]), (e) => e.code === '23514');
  // Atualizar a própria linha sem conflito (ela não conflita consigo) → passa.
  await db.query(`update public.equipe_fiscal set fiscal_id = $2 where id = $1`, [segunda, ids['Fiscal A']]);
  // Outra equipe no mesmo período → passa.
  await ins('EQ 02', 'Fiscal A', '2026-06-02', null);
  // fim < inicio → check da tabela.
  await assert.rejects(ins('EQ 03', 'Fiscal A', '2026-06-02', '2026-06-01'), (e) => e.code === '23514');

  const r = await db.query(`select count(*)::int as n from public.equipe_fiscal where equipe = 'EQ 01'`);
  assert.equal(r.rows[0].n, 3);
});

test('(e) programacao: única por (data, equipe, obra)', async () => {
  const ins = (data, equipe, obra) => db.query(
    `insert into public.programacao (data, equipe, obra, colunas) values ($1, $2, $3, '{}'::jsonb)`, [data, equipe, obra]);
  await ins('2026-12-10', 'EQ 01', '12345');
  await assert.rejects(ins('2026-12-10', 'EQ 01', '12345'), (e) => e.code === '23505');
  // Mesma obra em outra equipe ou outro dia é linha nova (D8).
  await ins('2026-12-10', 'EQ 02', '12345');
  await ins('2026-12-11', 'EQ 01', '12345');
  await assert.rejects(db.query(
    `insert into public.programacao (data, equipe, obra) values ('2026-12-12', 'EQ 01', '1')`), (e) => e.code === '23502');
  const r = await db.query(`select count(*)::int as n from public.programacao where obra = '12345'`);
  assert.equal(r.rows[0].n, 3);
});

test('(e) programacao.quarentena: boolean not null default false; em quarentena exige removida_em', async () => {
  const c = await db.query(`select data_type, is_nullable, column_default from information_schema.columns
                             where table_schema = 'public' and table_name = 'programacao' and column_name = 'quarentena'`);
  assert.deepEqual(c.rows, [{ data_type: 'boolean', is_nullable: 'NO', column_default: 'false' }]);
  const ins = (obra, quarentena, removida) => db.query(
    `insert into public.programacao (data, equipe, obra, colunas, quarentena, removida_em) values ('2026-12-20', 'EQ 05', $1, '{}', $2, $3)`,
    [obra, quarentena, removida]);
  await assert.rejects(ins('Q1', true, null), (e) => e.code === '23514');
  await ins('Q2', true, '2026-12-20T10:00:00Z');
  await ins('Q3', false, null);
  // Sair da quarentena sem limpar a flag não pode reativar a linha.
  await assert.rejects(db.query(`update public.programacao set removida_em = null where obra = 'Q2'`), (e) => e.code === '23514');
  const r = await db.query(`select obra, quarentena from public.programacao where obra in ('Q2', 'Q3') order by obra`);
  assert.deepEqual(r.rows, [{ obra: 'Q2', quarentena: true }, { obra: 'Q3', quarentena: false }]);
});

test('(e) equipe_alias: nome em maiúsculas e sem espaços nas pontas', async () => {
  await db.exec(`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', 'EQUIPE UM', 'EQ 01')`);
  await assert.rejects(db.query(`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', 'eq um', 'EQ 01')`), (e) => e.code === '23514');
  await assert.rejects(db.query(`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', ' EQ UM', 'EQ 01')`), (e) => e.code === '23514');
  await assert.rejects(db.query(`insert into public.equipe_alias (fonte, nome, equipe) values ('programacao', 'EQUIPE UM', 'EQ 02')`), (e) => e.code === '23505');
});

test('(f) public.equipes igual ao stub depois da migração; nenhuma FK aponta para ela', async () => {
  assert.deepEqual(await retrato(db), await retrato(soStub));
  const fk = await db.query(`select conname from pg_constraint where confrelid = 'public.equipes'::regclass`);
  assert.deepEqual(fk.rows, []);
});
