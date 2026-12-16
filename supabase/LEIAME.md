# Banco (Supabase)

Esquema da F2: programação, fiscais, vigências, motivos e registro de sincronizações. Só por migração versionada, nesta pasta. O projeto Supabase é o mesmo do painel de metas (PRD D21): as migrações não alteram as tabelas dele (`public.equipes` só é lida).

## Migrações (aplicar nesta ordem)

1. `migrations/20261215120000_f2_tabelas.sql`: tabelas, RLS e motivos.
2. `migrations/20261215120100_f2_sincronizacao.sql`: funções `prog_sinc_iniciar`, `prog_sinc_lote` e `prog_sinc_concluir` (só a `service_role` executa).
3. `migrations/20261215120200_f2_views.sql`: views `v_painel_meta`, `v_painel_equipes`, `v_execucao_programacao` e a função `fn_execucao_programacao`.

## Como aplicar (tarefa do responsável)

1. Abra o projeto no Supabase > **SQL Editor** > nova consulta.
2. Cole o conteúdo da migração 1, execute e espere "Success". Repita com a 2 e depois com a 3, sempre nessa ordem.
3. Avise o Claude, que roda `python scripts/testar_acesso.py` (leitura anônima e tentativas de escrita que o banco deve barrar).

Se alguma migração der erro, não execute a seguinte: copie a mensagem inteira e envie.

## Por que não usar `supabase db push`

O banco é compartilhado com o painel de metas, e o histórico de migrações do CLI (`supabase_migrations`) conflitaria com o dele. Por isso as migrações são coladas à mão no SQL Editor (PRD › Sincronização da programação).

## Testes locais (sem tocar no banco real)

Rodam num Postgres em memória (PGlite), aplicando as migrações desta pasta sobre um stub do Supabase (`testes/banco/supabase_stub.sql`):

```
npm ci
node --test testes/banco/
```

Toda a verificação da fase (inclui estes testes): `python scripts/verificar_f2.py`.

## Segurança

- RLS ligado em todas as tabelas; o acesso anônimo só lê o necessário e nunca escreve.
- A `service_role` (chave secreta) só existe nas variáveis da Vercel e no `.env` local; nunca no front nem no git.
