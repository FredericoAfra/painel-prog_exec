# PRD — painel-prog_exec (Execução da Programação de Obras)

> **O que o produto é e deve fazer.** Fonte única para o `arquiteto` especificar e para o `verificador` conferir.
> Como trabalhar fica no `AGENTS.md`; tarefas e andamento em `plano/`.
> Cresce a cada funcionalidade confirmada. Decisões registradas aqui não são reabertas sem motivo novo.
> Origem: PRD de 08/12/2026, guardado sem alteração em `docs/PRD-original.md`.

## Problema e objetivo
Hoje a informação de execução de obras da ELINSA está espalhada em quatro lugares: a programação no Google Sheets, os reports no Telegram, os tempos de turno numa extração do sistema da empresa e a relação equipe–fiscal numa planilha Excel. Ninguém responde, por dia, semana e mês, se o que foi programado foi executado.

O sistema cruza as quatro fontes numa base única (Supabase) e responde:
- Quais obras programadas foram executadas, executadas em parte ou não executadas, e por qual motivo.
- Quais equipes e fiscais seguem a programação (aderência).
- Quais fiscais e equipes mais produziram na semana e no mês, em R$ e em itens executados.
- Como o tempo do turno foi gasto nas obras não executadas (deslocamento, execução, outros).

Princípio de produto: **um painel por pergunta**, não um painel único. Todos usam a mesma base e os mesmos filtros de período, fiscal e equipe.

Deu certo quando: os superiores aprovam o protótipo (F1) e, com dados reais, uma semana conferida à mão bate com o painel (F3).

## Usuários e uso
| Perfil | Quem | O que faz |
|---|---|---|
| leitor | Gestores e superiores | Consultam os painéis e exportam tabelas |
| contribuidor | Fiscais | Corrigem status e motivo das obras das suas equipes; tratam reports que o bot não entendeu |
| administrador | Responsável pelo sistema | Cadastros (equipes, fiscais, motivos, preços), importações e usuários |
| aprovador | Gestor ou coordenador de fiscais (D13) | Aprova ou recusa os pedidos de alteração da produção feitos pelos fiscais (F7) |

- Uso em computador e celular (web app responsivo; sem app nativo).
- O fiscal só edita registros das equipes que estavam sob sua responsabilidade **na data da obra** (R8).
- O que precisa ver primeiro: indicadores do período e a lista de obras não executadas e sem retorno.

## Fontes de dados
| Fonte | Dono | Acesso | Grão (1 linha = ?) | Atualização |
|---|---|---|---|---|
| Programação (Google Sheets) | Programação de obras | **Somente leitura**; Apps Script próprio copia para `programacao` | data × equipe × obra | a cada 15 min (sugestão) |
| Reports do Telegram (grupo) | Equipes de campo | Bot no grupo → função serverless → `telegram_mensagens` → leitor do modelo → `reports_execucao` | 1 mensagem = 1 report de obra (a confirmar com o modelo fixo) | tempo real |
| Base do sistema (tempos de turno) | Sistema da empresa | Tela de importação do arquivo extraído do site | equipe × dia (turno) | diária; formato a confirmar (F4) |
| Planilha de equipes (Excel) | Responsável do projeto | Importação inicial; depois telas de cadastro | equipe × fiscal × período de vigência | sob demanda |

Chaves comuns:
- **Equipe:** prefixo oficial. `equipe_alias` traduz cada forma como a equipe aparece numa fonte para o prefixo.
- **Obra:** código único, igual na programação e no report do Telegram (D3).

### Modelo de dados (alvo das F2–F5)
| Tabela | Conteúdo | Chave e regras |
|---|---|---|
| `equipes` | Prefixo oficial, polo ou cidade, ativa | Reaproveitar a do painel de metas, se servir (P5) |
| `fiscais` | Nome, contato, ativo | Nome único |
| `equipe_fiscal` | Equipe, fiscal, início, fim | Um fiscal vigente por equipe em cada data; troca fecha o período anterior (R8) |
| `equipe_alias` | Nome da equipe em cada fonte → prefixo oficial | Único por fonte e nome |
| `programacao` | Data, equipe, código da obra, demais colunas originais, aba e linha de origem | Única por (data, equipe, obra); linha que some da planilha recebe `removida_em` e não é apagada |
| `telegram_mensagens` | Mensagem bruta: id, grupo, autor, texto, data e hora, situação da leitura | Guarda tudo, inclusive o que o leitor não entendeu |
| `reports_execucao` | Data, equipe, obra, status informado, motivo, observação | Ligado à mensagem de origem; edição da mensagem atualiza o report |
| `report_itens` | Itens executados e quantidades de cada report | Base da produção (F5) |
| `motivos` | Lista fechada de motivos de não execução | Pode ser desativado; motivo já usado nunca é apagado |
| `correcoes` | Status e motivo ajustados por fiscal ou administrador, com justificativa | Prevalece sobre o report; guarda quem e quando |
| `precos_itens` | Item, unidade, preço unitário, vigência | Fonte a confirmar (F5) |
| `turnos` | Equipe, data, tempos de deslocamento, execução e outros | Colunas definidas na F4 |
| `sincronizacoes` | Cada cópia ou importação: início, fim, linhas, erros | Alimenta o "última atualização" |

View `v_execucao_programacao`: uma linha por obra programada (sem removidas), com status final, motivo, fiscal vigente na data e origem do status (correção, report ou automático). **Todos os indicadores do painel de execução saem dela.**

## Funcionalidades
<!-- Status: planejada | em andamento | entregue. Ordem obrigatória: uma por vez, só avança com o aceite da anterior pelo responsável (D2). -->

### F1 — Protótipo visual do Painel de Execução (planejada) — prioridade da gestão
- **O quê:** página navegável `execucao.html`, com dados fictícios num arquivo local e **sem banco**, para os superiores validarem layout e indicadores antes de qualquer integração. Mesmo visual do painel de metas (cores, fontes, claro e escuro). Seções e interações em *Telas e seções*.
- **Dados fictícios:** 4 semanas, 20 a 30 equipes, 5 fiscais, os 10 motivos. Distribuição aproximada: 70% Executadas, 8% Parciais, 15% Não executadas, 7% Sem retorno. Incluir 1 equipe sem fiscal e 3 obras fora da programação, obras programadas em vários dias e para mais de uma equipe, e Parciais dos dois tipos (com e sem programação posterior, D9). Se a amostra da programação chegar antes, usar as colunas reais (P1).
- **Exemplos:**
  - Filtro "Fiscal = F2" + clique no motivo "Chuva" → todos os indicadores, gráficos e tabelas mostram só obras de equipes do F2 com motivo Chuva; o total da tabela por equipe = Não executadas do indicador.
  - Período "semana" com 100 programadas, 70 executadas, 8 parciais, 15 não executadas, 7 sem retorno → Aderência 70,0% e Cobertura 93,0% (R4, R5).
  - Borda: filtro sem nenhuma obra → estado "sem dados no filtro", sem divisão por zero nem "NaN%".
  - Borda: a equipe sem fiscal aparece como "Sem fiscal", com alerta (R8).
- **Critérios de aceite:**
  - Todos os filtros e cliques que filtram funcionam com os dados fictícios.
  - Os números batem entre indicadores, gráficos e tabelas (cálculo de referência independente do JS, conforme o `AGENTS.md`).
  - Capturas em celular e desktop, temas claro e escuro, sem overflow; no celular, indicadores em 2 colunas e gráficos empilhados.
  - Estados de carregando, sem dados e erro existem e podem ser exibidos.
  - Nenhuma chamada ao Supabase; os dados entram por uma camada de dados única, que é a única coisa a trocar na F2.
  - Exportação CSV e XLSX das tabelas.
  - `comUsuario`: o responsável do projeto aprova layout e indicadores (D14), com os ajustes pedidos registrados em `docs/pedidos-de-alteracao.md` (template) e, se mudarem regra, em *Decisões*. A validação com os superiores fica a cargo do responsável.

### F2 — Base de dados e programação real (planejada)
- **O quê:** tabelas, view e RLS no Supabase (por migração versionada); importação da planilha de equipes para `equipes`, `fiscais` e `equipe_fiscal`; telas de cadastro com vigência; sincronização da programação por Apps Script independente (na conta que já tem leitura), que lê a planilha a cada 15 min e envia para uma função serverless, que grava no banco com a `service_role`; `equipe_alias` preenchida; o painel passa a mostrar as programadas reais, com status Aguardando ou Sem retorno até a F3.
- **Exemplos:**
  - Linha (10/12/2026, "EQ 05", obra 12345) na planilha → 1 linha em `programacao`; a próxima sincronização sem mudança não duplica.
  - Borda: a linha some da planilha → recebe `removida_em` e sai de Programadas, mas continua no banco.
  - Borda: o cabeçalho da planilha muda → a sincronização para sem gravar e registra o erro em `sincronizacoes`.
- **Critérios de aceite:** a programação de um mês bate linha a linha com a planilha; toda equipe programada tem fiscal vigente ou gera alerta; o registro de sincronizações aparece no painel.

### F3 — Bot do Telegram: painel prioritário completo (planejada)
- **O quê:** bot criado no BotFather, com modo de privacidade desativado (/setprivacy), no grupo; webhook em função serverless validado pelo token secreto no cabeçalho; a mensagem bruta é gravada antes de qualquer leitura; o leitor do modelo fixo extrai data, equipe, código da obra, status, motivo e itens; mensagem editada atualiza o report; fila de revisão (fora do modelo, obra ou equipe desconhecida); tela de correção do fiscal com justificativa; carga do histórico pelo export JSON do Telegram Desktop.
- **Exemplos:**
  - Report no modelo, "obra 12345 executada" → `reports_execucao` com status Executada; a obra programada passa de Sem retorno para Executada.
  - A mensagem é editada para "parcial" → o mesmo report vira Parcial (não cria outro).
  - Borda: texto fora do modelo → fica em `telegram_mensagens` e entra na fila de revisão; a obra segue Sem retorno.
- **Critérios de aceite:** pelo menos 95% dos reports no modelo lidos sem intervenção (meta sugerida); uma semana inteira conferida à mão contra o painel (`comUsuario`); nenhum token ou chave no código publicado.

### F4 — Tempos de turno (planejada)
- **O quê:** tela de importação do arquivo extraído do site, com validação de colunas e de duplicidade (reaproveitar a importação do painel de metas, se for a mesma extração — P11); Painel de Tempos com médias por equipe e por fiscal, destacando obras não executadas em turnos com muito deslocamento ou muito tempo em "outros".
- **Exemplos:** a definir com o formato do arquivo (P11). Borda: o mesmo arquivo importado duas vezes não duplica turnos.
- **Critérios de aceite:** os totais por equipe e dia batem com o sistema de origem.

### F5 — Produção e rankings (planejada)
- **O quê:** tabela de preços com vigência; produção em R$ e por item (R10); Painel de Produção com ranking de fiscais e equipes por semana e por mês, com a evolução no período; visões cruzadas aderência × produção por fiscal e motivos por fiscal ao longo dos meses.
- **Exemplos:** report com 3 un do item X, preço vigente de R$ 100,00 na data → produção de R$ 300,00 e 3 itens. Borda: o preço muda no meio do mês → cada report usa o preço vigente na sua data.
- **Critérios de aceite:** valores conferidos contra uma amostra de medição; os rankings semanal e mensal usam os mesmos filtros dos outros painéis.

### F6 — Bot interativo e adoção (planejada — trilha paralela, depois da F3)
- **O quê:** o bot conhece a programação do dia de cada equipe e mostra as obras em botões (obra → status → motivo da lista fechada; itens por botões ou campo curto); ao concluir, publica no grupo a mesma mensagem do modelo fixo; vínculo único usuário do Telegram → equipe por código de cadastro; lembrete para equipe com obra programada e sem report até o horário definido; grava direto no Supabase. O modelo fixo digitado continua aceito para sempre (plano B), e o leitor da F3 continua lendo o grupo.
- **Etapas (o critério manda, não o calendário):**
  1. Desenho com 2–3 encarregados e 1 fiscal → avança quando reportar pelo bot for mais rápido que digitar.
  2. Piloto com 2–3 equipes de um fiscal padrinho, voluntário → avança com ≥ 90% dos reports pelo bot por 4 semanas seguidas, sem perda.
  3. Expansão por fiscal, com o mesmo critério.
  4. Convivência: o painel mostra a origem de cada report.
  5. Virada por decisão da gestão.
- **Apoio à adoção:** guia de 1 página e vídeo de até 2 min; comando /ajuda e uma pessoa de suporte; painel de adoção (% de reports pelo bot por equipe e fiscal, semana a semana).
- **Critérios de aceite:** os das etapas acima. Estimativa: 3 a 6 meses do piloto à virada.
- **Riscos:** resistência (piloto voluntário, padrinho, modelo antigo aceito); sinal fraco (botões exigem sinal na hora, então o plano B digitado não sai); celular compartilhado (vínculo por usuário, troca feita pelo administrador).

### F7 — Solicitação de alteração da produção pelo fiscal via Telegram (planejada — depois da F3; escopo em P13)
- **O quê:** bot em que o fiscal solicita a alteração da **produção** (itens e quantidades que a equipe executou numa obra num dia), informando **código da equipe** e **código do projeto (obra)**. A solicitação fica registrada (quem pediu, quando, valor antes e depois). Quem aprova e se o bot aplica na hora: P13.
- **Critérios de aceite:** a definir com P13; toda solicitação e seu tratamento ficam auditados (requisito de auditoria).

### F8 — Bot de report diário (experimental — trilha paralela, branch `feat/bot-report-diario`)
<!-- Bloco autocontido da F8: funcionalidade, regras (R20+), decisões (D19+), perguntas (P20+) e glossário ficam aqui para não colidir com a F1 no merge. Ao integrar na main, mover as linhas para as seções gerais. -->
- **O quê:** bot do Telegram, em conversa **privada** com cada usuário autorizado, que coleta o report diário das atividades da equipe. O usuário **inicia o report por comando a qualquer hora** (padrão /report ou /novo, e /formulario; nomes configuráveis), **um report por NOTA** (vários por dia). Às **18:00** (America/Belem, configurável), o bot lembra **só quem ainda não reportou naquele dia** (D22). Campos, todos em **texto livre** e **nenhum obrigatório**: EQUIPE, SETOR, ENCARREGADO(A), MUNICÍPIO, LOCALIDADE, NOTA, COMPONENTES (nome e matrícula das pessoas contratadas), CLIENTE, PLACA, KM INICIAL, KM FINAL, HORA INICIAL, HORA FINAL, STATUS DA OBRA, OBSERVAÇÕES. Roda num servidor local da empresa por *long-polling* (sem URL pública), grava em SQLite local e exporta CSV; **não acessa o Supabase**. Entrega numa pasta autocontida `bot-report-diario/`, copiável para pendrive, com instruções de instalação (Windows e Linux), serviço de inicialização, backup e script de teste.
- **Experimental:** serve para o responsável testar formas de coletar a informação (pergunta a pergunta × formulário único; ordem e rótulos dos campos; texto do lembrete). O **formato definitivo do report será decidido depois dos testes** e alimenta P8 (modelo fixo) e a etapa 1 da F6 (desenho).
- **Relação com F3/F6:** não substitui nenhuma das duas. A F3 continua sendo o leitor do modelo fixo no grupo, gravando no Supabase; a F6 continua sendo o bot interativo ligado à programação e ao Supabase. O modelo fixo digitado no grupo continua aceito (D7). Levar os dados da F8 para o Supabase é decisão futura (P24).
- **Exemplos:**
  - Seg 14/12/2026: o usuário A enviou um report às 10:12 e o B não enviou nada → às 18:00 só o B recebe o lembrete; o bot reiniciado às 18:05 não reenvia (1 registro de lembrete por usuário e dia).
  - O mesmo usuário faz /report às 09:00 (NOTA 111) e /novo às 15:00 (NOTA 222) → 2 reports com data 14/12.
  - Modo perguntas: /report → "EQUIPE?" → "EQ 05" → "SETOR?" → "pular" → … → resumo com 15 linhas (puladas como "—") → "confirmar" → 1 report gravado; no CSV, SETOR vazio e EQUIPE = "EQ 05".
  - Modo formulário: o bot manda o modelo "EQUIPE:\nSETOR:\n…"; o usuário devolve "EQUIPE: EQ 05\nPLACA: ABC1D23\nKM INICIAL: 12.345" → 3 campos preenchidos, 12 vazios; linha sem rótulo reconhecido vai para "texto não reconhecido", nunca é perdida.
  - Borda: "KM FINAL" = "doze mil" → aceito como texto (sem validação, R21).
  - Borda: usuário não autorizado manda /start → recebe o próprio ID para pedir liberação; a mensagem bruta é guardada, nenhum report é criado.
  - Borda: bot fora do ar às 18:00 e de volta às 19:10 → os lembretes do dia saem às 19:10 para quem ainda não reportou; de volta depois do limite (padrão 22:00) → não saem, e o log registra.
  - Borda: usuário com report em andamento (sessão aberta hoje) às 18:00 → não recebe o lembrete enquanto a sessão estiver aberta.
- **Critérios de aceite:**
  - `python bot-report-diario/testar.py` sai com código 0 sem internet e sem pacotes além da biblioteca padrão do Python (≥ 3.10).
  - Nenhum token, `.env`, banco, CSV, log ou dado pessoal em `git ls-files`.
  - O zip gerado por `empacotar.py` não contém `.env`, `dados/` nem backups.
  - `comUsuario`: bot criado no BotFather; instalado no servidor e reiniciando sozinho após reboot; lembrete das 18:00 recebido no celular só por quem não reportou; um report completo e um com campos pulados conferidos no CSV aberto no Excel (acentos corretos); backup restaurável.
  - `comUsuario`: depois do piloto, o responsável registra o formato escolhido (nova decisão D2x) ou pede outra rodada de testes.

#### Regras da F8 (R20+, faixa reservada para não colidir com a F1)
- **R20 — Data de referência:** a data (America/Belem) em que o report foi **iniciado**. Ex.: iniciado 14/12 às 23:50 e confirmado 15/12 às 00:05 → data 14/12. O report pode ser iniciado a qualquer hora (D22). Report feito depois da meia-noite sobre o dia anterior: P25.
- **R21 — Campos:** todos texto livre, sem validação nem obrigatoriedade; "pular" (ou /pular, ou botão) deixa o campo vazio. Report com todos os campos vazios é gravado se o usuário confirmar. A definição dos campos (chave, rótulo, pergunta, ordem, ativo) fica no arquivo de configuração `campos.json`; cada report guarda a versão da configuração usada.
- **R22 — Mais de um report:** o usuário pode enviar vários reports no mesmo dia (ex.: um por NOTA); cada um é independente (D22). Corrigir um report enviado cria **nova versão** ligada à anterior; vale a mais recente, todas ficam guardadas.
- **R23 — Mensagem bruta:** toda mensagem recebida (inclusive editada, de não autorizado e fora de conversa) é gravada antes de qualquer interpretação, com o JSON original do Telegram.
- **R24 — Lembrete:** no horário configurado (padrão **18:00**), nos dias configurados (padrão seg–sáb), uma vez por dia, **só para o usuário autorizado que não tem report com data de hoje** e não está com report em andamento iniciado hoje. Se o bot estava fora do ar, envia ao voltar, até o horário-limite (padrão 22:00). Repetição para quem continuar sem report: configurável (ex.: 20:00), **desligada por padrão**. A conta é por usuário (EQUIPE é texto livre, então o report de um colega não dispensa o outro). Texto padrão: "Boa tarde! Ainda não recebemos seu report de hoje (dd/mm/aaaa). Envie /report para responder campo a campo ou /formulario para preencher de uma vez. Faça um report para cada NOTA. Se não houve atividade hoje, ignore esta mensagem."
- **R25 — Autorização:** só usuários autorizados recebem lembrete e enviam report; autorização por ID numérico do Telegram, feita por administrador (IDs no `.env`) com /autorizar e /remover.

#### Decisões da F8 (D19+; mover para *Decisões* no merge)
| # | Data | Decisão | Por quê |
|---|---|---|---|
| D19 | 09/12/2026 | A F8 corre em trilha paralela, na branch própria `feat/bot-report-diario`, fora da ordem F1→F5: **exceção explícita** à regra "uma fase por vez" (D2), autorizada pelo responsável. Não altera F1–F7 | Pedido do responsável: testar a coleta do report em campo sem esperar a F3 |
| D20 | 09/12/2026 | Bot experimental, com formato do report a decidir depois dos testes; não substitui F3 nem F6 | Pedido do responsável ("testará formas diferentes") |
| D21 | 09/12/2026 | Dados pessoais da F8 (nomes, matrículas, placas) e o token ficam só no servidor (SQLite, `.env`, backups); nunca no git | `AGENTS.md` (dados reais e segredos fora do git) |
| D22 | 09/12/2026 | O usuário inicia o report por comando a qualquer hora do dia; o bot manda lembrete às **18:00** (configurável) só a quem ainda não reportou no dia; **um report por NOTA** (vários por dia por equipe) | Respostas do responsável a P21 ("o bot manda às 6 horas da TARDE (18:00), mas o usuário pode fazer o report a qualquer hora do dia, basta mandar um comando") e P22 ("um por NOTA") |

D23 (10/12/2026): /corrigir lista os reports do dia para escolher quando houver mais de um; sessão de report expira após 12 h sem atividade; mensagem editada/de grupo não registra o usuário; no modo 'aberta', não autorizado que não manda /start recebe 'Envie /start para começar.'
D24 (10/12/2026): reports do administrador ficam liberados só durante o piloto. A configuração `PILOTO=sim` permite que os IDs em `ADMIN_IDS` iniciem e corrijam reports como usuários; `PILOTO=não` bloqueia esses reports, sem retirar os comandos administrativos (/autorizar, /remover, /usuarios, /exportar).

#### Perguntas da F8 (P20+)
- **P20 — Premissas técnicas provisórias** (responsável): Python só com biblioteca padrão; *long-polling*; SQLite + CSV; bot **novo e separado** do bot da F3; conversa privada; Windows pelo Agendador de Tarefas e Linux pelo systemd. Confirmar ou trocar.
- ~~**P21 — Momento do report**~~ — respondida em 09/12/2026: report por comando a qualquer hora; lembrete às 18:00 (D22).
- ~~**P22 — Unidade do report**~~ — respondida em 09/12/2026: um por NOTA (D22).
- **P23 — Servidor:** sistema operacional, versão do Python (ou se pode instalar) e se tem saída HTTPS para `api.telegram.org` (proxy?).
- **P24 — Destino dos dados:** só CSV local nesta etapa; enviar CSV ao administrador pelo Telegram (/exportar) é aceitável? Cópia do report no grupo? Integração com o Supabase depois?
- **P25 — Report atrasado:** report iniciado depois da meia-noite (ex.: 07:00 de 15/12) sobre o trabalho de 14/12 fica com qual data? a) a do início, 15/12 (premissa atual; o CSV também mostra a hora de envio); b) antes de um horário configurável (ex.: 06:00), o bot pergunta "hoje ou ontem?"; c) um campo DATA opcional em texto livre, sem mudar a data de referência.

#### Glossário da F8
- **Lembrete** — mensagem das 18:00 para quem ainda não fez o report do dia (R24).
- **Modo perguntas / modo formulário** — o bot pergunta um campo por vez / manda o modelo de todos os campos para o usuário devolver preenchido numa mensagem só.
- **Long-polling** — o bot busca as mensagens no Telegram (`getUpdates`), sem precisar de endereço público.
- **Servidor de bot** — máquina da empresa, sempre ligada, onde a pasta `bot-report-diario/` é instalada.

## Regras de negócio e cálculos
- **R1 — Unidade central:** uma linha da programação (data × equipe × obra), sem as removidas. Reports e correções se ligam a ela por **código da obra + data + equipe** (D8: a mesma obra pode ser programada para várias equipes e em vários dias, então o código sozinho nunca identifica a linha).
- **R2 — Precedência do status:** correção manual > report do Telegram > regra automática. Ex.: report diz Executada e o fiscal corrige para Parcial → status final Parcial, origem "correção".
- **R3 — Status:**

  | Status | Quando | Cor fixa |
  |---|---|---|
  | Executada | Report ou correção informa obra concluída | Verde |
  | Parcial | Report ou correção informa execução parcial; a obra continua | Âmbar |
  | Não executada | Report ou correção informa não execução; **motivo obrigatório** | Vermelho |
  | Sem retorno | Passou do horário de corte sem report nem correção | Cinza |
  | Aguardando | Dia em andamento, antes do horário de corte | Cinza claro |

  Horário de corte: sugestão 8h do dia seguinte (P2). Ex.: obra programada para 10/12, sem report → Aguardando até 11/12 às 07:59, Sem retorno a partir de 11/12 às 08:00 (America/Belem).
- **R4 — Mais de um report da mesma obra no dia:** vale o mais recente. Ex.: 09:00 Parcial, 16:00 Executada → Executada.
- **R5 — Aderência (%)** = (Executadas + Parciais aderentes) ÷ Programadas × 100 (**regra provisória, D9; será revisada, P3**). Parcial aderente = a obra ainda tem outro dia programado **depois** daquela data (para qualquer equipe); Parcial sem programação posterior **não** é aderente (conta 0, pois o programador terá de reprogramar a obra). Parciais continuam aparecendo separadas nos indicadores. Ex.: 70 Executadas + 5 Parciais com programação futura, em 100 programadas → 75,0%. Borda: Programadas = 0 → "—", não 0% nem NaN. Atenção: a classificação de uma Parcial pode mudar depois, quando o programador incluir novo dia; o número do período recalcula (a view calcula na hora, não guarda).
- **R6 — Cobertura de report (%)** = (Programadas − Sem retorno) ÷ Programadas × 100. Mede a disciplina de report, não a execução. Ex.: (100 − 7) ÷ 100 = 93,0%. Aguardando conta como coberto? → P4. Borda: Programadas = 0 → "—".
- **R7 — Motivos:** quantidade e % sobre as Não executadas. Ex.: 15 não executadas, 6 por chuva → 40,0%. "Outros" exige observação.
- **R8 — Atribuição ao fiscal:** pela vigência equipe–fiscal na data da obra (não o fiscal atual). Equipe sem fiscal vigente → "Sem fiscal" e alerta. Ex.: EQ 05 passa do F1 para o F2 em 15/12; obra de 14/12 conta para o F1, obra de 15/12 para o F2.
- **R9 — Executadas fora da programação:** reports de obras que não estavam programadas para aquela equipe naquela data. Lista à parte; não entram em Programadas nem na aderência. Obra executada em data diferente da programada → P3.
- **R10 — Produção (F5):** itens = soma das quantidades por item; R$ = soma de quantidade × preço unitário vigente na data do report. Valores gerenciais, não são medição oficial.
- **R11 — Variação contra o período anterior:** cada indicador compara com o período imediatamente anterior de mesma duração. Ex.: semana 08–14/12 contra 01–07/12. (Definição de "mesma duração" para o período personalizado → P4.)

Lista inicial de motivos de não execução (a validar, P2):
1. Chuva ou condição climática
2. Falta de material
3. Sem desligamento ou autorização da concessionária
4. Acesso negado ou cliente ausente
5. Equipe desviada para emergência
6. Veículo ou equipamento com defeito
7. Equipe incompleta
8. Obra reprogramada pela fiscalização
9. Problema de projeto ou campo divergente
10. Outros (observação obrigatória)

## Telas e seções
**Painel de Execução** (`execucao.html`), de cima para baixo:
1. **Cabeçalho:** "Execução da Programação", período ativo e última atualização.
2. **Filtros:** período (hoje, ontem, semana, mês, personalizado), fiscal, equipe, status e motivo. Os filtros **se somam (E)** e valem para a página toda.
3. **Indicadores:** Programadas, Executadas, Parciais, Não executadas, Sem retorno, Aderência %, Cobertura de report % — cada um com a variação contra o período anterior (R11).
4. **Status por dia:** barras empilhadas por dia, nas cores fixas (R3).
5. **Motivos de não execução:** barras horizontais da maior para a menor, com quantidade e %.
6. **Aderência por fiscal:** barras horizontais ordenadas, com o número de programadas ao lado.
7. **Tabela por equipe:** equipe, fiscal, programadas, executadas, parciais, não executadas, sem retorno, aderência %; ordenável por qualquer coluna.
8. **Obras não executadas e sem retorno:** data, equipe, fiscal, código da obra, status, motivo, observação, trecho do report; busca por código.
9. **Executadas fora da programação:** lista curta e recolhível (R9).

Interações: clicar num motivo, fiscal ou equipe filtra a página inteira; clicar numa obra abre o detalhe (linha da programação + report original); tabelas exportam CSV e XLSX.
Estados: carregando, sem dados no filtro, erro. Celular: indicadores em 2 colunas e gráficos empilhados.
Interface em português; datas dd/mm/aaaa; fuso America/Belem.

Painéis futuros, com os mesmos filtros: Tempos de Turno (F4), Produção e Rankings (F5), Adoção do bot (F6). Telas de cadastro (F2), fila de revisão e correção (F3).

## Indicadores e metas
| Indicador | Fórmula | Unidade | Meta / faixas | Fonte |
|---|---|---|---|---|
| Programadas | linhas de `v_execucao_programacao` no filtro, sem removidas (R1) | obras | — | `programacao` |
| Executadas / Parciais / Não executadas / Sem retorno | contagem por status final (R2, R3) | obras | — | view |
| Aderência | R5 | % (1 casa) | a definir | view |
| Cobertura de report | R6 | % (1 casa) | a definir | view |
| Motivos | R7 | obras e % | — | view + `motivos` |
| Executadas fora da programação | R9 | obras | — | `reports_execucao` |
| Produção (F5) | R10 | itens e R$ | — | `report_itens` + `precos_itens` |
| Adoção do bot (F6) | reports pelo bot ÷ reports totais | % | ≥ 90% por 4 semanas para avançar | `reports_execucao` (origem) |
| Leitura automática (F3) | reports lidos sem intervenção ÷ reports no modelo | % | ≥ 95% (sugerida) | `telegram_mensagens` |

## Acesso e publicação
- Login com Supabase Auth e RLS; perfis leitor, contribuidor e administrador (P6: o PRD original diz que são "os mesmos do painel de metas", mas o painel de metas hoje não tem login).
- Contribuidor só grava correções das equipes sob sua responsabilidade na data da obra; nenhuma escrita anônima.
- Segredos (token do bot, `service_role`, token do webhook) só em variáveis de ambiente da hospedagem; nunca no código publicado.
- Hospedagem: Netlify no PRD original × Vercel no painel de metas e nas convenções do kit (P5).
- Atualização: programação a cada 15 min; reports em tempo real; tempos diários. "Última atualização" vem de `sincronizacoes`.
- F1 não publica dados reais e não acessa o banco.

## Fora do escopo
- Alterar a planilha de programação (scripts, fórmulas, abas, permissões) ou o processo de programar obras.
- Substituir o Telegram como canal de report.
- Medição ou faturamento oficial (os valores em R$ são gerenciais).
- App nativo de celular.
- Mexer no painel de metas: compartilhar só o que for decidido em P5/P6 (login, perfis, `equipes`).

## Requisitos não funcionais
- **Segurança:** RLS em todas as tabelas; fiscal só edita as próprias equipes; segredos só em variáveis de ambiente.
- **Auditoria:** toda correção guarda usuário, data, hora e justificativa; mensagem bruta do Telegram sempre guardada.
- **Desempenho:** um mês filtrado carrega em até 3 s (meta).
- **Interface:** responsiva, temas claro e escuro, visual do painel de metas.
- **Backup:** exportação periódica das tabelas, no mesmo processo do painel de metas.
- **Robustez da sincronização:** valida o cabeçalho a cada leitura e para antes de gravar dados errados; alerta de equipe desconhecida; alerta se um dia passar sem mensagens do Telegram.
- **Custo:** plano gratuito do Supabase; volume previsto baixo; acompanhar o uso.

## Decisões
| # | Data | Decisão | Por quê |
|---|---|---|---|
| D1 | 08/12/2026 | A planilha de programação é somente leitura; a sincronização só lê | Ela é de outra área e não pode ser alterada |
| D2 | 08/12/2026 | Construção em fases F1→F5, uma por vez, com aceite do responsável antes de avançar; F6 em paralelo após F3 | Prioridade da gestão é validar o protótipo antes de integrar |
| D3 | 08/12/2026 | O código da obra é igual na programação e no report do Telegram e serve de chave | Confirmado pelo responsável |
| D4 | 08/12/2026 | Um painel por pergunta, com base e filtros comuns | Princípio de produto |
| D5 | 08/12/2026 | Projeto em repositório próprio (`painel-prog_exec`), e não como página nova do repositório do painel de metas | Repositório criado pelo responsável; o PRD original previa o mesmo repositório |
| D6 | 08/12/2026 | Linha removida da programação não é apagada (`removida_em`); troca de fiscal abre nova vigência sem apagar a anterior; motivo usado nunca é apagado | Histórico e auditoria |
| D7 | 08/12/2026 | O modelo fixo digitado no Telegram continua aceito para sempre, mesmo após o bot interativo | Plano B para sinal fraco ou falha do bot |
| D8 | 09/12/2026 | A mesma obra pode ser programada para várias equipes e em vários dias; a ligação report↔programação usa obra + data + equipe | Resposta do responsável; o código da obra sozinho é ambíguo |
| D9 | 09/12/2026 | Parcial com programação posterior da obra conta como aderente; Parcial sem programação posterior não conta (programador reprograma, entrando no fim da fila). Regra provisória, a revisar | Resposta do responsável; revisão da aderência fica para depois, prioridade é o resto |
| D10 | 09/12/2026 | Horário de corte e "hoje/ontem" ficam como estão (sugestão 8h do dia seguinte): o atraso da informação hoje é pior que isso | Aceito pelo responsável como melhoria suficiente |
| D12 | 09/12/2026 | A solicitação de alteração da produção (F7) fica **pendente até ser aprovada por alguém que não seja o próprio fiscal**; só então altera `report_itens`. Guarda valor antes e depois, quem pediu, quem aprovou e quando. Quem aprova: P13 | Resposta do responsável; a produção alimenta o ranking de fiscais, então o fiscal não aprova o próprio pedido |
| D13 | 09/12/2026 | Quem aprova os pedidos da F7 é um **perfil novo de aprovador** (ex.: gestor ou coordenador de fiscais), distinto de leitor, contribuidor e administrador. Quem ocupa o papel: P13 | Resposta do responsável; não sobrecarrega o administrador |
| D14 | 09/12/2026 | O responsável do projeto dá o aceite de cada fase e faz sozinho os pedidos de alteração, sem rito formal; os pedidos usam o template curto de `docs/pedidos-de-alteracao.md` | Resposta do responsável; evita burocracia |
| D11 | 09/12/2026 | O fiscal pode enviar por bot do Telegram uma **solicitação de alteração da produção** (o que a equipe fez naquela obra naquele dia: itens e quantidades), informando código da equipe + código do projeto — ver F7. A correção de status e motivo segue como na F3 | Resposta do responsável; "produção" = itens executados, não um setor. Detalhes em P13 |

## Glossário
- **Programação** — planilha com o que cada equipe deve executar em cada dia.
- **Report** — mensagem diária da equipe no grupo do Telegram, no modelo fixo, informando a execução de cada obra.
- **Prefixo** — identificação oficial da equipe. **Alias** — outro nome da mesma equipe numa fonte.
- **Fiscal** — responsável por um grupo de equipes, com vigência.
- **Status:** Executada, Parcial, Não executada, Sem retorno, Aguardando (R3).
- **Aderência** — R5. **Cobertura de report** — R6.
- **Executada fora da programação** — R9.
- **Fila de revisão** — mensagens que o leitor do modelo não conseguiu ler, para o fiscal tratar.
- **Painel de metas** — painel de produtividade existente (`painel-indicadores`, a confirmar em P5).

## Perguntas em aberto
- **P1 — Amostra da programação** (responsável do projeto; F1 desejável, F2): print ou export de alguns dias — abas, colunas, como equipe e obra aparecem, se há cancelamento.
- **P2 — Regras da gestão** (F1): horário de corte do Sem retorno (sugestão 8h do dia seguinte); lista oficial de motivos (pode começar com a sugerida).
- **P3 — Parcial e datas** (gestão; F1): Parcial: regra provisória em D9/R5, revisão adiada por decisão do responsável. Ainda aberto: como tratar obra executada em data diferente da programada (conta como executada, fora da programação ou as duas)?
- **P4 — Detalhes de cálculo** (gestão; F1): Aguardando conta como coberto na cobertura de report? Qual é o "período anterior" de um período personalizado?
- **P5 — Painel de metas e hospedagem:** o "painel de metas" é o `painel-indicadores`? Ele publica na **Vercel**, mas o PRD original fala em Netlify (funções para o webhook e o sync). Usar o mesmo projeto Supabase e a mesma tabela `equipes`?
- **P6 — Login e perfis:** o PRD original diz que os perfis são os mesmos do painel de metas (Supabase Auth com RLS), mas o painel de metas hoje só tem leitura anônima e nenhum login. Criar Auth e perfis neste projeto?
- **P7 — Exportação XLSX:** o PRD original pede "a biblioteca já usada no painel de metas", mas não foi encontrada biblioteca XLSX no `painel-indicadores/web`. Qual usar?
- **P8 — Modelo fixo do report** e 3 a 5 reports reais (responsável; F1 desejável, F3).
- **P9 — Planilha de equipes e fiscais (Excel)** (responsável; F2).
- **P10 — Conta Google com leitura da programação** para o Apps Script (responsável; F2).
- **P11 — Tempos de turno:** é a mesma extração do painel de metas? Formato do arquivo (responsável; F4).
- **P13 — Bot de solicitações de alteração da produção (F7):** a alteração é aplicada na hora pelo bot (com auditoria) ou só depois de aprovada por alguém (quem)? A mensagem traz equipe + obra + data + itens e quantidades novos, e justificativa? Por que o fiscal altera a produção: o report da equipe veio errado ou incompleto? Ele também altera o status por esse bot ou só pela tela (F3)?
- **P14 — Produção em obra de vários dias (F5):** se o report de cada dia traz as quantidades só daquele dia, a produção soma sem duplicar; se traz o acumulado, duplica. Qual é o caso (P8/P12)?
- **P12 — Preços e itens:** fonte dos preços e se os reports trazem itens e quantidades (responsável e gestão; F5).
