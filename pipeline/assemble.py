"""Season Weatherz – builds data.json from the processed fields."""
import re
import datetime as dt, numpy as np, io, csv
from scipy.stats import norm
SCN = ('A', 'B', 'C', 'D')     # A/B: split by temperature · C/D: split by pressure (each pair sums to 1)
MM = {'Torino': ([3, 2, 4, 8.5], 2617), 'Milano': ([3.5, 2.5, 4.5, 9], 2404), 'Bolzano': ([1.5, 0.5, 3, 8], 2791), 'Bologna': ([3.5, 2.5, 4.5, 9], 2259),
      'Firenze': ([6.5, 6, 7.5, 10.5], 1821), "L'Aquila": ([3.5, 2.5, 3.5, 6.5], 2514), 'Roma': ([9, 8, 8.5, 11.5], 1415), 'Campobasso': ([4.5, 3.5, 4, 7], 2346),
      'Potenza': ([4, 3, 3.5, 6], 2472), 'Napoli': ([10.5, 9.5, 10, 12.5], 1034), 'Bari': ([10, 9, 9.5, 12], 1185), 'Palermo': ([13, 12, 12, 13.5], 751),
      "Cortina d'Ampezzo": ([-2.5, -3.5, -2.5, 1], 4000)}
DTR = {'Roma': 9, 'Bari': 7, 'Firenze': 9, "Cortina d'Ampezzo": 10}
FOGBASE = {'Pianura Padana': 7.0, 'Valdarno fiorentino': 3.0, 'Frusinate (Valle del Sacco)': 4.5, 'Valle Umbra e Conca ternana': 4.0, 'Conca aquilana': 3.0, 'Piana di Benevento': 3.5}
r2 = lambda a, k=2: [None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), k) for v in a]

def make(today, D0, NDAY, iv, labels, SC, stats, pstats, POINTS, slead, cpc, prev, CFG):
    CFG = dict(CFG)
    N = len(iv); edges = [(a - D0).days for a, b, k in iv] + [NDAY]
    mids = [(edges[i] + edges[i + 1] - 1) / 2 for i in range(N)]
    T = np.arange(NDAY)
    prob = {s: [float(SC[i][s]['p']) if s in SC[i] else 0.0 for i in range(N)] for s in SCN}
    daily = lambda vals: np.interp(T, mids, vals)
    pD = {s: daily(prob[s]) for s in SCN}
    for pair in (('A', 'B'), ('C', 'D')):
        tot = sum(pD[s] for s in pair); tot = np.where(tot > 0, tot, 1)
        for s in pair: pD[s] = pD[s] / tot
    def scen(i, s): return s if s in stats['iv'][i] else {'C': 'A', 'D': 'B'}.get(s, 'B')
    def series(fn):  # per scenario daily curve from per-interval values
        return {s: r2(daily([fn(i, scen(i, s)) for i in range(N)])) for s in SCN}
    wd = today.weekday()   # 0 = Monday, 3 = Thursday
    nxt = today + dt.timedelta(days={0: 1, 1: 2, 2: 1, 3: 2, 4: 1, 5: 2, 6: 1}[wd])   # runs every 42 h: Mon, Tue (late), Thu, Sat
    D = {'updated': today.isoformat(), 'next': nxt.isoformat(), 'run': 'weekly' if wd == 0 else 'midweek', 'd0': D0.isoformat(), 'ndays': NDAY,
         'periods': labels, 'kinds': [k for a, b, k in iv], 'edges': edges, 'probs': {s: r2(prob[s], 3) for s in SCN},
         'pDaily': {s: r2(pD[s], 3) for s in SCN}, 'hasC': any(prob['C'][i] > 0 for i in range(N)), 'pairs': [['A', 'B'], ['C', 'D']],
         'scenarios': {'A': {'name': 'Mite', 'desc': 'Il gruppo di membri più caldo: correnti atlantiche o anticiclone dal sud-ovest'},
                       'B': {'name': 'Freddo', 'desc': 'Il gruppo di membri più freddo: blocco al nord e aria fredda verso l\'Italia'},
                       'C': {'name': 'Anticiclonico', 'desc': 'I membri con pressione più alta sull\'Italia: tempo stabile, inversioni, nebbie e gelate notturne'},
                       'D': {'name': 'Perturbato', 'desc': 'I membri con pressione più bassa sull\'Italia: perturbazioni, piogge, neve in montagna e venti'}},
         'slead': slead}
    # phases
    D['phases'] = {'CN': series(lambda i, s: stats['iv'][i][s]['areas']['CN']), 'CS': series(lambda i, s: stats['iv'][i][s]['areas']['CS'])}
    D['jet'] = {k: series(lambda i, s, k=k: stats['iv'][i][s]['jet'][k]) for k in ('Europa', 'Italia')}
    # weeks (12) for weekly charts
    weeks = []
    for i, (a, b, k) in enumerate(iv):
        n = 1 if k == 'w' else 2
        for j in range(n): weeks.append((i, a + dt.timedelta(days=7 * j)))
    MESI = ['', 'gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic']
    D['weeks'] = [f'{d.day} {MESI[d.month]}' for i, d in weeks]; D['weekDays'] = [(d - D0).days + 3 for i, d in weeks]
    cold, warm = [], []
    for i, d in weeks:
        st = stats['iv'][i]; xbar = sum(st['probs'][s] * 0.5 * (st[s]['areas']['CN'] + st[s]['areas']['CS']) for s in st['probs'])
        m = xbar + SC[i]['itdev']; thr = 1.0 if iv[i][2] == 'w' else 0.7
        cold.append(int(round(100 * np.mean(m < -2.0 * thr)))); warm.append(int(round(100 * np.mean(m > 2.5 * thr))))
    D['cold'], D['warm'] = cold, warm
    # cities: frost, ice, hdd
    cities = {}
    for n, (mm, gg) in MM.items():
        if n not in pstats: continue
        dd = [D0 + dt.timedelta(days=int(t)) for t in T]
        # monthly means at mid-month -> daily climatology
        def clim(d):
            xs = [dt.date(d.year if d.month != 12 else d.year, 12, 15), dt.date(d.year + (1 if d.month == 12 else 0), 1, 15), dt.date(d.year + (1 if d.month == 12 else 0), 2, 14), dt.date(d.year + (1 if d.month == 12 else 0), 3, 15)]
            return float(np.interp((d - xs[0]).days, [(x - xs[0]).days for x in xs], mm))
        cl = np.array([clim(d) for d in dd])
        ia = np.searchsorted(edges, T, side='right') - 1
        def an(key, s): return np.array([pstats[n][i][scen(i, s) if scen(i, s) in pstats[n][i] else 'A'][key] for i in ia])
        o = {'lon': POINTS[n]['lon'], 'lat': POINTS[n]['lat'], 'elev': POINTS[n]['elev']}
        for key, half, nm in (('tmin', -1, 'frost'), ('tmax', 1, 'ice')):
            c = cl + half * DTR.get(n, 8) / 2
            o[nm] = {'N': int(round(norm.cdf((0 - c) / 3.0).sum()))}
            for s in SCN: o[nm][s] = int(round(norm.cdf((0 - (c + an(key, s))) / 3.0).sum()))
        if gg < 4000:
            H = lambda x: np.cumsum(np.maximum(0, 20 - (cl + x)))
            o['hdd'] = {'N': r2(H(0 * cl), 0), 'gg': gg}
            for s in SCN: o['hdd'][s] = r2(H(an('tmean', s)), 0)
        cities[n] = o
    D['cities'] = cities; D['gasPrice'] = (prev or {}).get('gasPrice', 1.79)
    # snow line, risk, wind, fog, uncertainty
    sv = lambda i, s: stats['iv'][i][scen(i, s)]
    D['snowline'] = {m: {**{s: [round(sv(i, s)['mnt'][m]) for i in range(N)] for s in SCN}, 'N': [round(stats['iv'][i]['A']['mnt0'][m]) for i in range(N)]} for m in stats['iv'][0]['A']['mnt']}
    sig = lambda x: 1 / (1 + np.exp(-x))
    fog_base = {'Nord-Ovest': 1.0, 'Nord-Est': 1.0, 'Centro tirrenico': 0.55, 'Centro adriatico': 0.35, 'Sud': 0.3, 'Sicilia': 0.1, 'Sardegna': 0.15}
    def rv(kind, reg, i):
        v = 0
        for s, p in stats['iv'][i]['probs'].items():
            r = stats['iv'][i][s]['reg'][reg]
            if kind == 'freddo': x = sig((-r['tmean'] - 1.0) / 0.5)
            elif kind == 'neve': x = np.clip(r['snow'] / (12 * stats['iv'][i]['days'] / 15), 0, 1) * sig((-r['tmean'] - 0.3) / 0.5)
            elif kind == 'pioggia': x = sig((r['p'] - 30) / 9)
            elif kind == 'smog': x = r['stag']
            else: x = 0.8 * fog_base[reg] * sig((r['z'] - 10) / 8)
            v += p * x
        return int(np.digitize(v, [0.15, 0.3, 0.5]))
    regs = list(stats['iv'][0]['A']['reg'])
    D['risk'] = {k: {r: [rv(k, r, i) for i, d in weeks] for r in regs} for k in ('freddo', 'neve', 'pioggia', 'nebbia', 'smog')}
    def dirname(u, v):
        ang = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
        return ['Tramontana', 'Grecale/Bora', 'Levante', 'Scirocco', 'Ostro', 'Libeccio', 'Ponente', 'Maestrale'][int(((ang + 22.5) % 360) // 45)]
    D['wind'] = {}
    for sea in stats['iv'][0]['A']['sea']:
        lv = []
        for i, d in weeks:
            r = sum(p * np.clip((stats['iv'][i][s]['sea'][sea]['sp'] - 2) / 6, 0, 1) for s, p in stats['iv'][i]['probs'].items())
            lv.append(0 if r < 0.25 else 1 if r < 0.45 else 2)
        mid = N // 2; a_, b_ = stats['iv'][mid]['A']['sea'][sea], stats['iv'][mid][scen(mid, 'B')]['sea'][sea]
        D['wind'][sea] = {'lv': lv, 'dirA': dirname(a_['u'], a_['v']), 'dirB': dirname(b_['u'], b_['v'])}
    D['fog'] = {}
    for n, base in FOGBASE.items():
        o = {s: [round(pstats[n][i][scen(i, s) if scen(i, s) in pstats[n][i] else 'A']['fog'], 1) for i in range(N)] for s in SCN}
        o['N'] = [round(base * stats['iv'][i]['days'] / 15 * (1.0 if iv[i][0].month in (12, 1) else 0.8 if iv[i][0].month == 2 else 0.5), 1) for i in range(N)]
        D['fog'][n] = o
    D['uncert'] = {}
    for a in ('Nord', 'Centro', 'Sud', 'Isole'):
        u = []
        for i in range(N):
            st = stats['iv'][i]; xs = {s: st[s]['areas'][a] for s in st['probs']}; xb = sum(st['probs'][s] * xs[s] for s in xs)
            u.append(round(float(np.sqrt(sum(st['probs'][s] * (xs[s] - xb) ** 2 for s in xs) + slead[i] ** 2)), 2))
        D['uncert'][a] = u
    # indices: AO/NAO from NOAA CPC GEFS; others carried from previous week
    D['indices'] = indices(today, D0, NDAY, cpc, prev)
    if MJOX: D['mjo'] = dict(MJOX)
    if cpc.get('block'): D['block'] = cpc['block']
    D['nh'] = next(({'A': d['A'], 'B': d['B']} for d in D['indices'] if d['n'].startswith('AO')), None)
    shift = lambda arr: carry(arr, (D0 - dt.date.fromisoformat(prev.get('d0', '2026-12-15'))).days if prev else 0, NDAY)
    D['strat'] = dict(STRATX)          # GFS 10 hPa wind at 60N (16 days) and its climatology; the hand-drawn curves of the first report are gone
    D['weights'] = {'periods': labels, 'sources': [
        {'n': 'ECMWF EC46 (ensemble, 50 membri)', 'col': '#1b4f8a', 'w': [90 if k == 'w' else 0 for a, b, k in iv]},
        {'n': 'ECMWF SEAS5 (stagionale)', 'col': '#2a9d8f', 'w': [0 if k == 'w' else 85 for a, b, k in iv]},
        {'n': 'Indici NOAA CPC e climatologia', 'col': '#9a9a9a', 'w': [10 if k == 'w' else 15 for a, b, k in iv]}],
        'rel': [[('Alta' if s_ < 0.6 else 'Medio-alta' if s_ < 0.8 else 'Media' if s_ < 1.0 else 'Bassa' if s_ < 1.2 else 'Molto bassa'), round(1.3 - s_, 2)] for s_ in slead]}
    D['outlooks'] = (prev or {}).get('outlooks', [])
    D['verif'] = verif(prev, today, iv, stats, CFG.get('_obs_fn', lambda a, b: None))
    D['credits'] = ('ECMWF EC46 e SEAS5 tramite Open-Meteo (CC BY 4.0) · Copernicus C3S · NOAA CPC (indici AO, NAO, ENSO) · CAMS (qualità dell\'aria) · '
                    'ERA5 (verifica) · orografia NOAA ETOPO 2022 · cartografia Natural Earth · comuni ISTAT')
    D['maps'] = {'kinds': {'t': 'T massima', 'n': 'T minima', 'p': 'Precipitazioni', 's': 'Neve', 'q': 'Quota neve', 'f': 'Nebbia', 'a': 'Ristagno aria', 'z': 'Pressione', 'j': 'Getto', 'u': 'Incertezza'}}
    return D

def carry(arr, shift, n):
    if not arr: return arr
    a = list(arr)[max(shift, 0):]
    return (a + [a[-1]] * n)[:n] if a else [arr[-1]] * n

def parse_csv(txt):
    return list(csv.DictReader(io.StringIO(txt))) if txt else []

MJOX = {}
STRATX = {}
def indices(today, D0, NDAY, cpc, prev):
    out = []
    old = {d['n']: d for d in (prev or {}).get('indices', [])}
    sh = (D0 - dt.date.fromisoformat(prev.get('d0', '2026-12-15'))).days if prev else 0
    def from_gefs(name, key_obs, key_fc, lim, meta, trim=False):
        o = dict(meta); fc = parse_csv(cpc.get(key_fc)); ob = parse_csv(cpc.get(key_obs))
        today_v = None
        if ob:
            v = [float(r[list(r)[-1]]) for r in ob[-7:] if r[list(r)[-1]] not in ('', 'nan')]
            today_v = float(np.mean(v)) if v else None
        if fc:
            vcol = [c for c in fc[0] if c.endswith('index')][0]
            last_init = max(r['time'] for r in fc if r['lead'] == '0')
            rows = [r for r in fc if r['time'] >= last_init or r.get('valid_time', '') >= last_init]
            by = {}
            for r in rows:
                if r['time'] < last_init: continue
                vd = dt.date.fromisoformat(r.get('valid_time') or r['time']); k = (vd - D0).days
                if 0 <= k < NDAY: by.setdefault(k, []).append(float(r[vcol]))
            if by:
                ks = sorted(by); hi = [np.percentile(by[k], 75) for k in ks]; lo = [np.percentile(by[k], 25) for k in ks]
                kmax = ks[-1]
                tail = np.arange(kmax + 1, NDAY)
                A = np.interp(np.arange(NDAY), ks + list(tail), hi + list(hi[-1] * np.exp(-(tail - kmax) / 25.0)))
                B = np.interp(np.arange(NDAY), ks + list(tail), lo + list(lo[-1] * np.exp(-(tail - kmax) / 25.0)))
                spread = np.clip((np.arange(NDAY) - kmax) / 30.0, 0, 1)
                o['A'] = r2(A + spread * 0.6 * lim / 3); o['B'] = r2(B - spread * 0.6 * lim / 3)
                if trim: o['A'], o['B'] = o['A'][:kmax + 1], o['B'][:kmax + 1]     # only the days the model really covers
                o['today'] = round(today_v if today_v is not None else (A[0] + B[0]) / 2, 2); o['auto'] = True
                return o
        p = old.get(meta['n'])
        if p: o.update(A=carry(p['A'], sh, NDAY), B=carry(p['B'], sh, NDAY), today=p['today'], auto=False)
        return o
    PJ = cpc.get('proj') or {}
    def proj_curve(name, nm):
        P_ = PJ.get(name)
        if not P_ or not any(v is not None for v in P_[nm]): return None
        xs = [m for m, v in zip(P_['mid'], P_[nm]) if v is not None]; ys = [v for v in P_[nm] if v is not None]
        t = np.arange(NDAY); c = np.interp(t, xs, ys); last = xs[-1]
        return np.where(t > last, ys[-1] * np.exp(-(t - last) / 25.0), c)     # beyond the last model value: back towards zero, no flat repetition
    def blend(o, name):
        """daily GEFS curve in the first 10 days, then the projection from the EC46/SEAS5 pressure fields (scenarios A and B)"""
        a_, b_ = proj_curve(name, 'A'), proj_curve(name, 'B')
        if a_ is None: return o
        t = np.arange(NDAY); w = np.clip((t - 7) / 7, 0, 1)
        A0 = np.array(o.get('A') or a_, float); B0 = np.array(o.get('B') or b_, float)
        o['A'] = r2((1 - w) * A0 + w * a_); o['B'] = r2((1 - w) * B0 + w * b_); o['ab'] = True
        o['w'] = (o.get('w', '').split(' · proiezione')[0]) + ' · proiezione dai campi di pressione dei modelli dopo 10 giorni'
        return o
    out.append(from_gefs('NAO', 'nao_obs', 'nao_fc', 3, dict(n='NAO – Oscillazione Nord Atlantica', u='dev. std', lim=3, ab=True, pos='Atlantico attivo, Italia mite', neg='blocchi, freddo e perturbazioni verso il Mediterraneo', w='peso 18% · verso −0,6')))
    out.append(from_gefs('AO', 'ao_obs', 'ao_fc', 4, dict(n='AO – Oscillazione Artica', u='dev. std', lim=4, ab=True, pos='freddo chiuso al polo', neg='aria artica verso le medie latitudini', w='insieme al vortice: peso 14% · verso −0,6')))
    blend(out[0], 'NAO'); blend(out[1], 'AO')
    # PNA: daily GEFS index (NOAA CPC), only over the 2 weeks the model covers: its centres are over the Pacific and North America, outside our model grid
    try:
        pna = from_gefs('PNA', 'pna_obs', 'pna_fc', 3, dict(n='PNA – Pacifico-Nord America', u='dev. std', lim=3, ab=True, pos='dorsale sulle Montagne Rocciose: il getto si ondula e l\'Atlantico rallenta', neg='flusso teso sul Pacifico e sul Nord America: getto atlantico più forte', w='influenza indiretta sull\'Europa · previsione GEFS a 2 settimane'), trim=True)
        if pna.get('A'): out.append(pna)
    except Exception as e: print('PNA non elaborato', e)
    # PNA removed: its centres of action are over the Pacific, outside the model grid used for the projections
    # monthly CPC teleconnections: EA and Scandinavia
    tele = cpc.get('tele')
    if tele:
        try:
            NUM = re.compile(r'-?\d+(?:\.\d+)?')
            rows = [[float(x) for x in NUM.findall(l)] for l in tele.splitlines() if l.strip()[:4].isdigit()]
            rows = [r for r in rows if len(r) >= 11 and r[3] > -90 and r[8] > -90]
            last = rows[-1]; ea = last[3]; sca = last[8]
            wp = last[4]; eawr = last[7] if len(last) > 7 else None; pol = last[10] if len(last) > 10 else None
            if pol is not None and pol > -90:
                o_ = next((x for x in out if x['n'].startswith('POL')), None) or dict(n='POL – Polare/Eurasia', u='dev. std', lim=2.5, ab=False, monthly=True, pos='bassa sul Polo e alta sulla Siberia: vortice polare compatto', neg='alta sul Polo e bassa sulla Siberia: aria artica più facile verso l\'Eurasia', w='indice mensile NOAA CPC · influenza indiretta sull\'Europa')
                o_.update(today=round(pol, 2), A=[round(pol, 2)] * NDAY, B=[round(pol, 2)] * NDAY, auto=True, ab=False, monthly=True)
                if o_ not in out: out.append(o_)
            o_ = next((x for x in out if x['n'].startswith('WP')), None) or dict(n='WP – Pacifico occidentale', u='dev. std', lim=2.5, ab=False, monthly=True, pos='bassa sul Kamchatka e alta a sud: getto del Pacifico più a nord', neg='alta sul Kamchatka: getto del Pacifico spostato a sud', w='indice mensile NOAA CPC · influenza indiretta sull\'Europa')
            o_.update(today=round(wp, 2), A=[round(wp, 2)] * NDAY, B=[round(wp, 2)] * NDAY, auto=True, ab=False, monthly=True)
            if o_ not in out: out.append(o_)
            for n, v, lim, pos, neg in ((('EA/WR – Atlantico orientale / Russia occidentale', eawr, 2.5, 'alta sull\'Europa occidentale e bassa sulla Russia: correnti fredde da nord-est su Balcani e Adriatico', 'bassa sull\'Europa occidentale e alta sulla Russia: correnti da sud-ovest, mite al Centro-Est'),) if eawr is not None and eawr > -90 else ()) + (('EA – East Atlantic', ea, 2.5, 'minimi a ovest dell\'Iberia, correnti miti da sud-ovest', 'alta sull\'Atlantico orientale, correnti da nord'),
                                         ('SCAND – Scandinavia', sca, 2.5, 'alta sulla Scandinavia: blocchi e freddo da est verso l\'Europa', 'bassa sulla Scandinavia: correnti occidentali')):
                o = next((x for x in out if x['n'] == n), None) or dict(n=n, u='dev. std', lim=lim, ab=False, pos=pos, neg=neg, w='indice mensile NOAA CPC')
                t = np.arange(NDAY); sp = 0.25 + 0.9 * t / NDAY
                o.update(A=r2(v * np.exp(-t / 45) + sp), B=r2(v * np.exp(-t / 45) - sp), today=round(v, 2), auto=True, ab=False)
                key = 'EAWR' if n.startswith('EA/WR') else 'EA' if n.startswith('EA') else 'SCAND'
                a_, b_ = proj_curve(key, 'A'), proj_curve(key, 'B')
                if a_ is not None:   # the index computed from the model pressure fields (scenarios A and B); the monthly CPC value is only quoted
                    o.update(A=r2(a_), B=r2(b_), ab=True, today=round(float((a_[0] + b_[0]) / 2), 2),
                             w=f'calcolato dai campi di pressione di EC46 e SEAS5 · ultimo valore mensile NOAA CPC {v:+.1f}'.replace('.', ','))
                if o not in out: out.append(o)
        except Exception as e: print('tele_index non leggibile', e)
    # QBO (monthly u30)
    q = cpc.get('qbo')
    if q:
        try:
            NUM = re.compile(r'-?\d+(?:\.\d+)?')
            block, started = [], False   # first block only (original data; later blocks are anomalies)
            for l in q.splitlines():
                if l.strip()[:4].isdigit(): block.append(l); started = True
                elif started and l.strip(): break
            vals = [float(x) for l in block for x in NUM.findall(l)[1:]]
            vals = [x for x in vals if -900 < x < 900]
            v = vals[-1] / 10 if abs(vals[-1]) > 60 else vals[-1]
            o = next((x for x in out if x['n'].startswith('QBO')), None)
            if o is None: o = dict(n='QBO – vento a 30 hPa ai tropici', u='m/s', lim=25, ab=False, pos='fase occidentale: vortice più compatto', neg='fase orientale: vortice più fragile', w='peso 9% · verso +0,6'); out.append(o)
            slope = (vals[-1] - vals[-3]) / 2 if len(vals) >= 3 else 0.0
            slope = slope / 10 if abs(slope) > 30 else slope                                  # m/s per month
            t = np.arange(NDAY); trend = v + slope * np.clip(t, 0, 60) / 30 * np.exp(-t / 120)   # the QBO changes slowly: extrapolate the last months
            o.update(A=r2(trend + 1 + 2.5 * t / NDAY), B=r2(trend - 1 - 2.5 * t / NDAY), today=round(v, 1), auto=True, w='peso 9% · verso +0,6 · proiezione dalla tendenza degli ultimi mesi')
        except Exception as e: print('QBO non leggibile', e)
    # MJO (NOAA PSL OMI)
    mj = cpc.get('mjo'); MJO_OFF = not mj
    if mj:
        try:
            # NOAA PSL OMI: year month day hour PC1 PC2 amplitude; RMM-like phase from (PC2, -PC1)
            ln = [l.split() for l in mj.splitlines() if l.strip()[:4].isdigit()]
            ln = [[float(x) for x in l] for l in ln if len(l) >= 6]
            ln = [l for l in ln if abs(l[-1]) < 90 and (l[-3] or l[-2])]
            last = dt.date(int(ln[-1][0]), int(ln[-1][1]), int(ln[-1][2]))
            if (D0 - last).days > 20: raise ValueError(f'dati fermi al {last}')
            pc1, pc2, amp = ln[-1][-3], ln[-1][-2], ln[-1][-1]
            import math
            ph = int((math.atan2(-pc1, pc2) + math.pi) // (math.pi / 4)) % 8 + 1
            o = next((x for x in out if x['n'].startswith('MJO')), None)
            if o is None: o = dict(n='MJO – ampiezza dell\'onda tropicale (meno 1)', u='ampiezza − 1', lim=2, ab=False, pos='onda attiva: può spostare i blocchi', neg='onda debole: effetto trascurabile', w='peso 5% · verso 0'); out.append(o)
            t = np.arange(NDAY); c = (amp - 1) * np.exp(-t / 25)
            o.update(A=r2(c + 0.2 + 0.5 * t / NDAY), B=r2(c - 0.2 - 0.5 * t / NDAY), today=round(amp - 1, 2), auto=True, w=f'fase {ph} · ampiezza {amp:.1f} · peso 5%'.replace('.', ','))
            # phase-space diagram (RMM1 = PC2, RMM2 = −PC1): last 40 days observed + a statistical 20-day plume
            # (eastward propagation with a 35–60 day period, amplitude damped over 15–40 days, small noise)
            obs = [[round(l[-2], 2), round(-l[-3], 2), f'{int(l[0])}-{int(l[1]):02d}-{int(l[2]):02d}'] for l in ln[-40:]]
            rng = np.random.default_rng(int(last.strftime('%Y%m%d'))); a0 = math.atan2(-pc1, pc2); mem = []
            for k in range(24):
                per, tau, ox, oy, vx, vy = rng.uniform(35, 60), rng.uniform(15, 40), 0.0, 0.0, 0.0, 0.0; tr = []
                for d in range(1, 21):                                                     # smooth random drift (integrated noise), no zig-zag
                    vx = 0.8 * vx + rng.normal(0, 0.03); vy = 0.8 * vy + rng.normal(0, 0.03); ox += vx; oy += vy
                    ang = a0 + 2 * math.pi * d / per; A = amp * math.exp(-d / tau)
                    tr.append([round(A * math.cos(ang) + ox, 2), round(A * math.sin(ang) + oy, 2)])
                mem.append(tr)
            mean_ = [[round(float(np.mean([m[d][0] for m in mem])), 2), round(float(np.mean([m[d][1] for m in mem])), 2)] for d in range(20)]
            MJOX.clear(); MJOX.update({'obs': obs, 'mem': mem, 'mean': mean_, 'phase': ph, 'amp': round(amp, 2), 'last': last.isoformat()})
        except Exception as e:
            print('MJO non leggibile', e)
            out[:] = [x for x in out if not x['n'].startswith('MJO')]; MJO_OFF = True          # no fresh data: better no index than an old value
    # ENSO from ONI
    oni = cpc.get('oni'); onival = None
    if oni:
        rows = [l.split() for l in oni.strip().splitlines()[1:] if len(l.split()) == 4]
        if rows: onival = float(rows[-1][3])
    # PDO: NOAA NCEI ERSST v5, monthly
    pd_ = cpc.get('pdo'); PDOV = None
    if pd_:
        try:
            vals = []
            for l in pd_.splitlines():
                x = l.split()
                if len(x) == 13 and x[0].isdigit(): vals += [(int(x[0]), m + 1, float(v)) for m, v in enumerate(x[1:]) if abs(float(v)) < 90]
            y, m, v = vals[-1]
            PDOV = (y, m, v)
        except Exception as e: print('PDO non leggibile', e)
    # IOD: Indian Ocean Dipole from the daily OISST anomaly (west minus east of the tropical Indian Ocean)
    IO = cpc.get('iod')
    if IO and IO.get('v') is not None:
        v = IO['v']; o = next((x for x in out if x['n'].startswith('IOD')), None) or dict(n='IOD – Dipolo dell\'Oceano Indiano', u='°C', lim=1.5, ab=False, pos='Oceano Indiano ovest più caldo: piogge in Africa orientale, MJO meno attiva sull\'Indiano', neg='Indiano est più caldo: più convezione verso l\'Indonesia', w=f'calcolato da NOAA OISST · {IO.get("date", "")}')
        t = np.arange(NDAY); c = v * np.exp(-t / 90); o.update(today=v, A=r2(c + 0.1 + 0.2 * t / NDAY), B=r2(c - 0.1 - 0.2 * t / NDAY), auto=True, ab=False)
        if o not in out: out.append(o)
    SST = cpc.get('sst') or {}
    for key, n, pos in (('med', 'Mediterraneo – temperatura del mare (anomalia)', 'mare caldo: più energia per temporali, nevicate da mare e cicloni mediterranei'), ('atl', 'Nord Atlantico orientale – temperatura del mare (anomalia)', 'oceano caldo: perturbazioni atlantiche più cariche d\'acqua')):
        if SST.get(key) is None: continue
        o = next((x for x in out if x['n'] == n), None) or dict(n=n, u='°C', lim=2, ab=False, pos=pos, neg='mare più freddo del normale', w=f'osservata NOAA OISST · {SST.get("date", "")}')
        o.update(today=SST[key], auto=True)
        if o not in out: out.append(o)
    for n, p in old.items():
        if n.startswith('PNA') or (n.startswith('MJO') and MJO_OFF): continue
        if n.startswith('Atlantico e Mediterraneo') and SST.get('med') is not None: continue      # replaced by the two observed sea indices
        if n.startswith('NAO') or n.startswith('AO') or any(x['n'] == n for x in out): continue
        o = dict(p); o['A'] = carry(p['A'], sh, NDAY); o['B'] = carry(p['B'], sh, NDAY); o['auto'] = False
        if n.startswith('El Niño') and onival is not None: o['today'] = onival; o['auto'] = True
        if n.startswith('PDO') and PDOV:
            y_, m_, v_ = PDOV; t_ = np.arange(NDAY); c_ = v_ * np.exp(-t_ / 240)
            o.update(today=round(v_, 2), A=r2(c_ + 0.1 + 0.3 * t_ / NDAY), B=r2(c_ - 0.1 - 0.3 * t_ / NDAY), auto=True, w=f'indice mensile NOAA NCEI ({m_:02d}/{y_}) · peso 4%')
        if n.startswith('El Niño') and cpc.get('nino_wk'):
            try:
                lw = [l for l in cpc['nino_wk'].splitlines() if l.strip()[:2].isdigit()][-1]
                nums = re.findall(r'-?\d+\.\d', lw[10:])
                print('Niño settimanale:', lw.strip()[:80]); 
                if len(nums) >= 8: o['today'] = float(nums[5]); o['auto'] = True
            except Exception: pass
        out.append(o)
    # slow indices: projection from today's value with the typical behaviour of each one (instead of old hand-drawn curves)
    t = np.arange(NDAY)
    for o in out:
        tv = o.get('today')
        if tv is None: continue
        n = o['n']; lim = o.get('lim', 3)
        if n.startswith('El Niño'):     # a strong El Niño peaks in December–January, then fades by about 0.3–0.5 °C per month
            c = tv - np.clip(t - 20, 0, None) * 0.4 / 30; o.update(A=r2(c + 0.15 + 0.25 * t / NDAY), B=r2(c - 0.15 - 0.45 * t / NDAY), ab=False)
        elif n.startswith('PDO') or n.startswith('Atlantico') or n.startswith('Mediterraneo') or n.startswith('Nord Atlantico'):   # ocean indices: strong persistence
            c = tv * np.exp(-t / 240); o.update(A=r2(c + 0.1 + 0.3 * t / NDAY), B=r2(c - 0.1 - 0.3 * t / NDAY), ab=False)
        elif n.startswith('Circolazione di Brewer') or n.startswith('Neve'):
            c = tv * np.exp(-t / 60); o.update(A=r2(c + 0.15 * lim * (0.3 + t / NDAY)), B=r2(c - 0.15 * lim * (0.3 + t / NDAY)), ab=False)
    # Northern Annular Mode at 10 and 100 hPa (GFS 16 days, then persistence with growing uncertainty)
    NM = cpc.get('nam')
    if NM:
        for lev, nm_, w_ in ((10, 'NAM – modo anulare a 10 hPa', 'stratosfera alta: anticipa di 2–4 settimane'), (100, 'NAM – modo anulare a 100 hPa', 'bassa stratosfera: il segnale che scende verso il suolo')):
            try:
                row = NM['nam'][NM['levels'].index(lev)]; i0 = NM['today']; fc = [v for v in row[i0:] if v is not None]
                off = (dt.date.fromisoformat(NM['days'][i0]) - D0).days; t = np.arange(NDAY)
                base = np.interp(t, [off + i for i in range(len(fc))] + [off + len(fc) + 45], fc + [0.0])
                sp = 0.25 + np.clip((t - off - len(fc)) / 30, 0, 1) * 1.2
                o = next((x for x in out if x['n'] == nm_), None) or dict(n=nm_, u='dev. std', lim=3, ab=False, pos='vortice forte: correnti occidentali miti', neg='vortice debole: rischio di freddo nelle settimane successive', w=w_)
                o.update(A=r2(base + sp), B=r2(base - sp), today=round(fc[0], 2), auto=True)
                if o not in out: out.append(o)
            except Exception as e: print('NAM non elaborato', e)
    # polar vortex from GFS 10 hPa
    vx = cpc.get('vortex'); print('vortice GFS: giorni', len(vx or {}))
    if vx:
        try:
            ks = sorted(vx); vals = [vx[k] for k in ks]
            UCL = lambda d: float(np.interp((d - dt.date(d.year if d.month > 6 else d.year - 1, 12, 15)).days, [0, 17, 31, 48, 62, 76, 90, 120], [34, 36, 37, 35, 31, 26, 20, 12]))
            anom = [vx[k] - UCL(dt.date.fromisoformat(k)) for k in ks]
            o = next((x for x in out if x['n'].startswith('Vortice')), None)
            if o:
                off = (dt.date.fromisoformat(ks[0]) - D0).days; t = np.arange(NDAY)
                n_ = off + len(anom); base = np.interp(np.arange(n_), [off + i for i in range(len(anom))], anom)
                o.update(A=r2(base + 1.5), B=r2(base - 1.5), today=round(anom[0], 1), auto=True, ab=True,
                         w=(o.get('w', '').split(' · previsione')[0]) + ' · previsione GFS a 16 giorni')
                STRATX.clear(); STRATX.update(U=[round(vx[k], 1) for k in ks], UCL=[round(UCL(dt.date.fromisoformat(k)), 1) for k in ks], d0=ks[0])
        except Exception as e: print('vortice non elaborato', e)
    hf = cpc.get('hflux')
    if hf:
        try:
            ks = sorted(hf); vals = [hf[k] for k in ks]; off = (dt.date.fromisoformat(ks[0]) - D0).days
            o = next((x for x in out if x['n'].startswith('Circolazione di Brewer')), None)
            if o is None: o = dict(n='Circolazione di Brewer-Dobson – flusso di calore a 100 hPa'); out.append(o)
            o.update(n='Circolazione di Brewer-Dobson – flusso di calore a 100 hPa', u='K·m/s', lim=40, ab=True, auto=True, today=round(vals[0], 1),
                     A=[vals[0]] * max(off, 0) + vals, B=[vals[0]] * max(off, 0) + vals,
                     pos='spinta forte verso la stratosfera: vortice disturbato, rischio di riscaldamento improvviso', neg='spinta debole: vortice indisturbato',
                     w='flusso di calore delle onde a 100 hPa, 45–75°N, previsione GFS a 16 giorni · picchi sopra 30–40 K·m/s precedono spesso un indebolimento del vortice')
        except Exception as e: print('flusso di calore non elaborato', e)
    # Eurasian snow (Rutgers weekly), if reachable
    se = cpc.get('snow_eu')
    if se:
        try:
            ln = [l.split() for l in se.splitlines() if l.strip()[:4].isdigit()]
            v = float(ln[-1][-1]); o = next((x for x in out if x['n'].startswith('Neve')), None)
            if o: o['w'] = o.get('w', '').split(' · ultima estensione')[0] + ' · ultima estensione ' + f'{v:,.0f}'.replace(',', '.') + ' km²'; o['auto'] = True
        except Exception as e: print('neve Eurasia non leggibile', e)
    return [o for o in out if 'A' in o]

def grade(err):
    e = abs(err); return 10 if e < 0.5 else 8 if e < 1 else 6 if e < 1.5 else 4 if e < 2.5 else 2

def verif(prev, today, iv, stats, obs_fn):
    v = (prev or {}).get('verif', {}) or {}
    hist = [h for h in v.get('history', []) if isinstance(h, dict)]
    pend = {p['start']: p for p in v.get('pending', []) if isinstance(p, dict)}
    # new forecasts for weeks that have not started yet (shortest lead wins)
    for i, (a, b, k) in enumerate(iv):
        if k != 'w' or a <= today: continue
        st = stats['iv'][i]; xs = {s: np.mean([st[s]['areas'][r] for r in ('Nord', 'Centro', 'Sud', 'Isole')]) for s in st['probs']}
        fc = sum(st['probs'][s] * xs[s] for s in xs)
        pend[a.isoformat()] = {'start': a.isoformat(), 'end': b.isoformat(), 'fc': round(float(fc), 2), 'lo': round(float(min(xs.values())), 2), 'hi': round(float(max(xs.values())), 2), 'issued': today.isoformat()}
    done = {h['start'] for h in hist}
    for k_, p in sorted(pend.items()):
        end = dt.date.fromisoformat(p['end'])
        if end <= today - dt.timedelta(days=5) and k_ not in done:
            try:
                ob = obs_fn(dt.date.fromisoformat(p['start']), end)
                if ob is not None:
                    hist.append(dict(p, obs=round(ob, 2), grade=grade(p['fc'] - ob)))
            except Exception as e:
                print('verifica non disponibile per', k_, e)
    done = {h['start'] for h in hist}
    pend = [p for k_, p in sorted(pend.items()) if k_ not in done and dt.date.fromisoformat(p['end']) > today - dt.timedelta(days=40)]
    return {'history': hist[-20:], 'pending': pend}
