# Plano — F2: Base de dados e programação real

**Objetivo:** a programação real da planilha (aba única, só leitura) chega ao Supabase a cada 3 h (Apps Script → `POST /api/programacao` na Vercel → funções do banco com a `service_role`). Fiscais e vigências são carregados do `equipes.xlsx`. O painel lê só com a chave pública, pela camada de dados (o modo fictício continua para os testes), mostra a faixa de erros da sincronização (e o responsável recebe e-mail) e aplica as regras PA-002 (D26) e PA-003 (D27). Pronto quando `python scripts/verificar_f2.py` sai 0, um mês bate linha a linha com a planilha (T25) e o responsável dá o aceite (T26).

**Branch:** `feat/f2-base-programacao-real` (D18; já criada). Nada de commit na `main`; push e merge só com a confirmação do responsável.

**PRD desta entrega:** *Funcionalidades › F2* (Exemplos, Critérios, **Premissas e interpretações do plano**), *Modelo de dados* e *Sincronização da programação (F2)* (contrato da API, tabelas, códigos de erro, variáveis), *Acesso e publicação*, R1, R3, R5, R8, D1, D6, D8, D9, D15, D20–D29, P1, P5, P9, P15, P16, P17. As tarefas citam essas seções em `prd`.

**Plano anterior:** F1 arquivada em `plano/arquivo/2026-12-11-feat-f1-prototipo-execucao/`.

**Verificação geral:** `python scripts/verificar_f2.py` (criado na T19; inclui todos os passos da F1).

## Tarefas
| id | título | tam. | motor | agente / modelo | depende de |
|---|---|---|---|---|---|
| T01 | Banco de testes local com PGlite | M | claude | executor / sonnet | — |
| T02 | Migração 1: tabelas, RLS e permissões | **G** | claude | analista-dados / opus | T01 |
| T03 | Migração 2: funções de sincronização | **G** | claude | analista-dados / opus | T02 |
| T04 | Migração 3: `fn_execucao_programacao` e views | M | claude | analista-dados / sonnet | T02 |
| T05 | Função `POST /api/programacao` | M | claude | executor / sonnet | — |
| T06 | Apps Script: lógica pura (`Logica.gs`) | M | dsh | executor / dsh | — |
| T07 | Apps Script: `Codigo.gs`, manifesto, LEIAME | M | claude | executor / sonnet | T06 |
| T08 | Leitor mínimo de xlsx (stdlib) | P | dsh | executor-leve / dsh | — |
| T09 | Carga de fiscais e vigências (`equipes.xlsx`) | M | claude | analista-dados / sonnet | T01, T02, T08 |
| T10 | Conferência linha a linha planilha × banco | M | claude | analista-dados / sonnet | T02, T08 |
| T11 | Teste de acesso anônimo (`testar_acesso.py`) | M | claude | executor / sonnet | T02, T03, T04 |
| T12 | PA-002/PA-003 no cálculo de referência + fixture | M | claude | analista-dados / sonnet | — |
| T13 | PA-002/PA-003 no JS (`metricas.js`) | M | dsh | executor / dsh | T12 |
| T14 | Telas Obras e Ranking + `conferir_tela` | M | dsh | executor / dsh | T12, T13 |
| T15 | Camada de dados Supabase + fictício | M | claude | executor / sonnet | T04 |
| T16 | Faixa de alerta da sincronização e selo fictício | M | dsh | executor / dsh | T15 |
| T17 | Publicação Vercel: `config.js`, `vercel.json`, `.env.exemplo` | M | claude | executor / sonnet | — |
| T18 | Conferência visual: estados novos e capturas | M | dsh | executor / dsh | T14, T16 |
| T19 | `verificar_f2.py`, Comandos do AGENTS.md, LEIAMEs | M | dsh | executor / dsh | T03, T05, T07, T09, T10, T11, T13, T17, T18 |
| T20 | **Usuário:** responder P1 (cancelamento) | P | usuário | — | — |
| T21 | **Usuário:** aplicar as migrações (SQL Editor) | P | usuário | — | T19 |
| T22 | **Usuário:** carga de fiscais e vigências no banco | P | usuário (+ Claude roda os scripts) | — | T21 |
| T23 | **Usuário:** publicar na Vercel (preview) | P | usuário | — | T19, T21 |
| T24 | **Usuário:** instalar o Apps Script e o gatilho | P | usuário | — | T22, T23 |
| T25 | Conferência com dados reais | M | claude | analista-dados / sonnet | T24 |
| T26 | **Usuário:** aceite da F2 | P | usuário | — | T20, T25 |

### Ondas de paralelismo (sem arquivos em comum)
1. T01, T05, T06, T08, T12, T17 (e T20, pergunta ao usuário, a qualquer momento)
2. T02, T07, T13
3. T03, T04, T09, T10, T14
4. T11, T15
5. T16
6. T18
7. T19 (fecha tudo o que é local)
8. T21 → T22 e T23 (em paralelo) → T24 → T25 → T26

Independência do cálculo (como na F1): T12 (Python) não lê `web/js/`; T13 (JS) não lê `scripts/referencia.py`; os dois são conferidos contra a fixture escrita à mão (abaixo) e contra o gabarito. A view SQL (T04) é cruzada com o contrato fictício já verificado na F1 (caso f). Só a T12 regrava `testes/gabarito.json`; só a T18 regrava `plano/visual/capturas/`; ninguém regrava `web/ficticio/` (os números da F1 não mudam).

## Arquivos novos
```
package.json, package-lock.json            T01 (PGlite, só testes; sem "type")
testes/banco/{supabase_stub.sql, banco.mjs, *.test.mjs}   T01–T04, T09
supabase/migrations/20261215120000_f2_tabelas.sql        T02
supabase/migrations/20261215120100_f2_sincronizacao.sql  T03
supabase/migrations/20261215120200_f2_views.sql          T04
api/programacao.js + testes/api/                          T05
apps-script/{Logica.gs, Codigo.gs, appsscript.json, LEIAME.md} + testes/apps-script/   T06, T07
scripts/{xlsx_simples, carregar_equipes, conferir_programacao, testar_acesso, gerar_config_web, verificar_f2}.py + testes/py/
testes/fixtures/pa002_pa003.json          T12
web/js/dados_supabase.js                  T15
web/js/secoes/sincronizacao.js            T16
vercel.json, .env.exemplo                 T17
supabase/LEIAME.md                        T19
```
Fora do git (já no `.gitignore`): `.env`, `web/config.js`, `dados/` (`carga_equipes.sql`, `programacao.xlsx`), `*.xlsx` (`equipes.xlsx`, `template-prog.xlsx`), `node_modules/`.

## Contrato de dados (o mesmo da F1, `versao: 1`)
A camada de dados entrega ao resto do painel exatamente o contrato da F1 (`plano/arquivo/2026-12-11-feat-f1-prototipo-execucao/PLANO.md` › *Contrato de dados F1*), com as diferenças abaixo, para que só `web/js/dados.js` e `web/js/dados_supabase.js` saibam de onde vêm os dados.

| Campo | Fictício (F1) | Supabase (F2) |
|---|---|---|
| `meta.fonte` / `meta.aviso` | `"ficticio"` / `"Dados fictícios"` | `"supabase"` / `null` |
| `meta.referencia` | fixa, `2026-12-09T10:00:00-03:00` | `v_painel_meta.agora` (sempre com `-03:00`; `formato.dataHora` depende disso) |
| `meta.ultima_atualizacao` | fixa | `v_painel_meta.ultima_atualizacao` (pode ser `null` → "—") |
| `meta.sincronizacao` (novo, opcional) | só com `?simular=alerta\|atrasada` | `v_painel_meta.ultima_sincronizacao` + `erros_lista`/`avisos_lista` |
| `fiscais[].id`, `programacao[].fiscal`, `vigencias[].fiscal` | `"F1"`…`"F5"` | `String(fiscais.id)` (texto: `estado.js` compara com `===`) |
| `equipes[]` | `{prefixo, polo, ativa}` | `v_painel_equipes` (`polo` = regional) |
| `programacao[].id` | `"P0001"` | `String(id)` |
| `programacao[].status` / `origem` | de reports, correção ou automático | só automático (Aguardando ou Não executada sem motivo) |
| `programacao[].prog` | 12 colunas inventadas | `colunas` (12 colunas reais da D15, texto como aparece na planilha) |
| `reports`, `correcao`, `fora_programacao` | preenchidos | `[]`, `null`, `[]` (P16) |

Fonte: `?fonte=ficticio|supabase` manda; sem o parâmetro, `http(s)` = Supabase e `file://` = fictício (testes e capturas abrem por `file://`, sem rede).

## Fixture PA-002/PA-003 (`testes/fixtures/pa002_pa003.json`, T12; usada por T12 e T13)
Base no formato do contrato, `meta.referencia` = `2026-12-09T10:00:00-03:00`. Fiscais `F1`, `F2`; vigências desde 2026-11-01 sem fim: `EQ A` e `EQ B` → F1; `EQ C` e `EQ D` → F2. Motivos 1–3 (nomes da lista do PRD). LOCALIDADE `Município 1` em todas as linhas, exceto X09 e X12 (`Município 2`) e X13 (`Município 3`).

| id | data | equipe | obra | status | motivo | posterior | origem |
|---|---|---|---|---|---|---|---|
| X01 | 2026-12-01 | EQ A | 100 | Executada | — | false | report |
| X02 | 2026-12-02 | EQ A | 101 | Executada | — | false | report |
| X03 | 2026-12-03 | EQ A | 102 | Não executada | 1 | false | report |
| X04 | 2026-12-04 | EQ A | 103 | Não executada | null | false | automático |
| X05 | 2026-12-01 | EQ B | 100 | Não executada | 2 | false | report |
| X06 | 2026-12-02 | EQ B | 104 | Executada | — | false | report |
| X07 | 2026-12-01 | EQ C | 105 | Executada | — | false | report |
| X08 | 2026-12-02 | EQ C | 106 | Parcial | — | true | report |
| X09 | 2026-12-03 | EQ C | 107 | Parcial | — | true | report |
| X10 | 2026-12-04 | EQ C | 108 | Não executada | 3 | false | report |
| X11 | 2026-12-08 | EQ C | 106 | Não executada | null | false | automático |
| X12 | 2026-12-10 | EQ C | 107 | Aguardando | — | true | automático |
| X13 | 2026-12-11 | EQ C | 107 | Aguardando | — | false | automático |
| X14 | 2026-12-03 | EQ D | 109 | Executada | — | false | report |
| X15 | 2026-12-05 | EQ D | 110 | Não executada | 1 | false | report |

Resultados esperados (escritos à mão a partir do PRD; o código não gera este bloco):
- **Cenário `periodo`** `{p: pers, ini: 2026-12-01, fim: 2026-12-05}`
  - Ranking de equipes: `EQ C|F2` pos 1, 75,0%, 1 exec.; `EQ A|F1` pos 2, 50,0%, 2 exec.; `EQ B|F1` pos 3, 50,0%, 1 exec.; `EQ D|F2` pos 3, 50,0%, 1 exec. (nesta ordem).
  - Ranking de fiscais: `F2` pos 1, 66,666…% (4/6), 2 exec.; `F1` pos 2, 50,0%, 3 exec.
  - Obras: 11, na ordem `107, 106, 110, 103, 108, 102, 109, 101, 104, 100, 105`. Obra 100: programadas 2, executadas 1, dias 1, última 2026-12-01, restantes 0, conclusão 100,0, município `Município 1`. Obra 106: programadas 1, executadas 0, dias 1, última 2026-12-08, restantes 0, conclusão 0,0. Obra 107: programadas 1, executadas 0, dias 1, última 2026-12-11, restantes 2, conclusão 0,0, município `Município 3`. Obras de uma linha: conclusão 100,0 se Executada, 0,0 se não; restantes 0; última = a própria data.
- **Cenário `periodo-eq-b`** = `periodo` + `eq: EQ B`: obras `104, 100`; obra 100 com programadas 1, executadas 0 e conclusão **100,0** (o dia 01/12 tem a linha Executada da EQ A: os filtros não cortam o cálculo D27).
- **Cenário `semana-seguinte`** `{p: pers, ini: 2026-12-06, fim: 2026-12-09}`: só a obra 106 (última 2026-12-08, conclusão 0,0, restantes 0); a obra 107 não aparece (nenhuma linha no período). Ranking de equipes: `EQ C|F2` pos 1, 0,0%, 0 exec.

## Riscos
- **Remoção indevida em massa** (aba filtrada, trocada ou sincronização cortada no meio): só a sincronização completa (recebidas = total) remove, e a proteção `REMOCAO_EM_MASSA` bloqueia acima de 20 linhas e 10% (premissa provisória). Linha nunca é apagada (D6).
- **Projeto Supabase compartilhado com o painel de metas (D21):** nenhuma alteração nem FK em `public.equipes`; migrações aplicadas no SQL Editor (não `supabase db push`, que conflitaria com o histórico do outro repositório); T21 confere que `public.equipes` não mudou. O nome `turnos` já existe lá: a F4 precisa de outro.
- **Permissões padrão do Supabase** (grant total a `anon` em tabelas novas; `execute` a PUBLIC em funções): revoke explícito nas migrações, testado no PGlite (T02, T03) e no banco real (T11/T21) com tentativas de escrita que só a permissão pode barrar (nada é gravado mesmo com RLS errada).
- **PGlite pode não ter tudo** (tzdata, papéis, `security_invoker`): T01 prova cada capacidade antes; o que faltar vira alternativa registrada, e a conferência real (T21, T25) cobre o resto.
- **Limite de 1000 linhas do PostgREST**: paginação obrigatória no front (T15) e na conferência (T10); teste com 2.500 linhas.
- **Volume crescente**: a sincronização manda a aba inteira em lotes de 500 a cada 3 h, e o painel carrega toda a programação (D27 olha todas as datas da obra). Aceitável para a F2; meta de 3 s (RNF) a medir na T25. Se crescer demais: janela de datas no painel e sincronização incremental (decisão futura).
- **Planilha real diferente do template**: cabeçalho na linha 2 com espaços no fim de "DESCRIÇÃO " e "LOCALIDADE " (conferido no template em 14/12/2026); a busca do cabeçalho e a comparação sem espaços cobrem isso. Formato real de DATA e NOTA só se confirma na T24 (DATA por `getValues` no fuso da planilha; NOTA só exige não vazia).
- **Linhas repetidas (P17)** e **cancelamento (P1)**: regras provisórias ou ausentes; T20 e o aceite decidem. Se a resposta da P1 exigir regra, entram tarefas novas.
- **Aderência real perto de 0% até a F3** (sem reports, P16): esperado; avisar os gestores antes de mostrar a URL.
- **Apps Script e Vercel só se confirmam no ambiente real**: escopos, gatilho, e-mail, build com `config.js` e `api/` na raiz (T17 confere na documentação; T23 e T24 conferem de verdade).
- **Dados reais** (nomes de fiscais, NOTAs): só em `dados/` e no banco; nenhum arquivo versionado. `verificar_f2.py` procura chaves em todo arquivo do git.

## Resumo de esforço
- **26 tarefas:** 2 G (T02, T03), 17 M, 7 P (T08 e as 6 do usuário).
- **Motor:** dsh 7 (T06, T08, T13, T14, T16, T18, T19); Claude 13 (T01–T05, T07, T09–T12, T15, T17, T25: esquema, SQL, segurança, integração e números); usuário 6 (T20–T24, T26).
- **Paralelo:** a onda 1 tem 6 tarefas independentes (banco, API, Apps Script, xlsx, cálculo de referência, publicação); banco, Apps Script e telas seguem em trilhas separadas até a T19.

## Recomendação de execução
`/ai-kit:executar` **supervisionado** nas ondas 1–3, revisando o resultado das duas G (T02, T03) e da T04 antes de seguir: são a base de segurança e de todos os números. Vale a revisão independente do Copilot (`copilot -p … --agent ai-kit-revisor`) sobre as três migrações antes da T21, porque elas vão para um banco compartilhado. Da onda 4 até a T19 as tarefas têm verificação automática (`node --test`, `unittest`, `conferir_tela`, `conferir_interacao`) e podem seguir em modo autônomo (`/goal`), parando na T19. Da T21 em diante cada passo depende do responsável (SQL, Vercel, Apps Script) e da conferência no ambiente real. A T20 (P1) pode ser perguntada já.
