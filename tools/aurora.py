"""Aurora: NOAA SWPC planetary Kp (observed and 3-day forecast) and the OVATION nowcast of aurora probability (next ~30-90 min)
-> OUT/aurora.json. Usage: python tools/aurora.py OUTDIR"""
import os, sys, json, urllib.request, datetime as dt
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'; UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())
out = {'updated': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')}
try:
    K = get('https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json')
    rows = K[1:] if isinstance(K[0], list) and not str(K[0][1]).replace('.', '').isdigit() else K
    out['kp'] = [[r[0].replace(' ', 'T')[:16] + 'Z', float(r[1]), r[2]] if isinstance(r, list) else [r['time_tag'][:16] + 'Z', float(r['kp']), r.get('observed')] for r in rows]
    print('[aurora] Kp', len(out['kp']), 'righe, massimo previsto', max(k[1] for k in out['kp'] if k[2] != 'observed'))
except Exception as e: print('[aurora] Kp non disponibile', repr(e)[:150])
try:
    O = get('https://services.swpc.noaa.gov/json/ovation_aurora_latest.json')
    G = {}
    for lo, la, p in O['coordinates']:
        if la >= 40 and p >= 3: G[(int(lo) % 360, int(la))] = int(p)
    out['ovation'] = {'time': O.get('Forecast Time') or O.get('Observation Time'), 'pts': [[lo, la, p] for (lo, la), p in G.items()]}
    print('[aurora] OVATION', len(G), 'celle con probabilità ≥3%')
except Exception as e: print('[aurora] OVATION non disponibile', repr(e)[:150])
json.dump(out, open(os.path.join(OUT, 'aurora.json'), 'w'), separators=(',', ':'))
