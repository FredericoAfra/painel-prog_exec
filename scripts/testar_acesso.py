"""Prova, pela API REST com a chave pública, o que o anônimo pode e não pode fazer (PRD D22/D31).

Adaptado de ../painel-indicadores/scripts/testar_acesso.py (copiado, não importado).
Cobre as tabelas e views criadas em supabase/migrations/: leitura pública (opção A do D31: sem restrição de
colunas), equipe_alias sem acesso, escrita anônima negada e funções prog_sinc_* fechadas para anon.

As escritas usam corpos que TAMBÉM violam restrição e filtros impossíveis: só a permissão pode barrar, então
nada é gravado mesmo se a RLS estiver errada. Nunca imprime a chave.

Uso:
  python scripts/testar_acesso.py                       # lê SUPABASE_URL e SUPABASE_CHAVE_PUBLICA (.env ou ambiente)
  python scripts/testar_acesso.py --simular arq.json    # respostas gravadas, sem rede
Código de saída: 0 tudo certo, 1 alguma checagem falhou, 2 configuração inválida.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if __package__:
    from .gerar_config_web import ConfiguracaoInvalida, ler_env, validar_chave, validar_url
else:
    from gerar_config_web import ConfiguracaoInvalida, ler_env, validar_chave, validar_url

TIMEOUT = 20
LEITURA = ("fiscais", "equipe_fiscal", "motivos", "programacao", "sincronizacoes", "sincronizacao_erros")
VIEWS = ("v_execucao_programacao", "v_painel_meta", "v_painel_equipes")
RESTRITA = "equipe_alias"
TOTAL_MOTIVOS = 10
# Corpos que violam restrição (not null / check): se a permissão falhar, o banco ainda recusa com 400.
CORPOS_INVALIDOS = {
    "fiscais": {},
    "equipe_fiscal": {},
    "equipe_alias": {},
    "motivos": {},
    "sincronizacoes": {"origem": "invalido"},
    "sincronizacao_erros": {},
    "programacao": {"equipe": "X", "obra": "X"},  # sem data
}
FILTRO_IMPOSSIVEL = {t: {"id": "eq.-1"} for t in CORPOS_INVALIDOS}
FILTRO_IMPOSSIVEL["equipe_alias"] = {"nome": "eq.__inexistente__"}
# Coluna existente em cada tabela (PATCH com filtro impossível: nenhuma linha pode casar).
CORPO_PATCH = {"fiscais": {"ativo": False}, "equipe_fiscal": {"equipe": "X"}, "equipe_alias": {"equipe": "X"},
               "motivos": {"ativo": False}, "sincronizacoes": {"mensagem": "x"},
               "sincronizacao_erros": {"mensagem": "x"}, "programacao": {"semana": "x"}}
FUNCOES_SINC = ("prog_sinc_iniciar", "prog_sinc_lote", "prog_sinc_concluir")
Resposta = tuple  # (status, cabecalhos, corpo_bytes)


class FalhaVerificacao(RuntimeError):
    """Falha sanitizada (sem chave) de uma checagem."""


def montar_cabecalhos(chave: str) -> dict[str, str]:
    cab = {"apikey": chave, "Accept": "application/json"}
    if chave.startswith("eyJ"):
        cab["Authorization"] = "Bearer " + chave
    return cab


def carregar_config() -> tuple[str, str]:
    valores = {}
    try:
        valores = ler_env()
    except ConfiguracaoInvalida:
        pass
    url = validar_url(valores.get("SUPABASE_URL") or os.environ.get("SUPABASE_URL", ""))
    chave = validar_chave(valores.get("SUPABASE_CHAVE_PUBLICA") or os.environ.get("SUPABASE_CHAVE_PUBLICA", ""))
    return url, chave


def requisitar(base: str, cabecalhos: dict[str, str], metodo: str, caminho: str,
               params: dict[str, str] | None = None, corpo: object | None = None) -> Resposta:
    destino = base.rstrip("/") + "/rest/v1" + caminho
    if params:
        destino += "?" + urlencode(params)
    headers = dict(cabecalhos)
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(destino, data=dados, headers=headers, method=metodo)
    try:
        with urlopen(req, timeout=TIMEOUT) as r:
            return r.status, dict(r.headers.items()), r.read()
    except HTTPError as erro:
        return erro.code, dict(erro.headers.items()), erro.read()
    except (URLError, TimeoutError, OSError):
        raise FalhaVerificacao("falha de rede ao contatar a API Supabase") from None


def transporte_simulado(respostas: dict):
    def enviar(base, cabecalhos, metodo, caminho, params=None, corpo=None) -> Resposta:
        chave = f"{metodo} {caminho}"
        if chave not in respostas:
            raise FalhaVerificacao(f"resposta gravada ausente para '{chave}'")
        r = respostas[chave]
        return int(r["status"]), dict(r.get("headers", {})), json.dumps(r.get("corpo")).encode("utf-8")
    return enviar


def json_de(corpo: bytes) -> object:
    try:
        return json.loads(corpo.decode("utf-8")) if corpo else None
    except (UnicodeError, json.JSONDecodeError):
        raise FalhaVerificacao("a API retornou JSON inválido") from None


def codigo_de(corpo: bytes) -> str:
    try:
        d = json_de(corpo)
    except FalhaVerificacao:
        return ""
    return str(d.get("code", "")) if isinstance(d, dict) else ""


def lista(corpo: bytes) -> list:
    d = json_de(corpo)
    if not isinstance(d, list):
        raise FalhaVerificacao("a API não retornou uma lista JSON")
    return d


# --- checagens -------------------------------------------------------------

def checar_leitura(enviar, base, cab, nome: str, params: dict | None = None) -> list:
    st, _, corpo = enviar(base, cab, "GET", "/" + nome, params or {"select": "*", "limit": "1"})
    if st != 200:
        raise FalhaVerificacao(f"status {st} (esperado 200)")
    return lista(corpo)


def checar_motivos(enviar, base, cab) -> None:
    linhas = checar_leitura(enviar, base, cab, "motivos", {"select": "id"})
    if len(linhas) != TOTAL_MOTIVOS:
        raise FalhaVerificacao(f"{len(linhas)} linhas (esperado {TOTAL_MOTIVOS})")


def checar_painel_meta(enviar, base, cab) -> None:
    linhas = checar_leitura(enviar, base, cab, "v_painel_meta", {"select": "*"})
    if len(linhas) != 1:
        raise FalhaVerificacao(f"{len(linhas)} linhas (esperado 1)")
    agora = linhas[0].get("agora") if isinstance(linhas[0], dict) else None
    if not isinstance(agora, str) or not agora.endswith("-03:00"):
        raise FalhaVerificacao("campo 'agora' ausente ou não termina em '-03:00'")


def checar_rpc_execucao(enviar, base, cab) -> None:
    ref = datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="seconds")
    st, _, corpo = enviar(base, cab, "POST", "/rpc/fn_execucao_programacao", None, {"ref": ref})
    if st != 200:
        raise FalhaVerificacao(f"status {st} (esperado 200)")
    lista(corpo)


def checar_restrita(enviar, base, cab) -> str:
    st, _, corpo = enviar(base, cab, "GET", "/" + RESTRITA, {"select": "*", "limit": "1"})
    if st in (401, 403):
        return f"negada (HTTP {st})"
    if st == 200:
        if lista(corpo) == []:
            return "vazia (HTTP 200, sem linhas)"
        raise FalhaVerificacao("a API devolveu linhas de uma tabela restrita")
    raise FalhaVerificacao(f"status inesperado {st}")


def _exigir_42501(st: int, corpo: bytes, operacao: str) -> None:
    if st in (401, 403) and codigo_de(corpo) == "42501":
        return
    if st in (200, 201, 202, 204):
        raise FalhaVerificacao(f"{operacao} foi ACEITA (HTTP {st}); confira os dados no SQL Editor")
    raise FalhaVerificacao(f"{operacao}: HTTP {st} code '{codigo_de(corpo)}' (esperado 401/403 com 42501)")


def checar_escrita(enviar, base, cab, tabela: str) -> None:
    st, _, corpo = enviar(base, cab, "POST", "/" + tabela, None, CORPOS_INVALIDOS[tabela])
    _exigir_42501(st, corpo, "POST")
    for metodo in ("PATCH", "DELETE"):
        corpo_envio = CORPO_PATCH[tabela] if metodo == "PATCH" else None
        st, _, corpo = enviar(base, cab, metodo, "/" + tabela, FILTRO_IMPOSSIVEL[tabela], corpo_envio)
        if st not in (401, 403):
            raise FalhaVerificacao(f"{metodo}: HTTP {st} (esperado 401/403)")


def checar_funcao_fechada(enviar, base, cab, nome: str) -> str:
    st, _, corpo = enviar(base, cab, "POST", "/rpc/" + nome, None, {"p": {}})
    cod = codigo_de(corpo)
    if st in (401, 403) and cod == "42501":
        return "negada (42501)"
    if st == 404 and cod == "PGRST202":
        return "invisível para anon (404 PGRST202)"
    raise FalhaVerificacao(f"HTTP {st} code '{cod}' (esperado 401/403 com 42501, ou 404 PGRST202)")


def checar_chave(chave: str) -> None:
    try:
        validar_chave(chave)
    except ConfiguracaoInvalida as erro:
        raise FalhaVerificacao(str(erro)) from None


def rodar(enviar, base: str, chave: str, saida=print) -> int:
    cab = montar_cabecalhos(chave)
    falhas = 0

    def executar(nome, funcao):
        nonlocal falhas
        try:
            r = funcao()
            saida(f"OK — {nome}" + (f": {r}" if isinstance(r, str) else ""))
        except FalhaVerificacao as erro:
            falhas += 1
            msg = str(erro).replace(chave, "***") if chave else str(erro)
            saida(f"FALHOU — {nome}: {msg}")

    for t in LEITURA:
        if t == "motivos":
            executar("leitura anônima motivos: 10 linhas", lambda: checar_motivos(enviar, base, cab))
        else:
            executar(f"leitura anônima {t}", lambda t=t: checar_leitura(enviar, base, cab, t) and None)
    for v in VIEWS:
        if v == "v_painel_meta":
            executar("leitura anônima v_painel_meta: 1 linha, agora em -03:00",
                     lambda: checar_painel_meta(enviar, base, cab))
        else:
            executar(f"leitura anônima {v}", lambda v=v: checar_leitura(enviar, base, cab, v) and None)
    executar("rpc fn_execucao_programacao {ref}", lambda: checar_rpc_execucao(enviar, base, cab))
    executar(f"{RESTRITA} sem acesso para anon", lambda: checar_restrita(enviar, base, cab))
    for t in CORPOS_INVALIDOS:
        executar(f"escrita anônima negada em {t} (POST/PATCH/DELETE)",
                 lambda t=t: checar_escrita(enviar, base, cab, t))
    for f in FUNCOES_SINC:
        executar(f"rpc {f} fechada para anon", lambda f=f: checar_funcao_fechada(enviar, base, cab, f))
    executar("chave do .env é pública (anon/publishable)", lambda: checar_chave(chave))

    if falhas:
        saida(f"Resultado: {falhas} verificação(ões) falharam.")
        return 1
    saida("Resultado: todas as verificações passaram.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--simular", metavar="ARQUIVO.json",
                        help='respostas gravadas {"chave": "...", "respostas": {"GET /fiscais": {"status":200,"corpo":[]}}}')
    args = parser.parse_args(argv)
    if args.simular:
        try:
            with open(args.simular, encoding="utf-8") as f:
                dados = json.load(f)
            return rodar(transporte_simulado(dados["respostas"]), "simulado", str(dados.get("chave", "")))
        except (OSError, ValueError, KeyError):
            print("ERRO: arquivo de simulação inválido.", file=sys.stderr)
            return 2
    try:
        url, chave = carregar_config()
    except (ConfiguracaoInvalida, OSError) as erro:
        print(f"ERRO: configuração inválida: {erro}", file=sys.stderr)
        return 2
    try:
        return rodar(requisitar, url, chave)
    except FalhaVerificacao as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
