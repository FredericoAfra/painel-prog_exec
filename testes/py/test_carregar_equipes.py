"""Testes de scripts/carregar_equipes.py com xlsx fictício em diretório temporário."""
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from scripts import carregar_equipes as c
from scripts import xlsx_simples

CAB = ["EQUIPE", "TIPO DE EQUIPE", "STATUS", "CIDADE", "FISCAL", "OBSERVAÇÃO "]


def linhas_base():
    return [
        CAB,
        [" eq 01 ", "LV", "EM OPERAÇÃO", "X", "Fiscal   A", None],
        ["EQ 02", "LV", "EM OPERAÇÃO", "X", "Fiscal D'Ávila", None],
        ["EQ 03", "LV", "EM OPERAÇÃO", "X", "Fiscal A", None],
        ["EQ 04", "LV", "EM OPERAÇÃO", "X", None, None],
    ]


class CarregarEquipesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def xlsx(self, linhas):
        p = self.dir / "equipes.xlsx"
        xlsx_simples.escrever_minimo(str(p), linhas)
        return p

    def test_contagens(self):
        d = c.ler_equipes(self.xlsx(linhas_base()))
        self.assertEqual(len(d["validas"]), 3)
        self.assertEqual(len(d["descartadas"]), 1)
        self.assertEqual(d["descartadas"][0][1:], ("EQ 04", "sem FISCAL"))
        self.assertEqual(len(d["fiscais"]), 2)
        self.assertEqual(d["validas"][0], ("EQ 01", "Fiscal A"))  # upper/strip e espaços colapsados
        self.assertEqual(d["status"], {"EM OPERAÇÃO": 3})

    def test_equipe_repetida_e_sem_equipe(self):
        l = linhas_base() + [["eq 01", "LV", "X", "X", "Fiscal A", None], [None, "LV", "X", "X", "Fiscal A", None]]
        d = c.ler_equipes(self.xlsx(l))
        self.assertEqual(d["duplicadas"], ["EQ 01"])
        self.assertEqual(len(d["validas"]), 3)
        self.assertEqual(d["descartadas"][-1][2], "sem EQUIPE")

    def test_coluna_obrigatoria_ausente(self):
        l = [["EQUIPE", "STATUS"], ["EQ 01", "X"]]
        with self.assertRaises(c.EntradaInvalida):
            c.ler_equipes(self.xlsx(l))

    def test_sql_escapa_aspas_e_e_idempotente_no_texto(self):
        d = c.ler_equipes(self.xlsx(linhas_base()))
        sql = c.gerar_sql(d["validas"])
        self.assertIn("'Fiscal D''Ávila'", sql)
        self.assertIn("on conflict (nome) do nothing", sql)
        self.assertEqual(sql.count("not exists"), 3)
        self.assertIn("date '2026-06-02', null", sql)
        self.assertTrue(sql.startswith("-- ") and "begin;" in sql and sql.rstrip().endswith("commit;"))

    def test_cli_sql_e_relatorio_sem_nomes(self):
        arq = self.xlsx(linhas_base())
        saida_sql = self.dir / "carga.sql"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = c.main(["--entrada", str(arq), "--relatorio", "--sql", str(saida_sql)])
        self.assertEqual(rc, 0)
        self.assertTrue(saida_sql.is_file())
        texto = buf.getvalue()
        self.assertIn("Equipes válidas: 3", texto)
        self.assertIn("Fiscais distintos: 2", texto)
        self.assertNotIn("Fiscal A", texto)
        self.assertNotIn("Ávila", texto)

    def test_p5_com_get_injetado(self):
        validas = [("EQ 01", "Fiscal A"), ("EQ 02", "Fiscal B"), ("EQ 03", "Fiscal C")]
        banco = [{"equipe": "EQ 01", "fiscal": "Fiscal A"}, {"equipe": "EQ 02", "fiscal": "Outro"}]
        saida = "\n".join(c.conferir_p5(validas, buscar=lambda _: banco))
        self.assertIn("ausentes em public.equipes: EQ 03", saida)
        self.assertIn("diferente de public.equipes.fiscal: EQ 02", saida)

    def test_conferir_banco(self):
        validas = [("EQ 01", "Fiscal A"), ("EQ 02", "Fiscal B")]

        def buscar(caminho):
            if caminho.startswith("fiscais"):
                return [{"id": 1, "nome": "Fiscal A"}, {"id": 2, "nome": "Fiscal B"}]
            return [
                {"equipe": "EQ 01", "fiscal_id": 1, "inicio": "2026-06-02", "fim": None},
                {"equipe": "EQ 02", "fiscal_id": 1, "inicio": "2026-06-02", "fim": None},
            ]

        self.assertEqual(c.conferir_banco(validas, buscar=buscar), ["EQ 02: fiscal da vigência difere do xlsx"])
        self.assertEqual(c.conferir_banco(validas[:1], buscar=buscar), [])

    def test_p5_nao_conferido_sem_env(self):
        def falha(_):
            raise RuntimeError("rede")
        self.assertTrue(c.conferir_p5([("EQ 01", "F")], buscar=falha)[0].startswith("P5 NÃO CONFERIDO"))


if __name__ == "__main__":
    unittest.main()
