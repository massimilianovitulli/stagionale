"""Study for the sky of every hour in the page of a city: how often is the fog of the forecast real, and which rule tells fog, mist, low cloud and broken sky apart best?
Forecasts of 1, 3 and 5 days before (Open-Meteo, previous runs) against the airport reports (METAR, Iowa Environmental Mesonet). Prints only."""
import json, sys, time, urllib.request, urllib.parse, datetime as dt, csv, io, numpy as np
A = 'ENTC 69.68 18.92,ENVA 63.46 10.93,ENGM 60.2 11.08,ENBR 60.29 5.22,ESSA 59.65 17.94,EFHK 60.32 24.96,EFRO 66.56 25.83,EKCH 55.62 12.65,EGLL 51.48 -.45,EGPH 55.95 -3.36,EIDW 53.42 -6.27,EHAM 52.31 4.76,EDDF 50.03 8.54,EDDB 52.36 13.5,EDDM 48.35 11.79,LFPG 49.01 2.55,LFLL 45.73 5.08,LFBO 43.63 1.37,LEMD 40.47 -3.56,LEBL 41.3 2.08,LEZL 37.42 -5.9,LPPT 38.77 -9.13,LSZH 47.46 8.55,LOWW 48.11 16.57,LKPR 50.1 14.26,EPWA 52.17 20.97,LHBP 47.44 19.26,LROP 44.57 26.1,LBSF 42.7 23.41,LYBE 44.82 20.31,LGAV 37.94 23.94,LIMC 45.63 8.72,LIML 45.45 9.28,LIPZ 45.5 12.35,LIPE 44.53 11.29,LIRF 41.8 12.24,LIRN 40.88 14.29,LIBD 41.14 16.76,LICC 37.47 15.07,LIEE 39.25 9.05'
S = [(p[0], float(p[1]), float(p[2])) for p in (x.split() for x in A.split(','))]
def get(u, n=4):
    for k in range(n):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime study'}), timeout=120).read().decode()
        except Exception as e: err = e; time.sleep(8 * (k + 1))
    raise err
V = 'weather_code cloud_cover cloud_cover_low cloud_cover_mid cloud_cover_high relative_humidity_2m wind_speed_10m precipitation visibility'.split(); LD = (1, 3, 5); D1 = dt.date.today() - dt.timedelta(1); D0 = D1 - dt.timedelta(45); R = {n: [] for n in LD}
# today's forecast for Tromso, as the page of the city reads it
j = json.loads(get('https://api.open-meteo.com/v1/forecast?latitude=69.65&longitude=18.96&elevation=6&hourly=' + ','.join(V) + '&forecast_days=10&timezone=auto'))['hourly']
for i in range(0, len(j['time']), 3): print(j['time'][i], *[j[v][i] for v in V])
def sky(m): return {'CLR': 0, 'SKC': 0, 'NSC': 0, 'NCD': 0, 'CAVOK': 0, 'FEW': 20, 'SCT': 45, 'BKN': 75, 'OVC': 100, 'VV': 100}.get(m)
USE = 'ENTC ENGM EFHK EGLL EHAM EDDF EDDM LFPG LEMD LOWW LHBP LIML LIPE LIRF LIBD LYBE'.split()
from concurrent.futures import ThreadPoolExecutor
def one(s):
    id_, la, lo = s
    try:
        q = json.loads(get(f'https://previous-runs-api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly=' + ','.join(f'{v}_previous_day{n}' for n in LD for v in V) + f'&start_date={D0}&end_date={D1}&timezone=GMT'))['hourly']
        t = get(f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={id_}&data=vsby&data=skyc1&data=skyc2&data=skyc3&data=skyc4&data=wxcodes&year1={D0.year}&month1={D0.month}&day1={D0.day}&year2={D1.year}&month2={D1.month}&day2={D1.day}&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&trace=T&report_type=3&report_type=4')
    except Exception as e: print(id_, 'manca', str(e)[:80]); return
    O = {}
    for r in csv.DictReader(io.StringIO(t)):
        d = dt.datetime.strptime(r['valid'], '%Y-%m-%d %H:%M'); h = d + dt.timedelta(minutes=30); h = h.replace(minute=0); g = abs((d - h).total_seconds())
        if g <= 900 and (h not in O or g < O[h][0]): O[h] = (g, r)
    nn = 0
    for i, x in enumerate(q['time']):
        o = O.get(dt.datetime.fromisoformat(x))
        if not o: continue
        o = o[1]; vis = None if o['vsby'] == 'M' else float(o['vsby']) * 1.609; c = [sky(o[f'skyc{k}'].strip()) for k in (1, 2, 3, 4)]; c = [z for z in c if z is not None]; wx = o['wxcodes']
        if vis is None: continue
        wet = any(z in wx for z in ('RA', 'SN', 'DZ', 'SG', 'PL', 'GR', 'GS', 'TS')); nn += 1
        for n in LD: R[n].append([S.index((id_, la, lo)), vis, max(c) if c else 0, wet] + [np.nan if (z := q.get(f'{v}_previous_day{n}', [None] * len(q['time']))[i]) is None else z for v in V])
    print(id_, nn, flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(one, [s for s in S if s[0] in USE]))
for n in LD:
    a = np.array(R[n], float); st, vis, sk, wet, wc, cc, cl, cm, ch, rh, ws, pr, fv = a.T; ok = np.isfinite(wc) & np.isfinite(cc); fog = vis < 1; mist = (vis >= 1) & (vis <= 5) & (wet == 0)
    print(f'\n== giorno {n}: {ok.sum()} ore; nebbia vera {fog[ok].mean() * 100:.1f} %, foschia {mist[ok].mean() * 100:.1f} %; visibilita nel modello {np.isfinite(fv).mean() * 100:.0f} %')
    def sc(nm, f, tr): f = f & ok; tr = tr & ok; h = (f & tr).sum(); print(f'  {nm:46s} dato {f.sum() / ok.sum() * 100:5.1f} %  vero quando lo dice {h / max(1, f.sum()) * 100:5.1f} %  colto {h / max(1, tr.sum()) * 100:5.1f} %  CSI {h / max(1, (f | tr).sum()) * 100:5.1f}')
    F = (wc == 45) | (wc == 48); sc('nebbia = codice di oggi', F, fog); sc('codice, nebbia o foschia', F, fog | mist)
    for w in (6, 8, 10, 12, 15):
        for u in (90, 95, 97): sc(f'codice, vento<{w}, umidita>={u}', F & (ws < w) & (rh >= u), fog)
    for w in (6, 10, 15):
        for u in (90, 95, 97, 99): sc(f'senza codice: vento<{w}, umidita>={u}, basse>=50', (ws < w) & (rh >= u) & (cl >= 50) & (pr < .1), fog)
    for w in (8, 12, 18):
        for u in (85, 90, 93, 96): sc(f'nebbia o foschia: vento<{w}, umidita>={u}', (ws < w) & (rh >= u) & (pr < .1), fog | mist)
    g = F & ok; print('  dove il codice dice nebbia: nubi viste (0,20,45,75,100)', [round((sk[g] == z).mean() * 100) for z in (0, 20, 45, 75, 100)], 'vis media km', round(np.median(vis[g]), 1) if g.any() else '-')
    d = ok & (wet == 0) & (pr < .1) & (vis >= 1); print('  nubi: previste (riga) contro viste', '0,20,45,75,100')
    for lo_, hi_ in ((0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 97), (97, 101)):
        g = d & (cc >= lo_) & (cc < hi_); print(f'   {lo_:3d}-{hi_:3d}  n {g.sum():6d} ', [round((sk[g] == z).mean() * 100) for z in (0, 20, 45, 75, 100)] if g.any() else '')
    lm = cl + (100 - cl) * cm / 100; print('  lo stesso con basse e medie soltanto')
    for lo_, hi_ in ((0, 10), (10, 25), (25, 50), (50, 75), (75, 90), (90, 97), (97, 101)):
        g = d & (lm >= lo_) & (lm < hi_); print(f'   {lo_:3d}-{hi_:3d}  n {g.sum():6d} ', [round((sk[g] == z).mean() * 100) for z in (0, 20, 45, 75, 100)] if g.any() else '')
