-- Simula, só para os testes, o que o Supabase e o painel de metas já têm.
-- NÃO é migração: nunca vai para supabase/migrations/.
create role anon nologin;
create role authenticated nologin;
create role service_role nologin bypassrls;

grant usage on schema public to anon, authenticated, service_role;

-- O Supabase faz isso por padrão; é o que torna obrigatório o revoke nas migrações.
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;

-- Tabela compartilhada do painel de metas (sem as FKs de empresas/regionais).
create table public.equipes (
  equipe text primary key,
  empresa text,
  regional text,
  workzone text,
  cadastrada boolean,
  fiscal text,
  gerente text,
  coordenador text,
  lider_equipe text
);
alter table public.equipes enable row level security;
create policy leitura_publica on public.equipes for select to anon, authenticated using (true);
revoke all on public.equipes from anon, authenticated;
grant select on public.equipes to anon, authenticated;

insert into public.equipes (equipe, regional, cadastrada) values
  ('EQ 01', 'CENTRO', true), ('EQ 02', 'CENTRO', true), ('EQ 03', 'CENTRO', true),
  ('EQ 04', 'CENTRO', true), ('EQ 05', 'CENTRO', true), ('EQ 06', 'CENTRO', true);
