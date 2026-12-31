"""Weather alerts during a walk or a ride, with the screen off (table walk_subs, docs/camminate.sql). ON TRIAL.
It runs beside the radar (tools/radar_loop.sh), which works all day long: a look every 2 minutes, instead of the hourly schedules of GitHub that come late.
  rain in the next hour   from the radar (its forecast, 5 minutes a step), where there is one; the model after, and elsewhere
  storms                  lightning of the last 15 minutes nearby, then the model
  snow, wind, cold, fog   the model (Open-Meteo), with the same rules as lbNext() in libera.js (the test compares the two)
Where the person is: the last place sent by the phone. With a chosen route, the place expected now along it; without, a circle that grows with the time and the speed.
  python tools/walk_push.py LIVE [seconds]       python tools/walk_push.py test"""
import os, sys, json, math, time, datetime as dt, urllib.request, urllib.parse
from zoneinfo import ZoneInfo
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); CFG = json.load(open(os.path.join(ROOT, 'data', 'config.json')))
URL, KEY, VPRIV = CFG.get('supaUrl', '').rstrip('/'), os.environ.get('SUPABASE_SERVICE_KEY', ''), os.environ.get('VAPID_PRIVATE_KEY', '')
def log(*a): print('[camminate]', *a, flush=True)
H = {'apikey': KEY, 'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + KEY} if KEY.startswith('eyJ') else {})}
def rest(path, method='GET', body=None, extra=None):
    rq = urllib.request.Request(f'{URL}/rest/v1/{path}', data=json.dumps(body).encode() if body is not None else None, method=method, headers={**H, **(extra or {})})
    with urllib.request.urlopen(rq, timeout=30) as r: t = r.read(); return json.loads(t) if t else None
IC = {'temporale': '⛈', 'pioggia': '🌧', 'neve': '🌨', 'vento': '💨', 'freddo': '🥶', 'nebbia': '🌫', 'fine': '🌤'}
WX = 'minutely_15=precipitation&hourly=temperature_2m,apparent_temperature,precipitation,precipitation_probability,weather_code,wind_gusts_10m,cape,visibility&forecast_days=2&timezone=GMT&timeformat=unixtime'
# ---- the rules, as in libera.js
def ahead(j, now):
    h, m = j['hourly'], j.get('minutely_15'); T = h['time']; n = len(T); i0 = next((i for i, t in enumerate(T) if t + 3600 > now), 0); O = []; P = None
    g = lambda k, i: h[k][i]; at = lambda i: max(now, T[i]); num = lambda v: v or 0
    th = lambda i: num(g('weather_code', i)) >= 95 or (num(g('cape', i)) >= 800 and num(g('precipitation_probability', i)) >= 40)
    if m and m.get('time') and m.get('precipitation'):
        q0 = next((i for i, t in enumerate(m['time']) if t + 900 > now), -1)
        if q0 >= 0: P = ([x or 0 for x in m['precipitation'][q0:q0 + 13]], m['time'][q0:q0 + 13])
    for i in range(i0, min(i0 + 4, n)):
        if th(i): O.append({'k': 'temporale', 'at': at(i)}); break
    cold = g('temperature_2m', i0) <= .5; wk = 'neve' if cold else 'pioggia'
    if P:
        v, t = P
        if v[0] < .1:
            s = next((i for i in range(1, len(v)) if v[i] >= .2), 0)
            if s: O.append({'k': wk, 'at': t[s], 'v': max(v[s:s + 4]) * 4})
        else:
            z = v + [0, 0]; s = next((i for i in range(1, len(v)) if z[i] < .1 and z[i + 1] < .1 and z[i + 2] < .1), 0)
            if s: O.append({'k': 'fine', 'at': t[s]})
    elif num(g('precipitation', i0)) < .2:
        for i in range(i0 + 1, min(i0 + 4, n)):
            if num(g('precipitation', i)) >= .5: O.append({'k': wk, 'at': at(i), 'v': g('precipitation', i)}); break
    for i in range(i0 + 1, min(i0 + 4, n)):
        def add(k, v):
            if not any(x['k'] == k for x in O): O.append({'k': k, 'at': at(i), 'v': v})
        if num(g('wind_gusts_10m', i)) >= 42 and g('wind_gusts_10m', i) - num(g('wind_gusts_10m', i0)) >= 15: add('vento', round(g('wind_gusts_10m', i)))
        if g('apparent_temperature', i0) - g('apparent_temperature', i) >= 5: add('freddo', round(g('apparent_temperature', i0) - g('apparent_temperature', i)))
        if num(g('visibility', i0)) > 3000 and g('visibility', i) is not None and g('visibility', i) < 800: add('nebbia', round(g('visibility', i) / 50) * 50)
    return sorted(O, key=lambda x: x['at']), cold
# ---- the radar just made in LIVE
class Radar:
    def __init__(s, live):
        s.live = live; s.im = {}; s.R = []; it = json.load(open(os.path.join(ROOT, 'grid', 'meta.json')))['regions']['it']
        for d, b in [('', it)] + [(r, json.load(open(os.path.join(ROOT, 'grid', f'{r}_region.json')))) for r in ('dach', 'ukie', 'europa')]:
            s.R.append((d, b['lon0'], b['lat0'], b['nx'] * b['dlon'], b['ny'] * b['dlat']))
    def pic(s, d, f):
        import numpy as np; from PIL import Image
        k = d + f
        if k not in s.im:
            if len(s.im) > 60: s.im.clear()
            s.im[k] = np.array(Image.open(os.path.join(s.live, d, 'radar', 'v' + f)).convert('L'))
        return s.im[k]
    def share(s, d, f, x0, y0, w, h, la, lo, R):      # part of the circle with at least 0.5 mm/h; None where the radar does not see
        import numpy as np
        a = s.pic(d, f); H_, W_ = a.shape; px, py = w / W_ * 111.2 * math.cos(math.radians(la)), h / H_ * 111.2; cx, cy = (lo - x0) / w * W_ - .5, (y0 - la) / h * H_ - .5; rx, ry = max(1, math.ceil(R / px)), max(1, math.ceil(R / py))
        i0, i1, j0, j1 = max(0, round(cy) - ry), min(H_, round(cy) + ry + 1), max(0, round(cx) - rx), min(W_, round(cx) + rx + 1)
        if i0 >= i1 or j0 >= j1: return None
        q = a[i0:i1, j0:j1]; Y, X = np.mgrid[i0:i1, j0:j1]; m = ((X - cx) * px) ** 2 + ((Y - cy) * py) ** 2 <= max(R, px, py) ** 2; q = q[m]
        return None if not len(q) or (q == 255).mean() > .5 else float(((q >= 1 + 253 * math.log1p(.5) / math.log1p(150)) & (q < 255)).mean())
    def look(s, where, now):
        """where(t) -> (lat, lon, radius km). Returns {'cov', 'wet' now, 'on': time the rain comes, 'off': time it stops, 'lt': km of the nearest lightning}"""
        out = {'cov': False}; la, lo, _ = where(now)
        for d, x0, y0, w, h in s.R:
            if not (x0 < lo < x0 + w and y0 - h < la < y0): continue
            try:
                J = json.load(open(os.path.join(s.live, d, 'radar.json'))); F = J['frames']; past = [f for f in F if not f.get('fc')]; last = past[-1]
                if now - last['t'] / 1000 > 1500: continue
                Q = [(f['t'] / 1000, s.share(d, f['f'], x0, y0, w, h, *where(max(now, f['t'] / 1000)))) for f in [last] + [f for f in F if f.get('fc')]]
            except Exception as e: log('radar', d or 'italia', repr(e)[:80]); continue
            if Q[0][1] is None: continue
            Q = [(t, q) for t, q in Q if q is not None]; NEED = .35; out['cov'] = True; ft = [q for q in Q if q[0] >= now - 150] or Q[-1:]; out['wet'] = ft[0][1] >= NEED; out['end'] = Q[-1][0]
            for i in range(1, len(ft)):
                nx = ft[i + 1][1] if i + 1 < len(ft) else ft[i][1]
                if not out['wet'] and ft[i][1] >= NEED and nx >= NEED: out['on'] = ft[i][0]; break
                if out['wet'] and all(q < .1 for _, q in ft[i:i + 3]) and len(ft) - i >= 3: out['off'] = ft[i][0]; break
            D = [math.hypot((p[0] - lo) * 111.2 * math.cos(math.radians(la)), (p[1] - la) * 111.2) for p in last.get('lt', []) if p[2] <= 1]
            if D: out['lt'] = min(D)
            break
        return out
def km(a, b): return math.hypot((a[1] - b[1]) * 111.2 * math.cos(math.radians(a[0])), (a[0] - b[0]) * 111.2)
def place(row):
    la, lo, t0, v = float(row['lat']), float(row['lon']), dt.datetime.fromisoformat(row['pos_at']).timestamp(), max(float(row['kmh']), 9 if row['mode'] == 'bici' else 3); P = row.get('pts') or []
    if len(P) > 1:
        d = [km(p, (la, lo)) for p in P]; el = t0 - dt.datetime.fromisoformat(row.get('created_at') or row['pos_at']).timestamp(); k = min((i for i in range(len(P)) if d[i] <= min(d) + 1), key=lambda i: abs(P[i][2] - el))      # a loop passes twice by the same place: the passage that suits the time spent
        if km(P[k], (la, lo)) < 3:      # still on the chosen route: the point expected at that time
            def w(t):
                s = P[k][2] + max(0, t - t0); i = next((i for i in range(len(P)) if P[i][2] >= s), len(P) - 1); a = P[max(0, i - 1)]; b = P[i]; f = min(1, max(0, (s - a[2]) / max(1, b[2] - a[2]))); return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, min(6, 1.5 + (t - t0) / 3600 * v * .2)
            return w
    return lambda t: (la, lo, min(20, 1.5 + max(0, min(t, t0 + 7200) - t0) / 3600 * v * .6))      # nobody goes straight for hours: 60% of the speed
def decide(row, now, rad, wx):
    """list of new alerts for a walk: {k, at, v}. rad = Radar.look, wx = answer of Open-Meteo or None"""
    O, cold = ahead(wx, now) if wx else ([], False); fresh = now - dt.datetime.fromisoformat(row['pos_at']).timestamp() < 240; mine = set()
    if rad.get('cov'):
        end = rad['end']; O = [x for x in O if x['k'] not in ('pioggia', 'neve', 'fine') or (x['at'] > end and not (x['k'] == 'fine') == (not rad['wet']))]      # inside the hour of the radar, the radar decides
        if rad.get('on'): O.append({'k': 'neve' if cold else 'pioggia', 'at': rad['on']}); mine.add(O[-1]['k'])
        if rad.get('off'): O.append({'k': 'fine', 'at': rad['off']}); mine.add('fine')
    if rad.get('lt') is not None and rad['lt'] < 15: O = [x for x in O if x['k'] != 'temporale'] + [{'k': 'temporale', 'at': now, 'v': round(rad['lt'])}]; mine.add('temporale')
    K = row['sent'].get('k', {}); O = sorted(O, key=lambda x: x['at'])
    return [x for x in O if x['at'] - now < (10800 if x['k'] == 'temporale' else 6000) and now - K.get(x['k'], 0) > 2700 and (not fresh or x['k'] in mine)]      # the phone is awake: it gives by itself what the model says
DIC = {}
def tr(lang, s):
    if lang == 'it': return s
    if lang not in DIC:
        try: DIC[lang] = json.load(open(os.path.join(ROOT, 'data', 'i18n', lang + '.json')))
        except Exception: DIC[lang] = {}
    return DIC[lang].get(s) or s
def text(x, lang, tz, now):
    t = lambda s: tr(lang, s); k, v = x['k'], x.get('v')
    a = {'temporale': t('Rischio temporale') + (f' · ⚡ {v} km' if v is not None else ''), 'pioggia': t('arriva la pioggia'), 'neve': t('arriva la neve'), 'fine': t('smette di piovere'), 'vento': f"{t('le raffiche salgono a')} {v} km/h", 'freddo': f"{t('la temperatura percepita scende di')} {v}°", 'nebbia': f"{t('nebbia: visibilità a')} {v} m"}[k]
    if x['at'] - now < 300: return f"{IC[k]} {a}, {t('adesso')}"
    try: z = ZoneInfo(tz)
    except Exception: z = ZoneInfo('Europe/Rome')
    return f"{IC[k]} {a} {t('verso le')} {dt.datetime.fromtimestamp(round(x['at'] / 300) * 300, z):%H:%M}"
WC = {}
def forecast(la, lo, now):
    k = (round(la * 20) / 20, round(lo * 20) / 20)
    if k in WC and now - WC[k][0] < 600: return WC[k][1]
    try: j = json.loads(urllib.request.urlopen(f'https://api.open-meteo.com/v1/forecast?latitude={k[0]:.2f}&longitude={k[1]:.2f}&{WX}', timeout=20).read())
    except Exception as e: log('previsione', repr(e)[:80]); return WC[k][1] if k in WC and now - WC[k][0] < 5400 else None
    WC[k] = (now, j); return j
def turn(R):
    now = time.time(); iso = urllib.parse.quote(dt.datetime.now(dt.timezone.utc).isoformat()); rest('walk_subs?expires_at=lt.' + iso, 'DELETE', None, {'Prefer': 'return=minimal'}); L = rest('walk_subs?select=id,sub,lat,lon,pos_at,kmh,mode,pts,lang,tz,sent,created_at') or []
    for r in L:
        try:
            if r['sent'].get('n', 0) >= 10: continue
            w = place(r); la, lo, _ = w(now); A = decide(r, now, R.look(w, now), forecast(la, lo, now))
            if not A: continue
            from pywebpush import webpush, WebPushException
            body = '\n'.join(text(x, r['lang'], r['tz'], now) for x in A)
            try: webpush(subscription_info=r['sub'], data=json.dumps({'title': 'Foreclime', 'body': body, 'tag': 'libera', 'url': './#' + ('bici' if r['mode'] == 'bici' else 'percorso'), 'walk': [x['k'] for x in A]}), vapid_private_key=VPRIV, vapid_claims={'sub': 'mailto:noreply@github.com'}, ttl=1800, headers={'Urgency': 'high'}, timeout=15)
            except WebPushException as e:
                if e.response is not None and e.response.status_code in (404, 410): rest('walk_subs?id=eq.' + r['id'], 'DELETE'); log('iscrizione scaduta rimossa')
                else: log('invio non riuscito', getattr(e.response, 'status_code', ''))
                continue
            S = r['sent']; S['n'] = S.get('n', 0) + 1; S['k'] = {**S.get('k', {}), **{x['k']: int(now) for x in A}}; rest('walk_subs?id=eq.' + r['id'], 'PATCH', {'sent': S}, {'Prefer': 'return=minimal'}); log('avviso', [x['k'] for x in A])
        except Exception as e: log('uscita saltata', repr(e)[:120])
    return len(L)
def main(live, secs):
    if not (URL and KEY and VPRIV and CFG.get('vapidPublic')): log('non configurato: niente da fare'); return
    R = Radar(live); t0 = time.time(); bad = 0; mx = 0
    while time.time() - t0 < secs:
        t = time.time()
        try: mx = max(mx, turn(R)); bad = 0
        except urllib.error.HTTPError as e:
            if e.code == 404: log('tabella walk_subs non ancora creata (docs/camminate.sql)'); return
            bad += 1; log('database', e.code)
        except Exception as e: bad += 1; log('giro saltato', repr(e)[:120])
        if bad > 5: log('troppi errori: mi fermo'); return
        time.sleep(max(5, 120 - (time.time() - t)))
    log('fine del turno, uscite seguite al massimo', mx)
def test():
    import subprocess, random, re, tempfile, numpy as np; from PIL import Image
    ok = True
    def chk(n, c):
        nonlocal ok; ok &= bool(c); print('  ok' if c else '  ERRORE', n)
    # the rules against those of the app, on random hours
    random.seed(3); C = []; T0 = 1798700000 // 3600 * 3600
    for c in range(400):
        n = 30; ch = lambda *a: random.choice(a); h = {'time': [T0 + 3600 * i for i in range(n)], 'temperature_2m': [ch(-2, .5, 4, 12) for _ in range(n)], 'apparent_temperature': [round(random.uniform(-6, 9), 1) for _ in range(n)], 'precipitation': [ch(0, 0, 0, .3, .6, 3) for _ in range(n)], 'precipitation_probability': [ch(0, 30, 60) for _ in range(n)], 'weather_code': [ch(3, 3, 61, 61, 95) if c % 3 == 0 else 3 for _ in range(n)], 'wind_gusts_10m': [round(random.uniform(10, 70)) for _ in range(n)], 'cape': [ch(0, 0, 0, 900) for _ in range(n)], 'visibility': [ch(20000, 20000, 9000, 420) for _ in range(n)]}
        j = {'hourly': h}
        if c % 4: j['minutely_15'] = {'time': [T0 + 900 * i for i in range(4 * n)], 'precipitation': [ch(0, 0, 0, .05, .3, 1) if c % 2 else (0 if (i // 9 + c) % 3 else .5) for i in range(4 * n)]}
        C.append({'j': j, 'now': T0 + random.randint(0, 20 * 3600)})
    lib = open(os.path.join(ROOT, 'libera.js'), encoding='utf8').read(); a = lib.index('function lbNext('); b = lib.index('\nconst LB_IC', a); rh = re.search(r'^function rtHour\(.*$', open(os.path.join(ROOT, 'index.html'), encoding='utf8').read(), re.M)[0]
    with tempfile.TemporaryDirectory() as D:
        json.dump(C, open(D + '/c.json', 'w')); open(D + '/t.js', 'w').write(rh + '\n' + lib[a:b] + "\nconst C=JSON.parse(require('fs').readFileSync(process.argv[2]));const H0={cloud_cover_low:[],freezing_level_height:[],snow_depth:[]};console.log(JSON.stringify(C.map(c=>{Object.assign(c.j.hourly,H0);return lbNext(c.j,c.now*1000).O.map(x=>[x.k,Math.round(x.at/1000),x.v==null?null:x.v])})))")
        r = subprocess.run(['node', D + '/t.js', D + '/c.json'], capture_output=True, text=True); J = json.loads(r.stdout) if r.stdout else print(r.stderr[:500]) or []
        key = lambda L: sorted((k, t, None if v is None else round(v, 1)) for k, t, v in L); dif = [i for i, (c, q) in enumerate(zip(C, J)) if any(abs(x[1] - y[1]) > 1 or x[0] != y[0] or abs((x[2] or 0) - (y[2] or 0)) > (51 if x[0] == 'nebbia' else 1.01) for x, y in zip(key(q), key([(o['k'], o['at'], o.get('v')) for o in ahead(c['j'], c['now'])[0]]))) or len(q) != len(ahead(c['j'], c['now'])[0])]
        chk(f'stesse regole del telefono su {len(J)} casi, diversi {len(dif)}', len(J) == 400 and not dif)
        # a radar with a wall of rain coming from the west, over Matera
        live = D + '/live'; os.makedirs(live + '/radar'); R = Radar(live); _, x0, y0, w, h = R.R[0]; W_, H_ = 550, 621; now = 1798710000; F = []
        def frame(k, edge, fc=0, lt=None):
            v = np.zeros((H_, W_), np.uint8); v[:, :int((edge - x0) / w * W_)] = 120; f = ('fc' if fc else '') + f'{k}.png'; Image.fromarray(v).save(f'{live}/radar/v{f}'); F.append({'t': (now + k * 300) * 1000, 'f': f, **({'fc': 1} if fc else {}), **({'lt': lt} if lt else {})})
        frame(0, 16.2); [frame(k, 16.2 + .08 * k, 1) for k in range(1, 13)]; J_ = {'frames': F}; json.dump(J_, open(live + '/radar.json', 'w')); iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).isoformat()
        row = {'lat': 40.67, 'lon': 16.6, 'pos_at': iso(now - 600), 'kmh': 9, 'mode': 'piedi', 'sent': {'n': 0, 'k': {}}, 'lang': 'it', 'tz': 'Europe/Rome'}; q = R.look(place(row), now); A = decide(row, now, q, None)
        chk(f"pioggia dal radar tra {round((A[0]['at'] - now) / 60) if A else None} minuti", len(A) == 1 and A[0]['k'] == 'pioggia' and 1200 <= A[0]['at'] - now <= 1800); print('   ', text(A[0], 'it', 'Europe/Rome', now), '|', text(A[0], 'en', 'Europe/London', now))
        row['sent']['k'] = {'pioggia': now - 600}; chk('non si ripete', not decide(row, now, q, None)); row['sent']['k'] = {}
        # by bike with a route to the east, away from the rain: no alert; to the west: earlier
        P = lambda s: [[40.67, 16.6 + s * .12 * i, 1200 * i] for i in range(9)]; E, Wt = ({**row, 'mode': 'bici', 'kmh': 24, 'pts': P(s)} for s in (1, -1)); qe, qw = R.look(place(E), now), R.look(place(Wt), now)
        chk('percorso verso est, davanti alla pioggia: arriva piu\' tardi che da fermo', qe['on'] > q['on'] + 600); chk('percorso verso ovest: la incontra prima', decide(Wt, now, qw, None) and qw['on'] < q['on'])
        lp = [[40.67, 16.6 + .12 * min(i, 8 - i), 1200 * i] for i in range(9)]; back = {**row, 'mode': 'bici', 'pts': lp, 'lon': 16.72, 'pos_at': iso(now), 'created_at': iso(now - 8400)}; chk('andata e ritorno: capisce che sta tornando', place(back)(now + 600)[1] < 16.7)
        r1, r2 = place({**row, 'mode': 'bici', 'kmh': 25})(now)[2], place({**row, 'mode': 'bici', 'kmh': 25, 'pos_at': iso(now - 3600)})(now)[2]; chk(f'senza percorso il cerchio cresce: {r1:.1f} km dopo 10 minuti, {r2:.1f} dopo un\'ora', 3 < r1 < 5 and 15 < r2 <= 17)
        F[0]['lt'] = [[16.7, 40.7, 0]]; json.dump(J_, open(live + '/radar.json', 'w')); q = R.look(place(row), now); A = decide(row, now, q, None); chk('fulmini a ' + str(round(q.get('lt', 99))) + ' km: temporale subito', A[0]['k'] == 'temporale' and A[0]['at'] == now); print('   ', text(A[0], 'it', 'Europe/Rome', now))
        chk('lontano dal radar resta il modello', not R.look(lambda t: (30., 100., 2), now)['cov']); chk('radar vecchio non usato', not R.look(place(row), now + 7200)['cov'])
        base = {'time': [now // 3600 * 3600 + 3600 * i for i in range(12)], 'temperature_2m': [9] * 12, 'apparent_temperature': [7] * 12, 'precipitation': [0] * 12, 'precipitation_probability': [10] * 12, 'weather_code': [3] * 12, 'wind_gusts_10m': [20, 20, 60] + [60] * 9, 'cape': [0] * 12, 'visibility': [20000] * 12}; q0 = {'cov': False}
        chk('vento dal modello con il telefono in standby', [x['k'] for x in decide(row, now, q0, {'hourly': base})] == ['vento']); chk('con il telefono sveglio ci pensa il telefono', not decide({**row, 'pos_at': iso(now - 60)}, now, q0, {'hourly': base}))
    print('TUTTO OK' if ok else 'ERRORI'); return ok
if __name__ == '__main__':
    if sys.argv[1] == 'test': sys.exit(0 if test() else 1)
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 3000)
