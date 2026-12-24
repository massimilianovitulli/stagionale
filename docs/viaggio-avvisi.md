# Avvisi per un viaggio ("🔔 Avvisami per questo viaggio")

**Stato: spento.** Il codice è nell'app e nel repository, ma nessuno lo vede e nulla parte da solo finché non si fanno i passi qui sotto.
Non servono chiavi nuove: si usano l'archivio Supabase e le chiavi delle notifiche già creati per gli avvisi ad app chiusa
(`docs/segnalazioni-e-avvisi.md`). Le chiavi segrete non vanno mai scritte in chat né nel codice.

## Cosa fa

Dopo aver scelto un percorso in "Meteo in viaggio" compare il pulsante **🔔 Avvisami per questo viaggio**. Chi accetta riceve, anche ad app chiusa, al massimo 4 messaggi:

1. la sera prima (tra le 18 e le 21): cosa c'è lungo la strada di domani;
2. circa un'ora prima della partenza: lo stesso, con un'ora di partenza migliore quando c'è;
3. in viaggio: solo se un pericolo (livello 2 dell'app) è previsto in un punto che si raggiunge tra 30 e 60 minuti.

Mai due volte lo stesso pericolo. Se le previsioni non si leggono lo dice una volta sola ("non riesce ad aggiornare") e poi tace.
Nessun messaggio chiede di toccare il telefono. Non viene mai nominata un'area di servizio: l'app non ha quei dati e non li inventa.

I pericoli sono calcolati con **le stesse regole dell'app**: `tools/trip_push.mjs` legge da `index.html` le righe tra
`// @trip-core:start` e `// @trip-core:end` (soglie `TV_ICE`, `TV_VEH`, `TV_SUN`, `TV_ADV`, funzioni `tvPlan`, `tvRisk`, `tvExpo`).
Chi cambia una soglia nell'app la cambia anche negli avvisi, senza copiare nulla. Quelle righe devono restare senza pagina e senza rete.

## Cosa si salva, e per quanto

- I punti del percorso: uno ogni 25 km circa, arrotondati a circa 1 km, con il nome del paese vicino; i secondi di guida dalla partenza a ogni punto.
- L'ora di partenza prevista, il mezzo, la lingua, il fuso orario, l'indirizzo tecnico delle notifiche del dispositivo.
- Nessun nome, nessun account, nessuna posizione in tempo reale. Sul telefono restano l'identificativo del viaggio e un codice casuale;
  nell'archivio c'è solo l'impronta (SHA-256) del codice: senza il codice nessuno può spostare o cancellare quel viaggio, e dall'app nessuno può leggere i viaggi.
- Solo se è attiva la correzione con la posizione: il ritardo in minuti rispetto agli orari previsti (un numero; mai la posizione). La cancellazione segue allora il nuovo arrivo previsto, sempre dentro il limite qui sotto.
- Cancellazione automatica: 2 ore dopo l'arrivo previsto, e comunque entro 24 ore dalla fine del giorno di partenza. "Elimina adesso" cancella subito.
- Un viaggio con avvisi per dispositivo nell'app (l'archivio ne accetta al massimo 3 per dispositivo).

## Limiti da dire sempre

- Gli orari di passaggio sono stimati dalla partenza prevista. Con un ritardo sono sbagliati: per questo c'è "Sono partito ora" e, per chi lo vuole, la correzione con la posizione (qui sotto), che però lavora solo con l'app aperta.
- I controlli partono ogni 10 minuti, e GitHub a volte li fa partire in ritardo (di solito 5–15 minuti, nelle ore di punta anche di più).
  Le finestre (45–75 minuti prima della partenza, 30–60 minuti prima del pericolo) reggono un ritardo di circa 20 minuti; oltre, un messaggio può saltare.
- Sono previsioni dei modelli, non condizioni reali della strada. Le allerte ufficiali non sono ancora dentro questi messaggi.
- Su iPhone le notifiche funzionano solo con l'app aggiunta alla schermata Home (iOS 16.4 o più recente).

## Correzione degli orari con la posizione (facoltativa)

Chi la attiva (una casella nel foglio del consenso, spenta in partenza, oppure il tasto "📍 Correggi gli orari con la posizione" nella riga del viaggio) dà due permessi distinti: il nostro e quello del browser per la posizione.

- **Quando legge la posizione.** Solo con l'app aperta e in vista: alla pressione di "Avvia il viaggio", dopo "Sono partito ora", quando l'app torna in vista durante il viaggio (da 30 minuti prima della partenza a un'ora dopo l'arrivo previsto) e, finché resta in vista, mentre il telefono si muove (al massimo una correzione ogni 5 minuti). Con l'app chiusa o in secondo piano non legge nulla.
- **Cosa fa.** Sul telefono confronta la posizione con il percorso salvato (una linea con un punto ogni 2 km, che resta nel telefono) e calcola di quanti minuti si è in ritardo o in anticipo rispetto agli orari previsti.
- **Cosa manda.** Un solo numero: i minuti, con la funzione `trip_shift(trip, token, minutes)`. Il valore è limitato tra -180 e +720 sia sul telefono sia nel database; mandarlo due volte uguale non cambia nulla. **La posizione non viene mai mandata né salvata.**
- **Quando non cambia nulla.** A più di 5 km dal percorso (lo dice: "Sei a circa N km dal percorso salvato: non ho corretto gli orari"); con una posizione nota solo entro 2 km o peggio; alla partenza prima dell'ora prevista; per variazioni sotto i 3 minuti.
- **Quando finisce.** Entro 1,5 km dall'arrivo si spegne da sola. Si può spegnere in ogni momento dallo stesso tasto.
- **Limite da dire.** Se l'app non viene riaperta durante il viaggio, gli orari restano quelli previsti (o quelli di "Sono partito ora"): un sito web non può leggere la posizione ad app chiusa.
- **Per chi ha già eseguito `docs/viaggi.sql`:** va eseguito di nuovo tutto il file (aggiunge la colonna `shift_min` e la funzione `trip_shift`; il resto resta com'è).

## Quanto costa (previsioni chieste al servizio meteo)

Ogni punto chiesto conta come una chiamata a Open-Meteo (10 variabili, 3 giorni). Il servizio gratuito ammette 10.000 chiamate al giorno
ed è per uso non commerciale: prima di far pagare la funzione va verificato il piano.

| Viaggio | Punti | Sera prima | Prima di partire | In viaggio | Totale |
|---|---|---|---|---|---|
| Matera – Bari, 65 km | 4 | 4 | 4 | 6 | 14 |
| Milano – Bolzano, 280 km | 12 | 12 | 12 | 8 | 32 |
| Matera – Milano, 800 km | 30 | 30 | 30 | circa 60–90 | circa 120–150 |

- In viaggio si chiedono solo i punti raggiunti tra 30 e 60 minuti, non tutto il percorso; fuori dai tre momenti non si chiede nulla.
- Nello stesso giro i punti uguali di viaggi diversi si chiedono una volta sola (stessa strada, stesso orario).
- 1.000 viaggi al mese con una media di 40 chiamate: 40.000 al mese, circa 1.300 al giorno, cioè il 13 % del limite gratuito.
  Anche se fossero tutti viaggi lunghi (150 chiamate): 150.000 al mese, 5.000 al giorno, la metà del limite.
- GitHub Actions: un giro dura circa un minuto; ogni 10 minuti sono circa 4.300 minuti al mese. Con il repository pubblico è gratuito;
  con un repository privato supera i 2.000 minuti gratuiti: in quel caso usare ogni 15 minuti (2.900) o spostare il controllo su Supabase.
- Supabase: una riga per viaggio, pochi kB, cancellata dopo l'arrivo: trascurabile.

## Per accenderlo: i passi, in ordine

1. **Archivio.** Supabase → il progetto di Foreclime → *SQL Editor → New query* → incollare tutto `docs/viaggi.sql` → *Run*.
   Non tocca le tabelle esistenti e si può rieseguire. (Facoltativo: *Database → Extensions → pg_cron → Enable*, poi eseguire l'ultima riga del file senza i due trattini: pulizia ogni 15 minuti anche a controllo fermo.)
2. **Chiavi.** GitHub → repository → *Settings → Secrets and variables → Actions*: devono già esserci `SUPABASE_SERVICE_KEY` e `VAPID_PRIVATE_KEY`
   (sono quelle degli avvisi ad app chiusa). Se mancano, crearle come spiegato in `docs/segnalazioni-e-avvisi.md`. Non incollarle altrove.
3. **Prova a vuoto.** GitHub → *Actions → Avvisi per i viaggi → Run workflow* (senza scrivere nulla). Deve finire in verde, con le prove superate (`ALL OK`) e la riga
   `[trip-push] spento (…tripPush non è true)`.
4. **Prova sul proprio telefono, prima di tutti.** Aprire una volta `https://foreclime.com/?tripPushTest=1` (su iPhone: dall'app sulla schermata Home).
   Solo su quel dispositivo compare il pulsante. Salvare un viaggio che parte tra un'ora e mezza circa, poi dopo 20–40 minuti:
   *Actions → Avvisi per i viaggi → Run workflow*, scrivendo `SI` nel campo "prova". Deve arrivare il messaggio "Tra circa un'ora parti per…".
   Provare anche "Elimina adesso" (in Supabase → *Table Editor → trip_subs* la riga deve sparire). Per togliere la prova dal telefono: `https://foreclime.com/?tripPushTest=0`.
5. **Accendere per tutti.** In `data/config.json` aggiungere `"tripPush": true`; in `.github/workflows/trip_push.yml` togliere il `#` dalle due righe `schedule`. Pubblicare.
6. **Controllare i primi giorni.** *Actions → Avvisi per i viaggi*: ogni giro scrive solo numeri (messaggi inviati, viaggi rimossi, punti meteo chiesti), mai testi o luoghi.

## Per spegnerlo

- Subito: rimettere il `#` alle righe `schedule` (o *Actions → Avvisi per i viaggi → Disable workflow*) e togliere `"tripPush": true` da `data/config.json`.
- Cancellare tutti i viaggi salvati: Supabase → SQL Editor → `delete from public.trip_subs;`

## File

- `index.html`: interfaccia (`tvPushRow`, `tvPushSheet`, `tvPushSave`, `tvPushDelete`, `tvPushStarted`) e regole condivise tra i due segni `@trip-core`.
- `docs/viaggi.sql`: tabella `trip_subs`, funzioni `trip_save`, `trip_started`, `trip_shift`, `trip_delete`, `trip_purge`.
- `tools/trip_push.mjs`: il controllo che invia; `tools/trip_push_test.mjs`: le prove con orologio finto e ricevitore finto (`node tools/trip_push_test.mjs`).
- `.github/workflows/trip_push.yml`: il controllo periodico, oggi solo a mano.
- `sw.js`: non cambia; mostra già le notifiche che arrivano.
