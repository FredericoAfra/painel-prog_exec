"""Gera UM arquivo HTML autocontido a partir de web/execucao.html (CSS, JS, biblioteca XLSX, dados fictícios e logo embutidos).

Serve para compartilhar o protótipo (por e-mail/chat) e abrir com duplo clique, sem pasta nem internet.
Não altera web/: só lê.

Uso:
    python scripts/gerar_html_unico.py                 # grava plano/visual/compartilhar/painel-execucao-prototipo.html
    python scripts/gerar_html_unico.py --saida <arq>   # outro destino
"""

import argparse
import base64
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
WEB = RAIZ / "web"
SAIDA_PADRAO = RAIZ / "plano" / "visual" / "compartilhar" / "painel-execucao-prototipo.html"


def ler(rel: str) -> str:
    return (WEB / rel).read_text(encoding="utf-8")


def gerar() -> str:
    html = ler("execucao.html")
    # referências que o script não sabe embutir (checadas só na marcação original, não dentro de JS/CSS embutido)
    sem_conhecidas = re.sub(r'<link rel="stylesheet" href="[^"]+">|<script src="[^"]+"></script>|src="assets/logo-amper-elinsa\.png"', "", html)
    restos = re.findall(r'(?:src|href)="(?!#|data:)([^"]+)"', sem_conhecidas)
    if restos:
        sys.exit("referências externas não tratadas: %r" % restos)

    def css(m: "re.Match[str]") -> str:
        return "<style>\n" + ler(m.group(1)).replace("</style", "<\\/style") + "\n</style>"

    def js(m: "re.Match[str]") -> str:
        return "<script>\n" + ler(m.group(1)).replace("</script", "<\\/script") + "\n</script>"

    html, n_css = re.subn(r'<link rel="stylesheet" href="([^"]+)">', css, html)
    html, n_js = re.subn(r'<script src="([^"]+)"></script>', js, html)
    n_img = 0
    if 'src="assets/logo-amper-elinsa.png"' in html:  # a logo saiu da página; segue embutindo se voltar
        logo = base64.b64encode((WEB / "assets" / "logo-amper-elinsa.png").read_bytes()).decode("ascii")
        html, n_img = re.subn(r'src="assets/logo-amper-elinsa\.png"', 'src="data:image/png;base64,' + logo + '"', html)
    if not (n_css and n_js):
        sys.exit("nada embutido (css=%d js=%d)" % (n_css, n_js))
    print("embutidos: %d css, %d js, %d imagem" % (n_css, n_js, n_img))
    return html


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    a = ap.parse_args()
    html = gerar()
    a.saida.parent.mkdir(parents=True, exist_ok=True)
    a.saida.write_text(html, encoding="utf-8", newline="\n")
    print("gravado %s (%.0f KiB)" % (a.saida, a.saida.stat().st_size / 1024))


if __name__ == "__main__":
    main()
