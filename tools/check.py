"""Pre-publish check: stops if data or files are missing or out of range."""
import json, os, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); err = []
def need(p):
    if not os.path.exists(os.path.join(R, p)): err.append('manca ' + p)
for p in ['index.html', 'sw.js', 'manifest.webmanifest', 'data/data.json', 'data/config.json', 'data/comuni.json', 'grid/meta.json', 'icons/qr.png', 'icons/icon-192.png', 'icons/icon-512.png']: need(p)
for r in ('it', 'eu'):
    need(f'grid/static_{r}.png'); need(f'grid/base_{r}.jpg'); need(f'grid/lines_{r}.png')
    for k in 'tnpszj':
        for p in range(6): need(f'grid/{k}_{r}_{p}.png')
try:
    D = json.load(open(os.path.join(R, 'data/data.json')))
    if len(D['pb']) != 6 or not all(0 <= v <= 1 for v in D['pb']): err.append('probabilità scenari non valide')
    if len(D['pbDaily']) != 91: err.append('pbDaily deve avere 91 valori')
    for d in D['indices']:
        if len(d['A']) != 91 or len(d['B']) != 91: err.append('serie indice incompleta: ' + d['n'])
        if any(abs(v) > 3 * d['lim'] for v in d['A'] + d['B']): err.append('valori fuori scala: ' + d['n'])
    for n, c in D['cities'].items():
        if any(abs(v) > 15 for v in c['tmax']['A'] + c['tmax']['B']): err.append('T massima assurda: ' + n)
    if D['updated'] >= D['next']: err.append('date di aggiornamento incoerenti')
except Exception as e:
    err.append('data.json illeggibile: %s' % e)
if err:
    print('CONTROLLO FALLITO:'); [print(' -', e) for e in err]; sys.exit(1)
print('Controllo superato.')
