# Foreclime sul Google Play Store

Guida pratica per pubblicare la PWA come app Android (Trusted Web Activity, "TWA").
Una TWA è un piccolo guscio Android che apre https://foreclime.com a schermo intero, senza barra
degli indirizzi: l'app resta il sito, quindi ogni aggiornamento pubblicato su GitHub arriva subito
anche a chi l'ha installata dal Play Store, senza nuove versioni sullo Store.

## 1. Cosa è già pronto

| Elemento | Dove |
|---|---|
| Manifest (`id: "/"`, nome Foreclime, colori, scorciatoie) | `manifest.webmanifest` |
| Icone normali e maskable, icona 512×512 per lo Store | `icons/icon-*.png`, `icons/maskable-*.png` |
| Grafica in evidenza 1024×500 | `icons/feature-graphic.png` |
| Screenshot del telefono | `icons/screens/`, otto immagini rifatte il 24 dicembre 2026 (si rigenerano con il flusso «Immagini per gli store») |
| Informativa sulla privacy | https://foreclime.com/privacy.html |
| Service worker (funziona offline, richiesto dalle TWA) | `sw.js` |
| `.nojekyll` (GitHub Pages pubblica anche la cartella `.well-known`) | radice del repo |

Dati fissi da usare sempre uguali:

- **Package ID**: `com.foreclime.app` (non si può più cambiare dopo la prima pubblicazione)
- **Host**: `foreclime.com` · **Start URL**: `/`
- **Nome**: `Foreclime` · **Colore**: `#0b1b3a`

## 2. Costi e regole

- Account Play Console: **25 $ una tantum**, con verifica dell'identità.
- Account **personale** creato dopo il 13/11/2023: prima di pubblicare per tutti serve un
  **test chiuso con almeno 12 tester iscritti per 14 giorni di fila**. Conviene invitarne 15–20.
- Finché l'app è gratuita, senza pubblicità e senza abbonamenti, l'uso di Open-Meteo resta
  non commerciale. Prima di attivare qualsiasi pagamento serve il piano commerciale di Open-Meteo.

## 3. Creare il pacchetto Android con PWABuilder (dal browser, niente da installare)

1. Apri https://www.pwabuilder.com e inserisci `https://foreclime.com/app.html`: è una pagina leggera con lo stesso manifest
   (la pagina principale pesa oltre 2 MB e PWABuilder non trovava il manifest).
2. *Package for stores → Android → Generate package*, con le opzioni:
   Package ID `com.foreclime.app`, App name e Launcher name `Foreclime`, Host `foreclime.com`,
   Start URL `/`, Notification delegation e Location delegation attive, Signing key "Create new".
3. Scarica lo zip: contiene `.aab` (da caricare sullo Store), `.apk` (per provarlo),
   `assetlinks.json` e la chiave di firma (`signing.keystore` + `signing-key-info.txt`).
4. **Conserva la chiave e le password in due posti sicuri**: servono per ogni aggiornamento.

## 4. Verifica del dominio (assetlinks.json)

Il file va in `https://foreclime.com/.well-known/assetlinks.json`, cioè nella cartella
`.well-known/` di questo repository. Servono **due** impronte SHA-256:

1. quella della chiave di caricamento (è già nel file di PWABuilder);
2. quelle delle chiavi di firma di Google: Play Console → app → *Protetto con Play → Protezione del Play Store →
   Gestisci la firma dell'app*, pulsante «Copia tutte le fingerprint del certificato» (classica, post-quantistica e
   precedente: servono tutte e tre). Pubblicate il 29 dicembre 2026.

Le impronte non sono segrete: si possono incollare in chat per farle pubblicare.
Le password della chiave, invece, **non vanno mai condivise**.

## 5. Play Console

1. *Crea app*: nome "Foreclime", lingua italiano, app, gratuita.
2. *Scheda dello Store*: descrizione breve e completa, icona 512×512, grafica 1024×500, almeno 2 screenshot.
3. *Contenuti dell'app*: privacy (link sopra), nessun login, nessuna pubblicità, questionario
   sui contenuti, pubblico 18+ (o generale), *Sicurezza dei dati*:
   - posizione approssimativa: solo su richiesta, per mostrare il meteo, non condivisa;
   - statistiche d'uso anonime (sezioni aperte), disattivabili;
   - nessun dato personale venduto o condiviso.
4. *Test chiuso*: carica il `.aab`, aggiungi i tester (lista di indirizzi Gmail o un Google Group),
   invia in revisione e poi manda il link di iscrizione.
5. Dopo 14 giorni con almeno 12 tester: *Produzione → Richiedi l'accesso*.

## 6. Dopo la pubblicazione

- I contenuti si aggiornano da soli come oggi (push sul repo → sito → app).
- Un nuovo `.aab` serve solo se cambiano nome, icona, colori o dominio, oppure quando Google
  chiede di alzare il livello API (circa una volta l'anno).

## 7. Risposte date a Google (30 dicembre 2026) e quando cambiarle

- **Classificazione contenuti → Condivisione di contenuti degli utenti: No.** Le segnalazioni del tempo hanno solo un
  fenomeno da un elenco fisso, senza testo, foto o messaggi. **Se si aggiungono foto, commenti, note o chat tra utenti**:
  prima servono il pulsante per segnalare un contenuto, il modo di nasconderlo e bloccarne l'autore, e delle regole d'uso;
  poi si rifà il questionario, **prima** di pubblicare la novità, insieme a Sicurezza dei dati e informativa.
- **Annunci: No** e **Dettagli di accesso: No**: da cambiare se arrivano pubblicità, account o abbonamenti.
- **Salute**: solo «Attività fisica e fitness» (stima di passi e calorie nei percorsi).
- **Pubblico di destinazione**: 18 o più, senza il blocco per i minorenni.
