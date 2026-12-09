"""Testes da exportação CSV e do backup (dados fictícios)."""

import csv
import os
import sqlite3
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from botreport import banco as bd
from botreport import exportacao as ex
from botreport import tempo
from botreport.campos import carregar_campos

T = "2026-12-14T18:30:00-03:00"
TZ = tempo.fuso("America/Belem")


def ler(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f, delimiter=";"))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.caminho = self.dir / "dados" / bd.NOME_BANCO
        self.b = bd.abrir(self.caminho)
        self.campos = carregar_campos()
        self.b.upsert_usuario(1, "Fulano Teste", None, T)

    def tearDown(self):
        try:
            self.b.fechar()
        except Exception:
            pass
        self.tmp.cleanup()


class TestCsv(Base):
    def _dois(self, valores1=None):
        r1 = self.b.gravar_report(1, "2026-12-14", T, T, "campo_a_campo", "v1",
                                  valores1 or {"equipe": "Eq1", "observacoes": "a; b\nlinha 2"})
        r2 = self.b.gravar_report(1, "2026-12-14", T, T, "formulario", "v1",
                                  {"equipe": "Eq1 corrigida"}, "sobra", r1)
        return r1, r2

    def exportar(self, **kw):
        return ex.exportar_reports_csv(self.b, self.campos, date(2026, 12, 1), date(2026, 12, 31),
                                       self.dir / "o.csv", tz=TZ, **kw)

    def test_vigente_e_todas_versoes(self):
        self._dois()
        self.assertEqual(len(ler(self.exportar())), 2)
        self.assertEqual(len(ler(self.exportar(apenas_vigentes=False))), 3)

    def test_bom_separador_cabecalho_e_formatos(self):
        self._dois()
        cam = self.exportar()
        self.assertTrue(cam.read_bytes().startswith(b"\xef\xbb\xbf"))
        cab, linha = ler(cam)
        self.assertEqual(cab[:8], ["id", "data_referencia", "enviado_em", "user_id", "usuario",
                                   "modo", "campos_versao", "substitui_id"])
        self.assertIn("MUNICÍPIO", cab)
        self.assertEqual(cab[-1], "texto_nao_reconhecido")
        d = dict(zip(cab, linha))
        self.assertEqual(d["data_referencia"], "14/12/2026")
        self.assertEqual(d["enviado_em"], "14/12/2026 18:30")
        self.assertEqual(d["usuario"], "Fulano Teste")
        self.assertEqual(d["EQUIPE"], "Eq1 corrigida")
        self.assertEqual(d["SETOR"], "")
        self.assertEqual(d["texto_nao_reconhecido"], "sobra")

    def test_valor_com_ponto_e_virgula_e_quebra(self):
        self.b.gravar_report(1, "2026-12-14", T, T, "m", "v1", {"observacoes": "a; b\nlinha 2"})
        cab, linha = ler(self.exportar())
        self.assertEqual(dict(zip(cab, linha))["OBSERVAÇÕES"], "a; b\nlinha 2")

    def test_campo_fora_da_config_vira_coluna_extra(self):
        self.b.gravar_report(1, "2026-12-14", T, T, "m", "v0", {"equipe": "X", "campo_antigo": "Y"})
        cab, linha = ler(self.exportar())
        self.assertIn("campo_antigo", cab)
        self.assertEqual(dict(zip(cab, linha))["campo_antigo"], "Y")
        self.assertLess(cab.index("OBSERVAÇÕES"), cab.index("campo_antigo"))
        self.assertLess(cab.index("campo_antigo"), cab.index("texto_nao_reconhecido"))

    def test_injecao_de_formula_neutralizada(self):
        perigosos = ['=HYPERLINK("http://x","c")', "+cmd|' /C calc'!A0", "-1+1", "@SUM(A1)"]
        for i, v in enumerate(perigosos):
            self.b.gravar_report(1, "2026-12-14", T, T, "m", "v1",
                                 {"equipe": v, "setor": "Normal", "hora_inicial": "07:00"},
                                 texto_nao_reconhecido=v)
        linhas = ler(self.exportar())
        cab = linhas[0]
        for v, lin in zip(perigosos, linhas[1:]):
            d = dict(zip(cab, lin))
            self.assertEqual(d["EQUIPE"], "'" + v)
            self.assertEqual(d["texto_nao_reconhecido"], "'" + v)
            self.assertEqual(d["SETOR"], "Normal")
            self.assertEqual(d["HORA INICIAL"], "07:00")
            self.assertEqual(d["data_referencia"], "14/12/2026")
        self.b.gravar_mensagem({"update_id": 9, "message": {"message_id": 1, "date": 1797000000,
                                "from": {"id": 1, "first_name": "=Fulano"}, "chat": {"id": 1},
                                "text": "@SUM(A1)"}}, T)
        cab, lin = ler(ex.exportar_mensagens_csv(self.b, date(2026, 12, 14), date(2026, 12, 14),
                                                 self.dir / "m2.csv", TZ))
        d = dict(zip(cab, lin))
        self.assertEqual(d["texto"], "'@SUM(A1)")
        self.assertEqual(d["user_nome"], "'=Fulano")

    def test_periodo_filtra(self):
        self.b.gravar_report(1, "2026-11-30", T, T, "m", "v1", {})
        self.assertEqual(len(ler(self.exportar())), 1)

    def test_mensagens_sem_json(self):
        self.b.gravar_mensagem({"update_id": 5, "message": {"message_id": 1, "date": 1797000000,
                                "from": {"id": 1, "first_name": "Fulano"}, "chat": {"id": 1},
                                "text": "oi; tudo"}}, T)
        cam = ex.exportar_mensagens_csv(self.b, date(2026, 12, 14), date(2026, 12, 14),
                                        self.dir / "m.csv", TZ)
        cab, linha = ler(cam)
        self.assertEqual(cab, ["id", "update_id", "tipo", "recebida_em", "user_id",
                               "user_nome", "texto"])
        self.assertEqual(linha[-1], "oi; tudo")
        self.assertEqual(linha[3], "14/12/2026 18:30")


class TestBackup(Base):
    def test_backup_integro_e_retencao(self):
        self.b.gravar_report(1, "2026-12-14", T, T, "m", "v1", {"equipe": "A"})
        pasta = self.dir / "bk"
        pasta.mkdir()
        agora = datetime(2026, 12, 14, 23, 30, tzinfo=TZ)
        velho = pasta / "relatorios_2026-10-01_2330.sqlite3"
        outro = pasta / "anotacoes.txt"
        outro_velho = pasta / "relatorios_antigo.txt"
        for f in (velho, outro, outro_velho):
            f.write_text("x")
            os.utime(f, (agora.timestamp() - 90 * 86400,) * 2)
        recente = pasta / "relatorios_2026-12-10_2330.sqlite3"
        recente.write_text("x")
        os.utime(recente, (agora.timestamp() - 4 * 86400,) * 2)

        dest = ex.fazer_backup(self.caminho, pasta, agora, 30)
        self.assertEqual(dest.name, "relatorios_2026-12-14_2330.sqlite3")
        c = sqlite3.connect(str(dest))
        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        self.assertEqual(c.execute("SELECT count(*) FROM reports").fetchone()[0], 1)
        c.close()
        self.assertFalse(velho.exists())
        self.assertTrue(outro.exists())
        self.assertTrue(outro_velho.exists())
        self.assertTrue(recente.exists())

    def test_banco_inexistente_nao_cria_nem_apaga(self):
        pasta = self.dir / "bk"
        pasta.mkdir()
        agora = datetime(2026, 12, 14, 23, 30, tzinfo=TZ)
        velho = pasta / "relatorios_2026-10-01_2330.sqlite3"
        velho.write_text("x")
        os.utime(velho, (agora.timestamp() - 90 * 86400,) * 2)
        with self.assertRaises(ex.ErroBackup):
            ex.fazer_backup(self.dir / "nao_existe.sqlite3", pasta, agora, 30)
        self.assertTrue(velho.exists())
        self.assertFalse((self.dir / "nao_existe.sqlite3").exists())
        self.assertEqual(sorted(p.name for p in pasta.iterdir()), [velho.name])

    def test_banco_corrompido_nao_apaga_nada(self):
        ruim = self.dir / "ruim.sqlite3"
        ruim.write_bytes(b"isto nao e sqlite" * 100)
        pasta = self.dir / "bk"
        pasta.mkdir()
        agora = datetime(2026, 12, 14, 23, 30, tzinfo=TZ)
        velho = pasta / "relatorios_2026-10-01_2330.sqlite3"
        velho.write_text("x")
        os.utime(velho, (agora.timestamp() - 90 * 86400,) * 2)
        with self.assertRaises(ex.ErroBackup):
            ex.fazer_backup(ruim, pasta, agora, 30)
        self.assertTrue(velho.exists())


if __name__ == "__main__":
    unittest.main()
