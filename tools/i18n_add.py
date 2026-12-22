"""Adds translations to the app: EN in index.html (only keys not there yet), the other languages in data/i18n/<l>.json,
and the same entries in tools/i18n_fix.json so a new machine pass keeps them.
Usage from Python: from i18n_add import apply; apply({'testo italiano': {'en': ..., 'fr': ..., 'nl': ...}})"""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ['fr', 'es', 'de', 'pt', 'nl', 'pl']
def apply(T):
    p = os.path.join(R, 'index.html'); s = open(p).read()
    new = {a: v['en'] for a, v in T.items() if v.get('en') and f'{json.dumps(a, ensure_ascii=False)}:' not in s}
    if new:
        k = s.index('const EN = {') + len('const EN = {')
        s = s[:k] + '\n' + ''.join(f' {json.dumps(a, ensure_ascii=False)}: {json.dumps(b, ensure_ascii=False)},' for a, b in new.items()) + s[k:]
        open(p, 'w').write(s)
    fp = os.path.join(R, 'tools/i18n_fix.json'); FIX = json.load(open(fp))
    n = 0
    for l in LANGS:
        f = os.path.join(R, f'data/i18n/{l}.json'); D = json.load(open(f))
        for a, v in T.items():
            if v.get(l): D[a] = v[l]; FIX.setdefault(l, {})[a] = v[l]; n += 1
        json.dump(D, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(FIX, open(fp, 'w'), ensure_ascii=False, indent=1)
    print('EN nuove', len(new), '· voci nelle altre lingue', n)
