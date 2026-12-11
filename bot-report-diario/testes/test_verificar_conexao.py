"""Testes de verificar_conexao.main com o Telegram falso (sem rede)."""

import contextlib
import io
import unittest
from datetime import time
from pathlib import Path

import verificar_conexao
from botreport.config import Config
from botreport.telegram_api import ErroRede, ErroTelegram
from testes.falso_telegram import FalsoTelegram

TOKEN = "123456:TOKEN-SECRETO-FALSO-ABCDEFGHIJKLMNOP"


def config(admins=(10, 20)):
    return Config(
        token=TOKEN, admin_ids=frozenset(admins), fuso="America/Belem",
        lembrete_hora=time(18), lembrete_dias=frozenset({0}), lembrete_ate=time(22),
        lembrete_repetir=None, modo="ambos", autorizacao="lista",
        piloto=True,
        dados_dir=Path("d"), backup_dir=Path("b"), backup_hora=time(23, 30),
        backup_manter_dias=30, campos_arquivo=Path("c.json"), log_nivel="INFO",
    )


def rodar(api, cfg=None):
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        codigo = verificar_conexao.main(api=api, config=cfg or config())
    return codigo, saida.getvalue()


class TestVerificarConexao(unittest.TestCase):
    def test_tudo_ok(self):
        api = FalsoTelegram()
        codigo, saida = rodar(api)
        self.assertEqual(codigo, 0)
        self.assertIn("Bot: @bot_teste (id 1)", saida)
        self.assertEqual([e.chat_id for e in api.enviadas], [10, 20])
        self.assertTrue(api.enviadas[0].texto.startswith(
            "Teste de conexão do bot de report: OK em "))
        self.assertNotIn(TOKEN, saida)

    def test_webhook(self):
        api = FalsoTelegram()
        api.webhook_url = "https://exemplo.com/hook"
        codigo, saida = rodar(api)
        self.assertEqual(codigo, 1)
        self.assertIn("ATENÇÃO: este token tem webhook", saida)
        self.assertEqual(api.enviadas, [])
        self.assertNotIn(TOKEN, saida)

    def test_erro_rede(self):
        api = FalsoTelegram()
        api.falhar_proximo = ErroRede("getMe", "URLError")
        codigo, saida = rodar(api)
        self.assertEqual(codigo, 1)
        self.assertIn("Sem acesso a api.telegram.org", saida)
        self.assertNotIn(TOKEN, saida)

    def test_admin_sem_start(self):
        api = FalsoTelegram()
        original = api.send_message

        def enviar(chat_id, texto, **kw):
            if chat_id == 20:
                raise ErroTelegram("sendMessage", 403, "Forbidden")
            return original(chat_id, texto, **kw)

        api.send_message = enviar
        codigo, saida = rodar(api)
        self.assertEqual(codigo, 1)
        self.assertIn("Administrador 10: OK", saida)
        self.assertIn("ainda não enviou /start ao bot", saida)


if __name__ == "__main__":
    unittest.main()
