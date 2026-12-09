import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { carregar } from './carregar.mjs';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const gab = JSON.parse(fs.readFileSync(path.join(RAIZ, 'testes', 'gabarito.json'), 'utf8'));
// cenarios.json é lido só para garantir que o gabarito cobre todos os cenários.
const cen = JSON.parse(fs.readFileSync(path.join(RAIZ, 'testes', 'cenarios.json'), 'utf8'));

const ctx = carregar([
  'web/js/formato.js',
  'web/js/periodo.js',
  'web/ficticio/dados_ficticios.js',
  'web/js/metricas.js'
]);
const M = ctx.PAINEL.metricas;
const dados = ctx.DADOS_FICTICIOS;

function igual(cenario, chave, obtido, esperado) {
  const rot = `cenário '${cenario}', chave '${chave}'`;
  if (typeof esperado === 'number' && !Number.isInteger(esperado)) {
    assert.ok(typeof obtido === 'number' && Math.abs(obtido - esperado) <= 1e-9, `${rot}: obtido ${obtido}, esperado ${esperado}`);
  } else if (esperado === null) {
    assert.ok(obtido === null, `${rot}: obtido ${obtido}, esperado null`);
  } else {
    assert.equal(obtido, esperado, rot);
  }
}

function compObj(cenario, chave, obtido, esperado) {
  assert.ok(obtido && typeof obtido === 'object', `cenário '${cenario}', chave '${chave}': ausente`);
  for (const k of Object.keys(esperado)) igual(cenario, `${chave}.${k}`, obtido[k], esperado[k]);
}

function compLista(cenario, chave, obtido, esperado) {
  assert.equal(obtido.length, esperado.length, `cenário '${cenario}', chave '${chave}': tamanho ${obtido.length} ≠ ${esperado.length}`);
  esperado.forEach((e, i) => compObj(cenario, `${chave}[${i}]`, obtido[i], e));
}

test('gabarito cobre todos os cenários', () => {
  assert.deepEqual(gab.cenarios.map((c) => c.nome), cen.cenarios.map((c) => c.nome));
  assert.equal(gab.cenarios.length, 12);
});

for (const g of gab.cenarios) {
  test(`cenário ${g.nome}`, () => {
    const r = JSON.parse(JSON.stringify(M.calcular(dados, g.filtros))); // sai do realm do vm
    const n = g.nome;
    compObj(n, 'periodo', r.periodo, g.periodo);
    compObj(n, 'anterior', r.anterior, g.anterior);
    compObj(n, 'indicadores', r.indicadores, g.indicadores);
    compObj(n, 'indicadores_anterior', r.indicadores_anterior, g.indicadores_anterior);
    assert.deepEqual(Object.keys(r.status_por_dia), Object.keys(g.status_por_dia), `cenário '${n}', chave 'status_por_dia': dias`);
    for (const d of Object.keys(g.status_por_dia)) compObj(n, `status_por_dia.${d}`, r.status_por_dia[d], g.status_por_dia[d]);
    compLista(n, 'motivos', r.motivos, g.motivos);
    compLista(n, 'aderencia_fiscal', r.aderencia_fiscal, g.aderencia_fiscal);
    compLista(n, 'equipes', r.equipes, g.equipes);
    compObj(n, 'equipes_total', r.equipes_total, g.equipes_total);
    assert.deepEqual(r.pendentes.map((l) => l.id), g.pendentes, `cenário '${n}', chave 'pendentes'`);
    assert.deepEqual(r.fora_programacao.map((l) => l.id), g.fora_programacao, `cenário '${n}', chave 'fora_programacao'`);
    assert.deepEqual(r.filtros, g.filtros, `cenário '${n}', chave 'filtros'`);
  });
}

test("cenário 'vazio': aderência e cobertura null, sem NaN", () => {
  const g = gab.cenarios.find((c) => c.nome === 'vazio');
  const r = M.calcular(dados, g.filtros);
  assert.equal(r.indicadores.aderencia, null);
  assert.equal(r.indicadores.cobertura, null);
  assert.equal(r.equipes_total.aderencia, null);
});

test('ROTULOS e opcoes', () => {
  assert.equal(M.ROTULOS.nao_executada, 'Não executada');
  const o = M.opcoes(dados);
  assert.equal(o.fiscais[o.fiscais.length - 1].nome, 'Sem fiscal');
  assert.equal(o.status.length, 5);
  assert.equal(o.motivos.length, 10);
  assert.deepEqual(o.equipes, o.equipes.slice().sort());
});
