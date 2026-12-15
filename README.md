# Inverno 2026-27 · app di proiezioni stagionali (prototipo PWA)

App web installabile (PWA): funziona su Android e iPhone, gratis, senza store.

## Struttura
- `index.html` – tutta l'app (grafici disegnati in SVG, nessuna libreria esterna)
- `data/data.json` – dati della settimana (indici, scenari, città, rischi, fonti)
- `maps/` – mappe a 5 km: `{tipo}_{area}_{quindicina}.jpg`
  (t = T massima, n = T minima, p = precipitazioni, s = neve, z = pressione 850 hPa, j = getto 250 hPa, u = incertezza; it/eu; 0–5)
- `manifest.webmanifest`, `sw.js`, `icons/` – installazione e funzionamento offline
- `tools/` – script Python che rigenerano `data.json` e le mappe

## Pubblicazione su GitHub Pages
1. Crea un repository pubblico (es. `stagionale`) e carica tutti i file di questa cartella.
2. Settings → Pages → Source: "Deploy from a branch", branch `main`, cartella `/ (root)`.
3. Dopo 1–2 minuti l'app è su `https://<utente>.github.io/stagionale/`.

## Installazione sul telefono
- Android (Chrome): apri l'indirizzo → menu ⋮ → "Installa app" (o "Aggiungi a schermata Home").
- iPhone (Safari): apri l'indirizzo → Condividi → "Aggiungi alla schermata Home".

## Aggiornamento settimanale
Sostituire `data/data.json` e `maps/` e cambiare `VERSION` in `sw.js`: i telefoni scaricano i nuovi dati alla prossima apertura.
