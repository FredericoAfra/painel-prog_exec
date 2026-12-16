-- F2 — Migração 2: funções da sincronização da programação (PRD › Sincronização da programação (F2); F2 › Premissas;
-- R1, D1, D6, D15, D23, D24, D25, P17).
-- Aplicar no SQL Editor do Supabase DEPOIS de 20261215120000_f2_tabelas.sql (não usar `supabase db push`).
--
-- Fluxo: Apps Script → POST /api/programacao (Vercel, service_role) → /rest/v1/rpc/prog_sinc_<iniciar|lote|concluir> {p: ...}.
-- Toda função devolve jsonb com ok true/false (sem ok a API responde 502).
-- Executáveis só pela service_role: o Postgres concede EXECUTE a PUBLIC por padrão e o Supabase a anon/authenticated,
-- por isso cada função tem revoke explícito. Os privilégios padrão do schema não são mexidos (projeto compartilhado com o
-- painel de metas).
-- Nenhuma linha de programacao é apagada (D6): a linha que some recebe removida_em.
--
-- Proteções para nunca perder linhas válidas por uma sincronização ruim (só marcam removida_em quando TODAS valem):
--   1. completa: recebidas = total_linhas E números de linha distintos recebidos = total_linhas
--      (lote repetido + lote perdido não passa por completa). Na origem 'teste' só a contagem é conferida
--      (as linhas aceitas não deixam rastro do número; ver prog_sinc_concluir);
--   2. limpa: nenhuma linha com erro (DATA_INVALIDA, NOTA_INVALIDA, EQUIPE_DESCONHECIDA). Com erro de linha a
--      remoção fica para a próxima sincronização sem erros (aviso REMOCAO_ADIADA), pois a linha rejeitada pode ser
--      justamente uma linha que continua na planilha (equipe que saiu do cadastro, data digitada errado);
--   3. sem remoção em massa: não passa de 20 linhas OU não passa de 10% das linhas ativas ANTES desta sincronização
--      (exatamente 10% remove);
--   4. origem 'apps-script': origem 'teste' só valida e reporta (não grava, não remove; v_painel_meta a ignora).
--
-- Só sincronização CONFIRMADA muda o conjunto de linhas ativas (correção de 14/12/2026, causa raiz das falhas em que
-- a aba errada entrava ativa por um ramo sem quarentena e, na rodada seguinte, passava pela regra dos 10% removendo as
-- certas). Confirmada = completa, real e que não seria bloqueada pela regra 3 (ok, ou ok_com_erros que passaria nela).
--   - O lote nunca ativa linha: a nova é inserida pendente (removida_em + quarentena = true) e a removida que reaparece
--     (de forma comum ou já em quarentena) fica pendente (quarentena = true, removida_em mantido); as duas registram que
--     esta sincronização as viu (sincronizacao_id). Linhas ativas só são atualizadas (valores) ou marcadas como vistas.
--   - O concluir de uma sincronização confirmada ativa as pendentes que ela viu (quarentena = false, removida_em nulo;
--     restauradas = as que já existiam antes dela). Incompleta, remocao_bloqueada e ok_com_erros que seria bloqueada
--     não ativam nada: as pendentes ficam em quarentena, persistente, até uma sincronização confirmada as ver.
--   - Por isso as ativas no concluir = as ativas antes da sincronização, todas confirmadas: nenhuma rodada ruim
--     (aba trocada que terminou incompleta, com erro de linha ou bloqueada) entra no denominador da seguinte.
--   - Remoção em massa legítima (inclusive a planilha que troca suas linhas por outras que já existiram) fica sempre
--     bloqueada e só sai pelo aceite manual documentado em apps-script/LEIAME.md (passo 3).
--   - O concluir devolve quarentena = linhas desta sincronização que terminaram pendentes.

begin;

-- ---------------------------------------------------------------------------
-- prog_sinc_iniciar(p = {cabecalho, total_linhas, origem})
-- ---------------------------------------------------------------------------

create function public.prog_sinc_iniciar(p jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = public
as $$
declare
  -- As 12 colunas da D15, grafia exata ('INTERVENÇAO' sem til no A).
  v_esperado constant text[] := array['DATA', 'SEMANA', 'NOTA', 'STATUS', 'POSTE', 'INTERVENÇAO', 'PEP',
                                      'DESCRIÇÃO', 'LOCALIDADE', 'EQUIPE', 'CLIENTES ATENDIDOS', 'OBSERVAÇÃO'];
  v_origem text := p->>'origem';
  v_total int;
  v_recebido text[];
  v_faltando text[];
  v_sobrando text[];
  v_repetidas text[];
  v_outra record;
  v_id bigint;
  v_msg text;
begin
  if p is null or jsonb_typeof(p) <> 'object'
     or jsonb_typeof(p->'cabecalho') is distinct from 'array'
     or jsonb_typeof(p->'total_linhas') is distinct from 'number'
     or (p->>'total_linhas') !~ '^[0-9]{1,9}$'
     or v_origem is null or v_origem not in ('apps-script', 'teste') then
    return jsonb_build_object('ok', false, 'codigo', 'PARAMETROS_INVALIDOS',
      'mensagem', 'iniciar exige cabecalho (lista), total_linhas (inteiro >= 0) e origem (apps-script ou teste).');
  end if;
  v_total := (p->>'total_linhas')::int;

  -- Uma sincronização por vez: serializa iniciar concorrentes.
  perform pg_advisory_xact_lock(hashtext('prog_sinc_iniciar'));

  update public.sincronizacoes
     set status = 'abandonada', fim = now(),
         mensagem = 'Abandonada: ficou em andamento por 30 min ou mais sem ser concluída.'
   where status = 'em_andamento' and inicio <= now() - interval '30 minutes';

  select s.id, s.inicio into v_outra
    from public.sincronizacoes s
   where s.status = 'em_andamento'
   order by s.inicio
   limit 1;
  if found then
    return jsonb_build_object('ok', false, 'codigo', 'EM_ANDAMENTO',
      'mensagem', format('A sincronização %s está em andamento desde %s (America/Belem); tente de novo depois.',
                         v_outra.id, to_char(v_outra.inicio at time zone 'America/Belem', 'DD/MM/YYYY HH24:MI')));
  end if;

  -- Cabeçalho: cada item sem os espaços das pontas; descartam-se só os vazios do fim.
  select coalesce(array_agg(c.nome order by c.ord), '{}')
    into v_recebido
    from (select btrim(coalesce(e.valor, '')) as nome, e.ord
            from jsonb_array_elements_text(p->'cabecalho') with ordinality as e(valor, ord)) c
   where c.ord <= (select coalesce(max(e2.ord), 0)
                     from jsonb_array_elements_text(p->'cabecalho') with ordinality as e2(valor, ord)
                    where btrim(coalesce(e2.valor, '')) <> '');

  select coalesce(array_agg(x order by x), '{}') into v_faltando
    from unnest(v_esperado) x where not (x = any (v_recebido));
  select coalesce(array_agg(distinct x), '{}') into v_sobrando
    from unnest(v_recebido) x where not (x = any (v_esperado));
  select coalesce(array_agg(x order by x), '{}') into v_repetidas
    from (select x from unnest(v_recebido) x group by x having count(*) > 1) r;

  if cardinality(v_faltando) > 0 or cardinality(v_sobrando) > 0 or cardinality(v_repetidas) > 0 then
    v_msg := format('Cabeçalho diferente das 12 colunas esperadas (D15). Faltando: %s. Sobrando: %s.',
                    coalesce(nullif(array_to_string(v_faltando, ', '), ''), 'nenhuma'),
                    coalesce(nullif(array_to_string(
                      array(select case when s = '' then '(coluna sem nome)' else s end from unnest(v_sobrando) s order by s),
                      ', '), ''), 'nenhuma'))
             || case when cardinality(v_repetidas) > 0
                     then format(' Repetidas: %s.', array_to_string(v_repetidas, ', ')) else '' end
             || ' Nada foi gravado.';
    insert into public.sincronizacoes (origem, status, fim, total_linhas, erros, mensagem)
    values (v_origem, 'erro', now(), v_total, 1, v_msg)
    returning id into v_id;
    insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
    values (v_id, 'erro', 'CABECALHO_DIFERENTE', null, v_msg, jsonb_build_object('cabecalho', p->'cabecalho'));
    return jsonb_build_object('ok', false, 'codigo', 'CABECALHO_DIFERENTE', 'id', v_id, 'mensagem', v_msg);
  end if;

  insert into public.sincronizacoes (origem, status, total_linhas)
  values (v_origem, 'em_andamento', v_total)
  returning id into v_id;
  return jsonb_build_object('ok', true, 'id', v_id);
end
$$;

-- ---------------------------------------------------------------------------
-- prog_sinc_lote(p = {id, linhas: [{linha, data, equipe, nota, colunas}]})
-- ---------------------------------------------------------------------------

create function public.prog_sinc_lote(p jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_id_txt text;
  v_id_ok boolean;
  v_id bigint;
  v_sinc record;
  v_teste boolean;
  v_qtd int;
  v_ruins int;
  v_chave text;
  v_chaves text[] := '{}';
  v_chaves_linha int[] := '{}';
  v_pos int;
  v_l jsonb;
  v_linha int;
  v_data_txt text;
  v_data date;
  v_a int; v_m int; v_d int; v_dias_mes int;
  v_equipe_txt text;
  v_equipe text;
  v_nota text;
  v_colunas jsonb;
  v_semana text;
  v_localidade text;
  v_existente record;
  v_tem_erro boolean;
  v_recebidas int := 0;
  v_gravadas int := 0;
  v_erros int := 0;
  v_avisos int := 0;
  v_inseridas int := 0;
  v_atualizadas int := 0;
begin
  -- id: inteiro positivo que cabe em bigint, conferido como texto antes da conversão (nunca lança exceção).
  -- (Sem CASE dentro de IF: o IF do plpgsql corta a condição no primeiro THEN.)
  v_id_txt := case when jsonb_typeof(p) = 'object' and jsonb_typeof(p->'id') = 'number' then p->>'id' end;
  v_id_ok := coalesce(v_id_txt ~ '^[0-9]{1,19}$', false);
  if v_id_ok then
    v_id_ok := v_id_txt::numeric between 1 and 9223372036854775807;
  end if;
  if not v_id_ok then
    return jsonb_build_object('ok', false, 'codigo', 'SINCRONIZACAO_INVALIDA',
      'mensagem', 'Sincronização não informada ou id inválido.');
  end if;
  v_id := v_id_txt::bigint;

  -- Trava a sincronização: lotes e conclusão da mesma sincronização não se intercalam.
  select s.id, s.status, s.origem into v_sinc from public.sincronizacoes s where s.id = v_id for update;
  if not found or v_sinc.status <> 'em_andamento' then
    return jsonb_build_object('ok', false, 'codigo', 'SINCRONIZACAO_INVALIDA',
      'mensagem', format('A sincronização %s não existe ou não está em andamento (situação: %s).',
                         v_id, coalesce(v_sinc.status, 'inexistente')));
  end if;
  v_teste := v_sinc.origem = 'teste';

  -- Forma do lote: lista de até 500 objetos, cada um com linha (inteiro de 1 a 2147483647) e colunas (objeto).
  -- Fora disso o lote inteiro é recusado (nada é contado, então a sincronização termina incompleta e nada é removido).
  if jsonb_typeof(p->'linhas') is distinct from 'array' then
    return jsonb_build_object('ok', false, 'codigo', 'PARAMETROS_INVALIDOS',
      'mensagem', 'O lote precisa de linhas: lista de objetos {linha, data, equipe, nota, colunas (objeto)}.');
  end if;
  v_qtd := jsonb_array_length(p->'linhas');
  if v_qtd > 500 then
    return jsonb_build_object('ok', false, 'codigo', 'PARAMETROS_INVALIDOS',
      'mensagem', format('Lote com %s linhas: o limite é 500 por lote. Nada deste lote foi gravado.', v_qtd));
  end if;
  select count(*) into v_ruins
    from jsonb_array_elements(p->'linhas') e(x)
   where jsonb_typeof(e.x) <> 'object'
      or jsonb_typeof(e.x->'colunas') is distinct from 'object'
      or jsonb_typeof(e.x->'linha') is distinct from 'number'
      or not coalesce(case when (e.x->>'linha') ~ '^[0-9]{1,10}$'
                           then (e.x->>'linha')::numeric between 1 and 2147483647 end, false);
  if v_ruins > 0 then
    return jsonb_build_object('ok', false, 'codigo', 'PARAMETROS_INVALIDOS',
      'mensagem', format('%s linha(s) do lote fora do formato {linha (inteiro de 1 a 2147483647), data, equipe, nota, colunas (objeto)}. Nada deste lote foi gravado.', v_ruins));
  end if;

  for v_l in select e.x from jsonb_array_elements(p->'linhas') with ordinality e(x, ord) order by e.ord loop
    v_recebidas := v_recebidas + 1;
    v_tem_erro := false;
    v_linha := (v_l->>'linha')::int;  -- já conferida acima

    -- DATA: AAAA-MM-DD e existente no calendário (2026-02-30 é inválida), sem depender de exceção.
    v_data_txt := case when jsonb_typeof(v_l->'data') = 'string' then v_l->>'data' end;
    v_data := null;
    if v_data_txt ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' then
      v_a := substr(v_data_txt, 1, 4)::int;
      v_m := substr(v_data_txt, 6, 2)::int;
      v_d := substr(v_data_txt, 9, 2)::int;
      -- Dias do mês (calculado fora do IF: o IF do plpgsql corta a condição no primeiro THEN, inclusive o de um CASE).
      v_dias_mes := case when v_m = 2 then case when (v_a % 4 = 0 and v_a % 100 <> 0) or v_a % 400 = 0 then 29 else 28 end
                         when v_m in (4, 6, 9, 11) then 30
                         else 31 end;
      if v_a >= 1 and v_m between 1 and 12 and v_d between 1 and v_dias_mes then
        v_data := make_date(v_a, v_m, v_d);
      end if;
    end if;
    if v_data is null then
      v_tem_erro := true;
      v_erros := v_erros + 1;
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'erro', 'DATA_INVALIDA', v_linha,
              format('DATA "%s" inválida: esperado AAAA-MM-DD com uma data que exista no calendário.',
                     coalesce(v_l->>'data', '')), v_l);
    end if;

    -- NOTA: sem os espaços das pontas; vazia é inválida.
    v_nota := btrim(coalesce(v_l->>'nota', ''));
    if v_nota = '' then
      v_tem_erro := true;
      v_erros := v_erros + 1;
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'erro', 'NOTA_INVALIDA', v_linha,
              format('NOTA vazia (DATA "%s", EQUIPE "%s").', coalesce(v_l->>'data', ''), coalesce(v_l->>'equipe', '')), v_l);
    end if;

    -- EQUIPE: maiúsculas sem espaços nas pontas; prefixo oficial em public.equipes ou alias da fonte 'programacao'.
    v_equipe_txt := upper(btrim(coalesce(v_l->>'equipe', '')));
    v_equipe := null;
    if v_equipe_txt <> '' then
      select e.equipe into v_equipe from public.equipes e where e.equipe = v_equipe_txt;
      if v_equipe is null then
        select a.equipe into v_equipe from public.equipe_alias a where a.fonte = 'programacao' and a.nome = v_equipe_txt;
      end if;
    end if;
    if v_equipe is null then
      v_tem_erro := true;
      v_erros := v_erros + 1;
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'erro', 'EQUIPE_DESCONHECIDA', v_linha,
              format('EQUIPE "%s" não está no cadastro de equipes nem em equipe_alias (fonte programacao).',
                     coalesce(v_l->>'equipe', '')), v_l);
    end if;

    continue when v_tem_erro;  -- linha com erro não é gravada (D24)

    if v_teste then
      -- Origem 'teste': só valida e reporta; nada é gravado em programacao. Chave repetida é conferida só dentro
      -- do lote (sem gravar não há onde lembrar as chaves dos lotes anteriores).
      v_chave := v_data::text || '|' || v_equipe || '|' || v_nota;
      v_pos := array_position(v_chaves, v_chave);
      if v_pos is not null then
        v_avisos := v_avisos + 1;
        insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
        values (v_id, 'aviso', 'LINHA_DUPLICADA', v_linha,
                format('Chave repetida nesta sincronização (DATA %s, EQUIPE %s, NOTA %s): vale a primeira (linha %s); esta foi ignorada.',
                       to_char(v_data, 'DD/MM/YYYY'), v_equipe, v_nota, v_chaves_linha[v_pos]), v_l);
      else
        v_chaves := v_chaves || v_chave;
        v_chaves_linha := v_chaves_linha || v_linha;
      end if;
      continue;
    end if;

    -- colunas: nomes sem os espaços das pontas (o template traz 'DESCRIÇÃO ' e 'LOCALIDADE '); valores como vieram.
    select coalesce(jsonb_object_agg(btrim(c.k), c.v), '{}'::jsonb) into v_colunas
      from jsonb_each(v_l->'colunas') c(k, v);
    v_semana := nullif(btrim(v_colunas->>'SEMANA'), '');
    v_localidade := nullif(btrim(v_colunas->>'LOCALIDADE'), '');

    select g.id, g.colunas, g.linha_origem, g.removida_em, g.sincronizacao_id, g.quarentena
      into v_existente
      from public.programacao g
     where g.data = v_data and g.equipe = v_equipe and g.obra = v_nota
       for update;

    if not found then
      -- Linha nova entra PENDENTE (quarentena, fora do painel): só o concluir de uma sincronização confirmada a ativa.
      insert into public.programacao (data, equipe, obra, semana, localidade, colunas, linha_origem, sincronizacao_id,
                                      removida_em, quarentena)
      values (v_data, v_equipe, v_nota, v_semana, v_localidade, v_colunas, v_linha, v_id, now(), true);
      v_inseridas := v_inseridas + 1;
      v_gravadas := v_gravadas + 1;
    elsif v_existente.sincronizacao_id = v_id then
      -- Mesma (data, equipe, obra) já vista nesta sincronização: vale a primeira (P17).
      v_avisos := v_avisos + 1;
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'aviso', 'LINHA_DUPLICADA', v_linha,
              format('Chave repetida nesta sincronização (DATA %s, EQUIPE %s, NOTA %s): vale a primeira (linha %s); esta foi ignorada.',
                     to_char(v_data, 'DD/MM/YYYY'), v_equipe, v_nota, coalesce(v_existente.linha_origem::text, '?')), v_l);
    elsif v_existente.removida_em is not null then
      -- Removida (de forma comum ou em quarentena): NÃO volta aqui. Fica pendente (quarentena, removida_em mantido) e
      -- registra que esta sincronização a viu (sincronizacao_id, linha_origem, valores). O concluir a restaura só se
      -- esta sincronização for confirmada (completa, real e sem remoção em massa).
      update public.programacao
         set quarentena = true, colunas = v_colunas, semana = v_semana, localidade = v_localidade,
             linha_origem = v_linha, atualizada_em = now(), sincronizacao_id = v_id
       where id = v_existente.id;
      v_gravadas := v_gravadas + 1;
    elsif v_existente.colunas is distinct from v_colunas or v_existente.linha_origem is distinct from v_linha then
      update public.programacao
         set colunas = v_colunas, semana = v_semana, localidade = v_localidade,
             linha_origem = v_linha, atualizada_em = now(), sincronizacao_id = v_id
       where id = v_existente.id;
      v_atualizadas := v_atualizadas + 1;
      v_gravadas := v_gravadas + 1;
    else
      update public.programacao set sincronizacao_id = v_id where id = v_existente.id;
      v_gravadas := v_gravadas + 1;
    end if;
  end loop;

  update public.sincronizacoes
     set recebidas = recebidas + v_recebidas,
         inseridas = inseridas + v_inseridas,
         atualizadas = atualizadas + v_atualizadas,
         erros = erros + v_erros,
         avisos = avisos + v_avisos
   where id = v_id;

  return jsonb_build_object('ok', true, 'recebidas', v_recebidas, 'gravadas', v_gravadas,
                            'erros', v_erros, 'avisos', v_avisos);
end
$$;

-- ---------------------------------------------------------------------------
-- prog_sinc_concluir(p = {id})
-- ---------------------------------------------------------------------------

create function public.prog_sinc_concluir(p jsonb)
returns jsonb
language plpgsql
security invoker
set search_path = public
as $$
declare
  v_id_txt text;
  v_id_ok boolean;
  v_id bigint;
  v_sinc public.sincronizacoes%rowtype;
  v_status text;
  v_distintas int;
  v_candidatas int;
  v_ativas_antes int;
  v_removidas int := 0;
  v_quarentena int := 0;
  v_bloquearia boolean;
  v_liberadas int := 0;
  v_msg text;
  v_lista jsonb;
begin
  -- id conferido como texto antes da conversão (ver prog_sinc_lote).
  v_id_txt := case when jsonb_typeof(p) = 'object' and jsonb_typeof(p->'id') = 'number' then p->>'id' end;
  v_id_ok := coalesce(v_id_txt ~ '^[0-9]{1,19}$', false);
  if v_id_ok then
    v_id_ok := v_id_txt::numeric between 1 and 9223372036854775807;
  end if;
  if not v_id_ok then
    return jsonb_build_object('ok', false, 'codigo', 'SINCRONIZACAO_INVALIDA',
      'mensagem', 'Sincronização não informada ou id inválido.');
  end if;
  v_id := v_id_txt::bigint;

  select * into v_sinc from public.sincronizacoes s where s.id = v_id for update;
  if not found or v_sinc.status <> 'em_andamento' then
    return jsonb_build_object('ok', false, 'codigo', 'SINCRONIZACAO_INVALIDA',
      'mensagem', format('A sincronização %s não existe ou não está em andamento (situação: %s).',
                         v_id, coalesce(v_sinc.status, 'inexistente')));
  end if;

  -- Números de linha distintos recebidos: toda linha aceita deixa rastro com o seu número, na programacao
  -- (linha_origem das linhas vistas nesta sincronização) ou em sincronizacao_erros (erro de linha ou LINHA_DUPLICADA).
  -- Limitação da origem 'teste': as linhas aceitas não deixam rastro (nada vai para a programacao e não há outra
  -- tabela para o número da linha sem criar uma ou poluir os avisos), então ali os números de linha distintos NÃO são
  -- conferidos (v_distintas fica nulo) e só a contagem decide se está completa: lote repetido + lote perdido passa.
  -- É seguro porque 'teste' nunca grava nem remove linhas; a mensagem do teste avisa a limitação.
  if v_sinc.origem = 'teste' then
    v_distintas := null;
  else
    select count(distinct x.l) into v_distintas
      from (select g.linha_origem as l from public.programacao g where g.sincronizacao_id = v_id
            union all
            select e.linha from public.sincronizacao_erros e where e.sincronizacao_id = v_id and e.linha is not null) x;
  end if;

  if v_sinc.recebidas is distinct from v_sinc.total_linhas
     or (v_sinc.origem <> 'teste' and v_distintas is distinct from v_sinc.total_linhas) then
    -- Só a sincronização completa remove linhas: cada número de linha esperado recebido exatamente uma vez.
    v_status := 'incompleta';
    v_msg := format('Recebidas %s de %s linhas esperadas (%s); nenhuma linha foi marcada como removida, e as linhas novas ou que voltaram ficam em quarentena (fora do painel) até uma sincronização completa.',
                    v_sinc.recebidas, coalesce(v_sinc.total_linhas::text, '?'),
                    coalesce(v_distintas::text || ' números de linha distintos',
                             'números de linha distintos não conferidos na origem teste'));
    insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
    values (v_id, 'erro', 'SINCRONIZACAO_INCOMPLETA', null, v_msg,
            jsonb_build_object('recebidas', v_sinc.recebidas, 'total_linhas', v_sinc.total_linhas,
                               'linhas_distintas', v_distintas));
    update public.sincronizacoes set status = v_status, fim = now(), erros = erros + 1, mensagem = v_msg where id = v_id;
  elsif v_sinc.origem = 'teste' then
    -- Teste: valida e reporta; nunca grava nem remove linhas da programacao.
    v_status := case when v_sinc.erros > 0 then 'ok_com_erros' else 'ok' end;
    v_msg := 'Sincronização de teste: as linhas foram só validadas; nada foi gravado nem removido na programação. Completa pela contagem (no teste os números de linha distintos não são conferidos).';
    update public.sincronizacoes set status = v_status, fim = now(), mensagem = v_msg where id = v_id;
  else
    -- O lote nunca ativa linha (nova ou removida entra pendente, em quarentena) nem remove: as ativas de agora são
    -- exatamente as ativas antes desta sincronização, todas confirmadas por uma sincronização anterior. Nenhuma
    -- sincronização não confirmada (incompleta, com remoção em massa) muda o denominador da seguinte.
    select count(*) filter (where g.sincronizacao_id is distinct from v_id), count(*)
      into v_candidatas, v_ativas_antes
      from public.programacao g
     where g.removida_em is null;
    -- Regra da remoção em massa (exatamente 10% remove). Decide o bloqueio e a confirmação das pendentes.
    v_bloquearia := v_candidatas > 20 and v_candidatas * 10 > v_ativas_antes;

    if not v_bloquearia then
      -- Sincronização confirmada (completa, real, sem remoção em massa): ativa as pendentes que ela viu (novas e
      -- removidas que voltaram, inclusive de quarentenas anteriores). restauradas = as que já existiam antes dela.
      with liberadas as (
        update public.programacao g
           set quarentena = false, removida_em = null, atualizada_em = now()
         where g.sincronizacao_id = v_id and g.quarentena
        returning g.criada_em)
      select count(*) filter (where l.criada_em < v_sinc.inicio) into v_liberadas from liberadas l;
      if v_liberadas > 0 then
        update public.sincronizacoes set restauradas = restauradas + v_liberadas where id = v_id;
      end if;
    end if;

    if v_sinc.erros > 0 then
      -- Erro de linha: a linha rejeitada pode continuar na planilha (equipe fora do cadastro, data digitada errado).
      -- Nada é removido; a remoção fica para a próxima sincronização sem erros. Se a regra bloquearia, as pendentes
      -- desta sincronização ficam em quarentena (aba trocada com uma linha ruim não ativa nada).
      v_status := 'ok_com_erros';
      v_msg := format('%s erro(s) de linha nesta sincronização: nenhuma linha foi marcada como removida (%s linha(s) ativa(s) não vista(s) nesta sincronização). A remoção fica para a próxima sincronização sem erros.',
                      v_sinc.erros, v_candidatas)
               || case when v_bloquearia
                       then format(' A sincronização marcaria %s de %s linhas ativas como removidas (mais de 20 e mais de 10%%): as linhas novas ou que voltaram ficam em quarentena, fora do painel. Confira se a aba foi filtrada, trocada ou apagada.',
                                   v_candidatas, v_ativas_antes)
                       else '' end;
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'aviso', 'REMOCAO_ADIADA', null, v_msg,
              jsonb_build_object('candidatas', v_candidatas, 'erros', v_sinc.erros));
      update public.sincronizacoes set status = v_status, fim = now(), avisos = avisos + 1, mensagem = v_msg where id = v_id;
    elsif v_bloquearia then
      -- Proteção contra remoção em massa (aba filtrada, trocada ou apagada por engano). Exatamente 10% remove.
      -- Nada é removido e nada é ativado: as linhas novas ou que voltaram (pendentes desde o lote) continuam em
      -- quarentena, persistente, até uma sincronização confirmada as ver. Nunca é apagada (D6).
      select count(*) into v_quarentena from public.programacao g where g.sincronizacao_id = v_id and g.quarentena;
      v_status := 'remocao_bloqueada';
      v_msg := format('A sincronização marcaria %s de %s linhas ativas (antes desta sincronização) como removidas (limite: mais de 20 e mais de 10%%); nada foi removido. Quarentena: %s linha(s) desta sincronização (novas ou que estavam removidas) ficam marcadas como removidas, fora do painel, até a aba certa voltar (só saem da quarentena numa sincronização que não seja bloqueada). Confira se a aba foi filtrada, trocada ou apagada.',
                      v_candidatas, v_ativas_antes, v_quarentena);
      insert into public.sincronizacao_erros (sincronizacao_id, gravidade, codigo, linha, mensagem, dados)
      values (v_id, 'erro', 'REMOCAO_EM_MASSA', null, v_msg,
              jsonb_build_object('candidatas', v_candidatas, 'ativas_antes', v_ativas_antes, 'quarentena', v_quarentena));
      update public.sincronizacoes set status = v_status, fim = now(), erros = erros + 1, mensagem = v_msg where id = v_id;
    else
      -- Linha que sumiu da planilha: marca removida_em, nunca apaga (D6).
      update public.programacao g
         set removida_em = now()
       where g.removida_em is null and g.sincronizacao_id is distinct from v_id;
      get diagnostics v_removidas = row_count;
      v_status := 'ok';
      update public.sincronizacoes set status = v_status, fim = now(), removidas = v_removidas where id = v_id;
    end if;
  end if;

  -- quarentena devolvida = linhas desta sincronização que terminaram em quarentena (em qualquer situação: a
  -- incompleta, por exemplo, não libera as que viu). Origem teste não grava nada: 0.
  if v_sinc.origem <> 'teste' then
    select count(*) into v_quarentena from public.programacao g where g.sincronizacao_id = v_id and g.quarentena;
  end if;

  select * into v_sinc from public.sincronizacoes s where s.id = v_id;

  select coalesce(jsonb_agg(jsonb_build_object('codigo', x.codigo, 'linha', x.linha, 'mensagem', x.mensagem)
                            order by x.linha nulls first, x.id), '[]'::jsonb)
    into v_lista
    from (select e.id, e.codigo, e.linha, e.mensagem
            from public.sincronizacao_erros e
           where e.sincronizacao_id = v_id and e.gravidade = 'erro'
           order by e.linha nulls first, e.id
           limit 50) x;

  return jsonb_build_object('ok', true, 'status', v_sinc.status,
    'inseridas', v_sinc.inseridas, 'atualizadas', v_sinc.atualizadas, 'restauradas', v_sinc.restauradas,
    'removidas', v_sinc.removidas, 'quarentena', v_quarentena,
    'erros', v_sinc.erros, 'avisos', v_sinc.avisos, 'erros_lista', v_lista);
end
$$;

-- ---------------------------------------------------------------------------
-- Permissões: só a service_role executa.
-- ---------------------------------------------------------------------------

revoke execute on function public.prog_sinc_iniciar(jsonb) from public, anon, authenticated;
revoke execute on function public.prog_sinc_lote(jsonb) from public, anon, authenticated;
revoke execute on function public.prog_sinc_concluir(jsonb) from public, anon, authenticated;
grant execute on function public.prog_sinc_iniciar(jsonb) to service_role;
grant execute on function public.prog_sinc_lote(jsonb) to service_role;
grant execute on function public.prog_sinc_concluir(jsonb) to service_role;

comment on function public.prog_sinc_iniciar(jsonb) is
  'Sincronização da programação, passo 1: abandona as em_andamento há 30 min ou mais; recusa se ainda houver outra (EM_ANDAMENTO); confere o cabeçalho contra as 12 colunas da D15 (CABECALHO_DIFERENTE: registra e não grava nada). Só service_role.';
comment on function public.prog_sinc_lote(jsonb) is
  'Sincronização da programação, passo 2: lote de até 500 linhas com linha inteira (senão PARAMETROS_INVALIDOS, nada gravado); valida e grava (DATA_INVALIDA, NOTA_INVALIDA, EQUIPE_DESCONHECIDA não gravam a linha; LINHA_DUPLICADA é aviso, vale a primeira, P17); por (data, equipe, obra) (R1, D8) atualiza a linha ativa, e insere a nova ou marca a removida que voltou como pendente (quarentena, fora do painel; o concluir decide). Nunca ativa nem remove linha. Origem teste só valida. Só service_role.';
comment on function public.prog_sinc_concluir(jsonb) is
  'Sincronização da programação, passo 3: só a sincronização confirmada (completa, real e sem remoção em massa: não mais de 20 ou não mais de 10% das ativas antes a remover) ativa as linhas pendentes que viu (novas e que voltaram); incompleta (contagem ou números de linha distintos ≠ total) não remove nem ativa nada; com erro de linha → ok_com_erros e aviso REMOCAO_ADIADA, nada removido (ativa as pendentes só se passaria na regra); remoção em massa → remocao_bloqueada (REMOCAO_EM_MASSA), nada removido nem ativado; pendentes não ativadas ficam em quarentena persistente (devolve quarentena = N); origem teste nunca grava nem remove e confere só a contagem; senão marca removida_em nas linhas não vistas, sem apagar (D6). Só service_role.';

commit;
