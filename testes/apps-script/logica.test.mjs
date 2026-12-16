import { test } from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const ctx = { console };
vm.createContext(ctx);
const arq = path.join(RAIZ, 'apps-script', 'Logica.gs');
// 'var' no topo do script vira propriedade do contexto; function também.
vm.runInContext(fs.readFileSync(arq, 'utf8'), ctx, { filename: arq });
const L = ctx;

const CAB = ['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP', 'DESCRIÇÃO ', 'LOCALIDADE ', 'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];
const falso = (v, fuso, fmt) => `fmt(${fmt},${fuso})`;

test('cabeçalho na linha 2 com espaços no fim', () => {
  const display = [['Programação', '', ''], CAB, ['10/12/2026']];
  const c = L.localizarCabecalho(display);
  assert.equal(c.linhaIndice, 1);
  assert.equal(c.nomes[7], 'DESCRIÇÃO');
  assert.equal(c.nomes[8], 'LOCALIDADE');
  assert.equal(c.nomes.length, 12);
});

test('cabeçalho: vazias do fim saem; ausente → null', () => {
  const c = L.localizarCabecalho([[...CAB, '', ' ']]);
  assert.equal(c.nomes.length, 12);
  assert.equal(L.localizarCabecalho([['A', 'B'], ['x', 'y']]), null);
});

test('COLUNAS_ESPERADAS tem as 12 colunas', () => {
  assert.equal(L.COLUNAS_ESPERADAS.length, 12);
  assert.equal(L.COLUNAS_ESPERADAS[5], 'INTERVENÇAO');
});

test('dataIso', () => {
  assert.equal(L.dataIso('5/1/2026', 'America/Belem', falso), '2026-01-05');
  assert.equal(L.dataIso('05/01/2026', 'America/Belem', falso), '2026-01-05');
  assert.equal(L.dataIso('2026-12-10', 'America/Belem', falso), '2026-12-10');
  assert.equal(L.dataIso('amanhã', 'America/Belem', falso), 'amanhã');
  assert.equal(L.dataIso(new Date(2026, 11, 10), 'America/Belem', falso), 'fmt(yyyy-MM-dd,America/Belem)');
});

test('montarLinhas ignora vazias e numera linhas', () => {
  const cab = L.localizarCabecalho([['x'], CAB]);
  const mk = (data, nota, equipe) => ['', '', nota, '', '', '', '', ' desc ', ' loc ', equipe, '', ''].map((v, i) => (i === 0 ? data : v));
  const display = [['x'], CAB, mk('10/12/2026', '90001234 ', ' EQ 01'), new Array(12).fill(' '), mk('11/12/2026', '90001235', 'EQ 02')];
  const valores = display.map(l => l.slice());
  valores[2][0] = '10/12/2026';
  const r = L.montarLinhas(valores, display, cab, 'America/Belem', falso);
  assert.equal(r.vazias, 1);
  assert.equal(r.linhas.length, 2);
  assert.equal(r.linhas[0].linha, 3);
  assert.equal(r.linhas[0].data, '2026-12-10');
  assert.equal(r.linhas[0].equipe, 'EQ 01');
  assert.equal(r.linhas[0].nota, '90001234');
  assert.equal(r.linhas[0].colunas['DESCRIÇÃO'], 'desc');
  assert.equal(r.linhas[0].colunas['LOCALIDADE'], 'loc');
  assert.equal(r.linhas[1].linha, 5);
});

test('lotes de 500', () => {
  const l = Array.from({ length: 1201 }, (_, i) => i);
  assert.deepEqual([...L.lotes(l)].map(x => x.length), [500, 500, 201]);
  assert.equal(L.lotes([], 500).length, 0);
});

test('assinaturaErros é estável', () => {
  const a = [{ codigo: 'NOTA_INVALIDA', linha: 9 }, { codigo: 'DATA_INVALIDA', linha: 12 }, { codigo: 'DATA_INVALIDA', linha: 3 }];
  assert.equal(L.assinaturaErros(a), 'DATA_INVALIDA|3;DATA_INVALIDA|12;NOTA_INVALIDA|9');
  assert.equal(L.assinaturaErros([...a].reverse()), L.assinaturaErros(a));
});

test('deveEnviarEmail', () => {
  const r = { status: 'ok_com_erros', erros_lista: [{ codigo: 'EQUIPE_DESCONHECIDA', linha: 4, mensagem: 'm' }] };
  const p = L.deveEnviarEmail(r, '');
  assert.equal(p.enviar, true);
  assert.equal(L.deveEnviarEmail(r, p.assinatura).enviar, false);
  const r2 = { status: 'ok_com_erros', erros_lista: [...r.erros_lista, { codigo: 'NOTA_INVALIDA', linha: 7, mensagem: 'm' }] };
  assert.equal(L.deveEnviarEmail(r2, p.assinatura).enviar, true);
  for (const st of ['erro', 'incompleta', 'remocao_bloqueada']) {
    assert.equal(L.deveEnviarEmail({ status: st }, 'x').enviar, true);
    assert.equal(L.deveEnviarEmail({ status: st }, '').enviar, true);
  }
  assert.equal(L.deveEnviarEmail({ codigo: 'CABECALHO_DIFERENTE' }, 'x').enviar, true);
  assert.equal(L.deveEnviarEmail({ codigo: 'EM_ANDAMENTO' }, 'x').enviar, true);
  const ok = L.deveEnviarEmail({ status: 'ok', avisos: 3 }, 'x');
  assert.equal(ok.enviar, false);
  assert.equal(ok.assinatura, '');
});

test('deveEnviarEmail: lista cortada em 50 → erro novo além dos 50 muda a assinatura pelo total', () => {
  const lista50 = Array.from({ length: 50 }, (_, i) => ({ codigo: 'EQUIPE_DESCONHECIDA', linha: i + 3, mensagem: 'm' }));
  const r60 = { status: 'ok_com_erros', erros: 60, erros_lista: lista50 };
  const p = L.deveEnviarEmail(r60, '');
  assert.equal(p.enviar, true);
  assert.equal(L.deveEnviarEmail(r60, p.assinatura).enviar, false); // mesmo conjunto: não repete
  // Erro novo na linha 500 (fora dos 50 devolvidos): a lista é a mesma, o total sobe → e-mail.
  const r61 = { status: 'ok_com_erros', erros: 61, erros_lista: [...lista50].reverse() };
  const q = L.deveEnviarEmail(r61, p.assinatura);
  assert.equal(q.enviar, true);
  assert.notEqual(q.assinatura, p.assinatura);
  // Ordem estável: a mesma lista em outra ordem dá a mesma assinatura.
  assert.equal(L.deveEnviarEmail({ ...r61, erros_lista: lista50 }, q.assinatura).enviar, false);
  // Lista completa (total = tamanho da lista ou sem total): assinatura igual à de antes, sem o total.
  const pequena = [{ codigo: 'NOTA_INVALIDA', linha: 9, mensagem: 'm' }, { codigo: 'DATA_INVALIDA', linha: 3, mensagem: 'm' }];
  assert.equal(L.deveEnviarEmail({ status: 'ok_com_erros', erros: 2, erros_lista: pequena }, '').assinatura,
    'DATA_INVALIDA|3;NOTA_INVALIDA|9');
  assert.equal(L.deveEnviarEmail({ status: 'ok_com_erros', erros_lista: pequena }, '').assinatura,
    'DATA_INVALIDA|3;NOTA_INVALIDA|9');
});

test('deveEnviarEmail: falha de envio (não 2xx) envia sempre', () => {
  const f = { falhaEnvio: { http: 401, codigo: 'NAO_AUTORIZADO' } };
  assert.equal(L.deveEnviarEmail(f, '').enviar, true);
  assert.equal(L.deveEnviarEmail(f, 'DATA_INVALIDA|3').enviar, true);
  assert.equal(L.deveEnviarEmail({ ...f, status: 'ok' }, '').enviar, true);
  const t = L.textoEmail({ falhaEnvio: true, codigo: 'NAO_AUTORIZADO' }, 'https://x.test');
  assert.match(t.assunto, /falhou \(NAO_AUTORIZADO\)/);
});

test('textoEmail', () => {
  const lista = Array.from({ length: 25 }, (_, i) => ({ codigo: 'DATA_INVALIDA', linha: i + 3, mensagem: 'ruim' }));
  const t = L.textoEmail({ status: 'ok_com_erros', erros: 25, erros_lista: lista }, 'https://painel.test');
  assert.equal(t.assunto, 'Programação: sincronização com 25 erro(s)');
  assert.equal(t.corpo.split('\n').filter(l => l.startsWith('Linha ')).length, 20);
  assert.match(t.corpo, /Linha 3 — DATA_INVALIDA — ruim/);
  assert.match(t.corpo, /https:\/\/painel\.test/);
  const f = L.textoEmail({ status: 'erro' }, '');
  assert.equal(f.assunto, 'Programação: sincronização falhou (erro)');
  assert.ok(!f.corpo.includes('http'));
});

test('textoEmail e assinaturaErros: erro sem linha (null, 0 ou ausente) sai como Geral, sem "null"', () => {
  const lista = [
    { codigo: 'SINCRONIZACAO_INCOMPLETA', linha: null, mensagem: 'Recebidas 4 de 10' },
    { codigo: 'REMOCAO_EM_MASSA', linha: 0, mensagem: 'marcaria 25 de 100' },
    { codigo: 'FALHA_X', mensagem: 'sem campo linha' },
    { codigo: 'DATA_INVALIDA', linha: 7, mensagem: 'ruim' },
  ];
  const t = L.textoEmail({ status: 'incompleta', erros_lista: lista }, '');
  const corpo = t.corpo.split('\n');
  assert.ok(corpo.includes('Geral — SINCRONIZACAO_INCOMPLETA — Recebidas 4 de 10'), t.corpo);
  assert.ok(corpo.includes('Geral — REMOCAO_EM_MASSA — marcaria 25 de 100'), t.corpo);
  assert.ok(corpo.includes('Geral — FALHA_X — sem campo linha'), t.corpo);
  assert.ok(corpo.includes('Linha 7 — DATA_INVALIDA — ruim'), t.corpo);
  assert.doesNotMatch(t.corpo, /null|undefined|Linha 0/);

  const ass = L.assinaturaErros(lista);
  assert.equal(ass, 'DATA_INVALIDA|7;FALHA_X|;REMOCAO_EM_MASSA|;SINCRONIZACAO_INCOMPLETA|');
  assert.doesNotMatch(ass, /null|undefined|NaN/);
  // Estável em qualquer ordem, com geral e com linha do mesmo código (geral primeiro).
  const misto = [{ codigo: 'X', linha: 5 }, { codigo: 'X', linha: null }, { codigo: 'X', linha: 2 }];
  assert.equal(L.assinaturaErros(misto), 'X|;X|2;X|5');
  assert.equal(L.assinaturaErros([...misto].reverse()), 'X|;X|2;X|5');
  assert.equal(L.assinaturaErros([misto[2], misto[0], misto[1]]), 'X|;X|2;X|5');
});

test('textoEmail: remocao_bloqueada com quarentena mostra a quantidade; sem quarentena (0, ausente, lixo) não mostra', () => {
  const lista = [{ codigo: 'REMOCAO_EM_MASSA', linha: null, mensagem: 'marcaria 100 de 100' }];
  const t = L.textoEmail({ status: 'remocao_bloqueada', quarentena: 900, erros_lista: lista }, '');
  assert.match(t.assunto, /remocao_bloqueada/);
  assert.match(t.corpo, /^Quarentena: 900 linha\(s\) desta sincronização \(aba trocada\?\) ficam em quarentena: marcadas como removidas e fora do painel até a aba certa voltar/m);
  for (const q of [0, undefined, null, 'x']) {
    assert.doesNotMatch(L.textoEmail({ status: 'remocao_bloqueada', quarentena: q, erros_lista: lista }, '').corpo, /Quarentena/);
  }
});

test('abaNaoEncontrada: cita a aba procurada e as existentes (até 30)', () => {
  const m = L.abaNaoEncontrada('PROG_OBRA_EXPS', ['Resumo', 'Planilha1']);
  assert.match(m, /Aba "PROG_OBRA_EXPS" não encontrada/);
  assert.match(m, /Abas existentes: "Resumo", "Planilha1"\./);
  assert.match(m, /Nada foi enviado ao banco/);
  assert.match(L.abaNaoEncontrada('X', []), /Abas existentes: nenhuma\./);
  const muitas = Array.from({ length: 32 }, (_, i) => 'A' + i);
  const m2 = L.abaNaoEncontrada('X', muitas);
  assert.match(m2, /"A29" e mais 2\./);
  assert.doesNotMatch(m2, /"A30"/);
});
