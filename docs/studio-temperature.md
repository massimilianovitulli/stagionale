# Massime e minime: quale previsione sbaglia meno

Fatto il 25-26 dicembre 2026. 46 aeroporti europei (17 paesi, da Lisbona a Rovaniemi, da Dublino a Istanbul), dal 27 agosto al 24 dicembre 2026, circa 9.000 valori per ogni giorno di anticipo.
Previsioni passate: Open-Meteo "previous runs" (temperatura oraria a 2 m, quota della stazione). Osservazioni: massima e minima del giorno dai METAR (Iowa Environmental Mesonet).

Errore medio assoluto in °C, da 1 a 7 giorni prima.

| | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Massima, modello migliore (com'era) | 0,94 | 1,09 | 1,20 | 1,34 | 1,55 | 1,78 | 1,96 |
| Massima, media di 7 modelli | 0,97 | 1,09 | 1,15 | 1,21 | 1,34 | 1,51 | 1,71 |
| Massima, media corretta con l'errore recente | 0,80 | 0,89 | 0,98 | 1,09 | 1,26 | 1,43 | 1,66 |
| Minima, modello migliore (com'era) | 1,30 | 1,48 | 1,59 | 1,74 | 2,07 | 2,24 | 2,37 |
| Minima, media di 7 modelli | 1,21 | 1,31 | 1,40 | 1,50 | 1,68 | 1,86 | 2,04 |
| Minima, media corretta con l'errore recente | 1,06 | 1,17 | 1,27 | 1,41 | 1,60 | 1,80 | 1,98 |

Modelli: ICON, ECMWF IFS, ECMWF AIFS, GFS, GEM, UKMO, Météo-France. "Corretta": a ogni modello si toglie il suo errore medio degli ultimi 25 giorni noti in quella stazione.

Nell'app: la media di 7 modelli solo in Europa; per oggi e domani metà media e metà modello migliore, che insieme sbagliano meno (massima di domani 0,92 contro 0,95, minima 1,14 contro 1,25 fuori dal Nord Europa). La correzione con l'errore recente serve un archivio delle misure vicino a ogni località: da fare.

Limiti: solo Europa, solo da fine estate a inizio inverno, aeroporti (quasi tutti in pianura).
