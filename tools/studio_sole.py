"""Study (by hand, workflow "probe"): do the clouds of the models say where the sun is, also above the low clouds? Against the minutes of sunshine measured by MeteoSwiss (SwissMetNet, open data, CC BY),
158 stations from 200 to 3600 m, hours 9-15 UTC, November-February. Weights learned on winter 2025-26, tested on November-December 2026."""
import urllib.request as U, csv, io, json, time, numpy as np, datetime as dt
from concurrent.futures import ThreadPoolExecutor
B = 'https://data.geo.admin.ch/ch.meteoschweiz.ogd-smn/'
def get(u, n=3):
    for k in range(n):
        try: return U.urlopen(U.Request(u, headers={'User-Agent': 'foreclime.com'}), timeout=60).read()
        except Exception as e:
            if k == n - 1: raise
            time.sleep(8)
M = list(csv.DictReader(io.StringIO(get(B + 'ogd-smn_meta_stations.csv').decode('latin1')), delimiter=';')); print(len(M), list(M[0])[:16])
S = [(m['station_abbr'].lower(), float(m['station_coordinates_wgs84_lat']), float(m['station_coordinates_wgs84_lon']), float(m['station_height_masl'] or 0)) for m in M if m['station_coordinates_wgs84_lat']]
PER = [(dt.date(2025, 11, 1), dt.date(2026, 2, 28)), (dt.date(2026, 11, 1), dt.date(2026, 12, 30))]
def obs(s):
    o = {}
    for f in ('h_recent', 'h_historical_2020-2029'):
        try: t = get(f'{B}{s[0]}/ogd-smn_{s[0]}_{f}.csv').decode('latin1')
        except Exception: continue
        for r in csv.DictReader(io.StringIO(t), delimiter=';'):
            v = r.get('sre000h0'); w = r['reference_timestamp']
            if v in (None, ''): continue
            d = dt.datetime.strptime(w[:16], '%d.%m.%Y %H:%M')
            if any(a <= d.date() <= b for a, b in PER): o[d] = float(v)
    return o
with ThreadPoolExecutor(6) as ex: O = list(ex.map(obs, S))
K = [i for i, o in enumerate(O) if len(o) > 800]; S = [S[i] for i in K]; O = [O[i] for i in K]; print('stazioni con sole misurato', len(S), 'sopra 1000 m', sum(s[3] > 1000 for s in S))
H = (9, 10, 11, 12, 13, 14, 15); R = {}
MODS = {"icon_d2": ("https://historical-forecast-api.open-meteo.com/v1/forecast", "icon_d2", ""), "icon_eu il giorno prima": ("https://previous-runs-api.open-meteo.com/v1/forecast", "icon_eu", "_previous_day1"), "icon_eu due giorni prima": ("https://previous-runs-api.open-meteo.com/v1/forecast", "icon_eu", "_previous_day2")}
for mod in MODS:
    U0, M0, SX = MODS[mod]
    for pi, (a, b) in enumerate(PER):
        for i in range(0, len(S), 20):
            q = S[i:i + 20]; u = f'{U0}?latitude={",".join("%.4f" % s[1] for s in q)}&longitude={",".join("%.4f" % s[2] for s in q)}&elevation={",".join(["nan"] * len(q))}&start_date={a}&end_date={b}&hourly={",".join(f"cloud_cover_{c}{SX}" for c in ("low", "mid", "high"))}&models={M0}&cell_selection=nearest&timezone=GMT'
            J = json.loads(get(u)); J = J if isinstance(J, list) else [J]
            for k, j in enumerate(J):
                h = j['hourly']; T = [dt.datetime.fromisoformat(t) for t in h['time']]; C = np.array([[np.nan if v is None else v for v in h['cloud_cover_' + c + SX]] for c in ('low', 'mid', 'high')]) / 100
                for n in range(1, len(T)):
                    o = O[i + k].get(T[n])
                    if T[n].hour in H and o is not None and np.isfinite(C[:, n - 1:n + 1]).all(): R.setdefault((mod, pi), []).append((i + k, T[n].toordinal(), T[n].hour, *C[:, n - 1:n + 1].mean(1), o / 60))
            time.sleep(25)
Z = np.array([s[3] for s in S])
def sole(x, a, b): return (1 - x[:, 3]) * (1 - a * x[:, 4]) * (1 - b * x[:, 5])
# the sun is hidden by the mountains in some hours at some stations: the hours that never pass 45 minutes in a winter are left out
for mod in MODS:
    if (mod, 0) not in R or (mod, 1) not in R: print('\n==', mod, 'senza dati', [(k[1], len(v)) for k, v in R.items() if k[0] == mod]); continue
    L, V = np.array(R[mod, 0]), np.array(R[mod, 1]); ok = {(i, h) for i in range(len(S)) for h in H if (lambda q: len(q) > 20 and np.percentile(q, 95) > .75)(L[(L[:, 0] == i) & (L[:, 2] == h), 6])}
    L, V = (x[[(int(r[0]), int(r[2])) in ok for r in x]] for x in (L, V)); a, b = 1, 0; V = np.concatenate([L, V]); print('\n==', mod, 'pesi nubi medie e alte', round(a, 2), round(b, 2), 'casi', len(L), len(V))
    p, o, z = sole(V, a, b), V[:, 6], Z[V[:, 0].astype(int)]
    for n, m in (('tutte', z > 0), ('sotto 600 m', z < 600), ('600-1000', (z >= 600) & (z < 1000)), ('1000-1800', (z >= 1000) & (z < 1800)), ('sopra 1800', z >= 1800)):
        A, B_ = p[m] >= .5, o[m] >= .5; print(f'{n:12} n {m.sum():6} sole vero {B_.mean():.2f} previsto {A.mean():.2f} · giusti {(A == B_).mean():.2f} · quando dice sole c\'è {(A & B_).sum() / max(1, A.sum()):.2f} · sole trovato {(A & B_).sum() / max(1, B_.sum()):.2f} · con soglia 70%: {(o[m][p[m] >= .7] >= .5).mean():.2f}')
    # days of low clouds: the lowlands without sun and the heights in the sun, at noon
    lo, hi = V[:, 2] == 12, None; D = {}
    for r, pp in zip(V[lo], p[lo]): D.setdefault(int(r[1]), []).append((Z[int(r[0])], r[6], pp))
    G = {d: np.array(x) for d, x in D.items()}; N = [d for d, x in G.items() if (x[x[:, 0] < 600, 1] >= .5).mean() < .25 and (x[x[:, 0] > 1500, 1] >= .5).mean() > .7]
    M_ = [d for d, x in G.items() if (x[x[:, 0] < 600, 2] >= .5).mean() < .25 and (x[x[:, 0] > 1500, 2] >= .5).mean() > .7]; print('giorni di mare di nubi alle 12: veri', len(N), 'previsti', len(M_), 'in comune', len(set(N) & set(M_)), 'su', len(G))
    def top(x, c):      # the height that best divides the stations without sun (below) from those in the sun
        C = np.arange(400, 2400, 50); e = [((x[:, 0] >= q) != (x[:, c] >= .5)).mean() for q in C]; e = np.array(e); return C[np.abs(e - e.min()) < 1e-9].mean(), e.min()
    E = [(top(G[d], 1), top(G[d], 2)) for d in N if d in M_]
    if E: dz = np.array([y[0] - x[0] for x, y in E]); print('quota delle nubi: errore medio', round(float(np.abs(dz).mean())), 'm, scarto', round(float(dz.mean())), 'm, entro 200 m', round(float((np.abs(dz) <= 200).mean()), 2), [(round(x[0]), round(y[0])) for x, y in E][:12])
