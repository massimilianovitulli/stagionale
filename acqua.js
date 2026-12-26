// "Fiumi e laghi" (Outdoor): rivers = discharge against the normal of the season (GloFAS, branch 'fiumi', tools/fiumi.py); lakes = wind, gusts, waves and storms hour by hour. Map with the helpers of adesso.js.
const AQU = 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/fiumi/', AQ = { sel: null };
// name | country | lat | lon | height m | surface km2
const AQL = `Garda (sud, Sirmione)|IT|45.52|10.63|65|250
Garda (nord, Torbole)|IT|45.83|10.84|65|60
Maggiore|IT|45.95|8.64|193|212
Como|IT|45.99|9.26|198|146
Iseo|IT|45.72|10.06|186|65
Lugano|CH|45.98|8.97|271|49
Orta|IT|45.81|8.40|290|18
Idro|IT|45.76|10.51|368|11
Varese|IT|45.82|8.74|238|15
Ledro|IT|45.88|10.75|655|2
Caldonazzo|IT|46.02|11.24|449|5.6
Santa Croce|IT|46.10|12.34|386|8
Trasimeno|IT|43.13|12.10|258|128
Bolsena|IT|42.60|11.93|305|114
Bracciano|IT|42.12|12.23|164|57
Vico|IT|42.32|12.17|507|12
Albano|IT|41.75|12.67|293|6
Piediluco|IT|42.53|12.75|375|1.6
Campotosto|IT|42.53|13.37|1313|14
Scanno|IT|41.92|13.87|922|1
Lesina|IT|41.89|15.45|0|51
Varano|IT|41.88|15.74|0|60
San Giuliano (Matera)|IT|40.62|16.51|100|8
Pertusillo|IT|40.28|15.98|532|7.5
Monticchio|IT|40.93|15.61|656|.5
Cecita|IT|39.39|16.52|1143|12
Arvo|IT|39.24|16.50|1280|8
Omodeo|IT|40.14|8.93|108|29
Lemano|CH|46.45|6.55|372|580
Costanza|DE|47.63|9.38|395|536
Zurigo|CH|47.25|8.69|406|88
Quattro Cantoni|CH|47.01|8.40|434|114
Neuchâtel|CH|46.90|6.85|429|218
Annecy|FR|45.86|6.17|447|27
Bourget|FR|45.73|5.87|231|44
Bled|SI|46.36|14.10|475|1.5
Wörthersee|AT|46.62|14.15|439|19
Neusiedl|AT|47.83|16.77|115|285
Chiemsee|DE|47.89|12.46|518|80
Balaton|HU|46.83|17.73|104|592
Ocrida|MK|41.03|20.72|693|358
Prespa|MK|40.88|21.03|853|259
Scutari|ME|42.17|19.33|6|400
Volvi|GR|40.68|23.47|37|68
Trichonida|GR|38.57|21.55|18|96
Loch Ness|GB|57.30|-4.45|16|56
Windermere|GB|54.37|-2.94|39|15
Vänern|SE|58.90|13.30|44|5650
Vättern|SE|58.30|14.55|88|1910
Mjøsa|NO|60.75|10.95|123|365
Saimaa|FI|61.25|28.25|76|1370
Ladoga|RU|60.85|31.50|5|17700
Van|TR|38.60|42.90|1640|3755
Superiore|US|47.60|-87.50|183|82100
Michigan|US|43.80|-87.00|176|58000
Huron|US|44.80|-82.40|176|59600
Erie|US|42.20|-81.20|174|25700
Ontario|CA|43.70|-77.90|75|19000
Tahoe|US|39.10|-120.03|1897|490
Powell|US|37.07|-111.24|1128|650
Titicaca|PE|-15.80|-69.40|3812|8370
Nahuel Huapi|AR|-40.95|-71.50|764|530
Vittoria|UG|-1.00|33.00|1134|68800
Malawi|MW|-12.00|34.50|474|29600
Bajkal|RU|53.50|108.00|456|31700
Biwa|JP|35.33|136.13|85|670
Taupo|NZ|-38.80|175.90|356|616`.split('\n').map(l => { const a = l.split('|'); return { n: a[0], c: a[1], la: +a[2], lo: +a[3], el: +a[4], km: +a[5], lake: 1 }; });
// river classes by the place of today's discharge among the days of the same season
const AQK = [['Secca marcata', '#b4552d'], ['Basso', '#e0aa3e'], ['Normale', '#35a06a'], ['Alto', '#3a7fd0'], ['Molto alto', '#7a35b8']];
const aqTab = () => store.get('aqTab', 'fiumi'), aqDay = r => { const n = new Date(); return Math.max(0, Math.min(r.q.length - 1, Math.round((Date.UTC(n.getFullYear(), n.getMonth(), n.getDate()) - Date.parse(r.d0 + 'T00:00Z')) / 864e5))); };
const aqBand = (r, i) => { const d = new Date(Date.parse(r.d0 + 'T00:00Z') + i * 864e5), y = Math.floor((d - Date.UTC(d.getUTCFullYear(), 0, 0)) / 864e5); return r.cl[Math.min(72, Math.floor((y - 1) / 5))]; };
const aqCls = (r, i) => { const b = aqBand(r, i), q = r.q[i]; return q == null ? 2 : q < b[0] ? 0 : q < b[1] ? 1 : q <= b[3] ? 2 : q <= b[4] ? 3 : 4; };
const aqN = v => v >= 100 ? fmtN(Math.round(v / (v >= 1000 ? 10 : 1)) * (v >= 1000 ? 10 : 1), 0) : v >= 10 ? fmtN(v, 0) : fmtN(v, 1), aqU = v => `${aqN(v)} m³/s`;
function aqPage() { setTimeout(aqFill, 0); const t = aqTab(); return `<button class="chip" data-go="outdoor" style="margin-bottom:10px">‹ Outdoor</button><div class="card"><h2>🏞 Fiumi e laghi</h2><div class="seg" style="margin:4px 0 8px">${[['fiumi', '🏞 Fiumi'], ['laghi', '⛵ Laghi']].map(([k, n]) => `<button class="${k === t ? 'on' : ''}" data-aqt="${k}">${n}</button>`).join('')}</div>
  <p class="sub">${t === 'fiumi' ? 'Quanta acqua portano oggi i fiumi rispetto al normale di stagione, e come cambierà nei prossimi 30 giorni' : 'Vento, raffiche, onde e temporali ora per ora: per barca, vela, canoa e SUP'}</p><div id="aqMap" class="aqmap"></div>${t === 'fiumi' ? `<div class="legend">${AQK.map(([n, c]) => `<span><span class="dot" style="background:${c}"></span>${n}</span>`).join('')}</div>` : ''}<div class="search" style="margin-top:8px"><input id="aqQ" placeholder="${t === 'fiumi' ? 'Cerca un fiume o una città…' : 'Cerca un lago…'}" autocomplete="off"></div></div><div id="aqDet"></div><div class="card"><h2 id="aqLt">${t === 'fiumi' ? 'I più vicini a te' : 'Laghi vicini a te'}</h2><div id="aqList"><div class="skel"></div></div></div>
  ${t === 'fiumi' ? '<div class="card"><p class="note" style="margin:0">Fonte: GloFAS v4, Copernicus Emergency Management Service, tramite Open-Meteo. Sono valori calcolati da un modello su riquadri di 5 km, non letture degli idrometri: dighe e derivazioni possono cambiare molto la portata vera. Normale: stessi giorni degli anni 2014–2021. Per le allerte di piena valgono solo i bollettini della Protezione Civile.</p></div>' : '<div class="card"><p class="note" style="margin:0">Previsione Open-Meteo alla quota del lago. L\'altezza delle onde è una stima dal vento e dalla grandezza del lago. I venti locali che nascono sul lago, come Pelèr e Òra sul Garda, possono essere più forti di quelli previsti dai modelli.</p></div>'}`; }
const aqAll = () => aqTab() === 'fiumi' ? (AQ.R || []) : AQL, aqId = r => r.lake ? 'l:' + r.n : r.i, aqNm = r => r.lake ? `Lago ${/^[AEIOU]/.test(r.n) ? 'd\'' : 'di '}${r.n}` : `${r.n} a ${r.p}`;
const aqTit = r => r.lake ? `<b class="notr">${tvEsc(trText('Lago'))} · ${tvEsc(trText(r.n))}</b>` : `<b class="notr">${tvEsc(trText(r.n))}</b> · <span class="notr">${tvEsc(trText(r.p))}</span>`;
async function aqFill() { const p = getPlace(), t = aqTab(); if (t === 'fiumi' && (!AQ.R || Date.now() - AQ.at > 36e5)) { const j = await netFetch(AQU + 'oggi.json?t=' + Math.floor(Date.now() / 36e5), { cache: 'no-store', ms: 15000 }).then(r => r.ok ? r.json() : null).catch(() => null); if (j) { AQ.R = j.r.filter(r => r.m >= 1 && Math.max(...r.q.filter(v => v != null)) > .05); /* past ten days one single run says nothing: the middle of the 50 forecasts */ AQ.R.forEach(r => { const n = aqDay(r); r.q = r.q.map((v, i) => i > n + 10 && r.lq[i] != null && r.hq[i] != null ? (r.lq[i] + r.hq[i]) / 2 : v); }); AQ.at = Date.now(); AQ.made = j.made; } }
  if (!$('#aqList') || aqTab() !== t) return; if (!aqAll().length) { $('#aqList').innerHTML = '<p class="note">I dati dei fiumi sono in arrivo: il primo calcolo richiede qualche ora. Intanto puoi guardare i laghi.</p>', trNode($('#aqList')); aqMap(); return; }
  aqAll().forEach(r => { r.d = kmTo(p.lat, p.lon, r.la, r.lo); }); AQ.sel = AQ.sel && aqAll().find(r => aqId(r) === AQ.sel) ? AQ.sel : aqId(aqAll().slice().sort((a, b) => a.d - b.d)[0]); aqList(''); aqDet(); aqMap(); }
function aqList(q) { const e = $('#aqList'); if (!e) return; const nq = norm(q || ''), L = aqAll().filter(r => !nq || norm([r.n, r.p, trText(r.n), trText(r.p || '')].join(' ')).includes(nq)).sort((a, b) => a.d - b.d).slice(0, nq ? 30 : 12); const h = $('#aqLt'); if (h) h.hidden = !!nq;
  e.innerHTML = L.map(r => { const k = r.lake ? null : AQK[aqCls(r, aqDay(r))]; return `<button class="mhead" data-aq="${tvEsc(aqId(r))}" style="width:100%;text-align:left;padding:10px 4px;border-top:1px solid var(--line);display:flex;align-items:center;gap:8px">${k ? `<span class="dot" style="background:${k[1]}"></span>` : '<span>⛵</span>'}<span style="flex:1">${aqTit(r)}</span>${k ? `<span class="note">${k[0]} · <span class="notr">${aqU(r.q[aqDay(r)])}</span></span>` : `<span class="note notr">${r.d < 1000 ? Math.round(r.d) + ' km' : countryName(r.c)}</span>`}</button>`; }).join('') || '<p class="note">Nessun risultato.</p>'; trNode(e); }
function aqDet(go) { const e = $('#aqDet'), r = aqAll().find(x => aqId(x) === AQ.sel); if (!e || !r) return; if (r.lake) aqLake(e, r); else { e.innerHTML = aqRiver(r); trNode(e); } if (go) e.scrollIntoView({ behavior: 'smooth', block: 'start' }); if (AQ.map) aqDots(); }
function aqRiver(r) { const i = aqDay(r), b = aqBand(r, i), q = r.q[i], k = aqCls(r, i), F = r.q.slice(i + 1, i + 11), mx = Math.max(...F.filter(v => v != null)), im = i + 1 + F.indexOf(mx), last = r.q[Math.min(r.q.length - 1, i + 10)], pc = Math.round((q / b[2] - 1) * 100), dt = j => new Date(Date.parse(r.d0 + 'T12:00Z') + j * 864e5).toLocaleDateString(LOC, { weekday: 'long', day: 'numeric', month: 'long' });
  const say = aqCls(r, im) === 4 && mx > q * 1.15 ? `⚠ Piena possibile: il massimo è atteso <b class="notr">${dt(im)}</b>, circa <b class="notr">${aqU(mx)}</b>.` : mx > q * 1.3 ? `↗ In aumento: fino a <b class="notr">${aqU(mx)}</b> verso <b class="notr">${dt(im)}</b>.` : last < q * .8 ? `↘ In calo: circa <b class="notr">${aqU(last)}</b> tra dieci giorni.` : '→ Nei prossimi dieci giorni resta quasi stabile.';
  return `<div class="card"><h2>${aqTit(r)}</h2><p class="big" style="margin:4px 0;color:${AQK[k][1]}">${AQK[k][0]}: <span class="notr">${aqU(q)}</span></p><p class="note" style="margin:0 0 6px">${Math.abs(pc) < 8 ? 'Come il normale di questi giorni' : pc > 0 ? `<b class="notr">${pc}%</b> più del normale di questi giorni` : `<b class="notr">${-pc}%</b> meno del normale di questi giorni`} (<span class="notr">${aqU(b[2])}</span>)</p><p class="arow">${say}</p>${aqChart(r, i)}<div class="legend"><span><i style="border-color:#1b5fc0"></i>portata</span><span><span class="dot" style="background:rgba(53,160,106,.45)"></span>normale di stagione</span><span><span class="dot" style="background:rgba(27,95,192,.28)"></span>incertezza della previsione</span></div></div>`; }
function aqChart(r, now) { const W = tvPhone() ? 400 : 640, H = 230, l = 42, t = 12, b = 26, n = r.q.length, B = r.q.map((_, i) => aqBand(r, i)), top = Math.max(...r.q.filter(v => v != null), ...B.map(x => x[3]), ...(r.hq || []).filter((v, i) => v != null && i > now)) * 1.08 || 1, X = i => l + i / (n - 1) * (W - l - 8), Y = v => t + (1 - Math.min(v, top) / top) * (H - t - b), P = (f, I) => I.map(i => `${X(i).toFixed(1)},${Y(f(i)).toFixed(1)}`), A = [...Array(n).keys()], area = (lo, hi, I, c) => I.length > 1 ? `<polygon points="${P(hi, I).join(' ')} ${P(lo, I.slice().reverse()).join(' ')}" fill="${c}"/>` : '';
  const st = [1, 2, 2.5, 5, 10].map(k => k * 10 ** Math.floor(Math.log10(top / 4))).find(s => top / s <= 5) || top, I = A.filter(i => r.q[i] != null), F = I.filter(i => i >= now && r.lq && r.lq[i] != null && r.hq[i] != null); let s = `<svg viewBox="0 0 ${W} ${H}" role="img" style="width:100%;height:auto;margin-top:6px" class="notr">`;
  for (let v = 0; v <= top; v += st) s += `<line x1="${l}" x2="${W - 8}" y1="${Y(v)}" y2="${Y(v)}" stroke="var(--line,#e3e8ef)"/><text x="${l - 6}" y="${Y(v) + 4}" font-size="12" text-anchor="end" fill="var(--mute,#677284)">${aqN(v).replace(/,0$/, '')}</text>`;
  s += area(i => B[i][0], i => B[i][4], A, 'rgba(53,160,106,.14)') + area(i => B[i][1], i => B[i][3], A, 'rgba(53,160,106,.28)') + area(i => r.lq[i], i => r.hq[i], F, 'rgba(27,95,192,.24)');
  s += `<polyline points="${P(i => r.q[i], I.filter(i => i <= now)).join(' ')}" fill="none" stroke="#1b5fc0" stroke-width="3" stroke-linejoin="round"/><polyline points="${P(i => r.q[i], I.filter(i => i >= now)).join(' ')}" fill="none" stroke="#1b5fc0" stroke-width="3" stroke-dasharray="7 4" stroke-linejoin="round"/>`;
  s += `<line x1="${X(now)}" x2="${X(now)}" y1="${t}" y2="${H - b}" stroke="var(--ink,#13202f)" stroke-width="1.2"/><circle cx="${X(now)}" cy="${Y(r.q[now])}" r="5" fill="#1b5fc0" stroke="#fff" stroke-width="2"/>`; A.forEach(i => { if ((i - now) % (W < 500 ? 10 : 5) === 0) { const d = new Date(Date.parse(r.d0 + 'T12:00Z') + i * 864e5); s += `<text x="${X(i)}" y="${H - 7}" font-size="12" text-anchor="middle" fill="var(--${i === now ? 'ink' : 'mute'},#677284)" ${i === now ? 'font-weight="700"' : ''}>${i === now ? trText('oggi') : d.toLocaleDateString(LOC, { day: 'numeric', month: 'short' })}</text>`; } }); return s + '</svg>'; }
// height of the waves on a lake from the wind and the stretch of water it blows on (JONSWAP growth, U = mean wind at 10 m)
const aqWave = (kmh, km2) => { const U = kmh / 3.6, F = 1.3 * Math.sqrt(km2) * 1000; return U < 1 ? 0 : Math.min(.2433, .0016 * Math.sqrt(9.81 * F / (U * U))) * U * U / 9.81; };
async function aqLake(e, r) { const id = AQ.sel; e.innerHTML = `<div class="card"><h2>${aqTit(r)}</h2><div class="skel"></div></div>`; const j = await omJ({ lat: r.la, lon: r.lo, elev: r.el }, 'hourly=temperature_2m,apparent_temperature,precipitation,precipitation_probability,weather_code,wind_speed_10m,wind_gusts_10m,wind_direction_10m,cape,is_day&forecast_days=4'); if (!e.isConnected || AQ.sel !== id) return;
  if (!j || !j.hourly) { e.innerHTML = '<div class="card"><p class="note">Previsione non disponibile al momento.</p></div>'; trNode(e); return; } const H = j.hourly, i0 = nowIdx(H), N = ['N', 'NE', 'E', 'SE', 'S', 'SO', 'O', 'NO'], dir = v => N[Math.round(((v || 0) % 360) / 45) % 8];
  // 0 quiet, 1 with care, 2 stay ashore
  const lev = i => { const w = H.wind_speed_10m[i] || 0, g = H.wind_gusts_10m[i] || 0, c = H.weather_code[i]; return c >= 95 || (H.cape[i] >= 800 && H.precipitation_probability[i] >= 40) ? [2, 'temporali'] : g >= 50 || w >= 32 ? [2, 'vento forte'] : g >= 32 || w >= 18 ? [1, 'vento'] : H.precipitation[i] >= .5 ? [1, 'pioggia'] : c === 45 || c === 48 ? [1, 'nebbia'] : [0, '']; }, C = ['#9fdc9a', '#f6e39a', '#f3a6a0'];
  const days = [...new Set(H.time.slice(i0).map(dayOf))].slice(0, 3).map(d => { const I = H.time.map((_, i) => i).filter(i => i >= i0 && dayOf(H.time[i]) === d && H.is_day[i]); if (!I.length) return ''; const w = Math.max(...I.map(i => H.wind_speed_10m[i] || 0)), g = Math.max(...I.map(i => H.wind_gusts_10m[i] || 0)), im = I.find(i => H.wind_speed_10m[i] === w), q = I.filter(i => lev(i)[0] === 0), bad = I.filter(i => lev(i)[0] === 2); let run = [], best = []; I.forEach(i => { if (lev(i)[0] === 0) { run.push(i); if (run.length > best.length) best = run.slice(); } else run = []; });
    return `<h3 class="notr" style="margin:12px 0 4px">${dayName(d, true)}</h3><p style="margin:0 0 6px">${q.length === I.length ? 'Lago tranquillo tutto il giorno.' : best.length > 1 ? `Più tranquillo dalle <b class="notr">${hrOf(H.time[best[0]])}:00</b> alle <b class="notr">${hrOf(H.time[best[best.length - 1]]) + 1}:00</b>.` : bad.length > I.length / 2 ? 'Giornata da passare a riva.' : 'Condizioni da valutare ora per ora.'} <span class="note">Vento fino a <span class="notr">${Math.round(w)} km/h</span> da <span class="notr">${dir(H.wind_direction_10m[im])}</span>, raffiche <span class="notr">${Math.round(g)}</span>, onde fino a circa <span class="notr">${aqWave(w, r.km) < .1 ? '10 cm' : fmtN(aqWave(w, r.km), 1) + ' m'}</span></span></p>
      <div class="hsc notr">${I.map(i => { const [v, y] = lev(i); return `<div style="background:${C[v]}" title="${trText(y)}"><b>${hrOf(H.time[i])}</b><span>${wIcon(H.weather_code[i], 20)}</span><em>${Math.round(H.wind_speed_10m[i] || 0)}</em><small style="font-size:9px;display:inline-block;transform:rotate(${(H.wind_direction_10m[i] || 0) + 180}deg)">↑</small></div>`; }).join('')}</div>`; }).join('');
  e.innerHTML = `<div class="card"><h2>${aqTit(r)}</h2><p class="note" style="margin:0"><span class="notr">${countryName(r.c)} · ${fmtN(r.km, r.km < 10 ? 1 : 0)} km² · ${r.el} m</span></p><p class="big" style="margin:6px 0">Adesso <span class="notr">${Math.round(H.temperature_2m[i0])}°</span> · vento <span class="notr">${Math.round(H.wind_speed_10m[i0])} km/h</span> da <span class="notr">${dir(H.wind_direction_10m[i0])}</span></p>${days}<div class="legend" style="margin-top:8px"><span><span class="dot" style="background:${C[0]}"></span>tranquillo</span><span><span class="dot" style="background:${C[1]}"></span>attenzione</span><span><span class="dot" style="background:${C[2]}"></span>resta a riva</span><span>numero = vento in km/h</span></div></div>`; trNode(e); }
function aqClose() { if (AQ.map) { try { AQ.map.remove(); } catch (e) {} AQ.map = null; } }
async function aqMap() { const box = $('#aqMap'); if (!box) return; aqClose(); let ml; try { ml = await mlLoad(); } catch (e) { box.hidden = true; return; } if (!box.isConnected) return; const r = aqAll().find(x => aqId(x) === AQ.sel), p = getPlace(); let m; try { m = new ml.Map({ container: box, style: axStyle(axIsDark()), center: r && r.d < 600 ? [r.lo, r.la] : [+p.lon, +p.lat], zoom: 5.3, minZoom: .8, maxZoom: 12, dragRotate: false, attributionControl: false, renderWorldCopies: false, cooperativeGestures: tvPhone() && !!0, pixelRatio: Math.min(window.devicePixelRatio || 1, 2) }); } catch (e) { box.hidden = true; return; }
  AQ.map = m; m.touchZoomRotate.disableRotation(); m.on('error', () => {}); m.once('style.load', () => { if (AQ.map !== m) return; axLand(m); m.addSource('aq', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } }); m.addLayer({ id: 'aqc', type: 'circle', source: 'aq', paint: { 'circle-radius': ['case', ['==', ['get', 's'], 1], 11, 7.5], 'circle-color': ['get', 'c'], 'circle-stroke-color': ['case', ['==', ['get', 's'], 1], '#13202f', '#fff'], 'circle-stroke-width': 2 } }); aqDots(); });
  m.on('click', e => { const q = m.queryRenderedFeatures([[e.point.x - 16, e.point.y - 16], [e.point.x + 16, e.point.y + 16]], { layers: ['aqc'] }); if (!q.length) return; const d = f => { const s = m.project(f.geometry.coordinates); return Math.hypot(s.x - e.point.x, s.y - e.point.y); }; AQ.sel = q.sort((a, b) => d(a) - d(b))[0].properties.i; aqDet(true); }); m.on('mousemove', 'aqc', () => { m.getCanvas().style.cursor = 'pointer'; }); m.on('mouseleave', 'aqc', () => { m.getCanvas().style.cursor = ''; }); }
function aqDots() { const s = AQ.map && AQ.map.getSource('aq'); if (s) s.setData({ type: 'FeatureCollection', features: aqAll().map(r => ({ type: 'Feature', properties: { i: aqId(r), c: r.lake ? '#1b6fd0' : AQK[aqCls(r, aqDay(r))][1], s: aqId(r) === AQ.sel ? 1 : 0 }, geometry: { type: 'Point', coordinates: [r.lo, r.la] } })) }); }
document.addEventListener('click', e => { const T = e.target.closest ? e.target : null; if (!T) return; const t = T.closest('[data-aqt]'); if (t) { store.set('aqTab', t.dataset.aqt); AQ.sel = null; render(); return; } const a = T.closest('[data-aq]'); if (a) { AQ.sel = a.dataset.aq; aqDet(true); const r = aqAll().find(x => aqId(x) === AQ.sel); if (AQ.map && r) AQ.map.jumpTo({ center: [r.lo, r.la], zoom: Math.max(AQ.map.getZoom(), 6) }); } });
document.addEventListener('input', e => { if (e.target.id === 'aqQ') aqList(e.target.value); });
