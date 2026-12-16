"""Testes do leitor mínimo de xlsx (sem dados reais: usa arquivos temporários)."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))

import xlsx_simples as xs  # noqa: E402


class TestXlsxSimples(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def test_ida_e_volta_linhas_colunas_e_buracos(self):
        caminho = os.path.join(self.dir, "a.xlsx")
        linhas = [
            [],
            [None, "DESCRIÇÃO ", None, "Turno"],
            ["x", None, "y"] + [None] * 23 + ["AA-valor"],  # AA = índice 26
        ]
        xs.escrever_minimo(caminho, linhas)

        lidas = xs.ler(caminho)
        self.assertEqual(lidas[0], [])
        self.assertEqual(lidas[1][1], "DESCRIÇÃO ")
        self.assertIsNone(lidas[1][0])
        self.assertIsNone(lidas[1][2])
        self.assertEqual(lidas[1][3], "Turno")
        self.assertIsNone(lidas[2][1])
        self.assertEqual(lidas[2][2], "y")
        self.assertEqual(lidas[2][26], "AA-valor")
        self.assertEqual(xs._indice_coluna("AA"), 26)

    def test_abas_e_aba_padrao(self):
        caminho = os.path.join(self.dir, "b.xlsx")
        xs.escrever_minimo(caminho, [["1"]])
        self.assertEqual(xs.abas(caminho), ["Planilha1"])
        self.assertEqual(xs.ler(caminho, "Planilha1"), [["1"]])
        with self.assertRaises(KeyError):
            xs.ler(caminho, "Inexistente")

    def test_shared_strings_e_numeros(self):
        import zipfile

        caminho = os.path.join(self.dir, "c.xlsx")
        sheet = (
            '<?xml version="1.0"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetData><row r="2">'
            '<c r="A2" t="s"><v>1</v></c><c r="C2"><v>46366</v></c>'
            "</row></sheetData></worksheet>"
        )
        sst = (
            '<?xml version="1.0"?>'
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<si><t>primeiro</t></si><si><t>segundo</t></si></sst>"
        )
        xs.escrever_minimo(caminho, [["x"]])  # estrutura base válida
        with zipfile.ZipFile(caminho) as zin:
            partes = {n: zin.read(n) for n in zin.namelist()}
        partes["xl/worksheets/sheet1.xml"] = sheet.encode()
        partes["xl/sharedStrings.xml"] = sst.encode()
        with zipfile.ZipFile(caminho, "w") as zout:
            for n, dados in partes.items():
                zout.writestr(n, dados)

        lidas = xs.ler(caminho)
        self.assertEqual(lidas[0], [])
        self.assertEqual(lidas[1][0], "segundo")
        self.assertIsNone(lidas[1][1])
        self.assertEqual(lidas[1][2], "46366")

    def test_serial_para_iso(self):
        self.assertEqual(xs.serial_para_iso(46366), "2026-12-10")
        self.assertEqual(xs.serial_para_iso("46366.75"), "2026-12-10")
        self.assertEqual(xs.serial_para_iso(1), "1899-12-31")


if __name__ == "__main__":
    unittest.main()
