"""Rivers of the page "Fiumi e laghi": discharge of the last days and of the next 30, against what is normal for the season. Source: GloFAS v4 (Copernicus Emergency Management Service), through the free service
of Open-Meteo (non-commercial): values computed by a hydrological model on 5 km squares, not readings of the gauges.
  python tools/fiumi.py OUT        OUT/clim.json  {id: [la, lo, mean, [[p5, p25, p50, p75, p95] for each of the 73 five-day steps of the year]]}: the normal, from 8 years (2014-2021), days within 15 of the step; built a few rivers a
                                   day, because long series weigh a lot on a free service (one river = about 210 calls of the 10,000 a day)
                                   OUT/oggi.json  {made, d0, r: [{i, n name, p place, c country, la, lo, q: [discharge from 10 days ago to 30 days ahead], hi, lo: the band of the 50 forecasts, k: class, cl: clim}]}"""
import json, os, sys, time, urllib.request, urllib.error, datetime as dt
import numpy as np
UA = {'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}; API = 'https://flood-api.open-meteo.com/v1/flood?'; BUD = int(os.environ.get('CHIAMATE', '8200')); used = [0.]
# name | place | country | lat | lon | known mean discharge, m3/s (to check that the square found is on the right river)
R = '''Po|Torino|IT|45.06|7.70|90
Po|Piacenza|IT|45.06|9.70|950
Po|Ferrara|IT|44.89|11.61|1500
Adige|Trento|IT|46.07|11.11|200
Adige|Rovigo|IT|45.13|11.76|220
Tevere|Roma|IT|41.90|12.47|230
Tevere|Perugia|IT|43.02|12.42|45
Arno|Firenze|IT|43.77|11.25|55
Arno|Pisa|IT|43.71|10.40|100
Bradano|Matera|IT|40.60|16.45|6
Basento|Pisticci|IT|40.38|16.60|12
Agri|Policoro|IT|40.22|16.62|10
Ofanto|Canosa|IT|41.25|16.05|14
Volturno|Capua|IT|41.11|14.21|80
Garigliano|Minturno|IT|41.28|13.78|110
Sele|Paestum|IT|40.49|15.02|65
Pescara|Pescara|IT|42.43|14.18|55
Piave|Ponte di Piave|IT|45.71|12.46|90
Brenta|Bassano del Grappa|IT|45.77|11.73|65
Bacchiglione|Padova|IT|45.42|11.82|30
Tagliamento|Latisana|IT|45.79|12.99|80
Livenza|Motta di Livenza|IT|45.78|12.61|80
Isonzo|Gorizia|IT|45.92|13.55|150
Ticino|Pavia|IT|45.19|9.13|300
Adda|Lodi|IT|45.32|9.51|180
Oglio|Mantova|IT|45.11|10.55|110
Mincio|Mantova|IT|45.17|10.77|55
Dora Baltea|Ivrea|IT|45.46|7.87|95
Sesia|Vercelli|IT|45.32|8.41|70
Tanaro|Alessandria|IT|44.92|8.61|125
Trebbia|Piacenza|IT|44.95|9.59|30
Secchia|Modena|IT|44.68|10.87|25
Reno|Bologna|IT|44.55|11.26|25
Magra|Sarzana|IT|44.13|9.94|40
Serchio|Lucca|IT|43.87|10.48|45
Ombrone|Grosseto|IT|42.82|11.13|30
Metauro|Fano|IT|43.78|12.95|20
Crati|Cosenza|IT|39.58|16.27|25
Simeto|Catania|IT|37.45|14.93|18
Tirso|Oristano|IT|39.95|8.68|15
Danubio|Vienna|AT|48.23|16.40|1900
Danubio|Budapest|HU|47.50|19.05|2350
Danubio|Belgrado|RS|44.85|20.55|5300
Danubio|Galați|RO|45.40|28.02|6500
Reno|Basilea|CH|47.56|7.59|1050
Reno|Colonia|DE|50.94|6.97|2100
Rodano|Lione|FR|45.72|4.83|1050
Rodano|Avignone|FR|43.95|4.80|1700
Senna|Parigi|FR|48.85|2.35|310
Loira|Nantes|FR|47.27|-1.45|850
Garonna|Tolosa|FR|43.60|1.43|200
Ebro|Saragozza|ES|41.66|-0.87|230
Tago|Santarém|PT|39.22|-8.68|350
Duero|Porto|PT|41.13|-8.50|500
Guadalquivir|Siviglia|ES|37.42|-5.98|110
Tamigi|Londra|GB|51.42|-0.31|65
Elba|Dresda|DE|51.06|13.74|330
Elba|Amburgo|DE|53.43|10.15|710
Meno|Francoforte|DE|50.10|8.68|200
Vistola|Varsavia|PL|52.24|21.03|570
Oder|Breslavia|PL|51.12|17.00|170
Moldava|Praga|CZ|50.08|14.41|150
Inn|Innsbruck|AT|47.27|11.39|165
Sava|Zagabria|HR|45.78|15.95|310
Tibisco|Seghedino|HU|46.25|20.15|820
Dnepr|Kiev|UA|50.42|30.57|1370
Volga|Volgograd|RU|48.70|44.55|8000
Axios|Salonicco|GR|40.75|22.67|120
Aliakmonas|Veria|GR|40.48|22.23|60
Glomma|Oslo|NO|59.62|11.12|690
Mississippi|St. Louis|US|38.63|-90.18|5500
Mississippi|Baton Rouge|US|30.45|-91.20|15000
Missouri|Omaha|US|41.26|-95.92|900
Ohio|Louisville|US|38.27|-85.75|3300
Columbia|Portland|US|45.61|-122.60|5500
San Lorenzo|Montréal|CA|45.58|-73.47|8500
Rio delle Amazzoni|Óbidos|BR|-1.93|-55.50|170000
Paraná|Rosario|AR|-32.93|-60.63|16000
Orinoco|Ciudad Bolívar|VE|8.15|-63.55|33000
Congo|Kinshasa|CD|-4.30|15.28|41000
Niger|Niamey|NE|13.51|2.10|900
Zambesi|Cascate Vittoria|ZM|-17.90|25.83|1100
Gange|Patna|IN|25.62|85.15|8000
Brahmaputra|Guwahati|IN|26.18|91.75|18000
Indo|Hyderabad|PK|25.40|68.32|3000
Mekong|Phnom Penh|KH|11.75|104.95|13000
Fiume Azzurro|Wuhan|CN|30.58|114.28|23000
Fiume Giallo|Jinan|CN|36.75|117.00|1000
Murray|Mildura|AU|-34.18|142.17|250'''
R = [dict(zip('npc', a[:3])) | {'la': float(a[3]), 'lo': float(a[4]), 'm': float(a[5]), 'i': f'{a[0]}-{a[1]}'.lower().replace(' ', '').replace('.', '')} for a in (l.split('|') for l in R.split('\n'))]
def log(*a): print('[fiumi]', *a, flush=True)
def api(P, q, w):
    """a call for several points; w = its weight for the service"""
    if used[0] + w > BUD: raise StopIteration
    u = API + f"latitude={','.join(f'{a:.3f}' for a, _ in P)}&longitude={','.join(f'{b:.3f}' for _, b in P)}&" + q
    for k in range(5):
        try: j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45).read()); used[0] += w; time.sleep(max(.4, w / 8)); return j if isinstance(j, list) else [j]
        except urllib.error.HTTPError as e:
            t = e.read()[:200]; log('errore', e.code, t)
            if e.code != 429 or b'aily' in t: raise StopIteration
            time.sleep(65 if b'inut' in t else 600)
        except Exception as e: log('errore', repr(e)[:120]); time.sleep(20)
    raise StopIteration
A = lambda x: np.array([np.nan if v is None else v for v in x], float)
def climate(r):
    """the square of the river: among the 25 around the place, the one whose discharge is nearest to the known mean over five separate weeks of 2019-2021; then the 8 years there"""
    P = [(r['la'] + .05 * i, r['lo'] + .05 * j) for i in range(-2, 3) for j in range(-2, 3)]; S = np.zeros(25); n = 0
    for d in ('2019-02-10', '2019-05-15', '2020-08-10', '2020-11-20'):
        e = dt.date.fromisoformat(d) + dt.timedelta(days=6); S += [np.nanmean(np.append(A(x['daily']['river_discharge']), 0.)) for x in api(P, f'daily=river_discharge&start_date={d}&end_date={e}', 25)]; n += 1
    m = np.maximum(S / n, 1e-3); k = int(np.argmin(np.abs(np.log(m / r['m'])) + .06 * np.array([abs(i) + abs(j) for i in range(-2, 3) for j in range(-2, 3)]))); la, lo = P[k]
    j = api([(la, lo)], 'daily=river_discharge&start_date=2014-01-01&end_date=2021-12-31', 209)[0]['daily']; v = A(j['river_discharge']); doy = np.array([dt.date.fromisoformat(t).timetuple().tm_yday for t in j['time']]); C = []
    for c in range(3, 366, 5): d = np.abs(doy - c); s = v[(np.minimum(d, 365 - d) <= 15) & np.isfinite(v)]; C.append([float(f'{x:.3g}') for x in np.percentile(s, [5, 25, 50, 75, 95])])
    log(r['i'], 'riquadro', round(la, 3), round(lo, 3), 'media', round(float(np.nanmean(v)), 1), 'attesa', r['m']); return [round(la, 3), round(lo, 3), float(f'{np.nanmean(v):.3g}'), C[:73]]
def main(out):
    # calls already made today (UTC) by an earlier run: the free limit is for the day
    fu, day = f'{out}/uso.json', dt.datetime.utcnow().strftime('%Y-%m-%d'); U = json.load(open(fu)) if os.path.exists(fu) else {}; used[0] = float(U.get('n', 0)) if U.get('d') == day else 0.
    f = f'{out}/clim.json'; C = json.load(open(f)) if os.path.exists(f) else {}; T = [r for r in R if r['i'] in C]
    try:
        for r in R:
            if r['i'] not in C: C[r['i']] = climate(r); json.dump(C, open(f, 'w'), separators=(',', ':'))
    except StopIteration: log('per oggi basta:', len(C), 'fiumi su', len(R))
    json.dump({'d': day, 'n': used[0]}, open(fu, 'w')); used[0] = -1e9; T = [r for r in R if r['i'] in C and 1 / 3.2 < C[r['i']][2] / r['m'] < 3.2]; O = []      # a square too far from the known discharge is another stream: left out; today = dt.date.today()
    for k in range(0, len(T), 20):
        J = api([(C[r['i']][0], C[r['i']][1]) for r in T[k:k + 20]], 'daily=river_discharge,river_discharge_p25,river_discharge_p75&past_days=10&forecast_days=31', 60)
        for r, j in zip(T[k:k + 20], J):
            c = C[r['i']]; d = j['daily']; q = A(d['river_discharge']); g = lambda x: [None if not np.isfinite(v) else float(f'{v:.3g}') for v in x]
            if not np.isfinite(q[10]): log('senza dati', r['i']); continue
            O.append({'i': r['i'], 'n': r['n'], 'p': r['p'], 'c': r['c'], 'la': r['la'], 'lo': r['lo'], 'd0': d['time'][0], 'q': g(q), 'lq': g(A(d['river_discharge_p25'])), 'hq': g(A(d['river_discharge_p75'])), 'm': c[2], 'cl': c[3]})
    assert O; json.dump({'v': 1, 'made': int(time.time() * 1000), 'r': O}, open(f'{out}/oggi.json', 'w'), ensure_ascii=False, separators=(',', ':')); log('fatto', len(O), 'fiumi')
main(sys.argv[1])
