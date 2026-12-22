"""Foreclime questionnaire: daily summary of the answers (totals only: no free text, no email).
Reads Supabase with the service key (GitHub secret SUPABASE_SERVICE_KEY) and writes OUT/results.json, published on the branch 'survey'.
Van Westendorp price sensitivity: the four price questions give the acceptable price range and the optimal price point.
Usage: python tools/survey_results.py OUTDIR"""
import os, sys, json, urllib.request, datetime as dt
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/tmp/survey'
CFG = json.load(open(os.path.join(HERE, '..', 'data', 'config.json')))
URL, KEY = CFG.get('supaUrl', '').rstrip('/'), os.environ.get('SUPABASE_SERVICE_KEY', '')
MIN_N = 5   # below this, nothing is published (a single person could be recognised)

def get(path):
    r = urllib.request.Request(URL + '/rest/v1/' + path, headers={'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Accept': 'application/json'})
    return json.loads(urllib.request.urlopen(r, timeout=60).read())

def share(rows, key, multi=False):
    c = Counter()
    for a in rows:
        v = a.get(key)
        if v is None or v == []: continue
        for x in (v if multi else [v]): c[x] += 1
    n = sum(1 for a in rows if a.get(key) not in (None, [], ''))
    return {'n': n, 'counts': dict(c.most_common())}

def vw(rows):
    P = [a['vw'] for a in rows if isinstance(a.get('vw'), dict) and all(isinstance(a['vw'].get(k), (int, float)) for k in ('economico', 'affare', 'caro', 'troppo'))]
    if len(P) < MIN_N: return None
    n = len(P); grid = [x / 2 for x in range(0, 121)]   # 0 … 60 € every 0.50 €
    cur = {'troppo_economico': [sum(p['economico'] >= g for p in P) / n for g in grid], 'economico': [sum(p['affare'] >= g for p in P) / n for g in grid],
           'caro': [sum(p['caro'] <= g for p in P) / n for g in grid], 'troppo_caro': [sum(p['troppo'] <= g for p in P) / n for g in grid]}
    def cross(a, b):   # first price where the falling curve a meets the rising curve b
        for i, g in enumerate(grid):
            if a[i] <= b[i]: return g
        return None
    not_cheap = [1 - x for x in cur['economico']]; not_exp = [1 - x for x in cur['caro']]
    return {'n': n, 'grid': grid, 'curves': {k: [round(x, 3) for x in v] for k, v in cur.items()},
            'prezzo_ottimale': cross(cur['troppo_economico'], cur['troppo_caro']), 'prezzo_indifferenza': cross(cur['economico'], cur['caro']),
            'minimo_accettabile': cross(cur['troppo_economico'], not_cheap), 'massimo_accettabile': cross(not_exp, cur['troppo_caro']),
            'mediana_affare': sorted(p['affare'] for p in P)[n // 2]}

def nps(rows):
    v = [a['nps'] for a in rows if isinstance(a.get('nps'), (int, float))]
    if not v: return None
    return {'n': len(v), 'nps': round((sum(x >= 9 for x in v) - sum(x <= 6 for x in v)) / len(v) * 100), 'media': round(sum(v) / len(v), 1)}

def importance(rows):
    out = {}
    for a in rows:
        for k, x in (a.get('imp') or {}).items():
            if isinstance(x, (int, float)): out.setdefault(k, []).append(x)
    return {k: {'media': round(sum(v) / len(v), 2), 'top': round(sum(x >= 4 for x in v) / len(v), 3), 'n': len(v)} for k, v in out.items()}

def block(rows):
    return {'n': len(rows), 'lingua': share(rows, 'lang'), 'eta': share(rows, 'eta'), 'zona': share(rows, 'zona'), 'profilo': share(rows, 'profilo'), 'freq': share(rows, 'freq'),
            'perche': share(rows, 'perche', True), 'app': share(rows, 'app', True), 'fastidi': share(rows, 'fastidi', True), 'pagato': share(rows, 'pagato'),
            'formula': share(rows, 'formula'), 'pubblicita': share(rows, 'pubblicita'), 'mezzi': share(rows, 'mezzi', True), 'prezzoviaggio': share(rows, 'prezzoviaggio'),
            'lavoro': share(rows, 'lavoro'), 'importanza': importance(rows), 'prezzo': vw(rows), 'consiglio': nps(rows)}

def main():
    if not URL or not KEY: print('manca la configurazione Supabase'); return
    rows = [r['answers'] for r in get('survey?select=answers,created_at&order=created_at.asc&limit=20000') if isinstance(r.get('answers'), dict)]
    for a in rows: a.setdefault('lang', 'it')   # the first answers came only from the Italian page
    os.makedirs(OUT, exist_ok=True)
    res = {'aggiornato': dt.datetime.utcnow().strftime('%Y-%m-%dT%H:%MZ'), 'n': len(rows)}
    if len(rows) >= MIN_N:
        res['tutti'] = block(rows)
        prof = Counter(a.get('profilo') for a in rows)
        res['per_profilo'] = {p: block([a for a in rows if a.get('profilo') == p]) for p, c in prof.items() if p and c >= MIN_N}
        lng = Counter(a.get('lang') for a in rows)   # Italy and each foreign language on their own
        res['per_lingua'] = {l: block([a for a in rows if a.get('lang') == l]) for l, c in lng.items() if l and c >= MIN_N}
    try: res['contatti'] = dict(Counter(r['kind'] for r in get('contacts?select=kind&limit=20000')))
    except Exception as e: print('contatti non letti', e)
    try:
        c = Counter()
        for r in get('interest?select=feature,n&limit=20000'): c[r['feature']] += r['n']
        res['interesse'] = dict(c.most_common())
    except Exception as e: print('interesse non letto', e)
    json.dump(res, open(os.path.join(OUT, 'results.json'), 'w'), ensure_ascii=False)
    print('risposte', len(rows), '· contatti', res.get('contatti'), '· interesse', res.get('interesse'))

if __name__ == '__main__': main()
