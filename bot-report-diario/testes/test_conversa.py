"""Testes ponta a ponta da conversa do usuário (F8, R20, R21, R22, R25, D22).

Dados fictícios; relógio fixo (seg 14/12/2026 08:00 America/Belem); banco temporário.
Cada mensagem passa pelo mesmo caminho do app: grava a bruta e depois chama tratar().
"""

import dataclasses
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from botreport import banco as bd
from botreport.agenda import lembretes_devidos
from botreport.campos import carregar_campos
from botreport.config import carregar_config
from botreport.conversa import (
    MSG_CANCELADO, MSG_INSTRUCAO_CONFIRMAR, MSG_SEM_REPORT_HOJE, Conversa,
)
from botreport.formulario import gerar_modelo
from botreport.tempo import fuso, iso

from testes.falso_telegram import editada, msg

PASTA = Path(__file__).resolve().parent.parent
TZ = fuso("America/Belem")
HOJE = "2026-12-14"  # segunda-feira
ADMINS = (900, 901)
U, V, X = 1001, 1002, 1003  # U e V autorizados; X não autorizado
CONFIRMAR = [["Confirmar"], ["Cancelar"]]


def em(dia, h, m=0):
    return datetime(2026, 12, dia, h, m, tzinfo=TZ)


class Relogio:
    def __init__(self, agora):
        self.agora = agora

    def __call__(self):
        return self.agora


class BaseConversa(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = bd.abrir(Path(self.tmp.name) / bd.NOME_BANCO)
        cfg = carregar_config(Path(self.tmp.name), exigir_token=False)
        self.cfg = dataclasses.replace(cfg, admin_ids=frozenset(ADMINS))
        self.campos = carregar_campos(str(PASTA / "campos.json"))
        self.relogio = Relogio(em(14, 8, 0))
        self.conv = Conversa(self.b, self.campos, self.cfg, self.relogio)
        for uid in (U, V):
            self.b.autorizar(uid, ADMINS[0], "2026-12-01T08:00:00-03:00")
        self.update_id = 0

    def tearDown(self):
        self.b.fechar()
        self.tmp.cleanup()

    def enviar(self, texto, uid=U, upd=None):
        """Simula o app: grava a mensagem bruta (R23) e passa o id para a conversa."""
        self.update_id += 1
        if upd is None:
            upd = msg(uid, texto, self.update_id, data=int(self.relogio().timestamp()))
        mid = self.b.gravar_mensagem(upd, iso(self.relogio()))
        self.assertIsNotNone(mid)
        return self.conv.tratar(upd, mid)

    def responder_todos(self, respostas, uid=U):
        """Envia uma resposta por campo, na ordem; devolve os envios da última."""
        envios = None
        for r in respostas:
            envios = self.enviar(r, uid)
        return envios

    def reports_hoje(self, apenas_vigentes=True):
        return self.b.reports_periodo(HOJE, HOJE, apenas_vigentes)

    def chaves(self):
        return [c.chave for c in self.campos.lista]


class TestVersaoSessao(BaseConversa):
    MSG = ("O formulário foi atualizado. Seu report em andamento foi descartado; "
           "envie /report para começar de novo.")

    def test_sessao_guarda_a_versao(self):
        self.enviar("/report")
        self.assertEqual(self.b.ler_sessao(U)["versao"], self.campos.versao)

    def test_versao_diferente_descarta_e_avisa(self):
        self.enviar("/report")
        self.enviar("EQ 05")
        self.conv.campos = dataclasses.replace(self.campos, versao=self.campos.versao + "-novo")
        r = self.enviar("Fulano")
        self.assertEqual([e.texto for e in r], [self.MSG])
        self.assertIsNone(self.b.ler_sessao(U))
        self.assertEqual(self.reports_hoje(), [])

    def test_sessao_antiga_sem_versao_e_descartada(self):
        self.enviar("/report")
        s = self.b.ler_sessao(U)
        del s["versao"]
        self.b.gravar_sessao(U, s, iso(self.relogio()))
        r = self.enviar("EQ 05")
        self.assertEqual([e.texto for e in r], [self.MSG])
        self.assertIsNone(self.b.ler_sessao(U))


class TestConversa(BaseConversa):
    # (1) fluxo completo no modo perguntas com 2 'pular'
    def test_01_fluxo_perguntas_com_dois_pular(self):
        r = self.enviar("/report")
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0].texto, self.campos.mensagem("inicio_perguntas"))
        self.assertEqual(r[1].texto, "Qual a EQUIPE?")
        self.assertEqual(r[1].teclado, [["Pular"]])  # sem report anterior: sem "Repetir anterior"
        self.assertEqual(self.b.ler_sessao(U)["etapa"], "perguntando")

        respostas = ["EQ 05", "pular", "Fulano Teste", "Belém", "Vila Teste", "111",
                     "Fulano Teste 000000\nBeltrano Teste 000001", "Cliente Teste", "AAA0A00",
                     "12.345", "doze mil", "07:00", "17:00", "Pular", "  sem ocorrências  "]
        self.assertEqual(len(respostas), 15)
        resumo = self.responder_todos(respostas)
        self.assertEqual(len(resumo), 1)
        texto = resumo[0].texto
        self.assertIn("1. EQUIPE: EQ 05", texto)
        self.assertIn("2. SETOR: —", texto)
        self.assertIn("14. STATUS DA OBRA: —", texto)
        self.assertIn("11. KM FINAL: doze mil", texto)  # R21: sem validação
        self.assertIn(MSG_INSTRUCAO_CONFIRMAR, texto)
        self.assertEqual(resumo[0].teclado, CONFIRMAR)
        self.assertEqual(self.b.ler_sessao(U)["etapa"], "confirmando")

        fim = self.enviar("confirmar")
        self.assertEqual(len(fim), 1)
        self.assertTrue(fim[0].remover_teclado)
        self.assertEqual(fim[0].texto, self.campos.mensagem("enviado") + " (nº 1, data 14/12/2026)")
        self.assertIn("/novo", fim[0].texto)  # convida a fazer outro report (outra NOTA)
        self.assertIsNone(self.b.ler_sessao(U))

        reps = self.reports_hoje()
        self.assertEqual(len(reps), 1)
        rep = reps[0]
        self.assertEqual(list(rep["valores"]), self.chaves())
        self.assertEqual(len(rep["valores"]), 15)
        vazios = [k for k, v in rep["valores"].items() if v == ""]
        self.assertEqual(vazios, ["setor", "status_obra"])
        self.assertEqual(rep["valores"]["observacoes"], "sem ocorrências")
        self.assertEqual(rep["valores"]["componentes"], "Fulano Teste 000000\nBeltrano Teste 000001")
        self.assertEqual(rep["modo"], "perguntas")
        self.assertEqual(rep["campos_versao"], self.campos.versao)
        self.assertEqual(rep["data_referencia"], HOJE)
        self.assertIsNone(rep["substitui_id"])
        # /report + 15 respostas + confirmar
        self.assertEqual(rep["mensagem_ids"], list(range(1, 18)))

    # (2) /voltar no 3º campo reapresenta o 2º
    def test_02_voltar(self):
        r = self.enviar("/report")
        self.assertEqual(self.enviar("/voltar")[-1].texto, "Qual a EQUIPE?")  # no 1º, repete
        self.enviar("EQ 05")
        r = self.enviar("pular")
        self.assertEqual(r[0].texto, "Qual o ENCARREGADO(A)?")
        r = self.enviar("/voltar")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].texto, "Qual o SETOR?")
        self.assertEqual(self.b.ler_sessao(U)["indice"], 1)
        r = self.enviar("Setor Norte")
        self.assertEqual(r[0].texto, "Qual o ENCARREGADO(A)?")
        self.assertEqual(self.b.ler_sessao(U)["valores"], {"equipe": "EQ 05", "setor": "Setor Norte"})

    # (3) formulário colado sem sessão → confirmação → gravado com modo 'formulario'
    def test_03_formulario_colado_sem_sessao(self):
        texto = "Bom dia\nEQUIPE: EQ 05\nPLACA: ABC1D23\nKM INICIAL: 12.345\nRUA: X"
        r = self.enviar(texto)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].teclado, CONFIRMAR)
        self.assertIn("1. EQUIPE: EQ 05", r[0].texto)
        self.assertIn("2. SETOR: —", r[0].texto)
        self.assertIn("9. PLACA: ABC1D23", r[0].texto)
        # PARSER (T07): rótulo desconhecido fica no campo anterior e aparece no resumo
        self.assertIn("10. KM INICIAL: 12.345\nRUA: X", r[0].texto)
        self.assertIn("Texto não reconhecido: Bom dia", r[0].texto)
        sessao = self.b.ler_sessao(U)
        self.assertEqual((sessao["etapa"], sessao["modo"]), ("confirmando", "formulario"))
        self.assertEqual(sessao["data_referencia"], HOJE)

        self.enviar("Confirmar")
        rep = self.reports_hoje()[0]
        self.assertEqual(rep["modo"], "formulario")
        self.assertEqual(len(rep["valores"]), 15)
        cheios = {k: v for k, v in rep["valores"].items() if v}
        self.assertEqual(cheios, {"equipe": "EQ 05", "placa": "ABC1D23", "km_inicial": "12.345\nRUA: X"})
        self.assertEqual(rep["texto_nao_reconhecido"], "Bom dia")
        self.assertEqual(rep["mensagem_ids"], [1, 2])

    def test_03b_comando_formulario(self):
        r = self.enviar("/formulario")
        self.assertEqual(len(r), 2)
        self.assertEqual(r[0].texto, self.campos.mensagem("inicio_formulario"))
        self.assertEqual(r[1].texto, gerar_modelo(self.campos))
        self.assertEqual(self.b.ler_sessao(U)["etapa"], "aguardando_formulario")
        r = self.enviar("EQUIPE: EQ 07\nNOTA: 333")
        self.assertIn("6. NOTA: 333", r[0].texto)
        self.enviar("ok")
        self.assertEqual(self.reports_hoje()[0]["valores"]["nota"], "333")

    def test_03c_texto_sem_sessao_sem_rotulo_responde_ajuda_curta(self):
        r = self.enviar("bom dia")
        self.assertEqual(len(r), 1)
        self.assertIn("/report", r[0].texto)
        self.assertIsNone(self.b.ler_sessao(U))

    # (4) número 9 na confirmação corrige PLACA
    def test_04_numero_corrige_placa(self):
        self.enviar("EQUIPE: EQ 05\nPLACA: AAA0A00")
        r = self.enviar("9")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].texto, "Qual a PLACA?")
        self.assertEqual(r[0].teclado, [["Pular"]])
        sessao = self.b.ler_sessao(U)
        self.assertEqual((sessao["etapa"], sessao["campo_em_edicao"]), ("editando_campo", "placa"))
        r = self.enviar("BBB1B11")
        self.assertIn("9. PLACA: BBB1B11", r[0].texto)
        self.assertEqual(r[0].teclado, CONFIRMAR)
        # número fora da faixa: não entende e mostra o resumo de novo
        r = self.enviar("16")
        self.assertIn("1 a 15", r[0].texto)
        self.assertEqual(r[1].teclado, CONFIRMAR)
        # editar e pular deixa vazio
        self.enviar("1")
        r = self.enviar("pular")
        self.assertIn("1. EQUIPE: —", r[0].texto)
        self.enviar("sim")
        valores = self.reports_hoje()[0]["valores"]
        self.assertEqual((valores["placa"], valores["equipe"]), ("BBB1B11", ""))

    # (5) /corrigir cria report novo com substitui_id; vigente tem 1 linha (R22)
    def test_05_corrigir(self):
        self.assertEqual(self.enviar("/corrigir")[0].texto, MSG_SEM_REPORT_HOJE)
        # report de ontem não conta
        self.b.gravar_report(U, "2026-12-13", "2026-12-13T10:00:00-03:00",
                             "2026-12-13T10:05:00-03:00", "perguntas", "v0", {"equipe": "EQ 01"})
        self.assertEqual(self.enviar("/corrigir")[0].texto, MSG_SEM_REPORT_HOJE)

        self.enviar("EQUIPE: EQ 05\nNOTA: 111")
        self.enviar("confirmar")
        original = self.b.ultimo_report(U, HOJE)
        self.relogio.agora = em(14, 10, 0)
        r = self.enviar("/corrigir@MeuBot")
        self.assertEqual(len(r), 1)
        self.assertIn(f"Correção do report nº {original['id']}", r[0].texto)
        self.assertIn("1. EQUIPE: EQ 05", r[0].texto)
        self.assertEqual(r[0].teclado, CONFIRMAR)
        self.assertEqual(self.b.ler_sessao(U)["substitui_id"], original["id"])
        self.enviar("1")
        self.enviar("EQ 06")
        fim = self.enviar("Confirmar")
        self.assertIn("data 14/12/2026", fim[0].texto)

        vigentes = self.reports_hoje()
        self.assertEqual(len(vigentes), 1)
        novo = vigentes[0]
        self.assertEqual(novo["substitui_id"], original["id"])
        self.assertEqual(novo["valores"]["equipe"], "EQ 06")
        self.assertEqual(novo["valores"]["nota"], "111")
        self.assertEqual(novo["data_referencia"], HOJE)
        self.assertEqual(novo["iniciado_em"], original["iniciado_em"])
        self.assertTrue(novo["enviado_em"].startswith("2026-12-14T10:00"))
        self.assertEqual(len(self.reports_hoje(apenas_vigentes=False)), 2)  # todas ficam guardadas

    # (6) não autorizado: ID ao usuário + aviso a cada admin só na primeira vez (R25)
    def test_06_nao_autorizado(self):
        upd = msg(X, "/start", 999, nome="Sicrano Teste", username="sicrano")
        r = self.enviar(None, upd=upd)
        self.assertEqual(len(r), 1 + len(ADMINS))
        self.assertEqual(r[0].chat_id, X)
        self.assertEqual(r[0].texto, f"Você ainda não está autorizado. Seu ID é {X}. "
                                     "Envie este número ao administrador.")
        self.assertEqual([e.chat_id for e in r[1:]], list(ADMINS))
        for e in r[1:]:
            self.assertEqual(e.texto, f"Pedido de acesso: Sicrano Teste (@sicrano) ID {X}. "
                                      f"Para liberar: /autorizar {X}")
        usuario = [u for u in self.b.listar_usuarios() if u["user_id"] == X][0]
        self.assertEqual((usuario["nome"], usuario["username"]), ("Sicrano Teste", "sicrano"))
        for texto in ("/meuid", "/report", "EQUIPE: EQ 05"):
            r = self.enviar(texto, uid=X)
            self.assertEqual(len(r), 1)
            self.assertEqual(r[0].chat_id, X)
            self.assertIn(f"Seu ID é {X}", r[0].texto)
        self.assertFalse(self.b.esta_autorizado(X))
        self.assertIsNone(self.b.ler_sessao(X))
        self.assertEqual(self.reports_hoje(), [])
        # o usuário fica registrado (upsert), com nome e username da última mensagem
        usuario = [u for u in self.b.listar_usuarios() if u["user_id"] == X][0]
        self.assertEqual((usuario["nome"], usuario["username"]), ("Fulano Teste", "fulano_teste"))

    def test_06b_autorizacao_aberta_e_admin(self):
        conv = Conversa(self.b, self.campos, dataclasses.replace(self.cfg, autorizacao="aberta"),
                        self.relogio)
        self.conv = conv
        r = self.enviar("/start", uid=X)
        self.assertEqual(len(r), 1)
        self.assertIn("/report", r[0].texto)
        self.assertTrue(self.b.esta_autorizado(X))
        usuario = [u for u in self.b.listar_usuarios() if u["user_id"] == X][0]
        self.assertEqual(usuario["autorizado_por"], 0)
        # admin (só no .env) é tratado como autorizado
        r = self.enviar("/report", uid=ADMINS[0])
        self.assertEqual(r[1].texto, "Qual a EQUIPE?")

    def test_piloto_controla_reports_do_admin(self):
        r = self.enviar("/report", uid=ADMINS[0])
        self.assertEqual(r[1].texto, "Qual a EQUIPE?")

        self.conv.config = dataclasses.replace(self.cfg, piloto=False)
        r = self.enviar("/report", uid=ADMINS[0])
        self.assertEqual(r[0].texto, "Reports estão liberados apenas durante o piloto. Use os comandos administrativos normalmente.")
        self.assertIsNone(self.b.ler_sessao(ADMINS[0]))

    # (7) 'Repetir anterior' copia o valor do report anterior
    def test_07_repetir_anterior(self):
        self.b.gravar_report(U, "2026-12-11", "2026-12-11T09:00:00-03:00",
                             "2026-12-11T09:10:00-03:00", "perguntas", self.campos.versao,
                             {"equipe": "EQ 05", "setor": ""})
        r = self.enviar("/novo")
        self.assertEqual(r[1].teclado, [["Pular"], ["Repetir anterior"]])
        r = self.enviar("Repetir anterior")
        self.assertEqual(r[0].texto, "Qual o SETOR?")
        self.assertEqual(r[0].teclado, [["Pular"]])  # anterior vazio: sem o botão
        r = self.enviar("Repetir anterior")  # digitado sem valor anterior
        self.assertIn("Não há valor anterior", r[0].texto)
        self.assertEqual(r[1].texto, "Qual o SETOR?")
        self.assertEqual(self.b.ler_sessao(U)["valores"], {"equipe": "EQ 05"})

    # (8) iniciado 23:50 e confirmado 00:05 do dia seguinte → data do início (R20)
    def test_08_data_referencia_do_inicio(self):
        self.relogio.agora = em(14, 23, 50)
        self.enviar("/formulario")
        self.assertEqual(self.b.ler_sessao(U)["data_referencia"], HOJE)
        self.enviar("EQUIPE: EQ 05")
        self.relogio.agora = em(15, 0, 5)
        fim = self.enviar("confirmar")
        self.assertIn("data 14/12/2026", fim[0].texto)
        rep = self.b.ultimo_report(U)
        self.assertEqual(rep["data_referencia"], HOJE)
        self.assertTrue(rep["iniciado_em"].startswith("2026-12-14T23:50"))
        self.assertTrue(rep["enviado_em"].startswith("2026-12-15T00:05"))

    # (9) /cancelar não grava nada
    def test_09_cancelar(self):
        self.enviar("/report")
        self.enviar("EQ 05")
        r = self.enviar("/cancelar")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].texto, MSG_CANCELADO)
        self.assertTrue(r[0].remover_teclado)
        self.assertIsNone(self.b.ler_sessao(U))
        self.assertEqual(self.reports_hoje(apenas_vigentes=False), [])
        # depois de cancelar, "confirmar" não grava nada
        self.enviar("confirmar")
        self.assertEqual(self.reports_hoje(apenas_vigentes=False), [])
        # botão Cancelar na confirmação faz o mesmo
        self.enviar("EQUIPE: EQ 05")
        r = self.enviar("Cancelar")
        self.assertEqual(r[0].texto, MSG_CANCELADO)
        self.assertEqual(self.reports_hoje(apenas_vigentes=False), [])

    # (10) mensagem em grupo → []
    def test_10_grupo_e_editada(self):
        upd = msg(U, "/report", 500)
        upd["message"]["chat"] = {"id": -100123, "type": "group", "title": "Grupo Teste"}
        self.assertEqual(self.enviar(None, upd=upd), [])
        self.assertIsNone(self.b.ler_sessao(U))
        # mensagem editada: só fica registrada (bruta gravada), nada a responder
        self.enviar("/report")
        antes = self.b.ler_sessao(U)
        self.assertEqual(self.enviar(None, upd=editada(U, "EQ 99", 501)), [])
        self.assertEqual(self.b.ler_sessao(U), antes)
        self.assertEqual(self.b.mensagem(3)["tipo"], "edited_message")

    # (11) /novo às 09:00 e às 15:00 → 2 reports independentes com a mesma data (D22)
    def test_11_dois_reports_no_dia(self):
        for hora, nota in ((9, "111"), (15, "222")):
            self.relogio.agora = em(14, hora, 0)
            self.enviar("/novo")
            respostas = ["pular"] * 15
            respostas[5] = nota  # NOTA é o 6º campo
            self.responder_todos(respostas)
            self.enviar("confirmar")
        reps = self.reports_hoje()
        self.assertEqual(len(reps), 2)
        self.assertEqual([r["valores"]["nota"] for r in reps], ["111", "222"])
        self.assertEqual({r["data_referencia"] for r in reps}, {HOJE})
        self.assertEqual([r["substitui_id"] for r in reps], [None, None])

    # (12) comandos configuráveis: /rdo inicia e /report responde a ajuda
    def test_12_comandos_configuraveis(self):
        campos = dataclasses.replace(self.campos, comandos={"report": ["rdo"],
                                                           "formulario": ["formulario"]})
        self.conv = Conversa(self.b, campos, self.cfg, self.relogio)
        r = self.enviar("/report")
        self.assertEqual(len(r), 1)
        self.assertIn("/rdo", r[0].texto)
        self.assertIsNone(self.b.ler_sessao(U))
        r = self.enviar("/ajuda")
        self.assertIn("/rdo", r[0].texto)
        self.assertNotIn("/report", r[0].texto)
        r = self.enviar("/rdo@MeuBot")
        self.assertEqual(r[0].texto, campos.mensagem("inicio_perguntas"))
        self.assertEqual(r[1].texto, "Qual a EQUIPE?")
        sessao = self.b.ler_sessao(U)
        self.assertEqual((sessao["etapa"], sessao["modo"]), ("perguntando", "perguntas"))


class TestConversaBordas(BaseConversa):
    def test_report_todo_vazio_gravado_se_confirmado(self):
        self.enviar("/formulario")
        r = self.enviar(gerar_modelo(self.campos))
        self.assertEqual(r[0].texto.count(": —"), 15)
        self.enviar("confirmar")
        rep = self.reports_hoje()[0]
        self.assertEqual(rep["valores"], {k: "" for k in self.chaves()})

    def test_iniciar_com_sessao_aberta_descarta_e_avisa(self):
        self.enviar("/report")
        self.enviar("EQ 05")
        r = self.enviar("/formulario")
        self.assertEqual(len(r), 3)
        self.assertIn("descartado", r[0].texto)
        sessao = self.b.ler_sessao(U)
        self.assertEqual((sessao["modo"], sessao["valores"]), ("formulario", {}))
        self.assertEqual(sessao["mensagem_ids"], [3])

    def test_modo_restrito_cai_no_permitido(self):
        self.conv = Conversa(self.b, self.campos, dataclasses.replace(self.cfg, modo="formulario"),
                             self.relogio)
        r = self.enviar("/report")
        self.assertEqual(r[1].texto, gerar_modelo(self.campos))
        self.assertEqual(self.b.ler_sessao(U)["modo"], "formulario")
        self.conv = Conversa(self.b, self.campos, dataclasses.replace(self.cfg, modo="perguntas"),
                             self.relogio)
        r = self.enviar("/formulario")
        self.assertEqual(r[-1].texto, "Qual a EQUIPE?")
        self.assertEqual(self.b.ler_sessao(U)["modo"], "perguntas")
        # no modo só perguntas, texto com rótulo sem sessão não vira formulário
        self.enviar("/cancelar")
        r = self.enviar("EQUIPE: EQ 05")
        self.assertIsNone(self.b.ler_sessao(U))
        self.assertNotIn("/formulario", r[0].texto)

    def test_meuid_ajuda_e_mensagens_durante_sessao(self):
        self.assertEqual(self.enviar("/meuid")[0].texto, f"Seu ID é {U}")
        self.enviar("/report")
        r = self.enviar("/ajuda")
        self.assertIn("/report ou /novo", r[0].texto)
        self.assertIn("/formulario", r[0].texto)
        self.enviar("/pular")
        self.assertEqual(self.b.ler_sessao(U)["valores"], {"equipe": ""})
        self.assertEqual(self.b.ler_sessao(U)["mensagem_ids"], [2, 3, 4])

    def test_sem_texto(self):
        upd = msg(U, None, 700)
        del upd["message"]["text"]
        upd["message"]["photo"] = [{"file_id": "x"}]
        r = self.enviar(None, upd=upd)
        self.assertEqual(len(r), 1)
        self.assertIn("texto", r[0].texto)


class TestIntegracaoAgenda(BaseConversa):
    """Achado da T09: a sessão aberta hoje (data_referencia) isenta do lembrete."""

    def test_sessao_aberta_hoje_nao_recebe_lembrete(self):
        self.relogio.agora = em(14, 17, 50)
        self.enviar("/report", uid=U)
        self.enviar("EQ 05", uid=U)
        self.assertEqual(self.b.ler_sessao(U)["data_referencia"], HOJE)

        devidos = [u for u, _, _ in lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 0))]
        self.assertEqual(devidos, [V])

        self.relogio.agora = em(14, 18, 2)
        self.enviar("/cancelar", uid=U)
        devidos = [u for u, _, _ in lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 5))]
        self.assertEqual(devidos, [U, V])

        # report confirmado hoje também isenta
        self.enviar("EQUIPE: EQ 05", uid=U)
        self.enviar("confirmar", uid=U)
        devidos = [u for u, _, _ in lembretes_devidos(self.b, self.cfg, self.campos, em(14, 18, 10))]
        self.assertEqual(devidos, [V])




class TestCorrigirEscolha(BaseConversa):
    def _dois_reports(self):
        self.relogio.agora = em(14, 9, 2)
        self.enviar("EQUIPE: EQ 05\nNOTA: 111")
        self.enviar("confirmar")
        self.relogio.agora = em(14, 9, 30)
        self.enviar("EQUIPE: EQ 06")  # sem NOTA
        self.enviar("confirmar")
        return [r["id"] for r in self.reports_hoje()]

    def test_lista_e_escolhe(self):
        ids = self._dois_reports()
        self.relogio.agora = em(14, 10, 0)
        r = self.enviar("/corrigir")
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0].texto, "1. NOTA 111 — 09:02\n2. sem NOTA — 09:30\n\n"
                                     "Envie o número do report que quer corrigir, ou /cancelar.")
        self.assertEqual(r[0].teclado, [["1", "2"]])
        sessao = self.b.ler_sessao(U)
        self.assertEqual((sessao["etapa"], sessao["candidatos"]), ("escolhendo_correcao", ids))
        # inválido repete a lista
        for ruim in ("7", "abc", "0"):
            r = self.enviar(ruim)
            self.assertIn("1. NOTA 111 — 09:02", r[0].texto)
            self.assertEqual(self.b.ler_sessao(U)["etapa"], "escolhendo_correcao")
        r = self.enviar("2")
        self.assertIn(f"Correção do report nº {ids[1]}", r[0].texto)
        self.assertEqual(self.b.ler_sessao(U)["substitui_id"], ids[1])
        self.enviar("1")
        self.enviar("EQ 07")
        self.enviar("confirmar")
        vig = {x["id"]: x for x in self.reports_hoje()}
        self.assertEqual(len(vig), 2)
        self.assertIn(ids[0], vig)
        self.assertNotIn(ids[1], vig)

    def test_cancelar_na_escolha(self):
        self._dois_reports()
        self.enviar("/corrigir")
        self.assertEqual(self.enviar("/cancelar")[0].texto, MSG_CANCELADO)
        self.assertIsNone(self.b.ler_sessao(U))

    def test_um_report_carrega_direto(self):
        self.enviar("EQUIPE: EQ 05\nNOTA: 111")
        self.enviar("confirmar")
        r = self.enviar("/corrigir")
        self.assertIn("Correção do report nº", r[0].texto)
        self.assertEqual(self.b.ler_sessao(U)["etapa"], "confirmando")


class TestExpiracaoSessao(BaseConversa):
    MSG = "Seu report em andamento expirou (mais de 12 horas sem resposta) e foi descartado."

    def test_expira_apos_12h_e_trata_comando_como_novo(self):
        self.enviar("/report")
        self.enviar("EQ 05")
        self.assertIn("atualizado_em", self.b.ler_sessao(U))
        self.relogio.agora = em(14, 20, 1)  # 12h01 depois da última atividade (08:00)
        r = self.enviar("/report")
        self.assertEqual(r[0].texto, self.MSG)
        self.assertNotIn("foi descartado (nada", r[0].texto)
        s = self.b.ler_sessao(U)
        self.assertEqual((s["etapa"], s["indice"]), ("perguntando", 0))
        self.assertEqual(s["valores"], {})

    def test_expira_e_formulario_colado_vira_formulario(self):
        self.enviar("/report")
        self.relogio.agora = em(15, 9, 0)
        r = self.enviar("EQUIPE: EQ 05\nNOTA: 1")
        self.assertEqual(r[0].texto, self.MSG)
        self.assertIn("1. EQUIPE: EQ 05", r[1].texto)

    def test_atividade_renova_o_prazo(self):
        self.enviar("/report")
        self.relogio.agora = em(14, 19, 0)  # 11h depois
        self.enviar("EQ 05")
        self.relogio.agora = em(15, 6, 0)  # 11h depois da última resposta
        r = self.enviar("Fulano")
        self.assertNotEqual(r[0].texto, self.MSG)
        self.assertEqual(self.b.ler_sessao(U)["valores"]["equipe"], "EQ 05")

    def test_sessao_sem_atualizado_em_usa_iniciado_em(self):
        self.enviar("/report")
        s = self.b.ler_sessao(U)
        del s["atualizado_em"]
        self.b.gravar_sessao(U, s, iso(self.relogio()))
        self.relogio.agora = em(14, 20, 30)
        self.assertEqual(self.enviar("EQ 05")[0].texto, self.MSG)

    def test_exatamente_12h_nao_expira(self):
        self.enviar("/report")
        self.relogio.agora = em(14, 20, 0)
        self.assertNotEqual(self.enviar("EQ 05")[0].texto, self.MSG)


class TestErroBancoGravar(BaseConversa):
    def test_erro_generico_loga_e_mantem_sessao(self):
        from botreport.banco import ErroBanco
        from botreport.conversa import MSG_ERRO_GRAVAR, MSG_JA_CORRIGIDO
        self.enviar("/formulario")
        self.enviar(gerar_modelo(self.campos))

        def falha(*a, **k):
            raise ErroBanco("disco cheio")
        original = self.b.gravar_report
        self.b.gravar_report = falha
        with self.assertLogs("botreport.conversa", "ERROR") as cm:
            r = self.enviar("confirmar")
        self.assertEqual(r[0].texto, MSG_ERRO_GRAVAR)
        self.assertNotEqual(r[0].texto, MSG_JA_CORRIGIDO)
        self.assertIn("disco cheio", cm.output[0])
        self.assertIsNotNone(self.b.ler_sessao(U))  # pode tentar de novo
        self.b.gravar_report = original
        self.enviar("confirmar")
        self.assertEqual(len(self.reports_hoje()), 1)


if __name__ == "__main__":
    unittest.main()
