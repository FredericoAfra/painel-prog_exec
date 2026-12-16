"""Substituído por scripts/verificar_f2.py (que inclui todos os passos da F1).

Mantido só para não quebrar quem ainda chama este nome: delega e repassa o código de saída.
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    print("verificar_f1.py: substituído por verificar_f2.py; delegando.", flush=True)
    sys.exit(subprocess.run([sys.executable, str(RAIZ / "scripts" / "verificar_f2.py")], cwd=RAIZ).returncode)
