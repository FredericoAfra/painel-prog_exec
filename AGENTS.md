# painel-prog_exec

> Instruções para qualquer agente de IA (Claude Code, Codex, Copilot, Gemini, Cursor…), lidas em **toda** sessão.
> Aqui fica **como trabalhar**. O que o produto é e deve fazer fica no `PRD.md`; tarefas e andamento em `plano/`.
> Não registre estado ("feito", "pendente", datas) aqui: isso vai em `plano/progresso.md`.

## Projeto
Painel de Execução da Programação de Obras da ELINSA: cruza a programação (Google Sheets), os reports do Telegram, os tempos de turno e a relação equipe–fiscal numa base Supabase, para mostrar o que foi programado × executado, por quê e por quem. Construção em fases (F1 protótipo com dados fictícios → F5); ver `PRD.md` › Funcionalidades.
Detalhes do produto, dados, regras de cálculo e decisões: `PRD.md` (leia a seção relevante antes de mudar comportamento).

## Comandos
```
# instalar: npm ci (só para os testes do banco); Python 3, Node 18+, Chrome ou Edge
# rodar: abrir web/execucao.html (dados fictícios) ou a URL da Vercel (dados reais)
# testar/verificar: python scripts/verificar_f2.py
# publicar: Vercel (PRD D21): vercel.json; variáveis em PRD › Sincronização da programação
```

## Preferências (todos os projetos)
- Documentação e mensagens em português (BR). Usuário no Windows: comandos para PowerShell ou Git Bash.
- Antes de criar algo, procure se já existe; reutilize.
- Trabalho repetitivo ou com dados → script versionado, não passos manuais.
- Nunca diga que algo funciona sem ter rodado; diga o que não foi verificado.
- Não invente nomes de colunas, APIs, versões ou números: confira na fonte.
- Fontes de dados (planilhas, bancos de origem) são somente leitura: gere uma camada tratada e registre linhas descartadas e o motivo. Todo número exibido deve ser reproduzível a partir da fonte.
- Segredos só em `.env` (fora do git), nunca em logs ou mensagens. Dados reais (nomes, valores) não vão para o git sem confirmação.
- Não apague/sobrescreva dados, não altere produção e não faça push sem confirmação.
- Mudou cálculo, filtro ou regra de negócio → leia antes a regra no `PRD.md` (*Regras de negócio*, *Decisões*). Código e PRD divergem → pergunte, não escolha.
- Ação que só o usuário pode fazer (aplicar SQL, publicar, autorizar) → diga exatamente o passo a passo e espere a confirmação.

## Convenções do tipo: painel web (HTML/CSS/JS + Supabase + Vercel)
- Front só com a chave pública (anon) do Supabase; `service_role` nunca no front nem no git. Config do front (`config.js`) gerada de variáveis de ambiente, fora do git, e também no build da Vercel.
- RLS ligado em todas as tabelas; leitura pública só nas necessárias; nenhuma escrita anônima. Teste o acesso anônimo com um script.
- Esquema só por migração versionada (`supabase/migrations/`); aplicar no banco real é tarefa do usuário (`comUsuario`).
- Todo número da tela tem um cálculo de referência testável (script/gabarito) e é conferido contra ele; mudou a métrica, muda o cálculo de referência e o JS juntos.
- Verificação visual com navegador headless: capturas em celular e desktop, sem overflow; textos conferidos pelos números, não pela redação.
- Arquivos de referência grandes (HTML com dados embutidos, exports): não leia inteiros; use busca e trechos.
- Agentes em paralelo não rodam o pipeline que regrava `dados/`/`site/`: quem orquestra roda uma vez no fim.
- Conferência real: abrir a URL publicada e comparar um total com uma consulta no banco.

## Regras deste projeto
<!-- Armadilhas e convenções técnicas aprendidas neste projeto, uma linha cada. Regra de negócio vai no PRD.md. -->
- Uma fase por vez: só comece a próxima funcionalidade (F1→F5) após o aceite da anterior pelo responsável; antes de cada fase, confira as *Perguntas em aberto* do `PRD.md` que ela depende e peça o que faltar.
- A planilha de programação (Google Sheets) é somente leitura: nenhum script, fórmula, aba ou permissão dela é alterado; o Apps Script só lê.
- Uma branch por fase, criada a partir da `main` atualizada, com nome `feat/f<N>-<assunto-kebab>` (ex.: `feat/f1-prototipo-execucao`). Todo o trabalho da fase (código, PRD, plano) fica nela; `plano.json` › `branch` registra o nome. Nada de commit direto na `main`; a fase só entra na `main` após o aceite do responsável, por merge feito por ele (push e merge só com confirmação).
- Segredos (token do bot do Telegram, `service_role`, token do webhook) só em variáveis de ambiente da hospedagem e no `.env` local; nunca no front, no git ou em logs.
- Fuso America/Belem (UTC−3) em todo cálculo de data e horário de corte; datas na tela em dd/mm/aaaa.
- Interface em português, com os nomes de status exatos: Executada, Parcial, Não executada, Aguardando (o antigo "Sem retorno" virou Não executada com motivo "Sem justificativa", PRD D20).
- Visual próprio, não herdado do painel de metas (PRD D19): toda cor (fundo, textos, gráficos, status, menu) mora em `web/css/paleta.css`; nenhum outro CSS/JS tem cor fixa. Trocar o visual = editar só a paleta.
- F1 não acessa o Supabase: todos os dados passam por uma única camada de dados, a única peça trocada na F2.
- Não alterar o painel de metas (`../painel-indicadores`) nem suas tabelas; compartilhar só o que o `PRD.md` decidir (P5/P6).
- Hospedagem: Vercel (PRD D21). Crie a configuração de deploy só na tarefa da F2 que a pedir; aplicar migrações e publicar é tarefa do usuário.
<!-- Armadilhas e convenções técnicas aprendidas neste projeto, uma linha cada. Regra de negócio vai no PRD.md. -->

## Como trabalhar (plugin ai-kit no Claude Code)
- **Retomar** (o mais comum): `/ai-kit:retomar`; ao encerrar: `/ai-kit:retomar fim`.
- **Pedido novo:** `/ai-kit:fazer <pedido>`. **Funcionalidade grande:** `/ai-kit:grill-me` → `/ai-kit:planejar` → `/ai-kit:executar` → `/ai-kit:verificar`.
- Estado: `plano/plano.json` (tarefas e status) e `plano/progresso.md` (histórico). Respostas curtas: `/ai-kit:caveman`.
- **Entender antes de fazer:** pedido não trivial vira especificação confirmada pelo usuário e registrada no `PRD.md` antes de qualquer código.
- Modelo por papel: entender/planejar, bugs difíceis e revisão final em **opus** (`arquiteto`, `depurador`, `verificador`); tarefas médias em **sonnet** (`executor`, `analista-dados`); tarefas simples e checagens rápidas em **haiku** (`executor-leve`, `verificador` rápido).
- Uma tarefa só está pronta quando seus critérios foram **verificados com evidência**; o que roda fora da máquina (publicação, banco, API) precisa também da conferência do usuário no ambiente real.
- Onde registrar o que se aprende: armadilha técnica → "Regras deste projeto" (aqui); regra de negócio ou decisão → `PRD.md`; andamento → `plano/progresso.md`.

## Consultar outro modelo
Outros agentes podem pedir uma segunda opinião ao Claude em modo somente leitura:
`claude -p "<pergunta autossuficiente>" --permission-mode plan`
