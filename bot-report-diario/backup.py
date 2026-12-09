"""Backup consistente do banco SQLite, com retenção (BACKUP_MANTER_DIAS).

Uso:
    python backup.py [--env CAMINHO]
"""

import argparse
import os
import sys
from pathlib import Path

PASTA = os.path.dirname(os.path.abspath(__file__))
if PASTA not in sys.path:
    sys.path.insert(0, PASTA)

from botreport import banco as bd
from botreport.config import ErroConfig, carregar_config
from botreport.exportacao import ErroBackup, fazer_backup
from botreport.tempo import agora, fuso


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Faz o backup do banco.")
    p.add_argument("--env", default=None)
    a = p.parse_args(argv)
    try:
        cfg = carregar_config(Path(PASTA), Path(a.env) if a.env else None, exigir_token=False)
    except (ErroConfig, OSError) as e:
        print(f"Erro: {e}")
        return 1
    origem = cfg.dados_dir / bd.NOME_BANCO
    if not origem.is_file():
        print(f"Erro: banco não encontrado em {origem}.")
        return 1
    try:
        destino = fazer_backup(origem, cfg.backup_dir, agora(fuso(cfg.fuso)),
                               cfg.backup_manter_dias)
    except (ErroBackup, OSError) as e:
        print(f"Erro: {e}")
        return 1
    print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
