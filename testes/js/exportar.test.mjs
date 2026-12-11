import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { carregar } from './carregar.mjs';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const gab = JSON.parse(fs.readFileSync(path.join(RAIZ, 'testes', 'gabarito.json'), 'utf8'));
const cen = gab.cenarios.find((c) => c.nome === 'f2-chuva');

const ctx = carregar([
  'web/vendor/sheetjs/xlsx.full.min.js',
  'web/js/formato.js',
  'web/js/periodo.js',
  'web/ficticio/dados_ficticios.js',
  'web/js/metricas.js',
  'web/js/estado.js',
  'web/js/exportar.js',
  'web/js/secoes/tabela_equipes.js'
]);
const P = ctx.PAINEL;
const X = ctx.XLSX;

// Captura a definição passada a PAINEL.tabela.render pela seção real.
let def = null;
P.tabela = { render: (el, d) => { def = d; } };
const estado = Object.assign({ p: 'semana', ini: null, fim: null, fis: null, eq: null, st: null, mot: null, det: null }, cen.filtros);
const resultado = P.metricas.calcular(ctx.DADOS_FICTICIOS, estado);
const el = { innerHTML: '', querySelector: () => ({}) };
P.secoes.tabela_equipes.render(el, resultado, { dados: ctx.DADOS_FICTICIOS, estado, acoes: {} });
const tab = P.exportar.dados(def, def.linhas);

test('CSV: BOM, separador, CRLF e total do gabarito', () => {
  const s = P.exportar.csv(tab);
  assert.equal(s.charCodeAt(0), 0xFEFF);
  const linhas = s.slice(1).split('\r\n');
  assert.equal(linhas[0], 'Equipe;Fiscal;Programadas;Executadas;Parciais;Não executadas;Sem retorno;Aderência (%)');
  assert.equal(linhas.length, def.linhas.length + 3); // cabeçalho + linhas + total + vazio final
  const total = linhas[linhas.length - 2].split(';');
  assert.equal(total[0], 'Total');
  assert.equal(Number(total[5]), cen.equipes_total.nao_executadas);
  assert.equal(Number(total[2]), cen.equipes_total.programadas);
  assert.equal(total[7], cen.equipes_total.aderencia.toFixed(1).replace('.', ','));
});

test('CSV: escape, vírgula decimal, inteiros sem milhar e neutralização de fórmula', () => {
  const t = { cabecalho: ['a', 'b', 'c', 'd', 'e'], tipos: ['texto', 'inteiro', 'pct', 'texto', 'texto'],
    linhas: [['=1+1', 1234567, 70, 'x;y "z"', '+cmd|calc'], ['-2', null, 93.04, '@SUM(A1)', 'ação\nlinha']] };
  const s = P.exportar.csv(t).slice(1);
  assert.equal(s, "a;b;c;d;e\r\n'=1+1;1234567;70,0;\"x;y \"\"z\"\"\";'+cmd|calc\r\n'-2;;93,0;'@SUM(A1);\"ação\nlinha\"\r\n");
});

test('dados: datas dd/mm/aaaa, pct arredondado, nulos vazios', () => {
  const d = P.exportar.dados({ colunas: [{ chave: 'd', rotulo: 'Data', tipo: 'data' }, { chave: 'p', rotulo: 'Aderência %', tipo: 'pct' }, { chave: 'x', rotulo: 'X', tipo: 'texto' }],
    linhas: [] }, [{ d: '2026-12-07', p: 49.96, x: null }]);
  assert.deepEqual([...d.cabecalho], ['Data', 'Aderência (%)', 'X']);
  assert.deepEqual([...d.linhas[0]], ['07/12/2026', 50, null]);
});

test('XLSX: ida e volta com SheetJS, números como números, aba Filtros e texto não vira fórmula', () => {
  const t = Object.assign({}, tab, { linhas: tab.linhas.concat([['=1+1', '=HYPERLINK("x")', 5, 1, 2, 3, 4, 12.5]]) });
  const buf = X.write(P.exportar.xlsx(t, P.exportar.filtrosTexto({ estado, dados: ctx.DADOS_FICTICIOS })), { bookType: 'xlsx', type: 'array' });
  const wb = X.read(buf, { type: 'array' });
  assert.deepEqual([...wb.SheetNames], ['Equipes', 'Filtros']);
  const ws = wb.Sheets.Equipes;
  const n = def.linhas.length;
  const ct = ws['F' + (n + 2)]; // linha de total, coluna Não executadas
  assert.equal(ct.t, 'n');
  assert.equal(ct.v, cen.equipes_total.nao_executadas);
  assert.equal(ws['A' + (n + 2)].v, 'Total');
  const ci = ws['A' + (n + 3)];
  assert.equal(ci.t, 's');
  assert.equal(ci.v, '=1+1');
  assert.equal(ci.f, undefined);
  assert.equal(ws['B' + (n + 3)].f, undefined);
  assert.equal(ws['H' + (n + 2)].v, cen.equipes_total.aderencia);
  const f = X.utils.sheet_to_json(wb.Sheets.Filtros, { header: 1 });
  const m = Object.fromEntries(f);
  assert.equal(m['Período'], '16/11/2026 a 09/12/2026');
  assert.notEqual(m['Fiscal'], 'Todos');
  assert.ok(m['Motivo'].includes('Chuva'));
  assert.equal(m['Dados fictícios'], 'Sim');
});

test('nomes: aba válida (≤31, sem caracteres proibidos) e arquivo com período', () => {
  const wb = P.exportar.xlsx({ nome: 'x', titulo: 'a/b:c*d?e[f]g' + 'x'.repeat(40), cabecalho: ['h'], tipos: ['texto'], linhas: [] }, []);
  assert.ok(wb.SheetNames[0].length <= 31 && !/[\\\/?*\[\]:]/.test(wb.SheetNames[0]));
  assert.equal(P.exportar.nomeArquivo('equipes', { estado, dados: ctx.DADOS_FICTICIOS }, 'csv'), 'execucao_equipes_2026-11-16_a_2026-12-09.csv');
});

test('CSV: fórmula precedida de espaço ou caractere de controle também é neutralizada', () => {
  const t = { cabecalho: ['a', 'b', 'c', 'd'], tipos: ['texto', 'texto', 'texto', 'texto'],
    linhas: [[' =1+1', '\u0001+cmd', '  @SUM(A1)', 'texto normal']] };
  const s = P.exportar.csv(t).slice(1);
  assert.equal(s, "a;b;c;d\r\n' =1+1;'\u0001+cmd;'  @SUM(A1);texto normal\r\n");
});

// ---- baixar(): filtros vêm do ctx validado da seção (def.ctx), não do hash nem de window.DADOS_FICTICIOS ----
function baixarCapturando(formato, defX, linhas, opc) {
  const salvos = [];
  ctx.URL = { createObjectURL: (b) => { salvos.push(b); return 'blob:x'; }, revokeObjectURL: () => {} };
  ctx.Blob = Blob;
  const a = { click() {}, style: {} };
  ctx.document = { createElement: () => a, body: { appendChild() {}, removeChild() {} } };
  ctx.window.location = { hash: '#fis=XX&st=executada&mot=999' }; // hash cru com filtros inválidos: não pode vazar
  ctx.setTimeout = () => 0;
  P.exportar.baixar(formato, defX, linhas, opc);
  return { blob: salvos[0], arquivo: a.download };
}

test('baixar XLSX: aba Filtros usa o ctx da definição (nomes, período, arquivo com datas) e a busca atual', async () => {
  const dx = Object.assign({}, def, { ctx: { dados: ctx.DADOS_FICTICIOS, estado } });
  const r = baixarCapturando('xlsx', dx, def.linhas, { busca: 'alfa' });
  assert.equal(r.arquivo, 'execucao_equipes_2026-11-16_a_2026-12-09.xlsx');
  const wb = X.read(Buffer.from(await r.blob.arrayBuffer()), { type: 'buffer' });
  const m = Object.fromEntries(X.utils.sheet_to_json(wb.Sheets.Filtros, { header: 1 }));
  assert.equal(m['Período'], '16/11/2026 a 09/12/2026');
  assert.notEqual(m['Fiscal'], 'Todos');
  assert.ok(!/^\d+$/.test(m['Fiscal']), 'fiscal pelo nome, não pelo id');
  assert.ok(m['Motivo'].includes('Chuva'));
  assert.equal(m['Busca'], 'alfa');
});

test('baixar XLSX: filtro inválido descartado no estado validado não aparece nos Filtros', async () => {
  const lido = P.estado.ler('#fis=XX&st=executada&mot=999');
  const v = P.estado.valido(lido, ctx.DADOS_FICTICIOS);
  assert.equal(v.estado.fis, null);
  const dx = Object.assign({}, def, { ctx: { dados: ctx.DADOS_FICTICIOS, estado: v.estado } });
  const r = baixarCapturando('xlsx', dx, def.linhas, { busca: '' });
  const wb = X.read(Buffer.from(await r.blob.arrayBuffer()), { type: 'buffer' });
  const m = Object.fromEntries(X.utils.sheet_to_json(wb.Sheets.Filtros, { header: 1 }));
  assert.equal(m['Fiscal'], 'Todos');
  assert.equal(m['Motivo'], 'Todos');
  assert.equal(m['Status'], 'Executada');
  assert.equal(m['Busca'] ?? '', '');
});

test('filtrosTexto: sem ctx não lê window.DADOS_FICTICIOS nem o hash', () => {
  ctx.window.location = { hash: '#fis=1&mot=1' };
  const f = Object.fromEntries(P.exportar.filtrosTexto(undefined, 'x'));
  assert.equal(f['Período'], 'Todos');
  assert.equal(f['Fiscal'], 'Todos');
  assert.equal(f['Busca'], 'x');
  assert.equal(P.exportar.nomeArquivo('t', undefined, 'csv'), 'execucao_t.csv');
});
