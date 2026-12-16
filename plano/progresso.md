# Progresso

## 2026-12-09 T01 — verificado (executor-leve/haiku)
Branch feat/f1-prototipo-execucao criada da main; mudanças não commitadas levadas junto.

## 2026-12-09 T03 — verificado (executor-leve/haiku)
SheetJS 0.20.3 em web/vendor/sheetjs; SHA-256 cc015130...6f41 confere; Apache-2.0.

## 2026-12-09 T02 — verificado com ressalva (executor/sonnet)
Estrutura, tokens, 9 seções, 22 scripts OK. Console do navegador adiado para T11.

## 2026-12-09 T07 — verificado (executor/sonnet)
17 testes Node ok. Divergência no PRD R11: exemplo de semana (08–14/12) x regra segunda–domingo; decidir com o responsável.

## 2026-12-09 T04 — verificado (executor/sonnet)
Gerador com semente fixa; 773 linhas; SHA-256 estável.

## 2026-12-09 T09 — verificado (executor-leve/haiku, 1 ajuste)
Estado na URL; ini/fim só com p=pers; validação de datas; 9 testes ok.

## 2026-12-09 T06 — verificado (executor-leve/haiku)
PAINEL.dados.carregar com ?simular; sem fetch. ?simular via URL a testar na T11.

## 2026-12-09 T05 — verificado (executor/opus)
Gabarito de 12 cenarios; contagem manual de ontem confere (30/26/1/2/1; 86,7% e 96,7%). Pendente: decisao sobre Aguardando na Aderencia.

## 2026-12-09 T08 — verificado (executor/sonnet)
metricas.js = gabarito nos 12 cenarios, sem divergencia.

## 2026-12-09 T10 — verificado (executor/sonnet, 1 ajuste)
App, filtros, cabecalho e estados. Cliques/Voltar ficam para T11.

## 2026-12-09 T11 — verificado (executor/sonnet)
navegador.py, conferir_tela.py, conferir_interacao.py. Secoes sem dados = NAO IMPLEMENTADO.

## 2026-12-09 T12, T15, T17 verificados; T13 volta (legibilidade do eixo no celular)

## 2026-12-09 T13 — verificado apos correcao (eixo 10,1 px a 390 px)

## 2026-12-09 T16 — verificado

## 2026-12-09 T18 — verificado

## 2026-12-09 T14 — verificado; foco por teclado apos render vai para T20 (correcao central)

## 2026-12-09 T19 — verificado; 12 problemas visuais seguem para T20

## 2026-12-09 plano: criada T20b (a11y/robustez) em paralelo a T20; T21 depende das duas

## 2026-12-10 T20b — verificado (executor/sonnet; verificador/haiku + orquestrador)
- Itens 1–6 já estavam implementados no commit "inicio F1"; só scripts/conferir_interacao.py mudou nesta sessão.
- 1ª verificação REPROVADA: t_observers não instalava o contador (antes None, depois None) e havia checar(..., True) fixo. Corrigido; teste provado contra regressão (observer reintroduzido → antes 1, depois 8 → FALHOU; revertido).
- Evidência: grep MutationObserver web/js → nada; conferir_interacao 58 OK EXIT=0; node --test testes/js/ 56/56; conferir_tela 99 OK.
- Aprendizado: addScriptToEvaluateOnNewDocument só vale para documentos novos; troca de hash não recarrega. Registrar antes da primeira navegação.

## 2026-12-10 T20 — verificado (executor/sonnet; verificador/haiku + orquestrador)
- Arquivos: web/estilo.css, web/css/{layout,indicadores,graficos,tabelas}.css, web/js/graficos.js, web/js/secoes/{status_dia,motivos}.js.
- 1ª verificação REPROVADA (texto "Nenhuma linha." cortado em 390); corrigido em tabelas.css. Extras: contraste dos chips no tema escuro, grade de 768 sem buraco, rótulos de motivo inteiros.
- Evidência: capturar_telas 30 capturas 0 falha; conferir_tela 99 OK; conferir_interacao 58 OK; node 56/56; capturas olhadas pelo orquestrador.
- Pendente menor: cortar() ainda corta motivos com mais de ~35 caracteres (dados reais podem ter); contraste não medido por ferramenta exceto chips.

## 2026-12-10 T21 — verificado (executor-leve/haiku; conferido pelo orquestrador)
- Arquivos: scripts/verificar_f1.py (novo), AGENTS.md (só Comandos), web/LEIAME.md (novo).
- Evidência: `python scripts/verificar_f1.py` → RESUMO "F1 verificada: 8 passos + checagem web/ OK", EXIT 0 (rodado pelo orquestrador).
- Atenção: o passo g regrava plano/visual/capturas/.

## 2026-12-10 Revisão final F1 — opus APROVADO com ressalvas; Copilot INCOMPLETE → 5 correções (executor/sonnet; conferido pelo orquestrador)
- Correções: verificar_f1.py inclui conferir_interacao (9 passos); exportação usa o ctx validado (não lê DADOS_FICTICIOS nem hash cru); aba Filtros do XLSX registra a busca; rótulos de motivo quebram em 2 linhas (teste com 49 caracteres); motivos/aderência re-renderizam ao cruzar breakpoint (matchMedia registrado 1x).
- Evidência: `python scripts/verificar_f1.py` → "9 passos + checagem web/ OK" EXIT 0 (orquestrador); node 62/62.
- Para a F2 (registrar no contrato): formato.dataHora depende de '-03:00' na string; metricas conta status desconhecido em Programadas sem coluna.
- T22 aguardando o usuário. Decidir no aceite: P4 (Aguardando no denominador da Aderência derruba a semana corrente para 50%) e R11.
- Checklist do aceite: abrir web/execucao.html; conferir topo, indicadores (98/49/8/7/2, 50,0%, 98,0%), totais da tabela = cartões, motivos somam 7, pendentes 9; períodos (incl. De > Até invertendo); filtro Fiscal 2 + barra Chuva → 10 não executadas; cliques filtram e desfazem; EQ 24 "Sem fiscal"; detalhe da obra (Esc fecha); fora da programação (2); exportar CSV/XLSX com busca e ordenação; tema e 390 px; ?simular=carregando|erro|vazio; nomes de status e motivos; registrar pedidos em docs/pedidos-de-alteracao.md.

## 11/12/2026 (experimento visual e respostas do responsável ao aceite da F1)
- Branch `feat/f1-experimento-visual-gauge` (PR em rascunho → `feat/f1-prototipo-execucao`): visual novo (D19), menu lateral com ilha animada, telas Obras e Ranking, gráfico de linhas Programadas × Executadas, paleta única em `web/css/paleta.css`.
- Respostas do responsável (PRD D20): Aguardando fora do denominador da Aderência; período anterior só com dias com atividade; "Sem retorno" extinto (vira Não executada, motivo "Sem justificativa"); filtro de equipe depende do fiscal. Cálculo de referência, dados fictícios, JS e testes atualizados (conferir_tela 123 OK, conferir_interacao 77 OK, node 67 OK).
- Pendente: `plano/visual/capturas/` (versionadas) estão com o visual antigo; regenerar com `python scripts/verificar_f1.py` (regrava as capturas) quando o responsável confirmar. Aceite da T22 segue com o responsável.
- **11/12/2026 — ACEITE DA F1 (T22 verificada).** Dado pelo responsável após revisar o protótipo, as capturas regeneradas (`plano/visual/capturas/`) e as decisões D19 e D20. `verificar_f1.py`: 9 passos + checagem de `web/` OK (exit 0). Pedidos PA-001 e PA-004 feitos; **PA-002** (regras do ranking) e **PA-003** (município, dias restantes e % de conclusão da tela Obras) seguem abertos e vão para a F2. Merge da `feat/f1-prototipo-execucao` na `main` por conta do responsável (D18); a F2 só começa depois.
- Antes de iniciar a F2: conferir as *Perguntas em aberto* do PRD das quais ela depende (AGENTS.md › Regras) e a decisão de hospedagem/Supabase (P5, P6).

## 14/12/2026 — Plano da F2 (arquiteto)
- Plano da F1 arquivado em `plano/arquivo/2026-12-11-feat-f1-prototipo-execucao/` (git mv). Novo `plano/plano.json` e `plano/PLANO.md` na branch `feat/f2-base-programacao-real`: 26 tarefas (2 G, 17 M, 7 P; dsh 7, Claude 13, usuário 6).
- PRD: F2 ganhou exemplos de D26/D27, premissas provisórias do plano, contrato da sincronização (API, funções, códigos de erro, variáveis), tabela `sincronizacao_erros`, views `v_painel_meta`/`v_painel_equipes`, `fn_execucao_programacao(ref)`, P17 (linhas repetidas).
- Conferido nas fontes em 14/12/2026: cabeçalho do template na linha 2 com "DESCRIÇÃO " e "LOCALIDADE " com espaço no fim; `equipes.xlsx` com 21 linhas e as colunas listadas na T09; `public.equipes` do painel de metas (colunas pelas migrações dele); sem Postgres/Docker/openpyxl na máquina.
- Em aberto antes do aceite: P1 (cancelamento, T20) e P17.

## 15/12/2026 — T19 verificada
- Criado scripts/verificar_f2.py (passos da F1 + testes banco/api/apps-script, unittest, fixture PA-002/003, checagens h1 segredos, h2 URLs em web/, h3 config.js/.env fora do git); verificar_f1.py só delega. AGENTS.md (bloco Comandos), web/LEIAME.md e supabase/LEIAME.md atualizados.
- Evidência: `python scripts/verificar_f2.py` -> 'F2 verificada: 15 passos OK' EXIT 0.
- Próximo: T21 (usuário aplica as migrações no Supabase).
