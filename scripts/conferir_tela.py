"""Confere a tela (web/execucao.html no Chrome/Edge headless) contra testes/gabarito.json.

Lê todos os elementos com data-ref/data-valor do DOM final e compara com o gabarito pelo
"Catálogo de data-ref" de plano/PLANO.md. Uma linha por cenário x seção:
  OK                  tudo igual
  FALHOU              valor diferente, ref ausente ou ref inesperada (até 5 diferenças)
  NAO IMPLEMENTADO    a seção ainda não tem conteúdo nem data-ref no DOM (stub) - conta como falha
                      (use --tolerar-pendentes para não falhar por isso; nunca vira OK)

Uso:
  python scripts/conferir_tela.py                       # todas as seções, todos os cenários
  python scripts/conferir_tela.py --secoes estado       # só data-estado (+ ?simular=erro|carregando|vazio)
  python scripts/conferir_tela.py --cenario f2-chuva --secoes linhas,pendentes
Código de saída 1 se algo falhar.
"""

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import navegador  # noqa: E402

PAGINA = RAIZ / "web" / "execucao.html"
GABARITO = RAIZ / "testes" / "gabarito.json"
TOL = 1e-6
SECOES = ["estado", "indicadores", "dias", "motivos", "fiscais", "linhas", "pendentes", "fora", "obras", "ranking"]
# container da seção na página (usado para distinguir "stub vazio" de "implementado")
CONTAINER = {"indicadores": "sec-indicadores", "dias": "sec-status-dia", "motivos": "sec-motivos",
             "fiscais": "sec-aderencia-fiscal", "linhas": "sec-serie", "pendentes": "sec-pendentes",
             "fora": "sec-fora", "obras": "sec-obras", "ranking": "sec-ranking"}
PREFIXO = {"indicadores": "ind.", "dias": "dia.", "motivos": "mot.", "fiscais": "fis.", "linhas": "lin.", "obras": "ob.", "ranking": "rk."}
CHAVES_IND = ["programadas", "executadas", "parciais", "nao_executadas", "aguardando",
              "aderencia", "cobertura"]
COD_STATUS = ["executada", "parcial", "nao_executada", "aguardando"]
COLS_EQ = ["programadas", "executadas", "parciais", "nao_executadas", "aderencia"]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Leitor(HTMLParser):
    """Coleta refs (data-ref -> data-valor), linhas pend/fora (ids em ordem) e conteúdo dos containers."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs, self.linhas = {}, {"pend": [], "fora": [], "obra": []}
        self.estado = None
        self.pronto = None
        self.conteudo = set()
        self._pilha = []   # ids de container ativos por nível
        self.sinc_hidden = None    # #sec-sincronizacao tem atributo hidden? (None = não existe)
        self.proto_hidden = None   # .prototipo tem atributo hidden? (None = não existe)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self.pronto = a.get("data-pronto")
        if a.get("id") == "sec-sincronizacao":
            self.sinc_hidden = "hidden" in a
        if "prototipo" in (a.get("class") or "").split() and self.proto_hidden is None:
            self.proto_hidden = "hidden" in a
        if a.get("data-estado") is not None and a.get("id") == "conteudo":
            self.estado = a["data-estado"]
        ref = a.get("data-ref")
        if ref in ("pend", "fora", "obra"):
            self.linhas[ref].append(a.get("data-id"))
        elif ref is not None and ref not in self.refs:
            self.refs[ref] = a.get("data-valor")
        for c in self._pilha:           # qualquer tag dentro de um container conta como conteúdo
            if c:
                self.conteudo.add(c)
        if tag not in VOID:
            self._pilha.append(a.get("id") if a.get("id") in CONTAINER.values() else None)

    def handle_endtag(self, tag):
        if tag not in VOID and self._pilha:
            self._pilha.pop()

    # containers aninhados: herda o id do pai para marcar todos os ancestrais
    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)


def ler(html):
    p = Leitor()
    p.feed(html)
    return p


def numero(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return v


def igual(esp, obt):
    """esp: número|None do gabarito; obt: texto de data-valor. Inteiros exatos, percentuais tol. 1e-6."""
    o = numero(obt)
    if esp is None:
        return o is None
    if not isinstance(o, float):
        return False
    return abs(o - float(esp)) <= TOL


CAMPOS_TEXTO = ("municipio", "ultima_data")


def igual_texto(esp, obt):
    """Comparação exata de texto (município, data AAAA-MM-DD); None do gabarito = vazio."""
    return (esp or "") == (obt or "")


def comparar(ref, esp, obt):
    if ref.startswith("ob.") and ref.rsplit(".", 1)[-1] in CAMPOS_TEXTO:
        return igual_texto(esp, obt)
    return igual(esp, obt)


def fmt(v):
    return "''" if v is None else repr(v)


# --------------------------------------------------------------- valores esperados por seção
def esperado(cen, secao):
    """dict ref -> valor esperado (secoes por data-ref)."""
    e = {}
    if secao == "indicadores":
        for k in CHAVES_IND:
            e[f"ind.{k}"] = cen["indicadores"][k]
            e[f"ind.{k}.ant"] = cen["indicadores_anterior"][k]
    elif secao == "dias":
        for d, st in cen["status_por_dia"].items():
            e[f"dia.{d}"] = sum(st.values())
            for c in COD_STATUS:
                e[f"dia.{d}.{c}"] = st.get(c, 0)
    elif secao == "motivos":
        for m in cen["motivos"]:
            e[f"mot.{m['motivo_id']}.qtd"] = m["qtd"]
            e[f"mot.{m['motivo_id']}.pct"] = m["pct"]
    elif secao == "fiscais":
        for f in cen["aderencia_fiscal"]:
            e[f"fis.{f['fiscal']}.aderencia"] = f["aderencia"]
            e[f"fis.{f['fiscal']}.programadas"] = f["programadas"]
    elif secao == "linhas":  # executadas = executada + parcial; programadas = todos os status do dia
        for d, st in cen["status_por_dia"].items():
            e[f"lin.{d}.programadas"] = sum(st.values())
            e[f"lin.{d}.executadas"] = st.get("executada", 0) + st.get("parcial", 0)
    elif secao == "obras":
        for o in cen["obras"]:
            for c in ("programadas", "executadas", "dias", "dias_restantes", "conclusao"):
                e[f"ob.{o['obra']}.{c}"] = o[c]
            for c in ("municipio", "ultima_data"):
                e[f"ob.{o['obra']}.{c}"] = o[c]
    elif secao == "ranking":
        rk = cen["ranking"]
        for f in rk["fiscais"]:
            for c in ("pos", "aderencia", "programadas", "executadas"):
                e[f"rk.fis.{f['fiscal']}.{c}"] = f[c]
        for q in rk["equipes"]:
            for c in ("pos", "aderencia", "programadas", "executadas"):
                e[f"rk.eq.{q['equipe']}|{q['fiscal']}.{c}"] = q[c]
        if rk["sem_fiscal"]:
            e["rk.sem.aderencia"] = rk["sem_fiscal"]["aderencia"]
            e["rk.sem.programadas"] = rk["sem_fiscal"]["programadas"]
    return e


def estado_esperado(cen):
    return "vazio" if cen["indicadores"]["programadas"] == 0 and not cen["fora_programacao"] else "ok"


def conferir_secao(cen, secao, p):
    """-> (status, [diferenças]); status em OK | FALHOU | NAO IMPLEMENTADO."""
    if secao == "estado":
        dif = []
        if p.pronto != "1":
            dif.append("body data-pronto != '1' (obtido " + fmt(p.pronto) + ")")
        esp = estado_esperado(cen)
        if p.estado != esp:
            dif.append(f"data-estado: esperado {esp!r}, obtido {p.estado!r}")
        return ("FALHOU" if dif else "OK"), dif

    if secao in ("pendentes", "fora"):
        ref = "pend" if secao == "pendentes" else "fora"
        esp = cen["pendentes" if secao == "pendentes" else "fora_programacao"]
        obt = p.linhas[ref]
        if not obt and CONTAINER[secao] not in p.conteudo:
            return "NAO IMPLEMENTADO", [f"container #{CONTAINER[secao]} vazio e sem <tr data-ref='{ref}'>"]
        if obt == esp:
            return "OK", []
        dif = [f"{len(esp)} esperadas, {len(obt)} obtidas"]
        for i in range(max(len(esp), len(obt))):
            a = esp[i] if i < len(esp) else None
            b = obt[i] if i < len(obt) else None
            if a != b:
                dif.append(f"posição {i}: esperado {a!r}, obtido {b!r}")
        return "FALHOU", dif

    esp = esperado(cen, secao)
    pref = PREFIXO[secao]
    presentes = {r: v for r, v in p.refs.items() if r.startswith(pref)}
    if not presentes and CONTAINER[secao] not in p.conteudo:
        return "NAO IMPLEMENTADO", [f"sem data-ref '{pref}*' e container #{CONTAINER[secao]} vazio"]
    dif = []
    zero_ok = secao in ("dias", "linhas")   # segmento/ponto sem programação ausente = 0 (seção mostra "Sem dados no filtro")
    for r, v in esp.items():
        if r not in presentes:
            if zero_ok and v == 0:
                continue
            dif.append(f"ausente: {r} (esperado {fmt(v)})")
        elif not comparar(r, v, presentes[r]):
            dif.append(f"{r}: esperado {fmt(v)}, obtido {presentes[r]!r}")
    for r in presentes:
        if r not in esp:
            dif.append(f"inesperado: {r}={presentes[r]!r}")
    if secao == "obras":   # ordem das linhas: última programação desc, obra asc
        esp_ordem = [o["obra"] for o in cen["obras"]]
        if p.linhas["obra"] != esp_ordem:
            dif.append(f"ordem das obras: {len(esp_ordem)} esperadas, {len(p.linhas['obra'])} obtidas (ou fora de ordem)")
    return ("FALHOU" if dif else "OK"), dif


# --------------------------------------------------------------- execução
def url_de(hash_="", query=""):
    return PAGINA.as_uri() + query + hash_


def dump(url):
    return navegador.dump_dom(url, espera_ms=6000)


def tarefa_cenario(cen):
    return cen["nome"], ler(dump(url_de(cen["hash"])))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--secoes", default=",".join(SECOES), help="lista separada por vírgula: " + ",".join(SECOES))
    ap.add_argument("--cenario", help="nome de um cenário (padrão: todos)")
    ap.add_argument("--tolerar-pendentes", action="store_true",
                    help="seções ainda não implementadas não derrubam o código de saída (continuam marcadas)")
    a = ap.parse_args()
    secoes = [s.strip() for s in a.secoes.split(",") if s.strip()]
    ruim = [s for s in secoes if s not in SECOES]
    if ruim:
        ap.error("seção desconhecida: " + ",".join(ruim))

    g = json.loads(GABARITO.read_text(encoding="utf-8"))
    cens = [c for c in g["cenarios"] if not a.cenario or c["nome"] == a.cenario]
    if not cens:
        ap.error("cenário não encontrado: " + str(a.cenario))

    with ThreadPoolExecutor(4) as ex:
        paginas = dict(ex.map(tarefa_cenario, cens))

    linhas, falhas, pend = [], 0, 0
    for cen in cens:
        for s in secoes:
            st, dif = conferir_secao(cen, s, paginas[cen["nome"]])
            linhas.append((st, f"{cen['nome']} / {s}", dif))

    if "estado" in secoes and not a.cenario:
        base = g["cenarios"][0]["hash"]
        # (query, estado esperado, pronto, {data-ref: valor esperado}, sinc oculta?, protótipo oculto?)
        sims = [("carregando", "carregando", False, {}, None, None), ("erro", "erro", True, {}, None, None),
                ("vazio", "vazio", True, {}, None, None),
                ("alerta", "ok", True, {"sinc.erros": "3", "sinc.status": "ok_com_erros"}, False, None),
                ("atrasada", "ok", True, {"sinc.atrasada": "1"}, False, None),
                (None, "ok", True, {}, True, False)]   # sem simular: faixa oculta, selo do protótipo visível
        with ThreadPoolExecutor(3) as ex:
            res = list(ex.map(lambda x: ler(dump(url_de(base, f"?simular={x[0]}" if x[0] else ""))), sims))
        for (q, esp, pronto, refs, sinc_h, proto_h), p in zip(sims, res):
            dif = []
            if p.estado != esp:
                dif.append(f"data-estado: esperado {esp!r}, obtido {p.estado!r}")
            if pronto and p.pronto != "1":
                dif.append("body data-pronto != '1'")
            if not pronto and p.pronto == "1":
                dif.append("carregando não deveria ter data-pronto='1'")
            for r, v in refs.items():
                if p.refs.get(r) != v:
                    dif.append(f"{r}: esperado {v!r}, obtido {p.refs.get(r)!r}")
            if sinc_h is not None and p.sinc_hidden is not sinc_h:
                dif.append(f"#sec-sincronizacao hidden: esperado {sinc_h}, obtido {p.sinc_hidden}")
            if proto_h is not None and p.proto_hidden is not proto_h:
                dif.append(f".prototipo hidden: esperado {proto_h}, obtido {p.proto_hidden}")
            linhas.append(("FALHOU" if dif else "OK", f"?simular={q or '(nenhum)'} / estado", dif))

    for st, nome, dif in linhas:
        print(f"{st:<17} {nome}")
        for d in dif[:5]:
            print(f"                    - {d}")
        if len(dif) > 5:
            print(f"                    ... +{len(dif) - 5} diferenças")
        if st == "FALHOU":
            falhas += 1
        elif st == "NAO IMPLEMENTADO":
            pend += 1

    ok = sum(1 for l in linhas if l[0] == "OK")
    print(f"\n{ok} OK, {falhas} FALHOU, {pend} NAO IMPLEMENTADO (de {len(linhas)} conferências)")
    if falhas or (pend and not a.tolerar_pendentes):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
