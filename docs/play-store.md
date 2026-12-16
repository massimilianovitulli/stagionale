# Season Weatherz sul Google Play Store

Guida pratica per pubblicare la PWA come app Android (Trusted Web Activity, "TWA").
Una TWA è un piccolo guscio Android che apre il sito a schermo intero, senza barra
degli indirizzi: l'app resta il sito, quindi ogni aggiornamento pubblicato su GitHub
arriva subito anche a chi l'ha installata dal Play Store, senza nuove versioni sullo Store.

Nulla è stato pubblicato e nessun account è stato creato: questo file elenca solo i passi.

---

## 1. Cosa è già pronto nel repository

| Elemento | Dove | Note |
|---|---|---|
| Manifest completo | `manifest.webmanifest` | `id`, nome, descrizione in italiano, `start_url`, `scope`, `display: standalone`, `orientation: portrait`, colori, `categories: ["weather"]`, scorciatoie (Città, Mappe, Indici) |
| Icone normali | `icons/icon-192.png`, `icons/icon-512.png` | `purpose: any` |
| Icone "maskable" | `icons/maskable-192.png`, `icons/maskable-512.png` | sfondo pieno (lo stesso sfumato blu-rosso), simbolo entro il 60% centrale: Android può ritagliarle a cerchio, goccia o quadrato senza tagliare il disegno |
| Screenshot verticali 1080×1920 | `icons/screens/1-home.png`, `2-citta.png`, `3-mappe.png`, `4-indici.png` | usati dal manifest e riutilizzabili nella scheda del Play Store |
| Service worker | `sw.js` | funziona offline: è un requisito delle TWA |

**Nota sull'`id` del manifest.** È fissato a `/stagionale/index.html`, cioè lo stesso valore
che Chrome usava già in automatico. Così chi ha già installato la PWA non si ritrova con
un'app "diversa". Non va più cambiato.

---

## 2. Cosa serve

1. **Un account Google Play Console**: costa **25 $ una tantum** (non è un abbonamento).
   Si apre su <https://play.google.com/console/signup>. Serve la verifica dell'identità
   (documento) e un numero di telefono; per un account personale l'indirizzo e il nome
   compaiono nella scheda pubblica dello sviluppatore.
2. **Il test chiuso obbligatorio** (solo account *personali* creati dopo il 13 novembre 2023):
   prima di poter pubblicare per tutti bisogna fare un **test chiuso con almeno 12 tester
   che restano iscritti per 14 giorni di fila**. I tester devono iscriversi dal link del
   test e installare l'app dal Play Store (non da un file APK mandato a mano). Conviene
   invitarne 15–20, perché se il numero scende sotto 12 il conteggio dei 14 giorni si ferma.
   Alla fine si chiede l'accesso alla produzione rispondendo ad alcune domande sul test.
   Gli account "organizzazione" (con partita IVA e numero D-U-N-S) sono esentati.
3. **Un'informativa sulla privacy** raggiungibile da un link (obbligatoria): può essere una
   semplice pagina nel repo, per esempio `privacy.html`, che spiega cosa si salva solo sul
   telefono (preferiti, impostazioni), l'uso facoltativo della posizione, il contatore
   visite e i servizi esterni (Open-Meteo per le previsioni).
4. **Una grafica in evidenza 1024×500** (feature graphic) per la scheda dello Store: va ancora fatta.
5. Sul computer, solo per Bubblewrap: **Node.js** (18 o successivo) e **Java JDK 17**.
   Bubblewrap scarica da solo l'Android SDK la prima volta. Con PWABuilder non serve installare nulla.

---

## 3. Il limite di GitHub Pages: dove va `assetlinks.json`

Per togliere la barra degli indirizzi, Android deve verificare che sito e app sono dello
stesso proprietario. Lo fa scaricando il file **Digital Asset Links**:

```
https://<dominio>/.well-known/assetlinks.json
```

Il file deve stare **alla radice del dominio**, non in una sottocartella.
Il sito oggi è servito come *project site* di GitHub Pages:

```
https://massimilianovitulli.github.io/stagionale/
```

quindi un file messo in questo repository finirebbe in
`https://massimilianovitulli.github.io/stagionale/.well-known/assetlinks.json`,
che **Android ignora**. La radice `https://massimilianovitulli.github.io/` è servita da un
altro repository, quello che si chiama esattamente `massimilianovitulli.github.io`.

Per questo il file **non** è stato creato in `.well-known/` in questo repo: l'impronta
SHA-256 della chiave di firma si avrà solo dopo aver creato il pacchetto Android.

### Le alternative

**A. Repository `massimilianovitulli.github.io` (gratis, consigliata).**
1. Su GitHub crea un nuovo repository pubblico chiamato esattamente `massimilianovitulli.github.io`.
2. Mettici dentro:
   - un file vuoto `.nojekyll` (senza, GitHub Pages può scartare le cartelle che iniziano con il punto);
   - il file `.well-known/assetlinks.json` (modello qui sotto);
   - facoltativo: un `index.html` che rimanda a `/stagionale/`.
3. In *Settings → Pages* attiva la pubblicazione dal branch `main`.
4. Controlla che `https://massimilianovitulli.github.io/.well-known/assetlinks.json` si apra nel browser.

L'app continua a funzionare a `/stagionale/` come oggi: un sito utente e i siti di progetto
convivono, purché il nuovo repo non abbia una cartella `stagionale`.

**B. Un dominio proprio** (per esempio `seasonweatherz.it`, circa 10–15 € l'anno).
Si collega a GitHub Pages con un file `CNAME`; l'app sta alla radice del dominio e
`assetlinks.json` si mette in `.well-known/` in questo stesso repo. Attenzione: cambiando
dominio, chi usa già l'app perde preferiti e impostazioni (sono salvati per dominio) e la PWA
installata va reinstallata. Se si sceglie questa strada, meglio farlo **prima** della
pubblicazione sullo Store e cambiare `id`, `start_url` e `scope` del manifest una volta sola.

**C. Nessuna verifica.** L'app funziona lo stesso, ma Android la apre come una scheda del
browser con la barra dell'indirizzo in alto. È brutta da vedere e Google può segnalarla
come esperienza di bassa qualità: va bene solo per provare.

### Modello di `assetlinks.json`

Il JSON non ammette commenti: le spiegazioni sono sotto il blocco.

```json
[
  {
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {
      "namespace": "android_app",
      "package_name": "io.github.massimilianovitulli.seasonweatherz",
      "sha256_cert_fingerprints": [
        "AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99",
        "11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00"
      ]
    }
  }
]
```

- `package_name`: l'identificativo dell'app scelto in Bubblewrap o PWABuilder.
  **Non si può più cambiare dopo la prima pubblicazione.** Proposta: `io.github.massimilianovitulli.seasonweatherz`.
- `sha256_cert_fingerprints`: le impronte SHA-256 dei certificati di firma, in maiuscolo con i due punti.
  Con la **firma delle app di Google Play** (attiva per default) servono **due** impronte:
  1. quella della **chiave di firma dell'app** di Google: Play Console → la tua app →
     *Test e rilascio → Configurazione → Integrità dell'app → Firma dell'app*;
  2. quella della tua **chiave di caricamento** (la keystore creata da Bubblewrap/PWABuilder):
     `bubblewrap fingerprint list`, oppure `keytool -list -v -keystore android.keystore`.
  Nella stessa pagina di Play Console c'è anche un riquadro "Digital Asset Links JSON"
  già pronto da copiare.
- Dopo aver pubblicato il file, verificalo con
  `https://digitalassetlinks.googleapis.com/v1/statements:list?source.web.site=https://massimilianovitulli.github.io&relation=delegate_permission/common.handle_all_urls`.

---

## 4. Creare il pacchetto Android

### Strada 1: PWABuilder (la più semplice, dal browser)

1. Apri <https://www.pwabuilder.com> e inserisci `https://massimilianovitulli.github.io/stagionale/`.
2. Controlla il punteggio del manifest (dovrebbe essere tutto verde) e scegli *Package for stores → Android*.
3. Nelle opzioni:
   - *Package ID*: `io.github.massimilianovitulli.seasonweatherz`
   - *App name*: `Season Weatherz`, *Launcher name*: `Season Weatherz` (massimo 12 caratteri circa
     per non vederlo troncato sotto l'icona: valuta `Weatherz` o `Season W.`)
   - *Host*: `massimilianovitulli.github.io`, *Start URL*: `/stagionale/index.html`
   - *Signing key*: "Create new" (nuova chiave)
4. Scarica lo zip: contiene il file `.aab` (da caricare sullo Store), un `.apk` (per provarlo
   sul telefono), il file `assetlinks.json` già compilato e la **chiave di firma**
   (`signing.keystore` con le password in `signing-key-info.txt`).
5. **Conserva la chiave e le password in un posto sicuro** (anche una copia offline):
   servono per ogni aggiornamento futuro del pacchetto.

### Strada 2: Bubblewrap (riga di comando, controllo completo)

```bash
npm i -g @bubblewrap/cli
mkdir season-weatherz-android && cd season-weatherz-android
bubblewrap init --manifest https://massimilianovitulli.github.io/stagionale/manifest.webmanifest
#   Domain: massimilianovitulli.github.io    URL path: /stagionale/index.html
#   Application ID: io.github.massimilianovitulli.seasonweatherz
#   Display mode: standalone   Orientation: portrait   Status bar color: #1b2f4e
#   Crea una nuova keystore quando lo chiede (annota le password!)
bubblewrap build          # crea app-release-bundle.aab e app-release-signed.apk
bubblewrap fingerprint list   # mostra l'impronta SHA-256 della chiave di caricamento
```

Per provarlo su un telefono collegato via USB (con il debug USB attivo): `bubblewrap install`.

---

## 5. Pubblicare su Play Console

1. *Crea app*: nome "Season Weatherz", lingua predefinita italiano, app gratuita.
2. *Scheda dello Store*:
   - nome (max 30 caratteri), descrizione breve (max 80), descrizione completa (max 4000);
   - icona 512×512 (`icons/icon-512.png`), grafica in evidenza 1024×500 (da fare);
   - almeno 2 screenshot del telefono: quelli in `icons/screens/`.
3. *Contenuti dell'app*: informativa sulla privacy (link), accesso all'app (nessun login),
   annunci (no), classificazione dei contenuti (questionario), pubblico di destinazione,
   sicurezza dei dati (cosa viene raccolto: posizione solo se l'utente la chiede, nessun account).
4. *Test → Test chiuso*: crea una release, carica il file `.aab`, aggiungi i tester
   (una lista di indirizzi Gmail o un Google Group) e invia in revisione.
   Dopo l'approvazione manda il link di iscrizione ai tester.
5. Pubblica `assetlinks.json` (punto 3) con le **due** impronte e controlla, installando
   la versione di test, che **non** compaia la barra dell'indirizzo.
6. Dopo 14 giorni con almeno 12 tester iscritti: *Produzione → Richiedi l'accesso*.
   Google risponde di solito in pochi giorni; poi crei la release di produzione con lo stesso `.aab`.

---

## 6. Dopo la pubblicazione

- I contenuti dell'app si aggiornano da soli come oggi (push sul repo → sito → app).
- Serve un nuovo `.aab` (con `versionCode` più alto) solo se cambiano nome, icone, colori,
  dominio, oppure quando Google chiede di aggiornare il livello API Android di destinazione
  (circa una volta l'anno): con Bubblewrap basta `bubblewrap update` e `bubblewrap build`.
- Non modificare più `id`, `start_url` e `scope` del manifest senza ricostruire il pacchetto.

## 7. Decisioni che spettano a te

- **Nome definitivo** sullo Store e nome breve sotto l'icona.
- **Icona**: quella attuale (onda bianca su sfumato blu-rosso) va bene anche nella versione
  maskable; se vuoi un'icona diversa per lo Store va cambiata prima della prima pubblicazione.
- **Package ID** (non modificabile dopo la pubblicazione).
- **Dominio**: repo `massimilianovitulli.github.io` (gratis) oppure dominio proprio.
- Account **personale** (test chiuso 12 tester × 14 giorni) oppure **organizzazione** (serve D-U-N-S).
