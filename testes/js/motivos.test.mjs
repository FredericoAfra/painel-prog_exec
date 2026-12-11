import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const ctx = carregar(['web/js/formato.js', 'web/js/graficos.js', 'web/js/secoes/motivos.js']);
const P = ctx.PAINEL;
const LONGO = 'Sem desligamento ou autorização da concessionária'; // 49 caracteres (lista do PRD)

test('quebrar: rótulo longo vira 2 linhas sem perder texto nem cortar', () => {
  const ls = P.secoes.motivos.quebrar(LONGO, 35, 2);
  assert.equal(ls.length, 2);
  assert.equal(ls.join(' '), LONGO);
  assert.ok(ls.every((l) => l.length <= 35));
  assert.ok(!ls.join('').includes('…'));
});

test('quebrar: rótulo curto fica em 1 linha; excesso além de 2 linhas é cortado com …', () => {
  assert.deepEqual([...P.secoes.motivos.quebrar('Chuva ou condição climática', 35, 2)], ['Chuva ou condição climática']);
  const ls = P.secoes.motivos.quebrar('palavra '.repeat(12), 20, 2);
  assert.equal(ls.length, 2);
  assert.ok(ls[1].endsWith('…') && ls[1].length <= 20);
});

test('barrasHorizontais: rotuloLinhas gera tspans alinhados à direita e o texto completo segue no title/aria-label', () => {
  const ls = P.secoes.motivos.quebrar(LONGO, 35, 2);
  const svg = P.graficos.barrasHorizontais([{ rotulo: LONGO, rotuloLinhas: ls, valor: 3, texto: '3', titulo: LONGO + ': 3', clicavel: true, acao: { chave: 'mot', valor: 2 } }],
    { larguraRotulo: 300, largura: 640, alturaLinha: 40 });
  assert.equal((svg.match(/<tspan /g) || []).length, 2);
  assert.ok(svg.includes('<tspan x="292">' + ls[0]) && svg.includes('dy="14"'));
  assert.ok(svg.includes('aria-label="' + LONGO + ': 3"'));
});
