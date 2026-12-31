"""What the ECMWF model usually gets wrong at 2 m, place by place, learnt from the stations of Europe (airports, and from 31 December 2026 the national and regional networks of the "Adesso" map, kept hour by hour by tools/obs_syn.py) over the last 30 days, to correct the temperature read by touching the 15-Day map.
  python tools/stazioni.py fai STATE OUT.json        python tools/stazioni.py prova STATE        python tools/stazioni.py test
STATE = folder with stato.npz (observations at 00, 06, 12, 18 UTC and forecasts 24-42 hours ahead of the run of 00 UTC; the first time the last 45 days are fetched, then one day at a time).
error = forecast brought to the height of the station (higher than the ground of the model: with the air of the model; lower: 6.5 °C each 1000 m, as f3Up in fc3.js) minus observed; its mean over 30 days, night (00) and day (12) apart, pulled towards zero when the days are few.
At a place: mean of the stations around, weight exp(-(km/60)^2 - (height difference/250 m)^2), divided by (sum of the weights + 0.7), so far from the stations nothing changes; the hours between go from night to day with a cosine.
Proof on winter 2024-25, 1,947 stations: error 1.55 -> 1.35 °C where the station is, 1.57 -> 1.49 on hidden stations. Sources: METAR archive of Iowa State University (IEM), ECMWF open data (CC BY 4.0)."""
import os, sys, io, csv, json, gzip, time, datetime as dt, concurrent.futures as cf, urllib.request, urllib.error
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cubo
NET = 'IT FR ES PT DE CH AT SI HR BA RS ME AL GR MK BG RO HU SK CZ PL NL BE LU GB IE DK NO SE FI EE LV LT UA MD TR MT CY IS'.split(); HL = {24: 0, 30: 6, 36: 12, 42: 18}; H = dt.timedelta(hours=1); DAY = dt.timedelta(days=1)
def log(*a): print('[staz]', *a, flush=True)
def http(u):
    for k in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0 (foreclime.com)'}), timeout=180).read()
        except Exception as e: err = e; time.sleep(6 + 12 * k)
    log('non risponde', u[:120], repr(err)[:80])
def observed(a, b):
    """{id: (lat, lon, m, {time: °C})} of the full hours 00 06 12 18 UTC from day a to day b (b excluded); one country at a time, unhurried"""
    S = {}
    for n in NET:
        u = f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?network={n}__ASOS&data=tmpc&year1={a.year}&month1={a.month}&day1={a.day}&year2={b.year}&month2={b.month}&day2={b.day}&tz=Etc%2FUTC&format=onlycomma&latlon=yes&elev=yes&missing=empty&trace=T&direct=no&report_type=3&report_type=4'; raw = http(u); time.sleep(1.5)
        for r in csv.DictReader(io.StringIO((raw or b'').decode('utf8', 'replace'))):
            try: t = dt.datetime.strptime(r['valid'], '%Y-%m-%d %H:%M'); v = float(r['tmpc']); la, lo, el = float(r['lat']), float(r['lon']), float(r['elevation'])
            except (ValueError, KeyError, TypeError): continue
            h = (t + 30 * dt.timedelta(minutes=1)).replace(minute=0); d = abs((t - h).total_seconds()) / 60
            if h.hour % 6 or d > 20 or not -60 < v < 55: continue
            o = S.setdefault(r['station'], (la, lo, el, {}))[3]
            if h not in o or o[h][1] > d: o[h] = (v, d)
    return S
LIVE = 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/obs_syn.json.gz'
def networks(O, a, b):
    """adds to O the national and regional networks, from the file of the last three days"""
    raw = http(LIVE)
    if not raw: return
    j = json.loads(gzip.decompress(raw)); n = 0
    for h, q in j['h'].items():
        t = dt.datetime.strptime(h, '%Y%m%d%H')
        if a <= t < b:
            for k, (T, d) in q.items(): O.setdefault(k, (*j['s'][k], {}))[3][t] = (T, d); n += 1
    log('dalle reti nazionali e regionali', n, 'valori')
def grow(s, O, zs_of):
    """new stations of the networks join the state, with an empty past"""
    old = set(s['ids'].tolist()); new = sorted(k for k, v in O.items() if '|' in k and k not in old and v[2] is not None and -10 < v[2] < 3500)
    if not new: return s
    la, lo, el = (np.array([float(O[k][q]) for k in new]) for q in range(3)); zs = zs_of(la, lo)
    if zs is None: return s
    q = np.abs(el - zs) < 800; e = np.full((int(q.sum()), s['o'].shape[1]), np.nan, np.float32); add = dict(ids=np.array(new)[q], la=la[q], lo=lo[q], el=el[q], zs=zs[q], o=e, f=e.copy())
    return {k: np.concatenate([v, add[k]]) if k in add else v for k, v in s.items()}
def field(raw):
    import eccodes as e
    g = e.codes_new_from_message(raw); v = e.codes_get_values(g).reshape(e.codes_get(g, 'Nj'), e.codes_get(g, 'Ni')).astype(np.float32); o = e.codes_get(g, 'longitudeOfFirstGridPointInDegrees'); e.codes_release(g); return np.roll(v, int(round(((o + 180) % 360) / 360 * v.shape[1])), 1)
def at(F, la, lo):
    d = 360 / F.shape[1]; y, x = (90 - la) / d, (lo + 180) / d; i, j = np.floor(y).astype(int), np.floor(x).astype(int); a, b = y - i, x - j; J = (j + 1) % F.shape[1]; return (F[i, j] * (1 - a) + F[i + 1, j] * a) * (1 - b) + (F[i, J] * (1 - a) + F[i + 1, J] * a) * b
def model(run, h, la, lo, want, res='0p25'):
    p = f'{run:%Y%m%d}/00z/ifs/{res}/oper/{run:%Y%m%d}000000-{h}h-oper-fc'; raw = cubo.get([b + p + '.index' for b in cubo.EC]); o = {}
    for l in (raw or b'').decode().splitlines():
        if not l.strip(): continue
        r = json.loads(l); k = (r['param'], int(r['levelist']) if r['levtype'] == 'pl' else None)
        if k in want and (q := cubo.get([b + p + '.grib2' for b in cubo.EC], (r['_offset'], r['_offset'] + r['_length'] - 1))): o[k] = at(field(q), la, lo)
    return o
WANT = {('2t', None)} | {(k, l) for k in ('t', 'gh') for l in (925, 850, 700)}
def gradient(T, Z, top=600.):
    zt = Z[0] + top; o = np.full(T[0].shape, -6.5); done = np.zeros(T[0].shape, bool)
    for k in range(1, len(T)): m = ~done & (Z[k] >= zt); d = np.maximum(Z[k] - Z[k - 1], 1); o[m] = ((T[k - 1] + (T[k] - T[k - 1]) * (zt - Z[k - 1]) / d - T[0]) / top * 1000)[m]; done |= m
    return np.clip(o, -9.8, 8)
def raised(f, zs, el):
    """2 m temperature of the model at the true height"""
    t = f[('2t', None)] - 273.15; Z, T = [zs], [t]
    for l in (925, 850, 700): u = f[('gh', l)] > zs + 20; Z.append(np.where(u, f[('gh', l)], zs)); T.append(np.where(u, f[('t', l)] - 273.15, t))
    d = el - zs; return t + np.clip(d / 1000 * np.where(d < 0, -6.5, gradient(T, Z)), -6, 6)
def state(d, today, back=45):
    """the state brought up to yesterday"""
    f = f'{d}/stato.npz'; os.makedirs(d, exist_ok=True); s = dict(np.load(f)) if os.path.exists(f) else None; last = dt.datetime.strptime(str(s['last']), '%Y%m%d') if s else today - back * DAY
    if last < today - DAY:
        a = last + DAY if s else last; O = observed(a, today); networks(O, a, today); air = {k: v for k, v in O.items() if '|' not in k}
        if not s:
            ids = sorted(k for k, v in air.items() if len(v[3]) > 60 and -10 < v[2] < 3500 and 27 < v[0] < 72 and -25 < v[1] < 45); la, lo, el = (np.array([O[k][q] for k in ids]) for q in range(3)); zs = model(today - DAY, 0, la, lo, {('z', None)}).get(('z', None))
            if zs is None: raise SystemExit('manca il suolo del modello')
            zs = zs / 9.80665; q = np.abs(el - zs) < 800; s = dict(ids=np.array(ids)[q], la=la[q], lo=lo[q], el=el[q], zs=zs[q], t=np.array([], 'U10'), o=np.zeros((q.sum(), 0), np.float32), f=np.zeros((q.sum(), 0), np.float32))
        s = grow(s, O, lambda la, lo: (lambda z: None if z is None else z / 9.80665)(model(today - DAY, 0, la, lo, {('z', None)}).get(('z', None))))
        V = [a + k * 6 * H for k in range(int((today - a).days) * 4)]
        def one(v):
            h = next(k for k, x in HL.items() if x == v.hour); r = model(v - h * H, h, s['la'], s['lo'], WANT); return raised(r, s['zs'], s['el']).astype(np.float32) if set(r) == WANT else np.full(s['la'].size, np.nan, np.float32)
        with cf.ThreadPoolExecutor(6) as ex: F = list(ex.map(one, V))
        o = np.array([[O[k][3].get(v, (np.nan,))[0] if k in O else np.nan for v in V] for k in s['ids'].tolist()], np.float32); s['t'] = np.concatenate([s['t'], [f'{v:%Y%m%d%H}' for v in V]])[-240:]; s['o'] = np.concatenate([s['o'], o], 1)[:, -240:]; s['f'] = np.concatenate([s['f'], np.stack(F, 1)], 1)[:, -240:]; s['last'] = f'{today - DAY:%Y%m%d}'; np.savez_compressed(f, **s)
    log('stazioni', len(s['ids']), 'tempi', len(s['t']), 'osservazioni', int(np.isfinite(s['o']).sum())); return s
def bias(E, hr, k, hour, days=30):
    """mean error of each station at that hour in the days before the time k; and the number of days"""
    q = [m for m in range(max(0, k - days * 4), k) if hr[m] == hour]; e = E[:, q]; e = np.where(np.abs(e) > 12, np.nan, e); n = np.isfinite(e).sum(1); return np.nansum(e, 1) / np.maximum(n, 1) * n / (n + 6.), n
def around(la, lo, el, A, b, n, km=60.):
    """correction at the places, from the stations A = (la, lo, el)"""
    d = cubo.km((la[:, None], lo[:, None]), (A[0][None], A[1][None])); w = np.exp(-(d / km) ** 2 - ((el[:, None] - A[2][None]) / 250) ** 2) * (n > 10); return (w @ b) / (w.sum(1) + .7)
def prova(s):
    hr = np.array([int(t[8:]) for t in s['t']]); E = s['f'] - s['o']; E[np.abs(E) > 20] = np.nan; rng = np.random.default_rng(3); hid = rng.random(len(s['la'])) < .25; A = (s['la'][~hid], s['lo'][~hid], s['el'][~hid]); B = (s['la'][hid], s['lo'][hid], s['el'][hid]); R = {}
    for k in range(len(hr)):
        if k < 100: continue
        k0 = k - 8; b = {h: bias(E, hr, k0, h) for h in (0, 12)}; w = .5 - .5 * np.cos(2 * np.pi * hr[k] / 24); own = b[0][0] * (1 - w) + b[12][0] * w; nb = around(*B, A, own[~hid], np.minimum(b[0][1], b[12][1])[~hid]); r = R.setdefault(int(hr[k]), [[], [], [], []]); e = E[:, k]
        r[0].append(np.nanmean(np.abs(e))); r[1].append(np.nanmean(np.abs(e - own))); r[2].append(np.nanmean(np.abs(e[hid]))); r[3].append(np.nanmean(np.abs(e[hid] - nb)))
    for h, r in sorted(R.items()): log(f'ore {h:02d} UTC, {len(r[0])} giorni: dove c è la stazione {np.mean(r[0]):.2f} -> {np.mean(r[1]):.2f} | stazioni nascoste {np.mean(r[2]):.2f} -> {np.mean(r[3]):.2f} | giorni migliorati {np.mean(np.array(r[3]) < np.array(r[2])) * 100:.0f}%')
    net = np.array(['|' in i for i in s['ids'].tolist()]); q = hid & net
    if q.sum() > 50:   # the networks have a past: which distance is right on hidden stations of theirs?
        for km in (60., 30., 15.):
            r = []
            for k in range(max(100, len(hr) - 40), len(hr)):
                b = {h: bias(E, hr, k - 8, h) for h in (0, 12)}; n = np.minimum(b[0][1], b[12][1])
                if (n[net] > 10).sum() < 200 or not np.isfinite(E[q, k]).any(): continue
                w = .5 - .5 * np.cos(2 * np.pi * hr[k] / 24); own = b[0][0] * (1 - w) + b[12][0] * w; nb = around(s['la'][q], s['lo'][q], s['el'][q], A, own[~hid], n[~hid], km); r.append((np.nanmean(np.abs(E[q, k])), np.nanmean(np.abs(E[q, k] - nb))))
            if r: log(f'reti, stazioni nascoste, raggio {km:.0f} km, {len(r)} tempi: {np.mean(r, 0)[0]:.2f} -> {np.mean(r, 0)[1]:.2f}')
    return R
def fai(s, out):
    hr = np.array([int(t[8:]) for t in s['t']]); E = s['f'] - s['o']; E[np.abs(E) > 20] = np.nan; b0, n0 = bias(E, hr, len(hr), 0); b1, n1 = bias(E, hr, len(hr), 12); q = np.minimum(n0, n1) > 10
    json.dump({'made': int(time.time()), 'last': str(s['last']), 's': [[round(float(a), 3), round(float(o), 3), round(float(e)), round(float(x), 1), round(float(y), 1)] for a, o, e, x, y in zip(s['la'][q], s['lo'][q], s['el'][q], b0[q], b1[q])]}, open(out, 'w'), separators=(',', ':')); log('scritte', int(q.sum()), 'media notte', round(float(b0[q].mean()), 2), 'giorno', round(float(b1[q].mean()), 2))
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); rng = np.random.default_rng(1); hr = np.array([0, 6, 12, 18] * 40); E = np.where(hr == 0, 2., 0)[None] + rng.normal(0, .5, (5, 160)); b, n = bias(E.astype(np.float32), hr, 160, 0); c('bias of the night', np.all(np.abs(b - 2 * 30 / 36) < .3) and n[0] == 30)
    A = (np.array([45.]), np.array([9.]), np.array([100.])); x = around(np.array([45., 45., 48.]), np.array([9., 9., 9.]), np.array([100., 1200., 100.]), A, np.array([2.]), np.array([30])); c('near yes, high and far no', abs(x[0] - 2 / 1.7) < .01 and abs(x[1]) < .01 and abs(x[2]) < .01)
    s = dict(ids=np.array(['AAA']), la=np.array([45.]), lo=np.array([9.]), el=np.array([100.]), zs=np.array([90.]), t=np.array(['2026123100']), o=np.ones((1, 1), np.float32), f=np.ones((1, 1), np.float32), last=np.array('20261230')); g = grow(s, {'AAA': (45., 9., 100., {}), 'n|1|2': (46., 9., 200., {}), 'n|1|3': (46., 9., 2000., {})}, lambda la, lo: la * 0 + 150)
    c('new stations join, not the ones far from the ground of the model', g['ids'].tolist() == ['AAA', 'n|1|2'] and g['o'].shape == (2, 1) and np.isnan(g['o'][1, 0]) and g['zs'][1] == 150)
    F = np.arange(4)[None].repeat(3, 0).astype(np.float32); c('between the points', abs(at(F, np.array([45.]), np.array([-135.]))[0] - .5) < 1e-6); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__':
    a = sys.argv[1]
    if a == 'test': sys.exit(0 if test() else 1)
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, hour=0, minute=0, second=0, microsecond=0); s = state(sys.argv[2], now)
    if a == 'prova': prova(s)
    if a == 'fai': prova(s); fai(s, sys.argv[3])
