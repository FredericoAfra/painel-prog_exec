"""Definição dos campos do report e das mensagens, carregada de campos.json (F8, R21, D22).

Só biblioteca padrão. Qualquer problema no arquivo levanta ErroCampos com texto em pt-BR.
"""

import json
import os
import re
import string
import unicodedata
from dataclasses import dataclass, field

CAMINHO_PADRAO = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "campos.json"
)

MENSAGENS_OBRIGATORIAS = ("lembrete", "repeticao", "inicio_perguntas", "inicio_formulario", "enviado")
MARCADORES = ("data", "cmd_report", "cmd_novo", "cmd_formulario")
COMANDOS_FIXOS = (
    "start", "ajuda", "meuid", "cancelar", "corrigir", "voltar", "pular",
    "autorizar", "remover", "usuarios", "exportar",
)
REGEX_CHAVE = re.compile(r"^[a-z][a-z0-9_]*$")
REGEX_COMANDO = re.compile(r"^[a-z0-9_]{1,32}$")


class ErroCampos(Exception):
    """Arquivo de campos inválido ou mensagem com marcador desconhecido."""


def normalizar(texto: str) -> str:
    """Sem acentos, em maiúsculas, espaços múltiplos viram um e sem espaço nas bordas."""
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento.upper()).strip()


@dataclass
class Campo:
    chave: str
    rotulo: str
    pergunta: str
    apelidos: list[str] = field(default_factory=list)
    multilinha: bool = False
    ativo: bool = True


@dataclass
class Campos:
    versao: str
    mensagens: dict[str, str]
    lista: list[Campo]
    comandos: dict[str, list[str]]

    def mensagem(self, nome: str, **valores: str) -> str:
        """Monta a mensagem `nome`. Marcadores cmd_* vêm de `comandos`; `data` e outros vêm de **valores."""
        if nome not in self.mensagens:
            raise ErroCampos(f"mensagem inexistente: {nome}")
        dados = {
            "cmd_report": self.comandos["report"][0],
            "cmd_novo": self.comandos["report"][1] if len(self.comandos["report"]) > 1 else self.comandos["report"][0],
            "cmd_formulario": self.comandos["formulario"][0],
        }
        dados.update(valores)
        try:
            return self.mensagens[nome].format(**dados)
        except KeyError as erro:
            raise ErroCampos(f"mensagem '{nome}' precisa do valor '{erro.args[0]}'") from None


def _exigir(condicao: bool, mensagem: str) -> None:
    if not condicao:
        raise ErroCampos(mensagem)


def _validar_comandos(comandos: object) -> dict[str, list[str]]:
    _exigir(isinstance(comandos, dict), "seção 'comandos' deve ser um objeto JSON")
    for chave in ("report", "formulario"):
        _exigir(chave in comandos, f"seção 'comandos' precisa da chave '{chave}'")
    vistos: set[str] = set()
    for chave in ("report", "formulario"):
        nomes = comandos[chave]
        _exigir(isinstance(nomes, list) and len(nomes) > 0, f"comandos.{chave} deve ser uma lista não vazia")
        for nome in nomes:
            _exigir(isinstance(nome, str) and REGEX_COMANDO.match(nome) is not None,
                    f"comando '{nome}' inválido: use só a-z, 0-9 e _, até 32 caracteres")
            _exigir(nome not in vistos, f"comando '{nome}' repetido")
            _exigir(nome not in COMANDOS_FIXOS, f"comando '{nome}' é reservado pelo bot")
            vistos.add(nome)
    return {"report": list(comandos["report"]), "formulario": list(comandos["formulario"])}


def _validar_mensagens(mensagens: object, comandos: dict[str, list[str]]) -> dict[str, str]:
    _exigir(isinstance(mensagens, dict), "seção 'mensagens' deve ser um objeto JSON")
    for nome in MENSAGENS_OBRIGATORIAS:
        _exigir(nome in mensagens, f"falta a mensagem '{nome}'")
    exemplos = {
        "data": "01/01/2026",
        "cmd_report": comandos["report"][0],
        "cmd_novo": comandos["report"][-1],
        "cmd_formulario": comandos["formulario"][0],
    }
    for nome, texto in mensagens.items():
        _exigir(isinstance(texto, str), f"mensagem '{nome}' deve ser texto")
        try:
            texto.format(**exemplos)
        except KeyError as erro:
            raise ErroCampos(f"mensagem '{nome}' tem marcador desconhecido {{{erro.args[0]}}}") from None
        except (ValueError, IndexError) as erro:
            raise ErroCampos(f"mensagem '{nome}' tem chaves mal formadas: {erro}") from None
    return dict(mensagens)


def _validar_campos(brutos: object) -> list[Campo]:
    _exigir(isinstance(brutos, list), "seção 'campos' deve ser uma lista")
    campos: list[Campo] = []
    chaves: set[str] = set()
    rotulos_vistos: dict[str, str] = {}
    for bruto in brutos:
        _exigir(isinstance(bruto, dict), "cada campo deve ser um objeto JSON")
        for obrigatorio in ("chave", "rotulo", "pergunta", "apelidos", "multilinha", "ativo"):
            _exigir(obrigatorio in bruto, f"campo sem '{obrigatorio}': {bruto}")
        chave = bruto["chave"]
        _exigir(isinstance(chave, str) and REGEX_CHAVE.match(chave) is not None,
                f"chave de campo inválida: '{chave}' (use a-z, 0-9 e _, começando por letra)")
        _exigir(chave not in chaves, f"chave de campo repetida: '{chave}'")
        chaves.add(chave)
        _exigir(isinstance(bruto["apelidos"], list), f"apelidos de '{chave}' deve ser uma lista")
        _exigir(isinstance(bruto["ativo"], bool), f"'ativo' de '{chave}' deve ser true ou false")
        _exigir(isinstance(bruto["multilinha"], bool), f"'multilinha' de '{chave}' deve ser true ou false")
        for termo in [bruto["rotulo"], *bruto["apelidos"]]:
            _exigir(isinstance(termo, str) and termo.strip() != "", f"rótulo ou apelido vazio em '{chave}'")
            normal = normalizar(termo)
            _exigir(normal not in rotulos_vistos,
                    f"rótulo ou apelido '{termo}' de '{chave}' repete '{rotulos_vistos.get(normal)}'")
            rotulos_vistos[normal] = chave
        campos.append(Campo(
            chave=chave,
            rotulo=bruto["rotulo"],
            pergunta=bruto["pergunta"],
            apelidos=list(bruto["apelidos"]),
            multilinha=bruto["multilinha"],
            ativo=bruto["ativo"],
        ))
    _exigir(any(c.ativo for c in campos), "nenhum campo ativo")
    return campos


def carregar_campos(caminho: str = CAMINHO_PADRAO) -> Campos:
    """Lê e valida o campos.json. Levanta ErroCampos se houver qualquer problema."""
    try:
        with open(caminho, encoding="utf-8") as arquivo:
            bruto = json.load(arquivo)
    except json.JSONDecodeError as erro:
        raise ErroCampos(f"JSON inválido em {caminho}: {erro}") from None
    except OSError as erro:
        raise ErroCampos(f"não consigo ler {caminho}: {erro}") from None

    _exigir(isinstance(bruto, dict), "o arquivo de campos deve ser um objeto JSON")
    versao = bruto.get("versao")
    _exigir(isinstance(versao, str) and versao.strip() != "", "'versao' vazia ou ausente")
    comandos = _validar_comandos(bruto.get("comandos"))
    mensagens = _validar_mensagens(bruto.get("mensagens"), comandos)
    campos = _validar_campos(bruto.get("campos"))
    return Campos(
        versao=versao,
        mensagens=mensagens,
        lista=[c for c in campos if c.ativo],
        comandos=comandos,
    )
