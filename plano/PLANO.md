# Plano — F1: Protótipo visual do Painel de Execução

**Objetivo:** `web/execucao.html` navegável com dados fictícios, sem Supabase, no visual do painel de metas, com todas as seções, filtros e interações; todo número da tela confere com um cálculo de referência independente (Python); capturas sem overflow; exportação CSV/XLSX; aceite do responsável.

**Branch:** `feat/f1-prototipo-execucao` — regra de uma branch por fase (`AGENTS.md` › Regras deste projeto; `PRD.md` D18). Nada de commit na `main`; merge só pelo responsável após o aceite.

**PRD desta entrega:** *Funcionalidades › F1* (inclui *Premissas da F1*), *Regras de negócio* R1–R9 e R11 (R11 com definições provisórias de período), *Telas e seções*, *Decisões* D8, D9, D14–D18, *Perguntas* P1, P4, P15. As tarefas citam essas seções em `prd`; o orquestrador cola o texto delas no brief.

**Verificação geral:** `python scripts/verificar_f1.py` (criado em T21). Ferramentas já presentes na máquina: Python 3.15, Node 26, Chrome e Edge. Nenhuma dependência a instalar (sem pytest, sem npm).

## Tarefas
| id | título | tam. | agente / modelo | depende de |
|---|---|---|---|---|
| T01 | Criar a branch da F1 a partir da main | P | executor-leve / haiku | — |
| T02 | Estrutura: HTML, tokens CSS copiados, tema, stubs | M | executor / sonnet | T01 |
| T03 | SheetJS CE 0.20.3 local em `web/vendor/` | P | executor-leve / haiku | T01 |
| T04 | Gerador de dados fictícios (semente fixa) | M | executor / sonnet | T01 |
| T05 | Cálculo de referência Python, cenários e gabarito | **G** | executor / opus (high) | T04 |
| T06 | Camada de dados única (`dados.js`) | P | executor-leve / haiku | T04 |
| T07 | Formatação pt-BR, períodos (R11) e carregador de testes Node | M | executor / sonnet | T01 |
| T08 | Métricas JS conferidas contra o gabarito | M | executor / sonnet | T05, T07 |
| T09 | Estado dos filtros na URL (`estado.js`) | P | executor-leve / haiku | T07 |
| T10 | App: filtros, cabeçalho, estados e orquestração | M | executor / sonnet | T02, T06, T08, T09 |
| T11 | Navegador headless e `conferir_tela.py` | M | executor / sonnet | T05, T10 |
| T12 | Indicadores (7 cartões + variação) | P | executor-leve / haiku | T11 |
| T13 | Gráficos SVG + Status por dia | M | executor / sonnet | T11 |
| T14 | Motivos + Aderência por fiscal (clique filtra) | M | executor / sonnet | T13 |
| T15 | Tabela genérica ordenável + Tabela por equipe | M | executor / sonnet | T11 |
| T16 | Listas: pendentes e fora da programação | M | executor / sonnet | T15 |
| T17 | Detalhe da obra | M | executor / sonnet | T11 |
| T18 | Exportação CSV e XLSX | M | executor / sonnet | T03, T15, T16 |
| T19 | Capturas headless + medidas de overflow/layout | M | executor / sonnet | T12, T14, T16, T17, T18 |
| T20 | Ajustes de responsivo, temas e acessibilidade | M | executor / sonnet | T19 |
| T21 | `verificar_f1.py`, Comandos do AGENTS.md, LEIAME | P | executor-leve / haiku | T20 |
| T22 | **Aceite do responsável** (`comUsuario`) | — | usuário | T21 |

**Esforço:** 7 P, 14 M, 1 G (+ aceite do usuário contado como P só para o contrato).

### Ondas de paralelismo (sem arquivos em comum)
1. T01
2. T02, T03, T04, T07
3. T05, T06, T09
4. T08
5. T10
6. T11
7. T12, T13, T15, T17
8. T14, T16
9. T18
10. T19 → T20 → T21 → T22

Independência do cálculo: T05 (Python) não lê `web/js/`; T08 (JS) não lê `scripts/referencia.py`. Só T04 e o orquestrador rodam `gerar_ficticios.py` (regrava `web/ficticio/`); as demais tarefas só leem.

## Arquivos e ordem de carga
`web/execucao.html` carrega, nesta ordem (scripts clássicos, sem `type=module`, para funcionar em `file://`):
```
<link rel="stylesheet" href="estilo.css">
<link rel="stylesheet" href="css/layout.css">
<link rel="stylesheet" href="css/indicadores.css">
<link rel="stylesheet" href="css/graficos.css">
<link rel="stylesheet" href="css/tabelas.css">
<link rel="stylesheet" href="css/detalhe.css">
...
<script src="js/tema.js"></script>                    T02
<script src="vendor/sheetjs/xlsx.full.min.js"></script> T03
<script src="ficticio/dados_ficticios.js"></script>   T04 (gerado)
<script src="js/formato.js"></script>                 T07
<script src="js/periodo.js"></script>                 T07
<script src="js/dados.js"></script>                   T06
<script src="js/metricas.js"></script>                T08
<script src="js/estado.js"></script>                  T09
<script src="js/graficos.js"></script>                T13
<script src="js/tabela.js"></script>                  T15
<script src="js/exportar.js"></script>                T18
<script src="js/secoes/cabecalho.js"></script>        T10
<script src="js/secoes/filtros.js"></script>          T10
<script src="js/secoes/indicadores.js"></script>      T12
<script src="js/secoes/status_dia.js"></script>       T13
<script src="js/secoes/motivos.js"></script>          T14
<script src="js/secoes/aderencia_fiscal.js"></script> T14
<script src="js/secoes/tabela_equipes.js"></script>   T15
<script src="js/secoes/pendentes.js"></script>        T16
<script src="js/secoes/fora_programacao.js"></script> T16
<script src="js/secoes/detalhe.js"></script>          T17
<script src="js/app.js"></script>                     T10
```
Os dados fictícios ficam em `web/ficticio/` (não em `dados/`, que o `.gitignore` ignora). Dados fictícios, gabarito e capturas podem ir ao git.

## Convenções da página
- Namespace global `window.PAINEL`: `formato`, `periodo`, `dados`, `metricas`, `estado`, `graficos`, `tabela`, `exportar`, `secoes.<nome>` com `render(el, resultado, ctx)`; `secoes.detalhe` tem `abrir(id, ctx)` e `fechar()`.
- `ctx = {dados, estado, resultado, formato, acoes: {alternarFiltro, definirFiltros, limpar, abrirDetalhe, fecharDetalhe}}`. As ações só mudam `location.hash`; o `hashchange` recalcula tudo (T10).
- `main#conteudo[data-estado]` ∈ `carregando | erro | vazio | ok`; `body[data-pronto="1"]` ao fim de cada render.
- Status: códigos `executada, parcial, nao_executada, sem_retorno, aguardando` ↔ rótulos exatos `Executada, Parcial, Não executada, Sem retorno, Aguardando`; cores `--st-*` (T02) sobre `--ok/--warn/--bad/--ink-weak/--border-strong` do painel de metas.
- URL: `?tema=claro|escuro` (T02), `?simular=carregando|erro|vazio` (T06), hash de filtros (abaixo).

## Formato do hash (T09)
`#p=<hoje|ontem|semana|mes|pers>&ini=AAAA-MM-DD&fim=AAAA-MM-DD&fis=<F1..F5|sem>&eq=<prefixo>&st=<código de status>&mot=<id>&det=<id da linha>`
Ordem fixa das chaves; só chaves não nulas; `encodeURIComponent` nos valores; padrão `p=semana`; `ini`/`fim` só com `pers`.

## Contrato de dados F1 (= linhas da futura `v_execucao_programacao`)
`window.DADOS_FICTICIOS`:
```
{
 "versao": 1,
 "meta": {"fonte": "ficticio", "aviso": "Dados fictícios", "semente": 20261209,
          "referencia": "2026-12-09T10:00:00-03:00", "ultima_atualizacao": "2026-12-09T09:45:00-03:00",
          "gerado_por": "scripts/gerar_ficticios.py"},
 "fiscais":  [{"id": "F1", "nome": "Fiscal 1"}, ...],                       // 5
 "equipes":  [{"prefixo": "EQ 01", "polo": "Polo Norte", "ativa": true}, ...], // 24
 "vigencias":[{"equipe": "EQ 05", "fiscal": "F1", "inicio": "2026-11-16", "fim": "2026-11-29"},
              {"equipe": "EQ 05", "fiscal": "F2", "inicio": "2026-11-30", "fim": null}, ...], // EQ 24 sem vigência
 "motivos":  [{"id": 1, "nome": "Chuva ou condição climática", "exige_observacao": false}, ...,
              {"id": 10, "nome": "Outros (observação obrigatória)", "exige_observacao": true}],
 "programacao": [{
   "id": "P0001", "data": "2026-11-16", "equipe": "EQ 01", "obra": "90001234",
   "fiscal": "F1",                    // vigente na data (R8); null = Sem fiscal
   "status": "Executada",             // rótulo exato (R3), já resolvido (R2, R4, corte 08:00)
   "motivo_id": null, "observacao": "",
   "origem": "report",                // "correção" | "report" | "automático"
   "tem_programacao_posterior": false, // existe outra linha da mesma obra com data maior (D9)
   "prog": {"DATA": "16/11/2026", "SEMANA": "47", "NOTA": "90001234", "STATUS": "PROGRAMADO",
            "POSTE": "P-001234", "INTERVENÇAO": "Manutenção", "PEP": "PEP-FIC-0001",
            "DESCRIÇÃO": "Substituição de poste", "LOCALIDADE": "Localidade 07", "EQUIPE": "EQ 01",
            "CLIENTES ATENDIDOS": 42, "OBSERVAÇÃO": ""},    // colunas D15, valores inventados
   "reports": [{"em": "2026-11-16T15:20:00-03:00", "autor": "Encarregado EQ 01",
                "texto": "[FICTÍCIO] ...", "status": "Executada", "motivo_id": null, "observacao": ""}],
   "correcao": null   // ou {"status", "motivo_id", "observacao", "por": "Fiscal 2", "em": "...", "justificativa": "..."}
 }],
 "fora_programacao": [{"id": "R0001", "data": "2026-12-08", "equipe": "EQ 24", "obra": "90009999",
                       "fiscal": null, "status": "Executada", "motivo_id": null, "observacao": "",
                       "report": {"em": "...", "autor": "...", "texto": "[FICTÍCIO] ..."}}]
}
```
Regras do status final (verificadas por `referencia.py --validar`): correção → status da correção (origem `correção`); senão report mais recente (origem `report`); senão, se a referência ≥ dia seguinte 08:00 → `Sem retorno`, senão `Aguardando` (origem `automático`). Horários sempre escritos com `-03:00`; data civil = 10 primeiros caracteres.
Valores de SEMANA e STATUS da planilha são inventados (o significado real é P1); STATUS da planilha não é o status de execução.

## Formato do gabarito (`testes/gabarito.json`, T05)
```
{"sha256_dados": "...", "referencia": "2026-12-09T10:00:00-03:00",
 "cenarios": [{
   "nome": "padrao", "filtros": {"p": "semana"}, "hash": "#p=semana",
   "periodo": {"inicio": "2026-12-07", "fim": "2026-12-09"}, "anterior": {"inicio": "2026-11-30", "fim": "2026-12-02"},
   "indicadores": {"programadas", "executadas", "parciais", "nao_executadas", "sem_retorno", "aguardando",
                   "parciais_aderentes", "aderencia" (float|null), "cobertura" (float|null)},
   "indicadores_anterior": { mesmas chaves },
   "status_por_dia": {"2026-12-07": {"executada", "parcial", "nao_executada", "sem_retorno", "aguardando"}, ...},
   "motivos": [{"motivo_id", "qtd", "pct"}],                 // só qtd > 0; qtd desc, id asc
   "aderencia_fiscal": [{"fiscal": "F2"|"sem", "programadas", "aderentes", "aderencia"}], // aderencia desc (null por último), programadas desc, nome asc
   "equipes": [{"equipe", "fiscal": "F1"|"sem", "programadas", "executadas", "parciais", "nao_executadas", "sem_retorno", "aderencia"}],
   "equipes_total": { mesmas colunas numéricas },
   "pendentes": ["P0123", ...],      // Não executada e Sem retorno; data desc, equipe asc, obra asc
   "fora_programacao": ["R0001", ...]
 }]}
```
Percentuais em escala 0–100, sem arredondar no gabarito. Programadas = 0 → `aderencia`/`cobertura` null.

## Catálogo de data-ref (DOM; `data-valor` = número cru com ponto, `''` para null)
| Seção | data-ref | Compara com |
|---|---|---|
| Indicadores | `ind.<chave>`, `ind.<chave>.ant` (8 chaves: programadas, executadas, parciais, nao_executadas, sem_retorno, aguardando, aderencia, cobertura) | `indicadores`, `indicadores_anterior` |
| Status por dia | `dia.<AAAA-MM-DD>` (total) e `dia.<AAAA-MM-DD>.<código>` (só > 0) | `status_por_dia` |
| Motivos | `mot.<id>.qtd`, `mot.<id>.pct` | `motivos` |
| Aderência por fiscal | `fis.<id|sem>.aderencia`, `fis.<id|sem>.programadas` | `aderencia_fiscal` |
| Tabela por equipe | `eq.<equipe>|<fiscal|sem>.<coluna>`, `eq.total.<coluna>` | `equipes`, `equipes_total` |
| Pendentes | `<tr data-ref="pend" data-id>` (ordem) | `pendentes` |
| Fora da programação | `<tr data-ref="fora" data-id>` | `fora_programacao` |

## Cenários (`testes/cenarios.json`, T05)
| nome | filtros | o que exercita |
|---|---|---|
| padrao | `{p: semana}` | visão inicial; Aguardando de hoje |
| mes | `{p: mes}` | anterior sem dados → variação "—" |
| hoje | `{p: hoje}` | Aguardando e reports da manhã |
| ontem | `{p: ontem}` | Sem retorno após o corte; conferido à mão |
| pers-tudo | `{p: pers, ini: 2026-11-16, fim: 2026-12-09}` | 24 dias no gráfico |
| pers-inicio | `{p: pers, ini: 2026-11-16, fim: 2026-11-22}` | anterior com Programadas 0 |
| f2 | pers-tudo + `fis: F2` | filtro de fiscal; EQ 05 após a troca |
| f2-chuva | pers-tudo + `fis: F2, mot: 1` | exemplo do PRD (total da tabela = Não executadas) |
| sem-fiscal | pers-tudo + `fis: sem` | R8 "Sem fiscal" |
| eq05 | pers-tudo + `eq: EQ 05` | troca de fiscal → 2 linhas na tabela por equipe |
| sem-retorno | `{p: mes, st: sem_retorno}` | filtro de status |
| vazio | `{p: semana, eq: EQ 24, fis: F1}` | borda: sem dados, "—", sem NaN |

## Testes JS em Node
`testes/js/carregar.mjs` exporta `carregar(arquivos)`: cria `ctx = {console}`, `ctx.window = ctx`, `vm.createContext(ctx)`, roda cada arquivo (caminho a partir da raiz do projeto) com `vm.runInContext(texto, ctx, {filename})` e devolve `ctx` (`ctx.PAINEL`, `ctx.DADOS_FICTICIOS`, `ctx.XLSX`). Testes com `node:test` em `testes/js/*.test.mjs`; rodar com `node --test testes/js/`.

## Riscos
- **Premissas provisórias** (semana seg–dom até a referência, período anterior, linha por equipe × fiscal, "N aguardando", CSV com `;`): podem mudar no aceite; ficam isoladas em `periodo.js`/`metricas.js` e no gabarito, que mudam juntos.
- **Gabarito e JS com o mesmo erro de interpretação**: mitigado pela independência (T05 × T08), pela conferência manual do cenário `ontem` e por `--validar` checar os dados contra as regras.
- **Datas e fuso**: `new Date('AAAA-MM-DD')` desloca o dia em UTC−3; tudo em strings civis e `Date.UTC` (T07).
- **Headless em `file://`**: scripts clássicos e `--allow-file-access-from-files`; o padrão já funciona no painel de metas (`rodar_js.py`).
- **Colunas reais desconhecidas** (SEMANA, STATUS, formato da EQUIPE, P1): valores inventados; na F2 o detalhe pode mudar.
- **Gráfico com 24+ dias no celular**: SVG com `viewBox` e rótulos espaçados (T13); medido em T19.
- **Tamanho do SheetJS** (~950 KB) num protótipo local: aceitável; carregado de arquivo local, sem rede.

## Recomendação de execução
`/ai-kit:executar` **supervisionado** até T11 (fundação: contrato, gabarito G em opus, métricas e conferência automática), revisando o gabarito do T05 antes de seguir. Daí em diante as tarefas de tela são independentes e com verificação automática por `conferir_tela.py`: pode seguir em modo autônomo (`/goal`, ver skill `executar`) até T21, parando em T22, que é do usuário. Como há uma tarefa G (T05), vale uma segunda opinião (`/ai-kit:consultar-modelos`) sobre o gabarito antes de T08.
