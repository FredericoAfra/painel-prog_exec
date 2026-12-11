import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const F = carregar(['web/js/formato.js']).PAINEL.formato;

test('int', () => {
  assert.equal(F.int(1234), '1.234');
  assert.equal(F.int(0), '0');
  assert.equal(F.int(1234567), '1.234.567');
});
test('pct e num1', () => {
  assert.equal(F.pct(70), '70,0%');
  assert.equal(F.pct(93.04), '93,0%');
  assert.equal(F.pct(null), '—');
  assert.equal(F.pct(NaN), '—');
  assert.equal(F.pct(Infinity), '—');
  assert.equal(F.num1(70), '70,0');
});
test('datas', () => {
  assert.equal(F.data('2026-12-09'), '09/12/2026');
  assert.equal(F.dataHora('2026-12-09T10:00:00-03:00'), '09/12/2026 10:00');
  assert.equal(F.diaMes('2026-12-09'), '09/12');
});
test('dif e pp', () => {
  assert.equal(F.dif(5), '+5');
  assert.equal(F.dif(-5), '\u22125');
  assert.equal(F.dif(0), '0');
  assert.equal(F.pp(2.3), '+2,3 p.p.');
  assert.equal(F.pp(-0.4), '\u22120,4 p.p.');
  assert.equal(F.pp(0), '0,0 p.p.');
});
test('esc', () => {
  assert.equal(F.esc('<a href="x">&\'</a>'), '&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;');
});

test('dif e pp nunca exibem sinal de zero', () => {
  assert.equal(F.dif(0.3), '0');
  assert.equal(F.dif(-0.3), '0');
  assert.equal(F.dif(-0.5 + 1e-9), '0');
  assert.equal(F.dif(-0.6), '\u22121');
  assert.equal(F.dif(1.2), '+1');
  assert.equal(F.pp(-0.04), '0,0 p.p.');
  assert.equal(F.pp(0.04), '0,0 p.p.');
  assert.equal(F.pp(-0.06), '\u22120,1 p.p.');
});

test('indicadores: chip neutro quando o valor exibido arredonda para zero', () => {
  const c = carregar(['web/js/formato.js', 'web/js/secoes/indicadores.js']);
  const mk = (atual, ant) => ({
    indicadores: { programadas: 10, executadas: 5, parciais: 0, nao_executadas: 0, sem_justificativa: 0, aguardando: 0, aderencia: atual, cobertura: 50 },
    indicadores_anterior: { programadas: 10, executadas: 5, parciais: 0, nao_executadas: 0, sem_justificativa: 0, aguardando: 0, aderencia: ant, cobertura: 50 },
    anterior: { inicio: '2026-11-01', fim: '2026-11-07', dias: ['2026-11-01', '2026-11-07'] },
  });
  const el = { innerHTML: '' };
  c.PAINEL.secoes.indicadores.render(el, mk(70.02, 70));
  const chip = (chave) => new RegExp('ind-chip--(\\w+)"[^>]*data-ref="ind\\.' + chave + '\\.ant"').exec(el.innerHTML)[1];
  assert.equal(chip('aderencia'), 'neu');
  c.PAINEL.secoes.indicadores.render(el, mk(75, 70));
  assert.equal(chip('aderencia'), 'ok');
});
