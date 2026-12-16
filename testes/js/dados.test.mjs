import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const ARQUIVOS = ['web/ficticio/dados_ficticios.js', 'web/js/dados.js'];

function dados(opcoes) {
  return carregar(ARQUIVOS).PAINEL.dados.carregar({ fonte: 'ficticio', ...opcoes });
}

test('carregar resolve com os dados fictícios', async () => {
  const ctx = carregar(ARQUIVOS);
  const d = await ctx.PAINEL.dados.carregar({ fonte: 'ficticio', simular: '' });
  assert.equal(d.versao, 1);
  assert.equal(d.programacao.length, ctx.DADOS_FICTICIOS.programacao.length);
  assert.equal(ctx.PAINEL.dados.fonte, 'ficticio');
});

test('simular erro rejeita com mensagem fixa', async () => {
  await assert.rejects(dados({ simular: 'erro' }), { message: 'Falha simulada ao carregar os dados' });
});

test('simular vazio resolve com listas de programação vazias', async () => {
  const d = await dados({ simular: 'vazio' });
  assert.equal(d.programacao.length, 0);
  assert.equal(d.fora_programacao.length, 0);
  assert.ok(d.fiscais.length > 0);
});

test('simular carregando não resolve em 200 ms', async () => {
  const r = await Promise.race([
    dados({ simular: 'carregando' }).then(() => 'resolveu'),
    new Promise((res) => setTimeout(() => res('pendente'), 200)),
  ]);
  assert.equal(r, 'pendente');
});

test('sem DADOS_FICTICIOS rejeita com mensagem clara', async () => {
  const ctx = carregar(['web/js/dados.js']);
  await assert.rejects(ctx.PAINEL.dados.carregar({ fonte: 'ficticio', simular: '' }), { message: 'Dados fictícios não encontrados' });
});

test('dados fora do contrato rejeitam listando o que falta', async () => {
  const ctx = carregar(['web/js/dados.js']);
  ctx.DADOS_FICTICIOS = { versao: 1, meta: { referencia: 'x' }, fiscais: [] };
  await assert.rejects(ctx.PAINEL.dados.carregar({ fonte: 'ficticio', simular: '' }), (e) => {
    assert.match(e.message, /equipes/);
    assert.match(e.message, /fora_programacao/);
    return true;
  });
});

test('simular alerta acrescenta sincronização com erros e avisos', async () => {
  const d = await dados({ simular: 'alerta' });
  const s = d.meta.sincronizacao;
  assert.equal(s.status, 'ok_com_erros');
  assert.equal(s.erros, 3);
  assert.equal(s.avisos, 1);
  assert.deepEqual([...s.erros_lista.map((e) => e.codigo)], ['EQUIPE_DESCONHECIDA', 'DATA_INVALIDA', 'NOTA_INVALIDA']);
  assert.equal(s.avisos_lista[0].codigo, 'LINHA_DUPLICADA');
  assert.equal(s.fim, d.meta.ultima_atualizacao);
});

test('simular atrasada põe a última atualização 7 h antes da referência', async () => {
  const d = await dados({ simular: 'atrasada' });
  assert.equal(d.meta.referencia, '2026-12-09T10:00:00-03:00');
  assert.equal(d.meta.ultima_atualizacao, '2026-12-09T03:00:00-03:00');
  assert.equal(d.meta.sincronizacao.status, 'ok');
});

test('fonte supabase sem configuração rejeita', async () => {
  const ctx = carregar(['web/js/dados_supabase.js', 'web/js/dados.js']);
  await assert.rejects(ctx.PAINEL.dados.carregar({ fonte: 'supabase', simular: '' }), { message: 'Configuração do Supabase ausente' });
  assert.equal(ctx.PAINEL.dados.fonte, 'supabase');
});

test('fonte supabase usa a configuração e o fetch informados', async () => {
  const ctx = carregar(['web/js/dados_supabase.js', 'web/js/dados.js']);
  ctx.PAINEL_CONFIG = { supabaseUrl: 'https://x.exemplo', chavePublica: 'sb_publishable_x' };
  const chamadas = [];
  const fetch = async (url) => {
    chamadas.push(url);
    const corpo = url.includes('v_painel_meta')
      ? [{ agora: '2026-12-09T10:00:00-03:00', ultima_atualizacao: null, ultima_sincronizacao: null, ultima_sincronizacao_erros: [] }]
      : [];
    return { ok: true, status: 200, json: async () => corpo };
  };
  const d = await ctx.PAINEL.dados.carregar({ fonte: 'supabase', simular: '', fetch });
  assert.equal(d.meta.fonte, 'supabase');
  assert.ok(chamadas.length >= 6);
});
