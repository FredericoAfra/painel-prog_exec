"""Confere as interações da página em navegador headless (DevTools Protocol): cliques reais nos
filtros, chips x, Limpar filtros, Voltar/Avançar, ?simular=... e console sem erro.

Os <select> nativos não abrem popup em headless: o valor é definido e o evento 'change' disparado
(é o que o navegador faz ao escolher a opção). Botões e chips recebem clique real de mouse.

Uso: python scripts/conferir_interacao.py        (código 1 se algo falhar)
"""

import json
import sys
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import navegador  # noqa: E402
import conferir_tela as ct  # noqa: E402

PAGINA = (RAIZ / "web" / "execucao.html").as_uri()
GAB = {c["nome"]: c for c in json.loads(ct.GABARITO.read_text(encoding="utf-8"))["cenarios"]}

resultados = []


def registrar(nome, ok, detalhe=""):
    resultados.append((nome, ok, detalhe))
    print(("OK      " if ok else "FALHOU  ") + nome + ("" if ok else "  -> " + detalhe))


def checar(nome, cond, detalhe=""):
    registrar(nome, bool(cond), detalhe)
    return bool(cond)


def caso(nome):
    """Decorador: roda a função; exceção vira FALHOU."""
    def dec(f):
        def run(*a):
            try:
                f(*a)
            except Exception as e:  # noqa: BLE001
                registrar(nome, False, f"{type(e).__name__}: {e}" + "\n" + traceback.format_exc(limit=3))
        return run
    return dec


def estado(s):
    return s.js("(function(){var m=document.getElementById('conteudo');return {hash:location.hash,"
                "estado:m&&m.dataset.estado,pronto:document.body.dataset.pronto||null,"
                "chips:[].map.call(document.querySelectorAll('.chip'),function(c){return c.firstChild.textContent.trim()}),"
                "sel:{fis:q('fis'),eq:q('eq'),st:q('st'),mot:q('mot')},"
                "pressionado:[].map.call(document.querySelectorAll('[data-periodo][aria-pressed=true]'),function(b){return b.dataset.periodo}),"
                "periodo:(document.querySelector('[data-ref=periodo]')||{}).textContent};"
                "function q(k){var e=document.querySelector('[data-filtro='+k+']');return e?e.value:null}})()")


def abrir(s, hash_="", query=""):
    s.abrir(PAGINA + query + hash_)
    s.esperar("document.body.dataset.pronto==='1'", 15, "data-pronto=1")


def aguardar_hash(s, esperado):
    s.esperar("location.hash===%s" % json.dumps(esperado), 8, "hash " + esperado)
    s.drenar(0.3)


def aguardar_estado(s, cond_js, o_que):
    s.esperar(cond_js, 8, o_que)
    s.drenar(0.2)


@caso("periodo: botões Hoje/Ontem/Mês/Semana/Personalizado (cliques reais)")
def t_periodo(s):
    abrir(s)
    e = estado(s)
    checar("periodo: abre em Semana (aria-pressed)", e["pressionado"] == ["semana"], str(e["pressionado"]))
    for cod in ("hoje", "ontem", "mes", "semana"):
        s.clicar(f'[data-periodo="{cod}"]')
        aguardar_hash(s, f"#p={cod}")
        e = estado(s)
        checar(f"periodo: clique {cod} -> hash, botão pressionado, rótulo",
               e["hash"] == f"#p={cod}" and e["pressionado"] == [cod] and bool(e["periodo"]),
               json.dumps(e, ensure_ascii=False))
    s.clicar('[data-periodo="pers"]')
    s.esperar("location.hash.indexOf('p=pers')>=0", 8, "p=pers")
    s.drenar(0.3)
    e = estado(s)
    ok_campos = s.js("!!document.querySelector('[data-data=ini]')&&!!document.querySelector('[data-data=fim]')")
    checar("periodo: Personalizado -> hash com ini/fim e campos de data",
           "ini=" in e["hash"] and "fim=" in e["hash"] and ok_campos, e["hash"])
    # datas pelo campo de data
    s.digitar_data("[data-data=ini]", "2026-11-16")
    s.digitar_data("[data-data=fim]", "2026-12-09")
    aguardar_hash(s, GAB["pers-tudo"]["hash"])
    e = estado(s)
    checar("periodo: datas digitadas -> hash do cenário pers-tudo", e["hash"] == GAB["pers-tudo"]["hash"], e["hash"])
    # ini > fim (entrada inválida): não pode quebrar a página
    s.digitar_data("[data-data=ini]", "2026-12-09")
    s.digitar_data("[data-data=fim]", "2026-11-16")
    s.drenar(0.5)
    e = estado(s)
    checar("periodo: ini > fim não deixa a página sem estado", e["estado"] in ("ok", "vazio", "erro") and e["pronto"] == "1",
           json.dumps(e, ensure_ascii=False))
    info.append(("ini>fim (De 09/12 Até 16/11)", e["hash"], e["estado"], e["periodo"]))


info = []


@caso("filtros: selects fiscal/equipe/status/motivo")
def t_selects(s):
    abrir(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    s.escolher("[data-filtro=fis]", "F2")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F2")
    s.escolher("[data-filtro=mot]", "1")
    aguardar_hash(s, GAB["f2-chuva"]["hash"])
    e = estado(s)
    checar("filtros: fiscal F2 + motivo 1 -> hash == gabarito f2-chuva", e["hash"] == GAB["f2-chuva"]["hash"], e["hash"])
    checar("filtros: selects refletem o estado", e["sel"]["fis"] == "F2" and e["sel"]["mot"] == "1", str(e["sel"]))
    checar("filtros: 2 chips (Fiscal, Motivo)", len(e["chips"]) == 2 and e["chips"][0].startswith("Fiscal:")
           and e["chips"][1].startswith("Motivo:"), str(e["chips"]))
    # equipe e status
    s.escolher("[data-filtro=mot]", "")
    s.escolher("[data-filtro=fis]", "")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    s.escolher("[data-filtro=eq]", "EQ 05")
    aguardar_hash(s, GAB["eq05"]["hash"])
    e = estado(s)
    checar("filtros: equipe EQ 05 -> hash == gabarito eq05, chip Equipe", e["hash"] == GAB["eq05"]["hash"]
           and e["chips"] == ["Equipe: EQ 05"], f'{e["hash"]} {e["chips"]}')
    s.escolher("[data-filtro=eq]", "")
    s.escolher("[data-filtro=st]", "nao_executada")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&st=nao_executada")
    e = estado(s)
    checar("filtros: status Não executada -> chip com rótulo exato", e["chips"] == ["Status: Não executada"], str(e["chips"]))
    opts = s.js("Array.from(document.querySelectorAll('[data-filtro=st] option')).map(function(o){return o.textContent})")
    checar("filtros: Status tem 4 opções (sem 'Sem retorno', D20)", opts == ["Todos", "Executada", "Parcial", "Não executada", "Aguardando"], str(opts))
    # D20: motivo 'Sem justificativa'
    s.escolher("[data-filtro=st]", "")
    s.escolher("[data-filtro=mot]", "sj")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&mot=sj")
    e = estado(s)
    checar("filtros: motivo Sem justificativa -> chip", e["chips"] == ["Motivo: Sem justificativa"], str(e["chips"]))
    s.escolher("[data-filtro=mot]", "")
    # D20: a lista de equipes é só a do fiscal escolhido; trocar o fiscal tira a equipe que não for dele
    s.escolher("[data-filtro=fis]", "F1")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F1")
    eqs = s.js("Array.from(document.querySelectorAll('[data-filtro=eq] option')).map(function(o){return o.value}).filter(Boolean)")
    checar("filtros: com Fiscal 1, só as equipes dele (EQ 01 sim, EQ 24 não)", "EQ 01" in eqs and "EQ 24" not in eqs and len(eqs) < 24, str(eqs))
    s.escolher("[data-filtro=eq]", "EQ 01")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F1&eq=EQ%2001")
    s.escolher("[data-filtro=fis]", "F2")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F2")
    e = estado(s)
    checar("filtros: trocar para Fiscal 2 limpa a equipe EQ 01 (não é dele)", e["sel"]["eq"] == "" and e["sel"]["fis"] == "F2", json.dumps(e["sel"]))
    s.escolher("[data-filtro=fis]", "")
    # combinação do cenário 'vazio' (ainda possível pelo endereço, não mais pelos filtros)
    abrir(s, GAB["vazio"]["hash"])
    aguardar_estado(s, "document.getElementById('conteudo').dataset.estado==='vazio'", "estado vazio")
    e = estado(s)
    checar("filtros: F1 + EQ 24 -> hash == gabarito vazio e data-estado=vazio", e["hash"] == GAB["vazio"]["hash"]
           and e["estado"] == "vazio", json.dumps(e, ensure_ascii=False))
    tem = s.js("!!document.querySelector('#aviso-estado .btn-filtro')")
    checar("estado vazio: botão 'Limpar filtros' no aviso", tem)
    s.clicar("#aviso-estado .btn-filtro")
    aguardar_hash(s, "#p=semana")
    aguardar_estado(s, "document.getElementById('conteudo').dataset.estado==='ok'", "estado ok")
    e = estado(s)
    checar("estado vazio: clicar Limpar volta a 'ok' sem chips", e["estado"] == "ok" and e["chips"] == []
           and e["sel"]["fis"] == "" and e["sel"]["eq"] == "", json.dumps(e, ensure_ascii=False))


@caso("chips x e Limpar filtros")
def t_chips(s):
    h = "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F2&eq=EQ%2005&st=nao_executada&mot=1"
    abrir(s, h)
    e = estado(s)
    checar("chips: 4 chips a partir do hash", len(e["chips"]) == 4, str(e["chips"]))
    s.clicar('[data-remover="eq"]')
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F2&st=nao_executada&mot=1")
    e = estado(s)
    checar("chips: x remove só a equipe (3 chips, select Equipe vazio)", len(e["chips"]) == 3 and e["sel"]["eq"] == "",
           json.dumps(e, ensure_ascii=False))
    for k in ("fis", "st", "mot"):
        s.clicar(f'[data-remover="{k}"]')
        s.drenar(0.4)
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    e = estado(s)
    checar("chips: remover todos -> sem chips e hash só do período", e["chips"] == [], str(e["chips"]))
    abrir(s, h)
    s.clicar("[data-limpar]")
    aguardar_hash(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    e = estado(s)
    checar("Limpar filtros: zera os 4 filtros e mantém o período personalizado",
           e["chips"] == [] and all(v == "" for v in e["sel"].values()) and e["pressionado"] == ["pers"],
           json.dumps(e, ensure_ascii=False))


@caso("Voltar/Avançar")
def t_historico(s):
    abrir(s, "#p=semana")
    s.clicar('[data-periodo="mes"]')
    aguardar_hash(s, "#p=mes")
    s.escolher("[data-filtro=fis]", "F3")
    aguardar_hash(s, "#p=mes&fis=F3")
    s.escolher("[data-filtro=st]", "executada")
    aguardar_hash(s, "#p=mes&fis=F3&st=executada")
    s.voltar()
    aguardar_hash(s, "#p=mes&fis=F3")
    s.drenar(0.4)
    e = estado(s)
    checar("Voltar 1: restaura filtros (select Status vazio, 1 chip, hash anterior)",
           e["sel"]["st"] == "" and e["sel"]["fis"] == "F3" and len(e["chips"]) == 1, json.dumps(e, ensure_ascii=False))
    s.voltar()
    aguardar_hash(s, "#p=mes")
    s.drenar(0.4)
    e = estado(s)
    checar("Voltar 2: sem filtros, período Mês", e["chips"] == [] and e["pressionado"] == ["mes"],
           json.dumps(e, ensure_ascii=False))
    s.avancar()
    aguardar_hash(s, "#p=mes&fis=F3")
    s.avancar()
    aguardar_hash(s, "#p=mes&fis=F3&st=executada")
    s.drenar(0.4)
    e = estado(s)
    checar("Avançar x2: estado final restaurado (2 chips, selects)",
           len(e["chips"]) == 2 and e["sel"]["fis"] == "F3" and e["sel"]["st"] == "executada",
           json.dumps(e, ensure_ascii=False))
    # hash editado à mão (hashchange direto), inclusive valor inválido
    s.js("location.hash='#p=hoje&fis=F99'")
    s.drenar(0.6)
    e = estado(s)
    aviso = s.js("(document.querySelector('.filtros-aviso')||{}).textContent||null")
    checar("hash com fiscal inválido: página segue 'ok'/'vazio' e avisa o filtro ignorado",
           e["estado"] in ("ok", "vazio") and bool(aviso) and e["sel"]["fis"] == "", f'{e["estado"]} {aviso}')


@caso("?simular=")
def t_simular(s):
    s.abrir(PAGINA + "?simular=carregando#p=semana")
    s.drenar(1.0)
    e = estado(s)
    txt = s.js("(document.getElementById('aviso-estado')||{}).textContent||null")
    checar("simular=carregando: data-estado=carregando, aviso, sem data-pronto",
           e["estado"] == "carregando" and e["pronto"] is None and bool(txt), f'{e["estado"]} {e["pronto"]} {txt}')
    s.js("location.hash='#p=mes'")
    s.drenar(0.5)
    e = estado(s)
    checar("simular=carregando: mudar o hash não destrava nem quebra", e["estado"] == "carregando", e["estado"])

    s.abrir(PAGINA + "?simular=erro#p=semana")
    s.esperar("document.getElementById('conteudo').dataset.estado==='erro'", 10, "estado erro")
    txt = s.js("(document.getElementById('aviso-estado')||{}).textContent||null")
    e = estado(s)
    checar("simular=erro: data-estado=erro, mensagem e botão 'Tentar de novo'",
           e["estado"] == "erro" and e["pronto"] == "1" and "Tentar de novo" in (txt or ""), f"{e['estado']} {txt}")
    s.clicar("#btn-retentar")
    s.drenar(0.6)
    e = estado(s)
    checar("simular=erro: 'Tentar de novo' refaz a tentativa e continua em erro (simulação persiste)",
           e["estado"] == "erro", e["estado"])

    s.abrir(PAGINA + "?simular=vazio#p=semana")
    s.esperar("document.getElementById('conteudo').dataset.estado==='vazio'", 10, "estado vazio")
    tem = s.js("!!document.querySelector('#aviso-estado .btn-filtro')")
    checar("simular=vazio: data-estado=vazio e botão 'Limpar filtros'", tem)


FOCO_ATUAL = ("(function(){var a=document.activeElement;if(!a||a===document.body)return null;"
              "return {tag:a.tagName.toLowerCase(),acao:a.getAttribute('data-acao'),valor:a.getAttribute('data-acao-valor'),"
              "filtro:a.getAttribute('data-filtro'),id:a.getAttribute('data-id'),pressed:a.getAttribute('aria-pressed')};})()")


def alterna_por_teclado(s, rotulo, seletor, chave, hash_ligado):
    """Foca o controle, Enter/Espaço ativam; o foco volta ao equivalente; o 2º Espaço desfaz."""
    h0 = s.js("location.hash")
    checar(f"{rotulo}: foco inicial", s.foco(seletor))
    s.tecla("Enter")
    s.esperar("location.hash!==%s" % json.dumps(h0), 8, "hash mudou (Enter)")
    s.drenar(0.3)
    h1 = s.js("location.hash")
    f = s.js(FOCO_ATUAL)
    checar(f"{rotulo}: Enter ativa o filtro e o foco volta à mesma barra",
           (chave + "=") in h1 and f is not None and f["acao"] == chave and f["pressed"] == "true", f"{h1} {f}")
    s.tecla(" ")
    s.esperar("location.hash===%s" % json.dumps(h0), 8, "hash voltou (Espaço)")
    s.drenar(0.3)
    f = s.js(FOCO_ATUAL)
    checar(f"{rotulo}: 2º tecla (Espaço) desfaz o filtro e o foco continua na barra",
           f is not None and f["acao"] == chave and f["pressed"] == "false", f"{s.js('location.hash')} {f}")
    s.tecla(" ")
    s.esperar("location.hash!==%s" % json.dumps(h0), 8, "hash mudou (Espaço)")
    s.drenar(0.3)
    f = s.js(FOCO_ATUAL)
    checar(f"{rotulo}: Espaço também ativa e mantém o foco", f is not None and f["acao"] == chave and f["pressed"] == "true",
           str(f))
    s.tecla("Enter")
    s.esperar("location.hash===%s" % json.dumps(h0), 8, "hash voltou (Enter)")
    s.drenar(0.3)


@caso("teclado: foco central depois de re-render")
def t_teclado(s):
    base = "#p=pers&ini=2026-11-16&fim=2026-12-09"
    abrir(s, base)
    # barra de motivo
    mot = s.js("(function(){var g=document.querySelector('#sec-motivos g[data-acao=mot]');return g?g.getAttribute('data-acao-valor'):null})()")
    checar("teclado: há barras de motivo focáveis", mot is not None)
    alterna_por_teclado(s, "motivo", f'#sec-motivos g[data-acao="mot"][data-acao-valor="{mot}"]', "mot", None)
    # barra de fiscal
    fis = s.js("(function(){var g=document.querySelector('#sec-aderencia-fiscal g[data-acao=fis]');return g?g.getAttribute('data-acao-valor'):null})()")
    alterna_por_teclado(s, "fiscal", f'#sec-aderencia-fiscal g[data-acao="fis"][data-acao-valor="{fis}"]', "fis", None)
    # select de filtro: alterar pelo teclado (ArrowDown) mantém o foco no select
    checar("teclado: foco no select Fiscal", s.foco("[data-filtro=fis]"))
    s.tecla("ArrowDown")
    try:
        s.esperar("location.hash.indexOf('fis=')>=0", 4, "select mudou por ArrowDown")
    except TimeoutError:
        s.escolher("[data-filtro=fis]", "F2")  # fallback: change sintético
        s.esperar("location.hash.indexOf('fis=')>=0", 8, "select mudou")
    s.drenar(0.3)
    f = s.js(FOCO_ATUAL)
    checar("teclado: alterar o select de filtro mantém o foco nele", f is not None and f["filtro"] == "fis" and f["tag"] == "select", str(f))
    s.escolher("[data-filtro=fis]", "")
    s.drenar(0.3)
    f = s.js(FOCO_ATUAL)
    checar("teclado: limpar o select mantém o foco nele", f is not None and f["filtro"] == "fis", str(f))
    # botão de período
    checar("teclado: foco no botão Mês", s.foco('[data-periodo="mes"]'))
    s.tecla("Enter")
    aguardar_hash(s, "#p=mes")
    s.js("1")
    f = s.js("(document.activeElement||{}).getAttribute&&document.activeElement.getAttribute('data-periodo')")
    checar("teclado: botão de período mantém o foco após re-render", f == "mes", str(f))


@caso("teclado: linha da lista abre o detalhe e Esc devolve o foco")
def t_linha(s):
    abrir(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    id_ = s.js("(function(){var t=document.querySelector('#sec-pendentes tbody tr[data-id]');return t?t.getAttribute('data-id'):null})()")
    checar("linha: há linhas em Pendentes com tabindex=0 e data-ref",
           s.js("(function(){var t=document.querySelector('#sec-pendentes tbody tr[data-id]');return !!t&&t.tabIndex===0&&t.getAttribute('data-ref')==='pend'})()"))
    sel = f'#sec-pendentes tbody tr[data-id="{id_}"]'
    checar("linha: foco na linha", s.foco(sel))
    s.tecla("Enter")
    s.esperar("location.hash.indexOf('det=')>=0", 8, "det no hash")
    s.drenar(0.4)
    dentro = s.js("!!(document.activeElement&&document.activeElement.closest&&document.activeElement.closest('[role=dialog],dialog,#sec-detalhe'))")
    checar("linha: Enter abre o detalhe (foco dentro dele)", dentro, str(s.js("document.activeElement&&document.activeElement.outerHTML.slice(0,80)")))
    s.tecla("Escape")
    s.esperar("location.hash.indexOf('det=')<0", 8, "det removido")
    s.drenar(0.4)
    f = s.js(FOCO_ATUAL)
    checar("linha: Esc fecha o detalhe e devolve o foco à mesma linha", f is not None and f["id"] == id_, str(f))
    # Enter repetido na linha (abrir/fechar de novo)
    s.tecla("Enter")
    s.esperar("location.hash.indexOf('det=')>=0", 8, "det de novo")
    s.tecla("Escape")
    s.esperar("location.hash.indexOf('det=')<0", 8, "det fechado de novo")
    s.drenar(0.4)
    f = s.js(FOCO_ATUAL)
    checar("linha: repetir Enter/Esc continua devolvendo o foco", f is not None and f["id"] == id_, str(f))


@caso("T16: sem observers acumulando após trocas de hash")
def t_observers(s):
    s.abrir("about:blank")  # documento novo: o hook abaixo vale na próxima navegação real
    # conta MutationObserver criados a partir de agora (injeta antes de qualquer script da página)
    s.cmd("Page.addScriptToEvaluateOnNewDocument", source="window.__mo=0;(function(){var O=window.MutationObserver;"
          "window.MutationObserver=function(cb){window.__mo++;return new O(cb)};window.MutationObserver.prototype=O.prototype;})();")
    abrir(s, "#p=semana")
    base = s.js("window.__mo")
    for h in ("#p=mes", "#p=hoje", "#p=ontem", "#p=semana", "#p=mes", "#p=pers&ini=2026-11-16&fim=2026-12-09", "#p=semana"):
        s.js("location.hash=%s" % json.dumps(h))
        s.drenar(0.5)
    depois = s.js("window.__mo")
    checar("observers: 7 trocas de hash não criam MutationObserver (antes %s, depois %s)" % (base, depois),
           base is not None and depois is not None and depois == base, f"{base} -> {depois}")
    abrir(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    id_ = s.js("(function(){var t=document.querySelector('#sec-pendentes tbody tr[data-id]');return t?t.getAttribute('data-id'):null})()")
    # clique real na linha abre o detalhe; Esc fecha
    s.clicar(f'#sec-pendentes tbody tr[data-id="{id_}"] td:nth-child(2)')
    s.esperar("location.hash.indexOf('det=')>=0", 8, "det por clique")
    s.tecla("Escape")
    s.esperar("location.hash.indexOf('det=')<0", 8, "det fechado")
    s.drenar(0.3)
    # após ordenar (a tabela é redesenhada) as linhas seguem focáveis e com Enter funcionando
    s.clicar("#sec-pendentes .tabela-ordenar[data-chave=equipe]")
    s.drenar(0.3)
    ok = s.js("(function(){var t=document.querySelector('#sec-pendentes tbody tr[data-id]');return !!t&&t.tabIndex===0&&t.getAttribute('data-ref')==='pend'})()")
    checar("observers: depois de ordenar, linhas seguem com tabindex=0 e data-ref", ok)
    id2 = s.js("document.querySelector('#sec-pendentes tbody tr[data-id]').getAttribute('data-id')")
    s.foco(f'#sec-pendentes tbody tr[data-id="{id2}"]')
    s.tecla("Enter")
    s.esperar("location.hash.indexOf('det=')>=0", 8, "det por Enter após ordenar")
    s.drenar(0.3)
    abriu = s.js("location.hash.indexOf('det=%s')>=0" % id2) and s.js(
        "!!(document.activeElement&&document.activeElement.closest&&document.activeElement.closest('[role=dialog],dialog,#sec-detalhe'))")
    checar("observers: Enter após ordenar abre o detalhe (det=id no hash, foco nele)", abriu)
    s.tecla("Escape")
    s.esperar("location.hash.indexOf('det=')<0", 8, "det fechado")
    s.drenar(0.3)
    checar("observers: Esc remove det= do hash", s.js("location.hash.indexOf('det=')<0"))


@caso("telas: menu lateral (Execução | Obras | Ranking)")
def t_telas(s):
    visivel = "function(q){var e=document.querySelector(q);return !!e&&!e.hidden&&e.offsetParent!==null}"
    abrir(s, "")
    e = s.js("(function(){var v=%s;return {vista:document.body.dataset.tela,atual:(document.querySelector('.menu-item[aria-current=page]')||{}).textContent,"
             "exec:v('#sec-indicadores'),obras:v('#sec-obras'),rank:v('#sec-ranking'),h1:document.querySelector('h1').textContent}})()" % visivel)
    checar("telas: abre em Execução (menu atual, indicadores visíveis, obras e ranking ocultos)",
           e["vista"] == "execucao" and e["atual"] == "Execução" and e["exec"] and not e["obras"] and not e["rank"], str(e))
    s.clicar('.menu-item[data-vista-link="obras"]')
    aguardar_estado(s, "document.body.dataset.tela==='obras'", "tela obras")
    e = s.js("(function(){var v=%s;return {hash:location.hash,exec:v('#sec-indicadores'),obras:v('#sec-obras'),linhas:document.querySelectorAll('#sec-obras tbody tr[data-ref=obra]').length,"
             "h1:document.querySelector('h1').textContent,atual:(document.querySelector('.menu-item[aria-current=page]')||{}).textContent}})()" % visivel)
    checar("telas: clicar Obras -> hash v=obras, tabela de obras visível, principal oculta, título e menu atualizados",
           "v=obras" in e["hash"] and e["obras"] and not e["exec"] and e["linhas"] > 0 and e["h1"] == "Obras da Programação" and e["atual"] == "Obras", str(e))
    s.voltar()
    aguardar_estado(s, "document.body.dataset.tela==='execucao'", "voltar à principal")
    checar("telas: Voltar do navegador retorna à Execução", s.js("document.body.dataset.tela") == "execucao")

    abrir(s, "#p=semana&fis=F2")
    s.clicar('.menu-item[data-vista-link="ranking"]')
    aguardar_estado(s, "document.body.dataset.tela==='ranking'", "tela ranking")
    e = s.js("(function(){return {hash:location.hash,fiscais:document.querySelectorAll('#sec-ranking .rk-painel:first-child .rk-linha').length,chips:document.querySelectorAll('.chip').length}})()")
    checar("telas: trocar de tela mantém os filtros (fis=F2 no hash, 1 chip, ranking só com o Fiscal 2)",
           "fis=F2" in e["hash"] and "v=ranking" in e["hash"] and e["chips"] == 1 and e["fiscais"] == 1, str(e))

    abrir(s, "#v=ranking")
    s.clicar('#sec-ranking .rk-linha[data-acao="fis"][data-acao-valor="F1"]')
    aguardar_estado(s, "location.hash.indexOf('fis=F1')>=0", "filtro F1 pelo ranking")
    e = s.js("(function(){var b=document.querySelector('#sec-ranking .rk-linha[data-acao-valor=F1]');return {hash:location.hash,pressed:b&&b.getAttribute('aria-pressed'),vista:document.body.dataset.tela}})()")
    checar("telas: clicar um fiscal no ranking filtra (fis=F1), continua no ranking e marca a linha",
           "v=ranking" in e["hash"] and e["pressed"] == "true" and e["vista"] == "ranking", str(e))
    s.clicar('#sec-ranking .rk-linha[data-acao="fis"][data-acao-valor="F1"]')
    aguardar_estado(s, "location.hash.indexOf('fis=F1')<0", "filtro F1 desfeito")
    checar("telas: segundo clique desfaz o filtro", s.js("location.hash.indexOf('fis=')<0 && location.hash.indexOf('v=ranking')>=0"))

    abrir(s, "#v=xyz")
    checar("telas: v inválido cai na Execução", s.js("document.body.dataset.tela") == "execucao")


@caso("menu: retrair/expandir e lembrar a escolha")
def t_menu(s):
    abrir(s, "")
    s.js("try{localStorage.removeItem('painel.menu')}catch(e){}")
    abrir(s, "")
    med = "(function(){var m=document.querySelector('.menu-lateral');return {largura:Math.round(m.getBoundingClientRect().width),attr:document.documentElement.getAttribute('data-menu'),exp:document.getElementById('btn-menu').getAttribute('aria-expanded'),rot:document.getElementById('btn-menu').getAttribute('aria-label'),visivel:(function(){var r=document.querySelector('.menu-item .menu-rotulo').getBoundingClientRect();return r.width>5})()}})()"
    e = s.js(med)
    checar("menu: abre expandido (rótulos visíveis, aria-expanded=true)", e["attr"] is None and e["exp"] == "true" and e["visivel"] and e["largura"] > 150, str(e))
    s.clicar("#btn-menu")
    s.esperar("document.documentElement.getAttribute('data-menu')==='recolhido'", 5, "recolhido")
    s.drenar(0.5)
    e = s.js(med)
    checar("menu: clicar retrai (só ícones, faixa estreita, aria-expanded=false, rótulo do botão 'Expandir menu')",
           e["exp"] == "false" and not e["visivel"] and e["largura"] < 100 and e["rot"] == "Expandir menu", str(e))
    abrir(s, "#v=obras")
    e = s.js(med)
    checar("menu: a escolha é lembrada ao recarregar e vale em todas as telas", e["attr"] == "recolhido" and e["exp"] == "false", str(e))
    s.clicar("#btn-menu")
    s.esperar("document.documentElement.getAttribute('data-menu')===null", 5, "expandido")
    s.drenar(0.5)
    e = s.js(med)
    checar("menu: clicar de novo expande", e["exp"] == "true" and e["visivel"] and e["largura"] > 150, str(e))
    s.js("try{localStorage.removeItem('painel.menu')}catch(e){}")


@caso("menu: ilha desliza até o item atual; menu vai do topo; sem logo")
def t_ilha(s):
    abrir(s, "")
    geo = ("(function(){var i=document.getElementById('menu-ilha').getBoundingClientRect(),a=document.querySelector('.menu-item[aria-current=page]').getBoundingClientRect(),"
           "n=document.querySelector('.menu-lateral').getBoundingClientRect();return {it:Math.round(i.top),ih:Math.round(i.height),at:Math.round(a.top),ah:Math.round(a.height),navTop:Math.round(n.top),"
           "navH:Math.round(n.height),doc:document.documentElement.scrollHeight,imgs:document.querySelectorAll('img').length,ativa:document.querySelector('.menu-lateral').hasAttribute('data-ilha')}})()")
    e = s.js(geo)
    checar("ilha: começa sobre o item Execução (sem deslizar da origem)", e["ativa"] and abs(e["it"] - e["at"]) <= 1 and abs(e["ih"] - e["ah"]) <= 1, str(e))
    checar("menu: começa no topo da página e vai até o rodapé; sem imagem (logo removida)",
           e["navTop"] == 0 and e["navH"] >= e["doc"] - 1 and e["imgs"] == 0, str(e))
    s.js("document.querySelector('.menu-item[data-vista-link=ranking]').click()")
    s.drenar(0.08)
    meio = s.js("(function(){var i=document.getElementById('menu-ilha').getBoundingClientRect();return Math.round(i.height)})()")
    s.drenar(0.9)
    e = s.js(geo)
    checar("ilha: no meio do caminho ela estica (mais alta que um item)", meio > e["ah"], f"altura no meio={meio}, item={e['ah']}")
    checar("ilha: termina exatamente sobre o item Ranking", abs(e["it"] - e["at"]) <= 1 and abs(e["ih"] - e["ah"]) <= 1, str(e))
    abrir(s, "#v=ranking")
    e = s.js(geo)
    checar("ilha: abrir direto em #v=ranking já posiciona a ilha no item (sem animar do topo)", abs(e["it"] - e["at"]) <= 1, str(e))


@caso("gráfico de linhas: guia tracejada e rótulo só aparecem ao passar o mouse no dia")
def t_linhas(s):
    abrir(s, "#p=pers&ini=2026-11-16&fim=2026-12-09")
    op = "(function(i){var g=document.querySelectorAll('#sec-serie .g-dia')[i];return {guia:getComputedStyle(g.querySelector('.g-guia')).opacity,dica:getComputedStyle(g.querySelector('.g-dica')).opacity,txt:g.querySelector('.g-dica').textContent}})(%d)"
    e0 = s.js(op % 3)
    checar("linhas: sem mouse, guia e rótulo ficam ocultos", e0["guia"] == "0" and e0["dica"] == "0", str(e0))
    s.js("document.getElementById('sec-serie').scrollIntoView()")
    s.drenar(0.2)
    p = s.js("(function(){var h=document.querySelectorAll('#sec-serie .g-dia')[3].querySelector('.g-dia-hit').getBoundingClientRect();return [h.left+h.width/2,h.top+h.height/2]})()")
    s.cmd("Input.dispatchMouseEvent", type="mouseMoved", x=p[0], y=p[1])
    s.drenar(0.4)
    e1 = s.js(op % 3)
    checar("linhas: com o mouse no dia, guia e rótulo aparecem", e1["guia"] == "1" and e1["dica"] == "1", str(e1))
    checar("linhas: o rótulo traz data, programadas e executadas do dia (19/11: 36 prog.)", "19/11/2026" in e1["txt"] and "Programadas: 36" in e1["txt"] and "Executadas: 31" in e1["txt"], e1["txt"])


@caso("hash invertido é normalizado")
def t_invertido(s):
    abrir(s, "#p=pers&ini=2026-12-09&fim=2026-11-16")
    h = s.js("location.hash")
    ini = s.js("document.querySelector('[data-data=ini]').value")
    fim = s.js("document.querySelector('[data-data=fim]').value")
    checar("invertido: hash e campos De/Até coerentes (De 16/11 Até 09/12)",
           h == "#p=pers&ini=2026-11-16&fim=2026-12-09" and ini == "2026-11-16" and fim == "2026-12-09", f"{h} {ini} {fim}")


def main():
    with navegador.Sessao() as s:
        # console limpo em cada carga: registra tudo desde o início
        for f in (t_periodo, t_selects, t_chips, t_historico, t_teclado, t_linha, t_observers, t_invertido, t_telas, t_menu, t_ilha, t_linhas):
            f(s)
        t_simular(s)
        s.drenar(0.5)
        # erros de console esperados: a simulação de erro registra console.error? só falha se vier de outra fonte
        erros = list(s.console)
    esperados = [c for c in erros if "simulad" in c[1].lower()]
    reais = [c for c in erros if c not in esperados]
    registrar("console: nenhum console.error / exceção / erro de carga em toda a sessão", not reais,
              "; ".join(f"{t}: {x[:200]}" for t, x in reais[:5]))
    if esperados:
        print(f"(info) {len(esperados)} mensagem(ns) de console da falha simulada ignoradas")
    for i in info:
        print("(info)", *i)
    falhas = [r for r in resultados if not r[1]]
    print(f"\n{len(resultados) - len(falhas)} OK, {len(falhas)} FALHOU (de {len(resultados)})")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
