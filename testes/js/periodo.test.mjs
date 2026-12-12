import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { carregar } from './carregar.mjs';

const P = carregar(['web/js/periodo.js']).PAINEL.periodo;
const REF = '2026-12-09T10:00:00-03:00';

// 'ativos' = dias com programação ou apontamento (D20). Padrão: seg–sáb entre 02/11 e 09/12/2026 (domingo sem atividade).
function proximo(d) { return new Date(Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10) + 1)).toISOString().slice(0, 10); }
function util(ini, fim) {
  const out = [];
  for (let d = ini; d <= fim; d = proximo(d)) {
    if (new Date(Date.UTC(+d.slice(0, 4), +d.slice(5, 7) - 1, +d.slice(8, 10))).getUTCDay() !== 0) out.push(d);
  }
  return out;
}
const ATIVOS = util('2026-11-02', '2026-12-09');

function caso(filtros, ref, ini, fim, anteriorDias, ativos = ATIVOS) {
  const r = P.resolver(filtros, ref);
  assert.equal(r.inicio, ini);
  assert.equal(r.fim, fim);
  const a = P.anterior(r, ativos);
  assert.deepEqual(Array.from(a.dias), anteriorDias);
  assert.equal(a.inicio, anteriorDias.length ? anteriorDias[0] : null);
  assert.equal(a.fim, anteriorDias.length ? anteriorDias[anteriorDias.length - 1] : null);
  return r;
}

test('hojeDe', () => assert.equal(P.hojeDe(REF), '2026-12-09'));
test('hoje: o último dia com atividade antes (quarta compara com terça)', () => {
  const r = caso({ p: 'hoje' }, REF, '2026-12-09', '2026-12-09', ['2026-12-08']);
  assert.equal(r.rotulo, 'Hoje 09/12/2026');
});
test('hoje na segunda: pula o domingo vazio e compara com o sábado (D20)', () =>
  caso({ p: 'hoje' }, '2026-12-07T10:00:00-03:00', '2026-12-07', '2026-12-07', ['2026-12-05'], util('2026-11-02', '2026-12-07')));
test('hoje na segunda: se o domingo teve apontamento, compara com o domingo (D20)', () =>
  caso({ p: 'hoje' }, '2026-12-07T10:00:00-03:00', '2026-12-07', '2026-12-07', ['2026-12-06'], util('2026-11-02', '2026-12-07').concat(['2026-12-06']).sort()));
test('ontem', () => caso({ p: 'ontem' }, REF, '2026-12-08', '2026-12-08', ['2026-12-07']));
test('semana: os primeiros N dias com atividade da semana anterior (N = 3 dias de 07–09/12)', () => {
  const r = caso({ p: 'semana' }, REF, '2026-12-07', '2026-12-09', ['2026-11-30', '2026-12-01', '2026-12-02']);
  assert.equal(r.rotulo, 'Semana 07/12/2026 a 09/12/2026');
});
test('semana com 7 dias de atividade (domingo também) compara com os 7 da anterior', () => {
  const ativos = util('2026-11-02', '2026-12-13').concat(['2026-12-06', '2026-12-13']).sort();
  caso({ p: 'semana' }, '2026-12-13T10:00:00-03:00', '2026-12-07', '2026-12-13',
    ['2026-11-30', '2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06'], ativos);
});
test('mes: os primeiros N dias com atividade do mês anterior (8 dias de 01–09/12)', () =>
  caso({ p: 'mes' }, REF, '2026-12-01', '2026-12-09',
    ['2026-11-02', '2026-11-03', '2026-11-04', '2026-11-05', '2026-11-06', '2026-11-07', '2026-11-09', '2026-11-10']));
test('mes em janeiro volta ao ano anterior', () =>
  caso({ p: 'mes' }, '2026-01-15T10:00:00-03:00', '2026-01-01', '2026-01-15', ['2025-12-01', '2025-12-02'], ['2025-12-01', '2025-12-02', '2025-12-03', '2026-01-02', '2026-01-05']));
test('personalizado: os N dias com atividade imediatamente antes do início', () =>
  caso({ p: 'pers', ini: '2026-11-16', fim: '2026-11-21' }, REF, '2026-11-16', '2026-11-21',
    ['2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14']));
test('personalizado: fim cortado na referência e ini > fim troca', () => {
  caso({ p: 'pers', ini: '2026-12-05', fim: '2026-12-20' }, REF, '2026-12-05', '2026-12-09', ['2026-12-01', '2026-12-02', '2026-12-03', '2026-12-04']);
  caso({ p: 'pers', ini: '2026-11-21', fim: '2026-11-16' }, REF, '2026-11-16', '2026-11-21',
    ['2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12', '2026-11-13', '2026-11-14']);
});
test('sem atividade antes (ou no período): anterior vazio, inicio/fim null', () => {
  caso({ p: 'pers', ini: '2026-11-02', fim: '2026-11-07' }, REF, '2026-11-02', '2026-11-07', []);
  caso({ p: 'hoje' }, REF, '2026-12-09', '2026-12-09', [], ['2026-12-09']);
});
test('dias', () => {
  assert.deepEqual(Array.from(P.dias('2026-02-27', '2026-03-02')), ['2026-02-27', '2026-02-28', '2026-03-01', '2026-03-02']);
  assert.equal(P.dias('2026-12-09', '2026-12-09').length, 1);
});
test('periodo.js não usa new Date com string local', () => {
  const src = fs.readFileSync(new URL('../../web/js/periodo.js', import.meta.url), 'utf8');
  assert.equal(/new Date\(\s*['"`]/.test(src), false);
  assert.equal(/new Date\(\s*(iso|hoje|ref|inicio|fim)\w*\s*\)/.test(src), false);
});
