#!/usr/bin/env python3
"""Gera web/ficticio/dados_ficticios.js (dados 100% fictícios, semente fixa).

Formato: 'Contrato de dados F1' em plano/PLANO.md. Só biblioteca padrão.
  python scripts/gerar_ficticios.py             grava o arquivo
  python scripts/gerar_ficticios.py --verificar relê o arquivo e confere as regras (sai 1 se falhar)
"""
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "web" / "ficticio" / "dados_ficticios.js"
PREFIXO = "window.DADOS_FICTICIOS = "

SEMENTE = 20261209
REFERENCIA = "2026-12-09T10:00:00-03:00"
ULTIMA_ATUALIZACAO = "2026-12-09T09:45:00-03:00"
HOJE = "2026-12-09"
ULTIMO_PASSADO = "2026-12-08"
INICIO = date(2026, 11, 16)
FIM = date(2026, 12, 12)
TZ = "-03:00"

ST_EXE, ST_PAR, ST_NEX, ST_AGU = "Executada", "Parcial", "Não executada", "Aguardando"
# D20: não existe mais o status "Sem retorno". ST_SEM é só um marcador interno do gerador: a linha que passou do corte
# sem report sai como Não executada, sem motivo (= "Sem justificativa"), origem "automático".
ST_SEM = "(sem justificativa)"
STATUS = [ST_EXE, ST_PAR, ST_NEX, ST_AGU]

MOTIVOS = [
    "Chuva ou condição climática",
    "Falta de material",
    "Sem desligamento ou autorização da concessionária",
    "Acesso negado ou cliente ausente",
    "Equipe desviada para emergência",
    "Veículo ou equipamento com defeito",
    "Equipe incompleta",
    "Obra reprogramada pela fiscalização",
    "Problema de projeto ou campo divergente",
    "Outros (observação obrigatória)",
]
PESO_MOTIVOS = [26, 16, 12, 12, 8, 8, 6, 6, 4, 2]

INTERVENCOES = ["Manutenção", "Expansão", "Substituição", "Reforma", "Ligação nova"]
DESCRICOES = ["Substituição de poste", "Troca de cruzeta", "Lançamento de cabo", "Instalação de transformador",
              "Poda e limpeza de faixa", "Troca de chave fusível", "Ajuste de ramal", "Reforço de rede"]


# ---------------------------------------------------------------- utilidades
def d_iso(d):
    return d.isoformat()


def ts(data_iso, hh, mm):
    return f"{data_iso}T{hh:02d}:{mm:02d}:00{TZ}"


def dia_seguinte(data_iso):
    return d_iso(date.fromisoformat(data_iso) + timedelta(days=1))


def dd_mm_aaaa(data_iso):
    a, m, d = data_iso.split("-")
    return f"{d}/{m}/{a}"


def corte(data_iso):
    return ts(dia_seguinte(data_iso), 8, 0)


# ---------------------------------------------------------------- geração
def gerar():
    rng = random.Random(SEMENTE)

    fiscais = [{"id": f"F{i}", "nome": f"Fiscal {i}"} for i in range(1, 6)]
    polos = ["Polo Norte", "Polo Sul", "Polo Leste"]
    equipes = [{"prefixo": f"EQ {i:02d}", "polo": polos[(i - 1) % 3], "ativa": True} for i in range(1, 25)]

    vigencias = []
    for i in range(1, 24):  # EQ 01..EQ 23
        eq = f"EQ {i:02d}"
        if i == 5:
            vigencias.append({"equipe": eq, "fiscal": "F1", "inicio": "2026-11-16", "fim": "2026-11-29"})
            vigencias.append({"equipe": eq, "fiscal": "F2", "inicio": "2026-11-30", "fim": None})
        else:
            vigencias.append({"equipe": eq, "fiscal": f"F{(i - 1) % 5 + 1}", "inicio": "2026-11-16", "fim": None})

    def fiscal_em(eq, data_iso):
        for v in vigencias:
            if v["equipe"] == eq and v["inicio"] <= data_iso and (v["fim"] is None or data_iso <= v["fim"]):
                return v["fiscal"]
        return None

    motivos = [{"id": i + 1, "nome": n, "exige_observacao": i == 9} for i, n in enumerate(MOTIVOS)]

    # dias de programação: seg a sáb
    dias = []
    d = INICIO
    while d <= FIM:
        if d.weekday() < 6:
            dias.append(d_iso(d))
        d += timedelta(days=1)

    # linhas programadas (estrutura)
    linhas = []
    pool = []          # obras já programadas
    proximo = [1000]
    obra_attr = {}

    def nova_obra():
        cod = f"9000{proximo[0]:04d}"
        proximo[0] += 1
        n = int(cod[4:])
        obra_attr[cod] = {
            "POSTE": f"P-{n:06d}",
            "INTERVENÇAO": rng.choice(INTERVENCOES),
            "PEP": f"PEP-FIC-{n:04d}",
            "DESCRIÇÃO": rng.choice(DESCRICOES),
            "LOCALIDADE": f"Localidade {rng.randint(1, 30):02d}",
            "CLIENTES ATENDIDOS": rng.randint(5, 180),
        }
        return cod

    for data_iso in dias:
        for e in equipes:
            usadas = set()
            for _ in range(rng.choice([1, 1, 2])):
                obra = None
                if pool and rng.random() < 0.24:
                    for _t in range(10):
                        c = rng.choice(pool)
                        if c not in usadas:
                            obra = c
                            break
                if obra is None:
                    obra = nova_obra()
                    pool.append(obra)
                usadas.add(obra)
                linhas.append({"data": data_iso, "equipe": e["prefixo"], "obra": obra})

    linhas.sort(key=lambda r: (r["data"], r["equipe"], r["obra"]))
    for i, r in enumerate(linhas, 1):
        r["id"] = f"P{i:04d}"
        r["fiscal"] = fiscal_em(r["equipe"], r["data"])
    datas_obra = defaultdict(list)
    for r in linhas:
        datas_obra[r["obra"]].append(r["data"])
    for r in linhas:
        r["posterior"] = any(x > r["data"] for x in datas_obra[r["obra"]])

    passado = [r for r in linhas if r["data"] <= ULTIMO_PASSADO]
    hoje = [r for r in linhas if r["data"] == HOJE]

    # status final do passado, por cotas exatas
    n = len(passado)
    n_par, n_nex, n_sem = round(0.08 * n), round(0.15 * n), round(0.07 * n)
    com_post = [r for r in passado if r["posterior"]]
    sem_post = [r for r in passado if not r["posterior"]]
    rng.shuffle(com_post)
    rng.shuffle(sem_post)
    k1 = min(round(n_par * 0.6), len(com_post))
    parciais = com_post[:k1] + sem_post[:n_par - k1]
    ids_par = {r["id"] for r in parciais}
    resto = [r for r in passado if r["id"] not in ids_par]
    rng.shuffle(resto)
    nex = resto[:n_nex]
    sem = resto[n_nex:n_nex + n_sem]
    exe = resto[n_nex + n_sem:]
    for r in parciais:
        r["final"] = ST_PAR
    for r in nex:
        r["final"] = ST_NEX
    for r in sem:
        r["final"] = ST_SEM
    for r in exe:
        r["final"] = ST_EXE

    # motivos das Não executadas: todos os 10 aparecem; F2 com Chuva (swap preserva o multiconjunto)
    lista = list(range(1, 11))
    lista += rng.choices(range(1, 11), weights=PESO_MOTIVOS, k=len(nex) - 10)
    rng.shuffle(lista)
    for r, m in zip(nex, lista):
        r["motivo_id"] = m
    f2_nex = [r for r in nex if r["fiscal"] == "F2" and r["motivo_id"] != 1]
    chuva = [r for r in nex if r["motivo_id"] == 1 and r["fiscal"] != "F2"]
    for a, b in zip(f2_nex[:4], chuva[:4]):
        a["motivo_id"], b["motivo_id"] = b["motivo_id"], a["motivo_id"]

    def obs_motivo(m):
        if m == 10:
            return "[FICTÍCIO] Motivo diverso dos listados; detalhe informado pela equipe."
        return rng.choice(["", "", "[FICTÍCIO] Informado pelo encarregado."])

    def autor(eq):
        return f"Encarregado {eq}"

    def report(em, eq, obra, status, motivo_id=None, obs="", extra=""):
        sufixo = f" {extra}" if extra else ""
        return {"em": em, "autor": autor(eq), "texto": f"[FICTÍCIO] {eq} / {obra} - {status}{sufixo}",
                "status": status, "motivo_id": motivo_id, "observacao": obs}

    def hora_report(r):
        if rng.random() < 0.05:  # report na manhã seguinte, antes do corte
            return ts(dia_seguinte(r["data"]), 6, rng.randint(0, 59))
        return ts(r["data"], rng.randint(14, 20), rng.randint(0, 59))

    for r in linhas:
        r["reports"] = []
        r["correcao"] = None

    # reports simples (final == último report)
    for r in passado:
        if r["final"] == ST_SEM:
            continue
        m = r.get("motivo_id") if r["final"] == ST_NEX else None
        obs = obs_motivo(m) if r["final"] == ST_NEX else ("[FICTÍCIO] Restou serviço." if r["final"] == ST_PAR and rng.random() < .5 else "")
        r["reports"] = [report(hora_report(r), r["equipe"], r["obra"], r["final"], m, obs)]
        r["obs_final"] = obs

    # 2 reports no dia (R4): 6 Executadas com 1º report Parcial/Não executada mais cedo
    elegiveis = [r for r in exe if r["fiscal"] is not None]
    rng.shuffle(elegiveis)
    duplos = elegiveis[:6]
    for k, r in enumerate(duplos):
        h1 = rng.randint(9, 11)
        if k % 2 == 0:
            ant = report(ts(r["data"], h1, rng.randint(0, 59)), r["equipe"], r["obra"], ST_PAR, None, "[FICTÍCIO] Parte executada.")
        else:
            ant = report(ts(r["data"], h1, rng.randint(0, 59)), r["equipe"], r["obra"], ST_NEX, 4, "[FICTÍCIO] Cliente ausente.")
        r["reports"].insert(0, ant)
    usados = {r["id"] for r in duplos}

    # correções (R2): status final difere do último report
    def pegar(lst, k):
        out = [r for r in lst if r["fiscal"] is not None and r["id"] not in usados][:k]
        usados.update(r["id"] for r in out)
        return out

    def corr(r, status, motivo_id, obs, just):
        em = ts(dia_seguinte(r["data"]), 9, rng.randint(0, 29))
        r["correcao"] = {"status": status, "motivo_id": motivo_id, "observacao": obs,
                         "por": next(f["nome"] for f in fiscais if f["id"] == r["fiscal"]),
                         "em": em, "justificativa": just}
        r["obs_final"] = obs

    pe = list(exe); rng.shuffle(pe)
    pp = list(parciais); rng.shuffle(pp)
    pn = list(nex); rng.shuffle(pn)
    # A: final Parcial, report Executada
    for r in pegar(pp, 3):
        r["reports"] = [report(hora_report(r), r["equipe"], r["obra"], ST_EXE)]
        corr(r, ST_PAR, None, "[FICTÍCIO] Parte do serviço pendente.", "[FICTÍCIO] Conferência em campo: execução parcial.")
    # B: final Executada, report Não executada
    for r in pegar(pe, 3):
        r["reports"] = [report(hora_report(r), r["equipe"], r["obra"], ST_NEX, 2, "[FICTÍCIO] Sem material no momento.")]
        corr(r, ST_EXE, None, "", "[FICTÍCIO] Material chegou e a obra foi concluída no mesmo dia.")
    # C: final Não executada, report Executada
    for r in pegar(pn, 3):
        r["reports"] = [report(hora_report(r), r["equipe"], r["obra"], ST_EXE)]
        corr(r, ST_NEX, r["motivo_id"], obs_motivo(r["motivo_id"]), "[FICTÍCIO] Report enviado por engano; obra não executada.")

    # origem e campos finais do passado
    for r in passado:
        if r["correcao"]:
            r["origem"] = "correção"
            r["status"] = r["correcao"]["status"]
            r["motivo_id"] = r["correcao"]["motivo_id"]
            r["observacao"] = r["correcao"]["observacao"]
        elif r["reports"]:
            ult = r["reports"][-1]
            r["origem"] = "report"
            r["status"] = ult["status"]
            r["motivo_id"] = ult["motivo_id"]
            r["observacao"] = ult["observacao"]
        else:
            r["origem"] = "automático"
            r["status"] = ST_NEX  # D20: sem report após o corte = Não executada sem justificativa
            r["motivo_id"] = None
            r["observacao"] = ""

    # hoje: 15% com report antes das 10:00; o resto Aguardando
    rng.shuffle(hoje)
    n_hoje = round(0.15 * len(hoje))
    com_report = {r["id"] for r in hoje[:n_hoje]}
    for r in linhas:
        if r["data"] < HOJE:
            continue
        if r["id"] in com_report:
            st = rng.choices([ST_EXE, ST_PAR, ST_NEX], weights=[70, 10, 20])[0]
            m = rng.choices(range(1, 11), weights=PESO_MOTIVOS)[0] if st == ST_NEX else None
            obs = obs_motivo(m) if st == ST_NEX else ""
            rep = report(ts(HOJE, rng.randint(7, 9), rng.randint(0, 59)), r["equipe"], r["obra"], st, m, obs)
            r.update(reports=[rep], origem="report", status=st, motivo_id=m, observacao=obs)
        else:
            r.update(reports=[], origem="automático", status=ST_AGU, motivo_id=None, observacao="")

    # monta programação
    programacao = []
    for r in linhas:
        a = obra_attr[r["obra"]]
        d = date.fromisoformat(r["data"])
        programacao.append({
            "id": r["id"], "data": r["data"], "equipe": r["equipe"], "obra": r["obra"],
            "fiscal": r["fiscal"], "status": r["status"], "motivo_id": r["motivo_id"], "observacao": r["observacao"],
            "origem": r["origem"], "tem_programacao_posterior": r["posterior"],
            "prog": {"DATA": dd_mm_aaaa(r["data"]), "SEMANA": str(d.isocalendar()[1]), "NOTA": r["obra"],
                     "STATUS": "PROGRAMADO", "POSTE": a["POSTE"], "INTERVENÇAO": a["INTERVENÇAO"], "PEP": a["PEP"],
                     "DESCRIÇÃO": a["DESCRIÇÃO"], "LOCALIDADE": a["LOCALIDADE"], "EQUIPE": r["equipe"],
                     "CLIENTES ATENDIDOS": a["CLIENTES ATENDIDOS"], "OBSERVAÇÃO": ""},
            "reports": r["reports"], "correcao": r["correcao"],
        })

    # fora da programação (R9): obras que não existem na programação
    fora_def = [("2026-12-08", "EQ 24"), ("2026-12-07", "EQ 05"), ("2026-12-02", "EQ 11")]
    fora = []
    for i, (data_iso, eq) in enumerate(fora_def, 1):
        obra = f"9000{9000 + i}"
        fora.append({
            "id": f"R{i:04d}", "data": data_iso, "equipe": eq, "obra": obra,
            "fiscal": fiscal_em(eq, data_iso), "status": ST_EXE, "motivo_id": None, "observacao": "",
            "report": {"em": ts(data_iso, rng.randint(14, 19), rng.randint(0, 59)), "autor": autor(eq),
                       "texto": f"[FICTÍCIO] {eq} / {obra} - Executada (obra não programada)"},
        })

    return {
        "versao": 1,
        "meta": {"fonte": "ficticio", "aviso": "Dados fictícios", "semente": SEMENTE, "referencia": REFERENCIA,
                 "ultima_atualizacao": ULTIMA_ATUALIZACAO, "gerado_por": "scripts/gerar_ficticios.py"},
        "fiscais": fiscais, "equipes": equipes, "vigencias": vigencias, "motivos": motivos,
        "programacao": programacao, "fora_programacao": fora,
    }


def gravar():
    dados = gerar()
    texto = PREFIXO + json.dumps(dados, ensure_ascii=False, indent=1) + ";\n"
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with open(SAIDA, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    print(f"Gravado {SAIDA.relative_to(RAIZ)} ({len(dados['programacao'])} linhas, "
          f"{len(dados['fora_programacao'])} fora da programação)")


# ---------------------------------------------------------------- verificação
def verificar():
    texto = SAIDA.read_text(encoding="utf-8")
    falhas = []

    def chk(nome, ok, detalhe=""):
        print(f"[{'OK' if ok else 'FALHOU'}] {nome}" + (f" ({detalhe})" if detalhe else ""))
        if not ok:
            falhas.append(nome)

    chk("formato 'window.DADOS_FICTICIOS = <json>;\\n'", texto.startswith(PREFIXO) and texto.endswith(";\n"))
    D = json.loads(texto[len(PREFIXO):-2])
    chk("conteúdo idêntico a json.dumps(indent=1, ensure_ascii=False)",
        texto == PREFIXO + json.dumps(D, ensure_ascii=False, indent=1) + ";\n")
    chk("chaves na ordem do contrato",
        list(D) == ["versao", "meta", "fiscais", "equipes", "vigencias", "motivos", "programacao", "fora_programacao"])
    chk("meta", D["meta"]["fonte"] == "ficticio" and D["meta"]["semente"] == SEMENTE and D["meta"]["referencia"] == REFERENCIA)

    P = D["programacao"]
    nomes_mot = {m["id"]: m["nome"] for m in D["motivos"]}
    chk("5 fiscais F1..F5", [f["id"] for f in D["fiscais"]] == [f"F{i}" for i in range(1, 6)]
        and [f["nome"] for f in D["fiscais"]] == [f"Fiscal {i}" for i in range(1, 6)])
    chk("24 equipes EQ 01..EQ 24", [e["prefixo"] for e in D["equipes"]] == [f"EQ {i:02d}" for i in range(1, 25)])
    chk("10 motivos com nomes exatos; só o 10 exige observação",
        [m["nome"] for m in D["motivos"]] == MOTIVOS and [m["id"] for m in D["motivos"]] == list(range(1, 11))
        and [m["id"] for m in D["motivos"] if m["exige_observacao"]] == [10])

    vg = D["vigencias"]
    eq05 = [(v["fiscal"], v["inicio"], v["fim"]) for v in vg if v["equipe"] == "EQ 05"]
    chk("vigências EQ 05 (F1 até 29/11, F2 desde 30/11)",
        eq05 == [("F1", "2026-11-16", "2026-11-29"), ("F2", "2026-11-30", None)])
    chk("EQ 24 sem vigência; demais 22 equipes com fiscal; todos F1..F5 usados",
        not any(v["equipe"] == "EQ 24" for v in vg) and len({v["equipe"] for v in vg}) == 23
        and {v["fiscal"] for v in vg} == {f"F{i}" for i in range(1, 6)})

    def fisc(eq, d):
        for v in vg:
            if v["equipe"] == eq and v["inicio"] <= d and (v["fim"] is None or d <= v["fim"]):
                return v["fiscal"]
        return None

    chk("fiscal de cada linha = vigência na data (R8)", all(r["fiscal"] == fisc(r["equipe"], r["data"]) for r in P))
    chk("ids únicos", len({r["id"] for r in P}) == len(P))
    chk("(data, equipe, obra) único", len({(r["data"], r["equipe"], r["obra"]) for r in P}) == len(P))
    datas = sorted({r["data"] for r in P})
    exp = []
    d = INICIO
    while d <= FIM:
        if d.weekday() < 6:
            exp.append(d_iso(d))
        d += timedelta(days=1)
    chk("programação seg a sáb, 16/11 a 12/12", datas == exp, f"{len(datas)} dias")
    por_dia_eq = Counter((r["data"], r["equipe"]) for r in P)
    chk("1 ou 2 obras por equipe por dia (todas as equipes, todos os dias)",
        len(por_dia_eq) == 24 * len(exp) and set(por_dia_eq.values()) <= {1, 2})
    chk("status com rótulos exatos", all(r["status"] in STATUS for r in P))
    chk("origem válida", all(r["origem"] in ("correção", "report", "automático") for r in P))

    # status final recalculado a partir das regras R2/R3/R4
    ref = REFERENCIA
    erros = 0
    for r in P:
        if r["correcao"]:
            st, mo, org = r["correcao"]["status"], r["correcao"]["motivo_id"], "correção"
        elif r["reports"]:
            u = max(r["reports"], key=lambda x: x["em"])
            st, mo, org = u["status"], u["motivo_id"], "report"
        else:
            st = ST_NEX if ref >= corte(r["data"]) else ST_AGU
            mo, org = None, "automático"
        if (r["status"], r["motivo_id"], r["origem"]) != (st, mo, org):
            erros += 1
    chk("status final = regra R2/R3/R4 (corte 08:00 do dia seguinte)", erros == 0, f"{erros} divergências")
    chk("reports em ordem cronológica, textos '[FICTÍCIO]', horários -03:00",
        all([x["em"] for x in r["reports"]] == sorted(x["em"] for x in r["reports"]) for r in P)
        and all(x["texto"].startswith("[FICTÍCIO]") and x["em"].endswith(TZ) for r in P for x in r["reports"])
        )
    chk("nenhum horário de report/correção após a referência",
        all(x["em"] <= ref for r in P for x in r["reports"]) and all(r["correcao"]["em"] <= ref for r in P if r["correcao"]))

    # distribuição no passado
    passado = [r for r in P if r["data"] <= ULTIMO_PASSADO]
    c = Counter(r["status"] for r in passado)
    n = len(passado)
    c_sj = sum(1 for r in passado if r["status"] == ST_NEX and r["motivo_id"] is None)
    c = Counter({ST_EXE: c[ST_EXE], ST_PAR: c[ST_PAR], ST_NEX: c[ST_NEX] - c_sj, ST_SEM: c_sj, ST_AGU: c[ST_AGU]})
    alvo = {ST_EXE: 70, ST_PAR: 8, ST_NEX: 15, ST_SEM: 7}  # ST_SEM = Não executadas sem justificativa
    dist = {k: 100 * c[k] / n for k in alvo}
    chk("distribuição (data <= 08/12) dentro de 3 p.p. do alvo",
        all(abs(dist[k] - alvo[k]) <= 3 for k in alvo) and c[ST_AGU] == 0,
        ", ".join(f"{k} {dist[k]:.1f}%" for k in alvo) + f"; n={n}")

    fut = [r for r in P if r["data"] >= HOJE]
    chk("linhas >= 09/12 sem report = Aguardando; nenhuma Não executada sem justificativa",
        all(r["status"] == ST_AGU for r in fut if not r["reports"])
        and not any(r["status"] == ST_NEX and r["motivo_id"] is None for r in fut))
    hj = [r for r in P if r["data"] == HOJE]
    com_rep = [r for r in hj if r["reports"]]
    pct = 100 * len(com_rep) / len(hj)
    chk("10% a 20% das linhas de 09/12 com report antes das 10:00",
        10 <= pct <= 20 and all(x["em"] < ts(HOJE, 10, 0) for r in com_rep for x in r["reports"]),
        f"{len(com_rep)}/{len(hj)} = {pct:.1f}%")
    chk("linhas depois de 09/12 sem reports", all(not r["reports"] for r in P if r["data"] > HOJE))

    # estrutura
    por_obra = defaultdict(list)
    for r in P:
        por_obra[r["obra"]].append(r)
    multi_dia = [o for o, rs in por_obra.items() if len({r["data"] for r in rs}) >= 2]
    multi_eq = [o for o, rs in por_obra.items() if len({r["equipe"] for r in rs}) >= 2]
    chk(">= 10 obras programadas em 2+ dias", len(multi_dia) >= 10, str(len(multi_dia)))
    chk(">= 5 obras programadas para 2+ equipes", len(multi_eq) >= 5, str(len(multi_eq)))
    chk("tem_programacao_posterior consistente (outra linha da obra com data maior)",
        all(r["tem_programacao_posterior"] == any(o["data"] > r["data"] for o in por_obra[r["obra"]]) for r in P))
    pc = [r for r in P if r["status"] == ST_PAR]
    pcs = sum(r["tem_programacao_posterior"] for r in pc)
    chk(">= 5 Parciais com programação posterior e >= 5 sem", pcs >= 5 and len(pc) - pcs >= 5,
        f"com {pcs}, sem {len(pc) - pcs}")
    dup = [r for r in P if len(r["reports"]) >= 2]
    chk(">= 3 linhas com 2 reports no dia (o mais recente vale)",
        len(dup) >= 3 and all(len({x["em"][:10] for x in r["reports"]}) == 1 for r in dup)
        and all(r["status"] == r["reports"][-1]["status"] for r in dup), str(len(dup)))
    cor = [r for r in P if r["correcao"] and r["correcao"]["status"] != (r["reports"][-1]["status"] if r["reports"] else None)]
    chk(">= 3 linhas com correção diferente do último report (origem 'correção')",
        len(cor) >= 3 and all(r["origem"] == "correção" for r in cor), str(len(cor)))
    chk("correção com campos do contrato",
        all(set(r["correcao"]) == {"status", "motivo_id", "observacao", "por", "em", "justificativa"}
            for r in P if r["correcao"]))
    ne = [r for r in P if r["status"] == ST_NEX]
    chk("toda Não executada tem motivo, exceto a automática (sem justificativa, D20); só elas têm motivo",
        all(r["motivo_id"] in nomes_mot or (r["motivo_id"] is None and r["origem"] == "automático") for r in ne)
        and all(r["motivo_id"] is None for r in P if r["status"] != ST_NEX))
    usados = {r["motivo_id"] for r in ne if r["motivo_id"] is not None}
    chk("todos os 10 motivos usados", usados == set(range(1, 11)), f"{len(usados)}")
    chk("todo motivo 10 com observação", all(r["observacao"] for r in ne if r["motivo_id"] == 10))
    f2c = [r for r in P if r["fiscal"] == "F2" and r["status"] == ST_NEX and r["motivo_id"] == 1
           and "2026-11-16" <= r["data"] <= ULTIMO_PASSADO]
    chk("cenário f2-chuva: F2 com >= 2 Não executadas por Chuva (16/11 a 08/12)", len(f2c) >= 2, str(len(f2c)))
    e5 = [r["data"] for r in P if r["equipe"] == "EQ 05"]
    chk("EQ 05 com linhas antes e depois de 30/11",
        any(x < "2026-11-30" for x in e5) and any(x >= "2026-11-30" for x in e5)
        and {r["fiscal"] for r in P if r["equipe"] == "EQ 05" and r["data"] < "2026-11-30"} == {"F1"}
        and {r["fiscal"] for r in P if r["equipe"] == "EQ 05" and r["data"] >= "2026-11-30"} == {"F2"})
    chk("EQ 24 sem fiscal nas linhas", all(r["fiscal"] is None for r in P if r["equipe"] == "EQ 24"))

    F = D["fora_programacao"]
    prog_chaves = {(r["data"], r["equipe"], r["obra"]) for r in P}
    chk("3 itens em fora_programacao, status Executada, ids únicos",
        len(F) == 3 and all(f["status"] == ST_EXE and f["motivo_id"] is None for f in F)
        and len({f["id"] for f in F}) == 3)
    chk("fora: não programados para a equipe/data, datas <= 08/12, >= 1 em 07-08/12, um da EQ 24",
        all((f["data"], f["equipe"], f["obra"]) not in prog_chaves and f["data"] <= ULTIMO_PASSADO for f in F)
        and any("2026-12-07" <= f["data"] <= ULTIMO_PASSADO for f in F) and any(f["equipe"] == "EQ 24" for f in F))
    chk("fora: fiscal pela vigência (R8)", all(f["fiscal"] == fisc(f["equipe"], f["data"]) for f in F))
    chk("fora: report com em/autor/texto '[FICTÍCIO]'",
        all(set(f["report"]) == {"em", "autor", "texto"} and f["report"]["texto"].startswith("[FICTÍCIO]") for f in F))

    chk("colunas da programação (D15) completas",
        all(list(r["prog"]) == ["DATA", "SEMANA", "NOTA", "STATUS", "POSTE", "INTERVENÇAO", "PEP", "DESCRIÇÃO",
                                "LOCALIDADE", "EQUIPE", "CLIENTES ATENDIDOS", "OBSERVAÇÃO"]
            and r["prog"]["NOTA"] == r["obra"] and r["prog"]["EQUIPE"] == r["equipe"]
            and r["prog"]["DATA"] == dd_mm_aaaa(r["data"]) for r in P))
    chk("PEPs e postes inventados (prefixo PEP-FIC-)", all(r["prog"]["PEP"].startswith("PEP-FIC-") for r in P))

    print("\nDistribuição (todas as linhas):", dict(Counter(r["status"] for r in P)))
    print("Distribuição (data <= 08/12):", {k: f"{c[k]} ({100 * c[k] / n:.1f}%)" for k in STATUS if c[k]})
    print("Motivos nas Não executadas:", dict(sorted(Counter(r["motivo_id"] for r in ne).items(), key=lambda x: (x[0] is None, x[0] or 0))))
    print("Origem:", dict(Counter(r["origem"] for r in P)))
    print(f"Linhas: {len(P)} (passado {n}, 09/12 {len(hj)}, futuro {len(fut) - len(hj)})")
    if falhas:
        print(f"\n{len(falhas)} checagem(ns) FALHOU: {falhas}")
        return 1
    print("\nTodas as checagens OK")
    return 0


if __name__ == "__main__":
    if "--verificar" in sys.argv[1:]:
        sys.exit(verificar())
    gravar()
