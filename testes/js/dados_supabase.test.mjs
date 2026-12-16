import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const CFG = { supabaseUrl: 'https://x.exemplo', chavePublica: 'sb_publishable_x' };
const META = {
  agora: '2026-12-15T10:00:00-03:00',
  ultima_atualizacao: '2026-12-15T09:00:00-03:00',
  ultima_sincronizacao: { id: 1, status: 'ok_com_erros', erros: 1, avisos: 1 },
  ultima_sincronizacao_erros: [
    { gravidade: 'aviso', codigo: 'LINHA_DUPLICADA', linha: 4, mensagem: 'a' },
    { gravidade: 'erro', codigo: 'DATA_INVALIDA', linha: 2, mensagem: 'b' },
  ],
};

function linhasProg(n, fiscalNulo = -1) {
  return Array.from({ length: n }, (_, i) => ({
    id: i + 1, data: '2026-12-14', equipe: 'EQ 01', obra: 'O' + i,
    fiscal_id: i === fiscalNulo ? null : 7, status: 'Aguardando', motivo_id: null, observacao: '',
    origem: 'automático', tem_programacao_posterior: false, localidade: null, colunas: { a: i }, linha_origem: i,
  }));
}

function fetchFalso({ prog = [], status = 200 } = {}) {
  const chamadas = [];
  const fn = async (url, op) => {
    chamadas.push({ url, op });
    if (status !== 200) return { ok: false, status, json: async () => ({}) };
    const u = new URL(url);
    const rec = u.pathname.replace('/rest/v1/', '');
    if (rec === 'v_painel_meta') return { ok: true, status, json: async () => [META] };
    if (rec === 'rpc/fn_execucao_programacao') {
      const off = Number(u.searchParams.get('offset'));
      return { ok: true, status, json: async () => prog.slice(off, off + Number(u.searchParams.get('limit'))) };
    }
    const tab = {
      fiscais: [{ id: 7, nome: 'Ana', ativo: true }],
      equipe_fiscal: [{ id: 1, equipe: 'EQ 01', fiscal_id: 7, inicio: '2026-06-02', fim: null }],
      motivos: [{ id: 3, nome: 'Chuva', exige_observacao: false, ativo: true }],
      v_painel_equipes: [{ prefixo: 'EQ 01', polo: 'Norte', ativa: true }],
    };
    return { ok: true, status, json: async () => tab[rec] };
  };
  return { fn, chamadas };
}

const J = (x) => JSON.parse(JSON.stringify(x)); // objetos do vm têm outro realm
const S = () => {
  const c = carregar(['web/js/dados_supabase.js']).PAINEL.dadosSupabase.carregar;
  return { carregar: async (...a) => J(await c(...a)) };
};

test('2.500 linhas viram 3 páginas (offsets 0, 1000, 2000)', async () => {
  const f = fetchFalso({ prog: linhasProg(2500) });
  const d = await S().carregar(CFG, f.fn);
  assert.equal(d.programacao.length, 2500);
  const offs = f.chamadas.filter((c) => c.url.includes('rpc/fn_execucao_programacao')).map((c) => new URL(c.url).searchParams.get('offset'));
  assert.deepEqual(offs, ['0', '1000', '2000']);
  assert.equal(f.chamadas.find((c) => c.url.includes('rpc/')).op.method, 'POST');
  assert.equal(JSON.parse(f.chamadas.find((c) => c.url.includes('rpc/')).op.body).ref, META.agora);
});

test('mapeia o contrato: ids texto, fiscal nulo, meta e listas', async () => {
  const f = fetchFalso({ prog: linhasProg(3, 1) });
  const d = await S().carregar(CFG, f.fn);
  assert.equal(d.versao, 1);
  assert.equal(d.meta.fonte, 'supabase');
  assert.equal(d.meta.aviso, null);
  assert.equal(d.meta.referencia, META.agora);
  assert.deepEqual(d.meta.sincronizacao.erros_lista.map((e) => e.codigo), ['DATA_INVALIDA']);
  assert.deepEqual(d.meta.sincronizacao.avisos_lista.map((e) => e.codigo), ['LINHA_DUPLICADA']);
  assert.deepEqual(d.fiscais, [{ id: '7', nome: 'Ana' }]);
  assert.deepEqual(d.vigencias[0], { equipe: 'EQ 01', fiscal: '7', inicio: '2026-06-02', fim: null });
  assert.deepEqual(d.motivos, [{ id: 3, nome: 'Chuva', exige_observacao: false }]);
  assert.equal(d.programacao[0].id, '1');
  assert.equal(d.programacao[0].fiscal, '7');
  assert.equal(d.programacao[1].fiscal, null);
  assert.deepEqual(d.programacao[0].reports, []);
  assert.deepEqual(d.programacao[0].prog, { a: 0 });
  assert.deepEqual(d.fora_programacao, []);
  assert.ok(f.chamadas.some((c) => c.url.includes('motivos?ativo=eq.true')));
});

test('chave sb_publishable_ vai só em apikey; chave eyJ também em Authorization', async () => {
  const f = fetchFalso();
  await S().carregar(CFG, f.fn);
  for (const c of f.chamadas) {
    assert.equal(c.op.headers.apikey, 'sb_publishable_x');
    assert.equal('Authorization' in c.op.headers, false);
  }
  const g = fetchFalso();
  await S().carregar({ ...CFG, chavePublica: 'eyJabc' }, g.fn);
  assert.equal(g.chamadas[0].op.headers.Authorization, 'Bearer eyJabc');
});

test('HTTP 500 rejeita sem vazar a chave', async () => {
  const f = fetchFalso({ status: 500 });
  await assert.rejects(S().carregar(CFG, f.fn), (e) => {
    assert.match(e.message, /Falha ao ler v_painel_meta \(HTTP 500\)/);
    assert.ok(!e.message.includes('sb_publishable_x'));
    return true;
  });
});

test('sem configuração rejeita', async () => {
  await assert.rejects(S().carregar({}, fetchFalso().fn), { message: 'Configuração do Supabase ausente' });
});

test('descarta linhas com removida_em preenchido', async () => {
  const prog = linhasProg(2);
  prog[0].removida_em = '2026-12-01T00:00:00Z';
  const d = await S().carregar(CFG, fetchFalso({ prog }).fn);
  assert.equal(d.programacao.length, 1);
});
