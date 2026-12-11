"""Testes da agenda (lembretes e backup). Dados fictícios; 'agora' injetado."""

import dataclasses
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from botreport import banco as bd
from botreport.agenda import backup_devido, lembretes_devidos
from botreport.campos import carregar_campos
from botreport.config import carregar_config
from botreport.tempo import fuso

PASTA = Path(__file__).resolve().parent.parent
TZ = fuso("America/Belem")
HOJE = "2026-12-14"  # segunda-feira
A, B, C, X = 1001, 1002, 1003, 1004


def em(dia, h, m=0):
    return datetime(2026, 12, dia, h, m, tzinfo=TZ)


class TestAgenda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = bd.abrir(Path(self.tmp.name) / bd.NOME_BANCO)
        self.cfg = carregar_config(Path(self.tmp.name), exigir_token=False)
        self.campos = carregar_campos(str(PASTA / "campos.json"))
        for u in (A, B, C):
            self.b.autorizar(u, 1, "2026-12-01T08:00:00-03:00")
        self.b.upsert_usuario(X, "Nao Autorizado", None, "2026-12-01T08:00:00-03:00")
        self.b.gravar_report(A, HOJE, "2026-12-14T10:10:00-03:00", "2026-12-14T10:12:00-03:00",
                             "campo_a_campo", "v1", {"nota": "1"}, None, None, [])
        self.b.gravar_sessao(C, {"data_referencia": HOJE, "iniciada_em": "2026-12-14T17:50:00-03:00"},
                             "2026-12-14T17:50:00-03:00")

    def tearDown(self):
        self.b.fechar()
        self.tmp.cleanup()

    def ids(self, agora, cfg=None):
        return [(u, t) for u, t, _ in lembretes_devidos(self.b, cfg or self.cfg, self.campos, agora)]

    def registrar(self, lista, tipo=None):
        for u, t, _ in lista:
            self.b.registrar_lembrete(u, HOJE, tipo or t, "x", True)

    def test_antes_das_18(self):
        self.assertEqual(self.ids(em(14, 17, 59)), [])

    def test_18_so_b_e_nao_repete(self):
        r = lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0))
        self.assertEqual([(u, t) for u, t, _ in r], [(B, "principal")])
        self.registrar(r)
        self.assertEqual(self.ids(em(14, 18, 5)), [])

    def test_mensagem_e_teclado_ambos(self):
        env = lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0))[0][2]
        self.assertEqual(env.chat_id, B)
        self.assertIn("14/12/2026", env.texto)
        self.assertEqual(env.teclado, [["/report"], ["/formulario"]])

    def test_teclado_por_modo(self):
        for modo, esperado in (("perguntas", [["/report"]]), ("formulario", [["/formulario"]])):
            cfg = dataclasses.replace(self.cfg, modo=modo)
            env = lembretes_devidos(self.b, cfg, self.campos, em(14, 18, 0))[0][2]
            self.assertEqual(env.teclado, esperado)

    def test_sessao_cancelada_recebe_no_ciclo_seguinte(self):
        r = lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0))
        self.registrar(r)
        self.b.apagar_sessao(C)
        self.assertEqual(self.ids(em(14, 18, 5)), [(C, "principal")])

    def test_autorizado_as_19(self):
        self.registrar(lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0)))
        self.b.autorizar(2000, 1, "2026-12-14T19:00:00-03:00")
        self.assertEqual(self.ids(em(14, 19, 0)), [(2000, "principal")])

    def test_nao_autorizado_nunca_recebe(self):
        self.assertNotIn(X, [u for u, _ in self.ids(em(14, 18, 0))])

    def test_limite_22(self):
        self.assertEqual(self.ids(em(14, 22, 0)), [])
        self.assertEqual(self.ids(em(14, 21, 59)), [(B, "principal")])

    def test_report_de_ontem_nao_conta(self):
        self.b.gravar_report(B, "2026-12-13", "x", "x", "m", "v1", {}, None, None, [])
        self.assertEqual(self.ids(em(14, 18, 0)), [(B, "principal")])
        # report de hoje de A continua isentando A
        self.assertNotIn(A, [u for u, _ in self.ids(em(14, 18, 0))])

    def test_sessao_de_ontem_nao_conta(self):
        self.b.gravar_sessao(B, {"data_referencia": "2026-12-13"}, "x")
        self.assertEqual(self.ids(em(14, 18, 0)), [(B, "principal")])

    def test_sessao_de_hoje_sem_atividade_ha_12h_nao_isenta(self):
        self.b.gravar_sessao(B, {"data_referencia": HOJE, "iniciado_em": "2026-12-14T00:30:00-03:00",
                                 "atualizado_em": "2026-12-14T05:00:00-03:00"}, "x")
        # 18:00: 13h sem atividade -> recebe; sessão de C (sem datas) continua isentando
        self.assertEqual(self.ids(em(14, 18, 0)), [(B, "principal")])
        self.b.gravar_sessao(B, {"data_referencia": HOJE, "iniciado_em": "2026-12-14T00:30:00-03:00",
                                 "atualizado_em": "2026-12-14T07:00:00-03:00"}, "x")
        self.assertEqual(self.ids(em(14, 18, 0)), [])

    def test_janela_perdida_loga_info_uma_vez_por_dia(self):
        with self.assertLogs("botreport.agenda", "INFO") as cap:
            self.assertEqual(self.ids(em(14, 22, 30)), [])
            self.assertEqual(self.ids(em(14, 22, 35)), [])
            self.assertEqual(self.ids(em(14, 23, 0)), [])
        self.assertEqual(len(cap.records), 1)
        self.assertEqual(
            cap.records[0].getMessage(),
            "lembrete de 14/12/2026 não enviado: bot voltou depois de LEMBRETE_ATE")
        # no dia seguinte (terça) loga de novo
        with self.assertLogs("botreport.agenda", "INFO") as cap:
            self.ids(em(15, 22, 30))
        self.assertEqual(len(cap.records), 1)

    def test_sem_log_se_lembrete_foi_enviado(self):
        self.registrar(lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0)))
        with self.assertNoLogs("botreport.agenda", "INFO"):
            self.ids(em(14, 22, 30))

    def test_domingo(self):
        self.assertEqual(self.ids(em(13, 18, 0)), [])

    def test_repeticao(self):
        from datetime import time
        cfg = dataclasses.replace(self.cfg, lembrete_repetir=time(20, 0))
        self.b.apagar_sessao(C)
        r = lembretes_devidos(self.b, cfg, self.campos, em(14, 18, 0))
        self.assertEqual({(u, t) for u, t, _ in r}, {(B, "principal"), (C, "principal")})
        self.registrar(r)
        self.assertEqual(self.ids(em(14, 19, 59), cfg), [])
        # B reporta entre 18:00 e 20:00: não recebe a repetição
        self.b.gravar_report(B, HOJE, "x", "x", "m", "v1", {}, None, None, [])
        r2 = lembretes_devidos(self.b, cfg, self.campos, em(14, 20, 0))
        self.assertEqual([(u, t) for u, t, _ in r2], [(C, "repeticao")])
        rep = [e for u, t, e in r2 if t == "repeticao"][0]
        self.assertIn("ainda não chegou", rep.texto)
        self.registrar(r2)
        self.assertEqual(self.ids(em(14, 20, 5), cfg), [])  # uma vez só

    def test_sem_repeticao_por_padrao(self):
        self.registrar(lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0)))
        self.assertEqual(self.ids(em(14, 21, 0)), [])

    def test_fuso_convertido(self):
        from datetime import timezone
        utc = datetime(2026, 12, 14, 21, 0, tzinfo=timezone.utc)  # 18:00 em Belém
        self.assertEqual(self.ids(utc), [(B, "principal")])

    def test_backup(self):
        self.assertFalse(backup_devido(self.b, self.cfg, em(14, 23, 29)))
        self.assertTrue(backup_devido(self.b, self.cfg, em(14, 23, 30)))
        self.b.meta_set("ultimo_backup_data", HOJE)
        self.assertFalse(backup_devido(self.b, self.cfg, em(14, 23, 45)))
        self.assertTrue(backup_devido(self.b, self.cfg, em(15, 23, 30)))


if __name__ == "__main__":
    unittest.main()
