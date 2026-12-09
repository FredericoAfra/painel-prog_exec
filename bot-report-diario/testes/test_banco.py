"""Testes do banco SQLite local."""

import json
import tempfile
import unittest
from pathlib import Path

from botreport import banco as bd

T = "2026-12-14T18:00:00-03:00"


def upd(uid, texto="Olá", chave="message"):
    return {"update_id": uid, chave: {"message_id": 1, "date": 1797000000,
            "from": {"id": 111111111, "first_name": "Fulano", "last_name": "Teste"},
            "chat": {"id": 111111111}, "text": texto}}


class TestBanco(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = Path(self.tmp.name) / "sub" / bd.NOME_BANCO
        self.b = bd.abrir(self.caminho)

    def tearDown(self):
        try:
            self.b.fechar()
        except Exception:
            pass
        self.tmp.cleanup()

    def test_schema_versao(self):
        self.assertEqual(self.b.meta_get("schema_versao"), "1")

    def test_update_repetido_nao_duplica(self):
        self.assertIsNotNone(self.b.gravar_mensagem(upd(1), T))
        self.assertIsNone(self.b.gravar_mensagem(upd(1), T))

    def test_json_bruto_com_acentos(self):
        u = upd(2, "Manutenção às 18h — não houve")
        i = self.b.gravar_mensagem(u, T)
        m = self.b.mensagem(i)
        self.assertIn("Manutenção", m["json_bruto"])
        self.assertEqual(json.loads(m["json_bruto"]), u)
        self.assertEqual(m["user_nome"], "Fulano Teste")
        self.assertEqual(m["tipo"], "message")
        self.assertTrue(m["data_telegram"].endswith("-03:00"))

    def test_tipos(self):
        self.assertEqual(self.b.mensagem(self.b.gravar_mensagem(upd(3, chave="edited_message"), T))["tipo"], "edited_message")
        cb = {"update_id": 4, "callback_query": {"id": "x", "from": {"id": 5, "first_name": "A"}, "data": "pular"}}
        m = self.b.mensagem(self.b.gravar_mensagem(cb, T))
        self.assertEqual((m["tipo"], m["texto"], m["user_id"]), ("callback_query", "pular", 5))
        m = self.b.mensagem(self.b.gravar_mensagem({"update_id": 5, "poll": {}}, T))
        self.assertEqual(m["tipo"], "outro")

    def test_offset_persiste(self):
        self.assertEqual(self.b.get_offset(), 0)
        self.b.set_offset(42)
        self.b.fechar()
        b2 = bd.abrir(self.caminho)
        self.assertEqual(b2.get_offset(), 42)
        b2.fechar()

    def test_usuarios(self):
        self.b.upsert_usuario(1, "A", "a", T)
        self.assertFalse(self.b.esta_autorizado(1))
        self.b.autorizar(1, 9, T)
        self.b.upsert_usuario(1, "A2", "a2", T)
        self.assertTrue(self.b.esta_autorizado(1))
        self.b.autorizar(2, 9, T)  # cria
        self.assertEqual(len(self.b.listar_usuarios()), 2)
        self.b.desautorizar(1)
        self.assertEqual([u["user_id"] for u in self.b.listar_autorizados()], [2])

    def test_sessao(self):
        self.assertIsNone(self.b.ler_sessao(1))
        self.b.gravar_sessao(1, {"passo": "ação"}, T)
        self.assertEqual(self.b.ler_sessao(1), {"passo": "ação"})
        self.b.apagar_sessao(1)
        self.assertIsNone(self.b.ler_sessao(1))

    def _rep(self, data="2026-12-14", sub=None, valores=None):
        return self.b.gravar_report(1, data, T, T, "campo_a_campo", "v1",
                                    valores or {"nota": "123"}, None, sub, [1, 2])

    def test_correcao_mantem_versao_antiga(self):
        a = self._rep()
        b = self._rep(sub=a, valores={"nota": "456"})
        vig = self.b.reports_periodo("2026-12-14", "2026-12-14")
        self.assertEqual([r["id"] for r in vig], [b])
        todos = self.b.reports_periodo("2026-12-14", "2026-12-14", apenas_vigentes=False)
        self.assertEqual([r["id"] for r in todos], [a, b])
        self.assertEqual(self.b.report(a)["valores"], {"nota": "123"})
        self.assertEqual(self.b.report(b)["substitui_id"], a)
        self.assertEqual(self.b.ultimo_report(1)["id"], b)
        self.assertEqual(self.b.report(b)["mensagem_ids"], [1, 2])

    def test_cadeia_de_correcoes(self):
        a = self._rep()
        b = self._rep(sub=a)
        c = self._rep(sub=b)
        self.assertEqual([r["id"] for r in self.b.reports_periodo("2026-12-14", "2026-12-14")], [c])
        self.assertEqual(self.b.ultimo_report(1)["id"], c)
        self.assertEqual(len(self.b.reports_periodo("2026-12-14", "2026-12-14", False)), 3)

    def test_correcoes_concorrentes_recusadas(self):
        a = self._rep()
        b = self._rep(sub=a)
        with self.assertRaises(bd.ErroBanco):
            self._rep(sub=a)
        self.assertEqual([r["id"] for r in self.b.reports_periodo("2026-12-14", "2026-12-14")], [b])
        self.assertEqual(len(self.b.reports_periodo("2026-12-14", "2026-12-14", False)), 2)

    def test_substitui_id_invalido(self):
        a = self._rep()
        with self.assertRaises(bd.ErroBanco):
            self._rep(sub=999)
        with self.assertRaises(bd.ErroBanco):
            self.b.gravar_report(2, "2026-12-14", T, T, "m", "v1", {}, None, a, [])

    def test_update_sem_campo_obrigatorio_nao_e_silenciado(self):
        with self.assertRaises(Exception):
            self.b.gravar_mensagem({"message": {}}, T)

    def test_varios_reports_no_dia_e_periodo(self):
        a = self._rep()
        b = self._rep()
        self._rep(data="2026-12-20")
        self.assertEqual(self.b.ultimo_report(1, "2026-12-14")["id"], b)
        self.assertEqual(len(self.b.reports_periodo("2026-12-14", "2026-12-14")), 2)
        self.assertTrue(self.b.tem_report(1, "2026-12-14"))
        self.assertFalse(self.b.tem_report(1, "2026-12-15"))
        self.assertFalse(self.b.tem_report(2, "2026-12-14"))
        self.assertIsNone(self.b.ultimo_report(1, "2026-12-15"))
        self.assertIsNotNone(a)

    def test_lembrete(self):
        self.assertFalse(self.b.lembrete_enviado(1, "2026-12-14", "principal"))
        self.b.registrar_lembrete(1, "2026-12-14", "principal", T, False, "erro")
        self.assertTrue(self.b.lembrete_enviado(1, "2026-12-14", "principal"))
        self.assertFalse(self.b.lembrete_enviado(1, "2026-12-14", "repeticao"))
        self.b.registrar_lembrete(1, "2026-12-14", "principal", T, True)


if __name__ == "__main__":
    unittest.main()
