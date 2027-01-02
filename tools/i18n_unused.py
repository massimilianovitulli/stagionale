"""Translation keys that nothing seems to use any more: the Italian texts of data/i18n/<l>.json
that appear nowhere in the app's code, in the data files or in the pipelines that write texts for the app.
A key counts as used when its text (or its text with JavaScript escapes, or split at a ${...} hole) is found outside the dictionaries.
It only LISTS candidates: texts can be put together at run time or come from a server, so nothing is deleted without --apply,
and --apply removes the candidates from data/i18n/<l>.json only (never from index.html), after a look at the list.
Usage: python tools/i18n_unused.py [--apply] [--list]"""
import os, re, sys, json, glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); LANGS = ['en', 'fr', 'es', 'de', 'pt', 'nl', 'pl', 'sv', 'no', 'da', 'ro', 'el', 'cs', 'hr', 'hu', 'tr', 'uk', 'fi', 'sk', 'sl', 'bg', 'ar', 'sr', 'ru']
code = '\n'.join(open(os.path.join(R, f), encoding='utf-8').read() for f in ['index.html'] + [os.path.basename(f) for f in glob.glob(os.path.join(R, '*.js')) if os.path.basename(f) not in ('sw.js', 'lingua.js')])
keys = set()
other = {l: json.load(open(os.path.join(R, f'data/i18n/{l}.json'), encoding='utf-8')) for l in LANGS}
for D in other.values(): keys |= {k for k in D if not k.startswith('__')}
hay = [code]
for pat in ('data/*.json', 'data/geo/*.json', 'grid/*.json', 'tools/*.py', 'pipeline/*.py', 'sw.js', '*.webmanifest'):
    for f in glob.glob(os.path.join(R, pat)):
        if '/i18n' in f.replace('\\', '/') or os.path.getsize(f) > 8e6: continue
        try: hay.append(open(f, encoding='utf-8').read())
        except Exception: pass
hay = '\n'.join(hay); hay2 = hay.replace("\\'", "'").replace('\\"', '"').replace('\\u00a0', '\u00a0')
jhay = None
def used(k):
    if k in hay or k in hay2: return True
    if json.dumps(k, ensure_ascii=True)[1:-1] in hay: return True               # \\uXXXX form in the JSON data
    parts = [p for p in re.split(r'\s*(?:\{\w*\}|…|\.\.\.)\s*', k) if len(p) >= 6]
    return bool(parts) and len(parts) > 1 and all(p in hay2 for p in parts)
dead = sorted(k for k in keys if not used(k))
en_only = [k for k in dead if all(k not in D for l, D in other.items() if l != 'en')]
print(f'chiavi in tutto {len(keys)} · candidate non usate {len(dead)} (di cui solo nel dizionario EN: {len(en_only)})')
for l in LANGS: print(f'  {l}: {sum(1 for k in dead if k in other[l])} su {len(other[l])}, circa {sum(len(k) + len(other[l][k]) + 6 for k in dead if k in other[l]) // 1024} kB')
if '--list' in sys.argv: [print('  -', k[:110].replace('\n', ' ')) for k in dead]
if '--apply' in sys.argv:
    for l in LANGS:
        D = {k: v for k, v in other[l].items() if k not in dead}; json.dump(D, open(os.path.join(R, f'data/i18n/{l}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('tolte da data/i18n/*.json (index.html e tools/i18n_fix.json non toccati)')
