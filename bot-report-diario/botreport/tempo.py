"""Fuso horário e formatação de datas (dd/mm/aaaa, America/Belem por padrão)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# Belém não tem horário de verão: UTC-3 fixo serve de reserva quando o
# Windows não tem o pacote tzdata.
_FALLBACK_BELEM = "America/Belem"


def fuso(nome: str) -> tzinfo:
    """Devolve o fuso `nome`; usa UTC-3 fixo para America/Belem se faltar tzdata."""
    try:
        return ZoneInfo(nome)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        if nome == _FALLBACK_BELEM:
            return timezone(timedelta(hours=-3), _FALLBACK_BELEM)
        raise ValueError(
            f"Fuso horário desconhecido: '{nome}'. Use um nome como "
            f"'America/Belem' (ou instale o pacote tzdata: pip install tzdata)."
        ) from None


def agora(tz: tzinfo) -> datetime:
    """Data e hora atuais no fuso `tz` (com offset)."""
    return datetime.now(tz)


def fmt_data(d: date) -> str:
    """dd/mm/aaaa."""
    return f"{d.day:02d}/{d.month:02d}/{d.year:04d}"


def fmt_data_hora(dt: datetime) -> str:
    """dd/mm/aaaa hh:mm."""
    return f"{fmt_data(dt)} {dt.hour:02d}:{dt.minute:02d}"


def iso(dt: datetime) -> str:
    """ISO 8601 com offset, sem fração (ex.: 2026-12-14T06:00:00-03:00)."""
    return dt.replace(microsecond=0).isoformat()


EXPIRA_SESSAO = timedelta(hours=12)


def sessao_expirada(sessao: dict, agora: datetime) -> bool:
    """True se a sessão está sem atividade há mais de 12 h (atualizado_em, ou iniciado_em)."""
    bruto = sessao.get("atualizado_em") or sessao.get("iniciado_em")
    try:
        ultima = datetime.fromisoformat(bruto)
    except (TypeError, ValueError):
        return False
    if (ultima.tzinfo is None) != (agora.tzinfo is None):
        ultima = ultima.replace(tzinfo=agora.tzinfo)
    return agora - ultima > EXPIRA_SESSAO
