"""Checks every radar of the app on the published files (branch 'live'), or on a local copy of them.
For each area: number of frames, age of the newest measured one, forecast frames, every picture present (value picture "v<time>.png"
and palette picture), size of the pictures against radar.json, known towns inside the covered part of the picture and inside the map of the app,
lightning (state, points, size of the file). Prints one line per area and the problems found; exit code 1 if any area has a problem.
Usage: python tools/radar_check.py [folder or URL of the live branch] [--now 2026-12-24T16:30Z] [--json out.json]
  default: https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/   (with a folder, "now" is the newest frame found unless --now is given)"""
import os, sys, io, json, time, datetime as dt, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = [a for a in sys.argv[1:] if not a.startswith('--')]; SRC = A[0] if A else 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/live/'
opt = lambda k: (sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None); WEB = SRC.startswith('http')
# area -> folder, map of the app (grid/<k>_region.json or grid/meta.json), minutes between frames, towns that the radar must cover: (name, lon, lat)
AREAS = {'it': ('', 5, [('Milano', 9.19, 45.46), ('Roma', 12.48, 41.9), ('Napoli', 14.25, 40.85), ('Bari', 16.87, 41.12), ('Palermo', 13.36, 38.12), ('Cagliari', 9.11, 39.22)]),
         'dach': ('dach/', 5, [('Berlin', 13.4, 52.52), ('München', 11.58, 48.14), ('Zürich', 8.54, 47.37), ('Hamburg', 9.99, 53.55)]),
         'ukie': ('ukie/', 15, [('London', -0.13, 51.5), ('Dublin', -6.26, 53.35), ('Edinburgh', -3.19, 55.95)]),
         'europa': ('europa/', 15, [('Paris', 2.35, 48.86), ('Madrid', -3.7, 40.42), ('Berlin', 13.4, 52.52), ('Warszawa', 21.01, 52.23), ('Milano', 9.19, 45.46)]),
         'na': ('na/', 12, [('New York', -74.0, 40.71), ('Chicago', -87.63, 41.88), ('Toronto', -79.38, 43.65), ('Dallas', -96.8, 32.78)]),
         'hawaii': ('hawaii/', 10, [('Honolulu', -157.86, 21.31), ('Hilo', -155.09, 19.71)])}
def get(path):
    if WEB:
        try:
            with urllib.request.urlopen(urllib.request.Request(SRC + path + ('?t=%d' % (time.time() // 60)), headers={'User-Agent': 'Foreclime radar_check'}), timeout=40) as r: return r.read()
        except Exception: return None
    p = os.path.join(SRC, path); return open(p, 'rb').read() if os.path.exists(p) else None
def region(a):
    try: return json.load(open(os.path.join(ROOT, 'grid', 'meta.json')))['regions']['it'] if a == 'it' else json.load(open(os.path.join(ROOT, 'grid', a + '_region.json')))
    except Exception: return None
def main():
    from PIL import Image
    import numpy as np
    R = {}; newest = 0
    for a, (d, step, towns) in AREAS.items():
        raw = get(d + 'radar.json'); r = R[a] = {'problems': []}
        if not raw: r['problems'].append('radar.json non letto'); continue
        try: J = json.loads(raw)
        except Exception: r['problems'].append('radar.json illeggibile'); continue
        F = J.get('frames') or []; past = [f for f in F if not f.get('fc')]; r.update(J=J, F=F, past=past, d=d, step=step, towns=towns, bytes=len(raw))
        if past: newest = max(newest, past[-1]['t'])
    now = dt.datetime.fromisoformat(opt('--now').replace('Z', '+00:00')).timestamp() * 1000 if opt('--now') else (time.time() * 1000 if WEB else newest + 4 * 60000)
    for a, r in R.items():
        if 'J' not in r: continue
        J, F, past, d, step, towns = r['J'], r['F'], r['past'], r['d'], r['step'], r['towns']; P = r['problems']; b = region(a)
        if not past: P.append('nessuna immagine misurata'); continue
        age = (now - past[-1]['t']) / 60000; r['age'] = round(age); r['frames'] = len(past); r['fc'] = len(F) - len(past)
        if age > 25 + (step if step > 5 else 0) + 10: P.append(f'ultima immagine di {age:.0f} minuti fa')
        if len(past) < 6: P.append(f'solo {len(past)} immagini misurate')
        if not r['fc']: P.append('nessuna immagine di previsione')
        gaps = [round((y['t'] - x['t']) / 60000) for x, y in zip(past, past[1:])]; r['gaps'] = max(gaps) if gaps else 0
        if gaps and max(gaps) > 3 * step: P.append(f'buco di {max(gaps)} minuti tra due immagini')
        miss = []; cover = None; dims = set()
        for f in F:
            for pre in ('v', ''):
                x = get(d + 'radar/' + pre + f['f'])
                if not x: miss.append(pre + f['f']); continue
                if pre == 'v' and f is past[-1]:
                    im = np.asarray(Image.open(io.BytesIO(x)).convert('L')); dims.add(im.shape[::-1]); cover = im
        r['missing'] = len(miss); r['palette_missing'] = sum(1 for m in miss if not m.startswith('v'))
        if any(m.startswith('v') for m in miss): P.append(f"{sum(1 for m in miss if m.startswith('v'))} immagini dei valori mancanti (es. {next(m for m in miss if m.startswith('v'))})")
        if cover is not None:
            h, w = cover.shape
            if (J.get('w'), J.get('h')) != (w, h): P.append(f"immagine {w}x{h}, radar.json dice {J.get('w')}x{J.get('h')}")
            r['covered'] = round(float((cover != 255).mean()) * 100); r['rain'] = round(float(((cover > 0) & (cover < 255)).mean()) * 100, 1)
            if b:      # the picture has the bounds of the map of the app: a known town must fall inside both, and where the radar sees
                out = []
                for n, lo, la in towns:
                    fx = (lo - b['lon0']) / (b['nx'] * b['dlon']); fy = (b['lat0'] - la) / (b['ny'] * b['dlat'])
                    if not (0 <= fx < 1 and 0 <= fy < 1): out.append(n + ' fuori dalla mappa'); continue
                    if cover[int(fy * h), int(fx * w)] == 255: out.append(n + ' in zona non coperta')
                r['towns_bad'] = out
                if len(out) > len(towns) / 2: P.append('confini sospetti: ' + ', '.join(out))
            else: P.append('mappa di base non trovata nel repo')
        ltj = get(d + 'radar_lt.json'); n_lt = sum((f.get('ln') or len(f.get('lt') or [])) for f in F)
        r['lt'] = J.get('lt', 'vecchio formato (dentro radar.json)' if any('lt' in f for f in F) else 'vecchio formato, nessun punto'); r['lt_points'] = n_lt; r['lt_bytes'] = len(ltj) if ltj else 0
        if J.get('lt') and n_lt and not ltj: P.append('radar_lt.json mancante con fulmini dichiarati')
        if ltj:
            try:
                L = json.loads(ltj)['lt']; bad = [f['f'] for f in F if (f.get('ln') or 0) * 3 != len(L.get(f['f'], []))]
                if bad: P.append(f'fulmini: {len(bad)} immagini con un numero di punti diverso da quello dichiarato')
            except Exception: P.append('radar_lt.json illeggibile')
    print(f"radar controllati su {SRC} · adesso = {dt.datetime.fromtimestamp(now / 1000, dt.timezone.utc):%Y-%m-%d %H:%M} UTC")
    for a, r in R.items():
        if 'age' not in r: print(f"  {a:<7} PROBLEMA: {'; '.join(r['problems'])}"); continue
        print(f"  {a:<7} misurate {r['frames']:>2} (ultima {r['age']:>3} min fa, passo max {r['gaps']} min) · previsione {r['fc']:>2} · mancanti {r['missing']} (di cui tavolozza {r['palette_missing']}) · coperto {r.get('covered', '?')}% · pioggia {r.get('rain', '?')}% · città fuori: {', '.join(r.get('towns_bad') or []) or 'nessuna'} · fulmini: {r['lt']}, {r['lt_points']} punti, {r['lt_bytes'] // 1024} kB · radar.json {r['bytes']} byte" + (f"\n          PROBLEMI: {'; '.join(r['problems'])}" if r['problems'] else ''))
    if opt('--json'): json.dump({a: {k: v for k, v in r.items() if k not in ('J', 'F', 'past', 'towns')} for a, r in R.items()}, open(opt('--json'), 'w'), ensure_ascii=False, indent=1)
    return not any(r['problems'] for r in R.values())
if __name__ == '__main__': sys.exit(0 if main() else 1)
