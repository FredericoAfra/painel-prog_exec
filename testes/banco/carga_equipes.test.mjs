// T09 — SQL gerado por scripts/carregar_equipes.py aplicado em banco de teste (dados fictícios).
import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { novoBanco } from './banco.mjs';

const raiz = join(dirname(fileURLToPath(import.meta.url)), '..', '..');
const dir = mkdtempSync(join(tmpdir(), 'carga-equipes-'));
test.after(() => rmSync(dir, { recursive: true, force: true }));

function py(args) {
  const r = spawnSync('python', args, { cwd: raiz, encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  return r.stdout;
}

// Gera o xlsx fictício com o próprio escrever_minimo (importado como módulo, sem rodar do diretório temporário).
const xlsx = join(dir, 'equipes.xlsx');
const sqlArq = join(dir, 'carga.sql');
const gerador = `
import sys; sys.path.insert(0, ${JSON.stringify(raiz)})
from scripts import xlsx_simples
xlsx_simples.escrever_minimo(sys.argv[1], [
  ['EQUIPE','STATUS','FISCAL'],
  ['EQ 01','EM OPERAÇÃO','Fiscal A'],
  ['EQ 02','EM OPERAÇÃO',"Fiscal D'Ávila"],
  ['EQ 03','EM OPERAÇÃO','Fiscal A'],
  ['EQ 04','EM OPERAÇÃO',None],
])`;
writeFileSync(join(dir, 'gerar.py'), gerador, 'utf8');
py([join(dir, 'gerar.py'), xlsx]);
py(['-m', 'scripts.carregar_equipes', '--entrada', xlsx, '--sql', sqlArq]);
const sql = readFileSync(sqlArq, 'utf8');

async function estado(db) {
  const f = await db.query('select count(*)::int n from public.fiscais');
  const v = await db.query(
    `select count(*)::int n, count(*) filter (where inicio = date '2026-06-02' and fim is null)::int ok from public.equipe_fiscal`,
  );
  return { fiscais: f.rows[0].n, vigencias: v.rows[0].n, abertas: v.rows[0].ok };
}

test('SQL gerado cria 2 fiscais e 3 vigências abertas desde 2026-06-02', async () => {
  const db = await novoBanco();
  await db.exec(sql);
  assert.deepEqual(await estado(db), { fiscais: 2, vigencias: 3, abertas: 3 });
  const r = await db.query(
    `select e.equipe, f.nome from public.equipe_fiscal e join public.fiscais f on f.id = e.fiscal_id order by e.equipe`,
  );
  assert.deepEqual(r.rows.map((x) => [x.equipe, x.nome]), [
    ['EQ 01', 'Fiscal A'],
    ['EQ 02', "Fiscal D'Ávila"],
    ['EQ 03', 'Fiscal A'],
  ]);
});

test('aplicar o SQL duas vezes não duplica', async () => {
  const db = await novoBanco();
  await db.exec(sql);
  await db.exec(sql);
  assert.deepEqual(await estado(db), { fiscais: 2, vigencias: 3, abertas: 3 });
});
