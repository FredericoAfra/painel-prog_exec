"""Exporta reports (ou mensagens) para CSV.

Uso:
    python exportar.py [--de AAAA-MM-DD] [--ate AAAA-MM-DD] [--todas-versoes]
                       [--mensagens] [--env CAMINHO]
Padrão: do dia 1 do mês corrente até hoje (fuso da configuração).
"""

import argparse
import os
import sys
from datetime import date
from pathlib import Path

PASTA = os.path.dirname(os.path.abspath(__file__))
if PASTA not in sys.path:
    sys.path.insert(0, PASTA)

from botreport import banco as bd
from botreport.campos import ErroCampos, carregar_campos
from botreport.config import ErroConfig, carregar_config
from botreport.exportacao import exportar_mensagens_csv, exportar_reports_csv
from botreport.tempo import agora, fuso


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Exporta reports para CSV.")
    p.add_argument("--de")
    p.add_argument("--ate")
    p.add_argument("--todas-versoes", action="store_true")
    p.add_argument("--mensagens", action="store_true")
    p.add_argument("--env", default=None)
    a = p.parse_args(argv)
    try:
        cfg = carregar_config(Path(PASTA), Path(a.env) if a.env else None, exigir_token=False)
        hoje = agora(fuso(cfg.fuso)).date()
        de = date.fromisoformat(a.de) if a.de else hoje.replace(day=1)
        ate = date.fromisoformat(a.ate) if a.ate else hoje
        campos = carregar_campos(str(cfg.campos_arquivo))
    except (ErroConfig, ErroCampos, ValueError, OSError) as e:
        print(f"Erro: {e}")
        return 1
    if de > ate:
        print("Erro: --de não pode ser depois de --ate.")
        return 1
    caminho_banco = cfg.dados_dir / bd.NOME_BANCO
    if not caminho_banco.is_file():
        print(f"Erro: banco não encontrado em {caminho_banco}.")
        return 1
    banco = bd.abrir(caminho_banco)
    try:
        tz = fuso(cfg.fuso)
        pasta = cfg.dados_dir / "exportacoes"
        if a.mensagens:
            destino = pasta / f"mensagens_{de.isoformat()}_{ate.isoformat()}.csv"
            exportar_mensagens_csv(banco, de, ate, destino, tz)
        else:
            destino = pasta / f"reports_{de.isoformat()}_{ate.isoformat()}.csv"
            exportar_reports_csv(banco, campos, de, ate, destino,
                                 apenas_vigentes=not a.todas_versoes, tz=tz)
    finally:
        banco.fechar()
    with open(destino, encoding="utf-8-sig", newline="") as f:
        import csv
        n = max(sum(1 for _ in csv.reader(f, delimiter=";")) - 1, 0)
    print(destino)
    print(f"{n} linha(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
