import test from 'node:test';
import assert from 'node:assert/strict';
import { carregar } from './carregar.mjs';

const E = carregar(['web/js/estado.js']).PAINEL.estado;

const DADOS = {
  fiscais: [{ id: 'F1', nome: 'Fiscal 1' }, { id: 'F2', nome: 'Fiscal 2' }],
  equipes: [{ prefixo: 'EQ 05' }, { prefixo: 'EQ 24' }],
  motivos: [{ id: 1 }, { id: 10 }],
};

test('vazio: padrão p=semana e demais chaves null', () => {
  const e = E.ler('');
  assert.deepEqual({ ...e }, { p: 'semana', ini: null, fim: null, fis: null, eq: null, st: null, mot: null, det: null, v: null });
  assert.equal(E.escrever(e), '#p=semana');
});

test('período personalizado: ida e volta', () => {
  const hash = '#p=pers&ini=2026-11-16&fim=2026-11-22';
  const e = E.ler(hash);
  assert.equal(e.p, 'pers');
  assert.equal(e.ini, '2026-11-16');
  assert.equal(e.fim, '2026-11-22');
  assert.equal(E.escrever(e), hash);
});

test('fiscal sem e equipe com espaço (encodeURIComponent)', () => {
  const e = E.ler('#fis=sem&eq=EQ%2005');
  assert.equal(e.fis, 'sem');
  assert.equal(e.eq, 'EQ 05');
  assert.equal(E.escrever(e), '#p=semana&fis=sem&eq=EQ%2005');
});

test('alternar motivo duas vezes volta a null', () => {
  let e = E.ler('');
  e = E.alternar(e, 'mot', 1);
  assert.equal(e.mot, 1);
  e = E.alternar(e, 'mot', 1);
  assert.equal(e.mot, null);
});

test('alternar limpa det e limpar mantém só o período', () => {
  let e = E.ler('#p=mes&fis=F1&det=abc');
  e = E.alternar(e, 'st', 'parcial');
  assert.equal(e.det, null);
  const l = E.limpar(E.ler('#p=pers&ini=2026-11-16&fim=2026-11-22&fis=F1&mot=1'));
  assert.deepEqual({ ...l }, { p: 'pers', ini: '2026-11-16', fim: '2026-11-22', fis: null, eq: null, st: null, mot: null, det: null, v: null });
});

test('status inválido xyz é descartado e reportado', () => {
  const r = E.valido(E.ler('#st=xyz&fis=F1'), DADOS);
  assert.equal(r.estado.st, null);
  assert.equal(r.estado.fis, 'F1');
  assert.equal(r.descartados.length, 1);
  assert.equal(r.descartados[0].chave, 'st');
});

test('ini/fim só valem com p=pers (ler e escrever)', () => {
  const e = E.ler('#p=semana&ini=2026-01-01&fim=2026-01-05');
  assert.equal(e.ini, null);
  assert.equal(e.fim, null);
  assert.equal(E.escrever({ ...e, ini: '2026-01-01', fim: '2026-01-05' }), '#p=semana');
});

test('valido descarta ini/fim que não são data AAAA-MM-DD real', () => {
  const r = E.valido(E.ler('#p=pers&ini=lixo&fim=2026-02-30'), DADOS);
  assert.equal(r.estado.ini, null);
  assert.equal(r.estado.fim, null);
  assert.deepEqual([...r.descartados.map((d) => d.chave).sort()], ['fim', 'ini']);
});

test('valido compara motivo tolerando string numérica', () => {
  const r = E.valido({ ...E.ler(''), mot: '10' }, DADOS);
  assert.equal(r.estado.mot, '10');
  assert.equal(r.descartados.length, 0);
  const r2 = E.valido({ ...E.ler(''), mot: '99' }, DADOS);
  assert.equal(r2.estado.mot, null);
});

test('valido normaliza intervalo invertido (ini > fim) trocando ini/fim', () => {
  const r = E.valido(E.ler('#p=pers&ini=2026-12-09&fim=2026-11-16'), DADOS);
  assert.equal(r.estado.ini, '2026-11-16');
  assert.equal(r.estado.fim, '2026-12-09');
  assert.equal(r.normalizado, true);
  assert.equal(E.escrever(r.estado), '#p=pers&ini=2026-11-16&fim=2026-12-09');
  const ok = E.valido(E.ler('#p=pers&ini=2026-11-16&fim=2026-12-09'), DADOS);
  assert.equal(ok.normalizado, false);
});

test('tela (v): só obras|ranking; inválida vira null; escrever omite null; limpar mantém a tela', () => {
  assert.equal(E.ler('#v=obras').v, 'obras');
  assert.equal(E.ler('#v=ranking&fis=F1').v, 'ranking');
  assert.equal(E.ler('#v=execucao').v, null);
  assert.equal(E.ler('#v=xyz').v, null);
  assert.equal(E.escrever(E.ler('#v=obras')), '#p=semana&v=obras');
  assert.ok(E.escrever(E.ler('')).indexOf('v=') < 0);
  const l = E.limpar(E.ler('#v=ranking&fis=F1&eq=EQ%2005'));
  assert.equal(l.v, 'ranking');
  assert.equal(l.fis, null);
  const alt = E.alternar(E.ler('#v=obras'), 'fis', 'F1');
  assert.equal(alt.v, 'obras');
});
