import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const ARQUIVOS = ['web/ficticio/dados_ficticios.js', 'web/js/dados.js'];

function dados(opcoes) {
  return carregar(ARQUIVOS).PAINEL.dados.carregar(opcoes);
}

test('carregar resolve com os dados fictícios', async () => {
  const ctx = carregar(ARQUIVOS);
  const d = await ctx.PAINEL.dados.carregar({ simular: '' });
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
  await assert.rejects(ctx.PAINEL.dados.carregar({ simular: '' }), { message: 'Dados não encontrados' });
});

test('dados fora do contrato rejeitam listando o que falta', async () => {
  const ctx = carregar(['web/js/dados.js']);
  ctx.DADOS_FICTICIOS = { versao: 1, meta: { referencia: 'x' }, fiscais: [] };
  await assert.rejects(ctx.PAINEL.dados.carregar({ simular: '' }), (e) => {
    assert.match(e.message, /equipes/);
    assert.match(e.message, /fora_programacao/);
    return true;
  });
});
