"""Comandos de administrador: /autorizar, /remover, /usuarios, /exportar (F8, R25, D22).

Só IDs de config.admin_ids executam estes comandos; para qualquer outro
remetente (ou mensagem que não seja comando de admin) devolve None e a
Conversa responde normalmente. Todas as respostas vão ao ID do administrador
(nunca ao chat do grupo), e o CSV só sai para ele.
"""

from __future__ import annotations

import re
from datetime import date, datetime

from . import exportacao, tempo
from .tipos import Envio

COMANDOS = ("autorizar", "remover", "usuarios", "exportar")
_ID_RE = re.compile(r"[0-9]{1,15}")
_DATA_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")

USO_AUTORIZAR = "Uso: /autorizar <id>  (o ID numérico do Telegram da pessoa)."
USO_REMOVER = "Uso: /remover <id>  (o ID numérico do Telegram da pessoa)."
USO_EXPORTAR = "Uso: /exportar  ou  /exportar AAAA-MM-DD AAAA-MM-DD"
MSG_LIBERADO = "Acesso liberado. Você receberá o lembrete diário. Envie /report para começar."


def _agora(relogio, config) -> datetime:
    valor = relogio() if callable(relogio) else relogio
    return valor.astimezone(tempo.fuso(config.fuso)) if valor.tzinfo else valor


def _comando(texto: str) -> tuple[str, list[str]] | None:
    partes = (texto or "").split()
    if not partes or not partes[0].startswith("/"):
        return None
    nome = partes[0][1:].split("@", 1)[0].lower()
    return (nome, partes[1:]) if nome in COMANDOS else None


def _id_valido(txt: str) -> int | None:
    if _ID_RE.fullmatch(txt):
        n = int(txt)
        return n if n > 0 else None
    return None


def _data(txt: str) -> date | None:
    if not _DATA_RE.fullmatch(txt):
        return None
    try:
        return date.fromisoformat(txt)
    except ValueError:
        return None


def _usuarios(banco) -> str:
    usuarios = sorted(banco.listar_usuarios(),
                      key=lambda u: ((u.get("nome") or "").casefold(), u["user_id"]))
    if not usuarios:
        return "Nenhum usuário registrado."
    linhas = ["ID | nome | @username | autorizado | último report"]
    for u in usuarios:
        ult = banco.ultimo_report(u["user_id"])
        quando = "—"
        if ult:
            try:
                quando = tempo.fmt_data(date.fromisoformat(ult["data_referencia"]))
            except (ValueError, TypeError):
                quando = "—"
        user = f"@{u['username']}" if u.get("username") else "—"
        linhas.append(f"{u['user_id']} | {u.get('nome') or '—'} | {user} | "
                      f"{'sim' if u.get('autorizado') else 'não'} | {quando}")
    return "\n".join(linhas)


def tratar_admin(update: dict, banco, config, campos, relogio) -> list[Envio] | None:
    msg = update.get("message") if isinstance(update, dict) else None
    if not isinstance(msg, dict):
        return None
    remetente = (msg.get("from") or {}).get("id")
    if not isinstance(remetente, int) or isinstance(remetente, bool):
        return None
    if remetente not in config.admin_ids:
        return None
    cmd = _comando(msg.get("text"))
    if cmd is None:
        return None
    nome, args = cmd
    admin = remetente
    agora = _agora(relogio, config)

    def resp(texto: str) -> list[Envio]:
        return [Envio(chat_id=admin, texto=texto)]

    if nome in ("autorizar", "remover"):
        uso = USO_AUTORIZAR if nome == "autorizar" else USO_REMOVER
        alvo = _id_valido(args[0]) if len(args) == 1 else None
        if alvo is None:
            return resp(uso)
        if nome == "autorizar":
            banco.autorizar(alvo, admin, tempo.iso(agora))
            saida = resp(f"ID {alvo} autorizado.")
            saida.append(Envio(chat_id=alvo, texto=MSG_LIBERADO))
            return saida
        banco.desautorizar(alvo)
        return resp(f"ID {alvo} removido.")

    if nome == "usuarios":
        return resp(_usuarios(banco))

    # exportar
    if not args:
        ate = agora.date()
        de = ate.replace(day=1)
    elif len(args) == 2:
        de, ate = _data(args[0]), _data(args[1])
        if de is None or ate is None or de > ate:
            return resp(USO_EXPORTAR)
    else:
        return resp(USO_EXPORTAR)
    destino = (config.dados_dir / "exportacoes"
               / f"reports_{de.isoformat()}_{ate.isoformat()}.csv")
    tz = tempo.fuso(config.fuso)
    caminho = exportacao.exportar_reports_csv(banco, campos, de, ate, destino, tz=tz)
    n = len(banco.reports_periodo(de.isoformat(), ate.isoformat()))
    legenda = f"Reports de {tempo.fmt_data(de)} a {tempo.fmt_data(ate)}: {n} linhas"
    return [Envio(chat_id=admin, texto="", documento=str(caminho), legenda=legenda)]
