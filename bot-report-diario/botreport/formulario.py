"""Modo formulário: gera o modelo em branco e interpreta o texto devolvido (F8, R21).

Só biblioteca padrão. Tudo é texto livre; campo ausente ou vazio fica vazio.
"""

import unicodedata

from .campos import Campos, normalizar

SEPARADORES = ":-="


def gerar_modelo(campos: Campos) -> str:
    """Uma linha 'RÓTULO: ' por campo ativo, na ordem."""
    return "\n".join(f"{c.rotulo}: " for c in campos.lista)


def _normalizar_com_mapa(linha: str) -> tuple[str, list[int]]:
    """Normaliza como `normalizar` (sem espaço nas bordas) e devolve, para cada caractere
    do resultado, a posição do caractere correspondente na linha original."""
    saida: list[str] = []
    mapa: list[int] = []
    for i, c in enumerate(linha):
        if c.isspace():
            if saida and saida[-1] != " ":
                saida.append(" ")
                mapa.append(i)
            continue
        base = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)).upper()
        for x in base:
            saida.append(x)
            mapa.append(i)
    while saida and saida[-1] == " ":
        saida.pop()
        mapa.pop()
    return "".join(saida), mapa


def _termos(campos: Campos) -> list[tuple[str, str]]:
    """(termo normalizado, chave), do mais longo para o mais curto."""
    termos = []
    for c in campos.lista:
        for t in [c.rotulo, *c.apelidos]:
            termos.append((normalizar(t), c.chave))
    termos.sort(key=lambda p: len(p[0]), reverse=True)
    return termos


def _reconhecer(linha: str, termos: list[tuple[str, str]]) -> tuple[str, str] | None:
    """Se a linha começa um campo, devolve (chave, valor); senão None."""
    norm, mapa = _normalizar_com_mapa(linha)
    for termo, chave in termos:
        if not norm.startswith(termo):
            continue
        i = len(termo)
        while i < len(norm) and norm[i] == " ":
            i += 1
        if i < len(norm) and norm[i] in SEPARADORES:
            # posição do separador na linha original; o valor é o que vem depois
            return chave, linha[mapa[i] + 1:].strip()
    return None


def interpretar(texto: str, campos: Campos) -> tuple[dict, str]:
    """Devolve (valores chave→texto, texto_nao_reconhecido). Nada do texto é descartado."""
    termos = _termos(campos)
    valores: dict[str, str] = {}
    fora: list[str] = []
    atual: str | None = None
    for linha in texto.splitlines():
        achado = _reconhecer(linha, termos)
        if achado:
            atual, valor = achado
            if valores.get(atual):
                valores[atual] += "\n" + valor
            else:
                valores.setdefault(atual, valor)
                if not valores[atual]:
                    valores[atual] = valor
        elif atual is None:
            fora.append(linha.strip())
        else:
            extra = linha.strip()
            if valores[atual]:
                valores[atual] += "\n" + extra
            elif extra:
                valores[atual] = extra
    valores = {k: v.strip("\n").strip() if v.strip() else "" for k, v in valores.items()}
    return valores, "\n".join(fora).strip("\n").strip()


def tem_rotulo(texto: str, campos: Campos) -> bool:
    termos = _termos(campos)
    return any(_reconhecer(linha, termos) for linha in texto.splitlines())
