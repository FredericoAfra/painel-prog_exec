# Painel de Execução: protótipo F1

Protótipo da tela de execução da programação de obras da ELINSA. Na F1 todos os dados são fictícios.

## Como abrir

Abra `web/execucao.html` no navegador (Chrome ou Edge). Não precisa de servidor nem de instalação.

## Parâmetros de URL

- `?tema=claro` ou `?tema=escuro`: tema da tela (sem o parâmetro, vale a última escolha salva).
- `?simular=carregando`, `?simular=erro` ou `?simular=vazio`: força um estado de tela para conferência.
- Filtros no hash (`#`), todos opcionais:
  - `p`: período (`hoje`, `ontem`, `semana`, `mes`, `pers`; padrão `semana`).
  - `ini` e `fim`: datas AAAA-MM-DD, válidas só com `p=pers`.
  - `fis`: fiscal (`F1` a `F5`) ou `sem`.
  - `eq`: equipe (ex.: `EQ 05`).
  - `st`: status (`executada`, `parcial`, `nao_executada`, `sem_retorno`, `aguardando`).
  - `mot`: motivo de não execução (número 1 a 10).
  - `det`: linha aberta no detalhe.

Exemplo: `execucao.html?tema=escuro#p=mes&st=nao_executada`

## Dados fictícios

- Arquivo: `web/ficticio/dados_ficticios.js`, gerado por `scripts/gerar_ficticios.py` (semente fixa, sempre o mesmo conteúdo).
- Regenerar: `python scripts/gerar_ficticios.py`.
- Conferir: `python scripts/gerar_ficticios.py --verificar`.

## Próximas fases

Na F2 só `web/js/dados.js` muda: a leitura passa a vir do banco, e o resto da tela permanece igual.
