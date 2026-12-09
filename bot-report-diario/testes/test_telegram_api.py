"""Testes do cliente da Bot API, sem rede (urlopen substituído por mock)."""

import json
import os
import tempfile
import unittest
import urllib.error
from io import BytesIO
from unittest import mock

from botreport.telegram_api import ErroRede, ErroTelegram, TelegramAPI
from botreport.tipos import Envio
from testes.falso_telegram import FalsoTelegram, editada, msg

TOKEN = "123456:TOKEN-SECRETO-FALSO"


class RespostaFalsa:
    def __init__(self, dados):
        self._b = json.dumps(dados).encode()

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Registro:
    """Substituto de urlopen que guarda as requisições."""

    def __init__(self, resposta=None):
        self.chamadas = []
        self.resposta = resposta if resposta is not None else {"ok": True, "result": {"x": 1}}

    def __call__(self, req, timeout=None):
        self.chamadas.append((req, timeout))
        if isinstance(self.resposta, Exception):
            raise self.resposta
        return RespostaFalsa(self.resposta)

    def corpo(self, i=-1):
        return json.loads(self.chamadas[i][0].data)


def usar(reg):
    return mock.patch("urllib.request.urlopen", reg)


class TestTelegramAPI(unittest.TestCase):
    def setUp(self):
        self.api = TelegramAPI(TOKEN)

    def test_url_e_corpo_get_me(self):
        reg = Registro()
        with usar(reg):
            self.assertEqual(self.api.get_me(), {"x": 1})
        req = reg.chamadas[0][0]
        self.assertEqual(req.full_url, f"https://api.telegram.org/bot{TOKEN}/getMe")
        self.assertEqual(req.get_method(), "POST")

    def test_get_updates_parametros_e_timeout_de_socket(self):
        reg = Registro({"ok": True, "result": []})
        with usar(reg):
            self.api.get_updates(offset=5, timeout=25)
        self.assertEqual(reg.corpo(), {
            "offset": 5, "timeout": 25,
            "allowed_updates": ["message", "edited_message", "callback_query"]})
        self.assertEqual(reg.chamadas[0][1], 35)

    def test_teclado_e_remover(self):
        reg = Registro()
        with usar(reg):
            self.api.send_message(1, "oi", teclado=[["A", "B"], ["C"]])
            self.api.send_message(1, "tchau", remover_teclado=True)
            self.api.send_message(1, "puro")
        self.assertEqual(reg.corpo(0)["reply_markup"], {
            "keyboard": [[{"text": "A"}, {"text": "B"}], [{"text": "C"}]],
            "resize_keyboard": True, "one_time_keyboard": False})
        self.assertEqual(reg.corpo(1)["reply_markup"], {"remove_keyboard": True})
        self.assertNotIn("reply_markup", reg.corpo(2))
        self.assertNotIn("parse_mode", reg.corpo(2))

    def test_divide_texto_longo_com_teclado_so_na_ultima(self):
        texto = "\n".join(["x" * 99] * 90)[:9000]
        reg = Registro()
        with usar(reg):
            self.api.send_message(7, texto, teclado=[["OK"]])
        self.assertEqual(len(reg.chamadas), 3)
        corpos = [reg.corpo(i) for i in range(3)]
        for c in corpos:
            self.assertLessEqual(len(c["text"]), 4096)
        self.assertNotIn("reply_markup", corpos[0])
        self.assertNotIn("reply_markup", corpos[1])
        self.assertIn("reply_markup", corpos[2])

    def test_divide_texto_sem_quebra_de_linha(self):
        reg = Registro()
        with usar(reg):
            self.api.send_message(7, "y" * 9000)
        self.assertEqual(len(reg.chamadas), 3)
        self.assertEqual("".join(reg.corpo(i)["text"] for i in range(3)), "y" * 9000)

    def test_erro_telegram_com_retry_after(self):
        reg = Registro({"ok": False, "error_code": 429, "description": "Too Many Requests",
                        "parameters": {"retry_after": 7}})
        with usar(reg), self.assertRaises(ErroTelegram) as c:
            self.api.send_message(1, "oi")
        self.assertEqual(c.exception.codigo, 429)
        self.assertEqual(c.exception.retry_after, 7)
        self.assertNotIn(TOKEN, str(c.exception))
        self.assertNotIn("TOKEN-SECRETO", repr(c.exception))

    def test_erro_http_com_json_vira_erro_telegram(self):
        corpo = json.dumps({"ok": False, "error_code": 409, "description": "Conflict"}).encode()
        erro = urllib.error.HTTPError(f"https://x/bot{TOKEN}/getUpdates", 409, "Conflict", {}, BytesIO(corpo))
        with usar(Registro(erro)), self.assertRaises(ErroTelegram) as c:
            self.api.get_updates(0)
        self.assertEqual(c.exception.codigo, 409)

    def test_erro_http_sem_json_vira_erro_rede_sem_token(self):
        erro = urllib.error.HTTPError(f"https://x/bot{TOKEN}/getMe", 502, "Bad", {}, BytesIO(b"<html>"))
        with usar(Registro(erro)), self.assertRaises(ErroRede) as c:
            self.api.get_me()
        self.assertNotIn(TOKEN, str(c.exception))
        self.assertNotIn(TOKEN, repr(c.exception))

    def test_falha_de_rede_sem_token(self):
        erro = urllib.error.URLError(f"falha em https://api.telegram.org/bot{TOKEN}/getMe")
        for e in (erro, TimeoutError(f"timeout {TOKEN}"), ConnectionError(TOKEN)):
            with usar(Registro(e)), self.assertRaises(ErroRede) as c:
                self.api.get_me()
            self.assertNotIn(TOKEN, str(c.exception))
            self.assertNotIn(TOKEN, repr(c.exception))
            self.assertIsNone(c.exception.__cause__)
            self.assertTrue(c.exception.__suppress_context__)
        self.assertNotIn(TOKEN, repr(self.api))

    def test_multipart_contem_nome_do_arquivo(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "relatorio.csv")
            with open(caminho, "wb") as f:
                f.write(b"a;b\n1;2\n")
            reg = Registro()
            with usar(reg):
                self.api.enviar(Envio(chat_id=9, texto="", documento=caminho, legenda="Legenda X"))
        req = reg.chamadas[0][0]
        self.assertTrue(req.full_url.endswith("/sendDocument"))
        tipo = req.get_header("Content-type")
        self.assertTrue(tipo.startswith("multipart/form-data; boundary="))
        limite = tipo.split("boundary=")[1]
        corpo = req.data.decode("utf-8")
        self.assertIn('filename="relatorio.csv"', corpo)
        self.assertIn('name="chat_id"\r\n\r\n9', corpo)
        self.assertIn("Legenda X", corpo)
        self.assertIn("a;b\n1;2\n", corpo)
        self.assertTrue(corpo.endswith(f"--{limite}--\r\n"))

    def test_enviar_texto_e_set_my_commands(self):
        reg = Registro()
        with usar(reg):
            self.api.enviar(Envio(chat_id=3, texto="olá"))
            self.api.set_my_commands([("start", "Iniciar"), ("ajuda", "Ajuda")])
        self.assertEqual(reg.corpo(0), {"chat_id": 3, "text": "olá"})
        self.assertTrue(reg.chamadas[1][0].full_url.endswith("/setMyCommands"))
        self.assertEqual(reg.corpo(1)["commands"][1], {"command": "ajuda", "description": "Ajuda"})


class TestFalsoTelegram(unittest.TestCase):
    def test_get_updates_filtra_por_offset(self):
        f = FalsoTelegram()
        f.updates = [msg(1, "a", 10), editada(1, "b", 11), msg(2, "c", 12)]
        self.assertEqual([u["update_id"] for u in f.get_updates(11)], [11, 12])
        u = f.updates[0]["message"]
        self.assertEqual(u["chat"], {"type": "private", "id": 1,
                                     "first_name": "Fulano Teste", "username": "fulano_teste"})
        self.assertEqual(u["from"]["id"], 1)
        self.assertIn("edited_message", f.updates[1])

    def test_enviadas_e_falhar_proximo(self):
        f = FalsoTelegram()
        f.enviar(Envio(chat_id=1, texto="oi"))
        self.assertEqual(f.enviadas[0].texto, "oi")
        f.falhar_proximo = ErroRede("getMe", "x")
        with self.assertRaises(ErroRede):
            f.get_me()
        self.assertEqual(f.get_me()["is_bot"], True)


if __name__ == "__main__":
    unittest.main()
