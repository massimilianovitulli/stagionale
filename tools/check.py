"""Pre-publish check: stops the publication if data or files are missing or out of range."""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); err = []
def need(p):
    if not os.path.exists(os.path.join(R, p)): err.append('manca ' + p)
for p in ['index.html', 'sw.js', 'manifest.webmanifest', 'data/data.json', 'data/config.json', 'data/comuni.json', 'grid/meta.json', 'icons/qr.png', 'lingua.js']: need(p)
# the dictionaries: every language must have (nearly) all the texts, or the app would show pieces in Italian
try:
    I = {l: json.load(open(os.path.join(R, f'data/i18n/{l}.json'), encoding='utf-8')) for l in ('en', 'fr', 'es', 'de', 'pt', 'nl', 'pl', 'sv', 'no', 'da', 'ro', 'el', 'cs', 'hr', 'hu', 'tr', 'uk', 'fi', 'sk', 'sl', 'bg', 'ar', 'sr', 'ru')}
    for l, d in I.items():
        if len(d) < 3600: err.append(f'dizionario {l} troppo corto: {len(d)}')
except Exception as e: err.append('dizionari illeggibili: %s' % e)
try:
    D = json.load(open(os.path.join(R, 'data/data.json')))
    N = len(D['periods']); nd = D['ndays']
    if not 6 <= N <= 12: err.append(f'numero di periodi anomalo: {N}')
    if len(D['edges']) != N + 1: err.append('edges incoerenti')
    for r in ('it', 'eu'):
        for f in ('static', 'clim', 'base', 'lines'): need(f'grid/{f}_{r}.' + ('jpg' if f == 'base' else 'png'))
        for k in 'tnpszjfqa':
            for i in range(N): need(f'grid/{k}_{r}_{i}.png')
        for i in range(N): need(f'grid/sc_{r}_{i}.png')
    for i in range(N):
        for pair in (D.get('pairs') or [['A', 'B', 'C']]):     # A+B and C+D are two ways of splitting the same members: each pair sums to 1
            if pair[0] == 'C' and not D.get('hasC'): continue
            t = sum(D['probs'][s][i] for s in pair if s in D['probs'])
            if abs(t - 1) > 0.02: err.append(f'probabilità {"+".join(pair)} che non sommano a 1 nel periodo {i}: {t:.2f}')
    for s in 'ABC':
        if len(D['pDaily'][s]) != nd: err.append('pDaily incompleto')
    for k in ('CN', 'CS'):
        for s in 'AB':
            v = D['phases'][k][s]
            if len(v) != nd or any(x is None or abs(x) > 15 for x in v): err.append(f'fasi {k} {s} anomale')
    for d in D['indices']:
        # some indices are shown only over the days a model really covers (PNA, vortex, heat flux: about 2 weeks)
        if len(d['A']) != len(d['B']) or len(d['A']) < 7 or len(d['A']) > nd or any(v is None for v in d['A'] + d['B']): err.append('serie indice incompleta: ' + d['n'])
    if D['updated'] >= D['next']: err.append('date di aggiornamento incoerenti')
    mp = os.path.join(R, 'data/mv.json')
    if os.path.exists(mp):
        M = json.load(open(mp))
        if 'pts' in M:   # MV Model on the grid (beta 0.2)
            if len(M['t']) != len(M['pts']) or any(len(r) != N for r in M['t']): err.append('MV Model: dimensioni incoerenti')
            for r in ('it', 'eu'):
                for k in 'vw':
                    for i in range(N): need(f'grid/{k}_{r}_{i}.png')
            if M.get('spag'): need(M['spag']['file'])
except Exception as e:
    err.append('data.json illeggibile: %s' % e)
if err:
    print('CONTROLLO FALLITO:'); [print(' -', e) for e in err]; sys.exit(1)
print('Controllo superato.')
