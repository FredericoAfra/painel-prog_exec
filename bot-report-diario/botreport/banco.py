"""Banco SQLite local do bot (mensagens brutas, usuários, sessões, reports, lembretes).

Somente biblioteca padrão. Uma conexão, uso em uma só thread.
Dados pessoais ficam apenas neste banco local (R20-R25).
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from . import tempo

NOME_BANCO = "relatorios.sqlite3"
SCHEMA_VERSAO = "1"
_BELEM = tempo.fuso("America/Belem")


class ErroBanco(Exception):
    """Operação recusada por violar uma regra de integridade do banco."""

_ESQUEMA = """
CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS mensagens (
    id INTEGER PRIMARY KEY,
    update_id INTEGER UNIQUE NOT NULL,
    tipo TEXT NOT NULL,
    chat_id INTEGER, user_id INTEGER, user_nome TEXT, texto TEXT,
    data_telegram TEXT,
    recebida_em TEXT NOT NULL,
    json_bruto TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usuarios (
    user_id INTEGER PRIMARY KEY,
    nome TEXT, username TEXT,
    autorizado INTEGER NOT NULL DEFAULT 0,
    autorizado_por INTEGER, autorizado_em TEXT,
    criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessoes (
    user_id INTEGER PRIMARY KEY,
    estado_json TEXT NOT NULL,
    atualizada_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    data_referencia TEXT NOT NULL,
    iniciado_em TEXT NOT NULL,
    enviado_em TEXT NOT NULL,
    modo TEXT NOT NULL,
    campos_versao TEXT NOT NULL,
    valores_json TEXT NOT NULL,
    texto_nao_reconhecido TEXT,
    substitui_id INTEGER REFERENCES reports(id),
    mensagem_ids TEXT NOT NULL DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS lembretes (
    user_id INTEGER NOT NULL,
    data TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('principal','repeticao')),
    enviado_em TEXT NOT NULL,
    ok INTEGER NOT NULL,
    erro TEXT,
    PRIMARY KEY (user_id, data, tipo)
);
"""

_VIGENTE = "NOT EXISTS (SELECT 1 FROM reports o WHERE o.substitui_id = reports.id)"


def _iso_de_epoch(segundos) -> str | None:
    if not isinstance(segundos, (int, float)):
        return None
    return tempo.iso(datetime.fromtimestamp(segundos, _BELEM))


def _report_dict(linha: sqlite3.Row | None) -> dict | None:
    if linha is None:
        return None
    d = dict(linha)
    d["valores"] = json.loads(d.pop("valores_json"))
    d["mensagem_ids"] = json.loads(d["mensagem_ids"])
    return d


class Banco:
    def __init__(self, conn: sqlite3.Connection):
        self._c = conn

    # --- mensagens -------------------------------------------------------
    def gravar_mensagem(self, update: dict, recebida_em: str) -> int | None:
        """Grava o update bruto. Devolve o id, ou None se o update_id já existia."""
        tipo = next(
            (k for k in ("message", "edited_message", "callback_query") if k in update),
            "outro",
        )
        corpo = update.get(tipo) if tipo != "outro" else None
        corpo = corpo if isinstance(corpo, dict) else {}
        if tipo == "callback_query":
            de = corpo.get("from") or {}
            msg = corpo.get("message") or {}
            chat_id = (msg.get("chat") or {}).get("id", de.get("id"))
            texto = corpo.get("data")
            data_tg = _iso_de_epoch(msg.get("date"))
        else:
            de = corpo.get("from") or {}
            chat_id = (corpo.get("chat") or {}).get("id")
            texto = corpo.get("text") if corpo.get("text") is not None else corpo.get("caption")
            data_tg = _iso_de_epoch(corpo.get("date"))
        nome = " ".join(p for p in (de.get("first_name"), de.get("last_name")) if p) or None
        cur = self._c.execute(
            "INSERT INTO mensagens (update_id, tipo, chat_id, user_id, user_nome,"
            " texto, data_telegram, recebida_em, json_bruto) VALUES (?,?,?,?,?,?,?,?,?)"
            " ON CONFLICT(update_id) DO NOTHING",
            (
                update["update_id"], tipo, chat_id, de.get("id"), nome, texto,
                data_tg, recebida_em, json.dumps(update, ensure_ascii=False),
            ),
        )
        self._c.commit()
        return cur.lastrowid if cur.rowcount else None

    def mensagem(self, id_: int) -> dict | None:
        r = self._c.execute("SELECT * FROM mensagens WHERE id=?", (id_,)).fetchone()
        return dict(r) if r else None

    # --- meta / offset ---------------------------------------------------
    def meta_get(self, chave: str) -> str | None:
        r = self._c.execute("SELECT valor FROM meta WHERE chave=?", (chave,)).fetchone()
        return r["valor"] if r else None

    def meta_set(self, chave: str, valor: str) -> None:
        self._c.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES (?,?)", (chave, str(valor)))
        self._c.commit()

    def get_offset(self) -> int:
        v = self.meta_get("offset")
        return int(v) if v is not None else 0

    def set_offset(self, n: int) -> None:
        self.meta_set("offset", str(int(n)))

    # --- usuários --------------------------------------------------------
    def upsert_usuario(self, user_id: int, nome: str | None, username: str | None, agora: str) -> None:
        self._c.execute(
            "INSERT INTO usuarios (user_id, nome, username, criado_em) VALUES (?,?,?,?)"
            " ON CONFLICT(user_id) DO UPDATE SET nome=excluded.nome, username=excluded.username",
            (user_id, nome, username, agora),
        )
        self._c.commit()

    def autorizar(self, user_id: int, por: int, agora: str) -> None:
        self._c.execute(
            "INSERT INTO usuarios (user_id, autorizado, autorizado_por, autorizado_em, criado_em)"
            " VALUES (?,1,?,?,?) ON CONFLICT(user_id) DO UPDATE SET autorizado=1,"
            " autorizado_por=excluded.autorizado_por, autorizado_em=excluded.autorizado_em",
            (user_id, por, agora, agora),
        )
        self._c.commit()

    def desautorizar(self, user_id: int) -> None:
        self._c.execute("UPDATE usuarios SET autorizado=0 WHERE user_id=?", (user_id,))
        self._c.commit()

    def esta_autorizado(self, user_id: int) -> bool:
        r = self._c.execute("SELECT autorizado FROM usuarios WHERE user_id=?", (user_id,)).fetchone()
        return bool(r and r["autorizado"])

    def listar_usuarios(self) -> list[dict]:
        return [dict(r) for r in self._c.execute("SELECT * FROM usuarios ORDER BY user_id")]

    def listar_autorizados(self) -> list[dict]:
        return [dict(r) for r in self._c.execute("SELECT * FROM usuarios WHERE autorizado=1 ORDER BY user_id")]

    # --- sessões ---------------------------------------------------------
    def ler_sessao(self, user_id: int) -> dict | None:
        r = self._c.execute("SELECT estado_json FROM sessoes WHERE user_id=?", (user_id,)).fetchone()
        return json.loads(r["estado_json"]) if r else None

    def gravar_sessao(self, user_id: int, estado: dict, agora: str) -> None:
        self._c.execute(
            "INSERT OR REPLACE INTO sessoes (user_id, estado_json, atualizada_em) VALUES (?,?,?)",
            (user_id, json.dumps(estado, ensure_ascii=False), agora),
        )
        self._c.commit()

    def apagar_sessao(self, user_id: int) -> None:
        self._c.execute("DELETE FROM sessoes WHERE user_id=?", (user_id,))
        self._c.commit()

    # --- reports ---------------------------------------------------------
    def gravar_report(self, user_id, data_referencia, iniciado_em, enviado_em, modo,
                      campos_versao, valores: dict, texto_nao_reconhecido=None,
                      substitui_id=None, mensagem_ids: list[int] | None = None) -> int:
        """Sempre insere uma linha nova; correção aponta para a anterior em substitui_id (R22).

        substitui_id deve ser um report existente, do mesmo usuário e ainda vigente
        (sem sucessor); senão levanta ErroBanco. Assim a cadeia 1->2->3 é linear.
        """
        if substitui_id is not None:
            ant = self._c.execute("SELECT user_id FROM reports WHERE id=?", (substitui_id,)).fetchone()
            if ant is None:
                raise ErroBanco(f"substitui_id {substitui_id} não existe")
            if ant["user_id"] != user_id:
                raise ErroBanco(f"report {substitui_id} pertence a outro usuário")
            suc = self._c.execute("SELECT id FROM reports WHERE substitui_id=?", (substitui_id,)).fetchone()
            if suc is not None:
                raise ErroBanco(
                    f"report {substitui_id} já foi substituído pelo {suc['id']}; corrija o vigente"
                )
        cur = self._c.execute(
            "INSERT INTO reports (user_id, data_referencia, iniciado_em, enviado_em, modo,"
            " campos_versao, valores_json, texto_nao_reconhecido, substitui_id, mensagem_ids)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                user_id, data_referencia, iniciado_em, enviado_em, modo, str(campos_versao),
                json.dumps(valores, ensure_ascii=False), texto_nao_reconhecido, substitui_id,
                json.dumps(list(mensagem_ids or [])),
            ),
        )
        self._c.commit()
        return cur.lastrowid

    def report(self, id_: int) -> dict | None:
        return _report_dict(self._c.execute("SELECT * FROM reports WHERE id=?", (id_,)).fetchone())

    def ultimo_report(self, user_id: int, data_referencia: str | None = None) -> dict | None:
        sql = f"SELECT * FROM reports WHERE user_id=? AND {_VIGENTE}"
        args: list = [user_id]
        if data_referencia is not None:
            sql += " AND data_referencia=?"
            args.append(data_referencia)
        sql += " ORDER BY id DESC LIMIT 1"
        return _report_dict(self._c.execute(sql, args).fetchone())

    def reports_periodo(self, de: str, ate: str, apenas_vigentes: bool = True) -> list[dict]:
        sql = "SELECT * FROM reports WHERE data_referencia BETWEEN ? AND ?"
        if apenas_vigentes:
            sql += f" AND {_VIGENTE}"
        sql += " ORDER BY data_referencia, id"
        return [_report_dict(r) for r in self._c.execute(sql, (de, ate))]

    def tem_report(self, user_id: int, data: str) -> bool:
        return self.ultimo_report(user_id, data) is not None

    # --- lembretes -------------------------------------------------------
    def lembrete_enviado(self, user_id: int, data: str, tipo: str) -> bool:
        return self._c.execute(
            "SELECT 1 FROM lembretes WHERE user_id=? AND data=? AND tipo=?", (user_id, data, tipo)
        ).fetchone() is not None

    def registrar_lembrete(self, user_id: int, data: str, tipo: str, enviado_em: str,
                           ok: bool, erro: str | None = None) -> None:
        self._c.execute(
            "INSERT OR REPLACE INTO lembretes (user_id, data, tipo, enviado_em, ok, erro)"
            " VALUES (?,?,?,?,?,?)",
            (user_id, data, tipo, enviado_em, 1 if ok else 0, erro),
        )
        self._c.commit()

    def fechar(self) -> None:
        self._c.close()


def abrir(caminho: Path) -> Banco:
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(caminho))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(_ESQUEMA)
    conn.execute("INSERT OR REPLACE INTO meta (chave, valor) VALUES ('schema_versao', ?)", (SCHEMA_VERSAO,))
    conn.commit()
    return Banco(conn)
