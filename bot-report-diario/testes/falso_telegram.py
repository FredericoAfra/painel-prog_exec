"""Telegram falso para testes: mesmos métodos públicos de TelegramAPI, sem rede."""

import time

from botreport.tipos import Envio


class FalsoTelegram:
    def __init__(self):
        self.updates = []
        self.enviadas = []
        self.comandos = []
        self.webhook_url = ""
        self.falhar_proximo = None

    def _checar_falha(self):
        if self.falhar_proximo is not None:
            erro, self.falhar_proximo = self.falhar_proximo, None
            raise erro

    def get_me(self):
        self._checar_falha()
        return {"id": 1, "is_bot": True, "first_name": "Bot Teste", "username": "bot_teste"}

    def get_webhook_info(self):
        self._checar_falha()
        return {"url": self.webhook_url}

    def get_updates(self, offset: int, timeout: int = 25):
        self._checar_falha()
        return [u for u in self.updates if u["update_id"] >= offset]

    def send_message(self, chat_id, texto, teclado=None, remover_teclado=False):
        self._checar_falha()
        self.enviadas.append(Envio(chat_id=chat_id, texto=texto, teclado=teclado,
                                   remover_teclado=remover_teclado))
        return {"message_id": len(self.enviadas)}

    def send_document(self, chat_id, caminho, legenda=None):
        self._checar_falha()
        self.enviadas.append(Envio(chat_id=chat_id, texto="", documento=caminho, legenda=legenda))
        return {"message_id": len(self.enviadas)}

    def set_my_commands(self, comandos):
        self._checar_falha()
        self.comandos = list(comandos)
        return True

    def enviar(self, envio: Envio):
        if envio.documento:
            return self.send_document(envio.chat_id, envio.documento, envio.legenda)
        return self.send_message(envio.chat_id, envio.texto, teclado=envio.teclado,
                                 remover_teclado=envio.remover_teclado)


def _base(user_id, texto, update_id, nome, username, data, chave):
    return {
        "update_id": update_id,
        chave: {
            "message_id": update_id,
            "from": {"id": user_id, "is_bot": False, "first_name": nome, "username": username},
            "chat": {"id": user_id, "type": "private", "first_name": nome, "username": username},
            "date": int(data if data is not None else time.time()),
            "text": texto,
        },
    }


def msg(user_id, texto, update_id, nome="Fulano Teste", username="fulano_teste", data=None):
    return _base(user_id, texto, update_id, nome, username, data, "message")


def editada(user_id, texto, update_id, nome="Fulano Teste", username="fulano_teste", data=None):
    return _base(user_id, texto, update_id, nome, username, data, "edited_message")
