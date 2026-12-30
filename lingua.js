// Translations of the app: everything that Italian does not need. index.html loads this file (I18V there: change it at every change here) together with data/i18n/<lang>.json
// only when the language is not Italian, before the first page is drawn. The dictionaries (Italian text -> translation) are in data/i18n, English included; here are the rules for the texts built from pieces.
// dynamic texts (numbers, names): [regex, replacement]
const ENW = s => { const E = TRD(); return E[s] || E[s.charAt(0).toUpperCase() + s.slice(1)] ? (E[s] || E[s.charAt(0).toUpperCase() + s.slice(1)].toLowerCase()) : s; };
const EN_RX = [
  [/^Fino al (.+)$/, 'Until $1'], [/^(\d+) segnalazioni$/, '$1 reports'], [/^ · griglia di (.+)° \(circa (\d+) km\)\.$/, ' · $1° grid (about $2 km).'], [/^⏳ dal (.+)$/, '⏳ from $1'], [/^Trattamenti a (.+)$/, 'Spraying in $1'], [/^Giorni adatti: (.+)$/, 'Suitable days: $1'], [/^Neve prevista in (\d+) città in questa fascia oraria$/, 'Snow expected in $1 towns in this time slot'], [/^tra (\d) settimane circa $/, 'in $1 weeks about '], [/^Pioggia e neve misurate dal radar · (.+?)( \(ultima immagine\))?$/, (m, a, b) => `Rain and snow measured by radar · ${a}${b ? ' (latest image)' : ''}`], [/^🌡 Acqua adesso: $/, '🌡 Water now: '], [/^ · aria (.+) °C $/, ' · air $1 °C '], [/^· bagno piacevole$/, '· pleasant for swimming'], [/^· bagno fresco$/, '· cool swim'], [/^· solo con muta corta$/, '· shorty wetsuit'], [/^· serve la muta$/, '· wetsuit needed'], [/^ nelle ultime 6 ore · più vicina: (.+?) a (.+)$/, ' in the last 6 hours · nearest: $1 in $2'], [/^ nelle ultime 6 ore · più vicina: (.+)$/, ' in the last 6 hours · nearest: $1'], [/^ nelle ultime 6 ore$/, ' in the last 6 hours'],
 [/^(Gelo|Neve|Pioggia forte|Vento|Caldo|Sole|Rischi|Weekend|L'inverno|Previsione MV) a (.+)$/, (m, a, b) => ({ Gelo: 'Frost', Neve: 'Snow', 'Pioggia forte': 'Heavy rain', Vento: 'Wind', Caldo: 'Heat', Sole: 'Sun', Rischi: 'Risks', Weekend: 'Weekend', "L'inverno": 'Winter', 'Previsione MV': 'MV forecast' })[a] + ' in ' + b],
 [/^Mare a (.+)$/, 'Sea at $1'],
 [/^((?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day \d+ \w+) a (.+)$/, '$1 in $2'],
 [/^(oggi|domani): /, (m, a) => (a === 'oggi' ? 'today' : 'tomorrow') + ': '],
 [/(\d+) notti di gelo/, '$1 frost nights'],
 [/(^|· |Pollini oggi: )(ontano|betulla|graminacee|artemisia|olivo|ambrosia)(?= |$)/g, (m, a, b) => a + ({ ontano: 'alder', betulla: 'birch', graminacee: 'grasses', artemisia: 'mugwort', olivo: 'olive', ambrosia: 'ragweed' })[b]],
 [/^(.+?), massima ([^,]+), minima (.+)$/, (m, a, b, c) => ENW(a) + ', high ' + b + ', low ' + c],
 [/^: ([^,]+), (-?\d+°) \/ (-?\d+°)/, (m, a, b, c) => ': ' + ENW(a) + ', ' + b + ' / ' + c],
 [/Mostra altri \((\d+)\)/, 'Show more ($1)'],
 [/(\d+) cm di neve nuova in 3 giorni/g, '$1 cm of new snow in 3 days'],
 [/^(\d+) notti con gelata forte \(−2 °C o meno\), (\d+) con gelata debole\./, '$1 nights with hard frost (−2 °C or lower), $2 with light frost.'],
 [/^Nel periodo (.+) le piogge sono attese $/, 'In the period $1 rain is expected to be '],
 [/^ \(([^)]+)\) e le temperature (più miti|più fredde|vicine alla norma) \(([^)]+)\)\.$/, (m, a, b, c) => ` (${a}) and temperatures ${({ 'più miti': 'milder', 'più fredde': 'colder', 'vicine alla norma': 'close to normal' })[b]} (${c}).`],
 [/^Mare calmo (.+)\.$/, 'Calm sea on $1.'],
];
EN_RX.push(
 [/Quota neve circa ([\d.,]+) m \(comune a ([\d.,]+) m\) · nebbia in media ([\d.,]+) ore al giorno/, 'Snow level about $1 m (town at $2 m) · fog on average $3 hours per day'],
 [/(\d+) confronti finora\)\./, '$1 comparisons so far).'],
 [/^(\d+) settimane$/, '$1 weeks'],
 [/voto medio ([\d.,]+)\/10 su (\d+) settimane/, 'average score $1/10 over $2 weeks'],
 [/range ([\d.,]+)–([\d.,]+) € · circa ([\d.,]+) /, 'range $1–$2 € · about $3 '],
 [/^circa ([\d.,]+) kWh di elettricità$/, 'about $1 kWh of electricity'],
 [/^(\d+) segnalazioni in Italia/, '$1 reports in Italy'],
 [/Attivi per (.+): riceverai gli avvisi anche con l'app chiusa\./, 'On for $1: you will get alerts even with the app closed.'],
);
EN_RX.push([/^più mite \((\d{4})\): /, 'mildest ($1): ']);
EN_RX.push(
 [/peso (\d+)% · verso /g, 'weight $1% · direction '],
 [/(^|\s)(oggi|domani) (?=[+−\-\d])/g, (m, a, b) => a + (b === 'oggi' ? 'today ' : 'tomorrow ')],
 [/^norma ([^ ]+) · range /, 'normal $1 · range '],
 [/^qui ([\d.,]+) m$/, 'here $1 m'],
 [/^Oggi · ([^·]+?)(?= · |$)/, (m, a) => 'Today · ' + ENW(a)],
 [/Proteggi ortaggi in pieno campo e piante sensibili; in primavera il rischio maggiore è per fiori e germogli\./, 'Protect open-field vegetables and sensitive plants; in spring the greatest risk is to flowers and buds.'],
 [/^1\) A ogni aggiornamento \(ogni giorno\) .*parametri\. Versione (.+) · aggiornato il (.+)\.$/, '1) At every update (every day) we take the EC46, SEAS5 and GEFS anomalies on a European grid (5° over Europe, 1.5° over Italy). 2) When a period ends, we compare what each model had forecast with the observed data (ERA5). 3) The MV Model corrects each model\'s mean error and gives more weight to those that erred least at that lead time. 4) It adds the effect of the atmospheric indices, with coefficients that are refined at every verification. 5) The spaghetti come from the models\' real members, re-centred on MV and perturbed within the parameter ranges. Version $1 · updated on $2.'],
);
EN_RX.push(
 [/^pioggia ([\d.,]+) mm$/, 'rain $1 mm'],
 [/^evapotraspirazione ([\d.,]+) mm$/, 'evapotranspiration $1 mm'],
 [/(?<![,:])(^|\s)circa (?=[\d−+-])/g, '$1about '],
);
EN_RX.push(
 [/^Inverno (\S+)$/, 'Winter $1'],
 [/^dal (.+) · somiglianza (\d+)%$/, 'from $1 · similarity $2%'],
 [/^Grazie! Segnalazione inviata(?: \(posizione: (.+)\))?\.$/, (m, a) => 'Thank you! Report sent' + (a ? ` (position: ${a})` : '') + '.'],
 [/^Ultime 6 ore · (\d+) segnalazioni in Italia$/, 'Last 6 hours · $1 reports in Italy'],
 [/^Prezzi predefiniti: gas ([\d.,]+) €\/Smc \(ARERA, tutela della vulnerabilità, novembre 2026\); elettricità 0,434 €\/kWh \(ARERA, cliente vulnerabile, IV trimestre 2026\); pellet 0,51 €\/kg \(media nazionale, settembre 2026\)\. /, 'Default prices: gas $1 €/Smc (ARERA, vulnerable-customer tariff, November 2026); electricity 0.434 €/kWh (ARERA, vulnerable customer, Q4 2026); pellets 0.51 €/kg (national average, September 2026). '],
 [/Teleriscaldamento: inserisci il prezzo del tuo contratto\. Il calcolo usa il fabbisogno tipico della classe energetica, i gradi giorno della località e il rendimento dell'impianto: è una stima indicativa\./, 'District heating: enter your contract price. The calculation uses the typical energy need of the energy class, the place\'s degree days and the efficiency of the heating system: it is a rough guide.'],
 [/(^|· )quota ([\d.,]+) m · /, '$1elevation $2 m · '],
 [/cella di 5 km(.*) a ([\d.,]+) m$/, '5-km cell$1 at $2 m'],
);
EN_RX.push([/^(Surplus|Deficit) di (.+)$/, (m, a, b) => (a === 'Surplus' ? 'Surplus' : 'Deficit') + ' of ' + b]);
EN_RX.push(
 [/^(.+): (basso|moderato|elevato|alto)$/, (m, a, b) => ENW(a) + ': ' + ({ basso: 'low', moderato: 'moderate', elevato: 'high', alto: 'very high' })[b]],
 [/(^|\s)(basso|moderato|elevato|alto) \((\d+%)\)/, (m, a, b, c) => a + ({ basso: 'low', moderato: 'moderate', elevato: 'high', alto: 'very high' })[b] + ' (' + c + ')'],
 [/(^|\s)da ([\d.,]+) m$/, '$1from $2 m'],
 [/^da ([NSEW]{1,3})$/, 'from $1'],
);
EN_RX.push([/ · rischio (.+)$/, (m, a) => ' · risk: ' + a.split(', ').map(x => ({ 'caldo afoso': 'muggy heat', 'freddo intenso': 'severe cold', neve: 'snow', 'piogge abbondanti': 'heavy rain', idrogeologico: 'landslides and floods', nebbia: 'fog', 'ristagno aria': 'air stagnation' })[x] || x).join(', ')]);
EN_RX.push([/(^|· )(Italia|Europa)(?= ·|$)/g, (m, a, b) => a + (b === 'Italia' ? 'Italy' : 'Europe')]);
EN_RX.push([/^per ([A-ZÀ-Ý].*)$/, 'for $1']);
EN_RX.push(
 [/^(La posizione del telefono è troppo imprecisa|Non riesco a leggere la posizione del telefono): controlla che la localizzazione sia attiva e consentita per questa app nel browser\.$/, (m, a) => (a.startsWith('La') ? "The phone's location is too imprecise" : "I can't read the phone's location") + ': check that location services are on and allowed for this app in the browser.'],
 [/^Invia comunque su (.+)$/, 'Send anyway for $1'],
 [/^Grazie! Segnalazione inviata vicino a (.+)\.$/, 'Thank you! Report sent near $1.'],
);
const WORDS = { fr: { Gelo: 'Gel', Neve: 'Neige', 'Pioggia forte': 'Pluie forte', Vento: 'Vent', Caldo: 'Chaleur', Sole: 'Soleil', Rischi: 'Risques', Weekend: 'Week-end', "L'inverno": "L'hiver", 'Previsione MV': 'Prévision MV', a: 'à', oggi: "aujourd'hui", domani: 'demain', basso: 'faible', moderato: 'modéré', elevato: 'élevé', alto: 'très élevé', high: 'max.', low: 'min.', notti: 'nuits de gel', altri: 'Afficher plus', segn: 'signalements', segnIt: 'signalements en Italie', neve3: 'cm de neige fraîche en 3 jours', mare: 'Mer calme', per: 'pour', da: 'de', settimane: 'semaines', inverno: 'Hiver', ontano: 'aulne', betulla: 'bouleau', graminacee: 'graminées', artemisia: 'armoise', olivo: 'olivier', ambrosia: 'ambroisie' },
  es: { Gelo: 'Helada', Neve: 'Nieve', 'Pioggia forte': 'Lluvia fuerte', Vento: 'Viento', Caldo: 'Calor', Sole: 'Sol', Rischi: 'Riesgos', Weekend: 'Fin de semana', "L'inverno": 'El invierno', 'Previsione MV': 'Previsión MV', a: 'en', oggi: 'hoy', domani: 'mañana', basso: 'bajo', moderato: 'moderado', elevato: 'elevado', alto: 'muy alto', high: 'máx.', low: 'mín.', notti: 'noches de helada', altri: 'Mostrar más', segn: 'avisos', segnIt: 'avisos en Italia', neve3: 'cm de nieve nueva en 3 días', mare: 'Mar en calma', per: 'para', da: 'desde', settimane: 'semanas', inverno: 'Invierno', ontano: 'aliso', betulla: 'abedul', graminacee: 'gramíneas', artemisia: 'artemisa', olivo: 'olivo', ambrosia: 'ambrosía' } };
const TRW = s => { const D_ = TRD(); return D_[s] || D_[s.charAt(0).toUpperCase() + s.slice(1)] ? (D_[s] || D_[s.charAt(0).toUpperCase() + s.slice(1)].toLowerCase()) : s; };
const RXL = L => { const W = WORDS[L]; return [
  [/^(\d+) segnalazioni$/, '$1 ' + W.segn], [/^(\d+) segnalazioni in Italia/, '$1 ' + W.segnIt],
  [/^(Gelo|Neve|Pioggia forte|Vento|Caldo|Sole|Rischi|Weekend|L'inverno|Previsione MV) a (.+)$/, (m, a, b) => W[a] + ' ' + W.a + ' ' + b],
  [/^Mare a (.+)$/, (m, a) => TRD()['Mare a'] + ' ' + a],
  [/^(oggi|domani): /, (m, a) => W[a] + ' : '.slice(L === 'fr' ? 0 : 1)],
  [/(\d+) notti di gelo/, '$1 ' + W.notti],
  [/(^|· |Pollini oggi: )(ontano|betulla|graminacee|artemisia|olivo|ambrosia)(?= |$)/g, (m, a, b) => a + W[b]],
  [/^(.+?), massima ([^,]+), minima (.+)$/, (m, a, b, c) => TRW(a) + ', ' + W.high + ' ' + b + ', ' + W.low + ' ' + c],
  [/^: ([^,]+), (-?\d+°) \/ (-?\d+°)/, (m, a, b, c) => ': ' + TRW(a) + ', ' + b + ' / ' + c],
  [/Mostra altri \((\d+)\)/, W.altri + ' ($1)'],
  [/(\d+) cm di neve nuova in 3 giorni/g, '$1 ' + W.neve3],
  [/^Mare calmo (.+)\.$/, W.mare + ' : $1.'.slice(L === 'fr' ? 0 : 1).replace(/^:/, ':')],
  [/^(\d+) settimane$/, '$1 ' + W.settimane],
  [/^Inverno (\S+)$/, W.inverno + ' $1'],
  [/^(.+): (basso|moderato|elevato|alto)$/, (m, a, b) => TRW(a) + (L === 'fr' ? ' : ' : ': ') + W[b]],
  [/(^|\s)(basso|moderato|elevato|alto) \((\d+%)\)/, (m, a, b, c) => a + W[b] + ' (' + c + ')'],
  [/(^|\s)(oggi|domani) (?=[+−\-\d])/g, (m, a, b) => a + W[b] + ' '],
  [/^Oggi · ([^·]+?)(?= · |$)/, (m, a) => TRD()['Oggi'] + ' · ' + TRW(a)],
  [/^per ([A-ZÀ-Ý].*)$/, W.per + ' $1'],
  [/(^|· )(Italia|Europa)(?= ·|$)/g, (m, a, b) => a + TRD()[b]],
  [/ · rischio (.+)$/, (m, a) => (L === 'fr' ? ' · risque : ' : ' · riesgo: ') + a.split(', ').map(x => TRW(x)).join(', ')],
  [/(^|\s)da ([\d.,]+) m$/, '$1' + W.da + ' $2 m']]; };
const XRX = { fr: RXL('fr'), es: RXL('es') };
const XRX2 = (() => { const R = [
 [/^Fino al (.+)$/, 'Jusqu’au $1', 'Hasta el $1'],
 [/^ · griglia di (.+)° \(circa (\d+) km\)\.$/, ' · grille de $1° (environ $2 km).', ' · rejilla de $1° (unos $2 km).'],
 [/^⏳ dal (.+)$/, '⏳ depuis le $1', '⏳ desde el $1'],
 [/^Trattamenti a (.+)$/, 'Traitements à $1', 'Tratamientos en $1'],
 [/^Giorni adatti: (.+)$/, 'Jours favorables : $1', 'Días adecuados: $1'],
 [/^Neve prevista in (\d+) città in questa fascia oraria$/, 'Neige prévue dans $1 villes sur ce créneau', 'Nieve prevista en $1 ciudades en esta franja horaria'],
 [/^tra (\d) settimane circa $/, 'dans environ $1 semaines ', 'dentro de unas $1 semanas '],
 [/^Pioggia e neve misurate dal radar · (.+?)( \(ultima immagine\))?$/, (m, a, b) => `Pluie et neige mesurées par le radar · ${a}${b ? ' (dernière image)' : ''}`, (m, a, b) => `Lluvia y nieve medidas por el radar · ${a}${b ? ' (última imagen)' : ''}`],
 [/^🌡 Acqua adesso: $/, '🌡 Eau maintenant : ', '🌡 Agua ahora: '],
 [/^ · aria (.+) °C $/, ' · air $1 °C ', ' · aire $1 °C '],
 [/^· bagno piacevole$/, '· baignade agréable', '· baño agradable'],
 [/^· bagno fresco$/, '· baignade fraîche', '· baño fresco'],
 [/^· solo con muta corta$/, '· avec un shorty', '· con neopreno corto'],
 [/^· serve la muta$/, '· combinaison nécessaire', '· hace falta neopreno'],
 [/^ nelle ultime 6 ore · più vicina: (.+?) a (.+)$/, ' dans les 6 dernières heures · le plus proche : $1 à $2', ' en las últimas 6 horas · el más cercano: $1 en $2'],
 [/^ nelle ultime 6 ore · più vicina: (.+)$/, ' dans les 6 dernières heures · le plus proche : $1', ' en las últimas 6 horas · el más cercano: $1'],
 [/^ nelle ultime 6 ore$/, ' dans les 6 dernières heures', ' en las últimas 6 horas'],
 [/^((?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|lunes|martes|miércoles|jueves|viernes|sábado|domingo) \d+ \S+) a (.+)$/, '$1 à $2', '$1 en $2'],
 [/^(\d+) notti con gelata forte \(−2 °C o meno\), (\d+) con gelata debole\./, '$1 nuits de gel fort (−2 °C ou moins), $2 de gel faible.', '$1 noches con helada fuerte (−2 °C o menos), $2 con helada débil.'],
 [/^Nel periodo (.+) le piogge sono attese $/, 'Sur la période $1, les pluies devraient être ', 'En el periodo $1 se esperan lluvias '],
 [/^ \(([^)]+)\) e le temperature (più miti|più fredde|vicine alla norma) \(([^)]+)\)\.$/, (m, a, b, c) => ` (${a}) et des températures ${({ 'più miti': 'plus douces', 'più fredde': 'plus fraîches', 'vicine alla norma': 'proches de la normale' })[b]} (${c}).`, (m, a, b, c) => ` (${a}) y temperaturas ${({ 'più miti': 'más suaves', 'più fredde': 'más frías', 'vicine alla norma': 'cercanas a lo normal' })[b]} (${c}).`],
 [/Quota neve circa ([\d.,]+) m \(comune a ([\d.,]+) m\) · nebbia in media ([\d.,]+) ore al giorno/, 'Limite pluie-neige vers $1 m (commune à $2 m) · brouillard en moyenne $3 heures par jour', 'Cota de nieve hacia $1 m (municipio a $2 m) · niebla de media $3 horas al día'],
 [/(\d+) confronti finora\)\./, "$1 comparaisons jusqu'ici).", '$1 comparaciones hasta ahora).'],
 [/voto medio ([\d.,]+)\/10 su (\d+) settimane/, 'note moyenne $1/10 sur $2 semaines', 'nota media $1/10 en $2 semanas'],
 [/range ([\d.,]+)–([\d.,]+) € · circa ([\d.,]+) /, 'fourchette $1–$2 € · environ $3 ', 'rango $1–$2 € · unos $3 '],
 [/^circa ([\d.,]+) kWh di elettricità$/, "environ $1 kWh d'électricité", 'unos $1 kWh de electricidad'],
 [/Attivi per (.+): riceverai gli avvisi anche con l'app chiusa\./, "Activées pour $1 : vous recevrez les alertes même avec l'appli fermée.", 'Activados para $1: recibirás los avisos incluso con la app cerrada.'],
 [/^più mite \((\d{4})\): /, 'le plus doux ($1) : ', 'el más suave ($1): '],
 [/peso (\d+)% · verso /g, 'poids $1 % · sens ', 'peso $1% · sentido '],
 [/^norma ([^ ]+) · range /, 'normale $1 · fourchette ', 'normal $1 · rango '],
 [/^qui ([\d.,]+) m$/, 'ici $1 m', 'aquí $1 m'],
 [/Proteggi ortaggi in pieno campo e piante sensibili; in primavera il rischio maggiore è per fiori e germogli\./, 'Protégez les légumes de plein champ et les plantes sensibles ; au printemps, le risque le plus grand concerne les fleurs et les bourgeons.', 'Protege las hortalizas al aire libre y las plantas sensibles; en primavera el mayor riesgo es para flores y brotes.'],
 [/^1\) A ogni aggiornamento \(ogni giorno\) .*parametri\. Versione (.+) · aggiornato il (.+)\.$/, "1) À chaque mise à jour (chaque jour), nous prenons les anomalies d'EC46, SEAS5 et GEFS sur une grille européenne (5° en Europe, 1,5° en Italie). 2) Quand une période se termine, nous comparons ce que chaque modèle avait prévu avec les données observées (ERA5). 3) Le MV Model corrige l'erreur moyenne de chaque modèle et donne plus de poids à ceux qui se sont le moins trompés à cette échéance. 4) Il ajoute l'effet des indices atmosphériques, avec des coefficients affinés à chaque vérification. 5) Les spaghettis viennent des membres réels des modèles, recentrés sur MV et perturbés dans les intervalles des paramètres. Version $1 · mis à jour le $2.", '1) En cada actualización (cada día) tomamos las anomalías de EC46, SEAS5 y GEFS en una rejilla europea (5° en Europa, 1,5° en Italia). 2) Cuando termina un periodo, comparamos lo que cada modelo había previsto con los datos observados (ERA5). 3) El MV Model corrige el error medio de cada modelo y da más peso a los que menos se equivocaron a ese plazo. 4) Añade el efecto de los índices atmosféricos, con coeficientes que se afinan en cada verificación. 5) Los espaguetis nacen de los miembros reales de los modelos, recentrados en MV y perturbados dentro de los intervalos de los parámetros. Versión $1 · actualizado el $2.'],
 [/^pioggia ([\d.,]+) mm$/, 'pluie $1 mm', 'lluvia $1 mm'],
 [/^evapotraspirazione ([\d.,]+) mm$/, 'évapotranspiration $1 mm', 'evapotranspiración $1 mm'],
 [/(?<![,:])(^|\s)circa (?=[\d−+-])/g, '$1environ ', '$1aprox. '],
 [/^dal (.+) · somiglianza (\d+)%$/, 'depuis le $1 · similitude $2 %', 'desde el $1 · similitud $2%'],
 [/^Grazie! Segnalazione inviata(?: \(posizione: (.+)\))?\.$/, (m, a) => 'Merci ! Signalement envoyé' + (a ? ` (position : ${a})` : '') + '.', (m, a) => '¡Gracias! Aviso enviado' + (a ? ` (posición: ${a})` : '') + '.'],
 [/^Ultime 6 ore · (\d+) segnalazioni in Italia$/, 'Dernières 6 heures · $1 signalements en Italie', 'Últimas 6 horas · $1 avisos en Italia'],
 [/^Prezzi predefiniti: gas ([\d.,]+) €\/Smc \(ARERA, tutela della vulnerabilità, novembre 2026\); elettricità 0,434 €\/kWh \(ARERA, cliente vulnerabile, IV trimestre 2026\); pellet 0,51 €\/kg \(media nazionale, settembre 2026\)\. /, 'Prix par défaut : gaz $1 €/Smc (ARERA, tarif clients vulnérables, novembre 2026) ; électricité 0,434 €/kWh (ARERA, client vulnérable, 4e trimestre 2026) ; granulés 0,51 €/kg (moyenne nationale, septembre 2026). ', 'Precios por defecto: gas $1 €/Smc (ARERA, tarifa de clientes vulnerables, noviembre de 2026); electricidad 0,434 €/kWh (ARERA, cliente vulnerable, 4.º trimestre de 2026); pellets 0,51 €/kg (media nacional, septiembre de 2026). '],
 [/Teleriscaldamento: inserisci il prezzo del tuo contratto\. Il calcolo usa il fabbisogno tipico della classe energetica, i gradi giorno della località e il rendimento dell'impianto: è una stima indicativa\./, "Chauffage urbain : saisissez le prix de votre contrat. Le calcul utilise le besoin typique de la classe énergétique, les degrés-jours du lieu et le rendement de l'installation : c'est une estimation indicative.", 'Calefacción urbana: introduce el precio de tu contrato. El cálculo usa la demanda típica de la clase energética, los grados-día del lugar y el rendimiento de la instalación: es una estimación orientativa.'],
 [/(^|· )quota ([\d.,]+) m · /, '$1altitude $2 m · ', '$1altitud $2 m · '],
 [/cella di 5 km(.*) a ([\d.,]+) m$/, 'maille de 5 km$1 à $2 m', 'celda de 5 km$1 a $2 m'],
 [/^(Surplus|Deficit) di (.+)$/, (m, a, b) => (a === 'Surplus' ? 'Excédent' : 'Déficit') + ' de ' + b, (m, a, b) => (a === 'Surplus' ? 'Superávit' : 'Déficit') + ' de ' + b],
 [/^da ([NSEW]{1,3})$/, 'du $1', 'del $1'],
 [/^(La posizione del telefono è troppo imprecisa|Non riesco a leggere la posizione del telefono): controlla che la localizzazione sia attiva e consentita per questa app nel browser\.$/, (m, a) => (a.startsWith('La') ? 'La position du téléphone est trop imprécise' : "Je n'arrive pas à lire la position du téléphone") + " : vérifiez que la localisation est activée et autorisée pour cette appli dans le navigateur.", (m, a) => (a.startsWith('La') ? 'La posición del teléfono es demasiado imprecisa' : 'No consigo leer la posición del teléfono') + ': comprueba que la localización esté activada y permitida para esta app en el navegador.'],
 [/^Invia comunque su (.+)$/, 'Envoyer quand même pour $1', 'Enviar de todos modos para $1'],
 [/^Grazie! Segnalazione inviata vicino a (.+)\.$/, 'Merci ! Signalement envoyé près de $1.', '¡Gracias! Aviso enviado cerca de $1.'],
 [/^(?:Frecce|Scie): vento medio a 10 m nelle 6 ore, verso dove soffia \((.+), punti ogni (\d+) km circa\)\.$/, 'Traînées : vent moyen à 10 m sur 6 heures, direction vers laquelle il souffle ($1, points tous les $2 km environ).', 'Estelas: viento medio a 10 m en 6 horas, hacia donde sopla ($1, puntos cada $2 km aprox.).'],
 [/^Modello delle (\S+) · (\d+) stazioni \(dati delle (\S+)\)$/, 'Modèle de $1 · $2 stations (données de $3)', 'Modelo de las $1 · $2 estaciones (datos de las $3)'],
 [/^Modello non raggiungibile in questo momento · (\d+) stazioni$/, 'Modèle injoignable pour le moment · $1 stations', 'Modelo no disponible en este momento · $1 estaciones'],
 [/^([\d.,]+) h\/giorno$/, '$1 h/jour', '$1 h/día'],
]; return { fr: R.map(r => [r[0], r[1]]), es: R.map(r => [r[0], r[2]]) }; })();
XRX.fr.push(...XRX2.fr); XRX.es.push(...XRX2.es);
EN_RX.push([/^(Ombrello|Bucato|Uscire|Nebbia|Temporali) a (.+)$/, (m, a, b) => ({ Ombrello: 'Umbrella', Bucato: 'Washing', Uscire: 'Going out', Nebbia: 'Fog', Temporali: 'Thunderstorms' })[a] + ' in ' + b]);
XRX.fr.unshift([/^(Ombrello|Bucato|Uscire|Nebbia|Temporali) a (.+)$/, (m, a, b) => ({ Ombrello: 'Parapluie', Bucato: 'Linge', Uscire: 'Sortir', Nebbia: 'Brouillard', Temporali: 'Orages' })[a] + ' à ' + b]);
XRX.es.unshift([/^(Ombrello|Bucato|Uscire|Nebbia|Temporali) a (.+)$/, (m, a, b) => ({ Ombrello: 'Paraguas', Bucato: 'Tender la ropa', Uscire: 'Salir', Nebbia: 'Niebla', Temporali: 'Tormentas' })[a] + ' en ' + b]);
EN_RX.push(
 [/^(?:Frecce|Scie): vento medio a 10 m nelle 6 ore, verso dove soffia \((.+), punti ogni (\d+) km circa\)\.$/, 'Streaks: mean 10 m wind over 6 hours, direction it blows towards ($1, points every $2 km or so).'],
 [/^Modello delle (\S+) · (\d+) stazioni \(dati delle (\S+)\)$/, 'Model run $1 · $2 stations (data from $3)'],
 [/^Modello non raggiungibile in questo momento · (\d+) stazioni$/, 'Model not reachable right now · $1 stations'],
 [/^([\d.,]+) h\/giorno$/, '$1 h/day'],
);
const esc = k => k.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
// the phrases of the dictionary found inside longer texts: worked out at the first use, when the dictionary is there
let PHR_ = null; const phrRe = () => { if (PHR_) return PHR_;
 const PHR = Object.keys(TRD()).filter(k => !k.startsWith('__') && (/[\s.,:;()'"·→]/.test(k.trim()) || k.length > 8)).sort((a, b) => b.length - a.length);
 return (PHR_ = new RegExp(PHR.map(k => (/^[A-Za-zÀ-ÿ]/.test(k) ? '(?<![A-Za-zÀ-ÿ])' : '') + esc(k) + (/[A-Za-zÀ-ÿ]$/.test(k) ? '(?![A-Za-zÀ-ÿ])' : '')).join('|'), 'g')); };
const MONTH_RE = /(?<![A-Za-zÀ-ÿ])(gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic)(?![A-Za-zÀ-ÿ])/g;
// wind in mph for the UK (and its islands), as people there read it on road signs and on the BBC
let MPH_ = null; const MPH = () => MPH_ !== null ? MPH_ : (MPH_ = LANG === 'en' && (() => { try { return ['GB', 'IM', 'JE', 'GG', 'US'].includes(myCc()); } catch (e) { return null; } })());
const toMph = t => t.replace(/(\d+(?:[.,]\d+)?)(\s?[–-]\s?(\d+(?:[.,]\d+)?))?(\s?)km\/h/g, (m, a, r, b, sp) => { const c = x => Math.round(parseFloat(x.replace(',', '.')) / 1.609); return c(a) + (b ? '–' + c(b) : '') + sp + 'mph'; });
// ---- patterns for text built from pieces, in every language (the older tables above cover only EN, FR and ES)
const RX7W = {
  en: { dir: { N: 'N', NE: 'NE', E: 'E', SE: 'SE', S: 'S', SO: 'SW', O: 'W', NO: 'NW' }, k: { calmo: 'calm', laterale: 'cross-shore', 'da terra': 'offshore', 'dal mare': 'onshore' }, from: 'from', wind: 'wind', windFrom: 'wind from', best: 'best today at', feels: 'feels-like', jacket: ', plus a light rain jacket', rainAfter: ' · rain arrives right after: don’t run late', bikeWind: (d, v) => ` · wind from ${d} at ${v} km/h: start into the wind, come back with it`, today: 'today', sd: 'std dev', weight: (p, v) => `weight ${p}% · towards ${v} · projection from the trend of recent months`, inw: n => `in about ${n} weeks `, months: 'Changes over months: ', rain: 'rain', fc: n => ` in ${n} days (100% = field capacity).`, soil: (t, a, b, c) => `${t.replace(/^./, c => c.toUpperCase())} soil: wilting below ${a}%, field capacity ${b}%, saturated around ${c}%. Moisture comes from a model with an average soil for the area, so it is indicative. Sowing thresholds are indicative minimums.`, block: { "sull'Atlantico": 'Block over the Atlantic', "sull'Europa": 'Block over Europe', 'sulla Russia': 'Block over Russia' }, blockDays: (n, a, b) => `for ${n} days, from ${a} to ${b}`, blockEnd: '. With a block over Europe or Russia cold air can move down towards Italy.', week: 'In the week', noRisk: (w, r) => `${w}: no area with a high risk of ${r}.`, model: (a, n, b) => `Model run ${a} · ${n} stations (data from ${b})`, arrows: (m, k) => `Streaks: mean 10 m wind over 6 hours, direction it blows towards (${m}, points every ${k} km or so).`, bills: (n, e) => `. Solid bars: day-by-day forecast (${n} days); lighter: scenario trend. On the green days turning the thermostat down by 1 °C saves about ${e} € in total.`, bills0: n => `. Solid bars: day-by-day forecast (${n} days); lighter: scenario trend. No particularly mild days in sight.` },
  fr: { dir: { N: 'N', NE: 'NE', E: 'E', SE: 'SE', S: 'S', SO: 'SO', O: 'O', NO: 'NO' }, k: { calmo: 'calme', laterale: 'latéral', 'da terra': 'de terre', 'dal mare': 'de mer' }, from: 'de', wind: 'vent', windFrom: 'vent du', best: 'au mieux aujourd’hui à', feels: 'ressentis', jacket: ', plus une veste de pluie légère', rainAfter: ' · la pluie arrive juste après : ne traînez pas', bikeWind: (d, v) => ` · vent de ${d} à ${v} km/h : partez face au vent, rentrez vent dans le dos`, today: 'aujourd’hui', sd: 'écart-type', weight: (p, v) => `poids ${p} % · vers ${v} · projection d’après la tendance des derniers mois`, inw: n => `dans environ ${n} semaines `, months: 'Change en quelques mois : ', rain: 'pluie', fc: n => ` dans ${n} jours (100 % = capacité au champ).`, soil: (t, a, b, c) => `Sol ${t} : flétrissement sous ${a} %, capacité au champ ${b} %, saturé vers ${c} %. L’humidité vient d’un modèle avec un sol moyen de la zone : elle est indicative. Les seuils de semis sont des minimums indicatifs.`, block: { "sull'Atlantico": 'Blocage sur l’Atlantique', "sull'Europa": 'Blocage sur l’Europe', 'sulla Russia': 'Blocage sur la Russie' }, blockDays: (n, a, b) => `pendant ${n} jours, du ${a} au ${b}`, blockEnd: '. Avec un blocage sur l’Europe ou la Russie, l’air froid peut descendre vers l’Italie.', week: 'Semaine', noRisk: (w, r) => `${w} : aucune zone à risque élevé de ${r}.`, model: (a, n, b) => `Modèle de ${a} · ${n} stations (données de ${b})`, arrows: (m, k) => `Traînées : vent moyen à 10 m sur 6 heures, direction vers laquelle il souffle (${m}, points tous les ${k} km environ).`, bills: (n, e) => `. Barres pleines : prévision jour par jour (${n} jours) ; plus claires : tendance des scénarios. Les jours verts, baisser le thermostat de 1 °C fait économiser environ ${e} € au total.`, bills0: n => `. Barres pleines : prévision jour par jour (${n} jours) ; plus claires : tendance des scénarios. Aucun jour particulièrement doux en vue.` },
  es: { dir: { N: 'N', NE: 'NE', E: 'E', SE: 'SE', S: 'S', SO: 'SO', O: 'O', NO: 'NO' }, k: { calmo: 'en calma', laterale: 'lateral', 'da terra': 'de tierra', 'dal mare': 'del mar' }, from: 'del', wind: 'viento', windFrom: 'viento de', best: 'hoy lo mejor a las', feels: 'de sensación', jacket: ', más un chubasquero ligero', rainAfter: ' · justo después llega la lluvia: no te pases', bikeWind: (d, v) => ` · viento del ${d} a ${v} km/h: sal contra el viento y vuelve a favor`, today: 'hoy', sd: 'desv. est.', weight: (p, v) => `peso ${p}% · hacia ${v} · proyección según la tendencia de los últimos meses`, inw: n => `dentro de unas ${n} semanas `, months: 'Cambia en cuestión de meses: ', rain: 'lluvia', fc: n => ` dentro de ${n} días (100% = capacidad de campo).`, soil: (t, a, b, c) => `Suelo ${t}: marchitez por debajo del ${a}%, capacidad de campo ${b}%, saturado hacia el ${c}%. La humedad viene de un modelo con un suelo medio de la zona, así que es orientativa. Los umbrales de siembra son mínimos orientativos.`, block: { "sull'Atlantico": 'Bloqueo sobre el Atlántico', "sull'Europa": 'Bloqueo sobre Europa', 'sulla Russia': 'Bloqueo sobre Rusia' }, blockDays: (n, a, b) => `durante ${n} días, del ${a} al ${b}`, blockEnd: '. Con un bloqueo sobre Europa o Rusia el aire frío puede bajar hacia Italia.', week: 'En la semana', noRisk: (w, r) => `${w}: ninguna zona con riesgo alto de ${r}.`, model: (a, n, b) => `Modelo de las ${a} · ${n} estaciones (datos de las ${b})`, arrows: (m, k) => `Estelas: viento medio a 10 m en 6 horas, hacia donde sopla (${m}, puntos cada ${k} km aprox.).`, bills: (n, e) => `. Barras llenas: previsión día a día (${n} días); más claras: tendencia de los escenarios. En los días verdes bajar el termostato 1 °C ahorra unos ${e} € en total.`, bills0: n => `. Barras llenas: previsión día a día (${n} días); más claras: tendencia de los escenarios. No se ven días especialmente templados.` },
  de: { dir: { N: 'N', NE: 'NO', E: 'O', SE: 'SO', S: 'S', SO: 'SW', O: 'W', NO: 'NW' }, k: { calmo: 'still', laterale: 'seitlich', 'da terra': 'ablandig', 'dal mare': 'auflandig' }, from: 'aus', wind: 'Wind', windFrom: 'Wind aus', best: 'heute am besten um', feels: 'gefühlt', jacket: ', dazu eine leichte Regenjacke', rainAfter: ' · gleich danach kommt Regen: nicht überziehen', bikeWind: (d, v) => ` · Wind aus ${d} mit ${v} km/h: gegen den Wind starten, mit Rückenwind zurück`, today: 'heute', sd: 'Std.-Abw.', weight: (p, v) => `Gewicht ${p} % · Richtung ${v} · Projektion aus dem Trend der letzten Monate`, inw: n => `in etwa ${n} Wochen `, months: 'Ändert sich über Monate: ', rain: 'Regen', fc: n => ` in ${n} Tagen (100 % = Feldkapazität).`, soil: (t, a, b, c) => `Boden ${t.replace(/^./, c => c.toUpperCase())}: Welkepunkt unter ${a} %, Feldkapazität ${b} %, gesättigt um ${c} %. Die Feuchte stammt aus einem Modell mit einem mittleren Boden der Gegend und ist daher ein Richtwert. Die Aussaatschwellen sind Mindest-Richtwerte.`, block: { "sull'Atlantico": 'Blockade über dem Atlantik', "sull'Europa": 'Blockade über Europa', 'sulla Russia': 'Blockade über Russland' }, blockDays: (n, a, b) => `an ${n} Tagen, von ${a} bis ${b}`, blockEnd: '. Bei einer Blockade über Europa oder Russland kann kalte Luft nach Italien vordringen.', week: 'In der Woche', noRisk: (w, r) => `${w}: kein Gebiet mit hohem Risiko für ${r}.`, model: (a, n, b) => `Modelllauf ${a} · ${n} Stationen (Daten von ${b})`, arrows: (m, k) => `Spuren: mittlerer Wind in 10 m über 6 Stunden, Richtung, in die er weht (${m}, Punkte etwa alle ${k} km).`, bills: (n, e) => `. Volle Balken: Vorhersage Tag für Tag (${n} Tage); heller: Trend der Szenarien. An den grünen Tagen spart 1 °C weniger am Thermostat insgesamt etwa ${e} €.`, bills0: n => `. Volle Balken: Vorhersage Tag für Tag (${n} Tage); heller: Trend der Szenarien. Keine besonders milden Tage in Sicht.` },
  pt: { dir: { N: 'N', NE: 'NE', E: 'E', SE: 'SE', S: 'S', SO: 'SO', O: 'O', NO: 'NO' }, k: { calmo: 'calmo', laterale: 'lateral', 'da terra': 'de terra', 'dal mare': 'do mar' }, from: 'de', wind: 'vento', windFrom: 'vento de', best: 'hoje o melhor às', feels: 'sentidos', jacket: ', mais um casaco de chuva leve', rainAfter: ' · logo a seguir chega a chuva: não se atrase', bikeWind: (d, v) => ` · vento de ${d} a ${v} km/h: saia contra o vento e volte a favor`, today: 'hoje', sd: 'desv. pad.', weight: (p, v) => `peso ${p}% · rumo a ${v} · projeção a partir da tendência dos últimos meses`, inw: n => `daqui a cerca de ${n} semanas `, months: 'Muda ao longo de meses: ', rain: 'chuva', fc: n => ` daqui a ${n} dias (100% = capacidade de campo).`, soil: (t, a, b, c) => `Solo ${t}: emurchecimento abaixo de ${a}%, capacidade de campo ${b}%, saturado perto de ${c}%. A humidade vem de um modelo com um solo médio da zona, por isso é indicativa. Os limiares de sementeira são mínimos indicativos.`, block: { "sull'Atlantico": 'Bloqueio sobre o Atlântico', "sull'Europa": 'Bloqueio sobre a Europa', 'sulla Russia': 'Bloqueio sobre a Rússia' }, blockDays: (n, a, b) => `durante ${n} dias, de ${a} a ${b}`, blockEnd: '. Com um bloqueio sobre a Europa ou a Rússia o ar frio pode descer até Itália.', week: 'Na semana', noRisk: (w, r) => `${w}: nenhuma zona com risco elevado de ${r}.`, model: (a, n, b) => `Modelo das ${a} · ${n} estações (dados das ${b})`, arrows: (m, k) => `Rastos: vento médio a 10 m em 6 horas, para onde sopra (${m}, pontos a cada ${k} km aprox.).`, bills: (n, e) => `. Barras cheias: previsão dia a dia (${n} dias); mais claras: tendência dos cenários. Nos dias verdes baixar o termóstato 1 °C poupa cerca de ${e} € no total.`, bills0: n => `. Barras cheias: previsão dia a dia (${n} dias); mais claras: tendência dos cenários. Nenhum dia particularmente ameno à vista.` },
  nl: { dir: { N: 'N', NE: 'NO', E: 'O', SE: 'ZO', S: 'Z', SO: 'ZW', O: 'W', NO: 'NW' }, k: { calmo: 'windstil', laterale: 'zijwind', 'da terra': 'aflandig', 'dal mare': 'aanlandig' }, from: 'uit', wind: 'wind', windFrom: 'wind uit', best: 'vandaag het best om', feels: 'gevoeld', jacket: ', plus een licht regenjack', rainAfter: ' · direct daarna komt de regen: niet uitlopen', bikeWind: (d, v) => ` · wind uit ${d} met ${v} km/h: vertrek tegen de wind in, keer terug met de wind mee`, today: 'vandaag', sd: 'std.afw.', weight: (p, v) => `gewicht ${p}% · richting ${v} · projectie uit de trend van de afgelopen maanden`, inw: n => `over ongeveer ${n} weken `, months: 'Verandert over maanden: ', rain: 'regen', fc: n => ` over ${n} dagen (100% = veldcapaciteit).`, soil: (t, a, b, c) => `Bodem ${t}: verwelkingspunt onder ${a}%, veldcapaciteit ${b}%, verzadigd rond ${c}%. Het vocht komt uit een model met een gemiddelde bodem van de streek, dus het is indicatief. De zaaidrempels zijn indicatieve minima.`, block: { "sull'Atlantico": 'Blokkade boven de Atlantische Oceaan', "sull'Europa": 'Blokkade boven Europa', 'sulla Russia': 'Blokkade boven Rusland' }, blockDays: (n, a, b) => `gedurende ${n} dagen, van ${a} tot ${b}`, blockEnd: '. Met een blokkade boven Europa of Rusland kan koude lucht naar Italië afzakken.', week: 'In de week', noRisk: (w, r) => `${w}: geen gebied met hoog risico op ${r}.`, model: (a, n, b) => `Modelrun ${a} · ${n} stations (gegevens van ${b})`, arrows: (m, k) => `Sporen: gemiddelde wind op 10 m over 6 uur, richting waarheen hij waait (${m}, punten ongeveer elke ${k} km).`, bills: (n, e) => `. Volle balken: verwachting per dag (${n} dagen); lichter: trend van de scenario’s. Op de groene dagen bespaart de thermostaat 1 °C lager in totaal ongeveer € ${e}.`, bills0: n => `. Volle balken: verwachting per dag (${n} dagen); lichter: trend van de scenario’s. Geen bijzonder zachte dagen in zicht.` },
  pl: { dir: { N: 'N', NE: 'NE', E: 'E', SE: 'SE', S: 'S', SO: 'SW', O: 'W', NO: 'NW' }, k: { calmo: 'cisza', laterale: 'boczny', 'da terra': 'od lądu', 'dal mare': 'od morza' }, from: 'z', wind: 'wiatr', windFrom: 'wiatr z', best: 'dziś najlepiej o', feels: 'odczuwalnie', jacket: ', do tego lekka kurtka przeciwdeszczowa', rainAfter: ' · zaraz potem przyjdzie deszcz: nie przeciągaj', bikeWind: (d, v) => ` · wiatr z ${d}, ${v} km/h: wyruszaj pod wiatr, wracaj z wiatrem`, today: 'dziś', sd: 'odch. std.', weight: (p, v) => `waga ${p}% · w stronę ${v} · projekcja z tendencji ostatnich miesięcy`, inw: n => `za około ${n} tyg. `, months: 'Zmienia się w ciągu miesięcy: ', rain: 'deszcz', fc: n => ` za ${n} dni (100% = polowa pojemność wodna).`, soil: (t, a, b, c) => `Gleba ${t}: więdnięcie poniżej ${a}%, polowa pojemność wodna ${b}%, nasycenie około ${c}%. Wilgotność pochodzi z modelu ze średnią glebą dla okolicy, więc jest orientacyjna. Progi siewu są orientacyjnymi minimami.`, block: { "sull'Atlantico": 'Blokada nad Atlantykiem', "sull'Europa": 'Blokada nad Europą', 'sulla Russia': 'Blokada nad Rosją' }, blockDays: (n, a, b) => `przez ${n} dni, od ${a} do ${b}`, blockEnd: '. Przy blokadzie nad Europą lub Rosją zimne powietrze może napłynąć nad Włochy.', week: 'W tygodniu', noRisk: (w, r) => `${w}: brak obszarów z wysokim ryzykiem: ${r}.`, model: (a, n, b) => `Przebieg modelu ${a} · ${n} stacji (dane z ${b})`, arrows: (m, k) => `Smugi: średni wiatr na 10 m w ciągu 6 godzin, kierunek, w którym wieje (${m}, punkty co około ${k} km).`, bills: (n, e) => `. Pełne słupki: prognoza dzień po dniu (${n} dni); jaśniejsze: tendencja scenariuszy. W zielone dni obniżenie termostatu o 1 °C oszczędza łącznie około ${e} €.`, bills0: n => `. Pełne słupki: prognoza dzień po dniu (${n} dni); jaśniejsze: tendencja scenariuszy. Brak szczególnie łagodnych dni w zasięgu prognozy.` } };
const RX7 = W => { const T_ = x => (TRD()[x] || TRD()[x.replace(/^./, c => c.toUpperCase())] || x), lc = x => LANG === 'de' ? x : x.replace(/^./, c => c.toLowerCase());
  return [
  [/^vento da (\d+)°$/, (m, a) => `${W.windFrom} ${a}°`],
  [/^oggi il meglio alle (\d+)$/, (m, a) => `${W.best} ${a}`],
  [/^ · (\d+) s · da (N|NE|E|SE|S|SO|O|NO) · vento (\d+) km\/h (calmo|laterale|da terra|dal mare)$/, (m, p, d, v, k) => ` · ${p} s · ${W.from} ${W.dir[d]} · ${W.wind} ${v} km/h ${W.k[k]}`],
  [/^ \((-?\d+)° percepiti\): (.+?)(, più una giacca antipioggia leggera)?(?: · vento da (\S+) a (\d+) km\/h: parti controvento, torni a favore)?( · subito dopo arriva la pioggia: non sforare)?\.$/, (m, t, w, j, d, v, r) => ` (${t}° ${W.feels}): ${T_(w)}${j ? W.jacket : ''}${d ? W.bikeWind(W.dir[d] || d, v) : ''}${r ? W.rainAfter : ''}.`],
  [/^oggi ([+−]?[\d,]+) (dev\. std|m\/s|K·m\/s)$/, (m, a, u) => `${W.today} ${a} ${u === 'dev. std' ? W.sd : u}`],
  [/^peso (\d+)% · verso ([+−]?[\d,]+) · proiezione dalla tendenza degli ultimi mesi$/, (m, p, v) => W.weight(p, v)],
  [/^Cambia nel giro di mesi: tra (\d+) settimane circa $/, (m, n) => W.months + W.inw(n)],
  [/^( · )?tra (\d+) settimane circa $/, (m, a, n) => (a || '') + W.inw(n)],
  [/^pioggia (\d+) mm$/, (m, a) => `${W.rain} ${a} mm`],
  [/^ tra (\d+) giorni \(100% = capacità di campo\)\.$/, (m, n) => W.fc(n)],
  [/^Terreno (.+?): appassimento sotto il (\d+)%, capacità di campo (\d+)%, saturo verso il (\d+)%\. L'umidità viene da un modello con un suolo medio della zona, quindi è indicativa\. Le soglie di semina sono minime indicative\.$/, (m, t, a, b, c) => W.soil(lc(T_(t)), a, b, c)],
  [/^(Blocco .+?)\. Con un blocco sull'Europa o sulla Russia l'aria fredda può scendere verso l'Italia\.$/, (m, a) => a.split('; ').map((x, i) => x.replace(/^[Bb]locco (sull'Atlantico|sull'Europa|sulla Russia) (?:in (\d+) giorni, da (.+?) a (.+)|(.+))$/, (q, w, n, d1, d2, d) => (i && LANG !== 'de' ? lc(W.block[w]) : W.block[w]) + ' ' + (n ? W.blockDays(n, d1, d2) : d))).join('; ') + W.blockEnd],
  [/^Nella settimana (.+?): nessuna zona con rischio elevato di (.+)\.$/, (m, w, r) => W.noRisk(W.week + ' ' + w.replace(MONTH_RE, x => TRD()[x] || x), lc(T_(r)))],
  [/^(pioggia|vento|freddo|caldo|neve|gelo|polveri sottili|temporali|nebbia|ghiaccio)(, (pioggia|vento|freddo|caldo|neve|gelo|polveri sottili|temporali|nebbia|ghiaccio))+$/, m => m.split(', ').map(x => TRD()[x] || x).join(', ')],
  [/^(Oggi|Domani|[^:]+): nessuna zona con rischio elevato di (.+)\.$/, (m, w, r) => W.noRisk(T_(w), lc(T_(r)))],
  [/^Modello delle (\S+) · (\d+) stazioni \(dati delle (\S+)\)$/, (m, a, n, b) => W.model(a, n, b)],
  [/^(?:Frecce|Scie): vento medio a 10 m nelle 6 ore, verso dove soffia \((.+), punti ogni (\d+) km circa\)\.$/, (m, a, k) => W.arrows(a, k)],
  [/^\. Barre piene: previsione giorno per giorno \((\d+) giorni\); più chiare: tendenza degli scenari\. Nei giorni verdi abbassare il termostato di 1 °C fa risparmiare circa (.+?) € in tutto\.$/, (m, n, e) => W.bills(n, e)],
  [/^\. Barre piene: previsione giorno per giorno \((\d+) giorni\); più chiare: tendenza degli scenari\. Nessun giorno particolarmente mite in vista\.$/, (m, n) => W.bills0(n)]]; };
const RX7L = {}; const rx7 = () => RX7L[LANG] || (RX7L[LANG] = RX7W[LANG] ? RX7(RX7W[LANG]) : []);
function trLang(t) {
  // km/h -> mph only after the lookup: the dictionaries are keyed on the Italian text in km/h
  const D_ = TRD(); let k = t.trim(); if (D_[k]) return MPH() ? toMph(t.replace(k, D_[k])) : t.replace(k, D_[k]);
  for (const [r, f] of rx7()) if (r.test(t)) { t = t.replace(r, f); return MPH() ? toMph(t) : t; }
  for (const [r, f] of (LANG === 'en' ? EN_RX : XRX[LANG] || [])) t = t.replace(r, f);
  k = t.trim(); if (D_[k]) { t = t.replace(k, D_[k]); return MPH() ? toMph(t) : t; }
  t = t.replace(phrRe(), m => D_[m] || m).replace(MONTH_RE, m => D_[m] || m);
  if (MPH()) t = toMph(t);
  return LANG === 'en' ? t.replace(/(\d),(\d)/g, '$1.$2') : t;
}
window.TUT_EN = [
  ['👋', 'Welcome aboard! A quick tour, we promise', 'Each step opens the right section behind this card: do have a peek while you read. If you get lost, the tour lives in More › Tutorial.', 'home', ''],
  ['🏠', 'Today\'s weather, no beating about the bush', 'At the top of Home is your place: now, today, tomorrow and the day after. Tap it and we\'ll walk you through hour by hour and the next 14 days.', 'home', 'b'],
  ['💬', 'A simple question? Do ask', 'In Quick questions tap "Do I need an umbrella?" or "What should I wear?": we answer like a friend who knows a thing or two. Or write to us in the 💬 chat, bottom right.', 'home', 'b'],
  ['📍', 'The whole world, at your fingertips', 'In Places type a name: from the tiniest village to Tokyo, each with its little flag. Tap ☆ to keep it among your favourites.', 'citta', 'b'],
  ['🗺️', 'Maps that explain themselves', 'In Maps you\'ll find rain and snow for the next 3 days, 10-day charts, the weeks after and the risks. Above each map there\'s a sentence "In plain words"; tap a point to read its value.', 'mappe', ''],
  ['🌧', 'Now, live', 'Temperatures measured this very minute and the radar: where it\'s raining now and where it will in the next hour. Umbrella or not, sorted in a jiffy.', 'adesso', 'b'],
  ['🥾', 'Weather for what you love doing', 'In Outdoor: mountains and huts, ski runs, sea, surf, running, cycling and fields. The sky, tailored to your day.', 'outdoor', 'b'],
  ['📈', 'A glance at the coming weeks', 'In Trends see whether the coming weeks will be warmer, colder or wetter than usual. Probabilities, not promises: the sky always has the final say.', 'mv', ''],
  ['🔤', 'Odd words? Tap them', 'Technical words with a dotted underline (freezing level, isobars, NAO…) explain themselves in two lines with a tap. Notes for the curious are in "ℹ How it\'s made".', 'montagna', 'b'],
  ['⚙️', 'Made to measure for you', 'In Settings change your place, your interests and notifications whenever you like. Over to you now: clear skies! ☀', 'impostazioni', '']
];
