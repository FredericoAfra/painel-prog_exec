import test from 'node:test';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const handler = require('../../api/programacao.js');

const SEGREDO = 'segredo-de-teste';
const URL_SB = 'https://exemplo.supabase.test';

function res() {
  const r = { code: null, body: null, headers: {} };
  r.status = (c) => { r.code = c; return r; };
  r.json = (b) => { r.body = b; return r; };
  r.setHeader = (k, v) => { r.headers[k] = v; };
  return r;
}
function req(body, { metodo = 'POST', auth = `Bearer ${SEGREDO}` } = {}) {
  return { method: metodo, headers: auth ? { authorization: auth } : {}, body };
}

let chamadas, erros, fetchOrig, errOrig;
function falso(status, corpo) {
  globalThis.fetch = async (url, opts) => {
    chamadas.push({ url, opts });
    return { ok: status >= 200 && status < 300, status, json: async () => corpo };
  };
}
test.beforeEach(() => {
  chamadas = []; erros = [];
  fetchOrig = globalThis.fetch; errOrig = console.error;
  console.error = (...a) => erros.push(a);
  process.env.SINCRONIZACAO_SEGREDO = SEGREDO;
  process.env.SUPABASE_URL = URL_SB;
  process.env.SUPABASE_CHAVE_SECRETA = 'sb_secret_teste';
});
test.afterEach(() => { globalThis.fetch = fetchOrig; console.error = errOrig; });

const INICIAR = { acao: 'iniciar', cabecalho: ['A'], total_linhas: 2, origem: 'teste' };

test('405 com Allow: POST', async () => {
  const r = res(); await handler(req(INICIAR, { metodo: 'GET' }), r);
  assert.equal(r.code, 405); assert.equal(r.headers.Allow, 'POST');
});
async function esperar401(auth) {
  falso(200, { ok: true, id: 1 });
  const r = res(); await handler(req(INICIAR, { auth }), r);
  assert.equal(r.code, 401, `auth=${auth}`);
  assert.deepEqual(r.body, { ok: false, codigo: 'NAO_AUTORIZADO' });
  assert.equal(chamadas.length, 0, `fetch chamado com auth=${auth}`);
}
test('segredo certo passa (controle dos casos 401)', async () => {
  falso(200, { ok: true, id: 1 });
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(r.code, 200); assert.equal(chamadas.length, 1);
});
test('401 sem header', async () => { await esperar401(null); });
test('401 segredo errado com o MESMO tamanho (chega ao timingSafeEqual)', async () => {
  const errado = 'segredo-de-testX';
  assert.equal(errado.length, SEGREDO.length); assert.notEqual(errado, SEGREDO);
  await esperar401(`Bearer ${errado}`);
});
test('401 segredo errado de outro tamanho', async () => {
  await esperar401('Bearer errado-errado-x');
  await esperar401('Bearer x');
});
test('401 sem o prefixo Bearer (so o segredo) ou com outro esquema', async () => {
  await esperar401(SEGREDO);
  await esperar401(`Basic ${SEGREDO}`);
  await esperar401(`bearer ${SEGREDO}`);
  await esperar401(`Token: ${SEGREDO}`); // 7 caracteres antes do segredo, como 'Bearer '
});
test('401 com variavel SINCRONIZACAO_SEGREDO ausente', async () => {
  delete process.env.SINCRONIZACAO_SEGREDO;
  await esperar401('Bearer ');
  await esperar401(`Bearer ${SEGREDO}`);
});
test('400 JSON invalido e acao desconhecida', async () => {
  let r = res(); await handler(req('{nao json'), r);
  assert.equal(r.code, 400); assert.equal(r.body.codigo, 'JSON_INVALIDO');
  r = res(); await handler(req({ acao: 'apagar' }), r);
  assert.equal(r.code, 400); assert.equal(r.body.codigo, 'ACAO_INVALIDA');
  r = res(); await handler(req({ acao: 'lote', id: 1 }), r);
  assert.equal(r.code, 400); assert.equal(r.body.codigo, 'LINHAS_INVALIDAS');
});
test('corpo string valido e aceito', async () => {
  falso(200, { ok: true, id: 1 });
  const r = res(); await handler(req(JSON.stringify(INICIAR)), r);
  assert.equal(r.code, 200);
});
test('limite exato: 500 linhas -> 200 e repassa as 500', async () => {
  falso(200, { ok: true, recebidas: 500 });
  const r = res(); await handler(req({ acao: 'lote', id: 1, linhas: new Array(500).fill({}) }), r);
  assert.equal(r.code, 200);
  assert.equal(chamadas.length, 1);
  assert.equal(JSON.parse(chamadas[0].opts.body).p.linhas.length, 500);
});
test('413 com 501 linhas, sem chamar o banco', async () => {
  falso(200, { ok: true });
  const r = res(); await handler(req({ acao: 'lote', id: 1, linhas: new Array(501).fill({}) }), r);
  assert.equal(r.code, 413); assert.deepEqual(r.body, { ok: false, codigo: 'LOTE_GRANDE' });
  assert.equal(chamadas.length, 0);
});
test('500 CONFIGURACAO sem variaveis do Supabase', async () => {
  delete process.env.SUPABASE_URL;
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(r.code, 500); assert.equal(r.body.codigo, 'CONFIGURACAO');
});
test('iniciar: URL, body e headers (chave sb_secret_ sem Authorization)', async () => {
  falso(200, { ok: true, id: 7 });
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(r.code, 200); assert.deepEqual(r.body, { ok: true, id: 7 });
  const c = chamadas[0];
  assert.ok(c.url.endsWith('/rest/v1/rpc/prog_sinc_iniciar'));
  assert.deepEqual(JSON.parse(c.opts.body), { p: { cabecalho: ['A'], total_linhas: 2, origem: 'teste' } });
  assert.equal(c.opts.headers.apikey, 'sb_secret_teste');
  assert.equal(c.opts.headers.Authorization, undefined);
});
test('chave JWT (eyJ) vai tambem no Authorization', async () => {
  process.env.SUPABASE_CHAVE_SECRETA = 'eyJteste';
  falso(200, { ok: true, id: 7 });
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(chamadas[0].opts.headers.Authorization, 'Bearer eyJteste');
  assert.equal(chamadas[0].opts.headers.apikey, 'eyJteste');
});
test('CABECALHO_DIFERENTE 422 e EM_ANDAMENTO 409 (corpo do banco repassado)', async () => {
  for (const [codigo, st] of [['CABECALHO_DIFERENTE', 422], ['EM_ANDAMENTO', 409]]) {
    const corpo = { ok: false, codigo, mensagem: `msg ${codigo}` };
    falso(200, corpo);
    const r = res(); await handler(req(INICIAR), r);
    assert.equal(r.code, st); assert.deepEqual(r.body, corpo);
  }
});
test('SINCRONIZACAO_INVALIDA -> 400 com o codigo do banco', async () => {
  const corpo = { ok: false, codigo: 'SINCRONIZACAO_INVALIDA', mensagem: 'id inexistente' };
  falso(200, corpo);
  const r = res(); await handler(req({ acao: 'concluir', id: 99 }), r);
  assert.equal(r.code, 400); assert.deepEqual(r.body, corpo);
});
test('ok:false com codigo desconhecido -> 400 repassando o codigo (distinto de SINCRONIZACAO_INVALIDA)', async () => {
  const corpo = { ok: false, codigo: 'CODIGO_NOVO_QUALQUER', mensagem: 'outro' };
  falso(200, corpo);
  const r = res(); await handler(req({ acao: 'concluir', id: 99 }), r);
  assert.equal(r.code, 400); assert.deepEqual(r.body, corpo);
  assert.notEqual(r.body.codigo, 'SINCRONIZACAO_INVALIDA');
});
test('resposta 2xx do banco sem o campo ok -> 502 FALHA_BANCO (contrato exige ok)', async () => {
  for (const corpo of [{ id: 7 }, { ok: 'true' }, { ok: 1 }]) {
    falso(200, corpo);
    const r = res(); await handler(req(INICIAR), r);
    assert.equal(r.code, 502, JSON.stringify(corpo));
    assert.deepEqual(r.body, { ok: false, codigo: 'FALHA_BANCO', mensagem: 'Falha ao gravar no banco' });
  }
});
test('lote e concluir chamam a funcao certa', async () => {
  falso(200, { ok: true });
  await handler(req({ acao: 'lote', id: 1, linhas: [] }), res());
  await handler(req({ acao: 'concluir', id: 1 }), res());
  assert.ok(chamadas[0].url.endsWith('/prog_sinc_lote'));
  assert.ok(chamadas[1].url.endsWith('/prog_sinc_concluir'));
  assert.deepEqual(JSON.parse(chamadas[1].opts.body), { p: { id: 1 } });
});
test('fetch 500 -> 502 sem vazar segredo nem chave', async () => {
  falso(500, { code: 'XX000', message: `erro com sb_secret_teste e ${SEGREDO}`, hint: 'sb_secret_teste' });
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(r.code, 502);
  assert.deepEqual(r.body, { ok: false, codigo: 'FALHA_BANCO', mensagem: 'Falha ao gravar no banco' });
  const log = JSON.stringify(erros) + JSON.stringify(r.body);
  assert.ok(erros.length > 0);
  assert.ok(!log.includes('sb_secret_teste')); assert.ok(!log.includes(SEGREDO));
  assert.ok(log.includes('500') && log.includes('XX000'));
});
test('excecao do fetch -> 502 sem vazar', async () => {
  globalThis.fetch = async () => { throw new Error('falha com sb_secret_teste'); };
  const r = res(); await handler(req(INICIAR), r);
  assert.equal(r.code, 502);
  assert.ok(!JSON.stringify(erros).includes('sb_secret_teste'));
});
