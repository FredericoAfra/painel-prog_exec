"""Exportação CSV dos reports e mensagens e backup do banco SQLite (F8, R21, R22).

Somente biblioteca padrão. CSV com ';' e BOM (utf-8-sig) para o Excel pt-BR.

Proteção contra injeção de fórmula: toda célula de TEXTO digitado por usuários
(valores dos campos, nome, texto não reconhecido, texto e nome das mensagens)
que comece com = + - @ tab ou CR ganha um apóstrofo (') na frente, para o Excel
não avaliá-la como fórmula. Ids, datas, modo e versão gerados pelo bot não mudam.
"""

from __future__ import annotations

import csv
import sqlite3
from datetime import date, datetime, tzinfo
from pathlib import Path

from . import tempo

PADRAO_BACKUP = "relatorios_*.sqlite3"


class ErroBackup(Exception):
    """Backup recusado (cópia corrompida ou falha ao copiar)."""


_PERIGOSOS = ("=", "+", "-", "@", "\t", "\r")


def _seguro(texto) -> str:
    """Texto livre de usuário seguro para planilha (prefixo ' se parecer fórmula)."""
    texto = "" if texto is None else str(texto)
    return "'" + texto if texto.startswith(_PERIGOSOS) else texto


def _escrever(destino: Path, cabecalho: list[str], linhas) -> Path:
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "w", encoding="utf-8-sig", newline="") as arq:
        w = csv.writer(arq, delimiter=";", quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
        w.writerow(cabecalho)
        w.writerows(linhas)
    return destino


def _data_br(iso_data: str) -> str:
    try:
        return tempo.fmt_data(date.fromisoformat(iso_data))
    except (ValueError, TypeError):
        return iso_data or ""


def _data_hora_br(iso_dt: str, tz: tzinfo) -> str:
    try:
        return tempo.fmt_data_hora(datetime.fromisoformat(iso_dt).astimezone(tz))
    except (ValueError, TypeError):
        return iso_dt or ""


def exportar_reports_csv(banco, campos, de: date, ate: date, destino: Path,
                         apenas_vigentes: bool = True, tz: tzinfo | None = None) -> Path:
    """Grava os reports com data_referencia entre `de` e `ate` (inclusive)."""
    tz = tz or tempo.fuso("America/Belem")
    reports = banco.reports_periodo(de.isoformat(), ate.isoformat(), apenas_vigentes)
    nomes = {r["user_id"]: r["nome"] for r in
             banco._c.execute("SELECT user_id, nome FROM usuarios")}
    ativos = [c.chave for c in campos.lista]
    extras = sorted({k for r in reports for k in r["valores"]} - set(ativos))
    fixas = ["id", "data_referencia", "enviado_em", "user_id", "usuario", "modo",
             "campos_versao", "substitui_id"]
    cabecalho = fixas + [c.rotulo for c in campos.lista] + extras + ["texto_nao_reconhecido"]

    def linha(r):
        v = r["valores"]
        return ([r["id"], _data_br(r["data_referencia"]), _data_hora_br(r["enviado_em"], tz),
                 r["user_id"], _seguro(nomes.get(r["user_id"])), r["modo"], r["campos_versao"],
                 r["substitui_id"] if r["substitui_id"] is not None else ""]
                + [_seguro(v.get(k)) for k in ativos + extras]
                + [_seguro(r["texto_nao_reconhecido"])])

    return _escrever(destino, cabecalho, (linha(r) for r in reports))


def exportar_mensagens_csv(banco, de: date, ate: date, destino: Path,
                           tz: tzinfo | None = None) -> Path:
    """Grava as mensagens recebidas entre `de` e `ate` (sem o JSON bruto)."""
    tz = tz or tempo.fuso("America/Belem")
    cur = banco._c.execute(
        "SELECT id, update_id, tipo, recebida_em, user_id, user_nome, texto FROM mensagens"
        " WHERE recebida_em >= ? AND recebida_em < ? ORDER BY id",
        (de.isoformat(), date.fromordinal(ate.toordinal() + 1).isoformat()),
    )
    cab = ["id", "update_id", "tipo", "recebida_em", "user_id", "user_nome", "texto"]
    linhas = ([r["id"], r["update_id"], r["tipo"], _data_hora_br(r["recebida_em"], tz),
               "" if r["user_id"] is None else r["user_id"], _seguro(r["user_nome"]),
               _seguro(r["texto"])] for r in cur)
    return _escrever(destino, cab, linhas)


def fazer_backup(caminho_banco: Path, backup_dir: Path, agora: datetime,
                 manter_dias: int) -> Path:
    """Cópia consistente (API de backup do SQLite), verificada; depois apaga as antigas."""
    if not Path(caminho_banco).is_file():
        raise ErroBackup(f"banco não encontrado em {caminho_banco}; nada foi feito")
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    destino = backup_dir / f"relatorios_{agora:%Y-%m-%d_%H%M}.sqlite3"
    origem = sqlite3.connect(str(caminho_banco))
    copia = sqlite3.connect(str(destino))
    try:
        origem.backup(copia)
        resultado = copia.execute("PRAGMA integrity_check").fetchone()[0]
    except sqlite3.Error as e:
        resultado = f"erro: {e}"
    finally:
        copia.close()
        origem.close()
    if resultado != "ok":
        destino.unlink(missing_ok=True)
        raise ErroBackup(f"backup inválido (integrity_check: {resultado}); nada foi apagado")
    limite = agora.timestamp() - manter_dias * 86400
    for arq in backup_dir.glob(PADRAO_BACKUP):
        if arq != destino and arq.is_file() and arq.stat().st_mtime < limite:
            arq.unlink()
    return destino
