-- Foreclime: avvisi per un viaggio salvato ("🔔 Avvisami per questo viaggio").
-- NON ANCORA ATTIVO. Da eseguire una sola volta in Supabase → SQL Editor → New query → Run, quando si decide di accendere la funzione
-- (i passi, in ordine, sono in docs/viaggio-avvisi.md). Non tocca le tabelle esistenti.
--
-- Cosa si salva per ogni viaggio: i punti del percorso (uno ogni 25 km circa, arrotondati a circa 1 km, con il nome del paese vicino),
-- i secondi di guida dalla partenza a ogni punto, l'ora di partenza prevista, il mezzo, la lingua, il fuso orario e l'indirizzo tecnico
-- delle notifiche del dispositivo. Nessun nome, nessun account, nessuna posizione in tempo reale.
-- Chi ha creato il viaggio lo riconosce con un codice casuale che resta sul suo dispositivo: qui c'è solo l'impronta (SHA-256) del codice.

create table if not exists public.trip_subs (
  id uuid primary key default gen_random_uuid(),
  token_hash text not null check (token_hash ~ '^[0-9a-f]{64}$'),      -- impronta del codice segreto del dispositivo
  endpoint text not null,                                               -- indirizzo tecnico della notifica (serve a limitare i viaggi per dispositivo)
  sub jsonb not null,                                                   -- iscrizione Web Push del dispositivo
  pts jsonb not null,                                                   -- [[lat, lon, secondi dalla partenza, km, nome del paese], ...]
  dep timestamptz not null,                                             -- partenza prevista
  started timestamptz,                                                  -- "Sono partito ora": da quel momento valgono questi orari
  shift_min integer not null default 0 check (shift_min between -180 and 720),   -- ritardo (o anticipo) in minuti rispetto a quegli orari, mandato dal telefono: mai la posizione
  dur integer not null check (dur between 60 and 86400),                -- durata di guida prevista, in secondi
  veh text not null default 'auto' check (veh in ('auto','moto','camper','furgone')),
  lang text not null default 'it' check (lang in ('it','en','fr','es','de','pt','nl','pl')),
  tz text not null default 'Europe/Rome' check (char_length(tz) <= 40),
  sent jsonb not null default '{"n":0,"tags":[],"hz":[]}'::jsonb,       -- messaggi già inviati (al massimo 4)
  created_at timestamptz not null default now(),
  expires_at timestamptz not null                                       -- cancellazione automatica: calcolata qui sotto, mai dal dispositivo
);
alter table public.trip_subs add column if not exists shift_min integer not null default 0 check (shift_min between -180 and 720);   -- per le tabelle create prima di questa colonna
create index if not exists trip_subs_exp on public.trip_subs (expires_at);
create index if not exists trip_subs_ep on public.trip_subs (endpoint);

-- Nessuno può leggere, cambiare o cancellare le righe dall'app: la tabella è chiusa e si passa solo dalle funzioni qui sotto.
alter table public.trip_subs enable row level security;
revoke all on public.trip_subs from anon, authenticated;
grant all on public.trip_subs to service_role;                          -- solo il controllo automatico (chiave segreta) legge i viaggi

-- Quando un viaggio va cancellato: 2 ore dopo l'arrivo previsto, e in ogni caso non oltre 24 ore dopo la fine del giorno di partenza (nel fuso del viaggio).
create or replace function public.trip_expiry(d timestamptz, seconds integer, zone text) returns timestamptz language sql immutable as $$
  select least(d + make_interval(secs => seconds) + interval '2 hours',
               ((date_trunc('day', d at time zone zone) + interval '1 day') at time zone zone) + interval '24 hours') $$;

-- Salva un viaggio. Restituisce l'identificativo. Limiti: al massimo 80 punti, partenza tra 1 ora fa e 11 giorni, 3 viaggi per dispositivo.
create or replace function public.trip_save(h text, ep text, s jsonb, p jsonb, d timestamptz, seconds integer, v text, l text, zone text)
returns uuid language plpgsql security definer set search_path = public as $$
declare new_id uuid; z text := zone;
begin
  if h !~ '^[0-9a-f]{64}$' then raise exception 'bad token'; end if;
  if jsonb_typeof(p) <> 'array' or jsonb_array_length(p) < 2 or jsonb_array_length(p) > 80 or pg_column_size(p) > 20000 then raise exception 'bad points'; end if;
  if jsonb_typeof(s) <> 'object' or s->>'endpoint' is distinct from ep or char_length(ep) > 600 or ep !~ '^https://' then raise exception 'bad subscription'; end if;
  if d < now() - interval '1 hour' or d > now() + interval '11 days' then raise exception 'bad departure'; end if;
  if seconds < 60 or seconds > 86400 then raise exception 'bad duration'; end if;
  begin perform now() at time zone z; exception when others then z := 'Europe/Rome'; end;
  delete from trip_subs where expires_at < now();
  if (select count(*) from trip_subs where endpoint = ep) >= 3 then raise exception 'too many trips'; end if;
  insert into trip_subs (token_hash, endpoint, sub, pts, dep, dur, veh, lang, tz, expires_at)
    values (h, ep, s, p, d, seconds,
            case when v in ('auto','moto','camper','furgone') then v else 'auto' end,
            case when l in ('it','en','fr','es','de','pt','nl','pl') then l else 'it' end,
            z, trip_expiry(d, seconds, z))
    returning id into new_id;
  return new_id;
end $$;

-- "Sono partito ora": sposta gli orari di passaggio a partire da adesso. Serve il codice segreto del dispositivo.
create or replace function public.trip_started(trip uuid, token text) returns boolean language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  update trip_subs set started = now(), shift_min = 0, expires_at = least(expires_at + interval '6 hours', trip_expiry(now(), dur, tz))
    where id = trip and token_hash = encode(sha256(convert_to(token, 'UTF8')), 'hex');
  get diagnostics n = row_count; return n > 0;
end $$;

-- Correzione degli orari con la posizione, fatta SUL TELEFONO: qui arriva solo il ritardo in minuti rispetto agli orari previsti (negativo = in anticipo).
-- Il valore è limitato tra -180 e +720 minuti; chiamarla due volte con lo stesso valore lascia tutto com'è. La scadenza segue il ritardo
-- (2 ore dopo il nuovo arrivo previsto) ma resta dentro il limite promesso: mai oltre 24 ore dopo la fine del giorno di partenza. Serve il codice segreto del dispositivo.
create or replace function public.trip_shift(trip uuid, token text, minutes integer) returns integer language plpgsql security definer set search_path = public as $$
declare m integer := greatest(-180, least(720, coalesce(minutes, 0))); n integer;
begin
  update trip_subs set shift_min = m,
         expires_at = greatest(now() + interval '10 minutes', least(trip_expiry(coalesce(started, dep) + make_interval(mins => m), dur, tz), trip_expiry(coalesce(started, dep), 86400, tz)))
    where id = trip and token_hash = encode(sha256(convert_to(token, 'UTF8')), 'hex') and expires_at > now();
  get diagnostics n = row_count; if n = 0 then return null; end if; return m;
end $$;

-- "Elimina adesso": cancella il viaggio. Serve il codice segreto del dispositivo; senza, non si cancella nulla.
create or replace function public.trip_delete(trip uuid, token text) returns boolean language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  delete from trip_subs where id = trip and token_hash = encode(sha256(convert_to(token, 'UTF8')), 'hex');
  get diagnostics n = row_count; return n > 0;
end $$;

-- Pulizia: toglie i viaggi scaduti. La chiama il controllo automatico a ogni giro; in più, se si vuole, ogni 15 minuti dal database (vedi sotto).
create or replace function public.trip_purge() returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin delete from trip_subs where expires_at < now(); get diagnostics n = row_count; return n; end $$;

revoke execute on function public.trip_save(text, text, jsonb, jsonb, timestamptz, integer, text, text, text) from public;
revoke execute on function public.trip_started(uuid, text) from public;
revoke execute on function public.trip_shift(uuid, text, integer) from public;
revoke execute on function public.trip_delete(uuid, text) from public;
revoke execute on function public.trip_purge() from public;
grant execute on function public.trip_save(text, text, jsonb, jsonb, timestamptz, integer, text, text, text) to anon;
grant execute on function public.trip_started(uuid, text) to anon;
grant execute on function public.trip_shift(uuid, text, integer) to anon;
grant execute on function public.trip_delete(uuid, text) to anon;
grant execute on function public.trip_purge() to service_role;

-- Facoltativo ma consigliato: pulizia ogni 15 minuti anche se il controllo automatico è fermo.
-- Richiede l'estensione pg_cron (Supabase → Database → Extensions → pg_cron → Enable). Poi togliere i due trattini e rieseguire solo questa riga:
-- select cron.schedule('trip_purge', '*/15 * * * *', $$select public.trip_purge()$$);
