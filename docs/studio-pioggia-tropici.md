# Pioggia ai tropici e correzione con gli aeroporti (26 dicembre 2026)

**Domanda.** A Zanzibar l'app dava pioggia, ma non pioveva.

**Prova.** 55 aeroporti fra 23,5 S e 23,5 N e 25 europei, ora per ora dal 1 novembre al 25 dicembre 2026: pioggia vista nei bollettini METAR contro previsione dei modelli (Open-Meteo, archivio delle previsioni).

| | tropici | Europa |
|---|---|---|
| ore con pioggia vista | 6 % | 19 % |
| ore con pioggia nella previsione usata finora (almeno 0,1 mm) | 29 % | 15 % |
| di queste, vere | 14 % | 75 % |
| media di quattro modelli, almeno 0,5 mm: ore previste | 8 % | - |
| di queste, vere | 31 % | - |

La griglia dei modelli mondiali (9-25 km) allarga i rovesci tropicali, larghi pochi chilometri, in una pioggia debole e lunga. Nessun modello aperto piu fine copre l'Africa.

**Regola.** Solo fra i tropici: media di ECMWF, GFS, ICON e UKMO; icona di pioggia da 0,5 mm in un'ora e da 3 mm in un giorno (il 61 % di quei giorni ha avuto pioggia); la probabilita e la frequenza vera misurata con quella media.

**Aeroporti.** Temperatura di adesso: errore nascondendo un aeroporto alla volta 1,31 -> 1,20 gradi (1.112 aeroporti), tropici 1,40 -> 1,15 (68). Peso exp(-distanza/60 km), fino a 150 km. Una sola prova, un solo istante: da ripetere.
Pioggia: fuori dai tropici, con un aeroporto asciutto entro 10-45 km piove nel 2-3 % dei casi. Ai tropici i casi di pioggia vicini erano pochissimi (4 entro 45 km).

# Nubi torreggianti per trovare i rovesci persi (26 dicembre 2026)

**Domanda.** Il satellite vede circa 4 rovesci su 10: si recuperano gli altri guardando le nubi a torre?
**Prova.** 46 momenti in dieci giorni, 12.969 letture di aeroporti tropicali: Americhe con GOES-19 (2 km), Africa e oceano Indiano con Meteosat (9 km). Cima, quanto spicca su cio che la circonda (25 e 110 km), crescita in 30 minuti. Programma: docs/prove/torri.py

| | Americhe: punteggio CSI, giuste, prese | Africa: punteggio CSI, giuste, prese |
|---|---|---|
| satellite, come ora | 0,224, 35 %, 38 % | 0,224, 32 %, 43 % |
| piu le torri (cima da 10 km, 3 km sopra le vicine, crescita da 1,5 km) | 0,122, 15 %, 40 % | 0,131, 16 %, 45 % |
| regola imparata su pioggia, nubi e modello, a pari superficie colorata, provata su giorni non usati | 0,262, 40 %, 43 % | 0,279, 38 %, 51 % |

Dove il satellite non vede pioggia, sotto cime da 14 km in su piove nello 0,4-0,9 % dei casi (incudini); fra 5 e 12 km nel 6-8 %. I rovesci persi stanno quindi sotto nubi medie, non sotto le torri.
**Decisione.** La regola semplice non entra. Quella imparata va rifatta su piu settimane: in Africa i casi di pioggia sono solo 110.
