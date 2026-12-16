"""Testes do gerador de web/config.js: valores fictícios, só em diretório temporário."""
import base64
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import gerar_config_web as g

RAIZ = Path(__file__).resolve().parents[2]
URL = "https://abcdefgh.supabase.co"


def jwt(role: str) -> str:
    def b(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()
    return f"{b({'alg': 'HS256'})}.{b({'role': role})}.assinatura"


class GerarConfigWeb(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.saida = self.tmp / "config.js"
        self.env_inexistente = self.tmp / "sem.env"

    def gerar(self, chave, url=URL):
        return g.gerar(self.env_inexistente, self.saida, {"SUPABASE_URL": url, "SUPABASE_CHAVE_PUBLICA": chave})

    def test_secreta_recusada(self):
        for chave in ("sb_secret_abc123", "sb_service_role_abc"):
            with self.assertRaises(g.ConfiguracaoInvalida):
                self.gerar(chave)
        self.assertFalse(self.saida.exists())

    def test_jwt_service_role_recusada(self):
        with self.assertRaises(g.ConfiguracaoInvalida):
            self.gerar(jwt("service_role"))
        self.assertFalse(self.saida.exists())

    def test_jwt_anon_valida(self):
        self.gerar(jwt("anon"))
        self.assertTrue(self.saida.exists())

    def test_publishable_grava(self):
        chave = "sb_publishable_FICTICIA_123"
        self.gerar(chave)
        txt = self.saida.read_text(encoding="utf-8")
        self.assertTrue(txt.startswith("window.PAINEL_CONFIG = "))
        dados = json.loads(txt[len("window.PAINEL_CONFIG = "):].rstrip(";\n"))
        self.assertEqual(dados, {"supabaseUrl": URL, "chavePublica": chave})

    def test_url_invalida(self):
        for url in ("http://x.supabase.co", "https://x.supabase.co/rest/v1", "https://exemplo.com"):
            with self.assertRaises(g.ConfiguracaoInvalida):
                self.gerar("sb_publishable_ok", url)

    @unittest.skipUnless(shutil.which("node"), "node ausente")
    def test_mjs_equivalente(self):
        import os
        def rodar(chave):
            env = dict(os.environ, SUPABASE_URL=URL, SUPABASE_CHAVE_PUBLICA=chave)
            return subprocess.run(["node", str(RAIZ / "scripts" / "gerar_config_web.mjs"), "--saida", str(self.saida)],
                                  env=env, capture_output=True, text=True)
        self.assertEqual(rodar("sb_secret_x").returncode, 2)
        self.assertEqual(rodar(jwt("service_role")).returncode, 2)
        self.assertFalse(self.saida.exists())
        self.assertEqual(rodar("sb_publishable_FICTICIA_123").returncode, 0)
        self.assertIn("sb_publishable_FICTICIA_123", self.saida.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
