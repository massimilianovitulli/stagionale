-- Foreclime: avvisi del tempo durante una camminata o un giro in bici, anche con lo schermo spento. IN PROVA.
-- Da eseguire una sola volta: Supabase → SQL Editor → New query → incolla tutto → Run. Si può rieseguire. Non tocca le tabelle esistenti.
--
-- Cosa si salva per ogni uscita in corso: l'ultima zona inviata dal telefono (arrotondata a circa 1 km), la velocità media, la lingua, il fuso orario,
-- l'indirizzo tecnico delle notifiche e, solo se è stato scelto un percorso, i suoi punti arrotondati a circa 1 km. Resta una sola posizione: ogni nuova cancella la precedente.
-- Nessun nome, nessun account. Si cancella con «Fine» o da sola 3 ore dopo l'ultima posizione, e comunque dopo 12 ore.

create table if not exists public.walk_subs (
  id uuid primary key default gen_random_uuid(),
  token_hash text not null check (token_hash ~ '^[0-9a-f]{64}$'),
  endpoint text not null,
  sub jsonb not null,
  lat numeric(5,2) not null, lon numeric(6,2) not null,
  pos_at timestamptz not null default now(),
  kmh numeric(4,1) not null default 4,
  mode text not null default 'piedi' check (mode in ('piedi','bici')),
  pts jsonb,                                                            -- [[lat, lon, secondi dalla partenza], ...] oppure niente
  lang text not null default 'it', tz text not null default 'Europe/Rome' check (char_length(tz) <= 40),
  sent jsonb not null default '{"n":0,"k":{}}'::jsonb,                 -- avvisi già dati, con l'ora
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '3 hours'
);
create index if not exists walk_subs_exp on public.walk_subs (expires_at);
alter table public.walk_subs enable row level security;
revoke all on public.walk_subs from anon, authenticated;
grant all on public.walk_subs to service_role;

create or replace function public.walk_start(h text, ep text, s jsonb, la numeric, lo numeric, v numeric, m text, p jsonb, l text, zone text)
returns uuid language plpgsql security definer set search_path = public as $$
declare new_id uuid; z text := zone;
begin
  if h !~ '^[0-9a-f]{64}$' then raise exception 'bad token'; end if;
  if jsonb_typeof(s) <> 'object' or s->>'endpoint' is distinct from ep or char_length(ep) > 600 or ep !~ '^https://' or pg_column_size(s) > 4000 then raise exception 'bad subscription'; end if;
  if la is null or lo is null or abs(la) > 90 or abs(lo) > 180 then raise exception 'bad position'; end if;
  if p is not null and (jsonb_typeof(p) <> 'array' or jsonb_array_length(p) > 120 or pg_column_size(p) > 12000) then raise exception 'bad points'; end if;
  begin perform now() at time zone z; exception when others then z := 'Europe/Rome'; end;
  delete from walk_subs where expires_at < now() or endpoint = ep;      -- una sola uscita per telefono
  if (select count(*) from walk_subs) >= 300 then raise exception 'full'; end if;
  insert into walk_subs (token_hash, endpoint, sub, lat, lon, kmh, mode, pts, lang, tz)
    values (h, ep, s, round(la, 2), round(lo, 2), greatest(0, least(60, coalesce(v, 4))), case when m = 'bici' then 'bici' else 'piedi' end, p, left(coalesce(l, 'it'), 2), z) returning id into new_id;
  return new_id;
end $$;

-- nuova posizione dal telefono; told = avvisi che il telefono ha già dato da solo, così non arrivano due volte
create or replace function public.walk_move(walk uuid, token text, la numeric, lo numeric, v numeric, told text[]) returns boolean language plpgsql security definer set search_path = public as $$
declare n integer; k text; j jsonb := '{}'::jsonb;
begin
  if la is null or lo is null or abs(la) > 90 or abs(lo) > 180 then return false; end if;
  foreach k in array coalesce(told[1:8], '{}') loop if k in ('temporale','pioggia','neve','vento','freddo','nebbia','fine') then j := j || jsonb_build_object(k, extract(epoch from now())::bigint); end if; end loop;
  update walk_subs set lat = round(la, 2), lon = round(lo, 2), pos_at = now(), kmh = greatest(0, least(60, coalesce(v, kmh))),
         sent = jsonb_set(sent, '{k}', coalesce(sent->'k', '{}'::jsonb) || j), expires_at = least(now() + interval '3 hours', created_at + interval '12 hours')
    where id = walk and token_hash = encode(sha256(convert_to(token, 'UTF8')), 'hex') and expires_at > now();
  get diagnostics n = row_count; return n > 0;
end $$;

create or replace function public.walk_stop(walk uuid, token text) returns boolean language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  delete from walk_subs where id = walk and token_hash = encode(sha256(convert_to(token, 'UTF8')), 'hex');
  get diagnostics n = row_count; return n > 0;
end $$;

revoke execute on function public.walk_start(text, text, jsonb, numeric, numeric, numeric, text, jsonb, text, text) from public;
revoke execute on function public.walk_move(uuid, text, numeric, numeric, numeric, text[]) from public;
revoke execute on function public.walk_stop(uuid, text) from public;
grant execute on function public.walk_start(text, text, jsonb, numeric, numeric, numeric, text, jsonb, text, text) to anon;
grant execute on function public.walk_move(uuid, text, numeric, numeric, numeric, text[]) to anon;
grant execute on function public.walk_stop(uuid, text) to anon;
