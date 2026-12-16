"""Cálculo de referência do Painel de Execução (F1).

Fonte da verdade dos números da tela, escrita a partir do PRD (R1–R11, D9, D17 e
definições provisórias da R11), de forma independente do JS (não lê web/js/).

Uso:
  python scripts/referencia.py                 calcula os cenários e grava testes/gabarito.json
  python scripts/referencia.py --checar        recalcula e compara com o gabarito gravado (sai 1 se diferir)
  python scripts/referencia.py --validar       confere os dados fictícios contra as regras e a
                                               coerência interna de cada cenário (sai 1 se falhar)
  python scripts/referencia.py --fixture ARQ   calcula os cenários de uma fixture (base + 'esperado' escrito à mão) e
                                               compara (sai 1 se diferir, dizendo cenário e campo)
  python scripts/referencia.py --resumo NOME   imprime os indicadores do cenário em português

Só biblioteca padrão. Datas são civis ('AAAA-MM-DD'); horários sempre com -03:00 (America/Belem).
"""
from __future__ import annotations

import calendar
import hashlib
import json
import sys
from datetime import date, datetime, time, timedelta, timezone
from fractions import Fraction
from pathlib import Path
from urllib.parse import quote

RAIZ = Path(__file__).resolve().parent.parent
ARQ_DADOS = RAIZ / "web" / "ficticio" / "dados_ficticios.js"
ARQ_CENARIOS = RAIZ / "testes" / "cenarios.json"
ARQ_GABARITO = RAIZ / "testes" / "gabarito.json"

PREFIXO_JS = "window.DADOS_FICTICIOS = "
FUSO = timezone(timedelta(hours=-3))  # America/Belem, sem horário de verão
HORA_CORTE = time(8, 0)  # R3/P2/D10: 08:00 do dia seguinte

# Status: rótulo exato (R3) -> código (PLANO.md › Convenções)
STATUS = {
    "Executada": "executada",
    "Parcial": "parcial",
    "Não executada": "nao_executada",
    "Aguardando": "aguardando",
}
CODIGOS = list(STATUS.values())
STATUS_INFORMADOS = {"Executada", "Parcial", "Não executada"}  # report/correção nunca é automático
# D20: "Sem retorno" deixou de existir. Programada que passou do corte sem report vira Não executada SEM motivo
# (motivo_id None = "Sem justificativa"); só a regra automática pode deixar a Não executada sem motivo.
SEM_JUSTIFICATIVA = "sj"  # valor do filtro de motivo e id da categoria no gráfico de motivos
COLUNAS_D15 = ["DATA", "SEMANA", "NOTA", "STATUS", "POSTE", "INTERVENÇAO", "PEP", "DESCRIÇÃO",
               "LOCALIDADE", "EQUIPE", "CLIENTES ATENDIDOS", "OBSERVAÇÃO"]
ORDEM_HASH = ["p", "ini", "fim", "fis", "eq", "st", "mot", "det", "v"]
SEGUROS_URI = "!'()*-._~"
CHAVES_IND = ["programadas", "executadas", "parciais", "nao_executadas", "sem_justificativa", "aguardando",
              "parciais_aderentes", "aderencia", "cobertura"]
COLUNAS_EQ = ["programadas", "executadas", "parciais", "nao_executadas", "aderencia"]


# ----------------------------------------------------------------------------- leitura
def ler_texto_dados() -> str:
    return ARQ_DADOS.read_text(encoding="utf-8")


def ler_dados(texto: str | None = None) -> dict:
    t = (texto if texto is not None else ler_texto_dados()).lstrip("﻿").strip()
    if not t.startswith(PREFIXO_JS):
        raise SystemExit(f"{ARQ_DADOS}: não começa com '{PREFIXO_JS}'")
    t = t[len(PREFIXO_JS):].rstrip()
    if t.endswith(";"):
        t = t[:-1]
    return json.loads(t)


def sha256_dados(texto: str) -> str:
    # Normaliza CRLF -> LF para o hash não mudar com o autocrlf do git no Windows.
    return hashlib.sha256(texto.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def ler_cenarios() -> list[dict]:
    return json.loads(ARQ_CENARIOS.read_text(encoding="utf-8"))["cenarios"]


def d(s: str) -> date:
    return date.fromisoformat(s)


def referencia_data(dados: dict) -> date:
    return d(dados["meta"]["referencia"][:10])


def referencia_hora(dados: dict) -> datetime:
    return datetime.fromisoformat(dados["meta"]["referencia"])


# ----------------------------------------------------------------------------- período (R11, D20)
def dias_ativos(dados: dict, ref: date) -> list[date]:
    """Dias com programação OU apontamento (report), na base inteira (sem filtros), até a data de referência."""
    todos = {l["data"] for l in dados["programacao"]} | {l["data"] for l in dados["fora_programacao"]}
    return sorted(x for x in (d(t) for t in todos) if x <= ref)


def resolver_periodo(filtros: dict, ref: date, ativos: list[date]) -> tuple[tuple[date, date], list[date]]:
    """Devolve ((ini, fim), dias_do_periodo_anterior) conforme a R11 (D20): o anterior só tem dias com atividade.
    hoje/ontem: o último dia com atividade antes do dia. semana/mês: os primeiros N dias com atividade da semana
    (seg–dom) / do mês anterior, sendo N = dias com atividade do período atual. personalizado: os N dias com
    atividade imediatamente antes do início."""
    p = filtros.get("p", "semana")
    um = timedelta(days=1)
    if p == "hoje":
        ini = fim = ref
    elif p == "ontem":
        ini = fim = ref - um
    elif p == "semana":
        ini = ref - timedelta(days=ref.weekday())  # segunda-feira (semana seg–dom)
        fim = ref
    elif p == "mes":
        ini = ref.replace(day=1)
        fim = ref
    elif p == "pers":
        ini, fim = d(filtros["ini"]), d(filtros["fim"])
        if ini > fim or fim > ref:
            raise ValueError(f"período personalizado inválido: {ini}..{fim} (referência {ref})")
    else:
        raise ValueError(f"período desconhecido: {p!r}")
    n = sum(1 for a in ativos if ini <= a <= fim)
    antes = [a for a in ativos if a < ini]
    if p in ("hoje", "ontem"):
        ant = antes[-1:]
    elif p == "semana":
        ant = [a for a in antes if ini - timedelta(days=7) <= a][:n]
    elif p == "mes":
        ult_ant = ini - um
        ant = [a for a in antes if a >= ult_ant.replace(day=1)][:n]
    else:
        ant = antes[len(antes) - n:] if n else []
    return (ini, fim), ant


def dias(ini: date, fim: date) -> list[date]:
    return [ini + timedelta(days=i) for i in range((fim - ini).days + 1)]


# ----------------------------------------------------------------------------- filtros (E)
def passa(linha: dict, filtros: dict, dias_ok: set[date]) -> bool:
    if d(linha["data"]) not in dias_ok:
        return False
    fis = filtros.get("fis")
    if fis is not None:
        if fis == "sem":
            if linha["fiscal"] is not None:
                return False
        elif linha["fiscal"] != fis:
            return False
    eq = filtros.get("eq")
    if eq is not None and linha["equipe"] != eq:
        return False
    st = filtros.get("st")
    if st is not None and STATUS[linha["status"]] != st:
        return False
    mot = filtros.get("mot")
    if mot is not None:
        if mot == SEM_JUSTIFICATIVA:
            if not (linha["status"] == "Não executada" and linha["motivo_id"] is None):
                return False
        elif linha["motivo_id"] != int(mot):
            return False
    return True


def filtrar(linhas: list[dict], filtros: dict, dias_ok) -> list[dict]:
    dias_ok = set(dias_ok)
    return [l for l in linhas if passa(l, filtros, dias_ok)]


# ----------------------------------------------------------------------------- métricas
def pct(num: int, den: int) -> float | None:
    return None if den == 0 else num / den * 100


def contar(linhas: list[dict]) -> dict:
    c = {k: 0 for k in CODIGOS}
    for l in linhas:
        c[STATUS[l["status"]]] += 1
    return c


def indicadores(linhas: list[dict]) -> dict:
    c = contar(linhas)
    prog = len(linhas)
    sem_just = sum(1 for l in linhas if l["status"] == "Não executada" and l["motivo_id"] is None)
    den = prog - c["aguardando"]  # D20: Aguardando sai do denominador da Aderência
    # R5/D9: Parcial aderente = Parcial cuja obra tem outro dia programado depois (qualquer equipe)
    par_ader = sum(1 for l in linhas if l["status"] == "Parcial" and l["tem_programacao_posterior"])
    return {
        "programadas": prog,
        "executadas": c["executada"],
        "parciais": c["parcial"],
        "nao_executadas": c["nao_executada"],
        "sem_justificativa": sem_just,
        "aguardando": c["aguardando"],
        "parciais_aderentes": par_ader,
        "aderencia": pct(c["executada"] + par_ader, den),                # R5 + D20 (sem Aguardando no denominador)
        "cobertura": pct(prog - sem_just, prog),                         # R6 + D17 (Aguardando coberto) + D20
    }


def chave_fiscal(f: str | None) -> str:
    return "sem" if f is None else f


def nome_fiscal(dados: dict, chave: str) -> str:
    if chave == "sem":
        return "Sem fiscal"
    for f in dados["fiscais"]:
        if f["id"] == chave:
            return f["nome"]
    return chave


def fracao(num: int, den: int) -> Fraction | None:
    return None if den == 0 else Fraction(num, den)


def calcular_cenario(dados: dict, cen: dict) -> dict:
    filtros = cen["filtros"]
    ref = referencia_data(dados)
    (ini, fim), dias_ant = resolver_periodo(filtros, ref, dias_ativos(dados, ref))
    P = dados["programacao"]
    atual = filtrar(P, filtros, dias(ini, fim))
    anterior = filtrar(P, filtros, dias_ant)

    # Status por dia: todos os dias do período, inclusive sem programação
    spd = {}
    for dia in dias(ini, fim):
        spd[dia.isoformat()] = contar([l for l in atual if l["data"] == dia.isoformat()])

    # Motivos (R7): sobre as Não executadas; só qtd > 0; qtd desc, id asc
    nao_exec = [l for l in atual if l["status"] == "Não executada"]
    qtd: dict = {}
    for l in nao_exec:
        k = SEM_JUSTIFICATIVA if l["motivo_id"] is None else l["motivo_id"]  # D20
        qtd[k] = qtd.get(k, 0) + 1
    motivos = [{"motivo_id": m, "qtd": q, "pct": pct(q, len(nao_exec))}
               for m, q in sorted(qtd.items(), key=lambda x: (-x[1], x[0] == SEM_JUSTIFICATIVA, 0 if x[0] == SEM_JUSTIFICATIVA else x[0]))]

    # Aderência por fiscal (R8: fiscal vigente na data, já na linha); só fiscais com programadas
    grupos_f: dict[str, list[dict]] = {}
    for l in atual:
        grupos_f.setdefault(chave_fiscal(l["fiscal"]), []).append(l)
    ader_f = []
    for chave, ls in grupos_f.items():
        ind = indicadores(ls)
        ader_f.append({"fiscal": chave, "programadas": ind["programadas"], "executadas": ind["executadas"],
                       "aderentes": ind["executadas"] + ind["parciais_aderentes"],
                       "base": ind["programadas"] - ind["aguardando"],  # denominador da aderência (D20); só auxiliar
                       "aderencia": ind["aderencia"]})

    def ordem_fiscal(x):
        fr = fracao(x["aderentes"], x["base"])
        return (fr is None, -(fr or 0), -x["programadas"], nome_fiscal(dados, x["fiscal"]))
    ader_f.sort(key=ordem_fiscal)

    # Tabela por equipe: uma linha por equipe × fiscal (premissa F1); Aguardando fora das colunas
    grupos_e: dict[tuple[str, str], list[dict]] = {}
    for l in atual:
        grupos_e.setdefault((l["equipe"], chave_fiscal(l["fiscal"])), []).append(l)
    equipes = []
    for (eq, fis) in sorted(grupos_e):
        ind = indicadores(grupos_e[(eq, fis)])
        equipes.append({"equipe": eq, "fiscal": fis, **{k: ind[k] for k in COLUNAS_EQ}})
    ind_atual = indicadores(atual)
    equipes_total = {k: ind_atual[k] for k in COLUNAS_EQ}

    # Obras (tela Obras, D27): o conjunto filtrado (período + filtros) escolhe as obras e dá programadas, executadas,
    # dias e equipes; ultima_data, dias_restantes, conclusao e municipio olham TODAS as linhas da obra (sem filtros).
    por_obra: dict[str, list[dict]] = {}
    for l in atual:
        por_obra.setdefault(l["obra"], []).append(l)
    todas_obra: dict[str, list[dict]] = {}
    for l in P:
        todas_obra.setdefault(l["obra"], []).append(l)
    obras = []
    for ob, ls in por_obra.items():
        tl = todas_obra[ob]
        datas = {l["data"] for l in tl}
        datas_exec = {l["data"] for l in tl if l["status"] == "Executada"}
        ultima = max(datas)
        locs = sorted({(l["prog"].get("LOCALIDADE") or "").strip() for l in tl if l["data"] == ultima} - {""})
        obras.append({"obra": ob, "programadas": len(ls), "executadas": sum(1 for l in ls if l["status"] == "Executada"),
                      "dias": len({l["data"] for l in ls}), "equipes": sorted({l["equipe"] for l in ls}),
                      "ultima_data": ultima,
                      "dias_restantes": sum(1 for x in datas if d(x) > ref),
                      "conclusao": 100 * len(datas_exec) / len(datas),
                      "municipio": locs[0] if locs else ""})
    obras.sort(key=lambda o: o["obra"])
    obras.sort(key=lambda o: o["ultima_data"], reverse=True)

    # Ranking por aderência (tela Ranking, D26). Ordem: aderência desc (fração exata), executadas desc, id asc;
    # divide a posição só com aderência E executadas iguais (1, 2, 3, 3, 5); "Sem fiscal" fica fora do ranking de fiscais.
    def ranquear(itens: list[dict]) -> list[dict]:
        itens = sorted(itens, key=lambda x: (x["_fr"] is None, -(x["_fr"] or 0), -x["executadas"], x["_id"]))
        saida, pos, ant = [], 0, None
        for i, x in enumerate(itens):
            if x["_fr"] is None:
                p = None
            else:
                chave = (x["_fr"], x["executadas"])
                if ant is None or chave != ant:
                    pos = i + 1
                ant = chave
                p = pos
            saida.append({k: v for k, v in x.items() if not k.startswith("_")} | {"pos": p})
        return saida

    rk_fiscais = ranquear([{"fiscal": x["fiscal"], "programadas": x["programadas"], "executadas": x["executadas"], "aderencia": x["aderencia"],
                            "_fr": fracao(x["aderentes"], x["base"]), "_id": x["fiscal"]}
                           for x in ader_f if x["fiscal"] != "sem"])
    rk_equipes = []
    for (eq, fis) in sorted(grupos_e):
        ind = indicadores(grupos_e[(eq, fis)])
        rk_equipes.append({"equipe": eq, "fiscal": fis, "programadas": ind["programadas"], "executadas": ind["executadas"],
                           "aderencia": ind["aderencia"],
                           "_fr": fracao(ind["executadas"] + ind["parciais_aderentes"], ind["programadas"] - ind["aguardando"]), "_id": f"{eq}|{fis}"})
    rk_equipes = ranquear(rk_equipes)
    sem = next((x for x in ader_f if x["fiscal"] == "sem"), None)
    ranking = {"fiscais": rk_fiscais, "equipes": rk_equipes,
               "sem_fiscal": None if sem is None else {"programadas": sem["programadas"], "aderencia": sem["aderencia"]}}

    # Pendentes: Não executadas (inclui as sem justificativa); data desc, equipe asc, obra asc
    pend = [l for l in atual if l["status"] == "Não executada"]
    pend.sort(key=lambda l: l["obra"])
    pend.sort(key=lambda l: l["equipe"])
    pend.sort(key=lambda l: l["data"], reverse=True)

    # Fora da programação (R9): mesmos filtros; status do próprio item; motivo null
    fora = [{**r, "motivo_id": None} for r in dados["fora_programacao"]]
    fora = filtrar(fora, filtros, dias(ini, fim))
    fora.sort(key=lambda l: l["obra"])
    fora.sort(key=lambda l: l["equipe"])
    fora.sort(key=lambda l: l["data"], reverse=True)

    return {
        "nome": cen["nome"],
        "filtros": filtros,
        "hash": montar_hash(filtros),
        "periodo": {"inicio": ini.isoformat(), "fim": fim.isoformat()},
        "anterior": {"inicio": dias_ant[0].isoformat() if dias_ant else None,
                     "fim": dias_ant[-1].isoformat() if dias_ant else None,
                     "dias": [x.isoformat() for x in dias_ant]},
        "indicadores": ind_atual,
        "indicadores_anterior": indicadores(anterior),
        "status_por_dia": spd,
        "motivos": motivos,
        "aderencia_fiscal": [{k: v for k, v in x.items() if k not in ("base", "executadas")} for x in ader_f],  # só auxiliares
        "equipes": equipes,
        "equipes_total": equipes_total,
        "pendentes": [l["id"] for l in pend],
        "obras": obras,
        "ranking": ranking,
        "fora_programacao": [r["id"] for r in fora],
    }


def montar_hash(filtros: dict) -> str:
    partes = []
    for k in ORDEM_HASH:
        v = filtros.get(k)
        if v is None or v == "":
            continue
        if k in ("ini", "fim") and filtros.get("p") != "pers":
            continue
        # mesmo conjunto preservado por encodeURIComponent: A–Z a–z 0–9 - _ . ! ~ * ' ( )
        partes.append(f"{k}={quote(str(v), safe=SEGUROS_URI)}")
    return "#" + "&".join(partes)


def calcular_gabarito(texto: str, dados: dict, cenarios: list[dict]) -> dict:
    return {
        "sha256_dados": sha256_dados(texto),
        "referencia": dados["meta"]["referencia"],
        "cenarios": [calcular_cenario(dados, c) for c in cenarios],
    }


def serializar(g: dict) -> str:
    return json.dumps(g, ensure_ascii=False, indent=1) + "\n"


# ----------------------------------------------------------------------------- validação
class Falhas:
    def __init__(self):
        self.itens: list[str] = []
        self.ok = 0

    def checar(self, cond: bool, msg: str):
        if cond:
            self.ok += 1
        else:
            self.itens.append(msg)


def hora(s: str) -> datetime:
    return datetime.fromisoformat(s)


def vigente(dados: dict, equipe: str, dia: str) -> list[str]:
    return [v["fiscal"] for v in dados["vigencias"]
            if v["equipe"] == equipe and v["inicio"] <= dia and (v["fim"] is None or dia <= v["fim"])]


def validar_dados(dados: dict, F: Falhas):
    ref_h = referencia_hora(dados)
    F.checar(dados["meta"]["referencia"].endswith("-03:00"), "meta.referencia sem -03:00")
    motivos = {m["id"]: m for m in dados["motivos"]}
    fiscais = {f["id"] for f in dados["fiscais"]}
    equipes = {e["prefixo"] for e in dados["equipes"]}

    # Vigências: sem sobreposição por equipe; fiscal conhecido
    por_eq: dict[str, list[dict]] = {}
    for v in dados["vigencias"]:
        F.checar(v["fiscal"] in fiscais, f"vigência com fiscal desconhecido: {v}")
        F.checar(v["equipe"] in equipes, f"vigência com equipe desconhecida: {v}")
        F.checar(v["fim"] is None or v["inicio"] <= v["fim"], f"vigência com fim < início: {v}")
        por_eq.setdefault(v["equipe"], []).append(v)
    for eq, vs in por_eq.items():
        vs = sorted(vs, key=lambda v: v["inicio"])
        for a, b in zip(vs, vs[1:]):
            F.checar(a["fim"] is not None and a["fim"] < b["inicio"], f"vigências sobrepostas em {eq}: {a} × {b}")

    def checar_motivo(obj: dict, onde: str):
        st, mid, obs = obj["status"], obj["motivo_id"], obj.get("observacao") or ""
        if st == "Não executada" and mid is None and obj.get("origem") == "automático":
            F.checar(not obs.strip(), f"{onde}: Não executada sem justificativa não tem observação")
        elif st == "Não executada":
            F.checar(mid in motivos, f"{onde}: Não executada sem motivo válido ({mid})")
            if mid in motivos and motivos[mid]["exige_observacao"]:
                F.checar(obs.strip() != "", f"{onde}: motivo {mid} exige observação")
        else:
            F.checar(mid is None, f"{onde}: status {st} com motivo {mid}")

    chaves = set()
    ids = set()
    for l in dados["programacao"]:
        i = l["id"]
        F.checar(i not in ids, f"id repetido: {i}")
        ids.add(i)
        k = (l["data"], l["equipe"], l["obra"])
        F.checar(k not in chaves, f"{i}: (data, equipe, obra) repetido {k}")
        chaves.add(k)
        F.checar(l["status"] in STATUS, f"{i}: status fora da lista: {l['status']!r}")
        F.checar(l["equipe"] in equipes, f"{i}: equipe desconhecida {l['equipe']}")

        # R8: fiscal = vigência na data da obra; sem vigência -> null
        vig = vigente(dados, l["equipe"], l["data"])
        F.checar(len(vig) <= 1, f"{i}: mais de uma vigência em {l['data']}")
        F.checar(l["fiscal"] == (vig[0] if vig else None), f"{i}: fiscal {l['fiscal']} ≠ vigência {vig}")

        # R2/R4/R3: status final
        for r in l["reports"]:
            F.checar(r["em"].endswith("-03:00"), f"{i}: report sem -03:00")
            F.checar(hora(r["em"]) <= ref_h, f"{i}: report depois da referência")
            F.checar(r["em"][:10] >= l["data"], f"{i}: report antes do dia programado")
            F.checar(r["status"] in STATUS_INFORMADOS, f"{i}: report com status {r['status']!r}")
            checar_motivo(r, f"{i} report {r['em']}")
        horas = [hora(r["em"]) for r in l["reports"]]
        F.checar(len(set(horas)) == len(horas), f"{i}: dois reports no mesmo horário (R4 ambíguo)")
        corr = l["correcao"]
        if corr is not None:
            F.checar(corr["em"].endswith("-03:00"), f"{i}: correção sem -03:00")
            F.checar(hora(corr["em"]) <= ref_h, f"{i}: correção depois da referência")
            F.checar(corr["status"] in STATUS_INFORMADOS, f"{i}: correção com status {corr['status']!r}")
            F.checar(bool(corr.get("por")) and bool(corr.get("justificativa")), f"{i}: correção sem autor/justificativa")
            checar_motivo(corr, f"{i} correção")
            esperado = (corr["status"], corr["motivo_id"], corr.get("observacao") or "", "correção")
        elif l["reports"]:
            r = max(l["reports"], key=lambda r: hora(r["em"]))
            esperado = (r["status"], r["motivo_id"], r.get("observacao") or "", "report")
        else:
            corte = datetime.combine(d(l["data"]) + timedelta(days=1), HORA_CORTE, tzinfo=FUSO)
            esperado = ("Não executada" if ref_h >= corte else "Aguardando", None, "", "automático")  # D20: sem justificativa
        obtido = (l["status"], l["motivo_id"], l.get("observacao") or "", l["origem"])
        F.checar(obtido == esperado, f"{i}: (status, motivo, obs, origem) {obtido} ≠ esperado {esperado}")
        checar_motivo(l, i)

        # D15: colunas da programação
        prog = l["prog"]
        F.checar(list(prog.keys()) == COLUNAS_D15, f"{i}: colunas D15 diferentes: {list(prog.keys())}")
        F.checar(prog.get("NOTA") == l["obra"], f"{i}: NOTA ≠ obra")
        F.checar(prog.get("EQUIPE") == l["equipe"], f"{i}: EQUIPE ≠ equipe")
        F.checar(prog.get("DATA") == d(l["data"]).strftime("%d/%m/%Y"), f"{i}: DATA ≠ data")

    # D9: tem_programacao_posterior recalculado (qualquer equipe, data estritamente maior)
    ultima: dict[str, str] = {}
    for l in dados["programacao"]:
        ultima[l["obra"]] = max(ultima.get(l["obra"], ""), l["data"])
    for l in dados["programacao"]:
        F.checar(l["tem_programacao_posterior"] == (ultima[l["obra"]] > l["data"]),
                 f"{l['id']}: tem_programacao_posterior incoerente")

    # R9: fora da programação não casa com linha programada (obra + data + equipe)
    for r in dados["fora_programacao"]:
        i = r["id"]
        F.checar(i not in ids, f"id repetido: {i}")
        ids.add(i)
        F.checar((r["data"], r["equipe"], r["obra"]) not in chaves, f"{i}: está na programação (R9)")
        F.checar(r["status"] in STATUS_INFORMADOS, f"{i}: status {r['status']!r}")
        F.checar(r["motivo_id"] is None, f"{i}: fora da programação com motivo")
        vig = vigente(dados, r["equipe"], r["data"])
        F.checar(r["fiscal"] == (vig[0] if vig else None), f"{i}: fiscal {r['fiscal']} ≠ vigência {vig}")
        F.checar(hora(r["report"]["em"]) <= ref_h, f"{i}: report depois da referência")

    # Premissas da F1 sobre os dados fictícios (PRD › F1)
    P = dados["programacao"]
    F.checar(len(dados["fiscais"]) == 5, "F1: são 5 fiscais")
    F.checar(len(dados["motivos"]) == 10, "F1: são 10 motivos")
    F.checar(20 <= len(dados["equipes"]) <= 30, "F1: 20 a 30 equipes")
    F.checar(len(dados["fora_programacao"]) == 3, "F1: 3 obras fora da programação")
    F.checar(any(l["fiscal"] is None for l in P), "F1: falta equipe sem fiscal")
    F.checar(any(l["status"] == "Parcial" and l["tem_programacao_posterior"] for l in P), "F1: falta Parcial aderente")
    F.checar(any(l["status"] == "Parcial" and not l["tem_programacao_posterior"] for l in P), "F1: falta Parcial não aderente")
    eqs_por_obra: dict[str, set] = {}
    for l in P:
        eqs_por_obra.setdefault(l["obra"], set()).add(l["equipe"])
    F.checar(any(len(s) > 1 for s in eqs_por_obra.values()), "F1/D8: falta obra programada para mais de uma equipe")
    F.checar(not any(l["data"] > referencia_data(dados).isoformat() and l["status"] != "Aguardando" for l in P),
             "F1: linha depois da referência que não está Aguardando")


def validar_cenario(c: dict, F: Falhas, dados: dict | None = None):
    n = c["nome"]
    for chave in ("indicadores", "indicadores_anterior"):
        ind = c[chave]
        soma = sum(ind[k] for k in ("executadas", "parciais", "nao_executadas", "aguardando"))
        F.checar(ind["sem_justificativa"] <= ind["nao_executadas"], f"[{n}] {chave}: sem_justificativa > nao_executadas")
        F.checar(soma == ind["programadas"], f"[{n}] {chave}: soma dos status ≠ programadas")
        F.checar(ind["parciais_aderentes"] <= ind["parciais"], f"[{n}] {chave}: parciais_aderentes > parciais")
        if ind["programadas"] == 0:
            F.checar(ind["aderencia"] is None and ind["cobertura"] is None, f"[{n}] {chave}: % deveria ser null")
        else:
            for k in ("aderencia", "cobertura"):
                F.checar(ind[k] is not None and 0 <= ind[k] <= 100, f"[{n}] {chave}.{k} fora de 0–100")
    ind = c["indicadores"]
    ini, fim = d(c["periodo"]["inicio"]), d(c["periodo"]["fim"])
    F.checar(list(c["status_por_dia"]) == [x.isoformat() for x in dias(ini, fim)], f"[{n}] status_por_dia sem todos os dias")
    for cod in CODIGOS:
        chave_ind = {"executada": "executadas", "parcial": "parciais", "nao_executada": "nao_executadas",
                     "aguardando": "aguardando"}[cod]
        F.checar(sum(v[cod] for v in c["status_por_dia"].values()) == ind[chave_ind],
                 f"[{n}] status_por_dia.{cod} ≠ indicadores.{chave_ind}")
    F.checar(sum(sum(v.values()) for v in c["status_por_dia"].values()) == ind["programadas"],
             f"[{n}] soma de status_por_dia ≠ programadas")
    F.checar({k: ind[k] for k in COLUNAS_EQ} == c["equipes_total"], f"[{n}] equipes_total ≠ indicadores")
    for k in COLUNAS_EQ[:-1]:
        F.checar(sum(e[k] for e in c["equipes"]) == c["equipes_total"][k], f"[{n}] soma das equipes.{k} ≠ total")
    F.checar(sum(m["qtd"] for m in c["motivos"]) == ind["nao_executadas"], f"[{n}] soma dos motivos ≠ nao_executadas")
    if c["motivos"]:
        F.checar(abs(sum(m["pct"] for m in c["motivos"]) - 100) < 1e-9, f"[{n}] % dos motivos não soma 100")
    F.checar(all(m["qtd"] > 0 for m in c["motivos"]), f"[{n}] motivo com qtd 0")
    F.checar(sum(f["programadas"] for f in c["aderencia_fiscal"]) == ind["programadas"],
             f"[{n}] soma de aderencia_fiscal.programadas ≠ programadas")
    F.checar(sum(f["aderentes"] for f in c["aderencia_fiscal"]) == ind["executadas"] + ind["parciais_aderentes"],
             f"[{n}] soma de aderentes por fiscal ≠ executadas + parciais aderentes")
    F.checar(len(c["pendentes"]) == ind["nao_executadas"], f"[{n}] pendentes ≠ não executadas")
    F.checar(sum(m["qtd"] for m in c["motivos"] if m["motivo_id"] == SEM_JUSTIFICATIVA) == ind["sem_justificativa"],
             f"[{n}] motivo 'sem justificativa' ≠ indicadores.sem_justificativa")
    ant = c["anterior"]["dias"]
    F.checar(ant == sorted(set(ant)) and all(x < c["periodo"]["inicio"] for x in ant), f"[{n}] dias do período anterior inválidos")
    F.checar(sum(o["programadas"] for o in c["obras"]) == ind["programadas"], f"[{n}] soma de obras.programadas ≠ programadas")
    F.checar(sum(o["executadas"] for o in c["obras"]) == ind["executadas"], f"[{n}] soma de obras.executadas ≠ executadas")
    F.checar(len({o["obra"] for o in c["obras"]}) == len(c["obras"]), f"[{n}] obra repetida")
    rk = c["ranking"]
    F.checar(len(rk["fiscais"]) + (1 if rk["sem_fiscal"] else 0) == len(c["aderencia_fiscal"]), f"[{n}] ranking de fiscais ≠ aderencia_fiscal")
    F.checar(len(rk["equipes"]) == len(c["equipes"]), f"[{n}] ranking de equipes ≠ linhas da tabela por equipe")
    for chave in ("fiscais", "equipes"):
        ads = [x["aderencia"] for x in rk[chave] if x["aderencia"] is not None]
        F.checar(ads == sorted(ads, reverse=True), f"[{n}] ranking de {chave} fora de ordem")
        itens = [x for x in rk[chave] if x["aderencia"] is not None]
        # D26: (aderência desc, executadas desc); posição compartilhada só com ambos iguais
        F.checar(all(not (a["aderencia"] == b["aderencia"] and a["executadas"] < b["executadas"])
                     for a, b in zip(itens, itens[1:])),
                 f"[{n}] ranking de {chave} fora de ordem (aderência, executadas)")
        for i, x in enumerate(itens):
            if i and (x["aderencia"], x["executadas"]) == (itens[i - 1]["aderencia"], itens[i - 1]["executadas"]):
                F.checar(x["pos"] == itens[i - 1]["pos"], f"[{n}] ranking de {chave}: empate total com posições diferentes")
            else:
                F.checar(x["pos"] == i + 1, f"[{n}] ranking de {chave}: posição {x['pos']} ≠ {i + 1} sem empate total")
    for o in c["obras"]:
        F.checar(0 <= o["conclusao"] <= 100, f"[{n}] obra {o['obra']}: conclusao fora de 0–100")
        F.checar(o["dias_restantes"] >= 0, f"[{n}] obra {o['obra']}: dias_restantes < 0")
        if dados is not None:  # ultima_data ≥ maior data da obra dentro do período
            no_per = [l["data"] for l in dados["programacao"]
                      if l["obra"] == o["obra"] and c["periodo"]["inicio"] <= l["data"] <= c["periodo"]["fim"]]
            F.checar(not no_per or o["ultima_data"] >= max(no_per), f"[{n}] obra {o['obra']}: ultima_data < maior data do período")
    F.checar(len(set(c["pendentes"])) == len(c["pendentes"]), f"[{n}] pendente repetido")


EXPECTATIVAS_PLANO = ["padrao", "mes", "hoje", "ontem", "pers-tudo", "pers-inicio", "f2", "f2-chuva",
                      "sem-fiscal", "eq05", "sem-justificativa", "vazio"]


def validar_expectativas(cens: dict, F: Falhas):
    """Bordas que o plano exige que os cenários exercitem."""
    F.checar(list(cens) == EXPECTATIVAS_PLANO, f"cenários ≠ lista do PLANO.md: {list(cens)}")
    if "vazio" in cens:
        v = cens["vazio"]["indicadores"]
        F.checar(v["programadas"] == 0 and v["aderencia"] is None and v["cobertura"] is None,
                 "[vazio] deveria ter programadas 0 e % null")
    if "pers-inicio" in cens:
        F.checar(cens["pers-inicio"]["indicadores_anterior"]["programadas"] == 0,
                 "[pers-inicio] anterior deveria ter programadas 0")
    if "f2-chuva" in cens:
        c = cens["f2-chuva"]
        F.checar(c["indicadores"]["nao_executadas"] > 0, "[f2-chuva] sem não executadas (cenário não exercita)")
        F.checar(len(c["motivos"]) == 1 and c["motivos"][0]["motivo_id"] == 1 and c["motivos"][0]["pct"] == 100,
                 "[f2-chuva] motivos deveria ter um único item (1) com pct 100")
        F.checar(sum(e["nao_executadas"] for e in c["equipes"]) == c["indicadores"]["nao_executadas"],
                 "[f2-chuva] total da tabela ≠ Não executadas")
    if "eq05" in cens:
        F.checar([(e["equipe"], e["fiscal"]) for e in cens["eq05"]["equipes"]] == [("EQ 05", "F1"), ("EQ 05", "F2")],
                 "[eq05] deveria ter 2 linhas (EQ 05 × F1, EQ 05 × F2)")
    if "sem-fiscal" in cens:
        F.checar(cens["sem-fiscal"]["indicadores"]["programadas"] > 0, "[sem-fiscal] sem linhas")
    if "pers-tudo" in cens:
        F.checar(len(cens["pers-tudo"]["status_por_dia"]) == 24, "[pers-tudo] deveria ter 24 dias")
    for nome in ("padrao", "hoje"):
        if nome in cens:
            F.checar(cens[nome]["indicadores"]["aguardando"] > 0, f"[{nome}] deveria ter Aguardando")
    if "ontem" in cens:
        F.checar(cens["ontem"]["indicadores"]["sem_justificativa"] > 0, "[ontem] deveria ter Não executada sem justificativa")
        F.checar(cens["ontem"]["indicadores"]["aguardando"] == 0, "[ontem] não deveria ter Aguardando (corte passou)")
    if "sem-justificativa" in cens:
        i = cens["sem-justificativa"]["indicadores"]
        F.checar(i["programadas"] == i["nao_executadas"] == i["sem_justificativa"] > 0,
                 "[sem-justificativa] só deveria ter Não executadas sem justificativa")



# ----------------------------------------------------------------------------- resumo (pt-BR)
def fmt_int(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def fmt_pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1f}".replace(".", ",") + "%"


def fmt_data(s: str) -> str:
    return d(s).strftime("%d/%m/%Y")


def fmt_var_int(a: int, b: int, prog_ant: int) -> str:
    if prog_ant == 0:
        return "—"
    v = a - b
    return f"+{fmt_int(v)}" if v > 0 else ("0" if v == 0 else f"-{fmt_int(-v)}")


def fmt_var_pp(a: float | None, b: float | None) -> str:
    if a is None or b is None:
        return "—"
    v = round(a - b, 1)
    s = f"{abs(v):.1f}".replace(".", ",")
    return ("+" if v > 0 else "-" if v < 0 else "") + s + " p.p."


def imprimir_resumo(dados: dict, c: dict):
    ind, ant = c["indicadores"], c["indicadores_anterior"]
    nomes_mot = {m["id"]: m["nome"] for m in dados["motivos"]}
    print(f"Cenário: {c['nome']}   {c['hash']}")
    print(f"Período: {fmt_data(c['periodo']['inicio'])} a {fmt_data(c['periodo']['fim'])}"
          f"   (anterior: {', '.join(fmt_data(x) for x in c['anterior']['dias']) or '—'})")
    print()
    print(f"{'Indicador':<24}{'Atual':>10}{'Anterior':>10}{'Variação':>14}")
    linhas = [("Programadas", "programadas"), ("Executadas", "executadas"), ("Parciais", "parciais"),
              ("  (aderentes, D9)", "parciais_aderentes"), ("Não executadas", "nao_executadas"),
              ("  (sem justificativa)", "sem_justificativa"), ("Aguardando", "aguardando")]
    for rot, k in linhas:
        print(f"{rot:<24}{fmt_int(ind[k]):>10}{fmt_int(ant[k]):>10}{fmt_var_int(ind[k], ant[k], ant['programadas']):>14}")
    for rot, k in (("Aderência", "aderencia"), ("Cobertura de report", "cobertura")):
        print(f"{rot:<24}{fmt_pct(ind[k]):>10}{fmt_pct(ant[k]):>10}{fmt_var_pp(ind[k], ant[k]):>14}")
    print()
    print("Motivos (sobre Não executadas):")
    if not c["motivos"]:
        print("  —")
    for m in c["motivos"]:
        print(f"  {m['motivo_id']:>2} {'Sem justificativa' if m['motivo_id'] == SEM_JUSTIFICATIVA else nomes_mot.get(m['motivo_id'], '?'):<52}{fmt_int(m['qtd']):>5}{fmt_pct(m['pct']):>8}")
    print("Aderência por fiscal:")
    if not c["aderencia_fiscal"]:
        print("  —")
    for f in c["aderencia_fiscal"]:
        print(f"  {nome_fiscal(dados, f['fiscal']):<12}{fmt_pct(f['aderencia']):>8}   {fmt_int(f['programadas'])} programadas")
    print(f"Tabela por equipe: {len(c['equipes'])} linhas; total {fmt_int(c['equipes_total']['programadas'])} programadas")
    print(f"Pendentes (Não executadas): {len(c['pendentes'])}")
    print(f"Fora da programação: {len(c['fora_programacao'])} {c['fora_programacao']}")


# ----------------------------------------------------------------------------- fixture (PA-002/PA-003)
def comparar_fixture(c: dict, esp: dict, nome: str) -> list[str]:
    """Compara o cenário calculado com o 'esperado' da fixture (escrito à mão). Devolve as diferenças."""
    erros: list[str] = []

    def ig(campo: str, obtido, esperado):
        if obtido != esperado:
            erros.append(f"[{nome}] {campo}: obtido {obtido!r} ≠ esperado {esperado!r}")

    def ader(x):  # aderência esperada como [num, den]
        return None if x is None else x[0] / x[1] * 100

    for chave, rot in (("equipes", "ranking.equipes"), ("fiscais", "ranking.fiscais")):
        if chave not in esp.get("ranking", {}):
            continue
        obt, ex = c["ranking"][chave], esp["ranking"][chave]
        id_ = (lambda x: f"{x['equipe']}|{x['fiscal']}") if chave == "equipes" else (lambda x: x["fiscal"])
        ig(f"{rot} (ordem)", [id_(x) for x in obt], [id_(x) for x in ex])
        for o, e in zip(obt, ex):
            for k in ("pos", "executadas"):
                ig(f"{rot}[{id_(e)}].{k}", o[k], e[k])
            a, b = o["aderencia"], ader(e["aderencia"])
            if (a is None) != (b is None) or (a is not None and abs(a - b) > 1e-9):
                erros.append(f"[{nome}] {rot}[{id_(e)}].aderencia: obtido {a!r} ≠ esperado {b!r}")
    if "obras_ordem" in esp:
        ig("obras (ordem)", [o["obra"] for o in c["obras"]], esp["obras_ordem"])
    por_obra = {o["obra"]: o for o in c["obras"]}
    for ob, e in esp.get("obras", {}).items():
        o = por_obra.get(ob)
        if o is None:
            erros.append(f"[{nome}] obras[{ob}]: ausente")
            continue
        for k, v in e.items():
            if k == "conclusao":
                if abs(o[k] - v) > 1e-9:
                    erros.append(f"[{nome}] obras[{ob}].conclusao: obtido {o[k]!r} ≠ esperado {v!r}")
            else:
                ig(f"obras[{ob}].{k}", o[k], v)
    return erros


def rodar_fixture(arq: Path | None) -> int:
    if arq is None:
        print("uso: --fixture ARQUIVO.json")
        return 1
    fx = json.loads(arq.read_text(encoding="utf-8"))
    dados = fx["dados"]
    F = Falhas()
    erros: list[str] = []
    for cen in fx["cenarios"]:
        c = calcular_cenario(dados, cen)
        validar_cenario(c, F, dados)
        erros += comparar_fixture(c, cen["esperado"], cen["nome"])
    erros += F.itens
    if erros:
        print(f"FALHOU: {len(erros)} diferença(s) na fixture {arq.name}")
        for m in erros:
            print("  - " + m)
        return 1
    print(f"OK: fixture {arq.name}: {len(fx['cenarios'])} cenários conferem com o esperado ({F.ok} checagens internas)")
    return 0


# ----------------------------------------------------------------------------- main
def main(argv: list[str]) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if argv and argv[0] == "--fixture":
        return rodar_fixture(Path(argv[1]) if len(argv) > 1 else None)
    texto = ler_texto_dados()
    dados = ler_dados(texto)
    cenarios = ler_cenarios()

    if not argv:
        g = calcular_gabarito(texto, dados, cenarios)
        ARQ_GABARITO.write_text(serializar(g), encoding="utf-8", newline="\n")
        print(f"Gravado {ARQ_GABARITO.relative_to(RAIZ)}: {len(g['cenarios'])} cenários")
        for c in g["cenarios"]:
            i = c["indicadores"]
            print(f"  {c['nome']:<12} {c['periodo']['inicio']}..{c['periodo']['fim']}  prog {i['programadas']:>4}"
                  f"  ader {fmt_pct(i['aderencia']):>7}  cob {fmt_pct(i['cobertura']):>7}")
        return 0

    if argv[0] == "--checar":
        if not ARQ_GABARITO.exists():
            print("testes/gabarito.json não existe; rode sem argumentos para gravar.")
            return 1
        gravado = json.loads(ARQ_GABARITO.read_text(encoding="utf-8"))
        novo = json.loads(serializar(calcular_gabarito(texto, dados, cenarios)))
        if gravado == novo:
            print(f"OK: gabarito confere ({len(novo['cenarios'])} cenários, sha256 {novo['sha256_dados'][:12]}…)")
            return 0
        print("DIFERENTE: o gabarito gravado não confere com o recálculo.")
        if gravado.get("sha256_dados") != novo["sha256_dados"]:
            print("  sha256_dados mudou (dados fictícios regravados?)")
        gc = {c["nome"]: c for c in gravado.get("cenarios", [])}
        for c in novo["cenarios"]:
            o = gc.get(c["nome"])
            if o is None:
                print(f"  cenário ausente no gravado: {c['nome']}")
                continue
            for k in c:
                if o.get(k) != c[k]:
                    print(f"  [{c['nome']}] {k} difere")
        return 1

    if argv[0] == "--validar":
        F = Falhas()
        validar_dados(dados, F)
        cens = {c["nome"]: calcular_cenario(dados, c) for c in cenarios}
        for c in cens.values():
            validar_cenario(c, F, dados)
        validar_expectativas(cens, F)
        if F.itens:
            print(f"FALHOU: {len(F.itens)} problema(s) ({F.ok} checagens ok)")
            for m in F.itens[:50]:
                print("  - " + m)
            return 1
        print(f"OK: {F.ok} checagens; {len(dados['programacao'])} linhas programadas, "
              f"{len(dados['fora_programacao'])} fora da programação, {len(cens)} cenários coerentes")
        return 0

    if argv[0] == "--resumo":
        nome = argv[1] if len(argv) > 1 else "padrao"
        cen = next((c for c in cenarios if c["nome"] == nome), None)
        if cen is None:
            print(f"cenário desconhecido: {nome}. Disponíveis: {', '.join(c['nome'] for c in cenarios)}")
            return 1
        imprimir_resumo(dados, calcular_cenario(dados, cen))
        return 0

    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
