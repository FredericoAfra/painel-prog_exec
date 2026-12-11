"""Conversa privada do usuário: modo perguntas, modo formulário, confirmação e correção.

Máquina de estados do report (F8, R20, R21, R22, R25, D22). Não chama a API do
Telegram (o app envia os Envios devolvidos) e não grava a mensagem bruta (o app
já gravou antes, R23, e passa o id em `mensagem_id`).

Estado da sessão (banco.gravar_sessao, JSON):
    etapa: 'perguntando' | 'aguardando_formulario' | 'confirmando' | 'editando_campo'
        | 'escolhendo_correcao'
    modo: 'perguntas' | 'formulario'
    indice: posição do campo perguntado (modo perguntas)
    valores: {chave: texto}
    texto_nao_reconhecido: texto do formulário sem rótulo reconhecido
    data_referencia: AAAA-MM-DD, data local do início do report (R20; agenda.py usa)
    iniciado_em: ISO 8601 com offset
    atualizado_em: ISO 8601 da última atividade (gravado a cada mensagem tratada); sessão
        sem atividade há mais de 12 h é descartada na próxima mensagem (sem o campo,
        vale iniciado_em)
    candidatos: ids dos reports vigentes de hoje, na etapa 'escolhendo_correcao'
    substitui_id: id do report corrigido (R22) ou None
    mensagem_ids: ids (tabela mensagens) das mensagens de texto da sessão
    campo_em_edicao: chave do campo sendo corrigido na confirmação, ou None
    versao: campos.versao vigente quando a sessão foi criada (sessão de outra
        versão, ou sem este campo, é descartada na próxima mensagem)
"""

from __future__ import annotations

import logging
from datetime import date, datetime

from . import tempo
from .banco import ErroBanco
from .formulario import gerar_modelo, interpretar, tem_rotulo
from .tipos import Envio

PERGUNTANDO = "perguntando"
AGUARDANDO_FORMULARIO = "aguardando_formulario"
CONFIRMANDO = "confirmando"
EDITANDO_CAMPO = "editando_campo"
ESCOLHENDO_CORRECAO = "escolhendo_correcao"

MODO_PERGUNTAS = "perguntas"
MODO_FORMULARIO = "formulario"

BOTAO_PULAR = "Pular"
BOTAO_REPETIR = "Repetir anterior"
BOTAO_CONFIRMAR = "Confirmar"
BOTAO_CANCELAR = "Cancelar"

PALAVRAS_PULAR = ("pular", "-")
PALAVRAS_CONFIRMAR = ("confirmar", "ok", "sim")
PALAVRAS_CANCELAR = ("cancelar",)

MSG_NAO_AUTORIZADO = "Você ainda não está autorizado. Seu ID é {id}. Envie este número ao administrador."
MSG_PEDIDO_ACESSO = "Pedido de acesso: {nome}{username} ID {id}. Para liberar: /autorizar {id}"
MSG_MEU_ID = "Seu ID é {id}"
MSG_CANCELADO = "Report cancelado. Nada foi gravado."
MSG_SEM_SESSAO = "Nenhum report em andamento."
MSG_SEM_REPORT_HOJE = "Você ainda não enviou report hoje."
MSG_DESCARTADO = "O report que estava em andamento foi descartado (nada dele foi gravado)."
MSG_INSTRUCAO_CONFIRMAR = "Envie o número de um campo para corrigi-lo."
MSG_SO_TEXTO = "Só consigo ler mensagens de texto."
MSG_SEM_ANTERIOR = "Não há valor anterior para este campo."
MSG_NAO_ENTENDI = "Não entendi. Toque em Confirmar, Cancelar ou envie o número de um campo (1 a {n})."
MSG_AVISO_FORMULARIO = ("Confira o que foi lido em cada campo: linha com rótulo desconhecido "
                        "fica junto do campo anterior.")
MSG_JA_CORRIGIDO = "Este report já foi corrigido por outra versão. Envie /corrigir de novo. Nada foi gravado."
MSG_ERRO_GRAVAR = ("Não consegui gravar o report agora. Toque em Confirmar de novo; "
                   "se persistir, avise o administrador.")
MSG_FORMULARIO_ATUALIZADO = ("O formulário foi atualizado. Seu report em andamento foi descartado; "
                             "envie /report para começar de novo.")
MSG_ABERTA_INICIAR = "Envie /start para começar."
MSG_SESSAO_EXPIRADA = "Seu report em andamento expirou (mais de 12 horas sem resposta) e foi descartado."
MSG_ESCOLHER_CORRECAO = "Envie o número do report que quer corrigir, ou /cancelar."
MSG_ADMIN_FORA_PILOTO = "Reports estão liberados apenas durante o piloto. Use os comandos administrativos normalmente."


log = logging.getLogger("botreport.conversa")


def _agora(relogio, config) -> datetime:
    """Hora atual no fuso da config; `relogio` é um callable ou um datetime fixo."""
    valor = relogio() if callable(relogio) else relogio
    return valor.astimezone(tempo.fuso(config.fuso)) if valor.tzinfo else valor


def _comando(texto: str) -> tuple[str, list[str]] | None:
    """'/cmd@NomeDoBot arg' → ('cmd', ['arg']); texto que não é comando → None."""
    partes = texto.split()
    if not partes or not partes[0].startswith("/") or len(partes[0]) < 2:
        return None
    nome = partes[0][1:].split("@", 1)[0].lower()
    return nome, partes[1:]


def _nome_usuario(de: dict) -> str | None:
    return " ".join(p for p in (de.get("first_name"), de.get("last_name")) if p) or None


class Conversa:
    def __init__(self, banco, campos, config, relogio):
        self.banco = banco
        self.campos = campos
        self.config = config
        self.relogio = relogio

    # --- entrada -----------------------------------------------------------
    def tratar(self, update: dict, mensagem_id: int) -> list[Envio]:
        """Trata um update já gravado (R23) e devolve as mensagens a enviar."""
        if not isinstance(update, dict):
            return []
        if "edited_message" in update:
            # Mensagem editada: só fica registrada (a bruta já foi gravada pelo app).
            return []
        msg = update.get("message")
        if not isinstance(msg, dict):
            return []
        chat = msg.get("chat") or {}
        if chat.get("type") != "private":
            return []
        de = msg.get("from") or {}
        uid = de.get("id")
        if not isinstance(uid, int) or isinstance(uid, bool) or de.get("is_bot"):
            return []
        chat_id = chat.get("id", uid)

        agora = _agora(self.relogio, self.config)
        novo = not any(u["user_id"] == uid for u in self.banco.listar_usuarios())
        nome = _nome_usuario(de)
        self.banco.upsert_usuario(uid, nome, de.get("username"), tempo.iso(agora))

        texto = msg.get("text")
        cmd = _comando(texto) if isinstance(texto, str) else None

        # Autorização (R25)
        if not self._autorizado(uid):
            if self.config.autorizacao == "aberta":
                if cmd and cmd[0] == "start":
                    self.banco.autorizar(uid, 0, tempo.iso(agora))
                    return [self._envio(chat_id, self._ajuda(uid))]
                return [self._envio(chat_id, MSG_ABERTA_INICIAR)]
            saida = [self._envio(chat_id, MSG_NAO_AUTORIZADO.format(id=uid))]
            if novo:
                user = de.get("username")
                for admin in sorted(self.config.admin_ids):
                    saida.append(Envio(chat_id=admin, texto=MSG_PEDIDO_ACESSO.format(
                        nome=nome or "sem nome",
                        username=f" (@{user})" if user else "",
                        id=uid,
                    )))
            return saida

        if not isinstance(texto, str):
            return [self._envio(chat_id, MSG_SO_TEXTO)]

        sessao = self.banco.ler_sessao(uid)
        if uid in self.config.admin_ids and not getattr(self.config, "piloto", True):
            nomes_report = set(self.campos.comandos["report"])
            nomes_formulario = set(self.campos.comandos["formulario"])
            comandos_report = nomes_report | nomes_formulario | {"corrigir", "cancelar"}
            if cmd is not None and cmd[0] in comandos_report:
                if sessao is not None:
                    self.banco.apagar_sessao(uid)
                return [self._envio(chat_id, MSG_ADMIN_FORA_PILOTO)]
            if sessao is not None:
                self.banco.apagar_sessao(uid)
                return [self._envio(chat_id, MSG_ADMIN_FORA_PILOTO)]

        aviso = []
        if sessao is not None and tempo.sessao_expirada(sessao, agora):
            self.banco.apagar_sessao(uid)
            sessao = None
            aviso = [Envio(chat_id=chat_id, texto=MSG_SESSAO_EXPIRADA, remover_teclado=True)]
        if sessao is not None and sessao.get("versao") != self.campos.versao:
            # campos.json mudou desde que a sessão começou (ou sessão antiga, sem versão).
            self.banco.apagar_sessao(uid)
            return [Envio(chat_id=chat_id, texto=MSG_FORMULARIO_ATUALIZADO, remover_teclado=True)]
        if sessao is not None:
            # Toda mensagem de texto durante a sessão fica ligada ao report.
            sessao.setdefault("mensagem_ids", []).append(mensagem_id)
            if sessao.get("etapa") == PERGUNTANDO and sessao.get("indice", 0) >= len(self.campos.lista):
                sessao["etapa"] = CONFIRMANDO  # campos.json mudou no meio da sessão
            self._salvar(uid, sessao, agora)

        if cmd is not None:
            return aviso + self._tratar_comando(uid, chat_id, cmd[0], sessao, mensagem_id, agora)
        if sessao is None:
            return aviso + self._texto_sem_sessao(uid, chat_id, texto, mensagem_id, agora)
        return self._texto_na_sessao(uid, chat_id, texto, sessao, agora)

    # --- autorização e ajuda -----------------------------------------------
    def _autorizado(self, uid: int) -> bool:
        return uid in self.config.admin_ids or self.banco.esta_autorizado(uid)

    def _permite_perguntas(self) -> bool:
        return self.config.modo in (MODO_PERGUNTAS, "ambos")

    def _permite_formulario(self) -> bool:
        return self.config.modo in (MODO_FORMULARIO, "ambos")

    def _ajuda(self, uid: int) -> str:
        cmds = self.campos.comandos
        linhas = ["Comandos disponíveis:"]
        if self._permite_perguntas():
            nomes = " ou ".join("/" + n for n in cmds["report"])
            linhas.append(f"{nomes} — novo report, campo a campo")
        if self._permite_formulario():
            nomes = " ou ".join("/" + n for n in cmds["formulario"])
            linhas.append(f"{nomes} — novo report, preenchendo um formulário único")
        linhas += [
            "/corrigir — corrigir um report enviado hoje (se houver mais de um, você escolhe)",
            "/cancelar — desistir do report em andamento",
            "/meuid — mostrar seu ID do Telegram",
            "/ajuda — esta mensagem",
            "",
            "Pode fazer o report a qualquer hora e enviar vários por dia: um para cada NOTA.",
        ]
        if uid in self.config.admin_ids:
            linhas += ["", "Administração: /autorizar <id>, /remover <id>, /usuarios, /exportar"]
        return "\n".join(linhas)

    def _ajuda_curta(self) -> str:
        opcoes = []
        if self._permite_perguntas():
            opcoes.append(f"/{self.campos.comandos['report'][0]} (campo a campo)")
        if self._permite_formulario():
            opcoes.append(f"/{self.campos.comandos['formulario'][0]} (formulário único)")
        return ("Para começar um report, envie " + " ou ".join(opcoes)
                + ". /ajuda mostra todos os comandos.")

    # --- comandos ----------------------------------------------------------
    def _tratar_comando(self, uid, chat_id, nome, sessao, mensagem_id, agora) -> list[Envio]:
        cmds = self.campos.comandos
        if nome in ("start", "ajuda"):
            return [self._envio(chat_id, self._ajuda(uid))]
        if nome == "meuid":
            return [self._envio(chat_id, MSG_MEU_ID.format(id=uid))]
        if nome in cmds["report"] or nome in cmds["formulario"]:
            modo = MODO_PERGUNTAS if nome in cmds["report"] else MODO_FORMULARIO
            if modo == MODO_PERGUNTAS and not self._permite_perguntas():
                modo = MODO_FORMULARIO
            elif modo == MODO_FORMULARIO and not self._permite_formulario():
                modo = MODO_PERGUNTAS
            return self._iniciar(uid, chat_id, modo, sessao, mensagem_id, agora)
        if nome == "cancelar":
            return self._cancelar(uid, chat_id, sessao)
        if nome == "corrigir":
            return self._corrigir(uid, chat_id, sessao, mensagem_id, agora)
        if nome == "voltar" and sessao is not None:
            return self._voltar(uid, chat_id, sessao, agora)
        if nome == "pular" and sessao is not None and sessao["etapa"] in (PERGUNTANDO, EDITANDO_CAMPO):
            return self._resposta_campo(uid, chat_id, "", sessao, agora)
        # Comando desconhecido (ou sem efeito agora): ajuda curta e, se houver
        # sessão, repete o passo atual para o usuário não se perder.
        saida = [self._envio(chat_id, self._ajuda_curta())]
        if sessao is not None:
            saida += self._passo_atual(uid, chat_id, sessao)
        return saida

    def _iniciar(self, uid, chat_id, modo, sessao, mensagem_id, agora) -> list[Envio]:
        saida = []
        if sessao is not None:
            saida.append(self._envio(chat_id, MSG_DESCARTADO))
        nova = self._nova_sessao(modo, agora, mensagem_id)
        if modo == MODO_PERGUNTAS:
            nova["etapa"] = PERGUNTANDO
            self._salvar(uid, nova, agora)
            saida.append(self._envio(chat_id, self.campos.mensagem("inicio_perguntas")))
            saida.append(self._pergunta(uid, chat_id, nova))
        else:
            nova["etapa"] = AGUARDANDO_FORMULARIO
            self._salvar(uid, nova, agora)
            saida.append(Envio(chat_id=chat_id, texto=self.campos.mensagem("inicio_formulario"),
                               remover_teclado=True))
            saida.append(self._envio(chat_id, gerar_modelo(self.campos)))
        return saida

    def _nova_sessao(self, modo, agora: datetime, mensagem_id) -> dict:
        return {
            "etapa": None,
            "modo": modo,
            "indice": 0,
            "valores": {},
            "texto_nao_reconhecido": "",
            # R20: data local (fuso da config) em que o report foi iniciado.
            "data_referencia": agora.date().isoformat(),
            "iniciado_em": tempo.iso(agora),
            "substitui_id": None,
            "mensagem_ids": [mensagem_id],
            "campo_em_edicao": None,
            "versao": self.campos.versao,
        }

    def _cancelar(self, uid, chat_id, sessao) -> list[Envio]:
        if sessao is None:
            return [Envio(chat_id=chat_id, texto=MSG_SEM_SESSAO, remover_teclado=True)]
        self.banco.apagar_sessao(uid)
        return [Envio(chat_id=chat_id, texto=MSG_CANCELADO, remover_teclado=True)]

    def _reports_de_hoje(self, uid, hoje) -> list[dict]:
        return [r for r in self.banco.reports_periodo(hoje, hoje) if r["user_id"] == uid]

    def _corrigir(self, uid, chat_id, sessao, mensagem_id, agora) -> list[Envio]:
        hoje = agora.date().isoformat()
        reports = self._reports_de_hoje(uid, hoje)
        if not reports:
            return [self._envio(chat_id, MSG_SEM_REPORT_HOJE)]
        saida = []
        if sessao is not None and sessao.get("etapa") != ESCOLHENDO_CORRECAO:
            saida.append(self._envio(chat_id, MSG_DESCARTADO))
        if len(reports) == 1:
            return saida + self._carregar_correcao(uid, chat_id, reports[0], [mensagem_id], agora)
        ids = (sessao or {}).get("mensagem_ids") if sessao and sessao.get("etapa") == ESCOLHENDO_CORRECAO else None
        nova = {
            "etapa": ESCOLHENDO_CORRECAO,
            "candidatos": [r["id"] for r in reports],
            "data_referencia": hoje,
            "iniciado_em": tempo.iso(agora),
            "mensagem_ids": ids or [mensagem_id],
            "versao": self.campos.versao,
        }
        self._salvar(uid, nova, agora)
        return saida + [self._lista_correcao(chat_id, reports)]

    def _lista_correcao(self, chat_id, reports) -> Envio:
        tz = tempo.fuso(self.config.fuso)
        linhas = []
        for i, r in enumerate(reports, start=1):
            nota = ((r["valores"].get("nota") or "").strip())
            rotulo = f"NOTA {nota}" if nota else "sem NOTA"
            hora = datetime.fromisoformat(r["enviado_em"]).astimezone(tz)
            linhas.append(f"{i}. {rotulo} — {hora.hour:02d}:{hora.minute:02d}")
        linhas += ["", MSG_ESCOLHER_CORRECAO]
        nums = [str(i) for i in range(1, len(reports) + 1)]
        teclado = [nums[i:i + 4] for i in range(0, len(nums), 4)]
        return Envio(chat_id=chat_id, texto="\n".join(linhas), teclado=teclado)

    def _escolher_correcao(self, uid, chat_id, texto, sessao, agora) -> list[Envio]:
        hoje = agora.date().isoformat()
        reports = {r["id"]: r for r in self._reports_de_hoje(uid, hoje)}
        candidatos = [reports[i] for i in sessao.get("candidatos", []) if i in reports]
        if texto.isdigit() and texto.isascii() and 1 <= int(texto) <= len(candidatos):
            return self._carregar_correcao(uid, chat_id, candidatos[int(texto) - 1],
                                           sessao.get("mensagem_ids") or [], agora)
        if not candidatos:
            self.banco.apagar_sessao(uid)
            return [Envio(chat_id=chat_id, texto=MSG_SEM_REPORT_HOJE, remover_teclado=True)]
        sessao["candidatos"] = [r["id"] for r in candidatos]
        self._salvar(uid, sessao, agora)
        return [self._lista_correcao(chat_id, candidatos)]

    def _carregar_correcao(self, uid, chat_id, anterior, mensagem_ids, agora) -> list[Envio]:
        nova = {
            "etapa": CONFIRMANDO,
            "modo": anterior["modo"],
            "indice": 0,
            "valores": dict(anterior["valores"]),
            "texto_nao_reconhecido": anterior.get("texto_nao_reconhecido") or "",
            # A versão nova mantém a data de referência e o início do original (R20, R22).
            "data_referencia": anterior["data_referencia"],
            "iniciado_em": anterior["iniciado_em"],
            "substitui_id": anterior["id"],
            "mensagem_ids": list(mensagem_ids),
            "campo_em_edicao": None,
            "versao": self.campos.versao,
        }
        self._salvar(uid, nova, agora)
        return [self._resumo(chat_id, nova)]

    def _voltar(self, uid, chat_id, sessao, agora) -> list[Envio]:
        if sessao["etapa"] == PERGUNTANDO:
            sessao["indice"] = max(0, sessao["indice"] - 1)
        elif sessao["etapa"] == EDITANDO_CAMPO:
            sessao["etapa"] = CONFIRMANDO
            sessao["campo_em_edicao"] = None
        self._salvar(uid, sessao, agora)
        return self._passo_atual(uid, chat_id, sessao)

    # --- texto -------------------------------------------------------------
    def _texto_sem_sessao(self, uid, chat_id, texto, mensagem_id, agora) -> list[Envio]:
        if self._permite_formulario() and tem_rotulo(texto, self.campos):
            # Formulário colado sem /formulario: já vai para a confirmação.
            sessao = self._nova_sessao(MODO_FORMULARIO, agora, mensagem_id)
            return self._receber_formulario(uid, chat_id, texto, sessao, agora)
        return [self._envio(chat_id, self._ajuda_curta())]

    def _texto_na_sessao(self, uid, chat_id, texto, sessao, agora) -> list[Envio]:
        etapa = sessao["etapa"]
        if etapa in (PERGUNTANDO, EDITANDO_CAMPO):
            limpo = texto.strip()
            if limpo.lower() in PALAVRAS_PULAR:
                return self._resposta_campo(uid, chat_id, "", sessao, agora)
            if etapa == PERGUNTANDO and limpo.lower() == BOTAO_REPETIR.lower():
                campo = self.campos.lista[sessao["indice"]]
                anterior = self._valor_anterior(uid, campo.chave)
                if not anterior:
                    self._salvar(uid, sessao, agora)
                    return [self._envio(chat_id, MSG_SEM_ANTERIOR),
                            self._pergunta(uid, chat_id, sessao)]
                return self._resposta_campo(uid, chat_id, anterior, sessao, agora)
            return self._resposta_campo(uid, chat_id, limpo, sessao, agora)
        if etapa == AGUARDANDO_FORMULARIO:
            return self._receber_formulario(uid, chat_id, texto, sessao, agora)
        if etapa == ESCOLHENDO_CORRECAO:
            return self._escolher_correcao(uid, chat_id, texto.strip(), sessao, agora)
        if etapa == CONFIRMANDO:
            return self._na_confirmacao(uid, chat_id, texto.strip(), sessao, agora)
        # Etapa desconhecida (estado corrompido): recomeça sem perder a sessão bruta.
        self.banco.apagar_sessao(uid)
        return [self._envio(chat_id, self._ajuda_curta())]

    def _resposta_campo(self, uid, chat_id, valor, sessao, agora) -> list[Envio]:
        if sessao["etapa"] == EDITANDO_CAMPO:
            sessao["valores"][sessao["campo_em_edicao"]] = valor
            sessao["campo_em_edicao"] = None
            sessao["etapa"] = CONFIRMANDO
            self._salvar(uid, sessao, agora)
            return [self._resumo(chat_id, sessao)]
        campo = self.campos.lista[sessao["indice"]]
        sessao["valores"][campo.chave] = valor
        sessao["indice"] += 1
        if sessao["indice"] >= len(self.campos.lista):
            sessao["etapa"] = CONFIRMANDO
            self._salvar(uid, sessao, agora)
            return [self._resumo(chat_id, sessao)]
        self._salvar(uid, sessao, agora)
        return [self._pergunta(uid, chat_id, sessao)]

    def _receber_formulario(self, uid, chat_id, texto, sessao, agora) -> list[Envio]:
        valores, nao_reconhecido = interpretar(texto, self.campos)
        sessao["valores"] = valores
        sessao["texto_nao_reconhecido"] = nao_reconhecido
        sessao["etapa"] = CONFIRMANDO
        self._salvar(uid, sessao, agora)
        return [self._resumo(chat_id, sessao)]

    def _na_confirmacao(self, uid, chat_id, texto, sessao, agora) -> list[Envio]:
        baixo = texto.lower()
        if baixo in PALAVRAS_CONFIRMAR:
            return self._gravar(uid, chat_id, sessao, agora)
        if baixo in PALAVRAS_CANCELAR:
            return self._cancelar(uid, chat_id, sessao)
        n = len(self.campos.lista)
        if texto.isdigit() and texto.isascii() and 1 <= int(texto) <= n:
            campo = self.campos.lista[int(texto) - 1]
            sessao["etapa"] = EDITANDO_CAMPO
            sessao["campo_em_edicao"] = campo.chave
            self._salvar(uid, sessao, agora)
            return [Envio(chat_id=chat_id, texto=campo.pergunta, teclado=[[BOTAO_PULAR]])]
        self._salvar(uid, sessao, agora)
        return [self._envio(chat_id, MSG_NAO_ENTENDI.format(n=n)), self._resumo(chat_id, sessao)]

    # --- gravação ----------------------------------------------------------
    def _gravar(self, uid, chat_id, sessao, agora) -> list[Envio]:
        # Todas as chaves ativas, vazias como '' (R21); chaves de fora da
        # configuração atual (report corrigido de versão antiga) são mantidas.
        valores = {c.chave: sessao["valores"].get(c.chave, "") for c in self.campos.lista}
        for chave, valor in sessao["valores"].items():
            valores.setdefault(chave, valor)
        try:
            novo_id = self.banco.gravar_report(
                uid,
                sessao["data_referencia"],
                sessao["iniciado_em"],
                tempo.iso(agora),
                sessao["modo"],
                self.campos.versao,
                valores,
                texto_nao_reconhecido=sessao.get("texto_nao_reconhecido") or None,
                substitui_id=sessao.get("substitui_id"),
                mensagem_ids=sessao.get("mensagem_ids") or [],
            )
        except ErroBanco as e:
            # Nunca loga o texto do report; a mensagem do ErroBanco só tem ids.
            log.error("gravar_report recusado para o usuário %s: %s", uid, e)
            if "já foi substituído" in str(e):
                self.banco.apagar_sessao(uid)
                return [Envio(chat_id=chat_id, texto=MSG_JA_CORRIGIDO, remover_teclado=True)]
            return [Envio(chat_id=chat_id, texto=MSG_ERRO_GRAVAR)]
        self.banco.apagar_sessao(uid)
        data_txt = tempo.fmt_data(date.fromisoformat(sessao["data_referencia"]))
        return [Envio(
            chat_id=chat_id,
            texto=self.campos.mensagem("enviado") + f" (nº {novo_id}, data {data_txt})",
            remover_teclado=True,
        )]

    # --- mensagens de saída -----------------------------------------------
    def _envio(self, chat_id, texto) -> Envio:
        return Envio(chat_id=chat_id, texto=texto)

    def _salvar(self, uid, sessao, agora) -> None:
        sessao["atualizado_em"] = tempo.iso(agora)
        self.banco.gravar_sessao(uid, sessao, tempo.iso(agora))

    def _valor_anterior(self, uid, chave) -> str:
        ultimo = self.banco.ultimo_report(uid)
        if not ultimo:
            return ""
        valor = ultimo["valores"].get(chave) or ""
        return valor if valor.strip() else ""

    def _pergunta(self, uid, chat_id, sessao) -> Envio:
        campo = self.campos.lista[sessao["indice"]]
        teclado = [[BOTAO_PULAR]]
        if self._valor_anterior(uid, campo.chave):
            teclado.append([BOTAO_REPETIR])
        return Envio(chat_id=chat_id, texto=campo.pergunta, teclado=teclado)

    def _resumo(self, chat_id, sessao) -> Envio:
        data_txt = tempo.fmt_data(date.fromisoformat(sessao["data_referencia"]))
        if sessao.get("substitui_id"):
            titulo = f"Correção do report nº {sessao['substitui_id']} (data {data_txt}). Confira:"
        else:
            titulo = f"Confira o report (data {data_txt}):"
        linhas = [titulo]
        valores = sessao["valores"]
        for i, campo in enumerate(self.campos.lista, start=1):
            valor = (valores.get(campo.chave) or "").strip()
            linhas.append(f"{i}. {campo.rotulo}: {valor if valor else '—'}")
        nao_rec = (sessao.get("texto_nao_reconhecido") or "").strip()
        if nao_rec:
            linhas.append("")
            linhas.append(f"Texto não reconhecido: {nao_rec}")
        if sessao.get("modo") == MODO_FORMULARIO and sessao.get("substitui_id") is None:
            linhas.append("")
            linhas.append(MSG_AVISO_FORMULARIO)
        linhas.append("")
        linhas.append(MSG_INSTRUCAO_CONFIRMAR)
        return Envio(chat_id=chat_id, texto="\n".join(linhas),
                     teclado=[[BOTAO_CONFIRMAR], [BOTAO_CANCELAR]])

    def _passo_atual(self, uid, chat_id, sessao) -> list[Envio]:
        """Repete o que o bot espera do usuário na etapa atual."""
        etapa = sessao["etapa"]
        if etapa == PERGUNTANDO:
            return [self._pergunta(uid, chat_id, sessao)]
        if etapa == AGUARDANDO_FORMULARIO:
            return [self._envio(chat_id, gerar_modelo(self.campos))]
        if etapa == ESCOLHENDO_CORRECAO:
            reports = [r for r in map(self.banco.report, sessao.get("candidatos", [])) if r]
            return [self._lista_correcao(chat_id, reports)]
        if etapa == EDITANDO_CAMPO:
            campo = next((c for c in self.campos.lista if c.chave == sessao["campo_em_edicao"]), None)
            if campo is not None:
                return [Envio(chat_id=chat_id, texto=campo.pergunta, teclado=[[BOTAO_PULAR]])]
            sessao["etapa"] = CONFIRMANDO
        return [self._resumo(chat_id, sessao)]
