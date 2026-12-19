"""Tropical cyclones (hurricanes, typhoons, cyclones) for the 'Mondo' premium maps -> OUT/cyclones.json
- active storms from GDACS (European Commission JRC, which collects the NHC, JTWC and the other warning centres): name, position,
  intensity, past track and official forecast track;
- ECMWF ensemble tracks (open data, 51 members + control, up to 15 days): every member's track for each storm, including the
  storms the model expects to form and that have no name yet.
Runs inside the hourly 'live' job but refreshes only every 3 hours. Usage: python tools/cyclones.py OUTDIR"""
import os, sys, json, re, time, datetime as dt, urllib.request
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/live'; FN = os.path.join(OUT, 'cyclones.json')
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
NOW = dt.datetime.now(dt.timezone.utc)
def log(*a): print('[cicloni]', *a, flush=True)
def get(u, t=90):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except Exception as e: log('riprovo', u[:90], str(e)[:80]); time.sleep(5 * (k + 1))
try:
    old = json.load(open(FN))
    if (NOW - dt.datetime.fromisoformat(old['updated'].replace('Z', '+00:00'))).total_seconds() < 3 * 3600 and '--force' not in sys.argv: log('aggiornato da meno di 3 ore'); sys.exit(0)
except Exception: pass
out = {'updated': NOW.strftime('%Y-%m-%dT%H:%MZ'), 'storms': [], 'ens': None}

# ---------- GDACS: active storms (current events of the last 10 days)
try:
    L = json.loads(get('https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH?eventlist=TC&alertlevel=Green;Orange;Red&fromdate=' + (NOW.date() - dt.timedelta(days=10)).isoformat()))
    for f in L.get('features', []):
        p = f['properties']
        if str(p.get('iscurrent')).lower() != 'true': continue
        st = {'id': p['eventid'], 'name': p.get('eventname', '').rsplit('-', 1)[0].title(), 'alert': p.get('alertlevel'), 'src': p.get('source'), 'country': p.get('country'),
              'wind': round((p.get('severitydata') or {}).get('severity') or 0), 'text': (p.get('severitydata') or {}).get('severitytext'), 'from': p.get('fromdate'), 'to': p.get('todate'),
              'lon': f['geometry']['coordinates'][0], 'lat': f['geometry']['coordinates'][1], 'past': [], 'fc': []}
        try:
            # track as segments between successive positions, each with the category (TD, TS, HU…) and whether it is forecast
            G = json.loads(get(p['url']['geometry']))
            for g in G.get('features', []):
                q = g['properties']
                if g['geometry']['type'] != 'LineString' or not str(q.get('Class', '')).startswith('Line_'): continue
                c = g['geometry']['coordinates']; k = int(str(q['Class']).rsplit('_', 1)[-1]) if str(q['Class']).rsplit('_', 1)[-1].isdigit() else 0
                (st['fc'] if q.get('forecast') else st['past']).append([k, round(c[0][0], 2), round(c[0][1], 2), round(c[-1][0], 2), round(c[-1][1], 2), q.get('polygonlabel')])
        except Exception as e: log('traccia non disponibile', st['name'], str(e)[:80])
        st['past'].sort(key=lambda x: x[0]); st['fc'].sort(key=lambda x: x[0])
        try:
            if (NOW - dt.datetime.fromisoformat(st['to']).replace(tzinfo=dt.timezone.utc)).total_seconds() > 48 * 3600: log('avviso vecchio, salto', st['name'], st['to']); continue
        except Exception: pass
        out['storms'].append(st); log('ciclone', st['name'], st['wind'], 'km/h', st['src'], len(st['past']), 'punti passati', len(st['fc']), 'previsti')
except Exception as e: log('GDACS non disponibile', str(e)[:120])

# ---------- ECMWF ensemble tracks (BUFR 'tf'): latest run available
try:
    import eccodes
    b = None
    for back in range(0, 4):
        t0 = (NOW - dt.timedelta(hours=8 + 12 * back)); run = t0.replace(hour=0 if t0.hour < 12 else 12, minute=0, second=0, microsecond=0)
        u = f'https://data.ecmwf.int/forecasts/{run:%Y%m%d}/{run:%H}z/ifs/0p25/enfo/{run:%Y%m%d%H}0000-360h-enfo-tf.bufr'
        try: b = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read(); break
        except Exception: continue
    if b:
        open('/tmp/tf.bufr', 'wb').write(b); storms = {}
        MISS = -1e90
        with open('/tmp/tf.bufr', 'rb') as fh:
            while True:
                h = eccodes.codes_bufr_new_from_file(fh)
                if h is None: break
                try:
                    eccodes.codes_set(h, 'unpack', 1)
                    sid = str(eccodes.codes_get(h, 'stormIdentifier')).strip()
                    try: nm = str(eccodes.codes_get(h, 'longStormName')).strip()
                    except Exception: nm = ''
                    ns = eccodes.codes_get(h, 'numberOfSubsets')
                    try: mem = list(eccodes.codes_get_array(h, 'ensembleMemberNumber'))
                    except Exception: mem = list(range(ns))
                    if len(mem) == 1 and ns > 1: mem = mem * ns
                    per = 1
                    while True:
                        try: eccodes.codes_get_array(h, f'#{per}#timePeriod'); per += 1
                        except Exception: break
                    tracks = [[] for _ in range(ns)]
                    def arr(key):
                        try:
                            v = list(eccodes.codes_get_array(h, key)); return v * ns if len(v) == 1 else v
                        except Exception: return [None] * ns
                    la0, lo0, p0, w0 = arr('#2#latitude'), arr('#2#longitude'), arr('#1#pressureReducedToMeanSeaLevel'), arr('#1#windSpeedAt10M')
                    for s in range(ns):
                        if la0[s] is not None and la0[s] > MISS: tracks[s].append([0, round(lo0[s], 2), round(la0[s], 2), None if p0[s] is None or p0[s] < MISS else round(p0[s] / 100), None if w0[s] is None or w0[s] < MISS else round(w0[s] * 3.6)])
                    for i in range(1, per - 1):
                        tp = arr(f'#{i}#timePeriod'); la, lo = arr(f'#{i * 2 + 2}#latitude'), arr(f'#{i * 2 + 2}#longitude')
                        pp, ww = arr(f'#{i + 1}#pressureReducedToMeanSeaLevel'), arr(f'#{i + 1}#windSpeedAt10M')
                        for s in range(ns):
                            if la[s] is None or la[s] < MISS or lo[s] is None or lo[s] < MISS: continue
                            tracks[s].append([int(tp[s]) if tp[s] is not None and tp[s] > MISS else i * 6, round(lo[s], 2), round(la[s], 2),
                                              None if pp[s] is None or pp[s] < MISS else round(pp[s] / 100), None if ww[s] is None or ww[s] < MISS else round(ww[s] * 3.6)])
                    S = storms.setdefault(sid, {'id': sid, 'name': nm, 'members': []})
                    S['members'] += [t for t in tracks if len(t) >= 2]
                finally: eccodes.codes_release(h)
        # systems in at least 5 members (about 10% of the ensemble); positions to 0.1° to keep the file small
        keep = [dict(s, n=len(s['members']), members=[[[p[0], round(p[1], 1), round(p[2], 1), p[4]] for p in t] for t in s['members']]) for s in storms.values() if len(s['members']) >= 5]
        out['ens'] = {'run': run.strftime('%Y-%m-%dT%HZ'), 'size': 52, 'storms': keep}
        log('ECMWF', run, len(out['ens']['storms']), 'sistemi', [(s['id'], s['name'], len(s['members'])) for s in out['ens']['storms']][:20])
except Exception as e: log('tracce ECMWF non disponibili', repr(e)[:200])
json.dump(out, open(FN, 'w'), separators=(',', ':')); log('scritto', FN, os.path.getsize(FN) // 1024, 'kB')
