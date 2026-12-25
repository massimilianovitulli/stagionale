# Indici e tempo che segue: cosa dice la storia

**Stato: il metodo è pronto e provato su dati inventati; i dati veri non sono ancora stati scaricati. In questa pagina non c'è ancora nessun numero reale.**
Quando il lavoro sui dati veri sarà finito, questa pagina verrà sostituita da quella scritta dal programma (`tools/idx_stats.py`), con i numeri.

## La domanda

Il MV Model aggiunge alle previsioni dei modelli una correzione che dipende da alcuni indici (NAO, AO, vortice polare, NAM, neve, El Niño).
Oggi usa solo il valore di oggi, con lo stesso peso da 30 giorni in poi, e alcuni indici dicono la stessa cosa.
Vogliamo sapere dalla storia: quali indici annunciano davvero il tempo delle settimane dopo, dove, con quale ritardo e per quanto.

## I dati (programma `tools/idx_hist.py`)

- Rianalisi NCEP/NCAR giornaliera dal 1958 (dal 1979 il periodo principale): NAM a sette quote, vento a 60°N, temperatura della calotta polare,
  flusso di calore a 100 hPa (totale, onda 1 e onda 2), centri di pressione (Islanda, Aleutine, Azzorre, Siberia, Urali, Genova, Ionio).
- Indici NOAA: AO, NAO, PNA giornalieri; EA, SCAND, EA/WR, POL mensili e una versione giornaliera ricavata dal geopotenziale a 500 hPa.
- Neve in Eurasia (Rutgers), El Niño, QBO, MJO, ghiaccio di Barents e Kara, flusso solare.
- Eventi con la data: riscaldamenti stratosferici maggiori (criterio di Charlton e Polvani, riscaldamenti finali esclusi), minori, episodi di vortice forte,
  e se il segnale è sceso in troposfera nei 45 giorni dopo. Le date vengono confrontate con l'elenco pubblicato dalla NOAA.
- Bersagli: anomalie ogni 5 giorni di temperatura, pioggia, pressione e geopotenziale sull'emisfero e sull'Europa, e le serie di 12 regioni.
- Previsioni passate del modello stagionale europeo (1993–2016), per capire che cosa i modelli già sanno.

## Le regole (programma `tools/idx_stats.py`), fissate prima di vedere i dati

1. L'unità è l'inverno, non il giorno: i giorni di uno stesso inverno non sono prove indipendenti.
2. Ogni prova confronta l'indice con il tempo di 0–60 giorni dopo; la probabilità che sia un caso si misura rimescolando inverni interi.
3. Le prove sono migliaia: si controlla la quota di falsi allarmi su tutte insieme (prima per coppia indice-regione, poi dentro la coppia), e il numero di prove è dichiarato.
4. Ogni legame deve avere lo stesso segno nelle due metà del periodo e deve ridurre l'errore sugli inverni lasciati fuori a turno.
5. Gli inverni dal 2015/16 in poi non vengono letti: servono per una sola prova finale.
6. Per il NAM si confrontano tre pesi (fisso, secondo lo stato della stratosfera, secondo la profondità della discesa): vince il più semplice, salvo prova contraria.
7. Si elencano anche i risultati negativi.

## Che cosa uscirà

- Quanti giorni dura la memoria di NAO, AO, PNA, EA (con l'intervallo di incertezza): è la curva con cui il loro peso deve calare.
- Quali indici sono copie l'uno dell'altro, e quale tenere per ciascun segnale.
- Che cosa succede dopo un riscaldamento stratosferico o un vortice forte, regione per regione.
- Una tabella di previsori proposti, ciascuno con coefficiente, ritardo, zona e incertezza. Nessuna modifica alle previsioni pubblicate senza approvazione.
