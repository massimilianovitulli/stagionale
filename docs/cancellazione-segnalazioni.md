# Cancellare le segnalazioni del tempo dopo 24 ore

**Com'è oggi.** Una segnalazione (tabella `public.reports`: tipo, posizione a circa 2 km, nota facoltativa, ora) si vede nell'app per 6 ore
e la regola del database la lascia leggere a chiunque per 24 ore (`docs/supabase.sql`, policy "read recent reports"). Dopo 24 ore nessuno la può
più leggere dall'app, ma **la riga resta nel database**: non c'è nessuna cancellazione. Qui sotto due modi per cancellarla davvero; ne basta uno.
Niente di quanto segue è stato eseguito: sono istruzioni da applicare a mano.

## A. Nel database, con pg_cron (consigliato)

Supabase → SQL Editor → New query → incollare ed eseguire **una volta**:

```sql
-- 1) attiva il pianificatore (su Supabase è un'estensione già disponibile; se è già attiva non succede nulla)
create extension if not exists pg_cron with schema pg_catalog;

-- 2) ogni ora, al minuto 17, cancella le segnalazioni più vecchie di 24 ore
select cron.schedule(
  'foreclime-cancella-segnalazioni',
  '17 * * * *',
  $$ delete from public.reports where created_at < now() - interval '24 hours' $$
);
```

Controlli, sempre nell'SQL Editor:

```sql
-- il compito c'è ed è attivo?
select jobid, jobname, schedule, active from cron.job where jobname = 'foreclime-cancella-segnalazioni';
-- le ultime esecuzioni (dopo la prima ora): status deve essere 'succeeded'
select start_time, status, return_message from cron.job_run_details
 where jobid = (select jobid from cron.job where jobname = 'foreclime-cancella-segnalazioni') order by start_time desc limit 5;
-- non deve restare nulla di più vecchio di 25 ore
select count(*) from public.reports where created_at < now() - interval '25 hours';
```

Per toglierlo: `select cron.unschedule('foreclime-cancella-segnalazioni');`

Note: l'ora di pg_cron è UTC; la cancellazione arriva al più un'ora dopo le 24 ore (quindi una riga vive al massimo 25 ore). Se il piano di
Supabase mette in pausa il progetto per inattività, anche il pianificatore si ferma finché il progetto non riparte.

## B. In alternativa, dentro un nostro compito che gira già

`tools/push.py` gira ogni 3 ore (`.github/workflows/push.yml`) con la chiave di servizio (`SUPABASE_SERVICE_KEY`), che può cancellare
(`grant all on public.reports to service_role` è già in `docs/supabase.sql`). Basta aggiungere in fondo allo script, dopo l'invio degli avvisi:

```python
# le segnalazioni più vecchie di 24 ore vengono cancellate (l'app le mostra per 6 ore, il database le lascia leggere per 24)
import datetime as dt, urllib.parse, urllib.request
cut = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=24)).strftime('%Y-%m-%dT%H:%M:%SZ')
req = urllib.request.Request(f"{URL}/rest/v1/reports?created_at=lt.{urllib.parse.quote(cut)}", method='DELETE',
                             headers={'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Prefer': 'return=minimal'})
try:
    with urllib.request.urlopen(req, timeout=30) as r: print('[push] segnalazioni vecchie cancellate, risposta', r.status)
except Exception as e: print('[push] cancellazione delle segnalazioni non riuscita:', repr(e)[:160])
```

(`URL` e `KEY` sono le variabili che lo script ha già.) Con questo modo una riga vive al massimo 27 ore (24 più l'intervallo di 3 ore), e se il
compito salta un giro la cancellazione slitta al successivo.

## Che cosa scrivere poi nell'informativa
Con A o B attivo si può dire: «l'app mostra la segnalazione per 6 ore; dopo 24 ore viene cancellata» (oggi `privacy.html` dice, correttamente,
solo che dopo 24 ore non è più leggibile). Per il modulo di Google: dato raccolto «posizione approssimativa», non collegato all'identità,
conservato al massimo 25 ore (A) o 27 ore (B).

## Altre tabelle, per completezza (non toccate da queste istruzioni)
- `push_subs`: una riga per telefono con gli avvisi attivi; si cancella quando l'utente li disattiva.
- viaggi con notifiche (`docs/viaggi.sql`), contatti, questionario, statistiche: hanno regole proprie; non sono segnalazioni.
