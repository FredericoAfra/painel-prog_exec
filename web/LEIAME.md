# Painel de Execução

Painel da execução da programação de obras da ELINSA. Lê dados fictícios (testes e protótipo) ou os dados reais do Supabase, conforme a fonte.

## Como abrir

- Dados fictícios: abra `web/execucao.html` no navegador (Chrome ou Edge). Não precisa de servidor nem de instalação.
- Dados reais: abra a URL da Vercel (`<URL>/execucao.html`).

## Fonte de dados

- Padrão: `file://` (arquivo aberto direto) usa os dados fictícios; `http(s)://` usa o Supabase.
- `?fonte=ficticio` ou `?fonte=supabase` força a fonte.
- O Supabase só é lido com a chave pública (anon), por `js/dados_supabase.js`; a URL e a chave vêm de `web/config.js`.
- `web/config.js` é **gerado no build da Vercel** (`node scripts/gerar_config_web.mjs`, a partir de `SUPABASE_URL` e `SUPABASE_CHAVE_PUBLICA`) e não vai para o git. Localmente: `python scripts/gerar_config_web.py` com o `.env` preenchido.

## Parâmetros de URL

- `?tema=claro` ou `?tema=escuro`: tema da tela (sem o parâmetro, vale a última escolha salva).
- `?simular=carregando`, `?simular=erro`, `?simular=vazio`, `?simular=alerta` (faixa de erros da sincronização) ou `?simular=atrasada` (programação desatualizada): força um estado de tela para conferência; `alerta` e `atrasada` usam sempre os dados fictícios.
- Filtros no hash (`#`), todos opcionais:
  - `p`: período (`hoje`, `ontem`, `semana`, `mes`, `pers`; padrão `semana`).
  - `ini` e `fim`: datas AAAA-MM-DD, válidas só com `p=pers`.
  - `fis`: fiscal (`F1` a `F5`) ou `sem`.
  - `eq`: equipe (ex.: `EQ 05`).
  - `st`: status (`executada`, `parcial`, `nao_executada`, `aguardando`). O antigo `sem_retorno` não existe mais (D20): para "Sem justificativa" use `mot=sj`.
  - `mot`: motivo de não execução (número 1 a 10, ou `sj` para Sem justificativa).
  - `det`: linha aberta no detalhe.

Exemplo: `execucao.html?tema=escuro#p=mes&st=nao_executada`

## Dados fictícios

- Arquivo: `web/ficticio/dados_ficticios.js`, gerado por `scripts/gerar_ficticios.py` (semente fixa, sempre o mesmo conteúdo).
- Regenerar: `python scripts/gerar_ficticios.py`.
- Conferir: `python scripts/gerar_ficticios.py --verificar`.

## Como a tela recebe os dados

Tudo passa pela camada `js/dados.js` (e `js/dados_supabase.js` para o banco); o resto da tela não sabe de onde os dados vêm. Toda cor mora em `css/paleta.css`.
