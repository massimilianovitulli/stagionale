-- Foreclime: archivio gratuito per segnalazioni dal territorio e avvisi ad app chiusa.
-- Da eseguire una volta in Supabase → SQL Editor → New query → Run.

-- 1) Segnalazioni anonime (posizione arrotondata a circa 2 km)
create table if not exists public.reports (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  kind text not null check (kind in ('neve','pioggia','grandine','nebbia','foschia','gelicidio','ghiaccio','vento','mareggiata','sole','temporale')),
  lat numeric(5,2) not null check (lat between 35 and 48),
  lon numeric(5,2) not null check (lon between 6 and 19),
  note text check (note is null or char_length(note) <= 80)
);
alter table public.reports enable row level security;
-- chiunque può inserire una segnalazione
create policy "insert reports" on public.reports for insert to anon with check (true);
-- chiunque può leggere solo quelle delle ultime 24 ore
create policy "read recent reports" on public.reports for select to anon using (created_at > now() - interval '24 hours');
grant insert (kind, lat, lon, note) on public.reports to anon;
grant select (kind, lat, lon, note, created_at) on public.reports to anon;
create index if not exists reports_time on public.reports (created_at desc);

-- 2) Iscrizioni agli avvisi push (una per telefono). Nessun dato personale: solo l'indirizzo tecnico della notifica.
create table if not exists public.push_subs (
  endpoint text primary key,
  sub jsonb not null,
  lat numeric(5,2) not null,
  lon numeric(5,2) not null,
  place text,
  alerts jsonb not null default '{}'::jsonb,
  sent jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
alter table public.push_subs enable row level security;
-- nessuno può leggere o scrivere le iscrizioni direttamente dall'app: si passa solo dalle due funzioni qui sotto
-- per iscriversi o aggiornare le proprie soglie
create or replace function public.subscribe(ep text, s jsonb, la numeric, lo numeric, pl text, al jsonb) returns void language sql security definer set search_path = public as $$
  insert into push_subs (endpoint, sub, lat, lon, place, alerts, updated_at) values (ep, s, round(la, 2), round(lo, 2), left(pl, 60), coalesce(al, '{}'::jsonb), now())
  on conflict (endpoint) do update set sub = excluded.sub, lat = excluded.lat, lon = excluded.lon, place = excluded.place, alerts = excluded.alerts, updated_at = now() $$;
grant execute on function public.subscribe(text, jsonb, numeric, numeric, text, jsonb) to anon;
-- per cancellarsi: funzione che elimina solo l'iscrizione con quell'indirizzo
create or replace function public.unsubscribe(ep text) returns void language sql security definer set search_path = public as $$ delete from push_subs where endpoint = ep $$;
revoke all on public.push_subs from anon, authenticated;
grant all on public.push_subs to service_role;
grant all on public.reports to service_role;
grant execute on function public.unsubscribe(text) to anon;
-- le funzioni sono eseguibili solo dall'app (anon) e dal controllo automatico
revoke execute on function public.subscribe(text, jsonb, numeric, numeric, text, jsonb) from public;
grant execute on function public.subscribe(text, jsonb, numeric, numeric, text, jsonb) to anon;

-- Aggiornamento (16/12/2026): nuovi tipi "foschia" e "gelicidio". Su un archivio già creato basta eseguire queste due righe.
-- alter table public.reports drop constraint if exists reports_kind_check;
-- alter table public.reports add constraint reports_kind_check check (kind in ('neve','pioggia','grandine','nebbia','foschia','gelicidio','ghiaccio','vento','mareggiata','sole','temporale'));

-- 4) Statistiche anonime d'uso: un contatore per giorno, sezione, profili, livello, lingua e paese.
--    Nessun identificativo, nessuna posizione, nessun indirizzo IP salvato. L'app non può leggere questa tabella.
create table if not exists public.usage_daily (
  day date not null default current_date,
  page text not null,
  prof text not null,
  lvl text not null,
  lang text not null,
  cc text not null,
  installed boolean not null default false,
  n integer not null default 0,
  primary key (day, page, prof, lvl, lang, cc, installed)
);
alter table public.usage_daily enable row level security;
create or replace function public.hit(pg text, prof text, lv text, lg text, cc text, inst boolean) returns void language sql security definer set search_path = public as $$
  insert into usage_daily (day, page, prof, lvl, lang, cc, installed, n)
  values (current_date, left(pg, 30), left(prof, 80), left(lv, 12), left(lg, 5), left(upper(cc), 2), coalesce(inst, false), 1)
  on conflict (day, page, prof, lvl, lang, cc, installed) do update set n = usage_daily.n + 1 $$;
grant execute on function public.hit(text, text, text, text, text, boolean) to anon;
