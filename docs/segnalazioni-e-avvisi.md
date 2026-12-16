# Segnalazioni dal territorio e avvisi ad app chiusa

Le due funzioni sono già nel codice dell'app ma restano spente finché non esiste un piccolo archivio online.
Si usa **Supabase** (piano gratuito: 500 MB di database, più che sufficiente) e le notifiche **Web Push** (gratuite).
Tempo richiesto: circa 20 minuti, una volta sola.

## 1. Crea l'archivio (Supabase)

1. Vai su https://supabase.com e registrati (anche con l'account GitHub). Piano **Free**.
2. **New project** → nome `season-weatherz`, una password per il database (conservala), regione **Central EU (Frankfurt)**.
3. Quando il progetto è pronto: menu **SQL Editor → New query**, incolla tutto il file `docs/supabase.sql` e premi **Run**.
4. Menu **Project Settings → API**: copia
   - **Project URL** (es. `https://abcd1234.supabase.co`) → è pubblico;
   - la chiave **anon public** → è pubblica, pensata per stare nelle app;
   - la chiave **service_role** → è **segreta**: non incollarla mai in chat né nel codice.

## 2. Crea le chiavi delle notifiche (VAPID)

1. Vai su https://vapidkeys.com e premi **Generate**.
2. La **Public Key** è pubblica; la **Private Key** è **segreta**.

## 3. Inserisci le chiavi

- Nel file `data/config.json` (o mandale a Claude in chat, sono pubbliche) aggiungi:
  ```json
  "supaUrl": "https://abcd1234.supabase.co",
  "supaAnon": "la chiave anon public",
  "vapidPublic": "la Public Key VAPID"
  ```
- Su GitHub, nel repository `stagionale`: **Settings → Secrets and variables → Actions → New repository secret**, crea:
  - `SUPABASE_SERVICE_KEY` = la chiave service_role
  - `VAPID_PRIVATE_KEY` = la Private Key VAPID

Da quel momento:
- in Home compare il pulsante **📍 Segnala** e la mappa delle segnalazioni delle ultime ore;
- in Impostazioni → Avvisi su misura compare **"Ricevi gli avvisi anche ad app chiusa"**;
- ogni 3 ore il workflow `Avvisi push` controlla le previsioni dei luoghi iscritti e invia le notifiche.

## Privacy

- Le segnalazioni sono anonime e la posizione è arrotondata a circa 2 km; restano visibili 24 ore.
- Per gli avvisi si salva solo l'indirizzo tecnico della notifica, il punto (arrotondato) e le soglie scelte.
  Disattivando l'opzione l'iscrizione viene cancellata.
