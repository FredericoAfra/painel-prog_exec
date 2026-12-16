-- F2 — Migração 1: tabelas, RLS e permissões (PRD › Modelo de dados; Acesso e publicação; D6, D8, D21, D22, D24, D28).
-- Aplicar no SQL Editor do Supabase, em ordem (não usar `supabase db push`: o projeto é compartilhado com o painel de metas).
-- Não cria, altera nem referencia por chave estrangeira a tabela compartilhada de equipes do painel de metas (D21):
-- as colunas `equipe` daqui guardam o prefixo oficial como texto.

begin;

-- ---------------------------------------------------------------------------
-- Tabelas
-- ---------------------------------------------------------------------------

create table public.fiscais (
  id smallint generated always as identity primary key,
  nome text not null unique,
  ativo boolean not null default true,
  criado_em timestamptz not null default now()
);

create table public.equipe_fiscal (
  id bigint generated always as identity primary key,
  equipe text not null,
  fiscal_id smallint not null references public.fiscais(id),
  inicio date not null,
  fim date,
  check (fim is null or fim >= inicio)
);
create index equipe_fiscal_equipe_inicio_idx on public.equipe_fiscal (equipe, inicio);

create table public.equipe_alias (
  fonte text not null,
  nome text not null check (nome = upper(btrim(nome))),
  equipe text not null,
  primary key (fonte, nome)
);

create table public.motivos (
  id smallint primary key,
  nome text not null unique,
  exige_observacao boolean not null default false,
  ativo boolean not null default true
);

create table public.sincronizacoes (
  id bigint generated always as identity primary key,
  origem text not null check (origem in ('apps-script', 'teste')),
  status text not null check (status in ('em_andamento', 'ok', 'ok_com_erros', 'erro', 'incompleta', 'remocao_bloqueada', 'abandonada')),
  inicio timestamptz not null default now(),
  fim timestamptz,
  total_linhas int,
  recebidas int not null default 0,
  inseridas int not null default 0,
  atualizadas int not null default 0,
  restauradas int not null default 0,
  removidas int not null default 0,
  erros int not null default 0,
  avisos int not null default 0,
  mensagem text
);

create table public.sincronizacao_erros (
  id bigint generated always as identity primary key,
  sincronizacao_id bigint not null references public.sincronizacoes(id),
  gravidade text not null check (gravidade in ('erro', 'aviso')),
  codigo text not null,
  linha int,
  mensagem text not null,
  dados jsonb
);
create index sincronizacao_erros_sincronizacao_id_idx on public.sincronizacao_erros (sincronizacao_id);

create table public.programacao (
  id bigint generated always as identity primary key,
  data date not null,
  equipe text not null,
  obra text not null,
  semana text,
  localidade text,
  colunas jsonb not null,
  linha_origem int,
  criada_em timestamptz not null default now(),
  atualizada_em timestamptz not null default now(),
  sincronizacao_id bigint references public.sincronizacoes(id),
  removida_em timestamptz,
  -- Quarentena (ver prog_sinc_lote e prog_sinc_concluir): linha nova ou que voltou, pendente até aparecer numa
  -- sincronização confirmada (completa, real, sem remoção em massa). Sempre com removida_em preenchido, então nenhuma
  -- view (removida_em is null) a conta.
  quarentena boolean not null default false,
  unique (data, equipe, obra),
  constraint programacao_quarentena_removida check (not quarentena or removida_em is not null)
);
create index programacao_obra_data_idx on public.programacao (obra, data);
create index programacao_equipe_data_idx on public.programacao (equipe, data);

-- ---------------------------------------------------------------------------
-- R8: um fiscal vigente por equipe em cada data (fim inclusivo; fim nulo = aberto)
-- ---------------------------------------------------------------------------

create function public.equipe_fiscal_sem_sobreposicao()
returns trigger
language plpgsql
set search_path = public
as $$
declare
  conflito record;
begin
  -- Serializa gravações da mesma equipe: sem isso, duas transações simultâneas passariam juntas.
  perform pg_advisory_xact_lock(hashtext('equipe_fiscal:' || new.equipe));

  select v.id, v.fiscal_id, v.inicio, v.fim
    into conflito
    from public.equipe_fiscal v
   where v.equipe = new.equipe
     and v.id is distinct from new.id
     and daterange(v.inicio, v.fim, '[]') && daterange(new.inicio, new.fim, '[]')
   limit 1;

  if found then
    raise exception 'Vigência sobreposta para a equipe %: % a % conflita com a vigência % (% a %)',
        new.equipe, new.inicio, coalesce(new.fim::text, 'aberto'),
        conflito.id, conflito.inicio, coalesce(conflito.fim::text, 'aberto')
      using errcode = 'check_violation',
            hint = 'Feche a vigência anterior (fim = dia anterior ao novo início) antes de abrir a nova (R8, D6).';
  end if;

  return new;
end
$$;

create trigger equipe_fiscal_sem_sobreposicao
  before insert or update on public.equipe_fiscal
  for each row execute function public.equipe_fiscal_sem_sobreposicao();

-- ---------------------------------------------------------------------------
-- Motivos iniciais (PRD › Lista inicial de motivos; o 10 exige observação, R7)
-- ---------------------------------------------------------------------------

insert into public.motivos (id, nome, exige_observacao) values
  (1, 'Chuva ou condição climática', false),
  (2, 'Falta de material', false),
  (3, 'Sem desligamento ou autorização da concessionária', false),
  (4, 'Acesso negado ou cliente ausente', false),
  (5, 'Equipe desviada para emergência', false),
  (6, 'Veículo ou equipamento com defeito', false),
  (7, 'Equipe incompleta', false),
  (8, 'Obra reprogramada pela fiscalização', false),
  (9, 'Problema de projeto ou campo divergente', false),
  (10, 'Outros (observação obrigatória)', true);

-- ---------------------------------------------------------------------------
-- Segurança (D22): RLS em todas; o Supabase concede tudo a anon/authenticated por padrão, então revoga-se tudo
-- e devolve-se só o select das tabelas que o painel lê. Nenhuma policy de escrita: só a service_role grava.
-- ---------------------------------------------------------------------------

alter table public.fiscais enable row level security;
alter table public.equipe_fiscal enable row level security;
alter table public.equipe_alias enable row level security;
alter table public.motivos enable row level security;
alter table public.sincronizacoes enable row level security;
alter table public.sincronizacao_erros enable row level security;
alter table public.programacao enable row level security;

revoke all on table
  public.fiscais, public.equipe_fiscal, public.equipe_alias, public.motivos,
  public.sincronizacoes, public.sincronizacao_erros, public.programacao
  from anon, authenticated;

-- Sequências das colunas identity (só as destas tabelas; as do painel de metas não são tocadas).
revoke all on sequence
  public.fiscais_id_seq, public.equipe_fiscal_id_seq, public.sincronizacoes_id_seq,
  public.sincronizacao_erros_id_seq, public.programacao_id_seq
  from anon, authenticated;

revoke all on function public.equipe_fiscal_sem_sobreposicao() from public, anon, authenticated;

grant select on table
  public.fiscais, public.equipe_fiscal, public.motivos,
  public.programacao, public.sincronizacoes, public.sincronizacao_erros
  to anon, authenticated;

-- A service_role (função serverless e scripts de carga) grava; o grant é explícito para não depender do padrão.
grant all on table
  public.fiscais, public.equipe_fiscal, public.equipe_alias, public.motivos,
  public.sincronizacoes, public.sincronizacao_erros, public.programacao
  to service_role;
grant usage, select on sequence
  public.fiscais_id_seq, public.equipe_fiscal_id_seq, public.sincronizacoes_id_seq,
  public.sincronizacao_erros_id_seq, public.programacao_id_seq
  to service_role;

create policy leitura_publica on public.fiscais for select to anon, authenticated using (true);
create policy leitura_publica on public.equipe_fiscal for select to anon, authenticated using (true);
create policy leitura_publica on public.motivos for select to anon, authenticated using (true);
create policy leitura_publica on public.programacao for select to anon, authenticated using (true);
create policy leitura_publica on public.sincronizacoes for select to anon, authenticated using (true);
create policy leitura_publica on public.sincronizacao_erros for select to anon, authenticated using (true);
-- equipe_alias: sem grant nem policy para anon/authenticated (só a sincronização a usa).

-- ---------------------------------------------------------------------------
-- Comentários
-- ---------------------------------------------------------------------------

comment on table public.fiscais is
  'Fiscais da programação de obras (F2). Nome único; desativar (ativo = false) em vez de apagar (D6). Carga por script versionado (D22, D28).';
comment on table public.equipe_fiscal is
  'Vigência equipe × fiscal (R8): um fiscal vigente por equipe em cada data, fim inclusivo, fim nulo = vigente; o gatilho equipe_fiscal_sem_sobreposicao rejeita sobreposição. Troca de fiscal fecha o período anterior e abre outro, sem apagar (D6). equipe = prefixo oficial em texto, sem FK para a tabela de equipes do painel de metas (D21); vigências iniciais desde 02/06/2026 (D28).';
comment on table public.equipe_alias is
  'Tradução do nome da equipe em cada fonte (fonte, nome em maiúsculas sem espaços nas pontas) para o prefixo oficial. Sem leitura anônima (D22).';
comment on table public.motivos is
  'Lista fechada de motivos de não execução (R7). Pode ser desativado; motivo já usado nunca é apagado (D6). "Sem justificativa" não está aqui: é calculado (D20).';
comment on table public.sincronizacoes is
  'Registro de cada sincronização da programação (Apps Script → função serverless → banco). Alimenta a "última atualização" e a faixa de alerta (D24).';
comment on table public.sincronizacao_erros is
  'Erros e avisos de cada sincronização: gravidade, código, linha da planilha, mensagem e valores da linha (D24).';
comment on table public.programacao is
  'Cópia da programação (R1): uma linha por data × equipe × obra (NOTA), única por (data, equipe, obra) (D8). Linha que some da planilha recebe removida_em e nunca é apagada; se volta, removida_em é limpo (D6, D23). colunas = as 12 colunas originais (D15). quarentena = linha nova ou que voltou, ainda não confirmada: fica com removida_em até aparecer numa sincronização confirmada (completa, real, sem remoção em massa).';

commit;
