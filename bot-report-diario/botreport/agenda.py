"""Agenda do bot: quem recebe lembrete agora e se o backup diário é devido.

Funções puras: não enviam nada nem registram lembretes; o app envia e chama
banco.registrar_lembrete / banco.meta_set. O `agora` é injetado (datetime no
fuso da config), sem relógio real.
"""

from __future__ import annotations

from datetime import datetime

from .tempo import fmt_data
from .tipos import Envio


def _no_fuso(config, agora: datetime) -> datetime:
    """Converte `agora` para o fuso da config (naive é tratado como já no fuso)."""
    if agora.tzinfo is None:
        return agora
    from .tempo import fuso
    return agora.astimezone(fuso(config.fuso))


def _teclado(config, campos) -> list[list[str]]:
    botoes = []
    if config.modo in ("perguntas", "ambos"):
        botoes.append(["/" + campos.comandos["report"][0]])
    if config.modo in ("formulario", "ambos"):
        botoes.append(["/" + campos.comandos["formulario"][0]])
    return botoes


def _pendentes(banco, hoje: str) -> list[int]:
    """Autorizados sem report de hoje e sem sessão aberta iniciada hoje (R24, D22)."""
    saida = []
    for u in banco.listar_autorizados():
        uid = u["user_id"]
        if banco.tem_report(uid, hoje):
            continue
        sessao = banco.ler_sessao(uid)
        if sessao and sessao.get("data_referencia") == hoje:
            continue
        saida.append(uid)
    return saida


def lembretes_devidos(banco, config, campos, agora: datetime) -> list[tuple[int, str, Envio]]:
    """Lembretes a enviar neste ciclo: lista de (user_id, tipo, Envio)."""
    agora = _no_fuso(config, agora)
    if agora.weekday() not in config.lembrete_dias:
        return []
    hoje = agora.date().isoformat()
    hora = agora.time().replace(tzinfo=None)
    if not (config.lembrete_hora <= hora < config.lembrete_ate):
        return []

    data_txt = fmt_data(agora.date())
    teclado = _teclado(config, campos)
    saida: list[tuple[int, str, Envio]] = []
    for uid in _pendentes(banco, hoje):
        if not banco.lembrete_enviado(uid, hoje, "principal"):
            tipo, nome = "principal", "lembrete"
        elif (config.lembrete_repetir is not None
              and hora >= config.lembrete_repetir
              and not banco.lembrete_enviado(uid, hoje, "repeticao")):
            tipo, nome = "repeticao", "repeticao"
        else:
            continue
        saida.append((uid, tipo, Envio(
            chat_id=uid,
            texto=campos.mensagem(nome, data=data_txt),
            teclado=[list(linha) for linha in teclado],
        )))
    return saida


def backup_devido(banco, config, agora: datetime) -> bool:
    """True se já passou BACKUP_HORA e o backup de hoje ainda não foi feito."""
    agora = _no_fuso(config, agora)
    hoje = agora.date().isoformat()
    return (agora.time().replace(tzinfo=None) >= config.backup_hora
            and banco.meta_get("ultimo_backup_data") != hoje)
