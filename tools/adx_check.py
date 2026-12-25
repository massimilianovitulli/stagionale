"""Does the map of "Adesso" show the rain that the airports report?   python tools/adx_check.py DIR   (DIR = output of tools/adx.py, with its src/)
Truth: the present weather in the latest METARs of the world (NOAA Aviation Weather Center). For each airport of the box whose report is within 12 minutes of a past picture: is there precipitation on the map
within about 8 km? Counted apart for radar and satellite areas, for light and stronger precipitation; false alarms on the airports that report a visibility of 10 km and no weather."""
import sys, os, io, csv, gzip, json, re, datetime as dt
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import adx
from scipy import ndimage
def metars():
    raw = gzip.decompress(adx.get('https://aviationweather.gov/data/cache/metars.cache.csv.gz')).decode('utf8', 'ignore').splitlines(); i = next(i for i, l in enumerate(raw) if l.startswith('raw_text')); o = []
    for r in csv.DictReader(raw[i:]):
        try: o.append((r['station_id'], float(r['latitude']), float(r['longitude']), dt.datetime.fromisoformat(r['observation_time'].replace('Z', '+00:00')), r.get('wx_string') or '', r['raw_text'], r.get('elevation_m')))
        except Exception: pass
    return o
def main(D):
    I = json.load(open(D + '/index.json')); F = [f for f in I['frames'] if not f.get('fc')]; P = {f['t']: adx.dec(np.array(Image.open(f"{D}/{f['r']}"))) for f in F}; cov = np.array(Image.open(D + '/cov.png')); M = metars(); print('METAR nel mondo', len(M), 'con precipitazione', sum(bool(re.search('RA|SN|DZ|PL|SG|GR|GS', m[4])) for m in M)); T = {}; miss = []; pairs = []
    for s, la, lo, t, wx, raw, el in M:
        if not (abs(la) < 80 and abs(lo) <= 180): continue
        x, y = int((lo - adx.LO0) / (adx.LO1 - adx.LO0) * adx.W), int((adx.merc(adx.LA1) - adx.merc(la)) / (adx.merc(adx.LA1) - adx.merc(adx.LA0)) * adx.H)
        if not (4 <= x < adx.W - 4 and 4 <= y < adx.H - 4): continue
        k = min(P, key=lambda q: abs(q / 1000 - t.timestamp()))
        if abs(k / 1000 - t.timestamp()) > 720: continue
        pr = re.search('(RA|SN|DZ|PL|SG|GR|GS)', wx) and not re.search('(^| )(VC|RE)', wx); dry = not wx and re.search(' (9999|CAVOK|10SM) ?', raw + ' ')
        if not pr and not dry: continue
        ri = 'radar' if cov[min(y // 4, cov.shape[0] - 1), min(x // 4, cov.shape[1] - 1)] > 128 else 'satellite'; kd = 'asciutto' if dry else 'neve' if 'SN' in wx or 'SG' in wx else 'pioviggine' if 'DZ' in wx and 'RA' not in wx else 'debole' if '-' in wx else 'forte'
        v = float(P[k][y - 2:y + 3, x - 2:x + 3].max()); d = T.setdefault((ri, kd), [0, 0, 0., []]); d[0] += 1; d[1] += v >= .1; d[3].append(v)
        if pr and v < .1: miss.append((ri, kd, s, round(la, 1), round(lo, 1), wx))
    G = (I.get('wr') or {}).get('frames') or []; Q = {f['t']: adx.dec(np.array(Image.open(f"{D}/{f['r']}"))) for f in G if not f.get('fc')}; wr = I.get('wr')
    for s, la, lo, t, wx, raw, el in M if Q else []:
        if not (abs(la) < 70 and abs(lo) < 179.5) or (adx.LO0 < lo < adx.LO1 and adx.LA0 < la < adx.LA1): continue
        k = min(Q, key=lambda q: abs(q / 1000 - t.timestamp())); v = Q[k]; h, w = v.shape; Y = float(adx.merc(wr['lat'])); y, x = int((Y - float(adx.merc(la))) / (2 * Y) * h), int((lo + 180) / 360 * w)
        if abs(k / 1000 - t.timestamp()) > 1260 or not (2 <= y < h - 2 and 2 <= x < w - 2): continue
        pr = re.search('(RA|SN|DZ|PL|SG|GR|GS)', wx) and not re.search('(^| )(VC|RE)', wx); dry = not wx and re.search(' (9999|CAVOK|10SM) ?', raw + ' ')
        if not pr and not dry: continue
        r = float(v[y - 1:y + 2, x - 1:x + 2].max()); d = T.setdefault(('mondo', 'asciutto' if dry else 'neve' if 'SN' in wx else 'debole' if '-' in wx else 'forte'), [0, 0, 0., []]); d[0] += 1; d[1] += r >= .1; d[3].append(r)
    print('zona      tipo         aeroporti  visti   mediana mm/h di quelli visti')
    for k, (n, h, _, V) in sorted(T.items()): print(k[0].ljust(10), k[1].ljust(12), str(n).rjust(6), f'{h / n:7.0%}', round(float(np.median([v for v in V if v >= .1])) if h else 0, 2))
    print('mancati:', *[' '.join(map(str, m)) for m in miss[:70]], sep='\n  ')
    # what a phone shows when the whole of Europe is on the screen: the values are averaged with the dry points around them
    v = np.array(Image.open(f"{D}/{F[-1]['r']}")).astype(np.float32); s = v[:v.shape[0] // 8 * 8, :v.shape[1] // 8 * 8].reshape(v.shape[0] // 8, 8, v.shape[1] // 8, 8); full = (s >= 28).any((1, 3)); print('caselle con pioggia oltre 0.3 mm/h', int(full.sum()), '· ancora colorate con lo zoom su tutta l Europa (media)', round(float((s.mean((1, 3))[full] >= 28).mean()), 2))
if __name__ == "__main__": main(sys.argv[1])
