// Tests of tools/trip_push.mjs with a simulated clock, a database in memory, a made-up forecast and a fake push receiver.
// Nothing leaves the machine: no database, no weather service, no notification. Run: node tools/trip_push_test.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadCore, makeWords, runOnce, LIMITS } from './trip_push.mjs';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url))), html = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const core = loadCore(html), words = makeWords(html, path.join(ROOT, 'data', 'i18n'));
let fails = 0; const chk = (c, m) => { console.log((c ? 'PASS ' : 'FAIL ') + m); if (!c) fails++; };
const T = s => Date.parse(s);   // times are written with the offset of Rome in winter (+01:00)
// a made-up forecast: calm everywhere, plus hazards near a place during some hours
function makeWx(H) { return async P => { const t0 = T('2027-01-09T00:00:00Z') / 1000, n = 96; return P.map(([la, lo]) => { const h = { time: [], temperature_2m: [], dew_point_2m: [], soil_temperature_0cm: [], precipitation: [], snowfall: [], snow_depth: [], weather_code: [], wind_gusts_10m: [], wind_direction_10m: [], visibility: [] };
    for (let i = 0; i < n; i++) { const ms = (t0 + i * 3600) * 1000, z = (H || []).find(x => Math.hypot(la - x.at[0], lo - x.at[1]) < 0.12 && ms >= T(x.from) && ms < T(x.to)), k = z ? z.kind : '';
      h.time.push(t0 + i * 3600); h.temperature_2m.push(k === 'snow' ? -1 : 12); h.dew_point_2m.push(k === 'snow' ? -2 : 5); h.soil_temperature_0cm.push(k === 'snow' ? -1 : 12); h.precipitation.push(k === 'storm' ? 8 : k === 'snow' ? 2 : 0); h.snowfall.push(k === 'snow' ? 2 : 0); h.snow_depth.push(0);
      h.weather_code.push(k === 'storm' ? 96 : k === 'snow' ? 73 : k === 'fog' ? 45 : 1); h.wind_gusts_10m.push(15); h.wind_direction_10m.push(200); h.visibility.push(k === 'fog' ? 80 : 20000); }
    return { hourly: h }; }); }; }
const makeDb = rows => ({ rows, list: async () => rows.map(r => JSON.parse(JSON.stringify(r))), patch: async (id, f) => { Object.assign(rows.find(r => r.id === id), JSON.parse(JSON.stringify(f))); }, remove: async id => { const i = rows.findIndex(r => r.id === id); if (i >= 0) rows.splice(i, 1); },
  purge: async iso => { const n = rows.length; for (let i = rows.length - 1; i >= 0; i--) if (rows[i].expires_at < iso) rows.splice(i, 1); return n - rows.length; } });
const trip = (id, pts, dep, o) => { const dur = pts[pts.length - 1][2]; return Object.assign({ id, sub: { endpoint: 'https://push.example/' + id }, pts, dep, started: null, dur, veh: 'auto', lang: 'it', tz: 'Europe/Rome', sent: { n: 0, tags: [], hz: [] }, expires_at: new Date(T(dep) + dur * 1000 + 7200e3).toISOString() }, o || {}); };
// every 10 minutes from a start to an end: what the receiver got, and how many weather points were asked
async function play(db, wx, from, to, hook) { const inbox = [], push = async (row, p) => { inbox.push({ id: row.id, at: clock, ...p }); return 'ok'; }; let clock = T(from), pts = 0, calls = 0;
  for (; clock <= T(to); clock += 6e5) { if (hook) await hook(clock, db); const o = await runOnce({ now: clock, db, wx, push, core, words }); pts += o.wxPoints; calls += o.wxCalls; }
  return { inbox, pts, calls }; }
const at = (m, tz = 'Europe/Rome') => new Intl.DateTimeFormat('it-IT', { timeZone: tz, day: '2-digit', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(m.at));
const show = R => R.inbox.forEach(m => console.log('     ', at(m), '|', m.tag, '|', m.body));

const MB = [[40.67, 16.60, 0, 0, 'Matera'], [40.83, 16.55, 1200, 20, 'Altamura'], [41.00, 16.68, 2400, 44, 'Toritto'], [41.12, 16.87, 3600, 65, 'Bari']];   // Matera - Bari, 65 km, one hour
const MZ = [[45.46, 9.19, 0, 0, 'Milano'], [45.55, 9.50, 1080, 25, 'Capriate San Gervasio'], [45.60, 9.80, 2040, 50, 'Seriate'], [45.54, 10.22, 3000, 75, 'Brescia'], [45.47, 10.54, 3960, 100, 'Desenzano del Garda'], [45.44, 10.99, 4920, 130, 'Verona'], [45.65, 10.93, 5880, 155, 'Affi'], [45.89, 11.04, 6840, 180, 'Rovereto'], [46.07, 11.12, 7800, 205, 'Trento'], [46.22, 11.17, 8520, 225, 'San Michele all\'Adige'], [46.35, 11.30, 9360, 250, 'Egna'], [46.50, 11.35, 10800, 280, 'Bolzano']];   // Milano - Bolzano, 280 km, three hours

console.log('== 1. Matera - Bari tomorrow at 09:00, a thunderstorm with hail at Toritto between 09 and 11');
{ const db = makeDb([trip('mb', MB, '2027-01-10T09:00:00+01:00')]), R = await play(db, makeWx([{ at: [41.00, 16.68], from: '2027-01-10T09:00:00+01:00', to: '2027-01-10T11:00:00+01:00', kind: 'storm' }]), '2027-01-09T15:00:00+01:00', '2027-01-10T13:00:00+01:00'); show(R);
  const tags = R.inbox.map(m => m.tag);
  chk(tags.join() === 'trip-eve,trip-pre,trip-now-storm', 'three messages, in order: the evening before, one hour before, the danger ahead');
  chk(at(R.inbox[0]).includes('18:00') && /Domani Matera → Bari: temporale verso Toritto intorno alle 09:40/.test(R.inbox[0].body), 'evening before at 18:00: "… temporale verso Toritto intorno alle 09:40 …"');
  chk(/08:00|07:50/.test(at(R.inbox[1])) && /Tra circa un'ora parti per Bari: temporale verso Toritto/.test(R.inbox[1].body), 'about one hour before the departure (' + at(R.inbox[1]) + ')');
  chk(/Tra circa 40 min: temporale verso Toritto\. Rallenta o fermati prima in un luogo sicuro\./.test(R.inbox[2].body) && at(R.inbox[2]).includes('09:00'), 'at the departure the danger is 40 minutes ahead: "' + R.inbox[2].body + '"');
  chk(!R.inbox.some(m => /tocca|apri|premi|scrivi|rispondi/i.test(m.body)) && !/area di servizio/i.test(R.inbox[2].body), 'no message asks to touch the phone; no service area is named (none is known from data)');
  chk(R.inbox.length === 3 && R.pts <= 16, 'weather points asked for the whole trip: ' + R.pts + ' in ' + R.calls + ' requests (4 the evening before, 4 before leaving, then only the points 30-60 minutes ahead)'); }

console.log('== 2. Milano - Bolzano tomorrow at 08:00: fog at Brescia, a storm at Verona, snow from Trento to Bolzano');
{ const db = makeDb([trip('mz', MZ, '2027-01-10T08:00:00+01:00')]), HZ = [{ at: [45.54, 10.22], from: '2027-01-10T07:00:00+01:00', to: '2027-01-10T10:00:00+01:00', kind: 'fog' }, { at: [45.44, 10.99], from: '2027-01-10T08:00:00+01:00', to: '2027-01-10T11:00:00+01:00', kind: 'storm' },
    ...[[46.07, 11.12], [46.22, 11.17], [46.35, 11.30], [46.50, 11.35]].map(p => ({ at: p, from: '2027-01-10T06:00:00+01:00', to: '2027-01-10T14:00:00+01:00', kind: 'snow' }))];
  const R = await play(db, makeWx(HZ), '2027-01-09T15:00:00+01:00', '2027-01-10T14:00:00+01:00'); show(R); const tags = R.inbox.map(m => m.tag);
  chk(R.inbox.length === 4 && tags[0] === 'trip-eve' && tags[1] === 'trip-pre', 'at most 4 messages: evening, before leaving, then two dangers on the road (' + tags.join(', ') + ')');
  chk(tags[2] === 'trip-now-fog' && /nebbia fitta verso Brescia/.test(R.inbox[2].body) && tags[3] === 'trip-now-storm' && /temporale verso Verona/.test(R.inbox[3].body), 'on the road: dense fog towards Brescia, then the storm towards Verona, each 30-60 minutes ahead');
  chk(!tags.includes('trip-now-snow'), 'the snow near Bolzano would be the fifth message: not sent (limit of 4), and it was already in the evening message');
  chk(/neve che attacca verso Trento/.test(R.inbox[0].body), 'the evening message names the hazard that weighs most: "' + R.inbox[0].body + '"');
  chk(new Set(tags).size === tags.length, 'no hazard is told twice'); console.log('      weather points asked:', R.pts, 'in', R.calls, 'requests'); }

console.log('== 3. a trip without hazards');
{ const db = makeDb([trip('ok', MB, '2027-01-10T09:00:00+01:00')]), R = await play(db, makeWx([]), '2027-01-09T15:00:00+01:00', '2027-01-10T13:00:00+01:00'); show(R);
  chk(R.inbox.length === 2 && /niente di importante/.test(R.inbox[0].body) && /niente di importante/.test(R.inbox[1].body), 'two short messages (evening, before leaving), nothing on the road'); console.log('      weather points asked:', R.pts, 'in', R.calls, 'requests'); }

console.log('== 4. a delayed trip: planned at 09:00, "Sono partito ora" at 10:30; a storm at Toritto only between 11 and 12');
{ const HZ = [{ at: [41.00, 16.68], from: '2027-01-10T11:00:00+01:00', to: '2027-01-10T12:00:00+01:00', kind: 'storm' }];
  const dbA = makeDb([trip('late', MB, '2027-01-10T09:00:00+01:00')]), A = await play(dbA, makeWx(HZ), '2027-01-10T07:00:00+01:00', '2027-01-10T13:00:00+01:00');
  chk(!A.inbox.some(m => m.tag.startsWith('trip-now')), 'without the shift the planned passage (09:40) is before the storm: no danger message (' + A.inbox.map(m => m.tag).join(', ') + ')');
  const dbB = makeDb([trip('late', MB, '2027-01-10T09:00:00+01:00')]), B = await play(dbB, makeWx(HZ), '2027-01-10T07:00:00+01:00', '2027-01-10T13:00:00+01:00', async (clock, db) => { if (clock === T('2027-01-10T10:30:00+01:00')) db.rows[0].started = new Date(clock).toISOString(); }); show(B);
  const m = B.inbox.find(x => x.tag === 'trip-now-storm'); chk(m && at(m).includes('10:30') && /Tra circa 40 min: temporale verso Toritto/.test(m.body), 'with "Sono partito ora" at 10:30 the passage moves to 11:10, inside the storm: the message comes at 10:30'); }

console.log('== 5. the forecast cannot be read');
{ const db = makeDb([trip('nd', MB, '2027-01-10T09:00:00+01:00')]), R = await play(db, async () => null, '2027-01-09T15:00:00+01:00', '2027-01-10T13:00:00+01:00'); show(R);
  chk(R.inbox.length === 1 && R.inbox[0].tag === 'trip-nodata' && /non riesce ad aggiornare/.test(R.inbox[0].body), 'said once ("non riesce ad aggiornare"), then silence: no invented weather');
  const db2 = makeDb([trip('nd2', MB, '2027-01-10T09:00:00+01:00')]); let k = 0; const R2 = await play(db2, async P => (++k % 2 ? null : makeWx([])(P)), '2027-01-09T15:00:00+01:00', '2027-01-10T13:00:00+01:00');
  chk(R2.inbox.filter(m => m.tag === 'trip-nodata').length === 1 && R2.inbox.length <= 3, 'a service that answers one time in two: still one "cannot update" at most (' + R2.inbox.map(m => m.tag).join(', ') + ')'); }

console.log('== 6. deletion');
{ const db = makeDb([trip('del', MB, '2027-01-10T09:00:00+01:00')]), HZ = [{ at: [41.00, 16.68], from: '2027-01-10T09:00:00+01:00', to: '2027-01-10T11:00:00+01:00', kind: 'storm' }];
  const R = await play(db, makeWx(HZ), '2027-01-09T15:00:00+01:00', '2027-01-10T13:00:00+01:00', async (clock, d) => { if (clock === T('2027-01-09T20:00:00+01:00')) await d.remove('del'); });
  chk(R.inbox.length === 1 && R.inbox[0].tag === 'trip-eve', '"Elimina adesso" at 20:00 of the evening before: nothing is sent after it');
  const db2 = makeDb([trip('exp', MB, '2027-01-10T09:00:00+01:00')]); await play(db2, makeWx([]), '2027-01-10T08:00:00+01:00', '2027-01-10T12:10:00+01:00');
  chk(db2.rows.length === 0, 'two hours after the planned arrival (12:00) the trip is deleted by the sender itself');
  const db3 = makeDb([trip('gone', MB, '2027-01-10T09:00:00+01:00')]); const o = await runOnce({ now: T('2027-01-09T18:00:00+01:00'), db: db3, wx: makeWx([]), push: async () => 'gone', core, words });
  chk(db3.rows.length === 0 && o.sent.length === 0, 'the phone has dropped the subscription: the trip is removed, nothing is counted as sent');
  const db4 = makeDb([trip('fail', MB, '2027-01-10T09:00:00+01:00')]); await runOnce({ now: T('2027-01-09T18:00:00+01:00'), db: db4, wx: makeWx([]), push: async () => 'fail', core, words });
  chk(db4.rows.length === 1 && db4.rows[0].sent.n === 0, 'a push that fails is not counted: it is tried again at the next run'); }

console.log('== 7. other things');
{ const db = makeDb([trip('fr', MB, '2027-01-10T09:00:00+01:00', { lang: 'fr' }), trip('moto', MB, '2027-01-10T09:00:00+01:00', { veh: 'moto' }), trip('auto', MB, '2027-01-10T09:00:00+01:00')]);
  const rain = async P => (await makeWx([])(P)).map(x => { x.hourly.precipitation = x.hourly.precipitation.map(() => 3.5); x.hourly.weather_code = x.hourly.weather_code.map(() => 63); return x; });
  const inbox = [], o = await runOnce({ now: T('2027-01-09T18:00:00+01:00'), db, wx: rain, push: async (row, p) => { inbox.push({ id: row.id, ...p }); return 'ok'; }, core, words }); inbox.forEach(m => console.log('     ', m.id, '|', m.body));
  chk(/Demain Matera → Bari/.test(inbox[0].body) && !/pioggia/.test(inbox[0].body), 'a trip saved in French gets French words, hazard name included');
  chk(/pioggia forte/.test(inbox[1].body) && !/pioggia forte/.test(inbox[2].body), '3.5 mm/h of rain: a danger on a motorcycle ("pioggia forte"), only care in a car: the vehicle thresholds of the app are used');
  chk(o.wxPoints === 4 && o.wxCalls === 1, 'three trips on the same road in one run: the 4 points are asked once (' + o.wxPoints + ' points, ' + o.wxCalls + ' request)');
  const early = makeDb([trip('e', MB, '2027-01-10T09:00:00+01:00')]); const o2 = await runOnce({ now: T('2027-01-09T12:00:00+01:00'), db: early, wx: makeWx([]), push: async () => 'ok', core, words }); chk(o2.sent.length === 0 && o2.wxPoints === 0, 'outside the three moments nothing is asked to the weather service and nothing is sent');
  chk(core.TV_ADV.dropWait === 0.5 && LIMITS.max === 4, 'the rules come from index.html (TV_ADV.dropWait = ' + core.TV_ADV.dropWait + '); limit of ' + LIMITS.max + ' messages'); }
console.log('== 8. a better hour of departure');
{ const run = async (to) => { const db = makeDb([trip('b', MB, '2027-01-10T09:00:00+01:00')]); return play(db, makeWx([{ at: [41.00, 16.68], from: '2027-01-10T09:00:00+01:00', to, kind: 'storm' }]), '2027-01-10T07:30:00+01:00', '2027-01-10T08:30:00+01:00'); };
  const A = await run('2027-01-10T11:00:00+01:00'), B = await run('2027-01-10T20:00:00+01:00'); show(A); show(B);
  chk(/temporale verso Toritto intorno alle 09:40\. Partendo verso le 10:00 lo eviti\./.test(A.inbox[0].body), 'the storm ends at 11: leaving at 10:00 the passage (10:40, forecast hour 11) is clear: "Partendo verso le 10:00 lo eviti."');
  chk(/temporale verso Toritto/.test(B.inbox[0].body) && !/Partendo/.test(B.inbox[0].body), 'a storm that lasts all day: no better hour is promised'); }
console.log('== 9. the delay sent by the phone (trip_shift): the passage times move with it');
{ // Matera - Bari leaving 09:00; a storm at Toritto (40 minutes after the departure) between 10:30 and 12:00. On time the car passes at 09:40, before the storm: nothing in the trip.
  // 70 minutes late (shift_min set at 09:50, while the car is still near the start) it passes at 10:50, inside the storm: the warning must come, with the new hour
  const HZ9 = [{ at: [41.00, 16.68], from: '2027-01-10T10:30:00+01:00', to: '2027-01-10T12:00:00+01:00', kind: 'storm' }], only = R => R.inbox.filter(m => m.tag !== 'eve' && m.tag !== 'pre');
  const A = await play(makeDb([trip('ontime', MB, '2027-01-10T09:00:00+01:00', { sent: { n: 0, tags: ['eve', 'pre'], hz: [] } })]), makeWx(HZ9), '2027-01-10T08:50:00+01:00', '2027-01-10T12:30:00+01:00');
  const B = await play(makeDb([trip('late70', MB, '2027-01-10T09:00:00+01:00', { sent: { n: 0, tags: ['eve', 'pre'], hz: [] } })]), makeWx(HZ9), '2027-01-10T08:50:00+01:00', '2027-01-10T12:30:00+01:00', async (clock, db) => { if (clock === T('2027-01-10T09:50:00+01:00') && db.rows[0]) db.rows[0].shift_min = 70; }); show(B);
  chk(only(A).length === 0, 'on time: the car is past Toritto before the storm, no message in the trip');
  chk(only(B).length === 1 && /temporale/.test(only(B)[0].body) && /Toritto/.test(only(B)[0].body) && /Tra circa 40 min/.test(only(B)[0].body) && at(only(B)[0]).endsWith('10:10'), '70 minutes late (the number sent by the phone): at 10:10 the storm at Toritto is announced 40 minutes ahead (passage at 10:50): "' + (only(B)[0] || {}).body + '"');
  const C = await play(makeDb([trip('wild', MB, '2027-01-10T09:00:00+01:00', { shift_min: 99999, sent: { n: 0, tags: ['eve', 'pre'], hz: [] } })]), makeWx(HZ9), '2027-01-10T08:50:00+01:00', '2027-01-10T12:30:00+01:00');
  chk(only(C).length === 0, 'a value out of range in the row is cut to 12 hours by the sender too (no message in this window)'); }
console.log(fails ? `\n${fails} FAILED` : '\nALL OK'); process.exit(fails ? 1 : 0);
