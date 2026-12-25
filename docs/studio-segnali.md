# Segnali, doppioni ed errori dei modelli (25 dicembre 2026)

Nulla di quanto segue è ancora entrato nella previsione. Script: `tools/idx_multi.py`, `tools/hind_lows.py`.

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
