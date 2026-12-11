import os
import tempfile
import unittest
from datetime import date, datetime, time
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfoNotFoundError

from botreport import tempo
from botreport.config import Config, ErroConfig, carregar_config, ler_env

TOKEN = "123456789:AAEhBP0av28ZkYtestxxxxxxxxxxxxxxxxx_-"
PASTA = Path(__file__).resolve().parent.parent


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        p = mock.patch.dict(os.environ, {}, clear=True)
        p.start()
        self.addCleanup(p.stop)

    def env(self, texto, nome=".env"):
        f = self.dir / nome
        f.write_text(texto, encoding="utf-8")
        return f

    def cfg(self, extra="", **kw):
        f = self.env(f"TELEGRAM_TOKEN={TOKEN}\nADMIN_IDS=10, 20\n{extra}")
        return carregar_config(self.dir, f, **kw)


class TestConfig(Base):
    def test_padroes(self):
        c = self.cfg()
        self.assertEqual(c.token, TOKEN)
        self.assertEqual(c.admin_ids, frozenset({10, 20}))
        self.assertEqual(c.fuso, "America/Belem")
        self.assertEqual(c.lembrete_hora, time(18, 0))
        self.assertEqual(c.lembrete_ate, time(22, 0))
        self.assertEqual(c.lembrete_dias, frozenset({0, 1, 2, 3, 4, 5}))
        self.assertIsNone(c.lembrete_repetir)
        self.assertEqual(c.modo, "ambos")
        self.assertEqual(c.autorizacao, "lista")
        self.assertTrue(c.piloto)
        self.assertEqual(c.dados_dir, self.dir / "dados")
        self.assertEqual(c.backup_dir, self.dir / "dados" / "backups")
        self.assertEqual(c.backup_hora, time(23, 30))
        self.assertEqual(c.backup_manter_dias, 30)
        self.assertEqual(c.campos_arquivo, self.dir / "campos.json")
        self.assertEqual(c.log_nivel, "INFO")

    def test_ler_env_formato(self):
        f = self.dir / "x.env"
        f.write_bytes('\ufeff# c\n\nA="b c"\nB=\'d\'\n E = f \n'.encode("utf-8"))
        self.assertEqual(ler_env(f), {"A": "b c", "B": "d", "E": "f"})

    def test_environ_prevalece(self):
        f = self.env(f"TELEGRAM_TOKEN={TOKEN}\nADMIN_IDS=1\nMODO=perguntas\n")
        os.environ["MODO"] = "formulario"
        self.assertEqual(carregar_config(self.dir, f).modo, "formulario")
        self.assertEqual(ler_env(f)["MODO"], "formulario")

    def test_proxy_do_env_vai_para_o_ambiente_sem_sobrescrever(self):
        # Base já isola os.environ (patch.dict) e o restaura no fim.
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / ".env"
            env.write_text("HTTPS_PROXY=http://proxy:3128\nHTTP_PROXY=http://outro:80\n"
                           "NO_PROXY=localhost\n", encoding="utf-8")
            os.environ["HTTP_PROXY"] = "http://do-sistema:1"
            carregar_config(Path(d), env, exigir_token=False)
            self.assertEqual(os.environ["HTTPS_PROXY"], "http://proxy:3128")
            self.assertEqual(os.environ["NO_PROXY"], "localhost")
            self.assertEqual(os.environ["HTTP_PROXY"], "http://do-sistema:1")  # ambiente prevalece

    def test_dias(self):
        self.assertEqual(self.cfg("LEMBRETE_DIAS=seg,sab\n").lembrete_dias, {0, 5})

    def test_ate_menor_ou_igual(self):
        for extra in ("LEMBRETE_ATE=17:00\n", "LEMBRETE_ATE=18:00\n"):
            with self.assertRaises(ErroConfig):
                self.cfg(extra)

    def test_repetir(self):
        self.assertEqual(self.cfg("LEMBRETE_REPETIR=20:00\n").lembrete_repetir, time(20, 0))
        for v in ("17:00", "23:00", "22:00"):
            with self.assertRaises(ErroConfig):
                self.cfg(f"LEMBRETE_REPETIR={v}\n")

    def test_piloto(self):
        self.assertTrue(self.cfg("PILOTO=sim\n").piloto)
        self.assertFalse(self.cfg("PILOTO=nao\n").piloto)
        with self.assertRaises(ErroConfig):
            self.cfg("PILOTO=talvez\n")

    def test_token_invalido_nao_vaza(self):
        ruim = "SEGREDO-123:curto"
        f = self.env(f"TELEGRAM_TOKEN={ruim}\nADMIN_IDS=1\n")
        with self.assertRaises(ErroConfig) as cm:
            carregar_config(self.dir, f)
        self.assertNotIn(ruim, str(cm.exception))
        self.assertNotIn("SEGREDO", str(cm.exception))

    def test_acumula_erros_pt(self):
        f = self.env("MODO=x\nLEMBRETE_HORA=25:00\n")
        with self.assertRaises(ErroConfig) as cm:
            carregar_config(self.dir, f)
        m = str(cm.exception)
        for chave in ("TELEGRAM_TOKEN", "ADMIN_IDS", "MODO", "LEMBRETE_HORA"):
            self.assertIn(chave, m)

    def test_sem_token(self):
        f = self.env("TELEGRAM_TOKEN=\nADMIN_IDS=\n")
        c = carregar_config(self.dir, f, exigir_token=False)
        self.assertEqual(c.token, "")

    def test_exemplo_valido_sem_token(self):
        c = carregar_config(PASTA, PASTA / ".env.exemplo", exigir_token=False)
        self.assertEqual(c.lembrete_hora, time(18, 0))

    def test_exemplo_lista_14_variaveis(self):
        d = ler_env(PASTA / ".env.exemplo")
        esperadas = {"TELEGRAM_TOKEN", "ADMIN_IDS", "FUSO", "LEMBRETE_HORA",
                     "LEMBRETE_DIAS", "LEMBRETE_ATE", "LEMBRETE_REPETIR", "MODO",
                     "AUTORIZACAO", "PILOTO", "DADOS_DIR", "BACKUP_DIR", "BACKUP_HORA",
                     "BACKUP_MANTER_DIAS", "CAMPOS_ARQUIVO", "LOG_NIVEL"}
        self.assertEqual(set(d), esperadas)
        self.assertEqual(d["TELEGRAM_TOKEN"], "")
        self.assertEqual(d["ADMIN_IDS"], "")

    def test_repr_str_mascaram(self):
        c = self.cfg()
        self.assertNotIn(TOKEN, repr(c))
        self.assertNotIn(TOKEN, str(c))
        self.assertIn("***", repr(c))
        self.assertIsInstance(c, Config)

    def test_caminho_absoluto(self):
        alvo = self.dir / "abs"
        self.assertEqual(self.cfg(f"DADOS_DIR={alvo}\n").dados_dir, alvo)


class TestTempo(unittest.TestCase):
    def test_belem_offset(self):
        dt = datetime(2026, 12, 14, 6, 0, tzinfo=tempo.fuso("America/Belem"))
        self.assertEqual(dt.utcoffset().total_seconds(), -3 * 3600)
        self.assertEqual(tempo.iso(dt), "2026-12-14T06:00:00-03:00")

    def test_fallback_sem_tzdata(self):
        with mock.patch.object(tempo, "ZoneInfo", side_effect=ZoneInfoNotFoundError("x")):
            tz = tempo.fuso("America/Belem")
            self.assertEqual(datetime(2026, 12, 14, tzinfo=tz).utcoffset().total_seconds(), -10800)
            with self.assertRaises(ValueError) as cm:
                tempo.fuso("Mars/Base")
            self.assertIn("Fuso", str(cm.exception))

    def test_formatos(self):
        self.assertEqual(tempo.fmt_data(date(2026, 12, 14)), "14/12/2026")
        dt = datetime(2026, 12, 4, 7, 5, tzinfo=tempo.fuso("America/Belem"))
        self.assertEqual(tempo.fmt_data_hora(dt), "04/12/2026 07:05")
        self.assertIsNotNone(tempo.agora(tempo.fuso("America/Belem")).tzinfo)


if __name__ == "__main__":
    unittest.main()
