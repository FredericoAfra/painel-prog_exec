"""Verificação única da F1: roda os passos em sequência e para no primeiro erro.

Uso: python scripts/verificar_f1.py   (pode ser chamado de qualquer diretório)
Sai com 0 só se todos os passos passarem.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
EXTENSOES = {".html", ".js", ".css", ".md", ".json"}
RE_PROIBIDO = re.compile(r"supabase|https?://", re.IGNORECASE)
RE_URL = re.compile(r"https?://", re.IGNORECASE)
# Comentário de planejamento de fase futura (ex.: "// F2: trocar ... Supabase"), sem URL: aceito.
RE_COMENTARIO_F2 = re.compile(r"^\s*(//|/\*|\*|<!--|#)\s*F2:", re.IGNORECASE)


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


def checar_web():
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
            achados.append(f"{rel}: arquivo de texto não decodificável (UTF-8)")
            continue
        for n, linha in enumerate(linhas, 1):
            if RE_COMENTARIO_F2.search(linha) and not RE_URL.search(linha):
                continue
            if RE_PROIBIDO.search(linha):
                achados.append(f"{rel.as_posix()}:{n}: {linha.strip()[:120]}")
    if achados:
        print("\n".join("    " + a for a in achados), flush=True)
        return 1
    print("    nenhum 'supabase' nem URL http(s) fora de web/vendor/", flush=True)
    return 0


def main():
    py = sys.executable
    passos = [
        ("a1 gerar ficticios", [py, "scripts/gerar_ficticios.py"]),
        ("a2 determinismo", ["git", "diff", "--exit-code", "web/ficticio"]),
        ("b gerar --verificar", [py, "scripts/gerar_ficticios.py", "--verificar"]),
        ("c referencia --validar", [py, "scripts/referencia.py", "--validar"]),
        ("d referencia --checar", [py, "scripts/referencia.py", "--checar"]),
        ("e node --test", ["node", "--test", "testes/js/"]),
        ("f conferir_tela", [py, "scripts/conferir_tela.py"]),
        ("f2 conferir_interacao", [py, "scripts/conferir_interacao.py"]),
        ("g capturar_telas", [py, "scripts/capturar_telas.py"]),
    ]
    for nome, cmd in passos:
        if executar(nome, cmd) != 0:
            print(f"\nFALHOU no passo: {nome}")
            return 1
    print("\n==> h checagem web/ (supabase / URLs)", flush=True)
    if checar_web() != 0:
        print("\nFALHOU no passo: h checagem web/")
        return 1
    print("\nRESUMO: F1 verificada: 9 passos + checagem web/ OK (exit 0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
