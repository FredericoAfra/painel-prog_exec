"""Roda os testes da pasta bot-report-diario sem rede e sem pacotes externos.

Uso:
    python testar.py                  roda todos os testes de testes/test_*.py
    python testar.py test_esqueleto   roda só testes/test_esqueleto.py

Sai com código 0 se tudo passou e 1 caso contrário.
"""

import os
import sys
import unittest

PASTA = os.path.dirname(os.path.abspath(__file__))


def main(argumentos: list[str]) -> int:
    sys.path.insert(0, PASTA)
    os.chdir(PASTA)

    loader = unittest.TestLoader()
    if argumentos:
        nomes = []
        for nome in argumentos:
            modulo = nome[:-3] if nome.endswith(".py") else nome
            nomes.append("testes." + modulo)
        suite = loader.loadTestsFromNames(nomes)
    else:
        suite = loader.discover(
            start_dir=os.path.join(PASTA, "testes"),
            pattern="test_*.py",
            top_level_dir=PASTA,
        )

    resultado = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if resultado.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
