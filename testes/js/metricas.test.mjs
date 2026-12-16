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
  } else if (Array.isArray(esperado)) {
    assert.deepEqual(Array.from(obtido), esperado, rot);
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
    igual(n, 'anterior.inicio', r.anterior.inicio, g.anterior.inicio);
    igual(n, 'anterior.fim', r.anterior.fim, g.anterior.fim);
    assert.deepEqual(Array.from(r.anterior.dias), g.anterior.dias, `cenário '${n}', chave 'anterior.dias'`);
    compObj(n, 'indicadores', r.indicadores, g.indicadores);
    compObj(n, 'indicadores_anterior', r.indicadores_anterior, g.indicadores_anterior);
    assert.deepEqual(Object.keys(r.status_por_dia), Object.keys(g.status_por_dia), `cenário '${n}', chave 'status_por_dia': dias`);
    for (const d of Object.keys(g.status_por_dia)) compObj(n, `status_por_dia.${d}`, r.status_por_dia[d], g.status_por_dia[d]);
    compLista(n, 'motivos', r.motivos, g.motivos);
    compLista(n, 'aderencia_fiscal', r.aderencia_fiscal, g.aderencia_fiscal);
    compLista(n, 'equipes', r.equipes, g.equipes);
    compObj(n, 'equipes_total', r.equipes_total, g.equipes_total);
    compLista(n, 'obras', r.obras, g.obras);
    compLista(n, 'ranking.fiscais', r.ranking.fiscais, g.ranking.fiscais);
    compLista(n, 'ranking.equipes', r.ranking.equipes, g.ranking.equipes);
    if (g.ranking.sem_fiscal) compObj(n, 'ranking.sem_fiscal', r.ranking.sem_fiscal, g.ranking.sem_fiscal);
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
  assert.equal(o.status.length, 4); // D20: sem 'Sem retorno'
  assert.equal(o.motivos.length, 11); // 10 motivos + 'Sem justificativa'
  assert.deepEqual({ ...o.motivos[10] }, { id: 'sj', nome: 'Sem justificativa' });
  assert.deepEqual(o.equipes, o.equipes.slice().sort());
});

test('D20: equipes do fiscal (EQ 05 aparece nos dois por causa da troca; Sem fiscal só EQ 24)', () => {
  const f1 = M.equipesDoFiscal(dados, 'F1'), f2 = M.equipesDoFiscal(dados, 'F2');
  assert.ok(f1.includes('EQ 01') && !f1.includes('EQ 24'));
  assert.ok(f1.includes('EQ 05') && f2.includes('EQ 05'));
  assert.deepEqual(Array.from(M.equipesDoFiscal(dados, 'sem')), ['EQ 24']);
  assert.deepEqual(Array.from(M.opcoes(dados, 'F1').equipes), Array.from(f1));
  assert.equal(M.opcoes(dados).equipes.length, 24);
});

test('D20: Aguardando fora do denominador da Aderência (semana 07–09/12: 49 executadas ÷ 66 = 74,2%)', () => {
  const r = M.calcular(dados, { p: 'semana' });
  assert.equal(r.indicadores.programadas, 98);
  assert.equal(r.indicadores.aguardando, 32);
  assert.ok(Math.abs(r.indicadores.aderencia - (49 / 66) * 100) < 1e-9);
});
