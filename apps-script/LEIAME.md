# Sincronização da programação (Apps Script)

Lê a planilha de programação (somente leitura, PRD D1) a cada 3 horas e envia para `POST /api/programacao`. Se algo falhar, manda e-mail ao responsável (D24). Roda na conta do responsável (D25, P10).

Arquivos: `Logica.gs` (lógica pura), `Codigo.gs` (chamadas ao Google), `appsscript.json` (manifesto).

## Passo a passo

1. Abra https://script.google.com com a **sua** conta (a que já lê a planilha) e crie um projeto novo.
2. Em **Configurações do projeto** (engrenagem), marque **Mostrar arquivo de manifesto "appsscript.json" no editor**.
3. No editor, substitua o conteúdo de `appsscript.json` pelo do repositório. Crie os arquivos `Logica` e `Codigo` (tipo Script) e cole o conteúdo de `Logica.gs` e `Codigo.gs`.
4. Em **Configurações do projeto > Propriedades do script**, adicione (nomes exatos):

   | Propriedade | Valor |
   |---|---|
   | `PLANILHA_ID` | `<ID da planilha: trecho entre /d/ e /edit na URL>` |
   | `ABA` | `<nome da aba>` (opcional; sem ela a aba procurada é `PROG_OBRA_EXPS`, a aba oficial da programação) |
   | `URL_API` | `https://<dominio-da-vercel>/api/programacao` |
   | `SEGREDO` | `<mesmo valor de SINCRONIZACAO_SEGREDO na Vercel>` |
   | `EMAIL_AVISO` | `<e-mail que recebe os avisos>` |

   Nunca coloque esses valores no código nem no git.

   A aba é sempre procurada **pelo nome** (`PROG_OBRA_EXPS` ou o valor de `ABA`), nunca pela posição: se a aba for renomeada ou apagada, a sincronização para com `FALHA_LEITURA` em vez de ler outra aba. Confira o nome exato da aba na planilha antes de executar.
5. Selecione a função `sincronizar` e clique em **Executar**. Autorize. Na tela de permissões confira que o acesso à planilha é **"Ver" (somente leitura)**; se aparecer "Ver, editar, criar e excluir", pare e não autorize: o manifesto não foi colado corretamente.
6. Rode `testarAvisoErro`: deve chegar um e-mail com assunto "Programação: sincronização falhou (CABECALHO_DIFERENTE)". Nada é gravado no banco. Se o código for outro (por exemplo `NAO_AUTORIZADO`), confira `URL_API` e `SEGREDO`.
7. Rode `instalarGatilho`: cria o gatilho de 3 em 3 horas (apaga os antigos de `sincronizar`, então pode rodar de novo sem duplicar).
8. Para ver o resultado: **Execuções** (menu à esquerda) mostra cada rodada e o log (só contagens e códigos, nunca o segredo). **Gatilhos** lista o agendamento.

## Quando chega e-mail

- Falha: cabeçalho diferente, API fora do ar ou recusando (401, 400, 502 etc.) ou respondendo sem o id/status esperado (`FALHA_ENVIO`), sincronização incompleta ou remoção bloqueada. Repete a cada rodada enquanto a falha durar.
- Remoção bloqueada (`remocao_bloqueada`, erro `REMOCAO_EM_MASSA`): a sincronização marcaria como removidas mais de 20 linhas e mais de 10% das ativas (aba filtrada, trocada ou apagada). Nada é removido e nada é ativado: as linhas novas ou que estavam removidas e voltaram ficam na **quarentena** (`removida_em` preenchido e `quarentena = true`, nada é apagado); o e-mail traz a linha "Quarentena: N linha(s)...". As linhas ficam em quarentena até a aba certa voltar: enquanto a aba errada continuar, toda rodada termina bloqueada (com e-mail), as linhas em quarentena não voltam ao painel e as linhas certas seguem ativas. Corrija a aba: na primeira sincronização que não for bloqueada, as linhas em quarentena que estiverem na planilha voltam sozinhas e as erradas continuam fora. Se a planilha perdeu essas linhas **de propósito**, use o passo 3 da correção manual.
- Linha nova só entra no painel quando a sincronização é **confirmada** (completa e sem remoção em massa). Numa sincronização `incompleta`, ou `ok_com_erros` que removeria em massa, as linhas novas ou que voltaram também ficam em quarentena (o e-mail mostra a quantidade) e entram sozinhas na próxima sincronização confirmada.
- Falha ao ler a planilha (`FALHA_LEITURA`): planilha que não abre (confira `PLANILHA_ID` e se a sua conta ainda tem acesso), erro ao ler os dados ou aba não encontrada. No último caso a mensagem é `Aba "PROG_OBRA_EXPS" não encontrada na planilha. Abas existentes: "…", "…". Confira o nome da aba ou a propriedade ABA (sem ela, a aba procurada é PROG_OBRA_EXPS). Nada foi enviado ao banco.`: renomeie a aba de volta ou ajuste `ABA`. Nada é enviado à API; o e-mail repete a cada rodada enquanto durar.
- Propriedade do script faltando (`PROPRIEDADE_AUSENTE`): o e-mail cita só o nome da propriedade, e a execução aparece como falha em **Execuções**. Se a que falta é a própria `EMAIL_AVISO`, não há e-mail: só o erro em **Execuções** (e a notificação de falha do próprio gatilho, conforme a configuração dele em **Gatilhos**).
- Erro inesperado (`FALHA_ENVIO` com a mensagem "Erro inesperado durante a sincronização..."): qualquer exceção não prevista na leitura dos dados, na montagem das linhas ou nas chamadas à API vira falha com e-mail, em vez de a execução falhar em silêncio. O texto da exceção não vai no e-mail nem no log (pode trazer o ID da planilha). Repete a cada rodada enquanto durar.
- Se o próprio envio do e-mail falhar (por exemplo, cota diária do MailApp esgotada), **não há nova tentativa na mesma execução**: o log em **Execuções** mostra "Falha ao enviar o e-mail de aviso (CÓDIGO)". Na rodada seguinte (3 h depois) o aviso é tentado de novo se a falha ou o conjunto de erros continuar.
- Nenhum e-mail ou log traz o valor das propriedades (ID da planilha, URL, segredo, e-mail).
- Erros nas linhas (por exemplo equipe desconhecida): um e-mail quando o conjunto de erros muda; o mesmo conjunto não repete. Avisos não geram e-mail.

## Correção manual (quando algo escapa das proteções)

Rode no SQL Editor do Supabase, **uma consulta por vez**, conferindo cada `select` antes do `update`. Nada é apagado (D6): só `removida_em` é marcado. Pare o gatilho (ou espere a rodada acabar) antes de corrigir.

1. Ache a sincronização culpada:

   ```sql
   select id, status, origem, inicio, fim, inseridas, atualizadas, restauradas, removidas, erros, mensagem
     from public.sincronizacoes order by id desc limit 10;
   ```

2. Linhas erradas que ficaram ativas numa sincronização **confirmada** (`ok` ou `ok_com_erros` sem quarentena: por exemplo, uma aba errada que trazia também todas as linhas certas, então nada sumiu): marque como removidas as linhas **criadas** durante a sincronização `<ID>` (só uma sincronização roda por vez, então a janela início–fim dela identifica as que ela inseriu). Sincronização `incompleta` ou bloqueada não ativa nenhuma linha nova: não precisa deste passo.

   ```sql
   select count(*) from public.programacao g, public.sincronizacoes s
    where s.id = <ID> and g.removida_em is null and g.criada_em >= s.inicio and g.criada_em <= coalesce(s.fim, now());

   update public.programacao g set removida_em = now()
     from public.sincronizacoes s
    where s.id = <ID> and g.removida_em is null and g.criada_em >= s.inicio and g.criada_em <= coalesce(s.fim, now());
   ```

   Se alguma delas estiver mesmo na aba certa, volta sozinha na próxima sincronização (restaurada).

3. Aceitar uma remoção em massa legítima (a planilha certa perdeu de propósito mais de 20 linhas e mais de 10%, talvez ganhando outras, e toda rodada termina `remocao_bloqueada`). **Antes, abra a aba `PROG_OBRA_EXPS` e confirme que ela é a certa**: se a aba foi trocada, filtrada ou apagada, corrija a aba em vez de aceitar. O aceite faz o que a sincronização bloqueada `<ID>` faria: marca como removidas as `N` linhas ativas que ela não viu e ativa as `Q` linhas em quarentena que ela viu (novas ou que voltaram). Faça logo depois da sincronização bloqueada `<ID>` e antes da próxima. Primeiro confira (só leitura); os resultados devem ser o `N` de "marcaria N de M" e o `Q` de "Quarentena: Q linha(s)" da mensagem `REMOCAO_EM_MASSA`:

   ```sql
   select (select count(*) from public.programacao g where g.removida_em is null and g.sincronizacao_id is distinct from <ID>) as n,
          (select count(*) from public.programacao g where g.sincronizacao_id = <ID> and g.quarentena) as q;
   ```

   Depois rode o bloco abaixo **inteiro, de uma vez** (é uma transação só: ou aplica tudo, ou nada), trocando `<ID>`, `<N>` e `<Q>`. Ele confere que `<ID>` terminou bloqueada e ainda é a sincronização mais recente (nenhuma outra começou depois), e desfaz tudo se o número de linhas removidas não for `<N>` ou o de ativadas não for `<Q>`. Nada é apagado: se o aceite estiver errado, as linhas removidas voltam numa sincronização confirmada que as veja.

   ```sql
   do $$
   declare n int; q int;
   begin
     -- Impede que outra sincronização comece ou grave enquanto esta correção roda (a leitura do painel continua).
     lock table public.sincronizacoes in exclusive mode;
     if (select s.status from public.sincronizacoes s where s.id = <ID>) is distinct from 'remocao_bloqueada'
        or (select max(s.id) from public.sincronizacoes s where s.origem = 'apps-script') is distinct from <ID> then
       raise exception 'A sincronização <ID> não é a mais recente ou não terminou remocao_bloqueada: nada foi aplicado.';
     end if;
     update public.programacao g set removida_em = now()
      where g.removida_em is null and g.sincronizacao_id is distinct from <ID>;
     get diagnostics n = row_count;
     update public.programacao g set quarentena = false, removida_em = null, atualizada_em = now()
      where g.sincronizacao_id = <ID> and g.quarentena;
     get diagnostics q = row_count;
     if n <> <N> or q <> <Q> then
       raise exception 'Removeria % e ativaria % linha(s), esperado <N> e <Q>: nada foi aplicado.', n, q;
     end if;
   end $$;
   ```

   Se der erro, nada mudou: não insista; confira de novo o passo 1. A sincronização seguinte (com a mesma planilha) termina `ok`.

## Escopos (manifesto)

| Escopo | Para quê |
|---|---|
| `https://www.googleapis.com/auth/spreadsheets.readonly` | ler a planilha (somente leitura, D1) |
| `https://www.googleapis.com/auth/script.external_request` | `UrlFetchApp` (chamar a API) |
| `https://www.googleapis.com/auth/script.send_mail` | `MailApp.sendEmail` (aviso) |
| `https://www.googleapis.com/auth/script.scriptapp` | criar e apagar gatilhos |

Fontes (conferidas em 14/12/2026):
- https://developers.google.com/apps-script/concepts/scopes (`spreadsheets.readonly`: "View your Google Spreadsheets"; escopos explícitos no manifesto)
- https://developers.google.com/apps-script/reference/url-fetch/url-fetch-app (seção Authorization: `script.external_request`)
- https://developers.google.com/apps-script/reference/mail/mail-app (`script.send_mail`)
- https://developers.google.com/apps-script/reference/script/script-app (`script.scriptapp`)

## Testes locais

`node --test testes/apps-script/` (usa falsos do Google; não acessa a planilha real). A execução no Apps Script real só você confere (passos 5 a 7).
