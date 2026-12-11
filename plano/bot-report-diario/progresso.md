# Progresso — bot de report diário

## 2026-12-09 T02 — verificado (executor-leve/haiku)
Esqueleto, Envio, testar.py; 3 testes OK.

## 2026-12-09 T04 — verificado (executor-leve/haiku)
campos.json com 15 campos; campos.py com validacoes; 18 testes.

## 2026-12-09 T03, T06 verificados; T05 REPROVADO (correcoes encadeadas)

## 2026-12-09 T05 — verificado apos correcao

## 2026-12-09 T13 — verificado

## 2026-12-09 T07 — verificado (limitacao: rotulo desconhecido anexa ao campo anterior)

## 2026-12-09 T09 — verificado; achados de integracao repassados a T10 e T12

## 2026-12-09 T08 — verificado apos correcao (injecao de formula neutralizada)

## 2026-12-09 T11 — verificado; T10 aguarda decisao P25 (data do report apos meia-noite)

## 2026-12-10 T10 — verificado (executor/opus; verificador/sonnet)
- Arquivos: bot-report-diario/botreport/conversa.py, bot-report-diario/testes/test_conversa.py (novos).
- Evidência: `python bot-report-diario/testar.py test_conversa` → 21 testes OK; suíte completa 134 OK, exit 0. Os 12 casos + integração agenda/sessão mapeados a testes com as asserções exigidas.
- Decisões do executor a confirmar com o usuário: upsert_usuario não é chamado em edited_message/grupo/bot; modo 'aberta' responde "Envie /start para começar." a não-/start; /corrigir mantém data_referencia e iniciado_em do original.
- Aprendizados: chave de sessão é `iniciado_em` (test_agenda usa `iniciada_em`, mas agenda só lê `data_referencia`); resumo pode passar de 4096 caracteres → dividir no app (T12); `/cmd@OutroBot` aceito como `/cmd` → filtrar na T12. BAIXA pendente: ErroBanco genérico em gravar_report (conversa.py ~386).

## 2026-12-10 T12 — verificado (executor/sonnet; verificador/haiku)
- Arquivos: bot-report-diario/botreport/app.py, bot_report.py, testes/test_app.py (novos); conversa.py (ErroBanco de gravar_report: log + mensagem genérica, sessão mantida) + teste.
- Evidência: testar.py 155 OK EXIT 0; `bot_report.py --verificar --env .env.exemplo --sem-token` EXIT 0, token não impresso.
- Decisão: registrar_lembrete só após envio aceito (banco.lembrete_enviado ignora a coluna ok); falhas com backoff em memória.
- BAIXA abertas: partida não usa retry_after em 429 e não trata exceções genéricas; Ctrl+C aguarda o long-polling (~35 s); 401 encerra com código 1. Orquestrador moveu o `if __name__` de test_conversa.py para o fim.

## 2026-12-10 T15 — verificado (executor/sonnet; conferido pelo orquestrador)
- Arquivos: bot-report-diario/empacotar.py, testes/test_entrega.py (novos).
- Evidência: test_entrega 7 OK EXIT 0; `empacotar.py --zip` → 38 arquivos, sem .env/dados/backups; `--pasta` em destino limpo OK; destino com dados/ → "Recusado…" EXIT 1; dist/ ignorado.
- Não testado: --com-wheelhouse. Reempacotar depois da T14/T16 para incluir servico/ e LEIAME.md.

## 2026-12-10 T14 — verificado (executor/opus; verificador/sonnet)
- Arquivos: bot-report-diario/servico/{windows/instalar_servico.ps1, windows/remover_servico.ps1, windows/iniciar_bot.cmd, linux/bot-report-diario.service, linux/instalar_servico.sh, linux/remover_servico.sh, .gitattributes}, testes/test_servico.py.
- Evidência: test_servico 15 OK (Parser PS e bash -n reais, cópia Linux testada em pasta temporária); suíte 177 OK. Único rm é da unidade .service.
- Desvios aceitos: vigia de 5 min no Windows; enable+restart no Linux; .gitattributes por causa de core.autocrlf=true.
- Aprendizado: com core.autocrlf=true os .sh viram CRLF no checkout → .gitattributes eol=lf obrigatório. Instalação real fica para a T18 (passos no relatório do verificador).

## 2026-12-10 T16 — verificado (executor/sonnet; conferido pelo orquestrador)
- Arquivo: bot-report-diario/LEIAME.md (13 seções).
- Evidência: checagem mecânica das opções --x e variáveis contra o código; testar.py 177 OK.
- Conflitos spec×código seguiram o código (ADMIN_IDS provisório; formas de pular; instalador Linux). Itens escritos sem fonte no repo: cmdlets Disable/Enable-ScheduledTask na restauração, apagar -wal/-shm, /revoke do BotFather.

## 2026-12-10 Revisão final frente B — opus APROVADO com ressalvas; Copilot REJECT → 8 correções aplicadas (executor/sonnet)
- Copilot (GPT, somente leitura): HIGH offset avança após erro de tratamento (mantido por decisão: evita laço de update venenoso; bruta guardada pela R23) → agora o usuário recebe "Não consegui processar…"; MED versão de campos na sessão; MED variantes de .env no pacote; MED HTTPS_PROXY no .env ignorado.
- Opus: MED proxy; MED sudo no Linux criaria arquivos root em dados/; MED instalador sobrescrevia campos.json; MED admin sem lembrete; MED /corrigir só o último de hoje; BAIXA sessão sem expiração, log R24, laço de reinício.
- Correções: sessão guarda versao (descarta se mudou); empacotar exclui .env*; proxy do .env exportado para os.environ; LEIAME usa sudo -u botreport; instalador preserva campos.json (.novo); aviso ao usuário em erro de tratamento; RestartPreventExitStatus=1 2 3; log INFO de lembrete perdido (meta lembrete_perdido_data).
- Evidência (orquestrador): testar.py 187 OK EXIT 0; --verificar EXIT 0; zip só com .env.exemplo.
- Decisões do usuário em 10/12/2026: /corrigir deve listar os reports de hoje para escolher; sessão expira após 12 h sem atividade; aceitos os preenchimentos da T10 (upsert não em editada/grupo; "Envie /start para começar."). Admin × lembrete: aguardando esclarecimento ("reports temporários").

## 2026-12-10 Decisões D23 implementadas (executor/sonnet; conferido pelo orquestrador)
- /corrigir lista os reports vigentes de hoje quando há mais de um (etapa escolhendo_correcao); sessão expira após 12 h sem atividade (tempo.sessao_expirada; agenda ignora sessão expirada). LEIAME seção 7 e PRD D23 atualizados.
- Evidência: testar.py 196 OK EXIT 0.

## 2026-12-10 T24 — feito (copilot/auto)
- Arquivos: bot-report-diario/botreport/config.py, bot-report-diario/botreport/conversa.py, bot-report-diario/.env.exemplo, bot-report-diario/LEIAME.md, testes de configuração/conversa, PRD.md D24.
- Mudança: `PILOTO=sim/não`; com `não`, administrador não inicia, corrige nem continua report, mas mantém os comandos administrativos.
- Evidência: testes focados (config 18 OK, conversa 34 OK), suíte completa 198 OK (6 ignorados), `--verificar --sem-token` exit 0, `empacotar.py --zip` gerou 47 arquivos.
- Não verificado: Telegram real e instalação/serviço real.
