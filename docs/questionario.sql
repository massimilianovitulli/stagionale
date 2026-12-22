-- Foreclime: questionario per conoscere chi usa il meteo, interesse per le funzioni in arrivo e prenotazioni Fondatori.
-- Da eseguire una volta in Supabase → SQL Editor → New query → Run.
-- Nessun nome, nessuna posizione precisa, nessun indirizzo IP. L'email c'è solo se la persona la lascia e dà il consenso.

-- 5) Risposte al questionario (anonime). Solo inserimento dall'app e dalla pagina; nessuno può leggerle da fuori.
create table if not exists public.survey (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  version text not null check (char_length(version) <= 10),
  source text check (source is null or char_length(source) <= 30),
  answers jsonb not null check (pg_column_size(answers) <= 8000)
);
alter table public.survey enable row level security;
create policy "insert survey" on public.survey for insert to anon with check (true);
grant insert (version, source, answers) on public.survey to anon;

-- 6) Contatti volontari: interviste, prova in anteprima, avvisi per le funzioni in arrivo, prenotazione Fondatori.
--    L'email serve solo a ricontattare la persona per quello che ha chiesto; si cancella su richiesta.
create table if not exists public.contacts (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  kind text not null check (kind in ('intervista', 'anteprima', 'avvisami', 'fondatori')),
  feature text check (feature is null or char_length(feature) <= 40),
  email text check (email is null or (char_length(email) <= 120 and email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$')),
  consent boolean not null check (consent),
  lang text check (lang is null or char_length(lang) <= 5)
);
alter table public.contacts enable row level security;
create policy "insert contacts" on public.contacts for insert to anon with check (consent);
grant insert (kind, feature, email, consent, lang) on public.contacts to anon;

-- 7) Interesse anonimo per le funzioni in arrivo (un tocco su «avvisami» anche senza email).
create table if not exists public.interest (
  day date not null default current_date,
  feature text not null check (char_length(feature) <= 40),
  n integer not null default 0,
  primary key (day, feature)
);
alter table public.interest enable row level security;
create or replace function public.tap_interest(f text) returns void language sql security definer set search_path = public as $$
  insert into public.interest (day, feature, n) values (current_date, left(f, 40), 1)
  on conflict (day, feature) do update set n = public.interest.n + 1;
$$;
revoke all on function public.tap_interest(text) from public;
grant execute on function public.tap_interest(text) to anon;
