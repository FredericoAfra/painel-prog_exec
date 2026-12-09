# Plano — F8: Bot de report diário (experimental, trilha paralela)

**Objetivo:** pasta autocontida `bot-report-diario/`, copiável para pendrive, com um bot do Telegram que coleta o report diário. O usuário inicia o report por comando a qualquer hora, um por NOTA, e às 18:00 (America/Belem, configurável) o bot lembra só quem ainda não reportou no dia (D22). O report tem 15 campos em texto livre, nenhum obrigatório, em modo perguntas ou formulário configuráveis. Os dados ficam em SQLite local, com exportação CSV, backup, serviço de inicialização (Windows e Linux), LEIAME e script de teste. `python bot-report-diario/testar.py` deve sair com código 0 sem internet.

**Branch:** `feat/bot-report-diario` (worktree `painel-prog_exec-bot`). Exceção autorizada à regra "uma fase por vez" (`PRD.md` D19). Não tocar no diretório `painel-prog_exec` (F1 em outra branch), não fazer commit na `main`, não fazer push.

**PRD desta entrega:** `PRD.md` › *Funcionalidades › F8*, um bloco autocontido logo após a F7 com as regras R20–R25, as decisões D19–D22, as perguntas P20–P25 (P21 e P22 respondidas em 09/12/2026) e o glossário. O bloco fica separado para não colidir com as edições da F1 no merge; ao integrar, as linhas vão para as seções gerais.

**Verificação geral:**
```
python bot-report-diario/testar.py
python bot-report-diario/bot_report.py --verificar --env bot-report-diario/.env.exemplo --sem-token
```
O teste não usa rede nem pacotes externos. O Telegram real e o servidor são conferidos pelo usuário em T17–T19.

## Premissas provisórias (confirmáveis; P20, P23–P25)
| # | Premissa | Alternativa descartada (por quê) |
|---|---|---|
| A1 | Python ≥ 3.10 **só com a biblioteca padrão** (urllib, sqlite3, json, zoneinfo), sem pip e sem wheelhouse | python-telegram-bot 22.8 (PyPI em 09/12/2026, LGPL-3.0-only, Python ≥ 3.10): exige httpx e, para agendar, APScheduler, o que obrigaria a levar wheelhouse e cuidar de versões no pendrive |
| A2 | *Long-polling* (`getUpdates`), numa só thread; lembretes conferidos a cada ciclo (≤ 25 s) | Webhook: exige URL pública com HTTPS |
| A3 | Bot **novo e separado** do bot da F3 | Mesmo token: o webhook da F3 bloqueia o `getUpdates` (Bot API) e dois leitores dão conflito 409 |
| A4 | Conversa **privada** com cada usuário; o usuário manda /start uma vez | Grupo: perguntas campo a campo de várias pessoas se misturam; e o Telegram não deixa o bot iniciar conversa privada com quem nunca mandou /start |
| A5 | SQLite local + CSV (`;`, UTF-8 com BOM) e **sem Supabase** | Supabase: fora do escopo da etapa; exige rede e chaves |
| A6 | Modos `perguntas`, `formulario` ou `ambos` (padrão) no `.env`; campos (ordem, rótulos, perguntas, apelidos, ativo), textos das mensagens e **nomes dos comandos de início** (padrão `/report` e `/novo` → perguntas; `/formulario` → formulário) em `campos.json`, com `versao` gravada em cada report | — |
| A7 | "pular" deixa o campo vazio; report todo vazio é gravado se confirmado; sem validação de KM ou hora (R21) | Validar formato: o pedido diz "tudo texto" |
| A8 | **Decidido (D22):** report iniciado por comando a qualquer hora e um por NOTA (vários por dia). **Premissa:** data = dia em que foi iniciado (R20), e o report feito depois da meia-noite fica com a data do início (P25); correção = versão nova | P25 b/c: perguntar "hoje ou ontem?" ou campo DATA |
| A9 | Lembrete às **18:00**, de segunda a sábado, **só para quem não tem report com data de hoje** nem report em andamento; se o bot estava fora do ar, envia ao voltar até 22:00. Repetição opcional (ex.: 20:00), **desligada por padrão**. Conta por usuário, não por equipe, porque EQUIPE é texto livre (R24). Texto padrão: "Boa tarde! Ainda não recebemos seu report de hoje (dd/mm/aaaa). Envie /report … ou /formulario … Faça um report para cada NOTA. Se não houve atividade hoje, ignore esta mensagem." | Lembrete para todos; repetição ligada por padrão (insistente demais para um teste) |
| A10 | Autorização por lista de IDs do Telegram, liberada pelo admin (`ADMIN_IDS` no `.env`) com /autorizar; modo `aberta` só para teste | Código de cadastro: mais passos para o usuário de campo |
| A11 | Serviço: Agendador de Tarefas no Windows (sem software extra) e systemd no Linux | NSSM: binário de terceiros para levar e manter |
| A12 | Backup diário automático às 23:30 (`sqlite3 backup` + `integrity_check`), mantido por 30 dias; token só no `.env`; dados pessoais só em `dados/` e nos backups (D21) | — |
| A13 | /exportar manda o CSV pelo Telegram **só** para os administradores | P24 |

## Tarefas
| id | título | tam. | agente / modelo | depende de |
|---|---|---|---|---|
| T01 | Branch `feat/bot-report-diario` (**dispensada**: já existe) | P | — | — |
| T02 | Esqueleto, tipo `Envio`, `testar.py` | P | executor-leve / haiku | T01 |
| T03 | Configuração `.env` e fuso (`config.py`, `tempo.py`, `.env.exemplo`) | M | executor / sonnet | T02 |
| T04 | `campos.json` (15 campos) e carregador | P | executor-leve / haiku | T02 |
| T05 | Banco SQLite (`banco.py`) | M | executor / sonnet | T02 |
| T06 | Cliente da Bot API (urllib) + Telegram falso | M | executor / sonnet | T02 |
| T07 | Modo formulário: gerar e interpretar | M | executor / sonnet | T04 |
| T08 | Exportação CSV e backup (`exportar.py`, `backup.py`) | M | executor / sonnet | T03, T04, T05 |
| T09 | Agenda: lembrete 18:00 só para quem não reportou, repetição, backup diário | M | executor / sonnet | T03, T04, T05 |
| T10 | Conversa: perguntas, formulário, confirmação, correção | **G** | executor / opus (high) | T03–T07 |
| T11 | Comandos de admin (/autorizar, /remover, /usuarios, /exportar) | M | executor / sonnet | T03, T05, T06, T08 |
| T12 | Laço principal e `bot_report.py` | M | executor / sonnet | T06, T08–T11 |
| T13 | `verificar_conexao.py` (Telegram real) | M | executor / sonnet | T03, T06 |
| T14 | Serviço: Agendador de Tarefas / systemd | **G** | executor / opus (high) | T12 |
| T15 | `empacotar.py` + teste de entrega (sem segredos, stdlib, 3.10) | M | executor / sonnet | T12 |
| T16 | `LEIAME.md` (instalação Windows/Linux, uso, backup, problemas) | M | executor / sonnet | T12–T15 |
| T17 | **Usuário:** criar o bot no BotFather e anotar os IDs de admin | P | usuário (`comUsuario`) | — |
| T18 | **Usuário:** instalar no servidor a partir do pendrive | P | usuário (`comUsuario`) | T16, T17 |
| T19 | **Usuário:** piloto com 2–3 pessoas e escolha do formato | P | usuário (`comUsuario`) | T18 |

**Esforço:** 6 P (3 delas são do usuário e 1 dispensada), 11 M, 2 G (T10 pela lógica central; T14 pelo risco no servidor real).

### Ondas de paralelismo (sem arquivos em comum)
1. T02 (e T17, pelo usuário, a qualquer momento)
2. T03, T04, T05, T06
3. T07, T08, T09, T13
4. T10, T11
5. T12
6. T14, T15
7. T16
8. T18 → T19 (usuário)

Cada tarefa cria o próprio `testes/test_<módulo>.py`. Só T02 mexe em `testar.py`.

## Riscos
- **Rede do servidor:** sem saída HTTPS para `api.telegram.org`, ou com proxy, o bot não funciona. O `HTTPS_PROXY` é suportado e o `verificar_conexao.py` mostra o diagnóstico (P23).
- **Adoção:** quem não mandar /start não recebe o lembrete (limite do Telegram). O LEIAME e o pedido de acesso automático ajudam.
- **Dados pessoais (LGPD):** nomes, matrículas e placas passam pelo Telegram e ficam no servidor e nos backups. O acesso à pasta deve ser restrito, e `test_entrega` barra token e dados no git e no zip.
- **Python no servidor:** só a versão ≥ 3.10 é garantida por `ast.parse(feature_version=(3,10))`. Não há execução real em 3.10 nesta máquina (local: 3.15), então a primeira execução real é a de T18.
- **Windows sem `tzdata`:** usa UTC−3 fixo para America/Belem (Belém não tem horário de verão).
- **Divergência com a F6:** a F8 pode criar hábitos ou formatos diferentes do bot da F6. Por isso é experimental (D20), e o resultado do piloto alimenta P8 e a etapa 1 da F6.
- **Report atrasado (P25):** quem reportar depois da meia-noite grava com a data do dia seguinte. O CSV mostra a hora de envio; se isso for comum, mudar R20 antes do piloto.
- **Lembrete por usuário:** dois membros da mesma equipe autorizados recebem lembretes independentes. Se o esperado for "por equipe", é preciso um vínculo usuário→equipe, como na F6.
- **Merge com a F1:** o PRD só ganhou um bloco novo entre a F7 e *Regras de negócio*, longe dos trechos que a F1 editou.

## Recomendação
P21 e P22 já foram respondidas (D22). Convém responder P23 antes de T18; P20, P24 e P25 podem ficar com as premissas. Depois, rodar `/ai-kit:executar` **supervisionado** por ondas. O modo autônomo também serviria até T16, porque tudo é local e verificável por `testar.py`, mas T10 e T14 (G) merecem revisão do `verificador` em opus. T17 pode ser feita pelo usuário já.
