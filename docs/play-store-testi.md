# Foreclime sul Play Store: testi pronti da copiare

Aggiornati il 29 dicembre 2026, con le schermate nuove in `icons/screens`.

## Nome (massimo 30 caratteri)

Foreclime: meteo e viaggi

## Descrizione breve (massimo 80 caratteri)

Meteo chiaro per città, montagna, mare e viaggi. Dice anche quanto è sicuro.

## Descrizione completa (massimo 4000 caratteri)

Che tempo farà, e quanto ci si può fidare?

Foreclime mette insieme previsioni, mappe e avvisi in un'app sola, spiegati in parole semplici. È gratuita, senza pubblicità e senza registrazione.

LA TUA CITTÀ
• Previsioni ora per ora e per i prossimi giorni
• Un avviso in evidenza quando è previsto un fenomeno forte
• Una chat a cui chiedere «Com'è sabato a Bari?» o «Meglio Lecce o Taranto domenica?»

METEO IN VIAGGIO
• Scegli partenza, arrivo e mezzo: auto, moto, camper o furgone
• Vedi il tempo previsto in ogni punto della strada, all'ora in cui ci passerai
• Pioggia forte, neve, ghiaccio, nebbia, temporali e raffiche segnalati lungo il percorso
• L'ora migliore per partire, poi via con Google Maps o Waze

MAPPE
• Adesso: radar, temperatura, pioggia e raffiche dalle stazioni
• Prossimi 3 giorni ad alta risoluzione dove i dati lo permettono
• Fino a 15 giorni per Europa e resto del mondo
• Rischi previsti comune per comune in Italia
• Fenomeni locali: neve adriatica, bora e altri
• Storico dal 2015: temperatura, pioggia, neve e siccità, mese per mese

MONTAGNA, MARE E ARIA APERTA
• Montagna, onde e spiagge, terreni e agricoltura
• Aurora boreale e cicloni

TENDENZE
• Settimane e mesi, con gli scenari possibili e i loro limiti
• Una pagina racconta quanto ci abbiamo preso

TRASPARENZA
Ogni mappa dice da quale modello arriva e a che ora è stata calcolata. Quando un dato manca, l'app lo scrive. Oltre i 15 giorni parliamo di tendenze, non di previsioni.

LINGUE
Italiano, inglese, francese, spagnolo, tedesco, portoghese, olandese e polacco.

IMPORTANTE
Foreclime è un progetto indipendente. Le sue previsioni non sono allerte ufficiali e non le sostituiscono: per la tua sicurezza segui sempre la Protezione Civile e i servizi meteorologici del tuo Paese. Gli avvisi ufficiali mostrati nell'app riportano la loro fonte.

Scrivici: foreclime.app@gmail.com

## Dati della scheda

| Campo | Valore |
|---|---|
| Categoria | Meteo |
| Email | foreclime.app@gmail.com |
| Sito | https://foreclime.com |
| Privacy | https://foreclime.com/privacy.html |
| Prezzo | Gratuita |
| Pubblicità | No |
| Accesso | Nessun account richiesto |

## Messaggio per i tester

> Ciao! Sto per pubblicare Foreclime, la mia app del meteo, sul Play Store. Google mi chiede almeno 12 persone che restino iscritte alla prova per 14 giorni di fila. Mi aiuti?
>
> Ti serve un telefono Android. Mandami in privato l'indirizzo Gmail che usi sul Play Store: ti arriverà un link per iscriverti e installare l'app.
>
> Ti chiedo solo di non uscire dalla prova prima dei 14 giorni, di aprirla ogni tanto e di dirmi cosa non funziona o non si capisce. È gratis e puoi disinstallarla quando la prova è finita.
>
> Grazie!

## Note di rilascio della prima versione

Prima versione di prova di Foreclime. Prova soprattutto Meteo in viaggio, le Mappe a schermo intero e la chat. Se qualcosa non va, scrivici a foreclime.app@gmail.com.

## Sicurezza dei dati: risposte proposte

Allineate a `docs/dati-in-uscita.md` (servizi contattati e dati che ricevono) e a `privacy.html`.

| Dato | Esce dal telefono? | A chi e perché | Facoltativo |
|---|---|---|---|
| Posizione precisa | Sì, solo se usi la tua posizione o un indirizzo come partenza di un viaggio | Servizio dei percorsi (OSRM), per partire dalla via giusta; quota dei punti (Open-Meteo) | Sì |
| Posizione approssimativa | Sì | Previsioni del luogo scelto, circa 1 km (Open-Meteo); segnalazioni e notifiche, circa 2 km (Supabase) | Sì |
| Testo scritto cercando un indirizzo | Sì, solo in «Meteo in viaggio» | Ricerca degli indirizzi (Photon, Nominatim) | Sì |
| Email | Solo se la lasci in un modulo | Rispondere alla tua richiesta (Supabase) | Sì |
| Segnalazioni del tempo e note | Solo se le invii | Mostrarle agli altri per alcune ore (Supabase) | Sì |
| Uso dell'app | Conteggi anonimi delle sezioni aperte, senza identificativo | Capire cosa serve (Supabase) | Sì, si disattiva nelle Impostazioni |
| Indirizzo tecnico delle notifiche | Solo se attivi le notifiche | Recapitarle (servizio push del telefono e Supabase) | Sì |

- Dati cifrati durante il trasferimento: sì (HTTPS).
- Cancellazione dei dati: su richiesta a foreclime.app@gmail.com.
- Segnalazioni del tempo: oggi restano nel database anche quando non si vedono più. Per cancellarle da sole: `docs/cancellazione-segnalazioni.md`. Finché non è attivo, non dichiarare una cancellazione automatica.
- Dati venduti: no.
- Dati usati per pubblicità: no.

## Prima di premere «Invia»

- [ ] Schermate nuove: si rifanno da sole con il flusso «Immagini per gli store» (ramo `shots`)
- [ ] Modulo Sicurezza dei dati uguale all'informativa sulla privacy
- [ ] Impronte SHA-256 pubblicate in `.well-known/assetlinks.json`
- [ ] Chiave di firma e password salvate dall'utente in due posti sicuri, mai in chat
- [ ] 15–20 tester in elenco
