"""Machine translation of the app dictionary into new languages (Argos Translate, offline models).
Source: tools/i18n_src.json (EN, INFO_EN, INFO pulled from the app) + the Italian keys of data/i18n/fr.json.
Output: data/i18n/<lang>.json with the same Italian keys. A first pass, to be reviewed by a native speaker."""
import json, re, sys
import argostranslate.package as P, argostranslate.translate as T
langs = sys.argv[1:] or ['de', 'pt']
P.update_package_index(); av = P.get_available_packages()
for a, b in [('it', 'en')] + [('en', l) for l in langs]:
    pk = next(x for x in av if x.from_code == a and x.to_code == b); P.install_from_path(pk.download())
src = json.load(open('tools/i18n_src.json')); EN, INFO_EN, INFO = src['EN'], src['INFO_EN'], src['INFO']
keys = [k for k in json.load(open('data/i18n/fr.json')) if k != '__info']
cache = {}
def raw(t, a, b):
    if (t, a, b) not in cache: cache[(t, a, b)] = T.translate(t, a, b)
    return cache[(t, a, b)]
EDGE = re.compile(r'^([^\wÀ-ÿ"«“(]*)(.*?)([^\wÀ-ÿ"»”)?!.%°]*)$', re.S)
def tr(t, a, b):
    if not t or not re.search(r'[A-Za-zÀ-ÿ]{2}', t): return t
    if re.search(r'<[^>]+>', t):   # keep HTML tags, translate the text between them
        return ''.join(x if x.startswith('<') else tr(x, a, b) for x in re.split(r'(<[^>]+>)', t))
    m = EDGE.match(t); pre, core, post = m.groups() if m else ('', t, '')
    if not re.search(r'[A-Za-zÀ-ÿ]{2}', core): return t
    out = raw(core, a, b)
    if core[:1].isupper() is False and out[:1].isupper() and not core[:1].isdigit(): out = out[:1].lower() + out[1:]
    return pre + out + post
def en_of(k): return EN.get(k) or tr(k, 'it', 'en')
for l in langs:
    D = {}
    for n, k in enumerate(keys):
        D[k] = tr(en_of(k), 'en', l)
        if n % 200 == 0: print(l, n, '/', len(keys), flush=True)
    D.update(json.load(open('tools/i18n_fix.json')).get(l, {}))   # hand corrections win over the machine
    D['__info'] = {k: tr(INFO_EN.get(k) or tr(INFO.get(k, k), 'it', 'en'), 'en', l) for k in json.load(open('data/i18n/fr.json'))['__info']}
    json.dump(D, open(f'data/i18n/{l}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print('written', l, len(D))
