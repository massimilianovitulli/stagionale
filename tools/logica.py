"""Do the published maps agree with each other and with physics? Every rule is something that cannot happen: snow level above the freezing level, lines that follow the mountains, rain at -10 °C, gusts weaker than the wind ...
Born on 1 January 2027, when the snow level of MV Deep was found to copy the relief. Exit code 1 if a rule is broken on more than its limit.   python tools/logica.py [folder of the repository]"""
import sys, os, io, json, time, calendar, urllib.request as U, numpy as np
from PIL import Image
from scipy import ndimage
B = 'https://raw.githubusercontent.com/massimilianovitulli/stagionale/'; BAD = []; N = [0]; ROOT = sys.argv[1] if len(sys.argv) > 1 else '.'; Image.MAX_IMAGE_PIXELS = None
def g(p):
    for k in range(4):
        try: return U.urlopen(U.Request(B + p, headers={'User-Agent': 'foreclime.com'}), timeout=90).read()
        except Exception:
            if k == 3: raise
            time.sleep(8)
im = lambda p: np.asarray(Image.open(io.BytesIO(g(p))).convert('RGB')).astype(np.float32); ex = lambda a, top=150: np.where(a > 0, np.expm1((a - 1) / 253 * np.log1p(top)), 0)
def no(where, name, m, base=None, lim=.5):
    """m = where the impossible happens; lim = per cent allowed"""
    N[0] += 1; n = m.size if base is None else base.sum(); p = 100 * float((m if base is None else m & base).sum()) / max(1, int(n))
    if p > lim: BAD.append(f'{where}: {name} {p:.2f}% (limite {lim}%)'); print('NO ', BAD[-1], flush=True)
DEM = None
def ground(G, sh):
    global DEM
    x0, w, y0, h = G
    if x0 < -35 or x0 + w > 45 or y0 > 72 or y0 - h < 25: return None
    if DEM is None: DEM = Image.open(os.path.join(ROOT, 'grid', 'quote_eu.webp')).convert('L')
    return np.asarray(DEM.crop([int((x0 + 35) * 40), int((72 - y0) * 40), int((x0 + w + 35) * 40), int((72 - y0 + h) * 40)]).resize((sh[1], sh[0]), Image.BOX)).astype(np.float32) * 16
def grid(br, q, G, has, n, pre=''):
    H = ''.join(has[n]); L = {}; w_ = f'{br} {q} {n}'
    for l in 'tagrnlmkqfYizsxv':
        if l in H: L[l] = im(f'{br}/{pre}{l}{n}.webp')
    if 't' not in L: return
    R = lambda l: L[l][..., 0]; t = R('t') / 2 - 59.75; M = ndimage.minimum_filter(t > -59, 9) if pre != 'w' else np.ones(t.shape, bool); gr = ground(G, t.shape); c = lambda *a: all(x in L for x in a)
    if c('z', 's'): no(w_, 'quota neve sopra lo zero termico', (R('s') * 24 > R('z') * 24 + 150) & M)
    if c('z'): no(w_, 'oltre 6 °C al suolo con lo zero termico sotto 200 m', (t > 6) & (R('z') * 24 < 200) & M)
    if gr is not None:
        m = ndimage.binary_dilation(gr > 800, iterations=5) & M; hp = lambda a: a - ndimage.gaussian_filter(a, 8)
        for l, nm in (('z', 'zero termico'), ('s', 'quota neve')):
            if l in L and m.sum() > 5000: N[0] += 1; k = np.polyfit(hp(gr)[m], hp(R(l) * 24)[m], 1)[0]; (BAD.append(f'{w_}: {nm} segue il rilievo ({k:.2f})'), print('NO ', BAD[-1])) if abs(k) > .25 else 0
    if c('r'):
        r = ex(R('r')); sf, zf = L['r'][..., 1] / 252, L['r'][..., 2] / 252; wet = (r > .3) & M; no(w_, 'neve con piu di 5 °C', (sf > .5) & (t > 5.5), wet, 2); no(w_, 'pioggia sotto i -5 °C', (sf < .2) & (zf < .2) & (t < -5), wet, 1); no(w_, 'gelicidio con piu di 2 °C', (zf > .4) & (t > 2), wet, 1)
        if c('n'): nn = ex(R('n')); no(w_, 'neve fresca dove non cade niente', (nn > 1) & (r < .05) & M, lim=.1); no(w_, 'neve fresca con piu di 4 °C', (nn > 1) & (t > 4) & M, lim=.2)
        if c('Y'): no(w_, 'sole pieno con pioggia forte', ((R('Y') - 10) / 2.44 > 80) & (r > 2), wet, 1)
    if c('v'):
        V = R('v'); h = V.shape[0] // 2; ws = np.hypot(V[:h] - 128, V[h:] - 128) / 2 * 3.6
        if c('g') and ws.shape == t.shape: no(w_, 'raffica piu debole del vento', (R('g') < ws - 8) & M)
    if c('q', 'l', 'm', 'k'): no(w_, 'uno strato di nubi supera il totale', (np.maximum(np.maximum(R('l'), R('m')), R('k')) > R('q') + 64) & M)
    if c('Y', 'l'): no(w_, 'sole con nubi basse', ((R('Y') - 10) / 2.44 > 70) & (R('l') / 2.54 > 60) & M, lim=.1)
    if c('f', 'x'): no(w_, 'nebbia con aria secca', (R('f') / 2.54 > 60) & (R('x') / 2 < 78) & M, lim=.1)
    if c('i'): no(w_, 'percepita col vento sopra la temperatura', (R('i') / 2 - 79.75 > t + 1) & M, lim=.1)
    if c('a'): no(w_, 'anomalia oltre 25 gradi', (abs(R('a') - 127.5) / 4 > 25) & M, lim=.2)
pick = lambda T: [T[i] for i in sorted({min(3, len(T) - 1), len(T) // 2, len(T) - 1})]
J = json.loads(g('fc3/index.json'))
for q in 'eu':
    if J.get(q):
        for n in pick(sorted(J[q]['has'])): grid('fc3', q, J[q]['g'], J[q]['has'], n, q)
for b in 'icbhs':
    try: J = json.loads(g(f'hd_{b}/index.json'))
    except Exception as e: print('hd_' + b, 'assente'); continue
    for n in pick(sorted(J['has'])): grid('hd_' + b, '', J['g'], J['has'], n)
J = json.loads(g('fcw/index.json')); T = [n for n in sorted(J['has']) if 't' in J['has'][n] and 'g' in J['has'][n]]
for n in (T[4], T[len(T) // 2], T[-2]): grid('fcw', '', [-180.15, 360, 90.15, 180.3], J['has'], n, 'w')
# the archive: the last full year
Y = json.loads(g('storico/index.json')); y = max(k for k, v in Y['years'].items() if len(v) == 12) if isinstance(Y['years'], dict) else None
if y:
    for l, top in (('p', 10000), ('s', 3000)): A = ex(im(f'storico/w{l}{y}00.webp')[..., 0], top); S = sum(ex(im(f'storico/w{l}{y}{m:02d}.webp')[..., 0], top) for m in range(1, 13)); no('storico ' + y, f'la somma dei mesi non fa l\'anno ({l})', abs(S / np.maximum(A, 1) - 1) > .2, A > 20, 1)
    for m in range(1, 13):
        for l in 'gnd': x = (im(f'storico2/w{l}{y}{m:02d}.webp')[..., 0] - 1) / 8; no('storico2 ' + y, f'piu giorni del mese ({l}, {m})', x > calendar.monthrange(int(y), m)[1] + .4, lim=.02)
# the trends: shares that must make one, and the mild scenario never colder than the cold one
try:
    D, V = (json.load(open(os.path.join(ROOT, 'data', f))) for f in ('data.json', 'mv.json'))
    no('tendenze', 'le probabilita non fanno 100', np.array([abs(D['probs'][a][i] + D['probs'][b][i] - 1) > .02 for a, b in D['pairs'] for i in range(len(D['periods']))]), lim=0); no('tendenze', 'quota neve piu bassa nello scenario mite', np.array([a < b - 50 for s in D['snowline'].values() for a, b in zip(s['A'], s['B'])]), lim=0); no('tendenze', 'i pesi dei modelli non fanno 100', np.array([abs(sum(w[q][i] for w in V['weights'].values()) - 1) > .02 for q in 'tp' for i in range(len(V['periods']))]), lim=0)
except Exception as e: print('tendenze non lette', repr(e)[:120])
# the sea: gusts and steepness of the waves (a wave steeper than about 1 to 12 breaks)
try:
    J = json.loads(g('mare/index.json')); gl = lambda l, r, k: np.asarray(Image.open(io.BytesIO(g(f'mare/{l}_{r}_{k}.png')))).astype(np.float32); un = lambda a, hi: np.where(a > 0, (a - 1) / 253 * hi, np.nan)
    for r in 'we':
        for k in (0, 6, 11):
            H_, P_, W_, G_ = (un(gl(l, r, k), hi) for l, hi in (('wave', 15.18), ('wper', 25.3), ('wind', 253), ('gust', 253))); w_ = f'mare {r} {k}'
            no(w_, 'raffica piu debole del vento', G_ < W_ - 3, lim=.05); ok = np.isfinite(H_) & (H_ > 1) & np.isfinite(P_); no(w_, 'onda troppo ripida per il suo periodo', H_ / (1.56 * np.maximum(P_, .1) ** 2) > .095, ok, .1); no(w_, 'mare piatto al largo con vento forte', (H_ < .5) & (W_ > 60) & ndimage.binary_erosion(np.isfinite(H_), iterations=12), lim=.05)
except Exception as e: print('mare non letto', repr(e)[:120])
# the months ahead: the three cases make one, and so do the regimes
try:
    J = json.loads(g('stagione/index.json'))
    for m in J['m']:
        no(f'stagione {m["l"]}', 'i regimi non fanno 100', np.array([abs(sum(m['r']) - 1) > .02, abs(sum(m['f']) - 1) > .02]), lim=0)
        for q in 'tp': A = im(f'stagione/{q}_{m["l"]}.webp'); no(f'stagione {q} {m["l"]}', 'sopra e sotto il solito insieme oltre 100', A[..., 0] + A[..., 1] > 253, lim=0)
except Exception as e: print('stagione non letta', repr(e)[:120])
# Deep Dive: no phenomenon out of its months
try:
    F = json.loads(g('fcw/fen.json')); L = {q['k']: q for q in json.load(open(os.path.join(ROOT, 'data', 'fenomeni.json')))}
    no('deep dive', 'fenomeno previsto fuori dai suoi mesi', np.array([c in '123' and bool(L[k].get('mo')) and int(t[4:6]) not in L[k]['mo'] for k, v in F['s'].items() if k in L for t, c in zip(F['t'], ''.join(map(str, v)))]), lim=0)
except Exception as e: print('deep dive non letto', repr(e)[:120])
print(f'{N[0]} controlli, {len(BAD)} errori'); sys.exit(1 if BAD else 0)
