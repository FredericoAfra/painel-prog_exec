"""Carga de fiscais e vigências equipe-fiscal a partir do equipes.xlsx (T09, PRD D28/R8/P5).

Grão do xlsx: 1 linha = 1 equipe (EQUIPE única) com 1 fiscal (FISCAL).
O xlsx é somente leitura e tem dados reais: não vai ao git nem aos logs. A saída mostra
só contagens e códigos de equipe, nunca nomes de fiscais.

Modos (combináveis; sem nenhum, roda --relatorio):
  --relatorio  valida o arquivo e confere P5 contra public.equipes (só informa).
  --sql [arq]  grava o SQL idempotente da carga (padrão dados/carga_equipes.sql).
  --conferir   confere, via anon, se o banco tem a vigência aberta de cada equipe.
Somente a chave pública do Supabase é lida do .env.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

if __package__:
    from . import xlsx_simples
    from .gerar_config_web import ConfiguracaoInvalida, ler_env, validar_chave, validar_url
else:
    import xlsx_simples
    from gerar_config_web import ConfiguracaoInvalida, ler_env, validar_chave, validar_url

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA_PADRAO = RAIZ / "equipes.xlsx"
SQL_PADRAO = RAIZ / "dados" / "carga_equipes.sql"
INICIO_VIGENCIA = "2026-06-02"  # D28: o xlsx não tem vigência; início fixo, sem fim.
OBRIGATORIAS = ("EQUIPE", "FISCAL", "STATUS")
TIMEOUT = 20


class EntradaInvalida(ValueError):
    pass


def _norm_fiscal(valor) -> str:
    return re.sub(r"\s+", " ", (valor or "").strip())


def ler_equipes(caminho: Path) -> dict:
    """Lê e valida o xlsx. Retorna equipes válidas, descartadas, duplicadas e status."""
    linhas = xlsx_simples.ler(str(caminho))
    if not linhas or not any(c and c.strip() for c in linhas[0] if c):
        raise EntradaInvalida("cabeçalho ausente na linha 1")
    cab = [(c or "").strip() for c in linhas[0]]
    faltando = [c for c in OBRIGATORIAS if c not in cab]
    if faltando:
        raise EntradaInvalida("colunas obrigatórias ausentes: " + ", ".join(faltando))
    ie, i_f, i_s = cab.index("EQUIPE"), cab.index("FISCAL"), cab.index("STATUS")

    def cel(linha, i):
        return linha[i] if i < len(linha) else None

    validas: list[tuple[str, str]] = []
    descartadas: list[tuple[int, str, str]] = []  # (linha excel, equipe ou '', motivo)
    vistas: dict[str, int] = {}
    duplicadas: list[str] = []
    status: dict[str, int] = {}
    for n, linha in enumerate(linhas[1:], start=2):
        if not any((c or "").strip() for c in linha):
            continue  # linha totalmente vazia não é dado
        eq = (cel(linha, ie) or "").strip().upper()
        fiscal = _norm_fiscal(cel(linha, i_f))
        if not eq:
            descartadas.append((n, "", "sem EQUIPE"))
            continue
        if not fiscal:
            descartadas.append((n, eq, "sem FISCAL"))
            continue
        if eq in vistas:
            if eq not in duplicadas:
                duplicadas.append(eq)
            continue
        vistas[eq] = n
        validas.append((eq, fiscal))
        st = (cel(linha, i_s) or "").strip() or "(vazio)"
        status[st] = status.get(st, 0) + 1
    return {
        "validas": validas,
        "descartadas": descartadas,
        "duplicadas": duplicadas,
        "status": status,
        "fiscais": sorted({f for _, f in validas}),
    }


def _lit(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def gerar_sql(validas: list[tuple[str, str]]) -> str:
    """SQL idempotente: fiscais por nome único; vigência só se a equipe ainda não tem nenhuma."""
    fiscais = sorted({f for _, f in validas})
    partes = [
        "-- Carga de fiscais e vigências (T09, D28). Gerado por scripts/carregar_equipes.py.",
        "-- Contém nomes reais: não versionar.",
        "begin;",
        "insert into public.fiscais (nome) values",
        ",\n".join(f"  ({_lit(f)})" for f in fiscais),
        "on conflict (nome) do nothing;",
    ]
    for eq, fiscal in sorted(validas):
        partes.append(
            "insert into public.equipe_fiscal (equipe, fiscal_id, inicio, fim)\n"
            f"select {_lit(eq)}, f.id, date '{INICIO_VIGENCIA}', null\n"
            f"from public.fiscais f where f.nome = {_lit(fiscal)}\n"
            f"and not exists (select 1 from public.equipe_fiscal v where v.equipe = {_lit(eq)});"
        )
    partes.append("commit;")
    return "\n".join(partes) + "\n"


# --- Supabase (somente leitura, chave pública) ---------------------------------------------

def _config_publica(caminho_env: Path | None = None):
    valores = ler_env(caminho_env) if caminho_env else ler_env()
    url = validar_url(valores.get("SUPABASE_URL", ""))
    chave = validar_chave(valores.get("SUPABASE_CHAVE_PUBLICA", ""))
    return url, chave


def _get(url: str, chave: str, caminho: str):
    import json
    from urllib.error import HTTPError, URLError
    from urllib.request import Request, urlopen

    cab = {"apikey": chave, "Accept": "application/json"}
    if chave.startswith("eyJ"):
        cab["Authorization"] = "Bearer " + chave
    try:
        with urlopen(Request(url + "/rest/v1/" + caminho, headers=cab), timeout=TIMEOUT) as r:
            return json.loads(r.read().decode("utf-8"))
    except HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} em {caminho.split('?')[0]}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("falha de rede ao contatar a API Supabase") from None


def conferir_p5(validas: list[tuple[str, str]], buscar=None) -> list[str]:
    """P5: compara com public.equipes. Só informa. `buscar` permite injetar o GET nos testes."""
    try:
        if buscar is None:
            url, chave = _config_publica()
            buscar = lambda c: _get(url, chave, c)  # noqa: E731
        linhas = buscar("equipes?select=equipe,fiscal")
    except (ConfiguracaoInvalida, RuntimeError, OSError):
        return ["P5 NÃO CONFERIDO (sem .env válido ou sem rede)"]
    banco = {(r.get("equipe") or "").strip().upper(): _norm_fiscal(r.get("fiscal")) for r in linhas}
    ausentes = [eq for eq, _ in validas if eq not in banco]
    divergentes = [eq for eq, f in validas if eq in banco and banco[eq] != f]
    saida = [f"P5: {len(validas) - len(ausentes)} de {len(validas)} equipes do xlsx estão em public.equipes"]
    saida.append("P5 ausentes em public.equipes: " + (", ".join(ausentes) or "nenhuma"))
    saida.append("P5 fiscal diferente de public.equipes.fiscal: " + (", ".join(divergentes) or "nenhuma"))
    return saida


def conferir_banco(validas: list[tuple[str, str]], buscar=None) -> list[str]:
    """Retorna as diferenças (lista vazia = OK). Levanta RuntimeError se não conseguir ler."""
    if buscar is None:
        url, chave = _config_publica()
        buscar = lambda c: _get(url, chave, c)  # noqa: E731
    nomes = {f["id"]: _norm_fiscal(f["nome"]) for f in buscar("fiscais?select=id,nome")}
    vig = buscar("equipe_fiscal?select=equipe,fiscal_id,inicio,fim")
    por_eq: dict[str, list[dict]] = {}
    for v in vig:
        por_eq.setdefault(v["equipe"], []).append(v)
    difs = []
    for eq, fiscal in validas:
        abertas = [v for v in por_eq.get(eq, []) if v.get("fim") is None]
        if not abertas:
            difs.append(f"{eq}: sem vigência aberta")
        elif len(abertas) > 1:
            difs.append(f"{eq}: mais de uma vigência aberta")
        elif abertas[0]["inicio"] != INICIO_VIGENCIA:
            difs.append(f"{eq}: vigência aberta com início {abertas[0]['inicio']} (esperado {INICIO_VIGENCIA})")
        elif nomes.get(abertas[0]["fiscal_id"]) != fiscal:
            difs.append(f"{eq}: fiscal da vigência difere do xlsx")
    return difs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", type=Path, default=ENTRADA_PADRAO, help="xlsx (padrão: equipes.xlsx na raiz)")
    ap.add_argument("--relatorio", action="store_true", help="validação e conferência P5 (padrão)")
    ap.add_argument("--sql", nargs="?", const=SQL_PADRAO, type=Path, help="grava o SQL da carga")
    ap.add_argument("--conferir", action="store_true", help="confere o banco contra o xlsx")
    args = ap.parse_args(argv)
    if not (args.relatorio or args.sql or args.conferir):
        args.relatorio = True

    try:
        d = ler_equipes(args.entrada)
    except EntradaInvalida as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # arquivo ausente ou xlsx corrompido
        print(f"ERRO ao ler a entrada: {type(e).__name__}", file=sys.stderr)
        return 2
    validas = d["validas"]
    codigo = 0

    if args.relatorio:
        print(f"Equipes válidas: {len(validas)}")
        print(f"Fiscais distintos: {len(d['fiscais'])}")
        print("Por STATUS: " + (", ".join(f"{k}={v}" for k, v in sorted(d["status"].items())) or "nenhum"))
        print(f"Linhas descartadas: {len(d['descartadas'])}")
        for n, eq, motivo in d["descartadas"]:
            print(f"  linha {n}{' (' + eq + ')' if eq else ''}: {motivo}")
        if d["duplicadas"]:
            print("EQUIPE REPETIDA: " + ", ".join(d["duplicadas"]))
        for linha in conferir_p5(validas):
            print(linha)

    if args.sql:
        if d["duplicadas"]:
            print("ERRO: EQUIPE repetida no xlsx; SQL não gerado: " + ", ".join(d["duplicadas"]), file=sys.stderr)
            return 2
        if not validas:
            print("ERRO: nenhuma equipe válida; SQL não gerado", file=sys.stderr)
            return 2
        args.sql.parent.mkdir(parents=True, exist_ok=True)
        args.sql.write_text(gerar_sql(validas), encoding="utf-8", newline="\n")
        print(f"SQL gravado: {len(d['fiscais'])} fiscais, {len(validas)} vigências -> {args.sql}")

    if args.conferir:
        try:
            difs = conferir_banco(validas)
        except (ConfiguracaoInvalida, RuntimeError, OSError) as e:
            print(f"ERRO ao conferir: {e}", file=sys.stderr)
            return 2
        if difs:
            print(f"DIFERENÇAS ({len(difs)}):")
            for x in difs:
                print("  " + x)
            codigo = 1
        else:
            print(f"OK: {len(validas)} equipes com vigência aberta desde {INICIO_VIGENCIA}")
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
