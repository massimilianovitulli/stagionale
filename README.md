# Season Weatherz

Proiezioni stagionali gratuite per Italia ed Europa (PWA installabile su Android e iPhone).
Developed by Massimiliano Vitulli.

## Struttura
- `index.html` – l'app (grafici SVG e mappe su canvas, nessuna libreria esterna)
- `data/data.json` – dati della settimana · `data/config.json` – nome, link, modulo segnalazioni, contatore visite
- `data/comuni.json` – comuni italiani con coordinate e quota (ISTAT, quote NOAA ETOPO 2022)
- `grid/` – campi a 5 km (Italia) e 15 km (Europa) come PNG: canale rosso = scenario A, verde = scenario B, blu = norma neve
- `tools/` – script di generazione e `check.py` (controllo prima della pubblicazione)

## Contatore visite (facoltativo)
Crea un account gratuito su goatcounter.com e scrivi il codice del sito in `data/config.json` alla voce `goatcounter`.
