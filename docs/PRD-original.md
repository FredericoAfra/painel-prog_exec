# PRD — Painel de Execução da Programação de Obras

Dec 8, 2026 · @Elinsa

## Como usar este PRD

Este PRD guia a construção em 5 fases. A Fase 1, protótipo visual do Painel de Execução, é a prioridade definida pela gestão.

Instruções para o Claude (Cowork):

1. Execute uma fase por vez. Só avance depois do aceite da fase anterior pelo responsável do projeto.
2. Antes de cada fase, confira a seção "Pendências e insumos" e peça o que faltar.
3. O projeto usa o mesmo repositório, Supabase e Netlify do painel de metas ELINSA, como uma página nova. Siga as regras já existentes do repositório (AGENTS.md).
4. A planilha de programação (Google Sheets) é somente leitura. Nenhum script, fórmula, aba ou permissão dela pode ser alterado.
5. Segredos (token do bot, chave service\_role do Supabase) ficam só em variáveis de ambiente do Netlify, nunca no código publicado.
6. Fuso de referência: America/Belem (UTC−3). Datas na interface em dd/mm/aaaa.
7. Interface em português, com os nomes de status do glossário: Executada, Parcial, Não executada, Sem retorno, Aguardando.

## Contexto e objetivo

O sistema cruza quatro fontes para responder, por dia, semana e mês: o que foi programado foi executado, por que não foi, e quem produziu mais.

Hoje essas informações estão separadas. A programação está no Google Sheets, os reports no Telegram, os tempos de turno numa extração do sistema da empresa e a relação equipe–fiscal numa planilha Excel.

Perguntas que o sistema deve responder:

- Quais obras programadas foram executadas, executadas em parte ou não executadas, e por qual motivo?
- Quais equipes e fiscais seguem a programação (aderência)?
- Quais fiscais e equipes mais produziram na semana e no mês, em R$ e em itens executados?
- Como o tempo do turno foi gasto nas obras não executadas (deslocamento, execução, outros)?

Princípio de produto: um painel por pergunta, não um painel único. Todos usam a mesma base e os mesmos filtros de período, fiscal e equipe.

Entrega prioritária: Painel de Execução da Programação, começando por um protótipo visual com dados fictícios.

## Escopo e usuários

O escopo cobre o Painel de Execução, a base unificada no Supabase, as quatro integrações e os painéis de Tempos e de Produção.

Dentro do escopo:

- Painel de Execução da Programação (Fases 1 a 3)
- Base de dados unificada no Supabase
- Integrações: programação (só leitura), Telegram (bot), equipes e fiscais (importação), tempos de turno (importação)
- Painel de Tempos de Turno (Fase 4) e Painel de Produção e Rankings (Fase 5)

Fora do escopo:

- Alterar a planilha de programação ou o processo de programar obras
- Substituir o Telegram como canal de report
- Medição ou faturamento oficial: os valores em R$ são gerenciais
- App nativo de celular (o web app precisa ser responsivo)

| Perfil | Quem | O que faz |
| --- | --- | --- |
| leitor | Gestores e superiores | Consultam painéis e exportam tabelas |
| contribuidor | Fiscais | Corrigem status e motivo das obras das suas equipes; tratam reports que o bot não entendeu |
| administrador | Responsável pelo sistema | Cadastros (equipes, fiscais, motivos, preços), importações e usuários |

Os perfis são os mesmos do painel de metas (Supabase Auth com RLS). O fiscal só edita registros das equipes que estavam sob sua responsabilidade na data da obra.

## Fontes de dados

A programação é a única fonte que não muda. As outras três são copiadas para o Supabase, onde acontecem todos os cruzamentos.

| Fonte | Conteúdo | Como entra no banco | Frequência | Regra |
| --- | --- | --- | --- | --- |
| Programação (Google Sheets) | Dia, equipe e obra programados | Script só de leitura copia para `programacao` | A cada 15 min (sugestão) | Nunca escrever na planilha; linha que some vira histórico |
| Reports do Telegram | Report diário de execução, em modelo fixo, com o código da obra | Bot no grupo → Netlify Function → `telegram_mensagens` → leitor do modelo → `reports_execucao` | Tempo real | Mensagem editada atualiza o report; mensagem fora do modelo vai para a fila de revisão |
| Base do sistema (tempos de turno) | Tempos de deslocamento, execução e outros por turno e equipe | Tela de importação do arquivo extraído do site | Diária | Formato a confirmar na Fase 4 |
| Planilha de equipes (Excel) | Equipe e fiscal responsável | Importação inicial; depois mantida em telas de cadastro | Sob demanda | Troca de fiscal abre novo período de vigência, sem apagar o anterior |

Chaves comuns:

- **Equipe:** prefixo oficial da equipe. A tabela `equipe_alias` traduz cada forma como a equipe aparece nas fontes para esse prefixo.
- **Obra:** código único da obra, igual na programação e no report do Telegram (confirmado).

## Arquitetura

&#91;embedded content: arquitetura · 4 fontes, 1 banco, 1 web app\]

Todas as setas da esquerda são cópias para o banco. Só a ligação entre o Supabase e o web app vai nos dois sentidos, porque os fiscais gravam correções pelo painel.

## Modelo de dados

Cada linha da programação (data × equipe × obra) é a unidade central. Reports e correções se ligam a ela pelo código da obra e pela data.

| Tabela | Conteúdo | Chave e regras |
| --- | --- | --- |
| `equipes` | Prefixo oficial, polo ou cidade, ativa | Reaproveitar a tabela do painel de metas, se já existir |
| `fiscais` | Nome, contato, ativo | Nome único |
| `equipe_fiscal` | Equipe, fiscal, início, fim | Um fiscal vigente por equipe em cada data; uma troca fecha o período anterior |
| `equipe_alias` | Nome da equipe como aparece em cada fonte → prefixo oficial | Único por fonte e nome |
| `programacao` | Data, equipe, código da obra, demais colunas originais, aba e linha de origem | Única por data, equipe e obra; linha que some da planilha recebe `removida_em` e não é apagada |
| `telegram_mensagens` | Mensagem bruta: id, grupo, autor, texto, data e hora, situação da leitura | Guarda tudo, inclusive o que o leitor do modelo não entendeu |
| `reports_execucao` | Data, equipe, obra, status informado, motivo, observação | Ligado à mensagem de origem; a edição da mensagem atualiza o report |
| `report_itens` | Itens executados e quantidades de cada report | Base da produção (Fase 5) |
| `motivos` | Lista fechada de motivos de não execução | Pode ser desativado; motivo já usado nunca é apagado |
| `correcoes` | Status e motivo ajustados por fiscal ou administrador, com justificativa | Prevalece sobre o report; guarda quem corrigiu e quando |
| `precos_itens` | Item, unidade, preço unitário, vigência | Fonte a confirmar (Fase 5) |
| `turnos` | Equipe, data, tempos de deslocamento, execução e outros | Colunas definidas na Fase 4 |
| `sincronizacoes` | Registro de cada cópia ou importação: início, fim, linhas, erros | Alimenta o "última atualização" dos painéis |

A view `v_execucao_programacao` entrega uma linha por obra programada, com status final, motivo, fiscal vigente na data e origem do status (correção, report ou automático). Todos os indicadores do Painel de Execução saem dela.

## Regras de negócio e indicadores

O status de cada obra programada vem da correção manual, se houver; senão, do report do Telegram; senão, da regra automática.

| Status | Quando se aplica | Cor fixa |
| --- | --- | --- |
| Executada | Report ou correção informa obra concluída | Verde |
| Parcial | Report ou correção informa execução parcial; a obra continua | Âmbar |
| Não executada | Report ou correção informa não execução; motivo obrigatório | Vermelho |
| Sem retorno | Passou do horário de corte sem report nem correção | Cinza |
| Aguardando | Dia em andamento, antes do horário de corte | Cinza claro |

O report é ligado à programação pelo código da obra e pela data. Se houver mais de um report da mesma obra no dia, vale o mais recente.

Indicadores:

- **Programadas:** linhas da programação dentro do filtro, sem as removidas.
- **Aderência (%):** Executadas ÷ Programadas. Parciais aparecem separadas e não entram na conta (a confirmar com a gestão).
- **Cobertura de report (%):** (Programadas − Sem retorno) ÷ Programadas. Mede a disciplina de report, não a execução.
- **Motivos:** quantidade e % sobre as Não executadas.
- **Executadas fora da programação:** reports de obras que não estavam programadas para aquela equipe naquela data. Ficam numa lista à parte e não entram na aderência.
- **Produção (Fase 5):** itens = soma das quantidades por item; valor em R$ = soma de quantidade × preço unitário vigente na data.
- **Atribuição ao fiscal:** pela vigência equipe–fiscal na data da obra. Equipe sem fiscal vigente aparece como "Sem fiscal" e gera alerta.

Lista inicial de motivos de não execução, a validar com a gestão:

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

Regras ainda abertas: horário de corte do Sem retorno (sugestão: 8h do dia seguinte), se Parcial conta na aderência e como tratar obra executada em data diferente da programada.

## Fase 1 — Protótipo visual do Painel de Execução

A Fase 1 entrega uma página navegável, com dados fictícios e sem banco, para os superiores validarem o painel antes de qualquer integração.

Entregável: página nova no site do painel de metas (por exemplo, `execucao.html`), com os dados fictícios num arquivo local e o mesmo visual do painel de metas (cores, fontes, tema claro e escuro). Se a amostra da programação chegar antes, os dados fictícios usam as colunas reais.

Layout, de cima para baixo:

1. **Cabeçalho:** título "Execução da Programação", período ativo e última atualização.
2. **Filtros:** período (hoje, ontem, semana, mês, personalizado), fiscal, equipe, status e motivo. Os filtros se somam e valem para a página toda.
3. **Indicadores:** Programadas, Executadas, Parciais, Não executadas, Sem retorno, Aderência % e Cobertura de report %, cada um com a variação contra o período anterior.
4. **Status por dia:** barras empilhadas por dia, nas cores fixas de status.
5. **Motivos de não execução:** barras horizontais da maior para a menor, com quantidade e %.
6. **Aderência por fiscal:** barras horizontais ordenadas, com o número de programadas ao lado.
7. **Tabela por equipe:** equipe, fiscal, programadas, executadas, parciais, não executadas, sem retorno e aderência %; ordenável por qualquer coluna.
8. **Obras não executadas e sem retorno:** data, equipe, fiscal, código da obra, status, motivo, observação e trecho do report; busca por código.
9. **Executadas fora da programação:** lista curta e recolhível.

Interações: clicar num motivo, fiscal ou equipe filtra a página inteira. Clicar numa obra abre o detalhe, com a linha da programação e o report original. As tabelas exportam em CSV e XLSX com a biblioteca já usada no painel de metas.

Dados fictícios: 4 semanas, 20 a 30 equipes, 5 fiscais e os 10 motivos. Distribuição aproximada: 70% executadas, 8% parciais, 15% não executadas e 7% sem retorno. Incluir 1 equipe sem fiscal e 3 obras fora da programação, para testar os alertas.

Também entram os estados de carregando, sem dados no filtro e erro. No celular, os indicadores ficam em 2 colunas e os gráficos empilhados.

Critérios de aceite:

- [ ] Superiores aprovam o layout e os indicadores, com os ajustes pedidos registrados
- [ ] Todos os filtros e os cliques que filtram funcionam com os dados fictícios
- [ ] Os números batem entre indicadores, gráficos e tabelas
- [ ] Funciona no celular e no computador, nos temas claro e escuro
- [ ] Nenhuma chamada ao Supabase; trocar os dados fictícios pelo banco exige mudar só a camada de dados

## Fases 2 a 5

Com o protótipo aprovado, os dados reais entram em duas fases (2 e 3), e só depois vêm os tempos de turno e a produção.

### Fase 2 — Base de dados e programação real

- Criar tabelas, view e RLS no mesmo projeto Supabase do painel de metas.
- Importar a planilha de equipes (Excel) para `equipes`, `fiscais` e `equipe_fiscal`, e criar as telas de cadastro com vigência.
- Sincronizar a programação com um Apps Script independente, na conta que já tem acesso de leitura. Ele lê a planilha a cada 15 min e envia para uma Netlify Function, que grava no banco; a chave service\_role fica só no Netlify.
- Preencher `equipe_alias` para toda equipe que aparecer com nome diferente.
- O painel passa a mostrar as programadas reais; o status fica em Aguardando ou Sem retorno até a Fase 3.

Aceite:

- [ ] A programação de um mês bate linha a linha com a planilha
- [ ] Toda equipe programada tem fiscal vigente ou gera alerta
- [ ] O registro de sincronizações aparece no painel

### Fase 3 — Bot do Telegram (painel prioritário completo)

- Criar o bot no BotFather, desativar o modo de privacidade (/setprivacy) e adicioná-lo ao grupo.
- Receber as mensagens num webhook em Netlify Function, validado pelo token secreto no cabeçalho. A mensagem bruta é gravada antes de qualquer leitura.
- O leitor do modelo fixo extrai data, equipe, código da obra, status, motivo e itens. Mensagens editadas atualizam o report.
- Fila de revisão: mensagens fora do modelo ou com obra ou equipe desconhecida, para o fiscal tratar.
- Tela de correção: o fiscal ajusta status e motivo das obras das suas equipes, com justificativa.
- Carga do histórico: exportar o grupo pelo Telegram Desktop (JSON) e importar, porque o bot só recebe mensagens novas.

Aceite:

- [ ] Pelo menos 95% dos reports no modelo são lidos sem intervenção (meta sugerida)
- [ ] Uma semana inteira conferida à mão contra o painel
- [ ] Nenhum token ou chave no código publicado

### Fase 4 — Tempos de turno

- Tela de importação do arquivo extraído do site, com validação de colunas e de duplicidade.
- Se for a mesma extração que já alimenta o painel de metas, reaproveitar a importação existente.
- Painel de Tempos: tempos médios por equipe e por fiscal, com destaque para obras não executadas em turnos com muito deslocamento ou muito tempo em outros.

Aceite:

- [ ] Os totais por equipe e dia batem com o sistema de origem

### Fase 5 — Produção e rankings

- Tabela de preços com vigência; produção calculada em R$ e por item.
- Painel de Produção: ranking de fiscais e de equipes por semana e por mês, em R$ e por item, com a evolução no período.
- Visões cruzadas: aderência × produção por fiscal e motivos por fiscal ao longo dos meses.

Aceite:

- [ ] Valores conferidos contra uma amostra de medição
- [ ] Rankings semanal e mensal usam os mesmos filtros dos outros painéis

## Trilha paralela — Bot interativo e adoção

O bot interativo muda o jeito de reportar. Por isso ele é uma trilha longa, que começa depois da Fase 3 e corre em paralelo às Fases 4 e 5, com piloto e convivência com o modelo antigo antes de virar o padrão.

O leitor do grupo (Fase 3) é a rede de segurança: enquanto a trilha avança, os reports no modelo fixo continuam entrando no banco, e nenhuma informação se perde.

| Momento | Como a equipe reporta | Como chega ao Supabase |
| --- | --- | --- |
| Até o início do piloto | Mensagem no grupo, no modelo fixo | Leitor da Fase 3 lê o grupo; ninguém muda nada |
| Piloto e expansão | Equipes do piloto usam o bot interativo; as demais seguem no modelo fixo | Bot interativo grava direto; o leitor continua lendo o grupo |
| Depois da virada | Bot interativo para todas as equipes | Gravação direta; o modelo fixo digitado vira plano B |

Como o bot interativo funciona:

- O bot já conhece a programação do dia de cada equipe e mostra as obras em botões. O encarregado toca na obra, no status e, se for o caso, no motivo da lista fechada.
- Itens e quantidades executados entram por botões ou por um campo curto, seguindo o que o report atual já traz.
- Ao concluir, o bot publica no grupo a mesma mensagem do modelo fixo. Para fiscais e gestores, o grupo continua igual.
- O modelo fixo digitado continua aceito para sempre, como plano B para sinal fraco ou falha do bot.
- Cada usuário do Telegram é vinculado à sua equipe uma única vez, com um código de cadastro.
- Lembrete automático para equipe com obra programada e sem report até o horário definido.
- Destino: Supabase. A planilha Excel sai por exportação; o bot não grava em arquivo.

Etapas e critérios para avançar (o critério manda, não o calendário):

1. **Desenho com quem reporta:** 2 ou 3 encarregados e 1 fiscal testam um protótipo e ajudam a definir botões e textos. Avança quando reportar pelo bot for mais rápido que digitar o modelo.
2. **Piloto pequeno:** 2 ou 3 equipes de um fiscal padrinho, com participação voluntária. Avança quando, por 4 semanas seguidas, pelo menos 90% dos reports dessas equipes vierem pelo bot, sem perda de informação.
3. **Expansão por fiscal:** um fiscal e suas equipes por vez, com treinamento curto no início do turno. Cada grupo cumpre o mesmo critério do piloto.
4. **Convivência:** bot e modelo antigo valem ao mesmo tempo; o painel mostra a origem de cada report.
5. **Virada:** a gestão decide tornar o bot o padrão depois que todas as equipes cumprirem o critério. O modelo digitado segue aceito como plano B.

Estimativa inicial: de 3 a 6 meses do piloto à virada, ajustada pelos critérios.

Apoio à adoção:

- Guia de 1 página com prints e um vídeo de até 2 minutos.
- Comando /ajuda no bot e uma pessoa de suporte definida para dúvidas.
- Painel de adoção: % de reports pelo bot por equipe e por fiscal, semana a semana.
- Mostrar o ganho para as equipes: menos digitação e menos cobrança por report faltando.

Riscos da trilha:

- **Resistência à mudança:** piloto voluntário, fiscal padrinho e modelo antigo sempre aceito.
- **Sinal fraco em campo:** texto digitado fica na fila do Telegram e sai quando o sinal volta; botões exigem sinal na hora do toque, por isso o plano B digitado não sai.
- **Celular compartilhado ou troca de encarregado:** vínculo por usuário, com troca simples feita pelo administrador.

## Pendências e insumos

Faltam oito itens. Nenhum impede o início da Fase 1, mas a amostra da programação deixa o protótipo mais fiel.

| Insumo ou decisão | Quem fornece | Necessário para |
| --- | --- | --- |
| Print ou export de alguns dias da programação: abas, colunas, como equipe e obra aparecem, se há cancelamento | Responsável do projeto | Fase 1 (desejável), Fase 2 |
| Regras abertas: horário de corte do Sem retorno, Parcial na aderência, obra executada em outra data | Gestão | Fase 1 |
| Lista oficial de motivos de não execução | Gestão | Fase 1 (pode começar com a lista sugerida) |
| Modelo fixo do report e 3 a 5 reports reais | Responsável do projeto | Fase 1 (desejável), Fase 3 |
| Planilha de equipes e fiscais (Excel) | Responsável do projeto | Fase 2 |
| Conta Google com acesso de leitura à programação para o script | Responsável do projeto | Fase 2 |
| Tempos de turno: é a mesma extração do painel de metas? Formato do arquivo | Responsável do projeto | Fase 4 |
| Fonte dos preços para o R$ e se os reports trazem itens e quantidades | Responsável do projeto e gestão | Fase 5 |

## Riscos e requisitos não funcionais

O maior risco é a programação mudar de formato sem aviso. Por isso, a sincronização valida o cabeçalho e para antes de gravar dados errados.

| Risco | Efeito | Mitigação |
| --- | --- | --- |
| Estrutura da programação muda (colunas, abas) | Sincronização quebra ou lê errado | Validar o cabeçalho a cada leitura; alertar e parar em vez de gravar |
| Equipe escrita de formas diferentes | Obras sem fiscal ou duplicadas | Tabela de apelidos e alerta de equipe desconhecida |
| Report fora do modelo | Obra fica em Sem retorno | Fila de revisão e tela de correção |
| Bot removido do grupo ou token vazado | Reports perdidos ou acesso indevido | Mensagem bruta sempre guardada; token só no Netlify; alerta se um dia passar sem mensagens |
| Mistura com o painel de metas | Quebra do painel existente | Página e tabelas próprias; compartilhar só login, perfis e equipes |
| Limites do plano gratuito | Lentidão ou bloqueio | Volume previsto baixo; acompanhar o uso no Supabase |

Requisitos não funcionais:

- **Segurança:** Supabase Auth com RLS; o fiscal só edita as próprias equipes; segredos só em variáveis de ambiente.
- **Auditoria:** toda correção guarda usuário, data, hora e justificativa.
- **Desempenho:** o painel carrega um mês filtrado em até 3 s (meta).
- **Interface:** responsiva, com tema claro e escuro, como o painel de metas.
- **Backup:** exportação periódica das tabelas, no mesmo processo do painel de metas.
