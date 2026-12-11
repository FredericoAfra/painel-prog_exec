"""Configuração do bot lida do .env (e de os.environ, que prevalece)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import time
from pathlib import Path

from .tempo import fuso as _fuso

_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]{30,}$")
_HORA_RE = re.compile(r"^(\d{1,2}):(\d{2})$")
_DIAS = {"seg": 0, "ter": 1, "qua": 2, "qui": 3, "sex": 4, "sab": 5, "dom": 6}
_MODOS = ("perguntas", "formulario", "ambos")
_AUTORIZACOES = ("lista", "aberta")
_PILOTOS = ("sim", "nao")
_NIVEIS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

PADROES = {
    "TELEGRAM_TOKEN": "",
    "ADMIN_IDS": "",
    "FUSO": "America/Belem",
    "LEMBRETE_HORA": "18:00",
    "LEMBRETE_DIAS": "seg,ter,qua,qui,sex,sab",
    "LEMBRETE_ATE": "22:00",
    "LEMBRETE_REPETIR": "",
    "MODO": "ambos",
    "AUTORIZACAO": "lista",
    "PILOTO": "sim",
    "DADOS_DIR": "dados",
    "BACKUP_DIR": "dados/backups",
    "BACKUP_HORA": "23:30",
    "BACKUP_MANTER_DIAS": "30",
    "CAMPOS_ARQUIVO": "campos.json",
    "LOG_NIVEL": "INFO",
}


class ErroConfig(Exception):
    """Configuração inválida; a mensagem lista todos os problemas (sem o token)."""


def ler_env(caminho: Path) -> dict[str, str]:
    """Lê CHAVE=VALOR de `caminho`. Variáveis já em os.environ prevalecem."""
    valores: dict[str, str] = {}
    texto = Path(caminho).read_text(encoding="utf-8-sig")
    for linha in texto.splitlines():
        linha = linha.strip().lstrip("\ufeff")
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        chave = chave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "'\"":
            valor = valor[1:-1]
        if chave:
            valores[chave] = valor
    for chave in valores:
        if chave in os.environ:
            valores[chave] = os.environ[chave]
    return valores


_VARS_PROXY = ("HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY")


def _exportar_proxy(valores: dict[str, str]) -> None:
    """Exporta proxy do .env para os.environ (o urllib lê de lá), sem sobrescrever
    o que já estiver no ambiente do processo."""
    for chave in _VARS_PROXY:
        valor = valores.get(chave, "").strip()
        if valor and chave not in os.environ:
            os.environ[chave] = valor


@dataclass
class Config:
    token: str
    admin_ids: frozenset
    fuso: str
    lembrete_hora: time
    lembrete_dias: frozenset
    lembrete_ate: time
    lembrete_repetir: "time | None"
    modo: str
    autorizacao: str
    piloto: bool
    dados_dir: Path
    backup_dir: Path
    backup_hora: time
    backup_manter_dias: int
    campos_arquivo: Path
    log_nivel: str

    def __repr__(self) -> str:
        partes = []
        for nome in self.__dataclass_fields__:
            valor = "'***'" if nome == "token" else repr(getattr(self, nome))
            partes.append(f"{nome}={valor}")
        return "Config(" + ", ".join(partes) + ")"

    __str__ = __repr__


def _hora(valor: str, nome: str, erros: list[str]) -> "time | None":
    m = _HORA_RE.match(valor)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if h < 24 and mi < 60:
            return time(h, mi)
    erros.append(f"{nome}: '{valor}' não é uma hora válida no formato HH:MM.")
    return None


def carregar_config(
    base_dir: Path,
    caminho_env: "Path | None" = None,
    exigir_token: bool = True,
) -> Config:
    """Monta a Config. Acumula todos os problemas e levanta ErroConfig."""
    base_dir = Path(base_dir)
    erros: list[str] = []

    if caminho_env is None:
        caminho_env = base_dir / ".env"
    caminho_env = Path(caminho_env)
    arquivo: dict[str, str] = {}
    if caminho_env.is_file():
        arquivo = ler_env(caminho_env)
        _exportar_proxy(arquivo)
    elif not caminho_env.exists() and exigir_token:
        erros.append(f"Arquivo de configuração não encontrado: {caminho_env}. "
                     "Copie .env.exemplo para .env e preencha.")

    def pegar(chave: str) -> str:
        if chave in os.environ:
            valor = os.environ[chave]
        else:
            valor = arquivo.get(chave, "")
        valor = valor.strip()
        if valor == "" and chave != "LEMBRETE_REPETIR" and chave not in (
            "TELEGRAM_TOKEN", "ADMIN_IDS"
        ):
            return PADROES[chave]
        return valor

    # Token (o valor nunca entra nas mensagens)
    token = pegar("TELEGRAM_TOKEN")
    if not token:
        if exigir_token:
            erros.append("TELEGRAM_TOKEN: obrigatório (token do bot no BotFather).")
    elif not _TOKEN_RE.match(token):
        erros.append("TELEGRAM_TOKEN: formato inválido (esperado 123456:ABC..., "
                     "copie de novo do BotFather).")

    # Administradores
    admins: set[int] = set()
    for item in pegar("ADMIN_IDS").split(","):
        item = item.strip()
        if not item:
            continue
        if re.fullmatch(r"-?\d+", item):
            admins.add(int(item))
        else:
            erros.append("ADMIN_IDS: use apenas números separados por vírgula.")
            break
    if exigir_token and not admins:
        erros.append("ADMIN_IDS: informe pelo menos 1 ID numérico de administrador.")

    # Fuso
    nome_fuso = pegar("FUSO")
    try:
        _fuso(nome_fuso)
    except ValueError as e:
        erros.append(f"FUSO: {e}")

    # Horas
    hora = _hora(pegar("LEMBRETE_HORA"), "LEMBRETE_HORA", erros)
    ate = _hora(pegar("LEMBRETE_ATE"), "LEMBRETE_ATE", erros)
    rep_txt = pegar("LEMBRETE_REPETIR")
    repetir = _hora(rep_txt, "LEMBRETE_REPETIR", erros) if rep_txt else None
    backup_hora = _hora(pegar("BACKUP_HORA"), "BACKUP_HORA", erros)
    if hora and ate and ate <= hora:
        erros.append("LEMBRETE_ATE deve ser depois de LEMBRETE_HORA.")
    elif hora and ate and repetir and not (hora < repetir < ate):
        erros.append("LEMBRETE_REPETIR deve ficar entre LEMBRETE_HORA e LEMBRETE_ATE.")

    # Dias
    dias: set[int] = set()
    for item in pegar("LEMBRETE_DIAS").lower().replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        if item in _DIAS:
            dias.add(_DIAS[item])
        else:
            erros.append(f"LEMBRETE_DIAS: dia '{item}' desconhecido "
                         "(use seg, ter, qua, qui, sex, sab, dom).")
    if not dias and not any(e.startswith("LEMBRETE_DIAS") for e in erros):
        erros.append("LEMBRETE_DIAS: informe pelo menos um dia.")

    modo = pegar("MODO").lower()
    if modo not in _MODOS:
        erros.append("MODO: use perguntas, formulario ou ambos.")
    autorizacao = pegar("AUTORIZACAO").lower()
    if autorizacao not in _AUTORIZACOES:
        erros.append("AUTORIZACAO: use lista ou aberta.")
    piloto_txt = pegar("PILOTO").lower()
    if piloto_txt not in _PILOTOS:
        erros.append("PILOTO: use sim ou nao.")
    piloto = piloto_txt == "sim"

    manter = 0
    try:
        manter = int(pegar("BACKUP_MANTER_DIAS"))
        if manter < 1:
            raise ValueError
    except ValueError:
        erros.append("BACKUP_MANTER_DIAS: use um número inteiro maior que zero.")

    nivel = pegar("LOG_NIVEL").upper()
    if nivel not in _NIVEIS:
        erros.append("LOG_NIVEL: use DEBUG, INFO, WARNING, ERROR ou CRITICAL.")

    def caminho(chave: str) -> Path:
        p = Path(pegar(chave))
        return p if p.is_absolute() else base_dir / p

    if erros:
        raise ErroConfig(
            "Configuração inválida:\n" + "\n".join(f"- {e}" for e in erros)
        )

    return Config(
        token=token,
        admin_ids=frozenset(admins),
        fuso=nome_fuso,
        lembrete_hora=hora,
        lembrete_dias=frozenset(dias),
        lembrete_ate=ate,
        lembrete_repetir=repetir,
        modo=modo,
        autorizacao=autorizacao,
        piloto=piloto,
        dados_dir=caminho("DADOS_DIR"),
        backup_dir=caminho("BACKUP_DIR"),
        backup_hora=backup_hora,
        backup_manter_dias=manter,
        campos_arquivo=caminho("CAMPOS_ARQUIVO"),
        log_nivel=nivel,
    )
