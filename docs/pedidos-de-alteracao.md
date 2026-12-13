# Pedidos de alteração

> Um bloco por pedido, o mais novo no topo. Copie o modelo abaixo.
> Pedido que muda cálculo ou regra de negócio vira decisão no `PRD.md` (*Decisões*) e atualiza a regra (R1…R11).

## Modelo
```
### PA-00N — título curto
- Data: dd/mm/aaaa
- Fase/tela: (ex.: F1, Painel de Execução, tabela por equipe)
- O que mudar: (o estado atual → o que deve ficar)
- Por quê: (opcional)
- Prioridade: alta | média | baixa
- Situação: aberto | feito | recusado (motivo)
```

## Pedidos
### PA-004 — Regras de cálculo definidas no aceite da F1 (D20)
- Data: 11/12/2026
- Fase/tela: F1, indicadores, motivos, filtros
- O que mudar: (1) Aguardando sai do denominador da Aderência; (2) período anterior só com dias com atividade (programação ou apontamento); (3) extinguir "Sem retorno": vira Não executada com motivo "Sem justificativa" (nova categoria no gráfico de motivos); Cobertura de report passa a usar as sem justificativa; (4) com um fiscal escolhido, o filtro de equipe lista só as equipes dele.
- Por quê: respostas do responsável à revisão do aceite (T22).
- Prioridade: alta
- Situação: feito (PRD D20; código, dados fictícios, gabarito e testes atualizados). Interpretação nossa a confirmar: período personalizado compara com os N dias com atividade imediatamente antes do início.

### PA-003 — Tela Obras: campos que dependem da importação (F2)
- Data: 11/12/2026
- Fase/tela: F1 (experimento visual) → F2 (importação e tratamento), tela Obras
- O que mudar: a tela mostra hoje obra, equipes programadas, programações, executadas, dias com programação e última programação. Faltam **município**, **dias restantes para concluir** e **% de conclusão estimada**: aparecem como "—".
- Perguntas para a F2: de onde vem o município (planilha? cadastro?); como definir "dias restantes" (uma obra tem vários itens, e obras são muito diferentes entre si: prazo por obra, por item ou por tipo de obra?); como estimar a % de conclusão (itens concluídos ÷ itens da obra? peso por item?). Cada regra vira decisão no `PRD.md` e ganha cálculo de referência antes de entrar na tela.
- Prioridade: média
- Situação: decidido em 12/12/2026 (PRD D27: município = LOCALIDADE; dias restantes = dias com programação depois da data de referência; % = dias Executada ÷ dias programados); implementar na F2

### PA-002 — Tela Ranking: regras a confirmar
- Data: 11/12/2026
- Fase/tela: F1 (experimento visual), tela Ranking
- O que mudar: ranking por **aderência** (regra provisória D9), fiscais e equipes, empate divide a posição (1, 2, 2, 4). Decisões tomadas por mim e **a confirmar**: (a) "Sem fiscal" fica fora do ranking de fiscais e aparece como nota; (b) sem mínimo de programadas (uma equipe com 3 programadas pode liderar com 100%); (c) desempate por programadas (mais programadas primeiro); (d) equipe com troca de fiscal no período aparece em duas linhas (equipe × fiscal), como na tabela por equipe.
- Prioridade: média
- Situação: parcialmente decidido em 12/12/2026 (PRD D26: desempate por mais Executadas, no lugar do item c); itens a, b e d seguem como provisórios; implementar na F2

### PA-001 — Visual inspirado no painel Gauge (experimento)
- Data: 11/12/2026
- Fase/tela: F1, todas as telas (branch `feat/f1-experimento-visual-gauge`)
- O que mudar: sem cartões, papel + tinta, cor só onde há problema (vermelho), Executada e melhorias em verde, Parcial hachurado em amarelo, filtros compactos, mini-barras na Aderência, marcação "HOJE", menu lateral (Execução | Obras | Ranking). Muda a identidade herdada do painel de metas.
- Prioridade: alta
- Situação: feito (decidido pelo responsável em 11/12/2026: PRD D19; regra "mesmo visual do painel de metas" removida e visual antigo descartado)

