"""Testes de scripts/conferir_programacao.py: xlsx e banco fictícios em diretório temporário."""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from scripts import conferir_programacao as c
from scripts import xlsx_simples

CAB = ["DATA", "SEMANA", "NOTA", "STATUS", "EQUIPE"]
LINHAS_BASE = [
    ["PROGRAMAÇÃO FICTÍCIA"],  # cabeçalho na linha 2, como o template
    CAB,
    ["01/12/2026", "49", "N1", "x", "eq-01"],
    ["46358", "49", "N2", "x", " EQ-02 "],  # serial 46358 = 2026-12-02
    [],
]


def banco(*chaves, removida=()):
    return [{"data": d, "equipe": e, "obra": o, "removida_em": None} for d, e, o in chaves] + \
           [{"data": d, "equipe": e, "obra": o, "removida_em": "2026-12-05T00:00:00Z"} for d, e, o in removida]


class Conferir(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def rodar(self, linhas, dados_banco, extra=()):
        x, j = self.tmp / "p.xlsx", self.tmp / "b.json"
        xlsx_simples.escrever_minimo(x, linhas)
        j.write_text(json.dumps(dados_banco), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            cod = c.main(["--mes", "2026-12", "--entrada", str(x), "--banco-json", str(j), *extra])
        return cod, out.getvalue(), err.getvalue()

    def test_bate(self):
        cod, out, _ = self.rodar(LINHAS_BASE, banco(("2026-12-01", "EQ-01", "N1"), ("2026-12-02", "EQ-02", "N2")))
        self.assertEqual(cod, 0, out)
        self.assertIn("BATE", out)
        self.assertNotIn("NÃO BATE", out)

    def test_diferencas(self):
        cod, out, _ = self.rodar(
            LINHAS_BASE,
            banco(("2026-12-01", "EQ-01", "N1"), ("2026-12-09", "EQ-09", "N9")),
        )
        self.assertEqual(cod, 1)
        self.assertIn("NÃO BATE", out)
        self.assertIn("2026-12-02 | EQ-02 | N2", out)  # só na planilha
        self.assertIn("2026-12-09 | EQ-09 | N9", out)  # só no banco

    def test_nota_vazia_descartada(self):
        linhas = LINHAS_BASE[:4] + [["03/12/2026", "49", "", "x", "EQ-03"]]
        cod, out, _ = self.rodar(linhas, banco(("2026-12-01", "EQ-01", "N1"), ("2026-12-02", "EQ-02", "N2")))
        self.assertEqual(cod, 0, out)
        self.assertIn("NOTA vazia", out)
        self.assertIn("Descartadas (1", out)

    def test_removida_no_banco_marcada(self):
        cod, out, _ = self.rodar(LINHAS_BASE, banco(("2026-12-01", "EQ-01", "N1"), removida=[("2026-12-02", "EQ-02", "N2")]))
        self.assertEqual(cod, 1)
        self.assertIn("[removida no banco]", out)

    def test_cabecalho_ausente(self):
        cod, _, err = self.rodar([["a", "b"]], [])
        self.assertEqual(cod, 2)
        self.assertIn("Cabeçalho", err)


if __name__ == "__main__":
    unittest.main()
