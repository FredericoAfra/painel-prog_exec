"""Tipos compartilhados entre os módulos do bot."""

from dataclasses import dataclass


@dataclass
class Envio:
    """Uma mensagem a ser enviada pelo bot.

    teclado: ReplyKeyboard de botões de texto (lista de linhas de rótulos).
    remover_teclado: pede ao Telegram que remova o teclado atual.
    documento: caminho de arquivo a enviar com sendDocument.
    legenda: legenda do documento, quando houver.
    """

    chat_id: int
    texto: str
    teclado: list[list[str]] | None = None
    remover_teclado: bool = False
    documento: str | None = None
    legenda: str | None = None
