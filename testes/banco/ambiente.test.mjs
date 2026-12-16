import test from 'node:test';
import assert from 'node:assert/strict';
import { novoBanco, comoPapel } from './banco.mjs';

const db = await novoBanco();


test('plpgsql', async (t) => {
  await db.exec(`create function public.t_soma(a int, b int) returns int language plpgsql as $$ begin return a + b; end $$;`);
  const r = await db.query('select public.t_soma(2,3) as v');
  assert.equal(r.rows[0].v, 5);
});

test('jsonb_to_recordset', async () => {
  const r = await db.query(
    `select * from jsonb_to_recordset('[{"a":1,"b":"x"},{"a":2,"b":"y"}]'::jsonb) as t(a int, b text) order by a`);
  assert.deepEqual(r.rows, [{ a: 1, b: 'x' }, { a: 2, b: 'y' }]);
});

test('fuso America/Belem', async (t) => {
  let r;
  try {
    r = await db.query(
      `select (((date '2026-12-10' + 1) + time '08:00') at time zone 'America/Belem' = timestamptz '2026-12-11 11:00:00+00') as ok`);
  } catch (e) { return t.skip(`sem tzdata: ${e.message}; alternativa: interval '-3 hours' (Belém não tem horário de verão)`); }
  assert.equal(r.rows[0].ok, true);
});

test('papel anon: select permitido, insert negado (42501)', async () => {
  const s = await comoPapel(db, 'anon', 'select count(*)::int as n from public.equipes');
  assert.equal(s.ok, true);
  assert.equal(s.linhas[0].n, 6);
  const i = await comoPapel(db, 'anon', `insert into public.equipes(equipe) values ('X')`);
  assert.equal(i.ok, false);
  assert.equal(i.erro.code, '42501');
});

test('create view with (security_invoker = true)', async (t) => {
  try {
    await db.exec(`create view public.v_eq with (security_invoker = true) as select equipe from public.equipes`);
  } catch (e) { return t.skip(`security_invoker indisponível: ${e.message}`); }
  const r = await comoPapel(db, 'anon', 'select count(*)::int as n from public.v_eq');
  assert.equal(r.ok, true);
  assert.equal(r.linhas[0].n, 6);
});

test('trigger plpgsql', async () => {
  await db.exec(`
    create table public.t_trg (id int, carimbo text);
    create function public.t_fn() returns trigger language plpgsql as $$ begin new.carimbo := 'ok'; return new; end $$;
    create trigger t_bi before insert on public.t_trg for each row execute function public.t_fn();
    insert into public.t_trg(id) values (1);`);
  const r = await db.query('select carimbo from public.t_trg');
  assert.equal(r.rows[0].carimbo, 'ok');
});
