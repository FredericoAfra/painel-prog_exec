import { PGlite } from '@electric-sql/pglite';
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const aqui = dirname(fileURLToPath(import.meta.url));
const raiz = join(aqui, '..', '..');

export async function novoBanco({ migracoes = true, extraSql = [] } = {}) {
  const db = new PGlite();
  await db.exec(readFileSync(join(aqui, 'supabase_stub.sql'), 'utf8'));
  const pasta = join(raiz, 'supabase', 'migrations');
  if (migracoes && existsSync(pasta)) {
    const arquivos = readdirSync(pasta).filter((f) => f.endsWith('.sql')).sort();
    for (const f of arquivos) await db.exec(readFileSync(join(pasta, f), 'utf8'));
  }
  for (const sql of extraSql) await db.exec(sql);
  return db;
}

// Executa sql como o papel dado, em transação (set local role); nunca lança.
export async function comoPapel(db, papel, sql, params) {
  if (!/^[a-z_][a-z0-9_]*$/.test(papel)) throw new Error(`papel inválido: ${papel}`);
  try {
    return await db.transaction(async (tx) => {
      await tx.exec(`set local role ${papel}`);
      const r = await tx.query(sql, params);
      return { ok: true, linhas: r.rows, erro: null };
    });
  } catch (e) {
    return { ok: false, linhas: [], erro: { code: e.code, message: e.message } };
  }
}
