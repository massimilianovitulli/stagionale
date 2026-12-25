# Segnali, doppioni ed errori dei modelli (25 dicembre 2026)

Script: `tools/idx_multi.py`, `tools/idx_weight.py`, `tools/idx_added.py`, `tools/hind_lows.py`. Decisione in fondo alla parte 3.

## 1. Tutti i segnali insieme (inverni 1980–2015, un inverno alla volta lasciato fuori)

Abilità rispetto alla climatologia, media su 12 zone (0 = come dire "nella media"; sotto 0 = peggio).

| Che cosa si usa | Temp. 10–20 g | Temp. 20–35 g | Temp. 35–50 g | Pioggia 10–20 g | Pioggia 20–35 g |
|---|---|---|---|---|---|
| Pesi fissi di oggi | 0,003 | −0,016 | −0,029 | – | – |
| Un solo segnale artico, peso per zona | 0,018 | 0,006 | 0,000 | 0,012 | 0,013 |
| Segnale artico + tutte le altre famiglie | 0,066 | 0,003 | −0,007 | 0,021 | 0,009 |
| Persistenza (com'è il tempo adesso) | 0,049 | 0,012 | 0,007 | 0,012 | 0,003 |

- NAO, AO, POL, NAM (10–150 hPa) e vento del vortice: la prima componente comune spiega circa il 60% della loro varianza.
- Famiglie nuove provate: MJO, blocchi (Groenlandia, Scandinavia, Urali), getto atlantico, temperatura sopra mari e ghiacci, freddo siberiano, El Niño, QBO, sole. Fino a 20 giorni contano circolazione, blocchi, getto e minimi; oltre, nessuna famiglia da sola aiuta la temperatura. La MJO dà un piccolo segnale sulla pressione in Italia (10–35 giorni).
- Limite: qui gli indici sono confrontati con la climatologia. I modelli dinamici conoscono già lo stato iniziale: un indice va sommato a loro solo se spiega ciò che loro sbagliano. È la prova successiva.
- Limite: i mari sono letti dalla temperatura dell'aria sopra di essi; MJO disponibile dal 1991.

## 2. Minimi mediterranei e masse d'aria (previsioni 2023–2026, ottobre–aprile)

Minimi a 850 hPa; "trovato" = entro 300 km da quello vero. Per puro caso: circa 4%.

| Giorni | IFS | AIFS | Distanza tipica IFS | Aria a 850 hPa fuori posto (IFS) |
|---|---|---|---|---|
| 1 | 84% | 82% | 38 km | 6 km |
| 3 | 64% | 63% | 104 km | 19 km |
| 5 | 50% | 49% | 203 km | 63 km |
| 7 | 21% | 30% | 330 km | 275 km |
| 10 | 8% | 11% | 510 km | 576 km |
| 12 | 3% | 8% | 522 km | 641 km |

- Lo spostamento medio dei minimi non è distinguibile da zero quasi ovunque; toglierlo (imparato sugli altri inverni) non riduce la distanza.
- Accordo fra IFS e AIFS (minimi a meno di 300 km l'uno dall'altro): il minimo si avvera nel 72% dei casi a 5 giorni e nel 58% a 7 (pochi casi: 47 e 24); quando lo vede uno solo, 38% e 20%.
- La media GEFS cancella i minimi dopo 5 giorni: per cercarli servono i singoli membri, non la media.

## 3. Prova finale e decisione

Segnale unico: NAO + AO + vento a 10 hPa + NAM a 100 hPa, peso per ogni punto (`pipeline/static/mv_artico.json`), imparato sugli inverni 1980–2015 e congelato prima di guardare il resto.

**Quello che i modelli già sanno** (GEFS, 151 partenze, inverni 2023–2026; quanto cala l'errore aggiungendo il segnale):

| | 11–20 giorni | 21–34 giorni |
|---|---|---|
| Europa | −10,7% (peggiora) | +3,1% |
| Nord Europa | −14,3% (peggiora) | +7,4% |
| Italia | −2,9% (peggiora) | −0,8% |
| Italia, pesi usati fino a oggi | −2,1% | −8,0% |

**Inverni 2015/16–2025/26, aperti una volta sola** (abilità sulla temperatura rispetto alla media):

| | 20–35 g, pesi di prima | 20–35 g, segnale unico | 35–50 g, pesi di prima | 35–50 g, segnale unico |
|---|---|---|---|---|
| Europa | −0,037 | −0,011 | −0,069 | −0,009 |
| Italia nord | −0,068 | −0,012 | −0,047 | −0,005 |
| Italia centro | −0,067 | −0,003 | −0,052 | −0,004 |
| Italia sud | −0,078 | +0,005 | −0,063 | 0,000 |
| Scandinavia | −0,005 | −0,007 | −0,109 | −0,022 |

- I pesi di prima peggioravano la temperatura oltre i 20 giorni: tolti (MV beta 0.4).
- Il segnale unico è molto migliore di quei pesi, ma non batte lo zero: la prova non è superata. Resta in prova in parallelo (`MV+A` nelle verifiche), senza toccare la previsione, attivo solo dopo il giorno 17.
- Lo stesso risultato si ha togliendo il riscaldamento medio degli ultimi inverni.
- La prova finale non si può ripetere: da qui in avanti contano solo le verifiche nuove.
