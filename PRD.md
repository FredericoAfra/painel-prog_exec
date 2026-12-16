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
- O que precisa ver primeiro: indicadores do período e a lista de obras não executadas.

## Fontes de dados
| Fonte | Dono | Acesso | Grão (1 linha = ?) | Atualização |
|---|---|---|---|---|
| Programação (Google Sheets) | Programação de obras | **Somente leitura**; Apps Script próprio copia para `programacao`; aba única (D23) | data × equipe × obra (colunas DATA × EQUIPE × NOTA, D15) | a cada 3 horas (D25) |
| Reports do Telegram (grupo) | Equipes de campo | Bot próprio do responsável (base local por ora) → caminho até o Supabase a definir (P16); o desenho do PRD original (bot → função → `telegram_mensagens` → leitor do modelo → `reports_execucao`) fica como alternativa | 1 mensagem = 1 report de obra (a confirmar com o modelo fixo) | no dia seguinte (D25) |
| Base do sistema (tempos de turno) | Sistema da empresa | Tela de importação do arquivo extraído do site | equipe × dia (turno) | diária; formato a confirmar (F4) |
| Planilha de equipes (Excel) | Responsável do projeto | Importação inicial; depois telas de cadastro | equipe × fiscal × período de vigência | sob demanda |

Chaves comuns:
- **Equipe:** prefixo oficial. `equipe_alias` traduz cada forma como a equipe aparece numa fonte para o prefixo.
- **Obra:** código único, igual na programação e no report do Telegram (D3). Na programação é a coluna **NOTA** (D15).

### Modelo de dados (alvo das F2–F5)
| Tabela | Conteúdo | Chave e regras |
|---|---|---|
| `equipes` | Na F2, a tabela `public.equipes` do painel de metas (colunas `equipe`, `regional`, `cadastrada`, entre outras), só leitura: sem alteração e sem chave estrangeira apontando para ela (D21) | Prefixo oficial = `equipe`; conferida contra o `equipes.xlsx` na carga (P5) |
| `fiscais` | Nome, ativo | Nome único (contato fora de escopo, D32) |
| `equipe_fiscal` | Equipe, fiscal, início, fim | Um fiscal vigente por equipe em cada data; troca fecha o período anterior (R8) |
| `equipe_alias` | Nome da equipe em cada fonte → prefixo oficial | Único por fonte e nome |
| `programacao` | Data, equipe, código da obra (NOTA), semana, localidade, `colunas` (jsonb com as 12 colunas originais da D15, nomes sem espaços nas pontas; STATUS guardado, mas sem uso, D23), linha de origem, criada e atualizada em, última sincronização em que foi vista, `quarentena` (booleano) | Única por (data, equipe, obra); linha que some da planilha recebe `removida_em` e não é apagada; se volta, `removida_em` é limpo; `quarentena = true` exige `removida_em` preenchido (ver *Proteção contra remoção em massa*) |
| `telegram_mensagens` | Mensagem bruta: id, grupo, autor, texto, data e hora, situação da leitura | Guarda tudo, inclusive o que o leitor não entendeu |
| `reports_execucao` | Data, equipe, obra, status informado, motivo, observação | Ligado à mensagem de origem; edição da mensagem atualiza o report |
| `report_itens` | Itens executados e quantidades de cada report | Base da produção (F5) |
| `motivos` | Lista fechada de motivos de não execução | Pode ser desativado; motivo já usado nunca é apagado; os 10 da lista inicial entram pela migração da F2 |
| `correcoes` | Status e motivo ajustados por fiscal ou administrador, com justificativa | Prevalece sobre o report; guarda quem e quando |
| `precos_itens` | Item, unidade, preço unitário, vigência | Fonte a confirmar (F5) |
| `turnos` | Equipe, data, tempos de deslocamento, execução e outros | Colunas definidas na F4 |
| `sincronizacoes` | Cada cópia ou importação: início, fim, situação (`em_andamento`, `ok`, `ok_com_erros`, `erro`, `incompleta`, `remocao_bloqueada`, `abandonada`), origem (`apps-script` ou `teste`), linhas esperadas e recebidas, inseridas, atualizadas, restauradas, removidas, erros e avisos | Alimenta o "última atualização" (fim da última `ok` ou `ok_com_erros`) e a faixa de alerta; as de origem `teste` são ignoradas |
| `sincronizacao_erros` | Erros e avisos de cada sincronização: gravidade (`erro` ou `aviso`), código, linha da planilha, mensagem, valores da linha (D24) | Códigos em *Sincronização da programação* |

View `v_execucao_programacao`: uma linha por obra programada (sem removidas), com status final, motivo, fiscal vigente na data e origem do status (correção, report ou automático). **Todos os indicadores do painel de execução saem dela.**
Na F2 ela é `select * from fn_execucao_programacao(now())`: a função recebe a data de referência, para o painel e os testes usarem o mesmo instante (o painel lê o "agora" de `v_painel_meta` e chama a função com ele). Sem reports (P16), o status vem só da regra automática (R3), com origem "automático". Views auxiliares: `v_painel_meta` (agora em America/Belem, última atualização, última sincronização e seus erros) e `v_painel_equipes` (equipes com vigência ou programação, lidas de `public.equipes`). Os nomes novos não colidem com as tabelas do painel de metas; atenção: ele já tem `turnos`, e a F4 terá de usar outro nome.

### Sincronização da programação (F2)
- **Apps Script** (conta do responsável, D25; escopos: planilha só leitura, chamada externa, e-mail, gatilho): a cada 3 h lê a aba única; DATA por `getValues` (convertida para AAAA-MM-DD no fuso da planilha), demais colunas por `getDisplayValues` (texto como aparece). Localiza o cabeçalho nas 10 primeiras linhas (no template ele está na linha 2, e "DESCRIÇÃO " e "LOCALIDADE " têm espaço no fim: compara-se sem os espaços das pontas); ignora linhas totalmente vazias; envia em lotes de até 500 linhas. Propriedades do script (fora do git): `PLANILHA_ID`, `ABA` (opcional), `URL_API`, `SEGREDO`, `EMAIL_AVISO`. A aba é obrigatória e lida **pelo nome**, nunca pela posição: `PROG_OBRA_EXPS` (aba oficial da programação) ou o valor de `ABA`; se ela não existir, `FALHA_LEITURA` com e-mail, citando o nome procurado e as abas existentes, e nada é enviado ao banco (proteção contra aba trocada, 14/12/2026).
- **Função `POST /api/programacao`** (Vercel), com o cabeçalho `Authorization: Bearer <SINCRONIZACAO_SEGREDO>`; repassa ao banco com a chave secreta e nunca devolve nem registra chaves:
  1. `{"acao":"iniciar","cabecalho":[...],"total_linhas":N,"origem":"apps-script"|"teste"}` → `{"ok":true,"id":<sincronização>}`. Cabeçalho diferente das 12 colunas da D15 → 422 `CABECALHO_DIFERENTE` (registrado; nada é gravado). Outra sincronização em andamento há menos de 30 min → 409 (a mais antiga vira `abandonada`).
  2. `{"acao":"lote","id":…,"linhas":[{"linha":3,"data":"2026-12-10","equipe":"…","nota":"…","colunas":{…as 12 colunas…}}]}` (até 500) → `{"ok":true,"recebidas","gravadas","erros","avisos"}`.
  3. `{"acao":"concluir","id":…}` → `{"ok":true,"status","inseridas","atualizadas","restauradas","removidas","quarentena","erros","avisos","erros_lista":[até 50 erros {codigo, linha, mensagem}, sem os avisos]}`. Só uma sincronização completa e sem erro de linha marca linhas como removidas (ver *Banco* abaixo). `quarentena` = linhas desta sincronização (novas ou removidas que reapareceram) que terminaram pendentes, fora do painel, porque ela não foi confirmada (`incompleta`, `remocao_bloqueada` ou `ok_com_erros` que removeria em massa; 0 na sincronização confirmada; vai também na mensagem e em `dados` do erro `REMOCAO_EM_MASSA`, e o e-mail mostra a quantidade). `restauradas` = linhas que já existiam e voltaram a ficar ativas nesta sincronização.
  Falhas (corpo `{"ok":false,"codigo":…}`): 401 `NAO_AUTORIZADO` (segredo ausente ou errado, ou cabeçalho sem `Bearer `; sem detalhe), 405 `METODO_INVALIDO` (método diferente de POST), 400 `JSON_INVALIDO`, `ACAO_INVALIDA` ou `LINHAS_INVALIDAS` (lote sem a lista `linhas`), 413 `LOTE_GRANDE` (mais de 500 linhas), 500 `CONFIGURACAO` (variáveis do Supabase ausentes na Vercel), 502 `FALHA_BANCO` (falha do banco ou resposta sem `ok`, mensagem genérica). Erros devolvidos pelas funções do banco seguem com o corpo delas: `CABECALHO_DIFERENTE` → 422, `EM_ANDAMENTO` → 409, `SINCRONIZACAO_INVALIDA` (e qualquer outro código) → 400.
- **Banco:** funções `prog_sinc_iniciar`, `prog_sinc_lote` e `prog_sinc_concluir`, cada chamada numa transação, executáveis só pela `service_role`. Códigos (D24): `CABECALHO_DIFERENTE`, `EQUIPE_DESCONHECIDA` (nem em `public.equipes` nem em `equipe_alias`), `DATA_INVALIDA`, `NOTA_INVALIDA`, `SINCRONIZACAO_INCOMPLETA` e `REMOCAO_EM_MASSA` (erros); `LINHA_DUPLICADA` e `REMOCAO_ADIADA` (avisos); `PARAMETROS_INVALIDOS` (chamada recusada, sem gravar nada: parâmetros fora do formato, lote com mais de 500 linhas ou número de linha que não é inteiro de 1 a 2147483647; volta à API com 400). **Sem remoção quando há erro de linha:** se a sincronização teve qualquer linha rejeitada (`DATA_INVALIDA`, `NOTA_INVALIDA`, `EQUIPE_DESCONHECIDA`), nenhuma linha é marcada como removida; ela termina `ok_com_erros` com o aviso `REMOCAO_ADIADA` (sem linha) e a remoção fica para a próxima sincronização sem erros (a linha rejeitada pode continuar na planilha, como a de uma equipe que saiu do cadastro). Remoção exige sincronização completa (recebidas = `total_linhas` e cada número de linha recebido uma vez: lote repetido + lote perdido é `incompleta`), sem erro de linha e dentro do limite de remoção em massa. Origem `teste` só valida e reporta: não grava nem remove linhas da programação (chave repetida conferida só dentro do lote; completa só pela contagem: as linhas aceitas não deixam rastro do número, então os números de linha distintos não são conferidos e lote repetido + lote perdido termina `ok` no teste; limitação aceita porque o teste nunca grava nem remove) e não conta para a "última atualização" nem para a última sincronização de `v_painel_meta`. `FALHA_ENVIO` (função fora do ar; também erro inesperado do script e resposta da API fora do formato), `FALHA_LEITURA` (planilha ilegível ou aba não encontrada pelo nome) e `PROPRIEDADE_AUSENTE` (configuração do script) só vão por e-mail.
- **Variáveis de ambiente da Vercel:** `SUPABASE_URL` e `SUPABASE_CHAVE_PUBLICA` (geram `web/config.js` no build, como no painel de metas); `SUPABASE_CHAVE_SECRETA` e `SINCRONIZACAO_SEGREDO` (só a função lê).
- **Migrações:** aplicadas pelo responsável no SQL Editor do Supabase, em ordem. Não usar `supabase db push`: o projeto é compartilhado com o painel de metas e o histórico de migrações do CLI conflitaria.

## Funcionalidades
<!-- Status: planejada | em andamento | entregue. Ordem obrigatória: uma por vez, só avança com o aceite da anterior pelo responsável (D2). -->

### F1 — Protótipo visual do Painel de Execução (entregue; aceite do responsável em 11/12/2026) — prioridade da gestão
- **O quê:** página navegável `execucao.html`, com dados fictícios num arquivo local e **sem banco**, para os superiores validarem layout e indicadores antes de qualquer integração. Visual próprio (D19): sem cartões, paleta única editável, claro e escuro, menu lateral retrátil com as telas Execução, Obras e Ranking. Seções e interações em *Telas e seções*.
- **Dados fictícios:** 4 semanas, 20 a 30 equipes, 5 fiscais, os 10 motivos. Distribuição aproximada: 70% Executadas, 8% Parciais, 22% Não executadas, sendo 7% do total sem justificativa (D20). Incluir 1 equipe sem fiscal e 3 obras fora da programação, obras programadas em vários dias e para mais de uma equipe, e Parciais dos dois tipos (com e sem programação posterior, D9). Cada linha programada traz as colunas reais da programação (D15) com valores inventados. Gerados por script versionado com semente fixa (os dados fictícios podem ir ao git); toda equipe é considerada disponível em todos os dias (P15).
- **Premissas da F1 (provisórias; ajustáveis no aceite por `docs/pedidos-de-alteracao.md`):**
  - Data de referência (o "agora" do painel) fixa nos dados fictícios: 09/12/2026 10:00 (America/Belem). Os dados vão de 16/11/2026 a 12/12/2026 (seg–sáb); as linhas depois da data de referência existem só para a regra D9 e nenhum período passa da data de referência (na F1 elas ficam Aguardando).
  - Períodos e período anterior conforme a R11 (D20): o anterior só tem dias com atividade.
  - Tabela por equipe: uma linha por equipe × fiscal vigente (a equipe que trocou de fiscal no período aparece em duas linhas, R8), com linha de total igual aos indicadores.
  - O cartão Programadas mostra "N aguardando" quando houver (Aguardando não tem cartão próprio e não entra no denominador da Aderência, D20).
  - Com um fiscal escolhido, a lista de equipes mostra só as equipes dele (D20); trocar o fiscal limpa a equipe que não for dele. Combinação sem obras, vinda do endereço, mostra "sem dados no filtro".
  - Faixa visível "Protótipo — dados fictícios"; "última atualização" vem dos dados fictícios.
  - CSV: separador `;`, UTF-8 com BOM, decimal com vírgula, datas dd/mm/aaaa (abre direto no Excel em português).
- **Plano:** arquivado em `plano/arquivo/2026-12-11-feat-f1-prototipo-execucao/` (branch `feat/f1-prototipo-execucao`, D18).
- **Exemplos:**
  - Filtro "Fiscal = F2" + clique no motivo "Chuva" → todos os indicadores, gráficos e tabelas mostram só obras de equipes do F2 com motivo Chuva; o total da tabela por equipe = Não executadas do indicador.
  - Período "semana" com 100 programadas, 70 executadas, 8 parciais, 22 não executadas (7 sem justificativa), nenhuma aguardando → Aderência 70,0% e Cobertura 93,0% (R5, R6, D20).
  - Borda: filtro sem nenhuma obra → estado "sem dados no filtro", sem divisão por zero nem "NaN%".
  - Borda: a equipe sem fiscal aparece como "Sem fiscal", com alerta (R8).
- **Critérios de aceite:**
  - Todos os filtros e cliques que filtram funcionam com os dados fictícios.
  - Os números batem entre indicadores, gráficos e tabelas (cálculo de referência independente do JS, conforme o `AGENTS.md`).
  - Capturas em celular e desktop, temas claro e escuro, sem overflow; no celular, indicadores em 2 colunas e gráficos empilhados.
  - Estados de carregando, sem dados e erro existem e podem ser exibidos.
  - Nenhuma chamada ao Supabase; os dados entram por uma camada de dados única, que é a única coisa a trocar na F2.
  - Exportação CSV e XLSX das tabelas, com os filtros, a busca e a ordenação em uso; XLSX pela SheetJS Community Edition copiada para `web/vendor/` (D16), sem CDN.
  - `comUsuario`: o responsável do projeto aprova layout e indicadores (D14), com os ajustes pedidos registrados em `docs/pedidos-de-alteracao.md` (template) e, se mudarem regra, em *Decisões*. A validação com os superiores fica a cargo do responsável.

### F2 — Base de dados e programação real (planejada; plano em `plano/PLANO.md`, branch `feat/f2-base-programacao-real`)
- **O quê:** tabelas, view e RLS no Supabase (por migração versionada); carga de `equipes`, `fiscais` e `equipe_fiscal` a partir da planilha de equipes (script versionado, P9, D28); sincronização da programação por Apps Script independente (na conta do responsável, que já tem leitura), que lê a **aba única** da planilha e envia para uma função serverless na Vercel, que grava no banco com a `service_role` (D21, D23, D25); `equipe_alias` só para nomes que fujam do prefixo oficial; aviso de erros da sincronização (D24); o painel passa a mostrar as programadas reais, com status Aguardando ou Não executada com motivo "Sem justificativa" (R3, D20) até chegarem os reports (F3). Sem login (D22): sem telas de cadastro; vigências por script. Entram também os pedidos PA-002 (ranking, D26) e PA-003 (tela Obras, D27) com dados reais.
- **Exemplos:**
  - Linha (10/12/2026, "PA-ALT-O001M", obra 12345) na planilha → 1 linha em `programacao`; a próxima sincronização sem mudança não duplica.
  - Cancelamento: não vem da planilha (D30); virá dos reports de obra (F3).
  - Reprogramação: o programador insere uma nova linha com a nova data → nova linha em `programacao`; a antiga fica como está.
  - Borda: a linha some da planilha (não esperado) → recebe `removida_em`, sai de Programadas, continua no banco.
  - Borda: o cabeçalho da planilha muda → a sincronização para sem gravar, registra o erro em `sincronizacoes` e o aviso aparece (D24).
  - Borda: EQUIPE desconhecida → a linha não é gravada como válida, entra no registro de erros e gera alerta (D24).
  - Ranking (D26), equipes no período 01–05/12/2026: C com 75,0% (1º); A com 50,0% e 2 Executadas (2º); B e D com 50,0% e 1 Executada cada (3º, empatadas, em ordem de nome). Pela regra da F1 (empate só pela aderência), A, B e D dividiriam o 2º lugar. Dados do caso em `testes/fixtures/pa002_pa003.json`.
  - Obras (D27), referência 09/12/2026 10:00: obra programada em 03/12 (Parcial), 10/12 e 11/12 → dias restantes 2, conclusão 0,0%, última programação 11/12/2026, município = LOCALIDADE da linha de 11/12; obra programada em 01/12 para duas equipes (uma Executada, outra Não executada) → 1 dia programado, 1 dia Executada → 100,0%, mesmo com o filtro na equipe que não executou.
- **Critérios de aceite:** a programação de um mês bate linha a linha com a planilha; toda equipe programada tem fiscal vigente ou gera alerta; o registro de sincronizações e os erros aparecem no painel e chegam por e-mail ao responsável; o acesso anônimo só lê e não escreve (teste por script); `comUsuario`: aplicar as migrações no Supabase e instalar o Apps Script.
- **Premissas e interpretações do plano (provisórias; o aceite confirma ou troca):**
  - Tela Obras (D27): os filtros (período, fiscal, equipe, status, motivo) escolhem quais obras aparecem e valem para Programações, Executadas e Dias com programação; dias restantes, % de conclusão, última programação e município usam **todas** as linhas não removidas da obra, de qualquer equipe e data. Município = LOCALIDADE da programação mais recente da obra. Um dia conta como "dia Executada" se ao menos uma linha da obra naquele dia está Executada; os dias programados incluem os futuros.
  - Ranking (D26): mesma posição só com a mesma Aderência **e** o mesmo número de Executadas; persistindo o empate, ordem por nome. Os itens a, b e d do PA-002 seguem como na F1.
  - Linha repetida na planilha com a mesma (DATA, EQUIPE, NOTA): vale a primeira; as outras viram aviso `LINHA_DUPLICADA` (P17).
  - Proteção contra remoção em massa: se uma sincronização completa fosse marcar como removidas mais de 20 linhas **e** mais de 10% das linhas ativas antes dela (sem contar as que ela inseriu ou restaurou; exatamente 10% ainda remove), nada é removido, a sincronização fica `remocao_bloqueada` e o erro `REMOCAO_EM_MASSA` gera aviso (aba filtrada, trocada ou apagada por engano). **Quarentena** (decisão do responsável, 14/12/2026; generalizada na correção de 14/12/2026, 4ª rodada da T03): **só uma sincronização confirmada muda o conjunto de linhas ativas**. Confirmada = completa, real (`apps-script`) e que não seria bloqueada pela regra acima (`ok`, ou `ok_com_erros` que passaria na regra). Toda linha nova, e toda linha removida que reaparece (de forma comum ou já em quarentena), entra **pendente**: `removida_em` preenchido e `quarentena = true` (nada é apagado, D6), fora do painel. O concluir de uma sincronização confirmada ativa as pendentes que ela viu (contam como inseridas quando nasceram nela e como restauradas quando já existiam). Sincronização `incompleta`, `remocao_bloqueada` ou `ok_com_erros` que seria bloqueada não ativa nada: as pendentes ficam em quarentena, **persistente**, até uma sincronização confirmada as ver; o concluir devolve `quarentena` = N. Assim nenhuma rodada ruim (aba errada que terminou incompleta, com uma linha com erro ou bloqueada) põe linhas no denominador da rodada seguinte, e a aba errada repetida por várias rodadas termina sempre bloqueada sem remover as certas. Linhas ativas que reaparecem só têm os valores atualizados. Consequências aceitas: (1) linha nova de uma sincronização incompleta só aparece na próxima sincronização completa (até 3 h depois); (2) com erro de linha que deixe mais de 20 e mais de 10% das ativas sem ser vistas, as linhas novas esperam a correção do erro; (3) a planilha que troca suas linhas por outras que já existiram (aba antiga) tem a mesma forma de uma remoção em massa legítima e fica bloqueada a cada rodada. **Remoção em massa legítima** (a planilha certa perdeu de propósito mais de 20 linhas e mais de 10%, com ou sem linhas novas) sai só pelo aceite manual do responsável, documentado em `apps-script/LEIAME.md` (passo 3): ele marca como removidas as N linhas ativas que a sincronização bloqueada não viu e ativa as Q pendentes que ela viu, conferindo N, Q e que ela é a mais recente.
  - Faixa "programação desatualizada" quando a última sincronização bem-sucedida tem mais de 6 h (dois ciclos, D25).
  - E-mail (D24): enviado quando a sincronização falha (cabeçalho, envio, incompleta, remoção bloqueada) ou quando o conjunto de erros muda em relação ao último e-mail (conjunto = código e linha dos erros de `erros_lista`, mais o total `erros` quando a lista vem cortada em 50); avisos não geram e-mail. Evita repetir o mesmo e-mail a cada 3 h.
  - NOTA inválida = vazia (o formato da NOTA não foi informado; nenhuma outra regra).
  - Sem reports (P16), toda programada já passada do corte vira Não executada "Sem justificativa": a Aderência real fica perto de 0% até a F3. É o esperado nesta fase.
  - Equipes: `public.equipes` do painel de metas, só leitura (D21); CIDADE e ÁREA do `equipes.xlsx` não são carregadas na F2 (nenhuma tela usa e a tabela compartilhada não é alterada).

### F3 — Bot do Telegram: painel prioritário completo (planejada; a redefinir, P16)
> Nota de 12/12/2026: o responsável já criou um bot próprio, em paralelo (branch `feat/bot-report-diario`), que traz os reports das equipes para uma base ainda local. O webhook e o bot descritos abaixo (modelo do PRD original) podem não ser necessários; a F3 será redefinida antes de ser planejada (P16).
- **O quê:** bot criado no BotFather, com modo de privacidade desativado (/setprivacy), no grupo; webhook em função serverless validado pelo token secreto no cabeçalho; a mensagem bruta é gravada antes de qualquer leitura; o leitor do modelo fixo extrai data, equipe, código da obra, status, motivo e itens; mensagem editada atualiza o report; fila de revisão (fora do modelo, obra ou equipe desconhecida); tela de correção do fiscal com justificativa; carga do histórico pelo export JSON do Telegram Desktop.
- **Exemplos:**
  - Report no modelo, "obra 12345 executada" → `reports_execucao` com status Executada; a obra programada passa de Não executada sem justificativa (ou Aguardando) para Executada.
  - A mensagem é editada para "parcial" → o mesmo report vira Parcial (não cria outro).
  - Borda: texto fora do modelo → fica em `telegram_mensagens` e entra na fila de revisão; a obra segue Não executada sem justificativa.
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

## Regras de negócio e cálculos
- **R1 — Unidade central:** uma linha da programação (data × equipe × obra), sem as removidas. Reports e correções se ligam a ela por **código da obra + data + equipe** (D8: a mesma obra pode ser programada para várias equipes e em vários dias, então o código sozinho nunca identifica a linha).
- **R2 — Precedência do status:** correção manual > report do Telegram > regra automática. Ex.: report diz Executada e o fiscal corrige para Parcial → status final Parcial, origem "correção".
- **R3 — Status:**

  | Status | Quando | Cor fixa |
  |---|---|---|
  | Executada | Report ou correção informa obra concluída | Verde |
  | Parcial | Report ou correção informa execução parcial; a obra continua | Âmbar |
  | Não executada | Report ou correção informa não execução (**motivo obrigatório**); **ou** passou do horário de corte sem report nem correção, e então fica com o motivo **"Sem justificativa"** (D20) | Vermelho |
  | Aguardando | Dia em andamento, antes do horário de corte | Cinza claro |

  Horário de corte: sugestão 8h do dia seguinte (P2). Ex.: obra programada para 10/12, sem report → Aguardando até 11/12 às 07:59, Não executada com motivo "Sem justificativa" a partir de 11/12 às 08:00 (America/Belem). O status "Sem retorno" deixou de existir (D20).
- **R4 — Mais de um report da mesma obra no dia:** vale o mais recente. Ex.: 09:00 Parcial, 16:00 Executada → Executada.
- **R5 — Aderência (%)** = (Executadas + Parciais aderentes) ÷ (Programadas − Aguardando) × 100 (**D20: Aguardando sai do denominador, para todos os períodos; regra de Parcial provisória, D9; será revisada, P3**). Parcial aderente = a obra ainda tem outro dia programado **depois** daquela data (para qualquer equipe); Parcial sem programação posterior **não** é aderente (conta 0, pois o programador terá de reprogramar a obra). Parciais continuam aparecendo separadas nos indicadores. Ex.: 70 Executadas + 5 Parciais com programação futura, em 100 programadas sem nenhuma Aguardando → 75,0%; se 20 das 100 estiverem Aguardando → 75 ÷ 80 = 93,8%. Borda: Programadas − Aguardando = 0 → "—", não 0% nem NaN. Atenção: a classificação de uma Parcial pode mudar depois, quando o programador incluir novo dia; o número do período recalcula (a view calcula na hora, não guarda).
- **R6 — Cobertura de report (%)** = (Programadas − Não executadas sem justificativa) ÷ Programadas × 100 (D20; antes: Sem retorno). Mede a disciplina de report, não a execução. Ex.: (100 − 7) ÷ 100 = 93,0%. Aguardando conta como coberto (D17): só as sem justificativa são descontadas. Borda: Programadas = 0 → "—".
- **R7 — Motivos:** quantidade e % sobre as Não executadas. Ex.: 15 não executadas, 6 por chuva → 40,0%. "Outros" exige observação. **"Sem justificativa"** (D20) é uma categoria a mais, calculada (Não executada sem motivo, isto é, sem report após o corte); aparece no gráfico, no filtro de motivo e na lista, e não faz parte da lista de motivos cadastrados.
- **R8 — Atribuição ao fiscal:** pela vigência equipe–fiscal na data da obra (não o fiscal atual). Equipe sem fiscal vigente → "Sem fiscal" e alerta. Ex.: EQ 05 passa do F1 para o F2 em 15/12; obra de 14/12 conta para o F1, obra de 15/12 para o F2.
- **R9 — Executadas fora da programação:** reports de obras que não estavam programadas para aquela equipe naquela data. Lista à parte; não entram em Programadas nem na aderência. Obra executada em data diferente da programada → P3.
- **R10 — Produção (F5):** itens = soma das quantidades por item; R$ = soma de quantidade × preço unitário vigente na data do report. Valores gerenciais, não são medição oficial.
- **R11 — Variação contra o período anterior:** cada indicador compara com o período imediatamente anterior de mesma duração. Ex.: semana 08–14/12 contra 01–07/12. Usa os mesmos filtros de fiscal, equipe, status e motivo; só o período muda.
  Definições (D20; o período anterior só considera **dias com atividade**: dias com programação OU apontamento/report, na base inteira e sem filtros, até a data de referência; dia vazio, como um domingo sem nada, é pulado), sempre até a data de referência:
  - hoje → contra o último dia com atividade antes de hoje; ontem → contra o último dia com atividade antes de ontem. Ex.: segunda 07/12 compara com sábado 05/12 se o domingo não teve atividade, ou com domingo 06/12 se teve.
  - semana = de segunda até a data de referência (semana de segunda a domingo). Compara com os **primeiros N dias com atividade da semana anterior**, sendo N o número de dias com atividade da semana atual até agora. Ex.: 07–09/12 tem 3 dias com atividade → compara com os 3 primeiros dias com atividade de 30/11–06/12.
  - mês = do dia 1 até a data de referência. Compara com os **primeiros N dias com atividade do mês anterior** (N = dias com atividade do mês atual até agora). Ex.: 01–09/12 tem 8 dias → compara com os 8 primeiros de novembro.
  - personalizado = os N dias com atividade imediatamente anteriores ao início (N = dias com atividade do período). *(Interpretação nossa; o responsável não detalhou este caso.)*
  - Exibição: contagens com a diferença absoluta (ex.: +5); percentuais com a diferença em pontos percentuais, 1 casa (ex.: +2,3 p.p.). Período anterior sem dias com atividade ou com Programadas = 0 → variação "—".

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
3. **Indicadores:** Programadas, Executadas, Parciais, Não executadas, Aderência %, Cobertura de report % — cada um com a variação contra o período anterior (R11).
4. **Status por dia:** barras empilhadas por dia, nas cores fixas (R3).
5. **Motivos de não execução:** barras horizontais da maior para a menor, com quantidade e %.
6. **Aderência por fiscal:** barras horizontais ordenadas, com o número de programadas ao lado.
7. **Tabela por equipe:** equipe, fiscal, programadas, executadas, parciais, não executadas, aderência %; ordenável por qualquer coluna.
8. **Obras não executadas:** data, equipe, fiscal, código da obra, status, motivo, observação, trecho do report; busca por código.
9. **Executadas fora da programação:** lista curta e recolhível (R9).

Interações: clicar num motivo, fiscal ou equipe filtra a página inteira (clicar de novo desfaz); clicar numa obra abre o detalhe (linha da programação com as colunas de D15 + report original + correção, se houver); tabelas exportam CSV e XLSX.
Estados: carregando, sem dados no filtro, erro. Celular: indicadores em 2 colunas e gráficos empilhados.
Interface em português; datas dd/mm/aaaa; fuso America/Belem.

Painéis futuros, com os mesmos filtros: Tempos de Turno (F4), Produção e Rankings (F5), Adoção do bot (F6). Telas de cadastro (adiadas até haver login, D22), fila de revisão e correção (F3).

## Indicadores e metas
| Indicador | Fórmula | Unidade | Meta / faixas | Fonte |
|---|---|---|---|---|
| Programadas | linhas de `v_execucao_programacao` no filtro, sem removidas (R1) | obras | — | `programacao` |
| Executadas / Parciais / Não executadas | contagem por status final (R2, R3) | obras | — | view |
| Aderência | R5 | % (1 casa) | a definir | view |
| Cobertura de report | R6 | % (1 casa) | a definir | view |
| Motivos | R7 | obras e % | — | view + `motivos` |
| Executadas fora da programação | R9 | obras | — | `reports_execucao` |
| Produção (F5) | R10 | itens e R$ | — | `report_itens` + `precos_itens` |
| Adoção do bot (F6) | reports pelo bot ÷ reports totais | % | ≥ 90% por 4 semanas para avançar | `reports_execucao` (origem) |
| Leitura automática (F3) | reports lidos sem intervenção ÷ reports no modelo | % | ≥ 95% (sugerida) | `telegram_mensagens` |

## Acesso e publicação
- Na F2 não há login (D22): leitura anônima só do necessário, RLS ligado, nenhuma escrita anônima. O login com Supabase Auth e os perfis leitor, contribuidor e administrador ficam para a fase em que o fiscal corrige dados (F3); o painel de metas hoje não tem login.
- Contribuidor só grava correções das equipes sob sua responsabilidade na data da obra; nenhuma escrita anônima.
- Segredos (token do bot, `service_role`, token do webhook) só em variáveis de ambiente da hospedagem; nunca no código publicado.
- Hospedagem: Vercel (D21): site estático `web/` (com `config.js` gerado no build) e a função `api/programacao` (ver *Sincronização da programação*).
- Atualização: programação a cada 3 horas (D25); reports no dia seguinte; tempos diários. "Última atualização" vem de `sincronizacoes`.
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
- **Interface:** responsiva, temas claro e escuro, visual próprio (D19).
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
| D15 | 09/12/2026 | O código da obra na programação é a coluna **NOTA**. Colunas da programação (template `template-prog.xlsx`, fora do git): DATA, SEMANA, NOTA, STATUS, POSTE, INTERVENÇAO, PEP, DESCRIÇÃO, LOCALIDADE, EQUIPE, CLIENTES ATENDIDOS, OBSERVAÇÃO. A F1 usa essas colunas com valores fictícios; a coluna STATUS da planilha não é o status de execução (R3) | Resposta do responsável com o template; responde em parte P1 |
| D16 | 09/12/2026 | Exportação XLSX com a SheetJS Community Edition **0.20.3** (licença Apache-2.0), copiada para `web/vendor/sheetjs/` com a licença e o SHA-256 registrados; nada de CDN em tempo de execução. Versão e licença conferidas em `cdn.sheetjs.com/xlsx-latest/package/package.json` em 09/12/2026 (o pacote `xlsx` do npm está desatualizado) | Fecha P7: o painel de metas não tem biblioteca XLSX; arquivo local funciona sem rede |
| D17 | 09/12/2026 | Aguardando conta como coberto na Cobertura de report; a fórmula da R6 não muda | Resposta do responsável; fecha a primeira parte de P4 |
| D18 | 09/12/2026 | Uma branch por fase, criada da `main` atualizada, com nome `feat/f<N>-<assunto-kebab>` (F1: `feat/f1-prototipo-execucao`); nada de commit direto na `main`; a fase só entra na `main` após o aceite, por merge feito pelo responsável | Regra do responsável (também no `AGENTS.md`) |
| D19 | 11/12/2026 | O visual do painel de metas deixa de ser exigido e o visual antigo foi descartado. Vale o visual próprio do experimento (papel e tinta: sem cartões, cor só onde há problema; Executada e melhorias em verde, Parcial hachurado em amarelo; mini-barras na Aderência; marca HOJE; menu lateral retrátil com ilha animada; gráfico de linhas Programadas × Executadas por dia, com Executadas = Executada + Parcial). Toda cor fica em `web/css/paleta.css`. Telas novas **Obras** e **Ranking** (ordenado pela Aderência de fiscais e equipes) entram na F1; os campos município, dias restantes e % de conclusão da tela Obras dependem da importação da F2 (PA-003); regras do ranking em PA-002 | Decisão do responsável, a partir do experimento `feat/f1-experimento-visual-gauge` (PA-001) |
| D20 | 11/12/2026 | (1) **Aguardando sai do denominador da Aderência**, para todos os períodos: Aderência = (Executadas + Parciais aderentes) ÷ (Programadas − Aguardando). (2) **Período anterior só com dias com atividade** (programação ou apontamento), pulando dias vazios: hoje/ontem → último dia com atividade antes; semana e mês → primeiros N dias com atividade da semana/mês anterior (N = dias com atividade do período atual); personalizado → N dias com atividade imediatamente antes. Semana segue de segunda a domingo. (3) **O status "Sem retorno" foi extinto**: programada sem report após o corte vira **Não executada com motivo "Sem justificativa"**, nova categoria no gráfico e no filtro de motivos; a Cobertura de report passa a ser (Programadas − sem justificativa) ÷ Programadas; o cartão "Sem retorno" saiu da faixa (6 indicadores). (4) **Filtro de equipe depende do fiscal**: com um fiscal escolhido, só as equipes dele aparecem; trocar o fiscal limpa a equipe incompatível | Respostas do responsável ao aceite da F1 (P4, R11) |
| D21 | 12/12/2026 | Hospedagem na **Vercel**. Mesmo projeto Supabase do painel de metas, compartilhando a base de equipes, **desde que** as equipes do `equipes.xlsx` sejam as mesmas do painel de metas (conferência do responsável, P5). Tabelas novas deste projeto ficam separadas; nenhuma tabela do painel de metas é alterada sem decisão | Resposta do responsável; o painel de metas já publica na Vercel |
| D22 | 12/12/2026 | A F2 **não tem login** (P6, opção a): RLS ligado, leitura anônima só do necessário, escrita só pela função serverless; cadastro de equipe × fiscal por script versionado; telas de cadastro e login ficam para a F3 | Resposta do responsável; a F2 só lê e exibe |
| D23 | 12/12/2026 | Programação: **aba única** com toda a programação; EQUIPE vem no prefixo oficial; SEMANA é o número da semana (semana 50 em 12/12/2026). A linha **nunca é apagada do banco**. Reprogramação é uma linha nova inserida pelo programador; o cancelamento não tem reprogramação. **A coluna STATUS da planilha não é usada** (14/12/2026): ela registra pendências e fases da obra (projeto feito ou aprovado, material designado, concluída, paga etc.), nada da execução; o Apps Script pode ignorá-la. Ajusta D15. Como o cancelamento aparece sem o STATUS: P1 | Resposta do responsável (P1 a, b, c, d); o template traz "LIBERADA", coerente com fase da obra |
| D24 | 12/12/2026 | Erros da sincronização são **avisados e fáceis de achar**: cabeçalho diferente (para sem gravar), EQUIPE desconhecida, DATA ou NOTA inválida (linha vai para o registro de erros, as demais seguem). Cada erro grava código, linha e mensagem em `sincronizacoes`; o painel mostra uma faixa de alerta e o Apps Script manda e-mail ao responsável. O endereço fica nas propriedades do script (não no git) | Pedido do responsável (P1 f); o formato do aviso é proposta provisória; e-mail informado em 14/12/2026 |
| D25 | 12/12/2026 | A programação não muda durante o dia, então a sincronização roda **a cada 3 horas** (14/12/2026). Os reports chegam só no dia seguinte, coerente com o corte de 8h do dia seguinte (D10). A conta do Apps Script é a do responsável (P10) | Resposta do responsável |
| D26 | 12/12/2026 | **Ranking (PA-002):** ordem decrescente de Aderência; empate desfeito por quem tem mais Executadas (substitui o desempate por programadas da F1; muda o JS, os dados fictícios e o cálculo de referência juntos). As demais decisões provisórias do PA-002 seguem valendo até contestação | Resposta do responsável |
| D27 | 12/12/2026 | **Tela Obras (PA-003):** município = coluna LOCALIDADE; dias restantes = dias com programação da obra **depois da data de referência**; % de conclusão = dias Executada ÷ dias programados da obra (Parcial não conta). O período do filtro define **quais obras** aparecem, mas não corta datas: dias restantes, % e "data da última programação" olham todas as programações da obra, mesmo as posteriores ao período. Na Execução nenhum período passa da data de referência (premissa da F1) | Resposta do responsável (P4, parte aberta, e PA-003) |
| D28 | 12/12/2026 | Carga das equipes a partir do `equipes.xlsx` (fora do git; 21 equipes, 5 fiscais, todas "EM OPERAÇÃO"; colunas EQUIPE, FISCAL, CIDADE, ÁREA e outras). O arquivo não tem vigência: as vigências iniciais começam em **02/06/2026**, sem fim (14/12/2026). O responsável já incluiu as equipes no Supabase | Resposta do responsável |
| D29 | 12/12/2026 | A disponibilidade das equipes (P15) virá de um site, extraída por um bot, como o bot de turnos do GPM. Fica fora da F2; as regras em R3, R5 e R6 seguem em aberto | Resposta do responsável |
| D30 | 14/12/2026 | Cancelamento **não é registrado na planilha de programação**; o registro virá dos reports de obra (F3). Na F2 nenhuma linha é tratada como cancelada (resposta P1, opção d) | Resposta do responsável |
| D31 | 14/12/2026 | Privacidade da F2: **opção A**, leitura anônima das tabelas liberadas, inclusive `programacao.colunas`, não é preocupação por ora (sem login, D22). Reavaliar antes de ampliar o público | Resposta do responsável |
| D32 | 14/12/2026 | `fiscais` guarda só o nome (e ativo); **contato fora de escopo**: a informação não existe na fonte | Resposta do responsável |

## Glossário
- **Programação** — planilha com o que cada equipe deve executar em cada dia.
- **Report** — mensagem diária da equipe no grupo do Telegram, no modelo fixo, informando a execução de cada obra.
- **Prefixo** — identificação oficial da equipe. **Alias** — outro nome da mesma equipe numa fonte.
- **Fiscal** — responsável por um grupo de equipes, com vigência.
- **Status:** Executada, Parcial, Não executada, Aguardando (R3, D20).
- **Sem justificativa** — motivo calculado da Não executada que passou do horário de corte sem report nem correção (D20; antigo status "Sem retorno").
- **Aderência** — R5. **Cobertura de report** — R6.
- **Executada fora da programação** — R9.
- **Fila de revisão** — mensagens que o leitor do modelo não conseguiu ler, para o fiscal tratar.
- **Sincronização** — uma cópia completa da aba da programação para o banco, enviada em lotes e registrada em `sincronizacoes`.
- **Linha removida** — linha que estava na planilha e sumiu; fica no banco com `removida_em` e sai de Programadas (D6).
- **Painel de metas** — painel de produtividade existente (`painel-indicadores`, a confirmar em P5).
- **NOTA** — coluna da programação com o código da obra (D15).
- **STATUS (coluna da programação)** — campo original da planilha (o template traz "LIBERADA"): pendências e fases da obra, não a execução (R3). Não é usada (D23); pode aparecer no detalhe da obra.
- **Data de referência** — o "agora" usado nos cálculos de período e de status; na F1 é fixa e vem dos dados fictícios.
- **Disponibilidade da equipe** — se a equipe podia trabalhar no dia (folga, férias, desmobilização); ainda não prevista (P15).

## Perguntas em aberto
- **P1 — Amostra da programação** (responsável do projeto; F2): **respondida (D15, D23, D24, D30)**. O cancelamento não é registrado na planilha; vem dos reports de obra (F3). Na F2 nenhuma linha é tratada como cancelada.
- **P2 — Regras da gestão** (F1): horário de corte da Não executada sem justificativa (sugestão 8h do dia seguinte); lista oficial de motivos (pode começar com a sugerida).
- **P3 — Parcial e datas** (gestão; F1): Parcial: regra provisória em D9/R5, revisão adiada por decisão do responsável. Ainda aberto: como tratar obra executada em data diferente da programada (conta como executada, fora da programação ou as duas)?
- **P4 — Detalhes de cálculo** (gestão; F1): **fechado (D17, D20, D27)**. Ainda aberto: a interpretação do período personalizado (R11).
- **P5 — Painel de metas, hospedagem e Supabase:** hospedagem **fechada (D21: Vercel)**. O responsável já incluiu as equipes no Supabase (14/12/2026). Aberto: conferir, na carga, se os prefixos batem com os da tabela `equipes` do painel de metas, se for a mesma.
- **P6 — Login e perfis:** **fechada para a F2 (D22: sem login)**. Reabre na F3, quando o fiscal precisar corrigir dados.
- **P7 — Exportação XLSX:** **fechada (D16)** — SheetJS Community Edition local em `web/vendor/`.
- **P8 — Modelo fixo do report** e 3 a 5 reports reais (responsável; F1 desejável, F3).
- **P9 — Planilha de equipes e fiscais (Excel):** **respondida (D28)**: vigências iniciais desde 02/06/2026. Aberto: se a programação tiver obras anteriores a essa data, elas ficam "Sem fiscal" (R8).
- **P10 — Conta Google com leitura da programação:** **respondida (D25)**: a conta do responsável. O responsável cola e autoriza o Apps Script e cria o gatilho (`comUsuario`).
- **P11 — Tempos de turno:** é a mesma extração do painel de metas? Formato do arquivo (responsável; F4).
- **P13 — Bot de solicitações de alteração da produção (F7):** a alteração é aplicada na hora pelo bot (com auditoria) ou só depois de aprovada por alguém (quem)? A mensagem traz equipe + obra + data + itens e quantidades novos, e justificativa? Por que o fiscal altera a produção: o report da equipe veio errado ou incompleto? Ele também altera o status por esse bot ou só pela tela (F3)?
- **P14 — Produção em obra de vários dias (F5):** se o report de cada dia traz as quantidades só daquele dia, a produção soma sem duplicar; se traz o acumulado, duplica. Qual é o caso (P8/P12)?
- **P12 — Preços e itens:** fonte dos preços e se os reports trazem itens e quantidades (responsável e gestão; F5).
- **P15 — Disponibilidade das equipes** (responsável): a fonte será um site lido por um bot, como o dos turnos do GPM (D29), fora da F2. Aberto: a tabela `equipe_indisponibilidade` (equipe, início, fim, motivo) e o impacto em R3 (dia indisponível não gera Não executada sem justificativa?), R5 e R6 (sai do denominador?). Na F1 e na F2 toda equipe é considerada disponível em todos os dias.
- **P16 — Bot de reports em paralelo e a F3** (responsável): os reports ainda não chegam ao Supabase; o responsável pode fazer essa mudança. **Não entram na F2** (o propósito da F2 é a programação real); entram na F3. Aberto: formato dos reports no bot (campos, status, motivos, itens) e se o webhook e o leitor do modelo seguem necessários. Decidir antes de planejar a F3.
- **P17 — Linhas repetidas na programação** (responsável; F2): a planilha pode ter a mesma NOTA duas vezes para a mesma equipe no mesmo dia (ex.: dois postes)? Provisório: vale a primeira linha e as outras viram aviso `LINHA_DUPLICADA`, sem e-mail. Se for comum, a chave da R1 (data × equipe × obra) precisa ser revista.
