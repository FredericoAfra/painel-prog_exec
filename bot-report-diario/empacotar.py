"""Empacota a pasta bot-report-diario para entrega (zip ou cópia em pasta/pendrive).

Uso:
    python empacotar.py                     gera dist/bot-report-diario_AAAA-MM-DD.zip
    python empacotar.py --zip               idem
    python empacotar.py --pasta DESTINO     copia para DESTINO/bot-report-diario
    python empacotar.py --com-wheelhouse    inclui também wheelhouse/ (pacotes offline)

Nunca entram: .env e variantes (.env.local, .env.bak…; só .env.exemplo entra), dados/, dist/, backups/, __pycache__/,
*.pyc, *.sqlite3, *.db, *.csv, *.log, *.lock e wheelhouse/ (salvo --com-wheelhouse).
"""

import argparse
import datetime
import fnmatch
import os
import shutil
import sys
import zipfile

PASTA = os.path.dirname(os.path.abspath(__file__))
NOME = "bot-report-diario"

DIRETORIOS_EXCLUIDOS = {"dados", "dist", "backups", "__pycache__", "wheelhouse"}
ARQUIVOS_ENV_PERMITIDOS = {".env.exemplo"}
PADROES_EXCLUIDOS = ["*.pyc", "*.sqlite3", "*.db", "*.csv", "*.log", "*.lock"]


def listar_arquivos(raiz: str, com_wheelhouse: bool = False) -> list[str]:
    """Caminhos relativos (com '/') dos arquivos a entregar, em ordem."""
    excluidos = set(DIRETORIOS_EXCLUIDOS)
    if com_wheelhouse:
        excluidos.discard("wheelhouse")
    achados = []
    for atual, subdirs, arquivos in os.walk(raiz):
        subdirs[:] = sorted(d for d in subdirs if d not in excluidos)
        for nome in sorted(arquivos):
            if nome.startswith(".env") and nome not in ARQUIVOS_ENV_PERMITIDOS:
                continue
            if any(fnmatch.fnmatch(nome, p) for p in PADROES_EXCLUIDOS):
                continue
            rel = os.path.relpath(os.path.join(atual, nome), raiz)
            achados.append(rel.replace(os.sep, "/"))
    return achados


def gerar_zip(raiz: str, arquivos: list[str]) -> str:
    pasta_dist = os.path.join(raiz, "dist")
    os.makedirs(pasta_dist, exist_ok=True)
    hoje = datetime.date.today().isoformat()
    caminho = os.path.join(pasta_dist, f"{NOME}_{hoje}.zip")
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        for rel in arquivos:
            z.write(os.path.join(raiz, rel), f"{NOME}/{rel}")
    return caminho


def copiar_para_pasta(raiz: str, arquivos: list[str], destino: str) -> str:
    alvo = os.path.join(destino, NOME)
    if os.path.exists(os.path.join(alvo, ".env")) or os.path.isdir(os.path.join(alvo, "dados")):
        raise SystemExit(
            f"Recusado: {alvo} já tem .env ou dados/ (instalação existente). "
            "Escolha outro destino ou atualize os arquivos à mão."
        )
    for rel in arquivos:
        saida = os.path.join(alvo, *rel.split("/"))
        os.makedirs(os.path.dirname(saida), exist_ok=True)
        shutil.copy2(os.path.join(raiz, rel), saida)
    return alvo


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Empacota o bot-report-diario para entrega.")
    grupo = ap.add_mutually_exclusive_group()
    grupo.add_argument("--zip", action="store_true", help="gera dist/%s_AAAA-MM-DD.zip (padrão)" % NOME)
    grupo.add_argument("--pasta", metavar="DESTINO", help="copia para DESTINO/%s" % NOME)
    ap.add_argument("--com-wheelhouse", action="store_true", help="inclui wheelhouse/")
    args = ap.parse_args(argv)

    arquivos = listar_arquivos(PASTA, args.com_wheelhouse)
    if args.pasta:
        saida = copiar_para_pasta(PASTA, arquivos, args.pasta)
    else:
        saida = gerar_zip(PASTA, arquivos)
    for rel in arquivos:
        print(rel)
    print(f"Total: {len(arquivos)} arquivos")
    print(f"Saída: {saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
