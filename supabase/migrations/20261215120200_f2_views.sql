-- F2 / T04: função e views que alimentam o painel (somente leitura).
-- Grão de fn_execucao_programacao / v_execucao_programacao: 1 linha = programação não removida (data × equipe × obra).
-- Depende de 20261215120000_f2_tabelas.sql. Não altera public.equipes (D21).
begin;

-- Status sem reports na F2 (P16): 'Não executada' a partir das 08:00 (America/Belem) do dia seguinte (R3, D20); antes, 'Aguardando'.
create or replace function public.fn_execucao_programacao(ref timestamptz)
returns table (
  id bigint, data date, equipe text, obra text, fiscal_id smallint, status text,
  motivo_id smallint, observacao text, origem text, tem_programacao_posterior boolean,
  localidade text, colunas jsonb, linha_origem int
)
language sql stable security invoker
set search_path = public
as $$
  select
    p.id, p.data, p.equipe, p.obra,
    -- R8: vigência do dia (fim inclusivo; fim null = aberta). Sem vigência: null = "Sem fiscal" (P9).
    -- A trigger de sobreposição garante no máximo uma; limit 1 + order é só defesa.
    (select ef.fiscal_id from public.equipe_fiscal ef
      where ef.equipe = p.equipe and ef.inicio <= p.data and (ef.fim is null or p.data <= ef.fim)
      order by ef.inicio desc limit 1) as fiscal_id,
    case when ref >= ((p.data + 1) + time '08:00') at time zone 'America/Belem'
         then 'Não executada' else 'Aguardando' end as status,
    null::smallint as motivo_id,
    ''::text as observacao,
    'automático'::text as origem,
    -- D9: a mesma obra voltou a ser programada depois (qualquer equipe), ignorando removidas (R1).
    exists (select 1 from public.programacao q
             where q.obra = p.obra and q.data > p.data and q.removida_em is null) as tem_programacao_posterior,
    p.localidade, p.colunas, p.linha_origem
  from public.programacao p
  where p.removida_em is null
$$;

create view public.v_execucao_programacao with (security_invoker = true) as
  select * from public.fn_execucao_programacao(now());

-- Uma linha. Textos de data no formato que o front espera (sufixo -03:00; web/js/formato.js › dataHora).
-- Sincronizações de origem 'teste' são ignoradas (não gravam a programação): não contam como última atualização
-- nem aparecem como última sincronização ou na faixa de erros.
create view public.v_painel_meta with (security_invoker = true) as
with fmt as (
  select 'YYYY-MM-DD"T"HH24:MI:SS' as f
), ult as (
  select s.* from public.sincronizacoes s where s.origem <> 'teste' order by s.inicio desc, s.id desc limit 1
)
select
  to_char(now() at time zone 'America/Belem', (select f from fmt)) || '-03:00' as agora,
  (select to_char(max(s.fim) at time zone 'America/Belem', (select f from fmt)) || '-03:00'
     from public.sincronizacoes s
    where s.status in ('ok', 'ok_com_erros') and s.fim is not null and s.origem <> 'teste') as ultima_atualizacao,
  (select jsonb_build_object(
      'id', u.id, 'status', u.status, 'origem', u.origem,
      'inicio', to_char(u.inicio at time zone 'America/Belem', (select f from fmt)) || '-03:00',
      'fim', case when u.fim is null then null
                  else to_char(u.fim at time zone 'America/Belem', (select f from fmt)) || '-03:00' end,
      'total_linhas', u.total_linhas, 'recebidas', u.recebidas, 'inseridas', u.inseridas,
      'atualizadas', u.atualizadas, 'restauradas', u.restauradas, 'removidas', u.removidas,
      'erros', u.erros, 'avisos', u.avisos, 'mensagem', u.mensagem)
     from ult u) as ultima_sincronizacao,
  (select coalesce(jsonb_agg(jsonb_build_object(
            'gravidade', e.gravidade, 'codigo', e.codigo, 'linha', e.linha, 'mensagem', e.mensagem)
          order by (e.gravidade = 'erro') desc, e.linha nulls last, e.id), '[]'::jsonb)
     from (select x.* from public.sincronizacao_erros x
            where x.sincronizacao_id = (select id from ult)
            order by (x.gravidade = 'erro') desc, x.linha nulls last, x.id
            limit 50) e) as ultima_sincronizacao_erros;

-- Equipes que o painel pode mostrar: com vigência de fiscal ou com programação não removida.
create view public.v_painel_equipes with (security_invoker = true) as
select e.equipe as prefixo, e.regional as polo, e.cadastrada as ativa
  from public.equipes e
 where exists (select 1 from public.equipe_fiscal ef where ef.equipe = e.equipe)
    or exists (select 1 from public.programacao p where p.equipe = e.equipe and p.removida_em is null);

-- Permissões: só leitura. Função nova: tira o execute de PUBLIC (padrão do Postgres) antes de conceder.
revoke all on function public.fn_execucao_programacao(timestamptz) from public, anon, authenticated;
grant execute on function public.fn_execucao_programacao(timestamptz) to anon, authenticated, service_role;
revoke all on public.v_execucao_programacao, public.v_painel_meta, public.v_painel_equipes from anon, authenticated;
grant select on public.v_execucao_programacao, public.v_painel_meta, public.v_painel_equipes to anon, authenticated, service_role;

comment on function public.fn_execucao_programacao(timestamptz) is
  'Programação não removida (R1) com fiscal vigente (R8), status automático (R3/D20, sem reports na F2) e tem_programacao_posterior (D9). ref = instante de cálculo.';
comment on view public.v_execucao_programacao is 'fn_execucao_programacao(now()). 1 linha = data × equipe × obra.';
comment on view public.v_painel_meta is 'Uma linha: hora atual, última atualização ok e última sincronização com erros (texto com -03:00); ignora origem teste.';
comment on view public.v_painel_equipes is 'Equipes com vigência de fiscal ou programação ativa (prefixo, polo, ativa).';

commit;
