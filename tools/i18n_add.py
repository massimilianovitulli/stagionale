"""Adds translations to the app: data/i18n/<l>.json, English included,
and the same entries in tools/i18n_fix.json so a new machine pass keeps them.
Usage from Python: from i18n_add import apply; apply({'testo italiano': {'en': ..., 'fr': ..., 'nl': ...}})"""
import json, os
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANGS = ['en', 'fr', 'es', 'de', 'pt', 'nl', 'pl', 'sv', 'no', 'da', 'ro', 'el', 'cs', 'hr', 'hu', 'tr', 'uk', 'fi', 'sk', 'sl', 'bg', 'ar', 'sr', 'ru']
def apply(T):
    fp = os.path.join(R, 'tools/i18n_fix.json'); FIX = json.load(open(fp))
    n = 0; new = 0
    for l in LANGS:
        f = os.path.join(R, f'data/i18n/{l}.json'); D = json.load(open(f))
        for a, v in T.items():
            if v.get(l): new += l == 'en' and a not in D; D[a] = v[l]; FIX.setdefault(l, {})[a] = v[l]; n += 1
        json.dump(D, open(f, 'w'), ensure_ascii=False, separators=(',', ':'))
    json.dump(FIX, open(fp, 'w'), ensure_ascii=False, indent=1)
    print('EN nuove', new, '· voci in tutto', n)
