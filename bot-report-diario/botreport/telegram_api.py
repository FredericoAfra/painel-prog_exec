"""Cliente mínimo da Bot API do Telegram, só com a biblioteca padrão.

Nenhuma mensagem de erro, log ou repr contém a URL ou o token: as exceções
citam apenas o nome do método. O urllib respeita HTTPS_PROXY/HTTP_PROXY.
"""

import json
import mimetypes
import os
import uuid
import urllib.error
import urllib.request

from botreport.tipos import Envio

LIMITE_TEXTO = 4096
ATUALIZACOES_PERMITIDAS = ["message", "edited_message", "callback_query"]


class ErroTelegram(Exception):
    """A API respondeu com ok=false."""

    def __init__(self, metodo, codigo=None, descricao="", retry_after=None):
        super().__init__(f"Telegram {metodo}: erro {codigo}: {descricao}")
        self.metodo = metodo
        self.codigo = codigo
        self.descricao = descricao
        self.retry_after = retry_after


class ErroRede(Exception):
    """Falha de rede, timeout ou resposta sem JSON."""

    def __init__(self, metodo, descricao=""):
        super().__init__(f"Rede {metodo}: {descricao}")
        self.metodo = metodo
        self.descricao = descricao


def dividir_texto(texto: str, limite: int = LIMITE_TEXTO) -> list[str]:
    """Divide em pedaços de até `limite` caracteres, preferindo fim de linha."""
    if len(texto) <= limite:
        return [texto]
    partes = []
    resto = texto
    while len(resto) > limite:
        corte = resto.rfind("\n", 0, limite)
        if corte <= 0:
            partes.append(resto[:limite])
            resto = resto[limite:]
        else:
            partes.append(resto[:corte])
            resto = resto[corte + 1:]
    partes.append(resto)
    return partes


class TelegramAPI:
    def __init__(self, token: str, base: str = "https://api.telegram.org", timeout: int = 30):
        self._token = token
        self._base = base.rstrip("/")
        self._timeout = timeout

    def __repr__(self):
        return "TelegramAPI(...)"

    # --- chamada de baixo nível -------------------------------------------
    def _url(self, metodo):
        return f"{self._base}/bot{self._token}/{metodo}"

    def _chamar(self, metodo, corpo=None, timeout=None, bruto=None, tipo="application/json"):
        dados = bruto if bruto is not None else json.dumps(corpo or {}).encode("utf-8")
        req = urllib.request.Request(
            self._url(metodo), data=dados, method="POST",
            headers={"Content-Type": tipo},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout or self._timeout) as resp:
                texto = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            try:
                texto = e.read().decode("utf-8", "replace")
            except Exception:
                texto = ""
            return self._interpretar(metodo, texto, f"HTTP {e.code}")
        except Exception as e:  # URLError, timeout, ConnectionError, ...
            raise ErroRede(metodo, type(e).__name__) from None
        return self._interpretar(metodo, texto, "resposta")

    def _interpretar(self, metodo, texto, origem):
        try:
            resposta = json.loads(texto)
            if not isinstance(resposta, dict):
                raise ValueError
        except ValueError:
            raise ErroRede(metodo, f"{origem} sem JSON válido") from None
        if resposta.get("ok"):
            return resposta.get("result")
        params = resposta.get("parameters") or {}
        raise ErroTelegram(
            metodo,
            codigo=resposta.get("error_code"),
            descricao=str(resposta.get("description", "")),
            retry_after=params.get("retry_after"),
        )

    # --- métodos -----------------------------------------------------------
    def get_me(self):
        return self._chamar("getMe")

    def get_webhook_info(self):
        return self._chamar("getWebhookInfo")

    def get_updates(self, offset: int, timeout: int = 25):
        corpo = {
            "offset": offset,
            "timeout": timeout,
            "allowed_updates": ATUALIZACOES_PERMITIDAS,
        }
        return self._chamar("getUpdates", corpo, timeout=timeout + 10)

    def send_message(self, chat_id, texto, teclado=None, remover_teclado=False):
        partes = dividir_texto(texto)
        resultado = None
        for i, parte in enumerate(partes):
            corpo = {"chat_id": chat_id, "text": parte}
            if i == len(partes) - 1:
                if teclado:
                    corpo["reply_markup"] = {
                        "keyboard": [[{"text": r} for r in linha] for linha in teclado],
                        "resize_keyboard": True,
                        "one_time_keyboard": False,
                    }
                elif remover_teclado:
                    corpo["reply_markup"] = {"remove_keyboard": True}
            resultado = self._chamar("sendMessage", corpo)
        return resultado

    def send_document(self, chat_id, caminho, legenda=None):
        limite = uuid.uuid4().hex
        campos = {"chat_id": str(chat_id)}
        if legenda:
            campos["caption"] = legenda
        corpo = bytearray()
        for nome, valor in campos.items():
            corpo += (
                f'--{limite}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n'
                f"{valor}\r\n"
            ).encode("utf-8")
        arquivo = os.path.basename(caminho)
        tipo_arq = mimetypes.guess_type(arquivo)[0] or "application/octet-stream"
        with open(caminho, "rb") as f:
            conteudo = f.read()
        corpo += (
            f'--{limite}\r\nContent-Disposition: form-data; name="document"; '
            f'filename="{arquivo}"\r\nContent-Type: {tipo_arq}\r\n\r\n'
        ).encode("utf-8")
        corpo += conteudo + f"\r\n--{limite}--\r\n".encode("utf-8")
        return self._chamar(
            "sendDocument", bruto=bytes(corpo),
            tipo=f"multipart/form-data; boundary={limite}", timeout=120,
        )

    def set_my_commands(self, comandos):
        lista = [{"command": c, "description": d} for c, d in comandos]
        return self._chamar("setMyCommands", {"commands": lista})

    def enviar(self, envio: Envio):
        if envio.documento:
            return self.send_document(envio.chat_id, envio.documento, envio.legenda)
        return self.send_message(
            envio.chat_id, envio.texto,
            teclado=envio.teclado, remover_teclado=envio.remover_teclado,
        )
