// Carrega scripts clássicos do front num contexto vm (window = o próprio contexto).
import vm from 'node:vm';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

export function carregar(arquivos) {
  const ctx = { console };
  ctx.window = ctx;
  vm.createContext(ctx);
  for (const arq of arquivos) {
    const caminho = path.join(RAIZ, arq);
    vm.runInContext(fs.readFileSync(caminho, 'utf8'), ctx, { filename: caminho });
  }
  return ctx;
}
