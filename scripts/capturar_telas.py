"""Captura web/execucao.html em navegador headless (celular/desktop, claro/escuro) e mede overflow e layout.

Adaptado de ../painel-indicadores/scripts/capturar_telas.py (copiado, não importado); usa scripts/navegador.py.

Uso:
    python scripts/capturar_telas.py                      # grava em plano/visual/capturas/
    python scripts/capturar_telas.py --saida <pasta>      # outra pasta
    python scripts/capturar_telas.py --forcar-overflow    # autoteste: copia web/ para uma pasta temporária,
                                                          # injeta um elemento largo e confere que sai com 1
    python scripts/capturar_telas.py --pagina <html>      # página alternativa (usada pelo autoteste)

Saída: <estado>_<tema>_<largura>.png (página inteira) e medidas.json com, por captura: scrollWidth,
innerWidth, scrollHeight, overflow (scrollWidth > innerWidth), colunas da grade de indicadores e, em 390,
se #sec-motivos e #sec-aderencia-fiscal estão empilhados (mesmo offsetLeft e tops diferentes).
Larguras 390 e 1440 em todos os estados; 768 só em 'padrao'. Temas claro e escuro (?tema=).
Estados: padrao, filtro, vazio, carregando, erro, detalhe, fora-aberto, obras, ranking, alerta (erros abertos), atrasada (telas do menu lateral).
Código de saída 1 se houver overflow, se em 390 a grade de indicadores não tiver 2 colunas ou se os
gráficos não estiverem empilhados em 390 (checagens de grade/empilhamento só nos estados com dados:
os que mostram as seções de indicadores e gráficos preenchidas). Não corrige CSS: só mede.
"""

import argparse
import base64
import json
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import navegador  # noqa: E402

PAGINA = RAIZ / "web" / "execucao.html"
SAIDA_PADRAO = RAIZ / "plano" / "visual" / "capturas"
TEMAS = ["claro", "escuro"]
LARGURAS = [390, 1440]
LARGURA_EXTRA = {"padrao": [768]}
ALTURA_INICIAL = 900
ALTURA_MAX = 16000

# estado -> (query, hash). O hash 'detalhe' é completado com o id da primeira linha com correção.
ESTADOS = {
    "padrao": ("", ""),
    "filtro": ("", "#p=pers&ini=2026-11-16&fim=2026-12-09&fis=F2&mot=1"),
    "vazio": ("", "#eq=EQ%2024&fis=F1"),
    "carregando": ("simular=carregando", ""),
    "erro": ("simular=erro", ""),
    "detalhe": ("", "#det={ID}"),
    "fora-aberto": ("", ""),
    "obras": ("", "#v=obras"),
    "ranking": ("", "#v=ranking"),
    "alerta": ("simular=alerta", ""),
    "atrasada": ("simular=atrasada", ""),
}
JS_ABRIR_ERROS = "(function(){var d=document.querySelector('#sec-sincronizacao details');if(d)d.open=true;return !!d;})()"
JS_ABRIR_FORA = "(function(){var d=document.getElementById('sec-fora');if(d)d.open=true;return !!d;})()"

JS_MEDIR = r"""(function(){
  var d = document.documentElement;
  var g = document.getElementById('sec-indicadores');
  var cols = 0, filhos = 0;
  if (g && g.offsetParent !== null) { // seção oculta (outra tela do menu) não conta
    filhos = g.children.length;
    var t = getComputedStyle(g).gridTemplateColumns;
    cols = (t && t !== 'none') ? t.trim().split(/\s+/).length : 0;
  }
  var m = document.getElementById('sec-motivos'), a = document.getElementById('sec-aderencia-fiscal');
  var empilhado = null, graf = {};
  if (m && a && m.offsetParent !== null) {
    var rm = m.getBoundingClientRect(), ra = a.getBoundingClientRect();
    graf = {motivos_left: m.offsetLeft, fiscal_left: a.offsetLeft, motivos_h: Math.round(rm.height), fiscal_h: Math.round(ra.height)};
    empilhado = m.offsetLeft === a.offsetLeft && Math.abs(rm.top - ra.top) > 1;
  }
  // elementos que passam da borda direita da janela (pista de quem causa overflow)
  var larg = d.clientWidth, vazam = [];
  Array.prototype.slice.call(document.body.querySelectorAll('*')).forEach(function (n) {
    var r = n.getBoundingClientRect();
    if (r.width > 0 && r.right > larg + 1 && vazam.length < 8) {
      var cs = getComputedStyle(n);
      if (cs.position === 'fixed') return;
      vazam.push((n.id ? '#' + n.id : n.tagName.toLowerCase() + (n.className && n.className.baseVal === undefined ? '.' + String(n.className).split(' ')[0] : '')) + ' +' + Math.round(r.right - larg) + 'px');
    }
  });
  var conteudo = document.getElementById('conteudo');
  return {scrollWidth: d.scrollWidth, innerWidth: window.innerWidth, scrollHeight: d.scrollHeight,
    estado_dados: conteudo ? conteudo.dataset.estado || null : null,
    indicadores_filhos: filhos, indicadores_colunas: cols,
    graficos_empilhados: empilhado, graficos: graf, vazam: vazam,
    tema: document.documentElement.getAttribute('data-theme')};
})()"""


def id_com_correcao(pagina):
    """Id da primeira linha de programação com correção (lido do arquivo de dados fictícios)."""
    txt = (pagina.parent / "ficticio" / "dados_ficticios.js").read_text(encoding="utf-8")
    dados = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
    for it in dados["programacao"]:
        if it.get("correcao"):
            return it["id"]
    raise RuntimeError("Nenhuma linha com correção nos dados fictícios")


def url_do(pagina, estado, tema, det_id):
    query, hash_ = ESTADOS[estado]
    q = "?tema=" + tema + ("&" + query if query else "")
    return pagina.as_uri() + q + hash_.replace("{ID}", det_id)


def capturar(s, pagina, estado, tema, largura, saida, det_id):
    s.cmd("Emulation.setDeviceMetricsOverride", width=largura, height=ALTURA_INICIAL,
          deviceScaleFactor=1, mobile=False)
    s.abrir(url_do(pagina, estado, tema, det_id))
    if estado == "carregando":
        s.esperar("(document.getElementById('conteudo')||{dataset:{}}).dataset.estado==='carregando'", 15, "carregando")
    else:
        s.esperar("document.body.dataset.pronto==='1'", 20, "data-pronto=1")
    if estado == "fora-aberto":
        s.js(JS_ABRIR_FORA)
    if estado == "alerta":
        if not s.js(JS_ABRIR_ERROS):
            raise RuntimeError("alerta: <details> de erros não encontrado em #sec-sincronizacao")
    s.drenar(0.6)  # fontes, gráficos e layout assentarem
    med = s.js(JS_MEDIR)
    med["overflow"] = med["scrollWidth"] > med["innerWidth"]
    altura = min(max(int(med["scrollHeight"]), ALTURA_INICIAL), ALTURA_MAX)
    s.cmd("Emulation.setDeviceMetricsOverride", width=largura, height=altura, deviceScaleFactor=1, mobile=False)
    s.drenar(0.4)
    r = s.cmd("Page.captureScreenshot", format="png", captureBeyondViewport=False)
    png = saida / f"{estado}_{tema}_{largura}.png"
    png.write_bytes(base64.b64decode(r["data"]))
    med["arquivo"] = png.name
    return med


def avaliar(chave, med, largura, estado):
    """Lista de falhas (texto) de uma captura."""
    falhas = []
    if med["overflow"]:
        falhas.append(f"{chave}: overflow horizontal (scrollWidth {med['scrollWidth']} > innerWidth {med['innerWidth']}); "
                      f"vazam: {', '.join(med['vazam']) or 'n/d'}")
    if largura == 390 and med["indicadores_filhos"] > 0:
        if med["indicadores_colunas"] != 2:
            falhas.append(f"{chave}: grade de indicadores com {med['indicadores_colunas']} coluna(s), esperado 2")
    if largura == 390 and med["graficos_empilhados"] is False:
        falhas.append(f"{chave}: gráficos (motivos x aderência por fiscal) não empilhados {med['graficos']}")
    return falhas


def executar(pagina, saida):
    saida = Path(saida).resolve()
    saida.mkdir(parents=True, exist_ok=True)
    det_id = id_com_correcao(pagina)
    medidas, falhas = {}, []
    with navegador.Sessao() as s:
        s.cmd("Emulation.setScrollbarsHidden", hidden=True)  # innerWidth == largura útil, como no celular
        for estado in ESTADOS:
            for tema in TEMAS:
                for w in LARGURAS + LARGURA_EXTRA.get(estado, []):
                    chave = f"{estado}_{tema}_{w}"
                    med = capturar(s, pagina, estado, tema, w, saida, det_id)
                    med["console"] = [f"{t}: {x}"[:200] for t, x in s.console]
                    s.console.clear()
                    medidas[chave] = med
                    f = avaliar(chave, med, w, estado)
                    falhas += f
                    print(f"{chave}: scrollWidth={med['scrollWidth']} innerWidth={med['innerWidth']} "
                          f"colunas_ind={med['indicadores_colunas']} empilhado={med['graficos_empilhados']}"
                          + ("  FALHOU" if f else ""))
    medidas["_resumo"] = {"capturas": len(medidas), "falhas": falhas, "id_detalhe": det_id}
    (saida / "medidas.json").write_text(json.dumps(medidas, ensure_ascii=False, indent=1), encoding="utf-8")
    return medidas, falhas


def pagina_com_overflow(tmp):
    """Copia web/ para tmp e injeta um elemento de 3000px de largura (web/ original intocado)."""
    destino = Path(tmp) / "web"
    shutil.copytree(PAGINA.parent, destino)
    html = (destino / "execucao.html").read_text(encoding="utf-8")
    html = html.replace("</body>", '<div id="forcado" style="width:3000px;height:10px;background:red"></div></body>', 1)
    (destino / "execucao.html").write_text(html, encoding="utf-8")
    return destino / "execucao.html"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", default=str(SAIDA_PADRAO))
    ap.add_argument("--pagina", default=str(PAGINA))
    ap.add_argument("--forcar-overflow", action="store_true", help="autoteste: espera código 1 numa cópia com overflow")
    a = ap.parse_args(argv)
    if a.forcar_overflow:
        tmp = tempfile.mkdtemp(prefix="capturar_forcado_")
        try:
            pag = pagina_com_overflow(tmp)
            _, falhas = executar(pag, Path(tmp) / "capturas")
            ok = any("overflow" in f for f in falhas)
            print("AUTOTESTE overflow forçado: " + ("OK, detectado (código 1 esperado)" if ok else "FALHOU, não detectou"))
            return 0 if ok else 2
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    medidas, falhas = executar(Path(a.pagina), a.saida)
    n = medidas["_resumo"]["capturas"]
    print(f"{n} capturas em {a.saida}; {len(falhas)} falha(s)")
    for f in falhas:
        print("  - " + f)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
