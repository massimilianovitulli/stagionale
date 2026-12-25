# Dati che escono dal telefono

Ogni servizio che l'app contatta direttamente dal telefono, quando lo fa e che cosa riceve. Verificato sul codice di `index.html`,
`widget.html`, `questionario.html` e `sw.js` il 24 dicembre 2026. Ogni servizio contattato vede, come per qualunque sito, l'indirizzo IP
del dispositivo e i dati tecnici della richiesta (tipo di browser, lingua). L'app non usa cookie, non ha pubblicità e non carica
script, font o fogli di stile da altri siti: sono tutti serviti da foreclime.com (cartella `vendor/`).

Precisione dei luoghi (regola unica, in `netPriv()` di `index.html`): meteo, aria e mare 2 decimali (circa 1 km); meteo dei punti lungo una strada 3 decimali (circa 100 m), perché la temperatura viene corretta con la quota di quel punto; nome di un punto
toccato o della posizione 3 decimali (circa 100 m); sentieri e rifugi vicini 3 decimali; l'altitudine dei punti di una strada o di un sentiero 4 decimali (circa 10 m), perché a 1 km di distanza la quota è un'altra; solo il calcolo del percorso 5 decimali (circa 1 m).

| Servizio (host) | Quando | Che cosa riceve |
|---|---|---|
| **Foreclime / GitHub Pages** (`foreclime.com`) | sempre | la richiesta delle pagine e dei file dell'app; nessun dato dell'utente |
| **GitHub** (`raw.githubusercontent.com`) | aprendo mappe, radar, osservazioni, allerte | il nome del file chiesto (mappa, ora, zona); nessun luogo dell'utente, nessun dato personale |
| **Open-Meteo** (`api.`, `air-quality-api.`, `marine-api.`, `archive-api.open-meteo.com`) | previsioni di una città, aria, mare, bollette, percorso e viaggio, widget | coordinate dei luoghi scelti o della posizione, arrotondate a circa 1 km (2 decimali), e l'elenco delle grandezze chieste |
| **MET Norway** (`api.met.no`) | solo in «Meteo in viaggio», quando Open-Meteo non risponde | fino a 26 punti della strada, arrotondati a circa 1 km (2 decimali), e la loro altezza |
| **Photon di Komoot** (`photon.komoot.io`) | solo in «Meteo in viaggio»: mentre si scrive un indirizzo; quando si tocca un punto sulla mappa o si usa la posizione come partenza | il testo scritto e, per ordinare i risultati, la città scelta a circa 1 km; per dare un nome a un punto, le sue coordinate a circa 100 m (3 decimali) |
| **Nominatim di OpenStreetMap** (`nominatim.openstreetmap.org`) | solo in «Meteo in viaggio», se Photon non trova l'indirizzo | il testo scritto e la lingua |
| **OSRM** (`router.project-osrm.org`) | calcolando un percorso in «Meteo in viaggio» | partenza, arrivo e tappe con 5 decimali (circa 1 m): servono per partire dalla via giusta |
| **OpenFreeMap** (`tiles.openfreemap.org`) | aprendo la mappa di «Meteo in viaggio» | i riquadri di mappa della zona guardata (stile, caratteri, simboli); nessun percorso |
| **EOX** (`tiles.maps.eox.at`) | solo scegliendo la vista da satellite in «Meteo in viaggio» | i riquadri della zona guardata |
| **Overpass** (`overpass.private.coffee`, `overpass-api.de`) | cercando sentieri o rifugi vicino a un luogo (Montagna, Meteo del percorso) | le coordinate del luogo a circa 100 m (3 decimali) e il raggio di ricerca |
| **Wikimedia Commons** (`commons.wikimedia.org`) | quando l'app mostra la foto di un luogo (pagina della città) | il nome del file della foto, per mostrarne autore e licenza |
| **Supabase** (progetto di Foreclime, `*.supabase.co`) | vedi sotto | vedi sotto |
| **Servizio push del browser** (Google, Apple o Mozilla, secondo il browser) | solo attivando le notifiche | l'iscrizione alle notifiche, gestita dal browser; il contenuto delle notifiche passa cifrato |
| **Google Maps, Apple Mappe, Waze** | solo toccando «Apri in…» | si apre l'altra app o il sito con partenza, arrivo e tappe nel collegamento; prima del tocco non ricevono nulla |

## Supabase: che cosa salviamo

| Cosa | Quando | Dati |
|---|---|---|
| Statistiche anonime (`rpc/hit`) | all'apertura di una sezione, se non disattivate nelle Impostazioni | nome della sezione, profili scelti, livello, lingua, paese scelto, se l'app è installata. Nessun luogo, nessun identificativo |
| Tocco su una funzione «in arrivo» (`rpc/tap_interest`) | al tocco | il nome della funzione |
| Contatti (`contacts`) | solo lasciando l'email | email, tipo di richiesta, funzione, consenso, lingua |
| Questionario (`questionario.html`) | inviando il questionario | le risposte; l'email solo se lasciata |
| Segnalazioni del tempo (`reports`) | inviando una segnalazione | tipo di fenomeno, posizione arrotondata a 0,02° (circa 2 km), nota facoltativa di 80 caratteri; l'app mostra a tutti quelle delle ultime 6 ore; la regola del database le lascia leggere per 24 ore, poi a nessuno (`docs/supabase.sql`). Non c'è una cancellazione automatica: restano nel database |
| Avvisi ad app chiusa (`rpc/subscribe`) | attivandoli | indirizzo tecnico delle notifiche e chiavi del browser, luogo scelto arrotondato a 0,02° (circa 2 km) con il suo nome, tipi di avviso |
| Avvisi per un viaggio (`rpc/trip_save`), solo se la funzione è accesa (`tripPush` in `data/config.json`) | salvando un viaggio con notifiche | indirizzo tecnico e chiavi, un punto del percorso ogni 25 km circa a 2 decimali con orario e nome del paese, ora di partenza, durata, mezzo, lingua, fuso orario. Niente nome, niente posizione in tempo reale; si cancella dall'app |

## Che cosa NON esce
- Città preferite, impostazioni, profili, cronologia dei viaggi: restano nella memoria del browser.
- La posizione GPS precisa: l'app la arrotonda prima di ogni richiesta, tranne che per il calcolo del percorso (OSRM) e per l'altitudine dei punti del percorso (Open-Meteo, circa 10 m).
- Google Fonts, jsDelivr e altri CDN: non più contattati (font Inter, bandiere e MapLibre sono in `vendor/`).
- GoatCounter: il codice c'è ma è spento (`goatcounter` vuoto in `data/config.json`).
- `maps.mail.ru`: tolto dall'elenco dei server Overpass.

## Come verificarlo
Aprire l'app con gli strumenti di rete del browser, oppure con una prova automatica che apre tutte le pagine ed
elenca gli host contattati (usata per questa tabella: nessun host fuori da quelli elencati).
