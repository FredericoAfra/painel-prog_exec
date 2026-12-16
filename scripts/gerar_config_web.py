"""Gera web/config.js a partir de variáveis de ambiente ou do .env local, sem chaves secretas.

Usado no build da Vercel (vercel.json) e localmente. Opção --saida para testes.
"""

from __future__ import annotations

import base64
import argparse
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[1]
ARQUIVO_ENV = RAIZ / ".env"
ARQUIVO_CONFIG = RAIZ / "web" / "config.js"


class ConfiguracaoInvalida(ValueError):
    """Configuração ausente, inválida ou com chave não pública."""


def ler_env(caminho: Path = ARQUIVO_ENV) -> dict[str, str]:
    if not caminho.is_file():
        raise ConfiguracaoInvalida(".env não encontrado na raiz do projeto.")
    valores: dict[str, str] = {}
    for numero, linha in enumerate(caminho.read_text(encoding="utf-8-sig").splitlines(), 1):
        texto = linha.strip()
        if not texto or texto.startswith("#"):
            continue
        if "=" not in texto:
            raise ConfiguracaoInvalida(f"Linha {numero} inválida no .env.")
        nome, valor = texto.split("=", 1)
        nome = nome.strip()
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in {"'", '"'}:
            valor = valor[1:-1]
        if nome in valores:
            raise ConfiguracaoInvalida(f"Variável duplicada no .env: {nome}.")
        valores[nome] = valor
    return valores


def validar_url(url: str) -> str:
    analisada = urlparse(url)
    if analisada.path not in ("", "/"):
        raise ConfiguracaoInvalida(
            "SUPABASE_URL deve ser a URL base do projeto; remova qualquer caminho após o domínio."
        )
    if (
        analisada.scheme != "https"
        or not analisada.hostname
        or not analisada.hostname.endswith(".supabase.co")
        or analisada.username
        or analisada.password
        or analisada.query
        or analisada.fragment
    ):
        raise ConfiguracaoInvalida("SUPABASE_URL deve ser a URL HTTPS do projeto (*.supabase.co).")
    return url.rstrip("/")


def validar_chave(chave: str) -> str:
    if not chave:
        raise ConfiguracaoInvalida("SUPABASE_CHAVE_PUBLICA está vazia.")
    if chave.startswith(("sb_secret_", "sb_service_role_")):
        raise ConfiguracaoInvalida("A chave informada é secreta; use somente publishable ou anon.")
    if chave.startswith("sb_publishable_"):
        if not re.fullmatch(r"sb_publishable_[A-Za-z0-9_-]+", chave):
            raise ConfiguracaoInvalida("A chave publishable tem formato inválido.")
        return chave
    if not chave.startswith("eyJ"):
        raise ConfiguracaoInvalida("Use uma chave sb_publishable_ ou a chave JWT anon legada.")
    partes = chave.split(".")
    if len(partes) != 3:
        raise ConfiguracaoInvalida("A chave JWT legada tem formato inválido.")
    try:
        payload = partes[1] + "=" * (-len(partes[1]) % 4)
        dados = json.loads(base64.urlsafe_b64decode(payload.encode("ascii")))
    except (ValueError, UnicodeError, json.JSONDecodeError):
        raise ConfiguracaoInvalida("Não foi possível validar o papel da chave JWT.") from None
    if not isinstance(dados, dict) or dados.get("role") != "anon":
        raise ConfiguracaoInvalida("A chave JWT não tem o papel anon; ela não será gravada.")
    return chave


def gerar(
    caminho_env: Path = ARQUIVO_ENV,
    caminho_config: Path = ARQUIVO_CONFIG,
    ambiente: dict[str, str] | None = None,
) -> Path:
    # No build da Vercel não há .env: as variáveis de ambiente bastam.
    valores = ler_env(caminho_env) if caminho_env.is_file() else {}
    fonte = os.environ if ambiente is None else ambiente

    def obter(nome: str) -> str:
        return (fonte.get(nome) or valores.get(nome, "")).strip()

    url = validar_url(obter("SUPABASE_URL"))
    chave = validar_chave(obter("SUPABASE_CHAVE_PUBLICA"))
    conteudo = "window.PAINEL_CONFIG = " + json.dumps(
        {"supabaseUrl": url, "chavePublica": chave}, ensure_ascii=False
    ) + ";\n"
    caminho_config.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho_config.with_name(caminho_config.name + ".tmp")
    try:
        temporario.write_text(conteudo, encoding="utf-8", newline="\n")
        os.replace(temporario, caminho_config)
    finally:
        if temporario.exists():
            temporario.unlink()
    return caminho_config


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--saida", type=Path, default=ARQUIVO_CONFIG, help="arquivo de saída (padrão: web/config.js)")
    args = parser.parse_args(argv)
    try:
        destino = gerar(caminho_config=args.saida)
    except (ConfiguracaoInvalida, OSError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 2
    print(f"Configuração pública gerada em {destino} (arquivo ignorado pelo Git).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
