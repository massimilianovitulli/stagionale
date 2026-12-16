-- Season Weatherz: archivio gratuito per segnalazioni dal territorio e avvisi ad app chiusa.
-- Da eseguire una volta in Supabase → SQL Editor → New query → Run.

-- 1) Segnalazioni anonime (posizione arrotondata a circa 2 km)
create table if not exists public.reports (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  kind text not null check (kind in ('neve','pioggia','grandine','nebbia','ghiaccio','vento','mareggiata','sole','temporale')),
  lat numeric(5,2) not null check (lat between 35 and 48),
  lon numeric(5,2) not null check (lon between 6 and 19),
  note text check (note is null or char_length(note) <= 80)
);
alter table public.reports enable row level security;
-- chiunque può inserire una segnalazione
create policy "insert reports" on public.reports for insert to anon with check (true);
-- chiunque può leggere solo quelle delle ultime 24 ore
create policy "read recent reports" on public.reports for select to anon using (created_at > now() - interval '24 hours');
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
-- il telefono può iscriversi o aggiornare la propria iscrizione, ma nessuno può leggere le iscrizioni dall'app
create policy "insert subs" on public.push_subs for insert to anon with check (true);
create policy "update subs" on public.push_subs for update to anon using (true) with check (true);
-- per cancellarsi: funzione che elimina solo l'iscrizione con quell'indirizzo
create or replace function public.unsubscribe(ep text) returns void language sql security definer set search_path = public as $$ delete from push_subs where endpoint = ep $$;
grant execute on function public.unsubscribe(text) to anon;
