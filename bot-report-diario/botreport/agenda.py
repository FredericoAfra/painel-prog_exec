"""Agenda do bot: quem recebe lembrete agora e se o backup diário é devido.

Funções puras: não enviam nada nem registram lembretes; o app envia e chama
banco.registrar_lembrete / banco.meta_set. O `agora` é injetado (datetime no
fuso da config), sem relógio real.
"""

from __future__ import annotations

import logging
from datetime import datetime

from .tempo import fmt_data, sessao_expirada
from .tipos import Envio

log = logging.getLogger("botreport.agenda")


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


def _pendentes(banco, hoje: str, agora: datetime | None = None) -> list[int]:
    """Autorizados sem report de hoje e sem sessão aberta iniciada hoje (R24, D22).

    Sessão sem atividade há mais de 12 h conta como descartada (ainda não limpa).
    """
    saida = []
    for u in banco.listar_autorizados():
        uid = u["user_id"]
        if banco.tem_report(uid, hoje):
            continue
        sessao = banco.ler_sessao(uid)
        if (sessao and sessao.get("data_referencia") == hoje
                and not (agora is not None and sessao_expirada(sessao, agora))):
            continue
        saida.append(uid)
    return saida


def _avisar_janela_perdida(banco, hoje: str, agora: datetime | None = None) -> None:
    """R24: bot voltou depois de LEMBRETE_ATE sem ter enviado o lembrete do dia.

    Registra uma linha INFO por dia (o dia fica em meta para não repetir a cada ciclo).
    """
    if banco.meta_get("lembrete_perdido_data") == hoje:
        return
    if not any(not banco.lembrete_enviado(uid, hoje, "principal") for uid in _pendentes(banco, hoje, agora)):
        return
    log.info("lembrete de %s não enviado: bot voltou depois de LEMBRETE_ATE", fmt_data(datetime.fromisoformat(hoje)))
    banco.meta_set("lembrete_perdido_data", hoje)


def lembretes_devidos(banco, config, campos, agora: datetime) -> list[tuple[int, str, Envio]]:
    """Lembretes a enviar neste ciclo: lista de (user_id, tipo, Envio)."""
    agora = _no_fuso(config, agora)
    if agora.weekday() not in config.lembrete_dias:
        return []
    hoje = agora.date().isoformat()
    hora = agora.time().replace(tzinfo=None)
    if hora >= config.lembrete_ate:
        _avisar_janela_perdida(banco, hoje, agora)
        return []
    if hora < config.lembrete_hora:
        return []

    data_txt = fmt_data(agora.date())
    teclado = _teclado(config, campos)
    saida: list[tuple[int, str, Envio]] = []
    for uid in _pendentes(banco, hoje, agora):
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
