"""Leitor mínimo de .xlsx usando somente a biblioteca padrão do Python.

Só lê o que o projeto precisa: abas, valores de células (shared e inline strings)
e conversão de serial de data do Excel. `escrever_minimo` existe só para testes.
"""

import os
import re
import zipfile
from datetime import date, timedelta
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NS_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS_PKG_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"

_REF_CELULA = re.compile(r"^([A-Z]+)(\d+)$")


def _indice_coluna(letras):
    """'A' -> 0, 'Z' -> 25, 'AA' -> 26."""
    n = 0
    for ch in letras:
        n = n * 26 + (ord(ch) - ord("A") + 1)
    return n - 1


def _ler_shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    raiz = ET.fromstring(z.read("xl/sharedStrings.xml"))
    textos = []
    for si in raiz.iter(NS + "si"):
        textos.append("".join(t.text or "" for t in si.iter(NS + "t")))
    return textos


def _mapa_abas(z):
    """Retorna lista de (nome, caminho_no_zip) na ordem do workbook."""
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    alvo_por_id = {}
    for rel in rels.iter(NS_PKG_REL + "Relationship"):
        alvo = rel.get("Target", "")
        if alvo.startswith("/"):
            alvo = alvo[1:]
        elif not alvo.startswith("xl/"):
            alvo = "xl/" + alvo
        alvo_por_id[rel.get("Id")] = alvo
    abas = []
    for sheet in wb.iter(NS + "sheet"):
        rid = sheet.get(NS_REL + "id")
        abas.append((sheet.get("name"), alvo_por_id[rid]))
    return abas


def abas(caminho):
    """Nomes das abas, na ordem do arquivo."""
    with zipfile.ZipFile(caminho) as z:
        return [nome for nome, _ in _mapa_abas(z)]


def _caminho_aba(z, aba):
    lista = _mapa_abas(z)
    if aba is None:
        return lista[0][1]
    for nome, caminho in lista:
        if nome == aba:
            return caminho
    raise KeyError(f"aba não encontrada: {aba!r}")


def _valor_celula(c, shared):
    tipo = c.get("t")
    if tipo == "inlineStr":
        return "".join(t.text or "" for t in c.iter(NS + "t"))
    v = c.find(NS + "v")
    if v is None or v.text is None:
        return None
    if tipo == "s":
        return shared[int(v.text)]
    return v.text


def ler(caminho, aba=None):
    """Lê uma aba como lista de linhas.

    Cada linha é uma lista de str|None; a célula fica na posição da sua coluna
    (A=0, B=1, ...), com None nos buracos. Linhas ausentes no XML viram [].
    O índice da lista + 1 é o número da linha no Excel.
    """
    with zipfile.ZipFile(caminho) as z:
        shared = _ler_shared_strings(z)
        raiz = ET.fromstring(z.read(_caminho_aba(z, aba)))
        linhas = []
        for row in raiz.iter(NS + "row"):
            numero = int(row.get("r"))
            while len(linhas) < numero - 1:
                linhas.append([])
            valores = []
            for c in row.iter(NS + "c"):
                m = _REF_CELULA.match(c.get("r", ""))
                if not m:
                    continue
                idx = _indice_coluna(m.group(1))
                while len(valores) <= idx:
                    valores.append(None)
                valores[idx] = _valor_celula(c, shared)
            linhas.append(valores)
        return linhas


def serial_para_iso(n):
    """Serial do Excel (sistema 1900, base 30/12/1899) -> 'AAAA-MM-DD'."""
    return (date(1899, 12, 30) + timedelta(days=int(float(n)))).isoformat()


def escrever_minimo(caminho, linhas):
    """Grava um .xlsx mínimo válido com 1 aba 'Planilha1' (strings inline).

    Só para testes: *.xlsx não vai ao git. None = célula ausente.
    """
    linhas_xml = []
    for i, linha in enumerate(linhas, start=1):
        celulas = []
        for j, valor in enumerate(linha):
            if valor is None:
                continue
            ref = f"{_letras_coluna(j)}{i}"
            celulas.append(
                f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">'
                f"{escape(str(valor))}</t></is></c>"
            )
        linhas_xml.append(f'<row r="{i}">{"".join(celulas)}</row>')
    sheet = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(linhas_xml)}</sheetData></worksheet>'
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Planilha1" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels_wb = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/></Relationships>'
    )
    rels_raiz = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        "</Types>"
    )
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels_raiz)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", rels_wb)
        z.writestr("xl/worksheets/sheet1.xml", sheet)


def _letras_coluna(idx):
    """0 -> 'A', 25 -> 'Z', 26 -> 'AA'."""
    letras = ""
    n = idx + 1
    while n:
        n, resto = divmod(n - 1, 26)
        letras = chr(ord("A") + resto) + letras
    return letras
