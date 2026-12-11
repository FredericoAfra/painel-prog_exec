"""Laço principal do bot (long-polling), log com token mascarado e trava de instância.

Uma thread só (SQLite). Ordem de cada update (R23): grava a mensagem bruta,
trata (admin antes da conversa), envia as respostas e só então avança o offset.
Nunca loga texto de report em INFO (só ids e contagens); texto só em DEBUG.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import threading
import traceback
from datetime import datetime
from pathlib import Path

from . import admin, agenda, exportacao, tempo
from .banco import NOME_BANCO
from .conversa import Conversa
from .telegram_api import ErroRede, ErroTelegram
from .tipos import Envio

log = logging.getLogger("botreport.app")

COD_OK = 0
COD_ERRO = 1
COD_WEBHOOK = 2
COD_TRAVADO = 3

MSG_WEBHOOK = ("Este token tem webhook configurado (provável uso pela F3). "
               "Use um bot separado para o report diário.")
MSG_JA_RODANDO = "O bot já está rodando nesta pasta."
MSG_ERRO_PROCESSAR = "Não consegui processar sua mensagem. Tente de novo em instantes."

ESPERA_REDE = (5, 10, 20, 40, 60)   # crescente; depois fica em 60 s
ESPERA_409 = 60
ESPERA_LEMBRETE = (300, 600, 1200, 1800)  # s, entre tentativas de um lembrete que falhou
ESPERA_BACKUP = 600


# --- log ---------------------------------------------------------------------
class FiltroToken(logging.Filter):
    """Troca o token por '***' em qualquer registro (mensagem e traceback)."""

    def __init__(self, token: str):
        super().__init__()
        self._token = token or ""

    def filter(self, record: logging.LogRecord) -> bool:
        if not self._token:
            return True
        texto = record.getMessage()
        if self._token in texto:
            record.msg = texto.replace(self._token, "***")
            record.args = None
        if record.exc_info:
            tb = "".join(traceback.format_exception(*record.exc_info))
            record.exc_text = tb.replace(self._token, "***")
            record.exc_info = None
        elif record.exc_text and self._token in record.exc_text:
            record.exc_text = record.exc_text.replace(self._token, "***")
        return True


def configurar_log(config, console: bool = True) -> logging.Logger:
    """Log em dados/logs/bot.log (1 MB x 10) + console, hora no fuso da config."""
    raiz = logging.getLogger("botreport")
    for h in list(raiz.handlers):
        raiz.removeHandler(h)
        h.close()
    raiz.setLevel(getattr(logging, config.log_nivel, logging.INFO))
    raiz.propagate = False
    tz = tempo.fuso(config.fuso)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fmt.converter = lambda ts: datetime.fromtimestamp(ts, tz).timetuple()
    pasta = Path(config.dados_dir) / "logs"
    pasta.mkdir(parents=True, exist_ok=True)
    handlers: list[logging.Handler] = [logging.handlers.RotatingFileHandler(
        pasta / "bot.log", maxBytes=1_000_000, backupCount=10, encoding="utf-8")]
    if console:
        handlers.append(logging.StreamHandler())
    filtro = FiltroToken(config.token)
    for h in handlers:
        h.setFormatter(fmt)
        h.addFilter(filtro)
        raiz.addHandler(h)
    return raiz


# --- trava de instância única ---------------------------------------------------
class ErroInstancia(Exception):
    """Já existe outro bot rodando nesta pasta."""


class Trava:
    """Trava exclusiva e não bloqueante em um arquivo; o SO solta se o processo morrer."""

    def __init__(self, caminho: Path):
        self.caminho = Path(caminho)
        self._f = None

    def adquirir(self) -> None:
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.caminho, "a+b")
        try:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            f.close()
            raise ErroInstancia(MSG_JA_RODANDO) from None
        self._f = f

    def liberar(self) -> None:
        f, self._f = self._f, None
        if f is None:
            return
        try:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            f.close()


# --- app ------------------------------------------------------------------------
class App:
    def __init__(self, config, campos, api, banco, relogio=None, timeout_poll: int = 25):
        self.config = config
        self.campos = campos
        self.api = api
        self.banco = banco
        tz = tempo.fuso(config.fuso)
        self.relogio = relogio or (lambda: tempo.agora(tz))
        self.timeout_poll = timeout_poll
        self.conversa = Conversa(banco, campos, config, self.relogio)
        self.username: str | None = None
        self._falhas_lembrete: dict[tuple, tuple[int, datetime]] = {}
        self._proximo_backup: datetime | None = None

    # -- relógio -------------------------------------------------------------
    def _agora(self) -> datetime:
        v = self.relogio()
        return v.astimezone(tempo.fuso(self.config.fuso)) if v.tzinfo else v

    # -- partida ---------------------------------------------------------------
    def comandos_menu(self) -> list[tuple[str, str]]:
        cmds = self.campos.comandos
        lista = [(cmds["report"][0], "Novo report, campo a campo")]
        if len(cmds["report"]) > 1:
            lista.append((cmds["report"][1], "Outro report (outra NOTA)"))
        lista.append((cmds["formulario"][0], "Novo report em formulário único"))
        lista += [("cancelar", "Cancelar o report em andamento"),
                  ("corrigir", "Corrigir o último report de hoje"),
                  ("meuid", "Mostrar seu ID do Telegram"),
                  ("ajuda", "Ajuda")]
        vistos, saida = set(), []
        for nome, desc in lista:
            if nome not in vistos:
                vistos.add(nome)
                saida.append((nome, desc))
        return saida

    def preparar(self) -> int | None:
        """Confere webhook, registra comandos e descobre o @username.

        Devolve um código de saída (o bot deve encerrar) ou None se pode seguir.
        O webhook NUNCA é apagado.
        """
        info = self.api.get_webhook_info() or {}
        if info.get("url"):
            log.error(MSG_WEBHOOK)
            return COD_WEBHOOK
        try:
            self.api.set_my_commands(self.comandos_menu())
        except (ErroTelegram, ErroRede) as e:
            log.warning("Não consegui registrar o menu de comandos: %s", e)
        eu = self.api.get_me() or {}
        self.username = eu.get("username")
        log.info("Bot iniciado como @%s (modo %s).", self.username, self.config.modo)
        return None

    # -- ciclo -------------------------------------------------------------------
    def ciclo(self) -> int:
        """Um ciclo: processa updates e depois a agenda. Devolve nº de updates."""
        try:
            return self._processar_updates()
        finally:
            self._agenda()

    def _processar_updates(self) -> int:
        updates = self.api.get_updates(offset=self.banco.get_offset(), timeout=self.timeout_poll)
        for upd in updates or []:
            self._tratar_update(upd)
        return len(updates or [])

    def _para_outro_bot(self, upd: dict) -> bool:
        """True se o texto é um comando '/cmd@OutroBot' (ACHADO da T10/T11)."""
        if not self.username:
            return False
        for chave in ("message", "edited_message"):
            msg = upd.get(chave)
            if not isinstance(msg, dict):
                continue
            texto = msg.get("text")
            partes = texto.split(maxsplit=1) if isinstance(texto, str) else []
            if partes and partes[0].startswith("/") and "@" in partes[0]:
                alvo = partes[0].split("@", 1)[1]
                return alvo.lower() != self.username.lower()
        return False

    def _tratar_update(self, upd: dict) -> None:
        uid = upd.get("update_id") if isinstance(upd, dict) else None
        if not isinstance(uid, int) or isinstance(uid, bool):
            log.warning("Update sem update_id válido ignorado.")
            return
        # R23: a mensagem bruta é gravada ANTES de qualquer interpretação.
        mid = self.banco.gravar_mensagem(upd, tempo.iso(self._agora()))
        envios: list[Envio] = []
        if mid is None:
            log.debug("update %s já gravado; ignorado", uid)
        elif self._para_outro_bot(upd):
            log.info("update %s: comando para outro bot; ignorado", uid)
        else:
            try:
                envios = admin.tratar_admin(upd, self.banco, self.config, self.campos, self.relogio)
                if envios is None:
                    envios = self.conversa.tratar(upd, mid)
            except Exception:
                # A mensagem bruta já está guardada; não deixa um update travar o bot.
                log.exception("Erro ao tratar o update %s (mensagem %s)", uid, mid)
                envios = []
                chat_id = self._chat_privado(upd)
                if chat_id is not None:
                    envios = [Envio(chat_id=chat_id, texto=MSG_ERRO_PROCESSAR)]
        for e in envios:
            self._enviar(e)
        log.info("update %s tratado: %d envio(s)", uid, len(envios))
        # O offset só avança depois de gravar (e de tentar responder).
        self.banco.set_offset(uid + 1)

    @staticmethod
    def _chat_privado(upd: dict) -> "int | None":
        """Id do chat privado do update (message), ou None."""
        msg = upd.get("message") if isinstance(upd, dict) else None
        chat = msg.get("chat") if isinstance(msg, dict) else None
        if isinstance(chat, dict) and chat.get("type") == "private":
            cid = chat.get("id")
            if isinstance(cid, int) and not isinstance(cid, bool):
                return cid
        return None

    def _enviar(self, envio: Envio, silencioso: bool = False) -> bool:
        """Envia; nunca levanta. Devolve True só se o Telegram aceitou."""
        nivel = logging.DEBUG if silencioso else logging.WARNING
        try:
            self.api.enviar(envio)
            return True
        except ErroTelegram as e:
            if e.codigo == 403:
                log.log(nivel, "Usuário %s bloqueou o bot ou não iniciou a conversa (403).",
                        envio.chat_id)
            else:
                log.log(nivel, "Falha ao enviar para %s: %s", envio.chat_id, e)
        except ErroRede as e:
            log.log(nivel, "Falha de rede ao enviar para %s: %s", envio.chat_id, e)
        except Exception as e:  # ex.: arquivo do documento sumiu
            log.log(nivel, "Falha ao enviar para %s: %s", envio.chat_id, type(e).__name__)
        return False

    # -- agenda ------------------------------------------------------------------
    def _agenda(self) -> None:
        try:
            self._lembretes()
        except Exception:
            log.exception("Erro ao processar lembretes")
        try:
            self._backup()
        except Exception:
            log.exception("Erro ao processar backup")

    def _lembretes(self) -> None:
        agora = self._agora()
        hoje = agora.date().isoformat()
        self._falhas_lembrete = {k: v for k, v in self._falhas_lembrete.items() if k[1] == hoje}
        for uid, tipo, envio in agenda.lembretes_devidos(self.banco, self.config, self.campos, agora):
            chave = (uid, hoje, tipo)
            falha = self._falhas_lembrete.get(chave)
            if falha and agora < falha[1]:
                continue  # espera entre tentativas: não insiste a cada ciclo
            # Só registra depois de envio aceito: banco.lembrete_enviado ignora 'ok'.
            if self._enviar(envio, silencioso=falha is not None):
                self.banco.registrar_lembrete(uid, hoje, tipo, tempo.iso(agora), ok=True)
                self._falhas_lembrete.pop(chave, None)
                log.info("lembrete %s enviado ao usuário %s", tipo, uid)
            else:
                n = (falha[0] if falha else 0) + 1
                espera = ESPERA_LEMBRETE[min(n, len(ESPERA_LEMBRETE)) - 1]
                self._falhas_lembrete[chave] = (n, datetime.fromtimestamp(
                    agora.timestamp() + espera, agora.tzinfo))
                if n == 1:
                    log.warning("Lembrete %s para %s falhou; nova tentativa em %d min.",
                                tipo, uid, espera // 60)

    def _backup(self) -> None:
        agora = self._agora()
        if self._proximo_backup and agora < self._proximo_backup:
            return
        if not agenda.backup_devido(self.banco, self.config, agora):
            return
        try:
            destino = exportacao.fazer_backup(
                Path(self.config.dados_dir) / NOME_BANCO, self.config.backup_dir,
                agora, self.config.backup_manter_dias)
        except Exception as e:
            self._proximo_backup = datetime.fromtimestamp(
                agora.timestamp() + ESPERA_BACKUP, agora.tzinfo)
            log.error("Backup falhou (nova tentativa em %d min): %s",
                      ESPERA_BACKUP // 60, e)
            return
        self._proximo_backup = None
        self.banco.meta_set("ultimo_backup_data", agora.date().isoformat())
        log.info("Backup feito: %s", Path(destino).name)

    # -- laço ----------------------------------------------------------------------
    def executar(self, parar: threading.Event) -> int:
        """Repete ciclo() até `parar`. Devolve o código de saída."""
        falhas = 0

        def esperar(seg):
            parar.wait(seg)

        # partida (com a rede fora do ar, tenta de novo)
        while not parar.is_set():
            try:
                codigo = self.preparar()
                if codigo is not None:
                    return codigo
                break
            except ErroTelegram as e:
                if e.codigo == 401:
                    log.error("O Telegram recusou o token (erro 401). Confira TELEGRAM_TOKEN.")
                    return COD_ERRO
                log.error("Erro na partida: %s", e)
                esperar(ESPERA_REDE[0])
            except ErroRede as e:
                espera = ESPERA_REDE[min(falhas, len(ESPERA_REDE) - 1)]
                falhas += 1
                log.warning("Sem rede na partida (%s); nova tentativa em %d s.", e, espera)
                esperar(espera)

        falhas = 0
        while not parar.is_set():
            try:
                self.ciclo()
                falhas = 0
            except ErroRede as e:
                espera = ESPERA_REDE[min(falhas, len(ESPERA_REDE) - 1)]
                falhas += 1
                log.warning("Falha de rede (%s); nova tentativa em %d s.", e, espera)
                esperar(espera)
            except ErroTelegram as e:
                if e.codigo == 409:
                    log.error("Outra instância do bot está rodando com este token.")
                    esperar(ESPERA_409)
                elif e.codigo == 429:
                    espera = e.retry_after or ESPERA_REDE[0]
                    log.warning("Telegram pediu para aguardar %s s (429).", espera)
                    esperar(espera)
                elif e.codigo == 401:
                    log.error("O Telegram recusou o token (erro 401). Confira TELEGRAM_TOKEN.")
                    return COD_ERRO
                else:
                    espera = ESPERA_REDE[min(falhas, len(ESPERA_REDE) - 1)]
                    falhas += 1
                    log.error("Erro do Telegram: %s; nova tentativa em %d s.", e, espera)
                    esperar(espera)
            except Exception:
                espera = ESPERA_REDE[min(falhas, len(ESPERA_REDE) - 1)]
                falhas += 1
                log.exception("Erro inesperado no ciclo; nova tentativa em %d s.", espera)
                esperar(espera)
        log.info("Bot encerrado.")
        return COD_OK
