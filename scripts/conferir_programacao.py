"""Confere a programação de um mês: export da planilha (.xlsx) x tabela programacao do banco.

Grão: 1 linha = data x equipe x obra (NOTA). Compara o conjunto de chaves (data, equipe, obra)
das linhas não removidas do banco com as da planilha (PRD F2, D15, D23).
Sai 0 se BATE, 1 se NÃO BATE, 2 em erro de uso/configuração.

Uso:
  python scripts/conferir_programacao.py --mes 2026-12 --entrada dados/programacao.xlsx
Variáveis: SUPABASE_URL e SUPABASE_CHAVE_PUBLICA (ambiente ou .env, como gerar_config_web).
Testes: --banco-json <arquivo> (lista de objetos data/equipe/obra/removida_em) e
--alias-json <arquivo> (objeto {"NOME NA PLANILHA": "PREFIXO"}), sem rede.
Nunca imprime chaves; a chave anônima só vai no cabeçalho da requisição.
"""

from __future__ import annotations

import argparse
import calendar
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from scripts import xlsx_simples  # noqa: E402

TAMANHO_PAGINA = 1000  # o Supabase devolve no máximo 1000 linhas por chamada
FUSO_BELEM = timezone(timedelta(hours=-3))


class ErroUso(Exception):
    pass


def _norm(v):
    return "" if v is None else str(v).strip().upper()


def mes_corrente():
    return datetime.now(FUSO_BELEM).strftime("%Y-%m")


def limites_mes(mes):
    m = re.fullmatch(r"(\d{4})-(\d{2})", mes or "")
    if not m or not 1 <= int(m.group(2)) <= 12:
        raise ErroUso("--mes deve ser AAAA-MM (ex.: 2026-12).")
    ano, mm = int(m.group(1)), int(m.group(2))
    return f"{ano:04d}-{mm:02d}-01", f"{ano:04d}-{mm:02d}-{calendar.monthrange(ano, mm)[1]:02d}"


def localizar_cabecalho(linhas):
    """Primeira linha, entre as 10 primeiras, com DATA, NOTA e EQUIPE (como Logica.gs)."""
    for i, linha in enumerate(linhas[:10]):
        norm = [_norm(c) for c in linha]
        if "DATA" in norm and "NOTA" in norm and "EQUIPE" in norm:
            return i, norm
    return None


def data_iso(valor):
    """Serial do Excel ou texto d/m/aaaa -> AAAA-MM-DD; ISO passa; o resto volta None (inválida)."""
    s = "" if valor is None else str(valor).strip()
    if not s:
        return None
    try:
        if re.fullmatch(r"\d+(\.\d+)?", s):
            return xlsx_simples.serial_para_iso(s)
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
        if m:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date().isoformat()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
            return datetime.strptime(s, "%Y-%m-%d").date().isoformat()
    except (ValueError, OverflowError):
        return None
    return None


def ler_planilha(caminho, alias=None):
    """Retorna (chaves {(data,equipe,obra): [nº linha]}, descartadas [(linha, motivo)], vazias)."""
    linhas = xlsx_simples.ler(caminho)
    cab = localizar_cabecalho(linhas)
    if cab is None:
        raise ErroUso("Cabeçalho (DATA, NOTA, EQUIPE) não encontrado nas 10 primeiras linhas.")
    ini, norm = cab
    c_data, c_nota, c_eq = norm.index("DATA"), norm.index("NOTA"), norm.index("EQUIPE")
    alias = alias or {}

    def cel(linha, idx):
        return linha[idx] if idx < len(linha) else None

    chaves, descartadas, vazias = {}, [], 0
    for i in range(ini + 1, len(linhas)):
        linha = linhas[i]
        if all(c is None or str(c).strip() == "" for c in linha):
            vazias += 1
            continue
        equipe = _norm(cel(linha, c_eq))
        nota = "" if cel(linha, c_nota) is None else str(cel(linha, c_nota)).strip()
        data = data_iso(cel(linha, c_data))
        if not equipe:
            descartadas.append((i + 1, "EQUIPE vazia"))
        elif data is None:
            descartadas.append((i + 1, "DATA inválida"))
        elif not nota:
            descartadas.append((i + 1, "NOTA vazia"))
        else:
            chaves.setdefault((data, alias.get(equipe, equipe), nota), []).append(i + 1)
    return chaves, descartadas, vazias


def _config_supabase():
    from scripts import gerar_config_web as g
    import os
    valores = g.ler_env() if g.ARQUIVO_ENV.is_file() else {}

    def obter(nome):
        return (os.environ.get(nome) or valores.get(nome, "")).strip()

    try:
        return g.validar_url(obter("SUPABASE_URL")), g.validar_chave(obter("SUPABASE_CHAVE_PUBLICA"))
    except g.ConfiguracaoInvalida as e:
        raise ErroUso(str(e)) from None


def buscar_banco(ini, fim, abrir=urllib.request.urlopen):
    """Lê programacao do mês paginando de 1000 em 1000 até vir uma página incompleta."""
    url, chave = _config_supabase()
    linhas, offset = [], 0
    while True:
        consulta = urllib.parse.urlencode(
            [("select", "data,equipe,obra,removida_em"), ("data", f"gte.{ini}"), ("data", f"lte.{fim}"),
             ("order", "id"), ("limit", TAMANHO_PAGINA), ("offset", offset)]
        )
        req = urllib.request.Request(
            f"{url}/rest/v1/programacao?{consulta}",
            headers={"apikey": chave, "Authorization": f"Bearer {chave}", "Accept": "application/json"},
        )
        try:
            with abrir(req, timeout=30) as r:
                pagina = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raise ErroUso(f"Banco respondeu HTTP {e.code}.") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise ErroUso(f"Falha ao consultar o banco: {type(e).__name__}.") from None
        linhas.extend(pagina)
        if len(pagina) < TAMANHO_PAGINA:
            return linhas
        offset += TAMANHO_PAGINA


def conferir(planilha, banco, alias=None):
    """Compara; retorna dict com contagens e diferenças."""
    ativas = {(b["data"], b["equipe"], b["obra"]) for b in banco if not b.get("removida_em")}
    removidas = {(b["data"], b["equipe"], b["obra"]) for b in banco if b.get("removida_em")}
    pl = set(planilha)
    so_pl = sorted(pl - ativas)
    so_bd = sorted(ativas - pl)
    return {"planilha": len(pl), "banco": len(ativas), "so_planilha": so_pl, "so_banco": so_bd,
            "removidas": removidas, "bate": not so_pl and not so_bd}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mes", default=None, help="AAAA-MM (padrão: mês corrente em America/Belem)")
    p.add_argument("--entrada", type=Path, default=RAIZ / "dados" / "programacao.xlsx")
    p.add_argument("--banco-json", type=Path, default=None, help="lê as linhas do banco deste JSON (testes)")
    p.add_argument("--alias-json", type=Path, default=None, help='{"NOME": "PREFIXO"} (equipe_alias; testes)')
    a = p.parse_args(argv)
    try:
        mes = a.mes or mes_corrente()
        ini, fim = limites_mes(mes)
        if not a.entrada.is_file():
            raise ErroUso(f"Arquivo de entrada não encontrado: {a.entrada}")
        alias = {}
        if a.alias_json:
            alias = {_norm(k): _norm(v) for k, v in json.loads(a.alias_json.read_text(encoding="utf-8")).items()}
        chaves, descartadas, vazias = ler_planilha(a.entrada, alias)
        no_mes = {k: v for k, v in chaves.items() if ini <= k[0] <= fim}
        fora_mes = len(chaves) - len(no_mes)
        if a.banco_json:
            banco = json.loads(a.banco_json.read_text(encoding="utf-8"))
            banco = [b for b in banco if ini <= b["data"] <= fim]
        else:
            banco = buscar_banco(ini, fim)
    except (ErroUso, OSError, ValueError, KeyError) as e:
        print(f"ERRO: {e}", file=sys.stderr)
        return 2

    r = conferir(no_mes, banco)
    print(f"Mês {mes} ({ini} a {fim})")
    print(f"Planilha: {r['planilha']} chaves (data, equipe, obra) no mês; {fora_mes} fora do mês; "
          f"{vazias} linhas vazias ignoradas")
    print(f"Banco: {r['banco']} chaves não removidas; {len(r['removidas'])} removidas")
    dup = {k: v for k, v in no_mes.items() if len(v) > 1}
    if dup:
        print(f"Aviso: {len(dup)} chave(s) repetida(s) na planilha (contam uma vez, como LINHA_DUPLICADA)")
    print(f"Descartadas ({len(descartadas)}; o banco recusaria):")
    for linha, motivo in descartadas:
        print(f"  linha {linha}: {motivo}")
    print(f"Só na planilha ({len(r['so_planilha'])}):")
    for k in r["so_planilha"]:
        nota = " [removida no banco]" if k in r["removidas"] else ""
        print(f"  {k[0]} | {k[1]} | {k[2]} (linha {', '.join(map(str, no_mes[k]))}){nota}")
    print(f"Só no banco ({len(r['so_banco'])}):")
    equipes_pl = {k[1] for k in no_mes}
    for k in r["so_banco"]:
        dica = "" if k[1] in equipes_pl else " [equipe ausente na planilha: possível alias]"
        print(f"  {k[0]} | {k[1]} | {k[2]}{dica}")
    print("BATE" if r["bate"] else "NÃO BATE")
    return 0 if r["bate"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
