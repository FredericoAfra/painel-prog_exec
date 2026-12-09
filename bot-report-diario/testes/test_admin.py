"""Testes dos comandos de administrador (F8, R25). Dados fictícios."""

import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from botreport import banco as bd
from botreport import tempo
from botreport.admin import tratar_admin
from botreport.campos import carregar_campos

T = "2026-12-14T18:30:00-03:00"
TZ = tempo.fuso("America/Belem")
ADMIN, COMUM = 1000, 2000


class Cfg:
    admin_ids = frozenset({ADMIN})
    fuso = "America/Belem"
    dados_dir = None

    def __repr__(self):
        return "Cfg(token='***')"


def upd(uid, texto):
    return {"update_id": 1, "message": {"from": {"id": uid}, "chat": {"id": uid}, "text": texto}}


class TestAdmin(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cfg = Cfg()
        self.cfg.dados_dir = Path(self.tmp.name) / "dados"
        self.b = bd.abrir(self.cfg.dados_dir / bd.NOME_BANCO)
        self.campos = carregar_campos()
        self.agora = datetime(2026, 12, 14, 9, 0, tzinfo=TZ)
        self.b.upsert_usuario(COMUM, "Beltrano Teste", "beltrano", T)

    def tearDown(self):
        self.b.fechar()
        self.tmp.cleanup()

    def run_(self, uid, texto):
        return tratar_admin(upd(uid, texto), self.b, self.cfg, self.campos, lambda: self.agora)

    def test_nao_admin_recebe_none_em_todos(self):
        for t in ("/autorizar 5", "/remover 5", "/usuarios", "/exportar"):
            self.assertIsNone(self.run_(COMUM, t))
        self.assertFalse(self.b.esta_autorizado(5))
        self.assertFalse((self.cfg.dados_dir / "exportacoes").exists())

    def test_nao_comando_ou_outro_comando_none(self):
        self.assertIsNone(self.run_(ADMIN, "bom dia"))
        self.assertIsNone(self.run_(ADMIN, "/report"))
        self.assertIsNone(tratar_admin({"update_id": 1}, self.b, self.cfg, self.campos, self.agora))

    def test_autorizar(self):
        r = self.run_(ADMIN, "/autorizar@MeuBot 777")
        self.assertTrue(self.b.esta_autorizado(777))
        self.assertEqual(len(r), 2)
        self.assertEqual((r[0].chat_id, r[0].texto), (ADMIN, "ID 777 autorizado."))
        self.assertEqual(r[1].chat_id, 777)
        self.assertIn("Acesso liberado", r[1].texto)

    def test_autorizar_id_invalido(self):
        for t in ("/autorizar", "/autorizar abc", "/autorizar 1 2", "/autorizar -5",
                  "/autorizar 0", "/autorizar 12345678901234567890", "/autorizar ١٢٣"):
            r = self.run_(ADMIN, t)
            self.assertEqual(len(r), 1)
            self.assertTrue(r[0].texto.startswith("Uso:"))
        self.assertEqual(len(self.b.listar_autorizados()), 0)

    def test_remover(self):
        self.b.autorizar(COMUM, ADMIN, T)
        r = self.run_(ADMIN, "/remover 2000")
        self.assertEqual(r[0].texto, "ID 2000 removido.")
        self.assertFalse(self.b.esta_autorizado(COMUM))
        self.assertTrue(self.run_(ADMIN, "/remover x")[0].texto.startswith("Uso:"))

    def test_usuarios(self):
        self.b.upsert_usuario(3000, "Ana Teste", None, T)
        self.b.autorizar(COMUM, ADMIN, T)
        self.b.gravar_report(COMUM, "2026-12-13", T, T, "formulario", "1", {"placa": "X"})
        r = self.run_(ADMIN, "/usuarios")
        t = r[0].texto
        self.assertIn("2000 | Beltrano Teste | @beltrano | sim | 13/12/2026", t)
        self.assertIn("3000 | Ana Teste | — | não | —", t)
        self.assertLess(t.index("Ana Teste"), t.index("Beltrano"))
        self.assertEqual(r[0].chat_id, ADMIN)

    def test_exportar_padrao_e_periodo(self):
        self.b.gravar_report(COMUM, "2026-12-13", T, T, "formulario", "1", {"placa": "X"})
        r = self.run_(ADMIN, "/exportar")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].chat_id, ADMIN)
        self.assertTrue(Path(r[0].documento).is_file())
        self.assertEqual(r[0].legenda, "Reports de 01/12/2026 a 14/12/2026: 1 linhas")
        r = self.run_(ADMIN, "/exportar 2026-11-01 2026-11-30")
        self.assertEqual(r[0].legenda, "Reports de 01/11/2026 a 30/11/2026: 0 linhas")
        self.assertTrue(Path(r[0].documento).is_file())

    def test_exportar_datas_invalidas(self):
        for t in ("/exportar 2026-13-01 2026-12-01", "/exportar 2026-12-10",
                  "/exportar 2026-12-10 2026-12-01", "/exportar a b", "/exportar ../x ../y"):
            r = self.run_(ADMIN, t)
            self.assertTrue(r[0].texto.startswith("Uso:"), t)
            self.assertIsNone(r[0].documento)


if __name__ == "__main__":
    unittest.main()
