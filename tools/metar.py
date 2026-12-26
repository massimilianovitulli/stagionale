"""Airport readings of the whole world (METAR, aviationweather.gov, NOAA, public domain) every 10 minutes, in squares of 10 degrees with a margin, for the "now" of the app: temperature corrected with the nearest airports, rain seen or not seen.
  python tools/metar.py OUT      OUT/m_<row>_<column>.json {made, s: [[id, name, lat, lon, height m, temperature, weather (0 dry, 1 drizzle, 2 rain, 3 snow, 4 thunderstorm with rain, -1 not observed), time in minutes since 1970]]}
Checked on 26 December 2026 hiding one airport at a time: error of the present temperature 1.31 -> 1.20 degrees (1,112 airports), tropics 1.40 -> 1.15 (68)."""
import csv, gzip, io, json, math, os, re, sys, time, calendar, urllib.request
def get(u):
    for k in range(3):
        try: return gzip.decompress(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}), timeout=60).read()).decode('utf8', 'replace')
        except Exception as e: err = e; time.sleep(4 + 6 * k)
    raise err
def wx(raw, w):
    q = [x for x in w.split() if not x.startswith(('VC', 'RE'))]; s = ' '.join(q)
    if re.search('SN|SG|PL|IC|GS', s) and 'RA' not in s: return 3
    if 'TS' in s and re.search('RA|GR', s): return 4
    if re.search('RA|GR|UP|SN', s): return 3 if 'SN' in s and s.index('SN') < (s.index('RA') if 'RA' in s else 99) else 2
    if 'DZ' in s: return 1
    return -1 if re.search(r'\bAUTO\b', raw) and not w and re.search(r'//(?: |$)|PWINO|AO1', raw) else 0
def main(out):
    now = time.time(); os.makedirs(out, exist_ok=True); N = {}; f = os.path.join('/tmp', 'metar_nomi.json')
    try: N = json.load(open(f))
    except Exception:
        try: N = {x.get('icaoId') or x.get('id'): x.get('site') or '' for x in json.loads(get('https://aviationweather.gov/data/cache/stations.cache.json.gz'))}; json.dump(N, open(f, 'w'))
        except Exception as e: print('nomi', repr(e)[:120])
    L = get('https://aviationweather.gov/data/cache/metars.cache.csv.gz').split('\n'); L = L[next(i for i, l in enumerate(L) if l.startswith('raw_text')):]; S = {}
    for r in csv.DictReader(io.StringIO('\n'.join(L))):
        try: la, lo, T = float(r['latitude']), float(r['longitude']), float(r['temp_c']); t = calendar.timegm(time.strptime(r['observation_time'][:19], '%Y-%m-%dT%H:%M:%S'))
        except Exception: continue
        k = r['station_id']
        if not 0 <= now - t < 5400 or (k in S and S[k][7] >= t // 60) or abs(la) > 89: continue
        S[k] = [k, N.get(k, '').split('/')[0].strip()[:34], round(la, 3), round(lo, 3), round(float(r['elevation_m'] or 0)), T, wx(r['raw_text'], r['wx_string'] or ''), t // 60]
    assert len(S) > 2000, len(S); G = {}
    for s in S.values():
        for i in {int((s[2] + d + 90) // 10) for d in (-1.5, 0, 1.5)}:
            for j in {int((s[3] + d + 180) // 10) % 36 for d in (-3, 0, 3)}: G.setdefault((i, j), []).append(s)
    for x in os.listdir(out):
        if x.startswith('m_'): os.remove(os.path.join(out, x))
    for (i, j), q in G.items(): json.dump({'made': round(now * 1000), 's': q}, open(f'{out}/m_{i}_{j}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('aeroporti', len(S), 'con pioggia o neve', sum(s[6] > 0 for s in S.values()), 'senza tempo osservato', sum(s[6] < 0 for s in S.values()), 'riquadri', len(G))
if __name__ == '__main__': main(sys.argv[1])
