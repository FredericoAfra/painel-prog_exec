import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { carregar } from './carregar.mjs';

const P = carregar(['web/js/periodo.js']).PAINEL.periodo;
const REF = '2026-12-09T10:00:00-03:00';

function caso(filtros, ref, ini, fim, aIni, aFim) {
  const r = P.resolver(filtros, ref);
  assert.equal(r.inicio, ini);
  assert.equal(r.fim, fim);
  assert.deepEqual({ ...P.anterior(r) }, { inicio: aIni, fim: aFim });
  return r;
}

test('hojeDe', () => assert.equal(P.hojeDe(REF), '2026-12-09'));
test('hoje', () => {
  const r = caso({ p: 'hoje' }, REF, '2026-12-09', '2026-12-09', '2026-12-08', '2026-12-08');
  assert.equal(r.rotulo, 'Hoje 09/12/2026');
});
test('ontem', () => caso({ p: 'ontem' }, REF, '2026-12-08', '2026-12-08', '2026-12-07', '2026-12-07'));
test('semana', () => {
  const r = caso({ p: 'semana' }, REF, '2026-12-07', '2026-12-09', '2026-11-30', '2026-12-02');
  assert.equal(r.rotulo, 'Semana 07/12/2026 a 09/12/2026');
});
test('semana com referência no domingo', () =>
  caso({ p: 'semana' }, '2026-12-13T10:00:00-03:00', '2026-12-07', '2026-12-13', '2026-11-30', '2026-12-06'));
test('mes', () => caso({ p: 'mes' }, REF, '2026-12-01', '2026-12-09', '2026-11-01', '2026-11-09'));
test('mes limitado ao último dia do mês anterior', () =>
  caso({ p: 'mes' }, '2026-03-31T10:00:00-03:00', '2026-03-01', '2026-03-31', '2026-02-01', '2026-02-28'));
test('mes em janeiro volta ao ano anterior', () =>
  caso({ p: 'mes' }, '2026-01-15T10:00:00-03:00', '2026-01-01', '2026-01-15', '2025-12-01', '2025-12-15'));
test('personalizado', () =>
  caso({ p: 'pers', ini: '2026-11-16', fim: '2026-11-22' }, REF, '2026-11-16', '2026-11-22', '2026-11-09', '2026-11-15'));
test('personalizado: fim cortado na referência e ini > fim troca', () => {
  caso({ p: 'pers', ini: '2026-12-05', fim: '2026-12-20' }, REF, '2026-12-05', '2026-12-09', '2026-11-30', '2026-12-04');
  caso({ p: 'pers', ini: '2026-11-22', fim: '2026-11-16' }, REF, '2026-11-16', '2026-11-22', '2026-11-09', '2026-11-15');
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
