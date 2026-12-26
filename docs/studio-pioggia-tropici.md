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
