"""Testes do laço principal (App), log, trava e bot_report.py. Dados fictícios, sem rede."""

import dataclasses
import logging
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime
from pathlib import Path

from botreport import banco as bd
from botreport.app import (COD_OK, COD_WEBHOOK, App, ErroInstancia, FiltroToken, Trava)
from botreport.campos import carregar_campos
from botreport.config import carregar_config
from botreport.formulario import gerar_modelo
from botreport.telegram_api import ErroRede, ErroTelegram, TelegramAPI
from botreport.tempo import fuso

from testes.falso_telegram import editada, msg

PASTA = Path(__file__).resolve().parent.parent
TZ = fuso("America/Belem")
ADMIN, U, V, X = 900, 1001, 1002, 1003
TOKEN = "123456:" + "A" * 35


def em(h, m=0, dia=14):  # 14/12/2026 é segunda-feira
    return datetime(2026, 12, dia, h, m, tzinfo=TZ)


class Relogio:
    def __init__(self, agora):
        self.agora = agora

    def __call__(self):
        return self.agora


class Parar(threading.Event):
    """Event que não espera de verdade e para após `max_esperas` esperas."""

    def __init__(self, max_esperas=1):
        super().__init__()
        self.esperas = []
        self.max_esperas = max_esperas

    def wait(self, timeout=None):
        self.esperas.append(timeout)
        if len(self.esperas) >= self.max_esperas:
            self.set()
        return self.is_set()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = bd.abrir(Path(self.tmp.name) / bd.NOME_BANCO)
        cfg = carregar_config(Path(self.tmp.name), exigir_token=False)
        self.cfg = dataclasses.replace(
            cfg, admin_ids=frozenset({ADMIN}), dados_dir=Path(self.tmp.name),
            backup_dir=Path(self.tmp.name) / "backups")
        self.campos = carregar_campos(str(PASTA / "campos.json"))
        self.tg = _Tg()
        self.rel = Relogio(em(8))
        self.app = App(self.cfg, self.campos, self.tg, self.b, self.rel)
        self.app.username = "bot_teste"
        for u in (U, V):
            self.b.autorizar(u, ADMIN, "2026-12-01T08:00:00-03:00")

    def tearDown(self):
        self.b.fechar()
        self.tmp.cleanup()

    def tg_msg(self, uid, texto, uid_upd, chat=None, tipo="private"):
        u = msg(uid, texto, uid_upd, data=int(self.rel().timestamp()))
        if chat is not None:
            u["message"]["chat"] = {"id": chat, "type": tipo}
        self.tg.updates.append(u)
        return u

    def para(self, uid):
        return [e for e in self.tg.enviadas if e.chat_id == uid]


from testes.falso_telegram import FalsoTelegram as _Tg  # noqa: E402


class TestCiclo(Base):
    def test_start_admin_grava_responde_e_avanca_offset(self):
        self.tg_msg(ADMIN, "/start", 10)
        self.assertEqual(self.app.ciclo(), 1)
        self.assertEqual(self.b.get_offset(), 11)
        self.assertEqual(self.b.mensagem(1)["update_id"], 10)
        self.assertIn("Comandos", self.para(ADMIN)[0].texto)
        self.assertEqual(self.app.ciclo(), 0)  # nada novo
        self.assertEqual(len(self.para(ADMIN)), 1)

    def test_falha_de_envio_nao_impede_offset_e_bruta_fica(self):
        self.tg_msg(U, "/report", 20)
        original = self.tg.enviar

        def falha(envio):
            raise ErroRede("sendMessage", "URLError")
        self.tg.enviar = falha
        self.app.ciclo()
        self.tg.enviar = original
        self.assertEqual(self.b.get_offset(), 21)
        self.assertEqual(self.b.mensagem(1)["texto"], "/report")
        # 403 também segue
        self.tg_msg(U, "/ajuda", 21)

        def bloqueado(envio):
            raise ErroTelegram("sendMessage", 403, "Forbidden: bot was blocked")
        self.tg.enviar = bloqueado
        self.app.ciclo()
        self.assertEqual(self.b.get_offset(), 22)

    def test_offset_nao_avanca_se_gravar_falhar(self):
        self.tg_msg(U, "/ajuda", 30)

        def falha(*a, **k):
            raise RuntimeError("disco")
        self.b.gravar_mensagem = falha
        with self.assertRaises(RuntimeError):
            self.app.ciclo()
        self.assertEqual(self.b.get_offset(), 0)

    def test_erro_no_tratamento_nao_trava(self):
        self.tg_msg(U, "/ajuda", 40)

        def falha(*a, **k):
            raise ValueError("bug")
        self.app.conversa.tratar = falha
        with self.assertLogs("botreport.app", "ERROR"):
            self.app.ciclo()
        self.assertEqual(self.b.get_offset(), 41)
        self.assertIsNotNone(self.b.mensagem(1))

    def test_erro_no_tratamento_avisa_o_usuario(self):
        self.tg_msg(U, "/ajuda", 42)

        def falha(*a, **k):
            raise ValueError("bug")
        self.app.conversa.tratar = falha
        with self.assertLogs("botreport.app", "ERROR"):
            self.app.ciclo()
        self.assertEqual([e.texto for e in self.para(U)],
                         ["Não consegui processar sua mensagem. Tente de novo em instantes."])
        self.assertEqual(self.b.get_offset(), 43)

    def test_erro_no_tratamento_e_no_aviso_nao_trava(self):
        self.tg_msg(U, "/ajuda", 44)

        def falha(*a, **k):
            raise ValueError("bug")

        def envio_falha(envio):
            raise ErroRede("sendMessage", "URLError")
        self.app.conversa.tratar = falha
        self.tg.enviar = envio_falha
        with self.assertLogs("botreport.app", "ERROR"):
            self.app.ciclo()
        self.assertEqual(self.b.get_offset(), 45)

    def test_update_duplicado_e_editada_so_gravam(self):
        u = self.tg_msg(U, "/ajuda", 50)
        self.app.ciclo()
        n = len(self.tg.enviadas)
        self.b.set_offset(0)
        self.app.ciclo()  # mesmo update_id de novo
        self.assertEqual(len(self.tg.enviadas), n)
        self.tg.updates.append(editada(U, "/ajuda", 51))
        self.app.ciclo()
        self.assertEqual(len(self.tg.enviadas), n)
        self.assertEqual(self.b.get_offset(), 52)

    def test_comando_para_outro_bot_ignorado_mas_gravado(self):
        self.tg_msg(U, "/report@OutroBot", 60)
        self.tg_msg(ADMIN, "/usuarios@OutroBot", 61)
        self.tg_msg(U, "/meuid@Bot_Teste", 62)  # este bot (caixa diferente)
        self.app.ciclo()
        textos = [e.texto for e in self.tg.enviadas]
        self.assertEqual(textos, [f"Seu ID é {U}"])
        self.assertEqual(self.b.get_offset(), 63)
        self.assertEqual(self.b._c.execute("SELECT COUNT(*) FROM mensagens").fetchone()[0], 3)
        self.assertIsNone(self.b.ler_sessao(U))

    def test_admin_antes_da_conversa_e_grupo(self):
        # não-admin tentando comando de admin em conversa privada: conversa trata (nada de admin)
        self.tg_msg(X, "/autorizar 5", 70)
        self.app.ciclo()
        self.assertFalse(self.b.esta_autorizado(5))
        # não-admin em grupo: nada
        self.tg.enviadas.clear()
        self.tg_msg(U, "/usuarios", 71, chat=-500, tipo="supergroup")
        self.app.ciclo()
        self.assertEqual(self.tg.enviadas, [])
        # admin em grupo: resposta vai ao privado do admin
        self.tg_msg(ADMIN, "/usuarios", 72, chat=-500, tipo="supergroup")
        self.app.ciclo()
        self.assertEqual([e.chat_id for e in self.tg.enviadas], [ADMIN])
        self.assertIn("ID |", self.tg.enviadas[0].texto)
        # admin autoriza em privado: gravado e avisa o alvo
        self.tg_msg(ADMIN, "/autorizar 5", 73)
        self.app.ciclo()
        self.assertTrue(self.b.esta_autorizado(5))
        self.assertIn(5, [e.chat_id for e in self.tg.enviadas])

    def test_resumo_longo_dividido_com_teclado_no_ultimo(self):
        enviados = []
        updates = self.tg.updates

        class ApiReal(TelegramAPI):
            def _chamar(self, metodo, corpo=None, **k):
                enviados.append((metodo, corpo))
                return {}

            def get_updates(self, offset, timeout=25):
                return [u for u in updates if u["update_id"] >= offset]

        app = App(self.cfg, self.campos, ApiReal(TOKEN), self.b, self.rel)
        app.username = "bot_teste"
        self.tg_msg(U, "/formulario", 80)
        app.ciclo()
        longo = "OBSERVACOES: " + "\n".join("linha " + "z" * 90 for _ in range(60))
        self.tg_msg(U, longo, 81)
        enviados.clear()
        app.ciclo()
        corpos = [c for m, c in enviados if m == "sendMessage"]
        self.assertGreater(len(corpos), 1)
        self.assertTrue(all(len(c["text"]) <= 4096 for c in corpos))
        self.assertNotIn("reply_markup", corpos[0])
        self.assertIn("keyboard", corpos[-1]["reply_markup"])


class TestAgenda(Base):
    def test_lembrete_as_18h_uma_vez_so_para_quem_nao_reportou(self):
        self.rel.agora = em(10)
        self.b.gravar_report(V, "2026-12-14", "2026-12-14T10:00:00-03:00",
                             "2026-12-14T10:05:00-03:00", "perguntas", self.campos.versao, {})
        self.rel.agora = em(18, 0)
        self.app.ciclo()
        self.app.ciclo()
        self.assertEqual(len(self.para(U)), 1)
        self.assertEqual(self.para(V), [])
        self.assertTrue(self.b.lembrete_enviado(U, "2026-12-14", "principal"))
        self.assertIn("/report", self.para(U)[0].texto)

    def test_falha_de_rede_nao_marca_lembrete_e_nao_insiste_a_cada_ciclo(self):
        self.rel.agora = em(18, 0)
        original = self.tg.enviar
        chamadas = []

        def falha(envio):
            chamadas.append(envio.chat_id)
            raise ErroRede("sendMessage", "URLError")
        self.tg.enviar = falha
        with self.assertLogs("botreport.app", "WARNING") as cm:
            self.app.ciclo()
            self.app.ciclo()
            self.app.ciclo()
        self.assertFalse(self.b.lembrete_enviado(U, "2026-12-14", "principal"))
        self.assertEqual(len(chamadas), 2)  # U e V, uma vez cada (espera de 5 min)
        avisos = [l for l in cm.output if "Lembrete" in l]
        self.assertEqual(len(avisos), 2)  # um aviso por usuário, sem repetir
        # depois da espera, tenta de novo e, ao conseguir, registra
        self.tg.enviar = original
        self.rel.agora = em(18, 6)
        self.app.ciclo()
        self.assertTrue(self.b.lembrete_enviado(U, "2026-12-14", "principal"))
        self.assertTrue(self.b.lembrete_enviado(V, "2026-12-14", "principal"))

    def test_backup_devido_feito_uma_vez(self):
        self.rel.agora = em(23, 40)
        self.app.ciclo()
        self.app.ciclo()
        self.assertEqual(self.b.meta_get("ultimo_backup_data"), "2026-12-14")
        self.assertEqual(len(list((Path(self.tmp.name) / "backups").glob("*.sqlite3"))), 1)

    def test_erro_de_backup_nao_para_e_nao_repete_a_cada_ciclo(self):
        self.rel.agora = em(23, 40)
        self.cfg = dataclasses.replace(self.cfg, dados_dir=Path(self.tmp.name) / "inexistente")
        self.app.config = self.cfg
        with self.assertLogs("botreport.app", "ERROR") as cm:
            self.app.ciclo()
            self.app.ciclo()
        self.assertEqual(len(cm.output), 1)
        self.assertIsNone(self.b.meta_get("ultimo_backup_data"))


class TestExecutar(Base):
    def test_webhook_codigo_2_sem_apagar(self):
        self.tg.webhook_url = "https://exemplo.test/hook"
        with self.assertLogs("botreport.app", "ERROR") as cm:
            codigo = self.app.executar(threading.Event())
        self.assertEqual(codigo, COD_WEBHOOK)
        self.assertIn("webhook", cm.output[0])
        self.assertEqual(self.tg.webhook_url, "https://exemplo.test/hook")

    def test_partida_registra_comandos_e_username(self):
        self.app.username = None
        parar = threading.Event()
        parar.set()
        self.assertEqual(self.app.executar(parar), COD_OK)  # parar já acionado: não parte
        self.assertIsNone(self.app.preparar())
        self.assertEqual(self.app.username, "bot_teste")
        nomes = [c for c, _ in self.tg.comandos]
        self.assertEqual(nomes, ["report", "novo", "formulario", "cancelar", "corrigir",
                                 "meuid", "ajuda"])
        self.assertEqual(dict(self.tg.comandos)["novo"], "Outro report (outra NOTA)")

    def test_erro_rede_no_get_updates_nao_derruba(self):
        original = self.tg.get_updates
        n = {"c": 0}

        def get_updates(offset, timeout=25):
            n["c"] += 1
            if n["c"] <= 2:
                raise ErroRede("getUpdates", "URLError")
            return original(offset, timeout)
        self.tg.get_updates = get_updates
        self.tg_msg(ADMIN, "/start", 90)
        parar = Parar(max_esperas=3)  # 2 esperas de erro + 1 ciclo ok? para após 3
        parar.max_esperas = 2
        codigo = self.app.executar(parar)
        self.assertEqual(codigo, COD_OK)
        self.assertEqual(parar.esperas, [5, 10])
        self.assertEqual(n["c"], 2)

    def test_espera_zera_apos_sucesso_e_409_429(self):
        original = self.tg.get_updates
        roteiro = [ErroRede("getUpdates"), ErroRede("getUpdates"), None,
                   ErroRede("getUpdates"), ErroTelegram("getUpdates", 409, "Conflict"),
                   ErroTelegram("getUpdates", 429, "Too Many", retry_after=7)]

        def get_updates(offset, timeout=25):
            e = roteiro.pop(0)
            if e:
                raise e
            return original(offset, timeout)
        self.tg.get_updates = get_updates
        parar = Parar(max_esperas=5)
        with self.assertLogs("botreport.app", "WARNING") as cm:
            self.app.executar(parar)
        self.assertEqual(parar.esperas, [5, 10, 5, 60, 7])
        self.assertTrue(any("Outra instância" in l for l in cm.output))


class TestLogETrava(unittest.TestCase):
    def test_filtro_troca_token(self):
        filtro = FiltroToken(TOKEN)
        try:
            raise RuntimeError(f"url https://api/bot{TOKEN}/x")
        except RuntimeError:
            exc = sys.exc_info()
        rec = logging.LogRecord("t", logging.ERROR, __file__, 1,
                                "falha %s", (f"bot{TOKEN}",), exc)
        self.assertTrue(filtro.filter(rec))
        saida = logging.Formatter("%(message)s").format(rec)
        self.assertNotIn(TOKEN, saida)
        self.assertIn("bot***", saida)

    def test_trava_unica(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = Trava(Path(d) / "bot.lock"), Trava(Path(d) / "bot.lock")
            a.adquirir()
            with self.assertRaises(ErroInstancia) as cm:
                b.adquirir()
            self.assertEqual(str(cm.exception), "O bot já está rodando nesta pasta.")
            a.liberar()
            b.adquirir()
            b.liberar()


class TestBotReport(unittest.TestCase):
    def rodar(self, *args, cwd=None):
        with tempfile.TemporaryDirectory() as d:
            env = dict(os.environ, DADOS_DIR=d)
            env.pop("TELEGRAM_TOKEN", None)
            return subprocess.run(
                [sys.executable, str(PASTA / "bot_report.py"), *args],
                capture_output=True, text=True, env=env, cwd=cwd)

    def test_verificar_env_exemplo_sai_0(self):
        r = self.rodar("--verificar", "--env", ".env.exemplo", "--sem-token", cwd=str(PASTA))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("Campos: 15", r.stdout)

    def test_verificar_sem_env_e_com_token_exigido_sai_1(self):
        r = self.rodar("--verificar", "--env", "nao_existe.env", cwd=str(PASTA))
        self.assertEqual(r.returncode, 1)
        self.assertIn("TELEGRAM_TOKEN", r.stdout)


if __name__ == "__main__":
    unittest.main()
