// Notifications for a saved trip ("Avvisami per questo viaggio"), sent with the app closed.
// OFF unless data/config.json has "tripPush": true (or, for a trial started by hand, the environment has TRIP_PUSH_FORCE=1). Meant to run every 10-15 minutes (see .github/workflows/trip_push.yml and docs/viaggio-avvisi.md).
//
// What it does at each run, for every saved trip (table trip_subs, see docs/viaggi.sql):
//   - the evening before the departure (18-21, local time of the trip): one message about the road of tomorrow;
//   - about one hour before the departure: one message, with a better hour of departure when there is one;
//   - during the trip: only when a danger (level 2) is forecast at a point the vehicle reaches in 30-60 minutes.
// At most 4 messages per trip, never twice for the same hazard, and if the forecast cannot be read it says so once and then stays silent.
// The hazards are computed by the app's own rules: the lines between "@trip-core:start" and "@trip-core:end" of index.html are loaded here as they are
// (thresholds TV_ICE, TV_VEH, TV_SUN, TV_ADV and the functions tvPlan, tvRisk, tvExpo). Nothing is copied by hand.
// The passing times are the planned ones (or shifted by "Sono partito ora"): there is no position of the phone here.
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
export const LIMITS = { max: 4, eve: [18, 21], pre: [45, 75], ahead: [30, 60], minLeadEve: 3 * 3600e3, better: [30, 180, 30] };   // messages per trip; hours of the evening message; minutes before departure; minutes ahead for a danger; later departures tried (from, to, step in minutes)

// ---- the app's rules, loaded from index.html
export function loadCore(html) {
  const a = html.indexOf('// @trip-core:start'), b = html.indexOf('// @trip-core:end');
  if (a < 0 || b < a) throw new Error('index.html: the markers @trip-core:start / @trip-core:end are missing');
  const ctx = vm.createContext({ LANG: 'it', TRD: () => ({}), TV: { veh: 'auto' }, tvTO: () => ({}), fetch: () => Promise.reject(new Error('no network in the rules')), Math, Date, console });
  const C = vm.runInContext(html.slice(a, b) + '\n;({ TV_WXQ, TV_VEH, TV_ADV, TV_HZ, tvPlan, tvExpo, tvHz, tvRisk, setVeh: v => { TV.veh = TV_VEH[v] ? v : "auto"; } })', ctx);
  for (const k of ['TV_WXQ', 'TV_VEH', 'TV_ADV', 'TV_HZ', 'tvPlan', 'tvExpo', 'tvHz']) if (!C[k]) throw new Error('index.html: ' + k + ' not found between the markers');
  return C;
}
// ---- words: the names of the hazards come from the app (Italian) and from its dictionaries; the sentences of the messages are here
const LANGS = ['it', 'en', 'fr', 'es', 'de', 'pt', 'nl', 'pl', 'sv', 'no', 'da', 'ro', 'el', 'cs', 'hr', 'hu', 'tr', 'uk', 'fi', 'sk'];
const MSG = {
  it: { title: 'Foreclime · il tuo viaggio', eveOk: '🌙 Domani {a} → {b}: niente di importante lungo la strada.', eveHz: '🌙 Domani {a} → {b}: {haz} verso {town} intorno alle {t}. Guarda Foreclime prima di partire.', preOk: '🚗 Tra circa un\'ora parti per {b}: niente di importante lungo la strada.', preHz: '🚗 Tra circa un\'ora parti per {b}: {haz} verso {town} intorno alle {t}.', better: ' Partendo verso le {t2} lo eviti.', now: '⚠ Tra circa {min} min: {haz} verso {town}. Rallenta o fermati prima in un luogo sicuro.', nodata: 'Foreclime non riesce ad aggiornare il meteo del tuo viaggio. Controlla le condizioni prima di partire.' },
  en: { title: 'Foreclime · your trip', eveOk: '🌙 Tomorrow {a} → {b}: nothing important along the road.', eveHz: '🌙 Tomorrow {a} → {b}: {haz} near {town} around {t}. Check Foreclime before leaving.', preOk: '🚗 In about an hour you leave for {b}: nothing important along the road.', preHz: '🚗 In about an hour you leave for {b}: {haz} near {town} around {t}.', better: ' Leaving around {t2} avoids it.', now: '⚠ In about {min} min: {haz} near {town}. Slow down or stop before it in a safe place.', nodata: 'Foreclime cannot update the weather of your trip. Check the conditions before leaving.' },
  fr: { title: 'Foreclime · ton trajet', eveOk: '🌙 Demain {a} → {b} : rien d\'important sur la route.', eveHz: '🌙 Demain {a} → {b} : {haz} vers {town} autour de {t}. Regarde Foreclime avant de partir.', preOk: '🚗 Dans environ une heure tu pars pour {b} : rien d\'important sur la route.', preHz: '🚗 Dans environ une heure tu pars pour {b} : {haz} vers {town} autour de {t}.', better: ' En partant vers {t2}, tu l\'évites.', now: '⚠ Dans environ {min} min : {haz} vers {town}. Ralentis ou arrête-toi avant, dans un endroit sûr.', nodata: 'Foreclime n\'arrive pas à mettre à jour la météo de ton trajet. Vérifie les conditions avant de partir.' },
  es: { title: 'Foreclime · tu viaje', eveOk: '🌙 Mañana {a} → {b}: nada importante en la carretera.', eveHz: '🌙 Mañana {a} → {b}: {haz} hacia {town} sobre las {t}. Mira Foreclime antes de salir.', preOk: '🚗 En una hora más o menos sales hacia {b}: nada importante en la carretera.', preHz: '🚗 En una hora más o menos sales hacia {b}: {haz} hacia {town} sobre las {t}.', better: ' Saliendo sobre las {t2} lo evitas.', now: '⚠ En unos {min} min: {haz} hacia {town}. Reduce la velocidad o para antes en un lugar seguro.', nodata: 'Foreclime no consigue actualizar el tiempo de tu viaje. Comprueba las condiciones antes de salir.' },
  de: { title: 'Foreclime · deine Fahrt', eveOk: '🌙 Morgen {a} → {b}: nichts Wichtiges auf der Strecke.', eveHz: '🌙 Morgen {a} → {b}: {haz} bei {town} gegen {t}. Schau vor der Abfahrt in Foreclime.', preOk: '🚗 In etwa einer Stunde fährst du nach {b}: nichts Wichtiges auf der Strecke.', preHz: '🚗 In etwa einer Stunde fährst du nach {b}: {haz} bei {town} gegen {t}.', better: ' Mit Abfahrt gegen {t2} vermeidest du es.', now: '⚠ In etwa {min} Min.: {haz} bei {town}. Fahr langsamer oder halte vorher an einem sicheren Ort.', nodata: 'Foreclime kann das Wetter deiner Fahrt nicht aktualisieren. Prüfe die Bedingungen vor der Abfahrt.' },
  pt: { title: 'Foreclime · a tua viagem', eveOk: '🌙 Amanhã {a} → {b}: nada de importante na estrada.', eveHz: '🌙 Amanhã {a} → {b}: {haz} perto de {town} por volta das {t}. Vê a Foreclime antes de partir.', preOk: '🚗 Daqui a cerca de uma hora partes para {b}: nada de importante na estrada.', preHz: '🚗 Daqui a cerca de uma hora partes para {b}: {haz} perto de {town} por volta das {t}.', better: ' Partindo por volta das {t2} evitas isso.', now: '⚠ Daqui a cerca de {min} min: {haz} perto de {town}. Abranda ou para antes num lugar seguro.', nodata: 'A Foreclime não consegue atualizar o tempo da tua viagem. Verifica as condições antes de partir.' },
  nl: { title: 'Foreclime · je reis', eveOk: '🌙 Morgen {a} → {b}: niets belangrijks onderweg.', eveHz: '🌙 Morgen {a} → {b}: {haz} bij {town} rond {t}. Kijk in Foreclime voor je vertrekt.', preOk: '🚗 Over ongeveer een uur vertrek je naar {b}: niets belangrijks onderweg.', preHz: '🚗 Over ongeveer een uur vertrek je naar {b}: {haz} bij {town} rond {t}.', better: ' Als je rond {t2} vertrekt, vermijd je het.', now: '⚠ Over ongeveer {min} min: {haz} bij {town}. Rijd langzamer of stop ervoor op een veilige plek.', nodata: 'Foreclime kan het weer van je reis niet bijwerken. Controleer de omstandigheden voor je vertrekt.' },
  pl: { title: 'Foreclime · twoja podróż', eveOk: '🌙 Jutro {a} → {b}: nic ważnego na trasie.', eveHz: '🌙 Jutro {a} → {b}: {haz} w okolicy {town} około {t}. Zajrzyj do Foreclime przed wyjazdem.', preOk: '🚗 Za około godzinę wyjeżdżasz do {b}: nic ważnego na trasie.', preHz: '🚗 Za około godzinę wyjeżdżasz do {b}: {haz} w okolicy {town} około {t}.', better: ' Wyjeżdżając około {t2}, unikniesz tego.', now: '⚠ Za około {min} min: {haz} w okolicy {town}. Zwolnij albo zatrzymaj się wcześniej w bezpiecznym miejscu.', nodata: 'Foreclime nie może zaktualizować pogody dla twojej podróży. Sprawdź warunki przed wyjazdem.' },
  sv: { title: 'Foreclime · din resa', eveOk: '🌙 I morgon {a} → {b}: inget av vikt längs vägen.', eveHz: '🌙 I morgon {a} → {b}: {haz} nära {town} omkring kl. {t}. Titta i Foreclime innan du åker.', preOk: '🚗 Om ungefär en timme åker du till {b}: inget av vikt längs vägen.', preHz: '🚗 Om ungefär en timme åker du till {b}: {haz} nära {town} omkring kl. {t}.', better: ' Om du åker omkring kl. {t2} undviker du det.', now: '⚠ Om cirka {min} min: {haz} nära {town}. Sakta ner eller stanna innan på en säker plats.', nodata: 'Foreclime kan inte uppdatera vädret för din resa. Kontrollera förhållandena innan du åker.' },
  no: { title: 'Foreclime · reisen din', eveOk: '🌙 I morgen {a} → {b}: ingenting viktig langs veien.', eveHz: '🌙 I morgen {a} → {b}: {haz} nær {town} rundt kl. {t}. Se i Foreclime før du drar.', preOk: '🚗 Om omtrent en time drar du til {b}: ingenting viktig langs veien.', preHz: '🚗 Om omtrent en time drar du til {b}: {haz} nær {town} rundt kl. {t}.', better: ' Drar du rundt kl. {t2}, unngår du det.', now: '⚠ Om omtrent {min} min: {haz} nær {town}. Senk farten eller stopp før på et trygt sted.', nodata: 'Foreclime får ikke oppdatert været for reisen din. Sjekk forholdene før du drar.' },
  da: { title: 'Foreclime · din rejse', eveOk: '🌙 I morgen {a} → {b}: intet vigtigt langs vejen.', eveHz: '🌙 I morgen {a} → {b}: {haz} nær {town} omkring kl. {t}. Se i Foreclime, før du kører.', preOk: '🚗 Om cirka en time kører du til {b}: intet vigtigt langs vejen.', preHz: '🚗 Om cirka en time kører du til {b}: {haz} nær {town} omkring kl. {t}.', better: ' Kører du omkring kl. {t2}, undgår du det.', now: '⚠ Om cirka {min} min: {haz} nær {town}. Sæt farten ned, eller stop inden på et sikkert sted.', nodata: 'Foreclime kan ikke opdatere vejret for din rejse. Tjek forholdene, før du kører.' },
  ro: { title: 'Foreclime · călătoria ta', eveOk: '🌙 Mâine {a} → {b}: nimic important pe drum.', eveHz: '🌙 Mâine {a} → {b}: {haz} lângă {town} în jurul orei {t}. Uită-te în Foreclime înainte de plecare.', preOk: '🚗 Peste circa o oră pleci spre {b}: nimic important pe drum.', preHz: '🚗 Peste circa o oră pleci spre {b}: {haz} lângă {town} în jurul orei {t}.', better: ' Dacă pleci în jurul orei {t2}, eviți asta.', now: '⚠ Peste circa {min} min: {haz} lângă {town}. Încetinește sau oprește-te înainte într-un loc sigur.', nodata: 'Foreclime nu poate actualiza vremea pentru călătoria ta. Verifică condițiile înainte de plecare.' },
  el: { title: 'Foreclime · το ταξίδι σου', eveOk: '🌙 Αύριο {a} → {b}: τίποτα σημαντικό στον δρόμο.', eveHz: '🌙 Αύριο {a} → {b}: {haz} κοντά σε {town} γύρω στις {t}. Δες το Foreclime πριν ξεκινήσεις.', preOk: '🚗 Σε περίπου μία ώρα φεύγεις για {b}: τίποτα σημαντικό στον δρόμο.', preHz: '🚗 Σε περίπου μία ώρα φεύγεις για {b}: {haz} κοντά σε {town} γύρω στις {t}.', better: ' Αν φύγεις γύρω στις {t2} το αποφεύγεις.', now: '⚠ Σε περίπου {min} λεπτά: {haz} κοντά σε {town}. Κόψε ταχύτητα ή σταμάτα πριν σε ασφαλές σημείο.', nodata: 'Το Foreclime δεν μπορεί να ενημερώσει τον καιρό για το ταξίδι σου. Έλεγξε τις συνθήκες πριν ξεκινήσεις.' },
  cs: { title: 'Foreclime · tvá cesta', eveOk: '🌙 Zítra {a} → {b}: na silnici nic významného.', eveHz: '🌙 Zítra {a} → {b}: {haz}, {town}, kolem {t}. Než vyrazíš, podívej se do Foreclime.', preOk: '🚗 Asi za hodinu vyrážíš, cíl {b}: na silnici nic významného.', preHz: '🚗 Asi za hodinu vyrážíš, cíl {b}: {haz}, {town}, kolem {t}.', better: ' Vyjedeš-li kolem {t2}, vyhneš se tomu.', now: '⚠ Asi za {min} min: {haz}, {town}. Zpomal nebo předtím zastav na bezpečném místě.', nodata: 'Foreclime nemůže aktualizovat počasí pro tvou cestu. Před odjezdem zkontroluj podmínky.' },
  hr: { title: 'Foreclime · tvoje putovanje', eveOk: '🌙 Sutra {a} → {b}: ništa važno na cesti.', eveHz: '🌙 Sutra {a} → {b}: {haz}, {town}, oko {t}. Pogledaj Foreclime prije polaska.', preOk: '🚗 Za otprilike sat krećeš, odredište {b}: ništa važno na cesti.', preHz: '🚗 Za otprilike sat krećeš, odredište {b}: {haz}, {town}, oko {t}.', better: ' Ako kreneš oko {t2}, to izbjegavaš.', now: '⚠ Za oko {min} min: {haz}, {town}. Uspori ili prije toga stani na sigurnom mjestu.', nodata: 'Foreclime ne može ažurirati vrijeme za tvoje putovanje. Provjeri uvjete prije polaska.' },
  hu: { title: 'Foreclime · az utazásod', eveOk: '🌙 Holnap {a} → {b}: semmi jelentős az úton.', eveHz: '🌙 Holnap {a} → {b}: {haz}, {town}, kb. {t}. Indulás előtt nézd meg a Foreclime-ot.', preOk: '🚗 Kb. egy óra múlva indulsz, úti cél {b}: semmi jelentős az úton.', preHz: '🚗 Kb. egy óra múlva indulsz, úti cél {b}: {haz}, {town}, kb. {t}.', better: ' Ha kb. {t2} indulsz, elkerülöd.', now: '⚠ Kb. {min} perc múlva: {haz}, {town}. Lassíts, vagy állj meg előtte biztonságos helyen.', nodata: 'A Foreclime nem tudja frissíteni az utazásod időjárását. Indulás előtt ellenőrizd a körülményeket.' },
  tr: { title: 'Foreclime · yolculuğun', eveOk: '🌙 Yarın {a} → {b}: yolda önemli bir şey yok.', eveHz: '🌙 Yarın {a} → {b}: {haz}, {town}, yaklaşık {t}. Çıkmadan önce Foreclime\'a bak.', preOk: '🚗 Yaklaşık bir saat sonra çıkıyorsun, varış {b}: yolda önemli bir şey yok.', preHz: '🚗 Yaklaşık bir saat sonra çıkıyorsun, varış {b}: {haz}, {town}, yaklaşık {t}.', better: ' {t2} civarında çıkarsan bundan kaçınırsın.', now: '⚠ Yaklaşık {min} dk sonra: {haz}, {town}. Yavaşla veya öncesinde güvenli bir yerde dur.', nodata: 'Foreclime yolculuğunun havasını güncelleyemiyor. Çıkmadan önce koşulları kontrol et.' },
  sk: { title: 'Foreclime · tvoja cesta', eveOk: '🌙 Zajtra {a} → {b}: na ceste nič významné.', eveHz: '🌙 Zajtra {a} → {b}: {haz}, {town}, okolo {t}. Skôr než vyrazíš, pozri sa do Foreclime.', preOk: '🚗 Asi o hodinu vyrážaš, cieľ {b}: na ceste nič významné.', preHz: '🚗 Asi o hodinu vyrážaš, cieľ {b}: {haz}, {town}, okolo {t}.', better: ' Ak vyrazíš okolo {t2}, vyhneš sa tomu.', now: '⚠ Asi o {min} min: {haz}, {town}. Spomaľ alebo predtým zastav na bezpečnom mieste.', nodata: 'Foreclime nemôže aktualizovať počasie pre tvoju cestu. Pred odchodom skontroluj podmienky.' },
  fi: { title: 'Foreclime · matkasi', eveOk: '🌙 Huomenna {a} → {b}: tiellä ei mitään vakavaa.', eveHz: '🌙 Huomenna {a} → {b}: {haz}, {town}, noin klo {t}. Katso Foreclime ennen lähtöä.', preOk: '🚗 Lähdet noin tunnin kuluttua, määränpää {b}: tiellä ei mitään vakavaa.', preHz: '🚗 Lähdet noin tunnin kuluttua, määränpää {b}: {haz}, {town}, noin klo {t}.', better: ' Jos lähdet noin klo {t2}, vältät sen.', now: '⚠ Noin {min} minuutin kuluttua: {haz}, {town}. Hidasta tai pysähdy sitä ennen turvalliseen paikkaan.', nodata: 'Foreclime ei pysty päivittämään matkasi säätä. Tarkista olosuhteet ennen lähtöä.' },
  uk: { title: 'Foreclime · твоя поїздка', eveOk: '🌙 Завтра {a} → {b}: на дорозі нічого серйозного.', eveHz: '🌙 Завтра {a} → {b}: {haz}, {town}, близько {t}. Перед виїздом переглянь Foreclime.', preOk: '🚗 Приблизно за годину вирушаєш, напрямок {b}: на дорозі нічого серйозного.', preHz: '🚗 Приблизно за годину вирушаєш, напрямок {b}: {haz}, {town}, близько {t}.', better: ' Якщо виїхати близько {t2}, цього можна уникнути.', now: '⚠ Приблизно за {min} хв: {haz}, {town}. Зменш швидкість або зупинись раніше в безпечному місці.', nodata: 'Foreclime не може оновити погоду для твоєї поїздки. Перед виїздом перевір умови.' } };
const fill = (s, v) => s.replace(/\{(\w+)\}/g, (m, k) => v[k] != null ? v[k] : '');
export function makeWords(html, dictDir) {   // translate(lang, italian text): from data/i18n/<lang>.json
  const D = {}; for (const l of LANGS) { if (l === 'it') continue; try { D[l] = JSON.parse(fs.readFileSync(path.join(dictDir, l + '.json'), 'utf8')); } catch (e) { D[l] = {}; } }
  const deep = (o, s) => { if (!o || typeof o !== 'object') return null; if (typeof o[s] === 'string') return o[s]; for (const k in o) { const r = typeof o[k] === 'object' ? deep(o[k], s) : null; if (r) return r; } return null; };
  return (lang, s) => lang === 'it' ? s : deep(D[lang], s) || s;
}
// ---- time in the zone of the trip
const zone = tz => { try { new Intl.DateTimeFormat('en', { timeZone: tz }); return tz; } catch (e) { return 'Europe/Rome'; } };
const local = (ms, tz) => { const p = Object.fromEntries(new Intl.DateTimeFormat('en-GB', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).formatToParts(new Date(ms)).map(x => [x.type, x.value])); return { day: `${p.year}-${p.month}-${p.day}`, h: +p.hour, hm: `${p.hour}:${p.minute}` }; };
const nextDay = d => { const x = new Date(d + 'T12:00:00Z'); x.setUTCDate(x.getUTCDate() + 1); return x.toISOString().slice(0, 10); };
const round10 = ms => Math.round(ms / 6e5) * 6e5;

// ---- one run. A: { now (ms), db, wx, push, core, words, log }.
//   db:   { list(): rows, patch(id, fields), remove(id), purge(nowISO) }
//   wx:   async (points [[lat, lon], ...]) -> [{ hourly }] in the same order, or null
//   push: async (row, payload) -> 'ok' | 'gone' | 'fail'
export async function runOnce(A) {
  const { now, db, wx, push, core, words } = A, log = A.log || (() => {}), out = { sent: [], wxPoints: 0, wxCalls: 0, removed: 0, skipped: 0 }, cache = new Map();
  out.removed += (await db.purge(new Date(now).toISOString())) || 0;
  const weather = async P => { const need = P.filter(p => !cache.has(p[0] + ',' + p[1])); if (need.length) { out.wxCalls++; out.wxPoints += need.length; let J = null; try { J = await wx(need); } catch (e) { J = null; } if (!J || J.length !== need.length) return null; need.forEach((p, i) => cache.set(p[0] + ',' + p[1], J[i])); }
    const L = P.map(p => cache.get(p[0] + ',' + p[1])); return L.every(x => x && x.hourly && x.hourly.time && x.hourly.time.length) ? L : null; };
  for (const row of await db.list()) {
    const S = Object.assign({ n: 0, tags: [], hz: [] }, row.sent || {}), tz = zone(row.tz), lang = LANGS.includes(row.lang) ? row.lang : 'it', M = MSG[lang], pts = row.pts || [];
    if (S.n >= LIMITS.max || pts.length < 2) { out.skipped++; continue; }
    const dep = Date.parse(row.dep), sh = Math.max(-180, Math.min(720, +row.shift_min || 0)) * 6e4, t0 = (row.started ? Date.parse(row.started) : dep) + sh,   /* sh: the delay in minutes sent by the phone when the app is open (never the position) */ end = t0 + row.dur * 1000, lead = t0 - now, ln = local(now, tz), ld = local(dep, tz);
    let stage = null;
    if (!row.started && !S.tags.includes('eve') && nextDay(ln.day) === ld.day && ln.h >= LIMITS.eve[0] && ln.h < LIMITS.eve[1] && lead > LIMITS.minLeadEve) stage = 'eve';
    else if (!row.started && !S.tags.includes('pre') && lead >= LIMITS.pre[0] * 6e4 && lead <= LIMITS.pre[1] * 6e4) stage = 'pre';
    else if (now >= t0 && now < end) stage = 'now';
    if (!stage) { out.skipped++; continue; }
    // the points to look at: all of them before leaving; during the trip only those reached in 30-60 minutes
    const I = pts.map((p, i) => i).filter(i => stage !== 'now' || (t0 + pts[i][2] * 1000 - now >= LIMITS.ahead[0] * 6e4 && t0 + pts[i][2] * 1000 - now <= LIMITS.ahead[1] * 6e4));
    if (!I.length) { out.skipped++; continue; }
    const give = async (tag, body, hz) => { const r = await push(row, { title: M.title, body, tag: 'trip-' + tag, url: './#viaggio' });
      if (r === 'gone') { await db.remove(row.id); out.removed++; log('subscription gone: trip removed'); return false; }
      if (r !== 'ok') { log('push failed'); return false; }
      S.n++; S.tags.push(tag); (hz || []).forEach(h => { if (!S.hz.includes(h)) S.hz.push(h); }); await db.patch(row.id, { sent: S }); out.sent.push({ id: row.id, stage, tag, body }); return true; };
    const L = await weather(I.map(i => [pts[i][0], pts[i][1]]));
    if (!L) { if (!S.tags.includes('nodata')) await give('nodata', M.nodata, null); else out.skipped++; continue; }   // said once, then silence
    core.setVeh(row.veh);
    const r = { S: I.map((x, k) => k), C: I.map(i => [pts[i][1], pts[i][0]]), cd: I.map(i => pts[i][3]), ct: I.map(i => pts[i][2]), tun: [] }, plan = t => core.tvPlan(r, L, t, []), P0 = plan(t0).pts, e0 = core.tvExpo(r, P0);
    const name = k => pts[I[k]][4] || `km ${Math.round(pts[I[k]][3])}`, hzName = (h, lv) => words(lang, core.tvHz(h, lv)), hm = ms => local(round10(ms), tz).hm;
    if (stage === 'now') {   // a danger (level 2) not yet told, at a point reached in 30-60 minutes: the nearest one
      let hit = null; P0.forEach((p, k) => p.A.forEach(([l, , key]) => { if (l === 2 && key && !S.hz.includes(key) && !hit) hit = { k, key, t: p.t }; }));
      if (!hit) { out.skipped++; continue; }
      const told = []; P0[hit.k].A.forEach(([l, , key]) => { if (l === 2 && key) told.push(key); });   // the dangers at that same place are one message: a storm with heavy rain is told once
      await give('now-' + hit.key, fill(M.now, { min: Math.round((hit.t - now) / 3e5) * 5, haz: hzName(hit.key, 2), town: name(hit.k) }), told); continue; }
    // before leaving: the hazard that weighs most (level first, then weighted km), with its place and hour
    const top = Object.entries(e0.by).sort((x, y) => y[1].lv - x[1].lv || y[1].w - x[1].w)[0], a = pts[0][4] || '', b = pts[pts.length - 1][4] || '';
    if (!top) { await give(stage, fill(stage === 'eve' ? M.eveOk : M.preOk, { a, b }), null); continue; }
    const [key, e] = top; let body = fill(stage === 'eve' ? M.eveHz : M.preHz, { a, b, haz: hzName(key, e.lv), town: name(e.k0), t: hm(P0[e.k0].t) });
    if (stage === 'pre' && e0.lv === 2) {   // a later departure that takes the danger away (same rule as the app: nothing at level 2 left, and the weighted exposure at most TV_ADV.dropWait of before)
      const end1 = L[0].hourly.time[L[0].hourly.time.length - 1] * 1000;
      for (let d = LIMITS.better[0]; d <= LIMITS.better[1]; d += LIMITS.better[2]) { const t = t0 + d * 6e4; if (t + row.dur * 1000 > end1) break; const e2 = core.tvExpo(r, plan(t).pts); if (e2.lv < 2 && e2.W <= e0.W * core.TV_ADV.dropWait) { body += fill(M.better, { t2: hm(t) }); break; } } }
    await give(stage, body, null);
  }
  return out;
}

// ---- the real world: Supabase (service key), Open-Meteo, Web Push. Only used when the file is run directly.
async function main() {
  const cfg = JSON.parse(fs.readFileSync(path.join(ROOT, 'data', 'config.json'), 'utf8')), URL_ = (cfg.supaUrl || '').replace(/\/$/, ''), KEY = process.env.SUPABASE_SERVICE_KEY || '', VPRIV = process.env.VAPID_PRIVATE_KEY || '', log = (...a) => console.log('[trip-push]', ...a);
  if (cfg.tripPush !== true && process.env.TRIP_PUSH_FORCE !== '1') { log('spento (data/config.json: tripPush non è true): niente da fare'); return; }   // TRIP_PUSH_FORCE=1: a trial run started by hand, before switching it on for everybody
  if (!(URL_ && KEY && VPRIV && cfg.vapidPublic)) { log('non configurato: niente da fare'); return; }
  const html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8'), core = loadCore(html), words = makeWords(html, path.join(ROOT, 'data', 'i18n'));
  const H = { apikey: KEY, 'Content-Type': 'application/json', ...(KEY.startsWith('eyJ') ? { Authorization: 'Bearer ' + KEY } : {}) };
  const rest = async (p, method = 'GET', body, extra) => { const r = await fetch(`${URL_}/rest/v1/${p}`, { method, headers: { ...H, ...(extra || {}) }, body: body === undefined ? undefined : JSON.stringify(body) }); if (!r.ok) throw new Error('db ' + r.status); const t = await r.text(); return t ? JSON.parse(t) : null; };
  const db = { list: () => rest('trip_subs?select=id,sub,pts,dep,started,shift_min,dur,veh,lang,tz,sent'), patch: (id, f) => rest('trip_subs?id=eq.' + id, 'PATCH', f, { Prefer: 'return=minimal' }), remove: id => rest('trip_subs?id=eq.' + id, 'DELETE'),
    purge: async iso => { const r = await rest('trip_subs?expires_at=lt.' + encodeURIComponent(iso), 'DELETE', undefined, { Prefer: 'return=representation' }); return (r || []).length; } };
  const wx = async P => { const r = await fetch(`https://api.open-meteo.com/v1/forecast?latitude=${P.map(p => p[0]).join(',')}&longitude=${P.map(p => p[1]).join(',')}&${core.TV_WXQ}&forecast_days=3`); if (!r.ok) return null; const j = await r.json(); return Array.isArray(j) ? j : [j]; };
  const webpush = (await import('web-push')).default; webpush.setVapidDetails('mailto:noreply@github.com', cfg.vapidPublic, VPRIV);
  const push = async (row, payload) => { try { await webpush.sendNotification(row.sub, JSON.stringify(payload), { TTL: 1800, urgency: 'high' }); return 'ok'; } catch (e) { return e && (e.statusCode === 404 || e.statusCode === 410) ? 'gone' : 'fail'; } };
  const o = await runOnce({ now: Date.now(), db, wx, push, core, words, log });
  log('messaggi inviati', o.sent.length, '· viaggi rimossi', o.removed, '· punti meteo chiesti', o.wxPoints, 'in', o.wxCalls, 'richieste');   // never the text of a message or a place in the log
}
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main().catch(e => { console.error('[trip-push] errore', e.message); process.exit(1); });
