"""Verificação única da F2: roda os passos em sequência e para no primeiro erro.

Uso: python scripts/verificar_f2.py   (pode ser chamado de qualquer diretório)
Sai com 0 só se todos os passos passarem. Substitui o verificar_f1.py (que só chama este).

Passos: os da F1 (dados fictícios, cálculo de referência, JS, tela, interação, capturas)
mais testes do banco, da API, do Apps Script, dos scripts Python e da fixture PA-002/PA-003;
no fim, checagens de segredos e de URLs em arquivos versionados.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
EXTENSOES = {".html", ".js", ".css", ".md", ".json"}
RE_URL = re.compile(r"https?://", re.IGNORECASE)
RE_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{30,}\.[A-Za-z0-9_-]{30,}")
RE_SECRET = re.compile(r"sb_secret_[A-Za-z0-9_-]{16,}")
# Arquivos que o próprio verificador usa para descrever as regex: não são segredo.
IGNORAR_SEGREDO = {"scripts/verificar_f2.py"}


def executar(nome, cmd):
    print(f"\n==> {nome}: {' '.join(cmd)}", flush=True)
    inicio = time.time()
    try:
        r = subprocess.run(cmd, cwd=RAIZ)
        codigo = r.returncode
    except FileNotFoundError as e:
        print(f"    comando não encontrado: {e}", flush=True)
        codigo = 127
    print(f"    [{nome}] código {codigo} ({time.time() - inicio:.1f}s)", flush=True)
    return codigo


def versionados():
    r = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        print(f"    git ls-files falhou: {r.stderr.strip()}", flush=True)
        return None
    return [linha for linha in r.stdout.splitlines() if linha]


def checar_segredos():
    """h1: nenhum segredo (JWT/chave secreta do Supabase) em arquivo versionado."""
    arquivos = versionados()
    if arquivos is None:
        return 1
    achados = []
    for rel in arquivos:
        if rel in IGNORAR_SEGREDO:
            continue
        arq = RAIZ / rel
        if not arq.is_file():
            continue  # apagado na árvore de trabalho, ainda listado no índice
        try:
            texto = arq.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binário (png, xlsx...)
        for n, linha in enumerate(texto.splitlines(), 1):
            if RE_JWT.search(linha) or RE_SECRET.search(linha):
                achados.append(f"{rel}:{n}: (padrão de chave; conteúdo omitido)")
    if achados:
        print("\n".join("    " + a for a in achados), flush=True)
        return 1
    print(f"    nenhum segredo em {len(arquivos)} arquivos versionados", flush=True)
    return 0


def checar_web_urls():
    """h2: web/ sem URL http(s) fora de web/vendor/ (a URL do Supabase só vem do config.js gerado)."""
    achados = []
    for arq in sorted(WEB.rglob("*")):
        if not arq.is_file() or arq.suffix.lower() not in EXTENSOES:
            continue
        rel = arq.relative_to(RAIZ)
        if "vendor" in arq.relative_to(WEB).parts:
            continue
        try:
            linhas = arq.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            achados.append(f"{rel.as_posix()}: arquivo de texto não decodificável (UTF-8)")
            continue
        for n, linha in enumerate(linhas, 1):
            if RE_URL.search(linha):
                achados.append(f"{rel.as_posix()}:{n}: {linha.strip()[:120]}")
    if achados:
        print("\n".join("    " + a for a in achados), flush=True)
        return 1
    print("    nenhuma URL http(s) em web/ fora de web/vendor/", flush=True)
    return 0


def checar_nao_versionados():
    """h3: web/config.js e .env fora do git."""
    r = subprocess.run(
        ["git", "ls-files", "--", "web/config.js", ".env"],
        cwd=RAIZ, capture_output=True, text=True, encoding="utf-8",
    )
    if r.returncode != 0:
        print(f"    git ls-files falhou: {r.stderr.strip()}", flush=True)
        return 1
    if r.stdout.strip():
        print("    versionado(s), não deveria(m): " + ", ".join(r.stdout.split()), flush=True)
        return 1
    print("    web/config.js e .env não estão versionados", flush=True)
    return 0


def main():
    py = sys.executable
    passos = []
    if not (RAIZ / "node_modules").exists():
        passos.append(("0 npm ci", ["npm", "ci"]))
    passos += [
        ("a1 gerar ficticios", [py, "scripts/gerar_ficticios.py"]),
        ("a2 determinismo", ["git", "diff", "--exit-code", "web/ficticio"]),
        ("b gerar --verificar", [py, "scripts/gerar_ficticios.py", "--verificar"]),
        ("c referencia --validar", [py, "scripts/referencia.py", "--validar"]),
        ("d referencia --checar", [py, "scripts/referencia.py", "--checar"]),
        ("d2 referencia --fixture", [py, "scripts/referencia.py", "--fixture", "testes/fixtures/pa002_pa003.json"]),
        ("e node --test (js)", ["node", "--test", "testes/js/"]),
        ("e2 node --test (banco, api, apps-script)",
         ["node", "--test", "testes/banco/", "testes/api/", "testes/apps-script/"]),
        ("e3 unittest (py)", [py, "-m", "unittest", "discover", "-s", "testes/py", "-t", "."]),
        ("f conferir_tela", [py, "scripts/conferir_tela.py"]),
        ("f2 conferir_interacao", [py, "scripts/conferir_interacao.py"]),
        ("g capturar_telas", [py, "scripts/capturar_telas.py"]),
    ]
    total = 0
    for nome, cmd in passos:
        if executar(nome, cmd) != 0:
            print(f"\nFALHOU no passo: {nome}")
            return 1
        total += 1
    checagens = [
        ("h1 segredos em arquivos versionados", checar_segredos),
        ("h2 URLs em web/", checar_web_urls),
        ("h3 config.js e .env fora do git", checar_nao_versionados),
    ]
    for nome, fn in checagens:
        print(f"\n==> {nome}", flush=True)
        if fn() != 0:
            print(f"\nFALHOU no passo: {nome}")
            return 1
        total += 1
    print(f"\nRESUMO: F2 verificada: {total} passos OK (exit 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
