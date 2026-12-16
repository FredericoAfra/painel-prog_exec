// Gera web/config.js (build da Vercel). Mesmas validações de scripts/gerar_config_web.py.
// Uso: node scripts/gerar_config_web.mjs [--saida arquivo]
import { existsSync, readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const raiz = resolve(dirname(fileURLToPath(import.meta.url)), "..");

function lerEnv(caminho) {
  const valores = {};
  if (!existsSync(caminho)) return valores;
  for (const linha of readFileSync(caminho, "utf8").replace(/^\uFEFF/, "").split(/\r?\n/)) {
    const t = linha.trim();
    if (!t || t.startsWith("#") || !t.includes("=")) continue;
    const i = t.indexOf("=");
    let v = t.slice(i + 1).trim();
    if (v.length >= 2 && v[0] === v.at(-1) && "'\"".includes(v[0])) v = v.slice(1, -1);
    valores[t.slice(0, i).trim()] = v;
  }
  return valores;
}

function validarUrl(texto) {
  let u;
  try { u = new URL(texto); } catch { throw new Error("SUPABASE_URL deve ser a URL HTTPS do projeto (*.supabase.co)."); }
  if (u.pathname !== "/" || u.search || u.hash) throw new Error("SUPABASE_URL deve ser a URL base do projeto; remova qualquer caminho após o domínio.");
  if (u.protocol !== "https:" || !u.hostname.endsWith(".supabase.co") || u.username || u.password) {
    throw new Error("SUPABASE_URL deve ser a URL HTTPS do projeto (*.supabase.co).");
  }
  return texto.replace(/\/+$/, "");
}

function validarChave(chave) {
  if (!chave) throw new Error("SUPABASE_CHAVE_PUBLICA está vazia.");
  if (chave.startsWith("sb_secret_") || chave.startsWith("sb_service_role_")) throw new Error("A chave informada é secreta; use somente publishable ou anon.");
  if (chave.startsWith("sb_publishable_")) {
    if (!/^sb_publishable_[A-Za-z0-9_-]+$/.test(chave)) throw new Error("A chave publishable tem formato inválido.");
    return chave;
  }
  if (!chave.startsWith("eyJ")) throw new Error("Use uma chave sb_publishable_ ou a chave JWT anon legada.");
  const partes = chave.split(".");
  if (partes.length !== 3) throw new Error("A chave JWT legada tem formato inválido.");
  let dados;
  try { dados = JSON.parse(Buffer.from(partes[1], "base64url").toString("utf8")); }
  catch { throw new Error("Não foi possível validar o papel da chave JWT."); }
  if (!dados || typeof dados !== "object" || dados.role !== "anon") throw new Error("A chave JWT não tem o papel anon; ela não será gravada.");
  return chave;
}

try {
  const i = process.argv.indexOf("--saida");
  const saida = i >= 0 ? resolve(process.argv[i + 1]) : resolve(raiz, "web", "config.js");
  const env = lerEnv(resolve(raiz, ".env"));
  const obter = (n) => (process.env[n] || env[n] || "").trim();
  const conteudo = "window.PAINEL_CONFIG = " + JSON.stringify({ supabaseUrl: validarUrl(obter("SUPABASE_URL")), chavePublica: validarChave(obter("SUPABASE_CHAVE_PUBLICA")) }) + ";\n";
  mkdirSync(dirname(saida), { recursive: true });
  writeFileSync(saida, conteudo, "utf8");
  console.log(`Configuração pública gerada em ${saida} (arquivo ignorado pelo Git).`);
} catch (e) {
  console.error(`ERRO: ${e.message}`);
  process.exit(2);
}
