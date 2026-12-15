import sys, json, os
os.chdir('/home/claude/work/g'); sys.path.insert(0, '/home/claude/work/g'); sys.path.insert(0, '/home/claude/work/hr')
import numpy as np
from g_common import curve, PB_T, T
from g_indices import IDX
import g_new as N
import g_more
from scipy.stats import norm
import hr_fields as F
r1 = lambda a, k=2: [round(float(v), k) for v in a]
D = {'updated': '2026-12-15', 'next': '2026-12-22', 'periods': N.PERS, 'pb': N.PB, 'edges': N.EDGE, 'pbDaily': r1(PB_T, 3),
     'scenarios': {'A': {'name': 'Mite atlantico', 'desc': 'Correnti occidentali, anticicloni da sud-ovest, inverno mite', 'col': '#d08a00'},
                   'B': {'name': 'Blocco e freddo', 'desc': 'Alta pressione al nord, aria fredda da nord-est verso l\'Italia', 'col': '#3b6fb6'},
                   'C': None}}
D['indices'] = []
for d in IDX:
    a, b = curve(d['A']), curve(d['B'])
    today = float(a[0]) if d['ab'] else float((a[0] + b[0]) / 2)
    D['indices'].append(dict(n=d['n'], u=d['u'], lim=d['lim'], ab=d['ab'], pos=d['pos'], neg=d['neg'], w=d['w'], today=round(today, 2), A=r1(a), B=r1(b)))
import importlib
src = open('g_strat.py').read().split('fig, axs')[0]
ns = {}; exec(src, ns)
D['strat'] = {k: r1(ns[k]) for k in ('TA', 'TB', 'UA', 'UB', 'UCL')}
D['nh'] = {'A': r1(g_more.A), 'B': r1(g_more.B)}
JET = json.load(open('/home/claude/work/hr/jet.json')); PC = [0, 8, 23, 39, 54, 68, 83, 90]
D['jet'] = {k: {s: r1(curve(list(zip(PC, [r[s][0]] + r[s] + [r[s][-1]])))) for s in 'AB'} for k, r in JET.items()}
from g_phases import CN_A, CN_B, CS_A, CS_B, PHASES
D['phases'] = {'CN': {'A': r1(curve(CN_A)), 'B': r1(curve(CN_B))}, 'CS': {'A': r1(curve(CS_A)), 'B': r1(curve(CS_B))},
               'list': [dict(d0=a, d1=b, n=n, t=t) for a, b, n, t in PHASES]}
cold = [8, 10, 14, 18, 24, 32, 38, 42, 44, 42, 38, 33, 28]
a = (curve(CN_A) + curve(CS_A)) / 2
warm = [round(100 * (1 - PB_T[d]) * float(np.clip(0.06 + 0.16 * a[d], 0, 0.8))) for d in N.WD]
D['weeks'] = N.WLAB; D['weekDays'] = N.WD; D['cold'] = cold; D['warm'] = warm
X = N.X
# cities
cities = {}
CP = {'Torino': (7.69, 45.07, 239), 'Milano': (9.19, 45.46, 120), 'Bolzano': (11.35, 46.5, 262), "Cortina d'Ampezzo": (12.14, 46.54, 1224),
      'Bologna': (11.34, 44.49, 54), 'Firenze': (11.25, 43.77, 50), 'Roma': (12.5, 41.9, 20), "L'Aquila": (13.4, 42.35, 714),
      'Campobasso': (14.66, 41.56, 701), 'Napoli': (14.27, 40.85, 17), 'Potenza': (15.8, 40.64, 819), 'Bari': (16.87, 41.12, 5), 'Palermo': (13.36, 38.12, 14)}
MM2 = dict(N.MM); MM2["Cortina d'Ampezzo"] = ([-2.5, -3.5, -2.5, 1], 4000)
DTR = {'Roma': 9, 'Bari': 7, 'Firenze': 9, "Cortina d'Ampezzo": 10}
for n, (x, y, e) in CP.items():
    c = X['city'][n]
    cs = [float(g_more.clim_snow(x, y, e, k)) for k in range(6)]
    o = dict(lon=x, lat=y, elev=e, tmax={s: r1([c[s][i]['tmax'] for i in range(6)]) for s in 'AB'},
             tmin={s: r1([c[s][i]['tmin'] for i in range(6)]) for s in 'AB'},
             snow={s: r1([c[s][i]['snow'] for i in range(6)], 1) for s in 'AB'}, snowClim=r1(cs, 1),
             prec={s: r1([c[s][i]['panom'] for i in range(6)], 0) for s in 'AB'})
    m = MM2[n][0]
    cl = N.clim_daily(m)
    fr = {}
    for key, half in (('tmin', -1), ('tmax', 1)):
        cc = cl + half * DTR.get(n, 8) / 2
        aa, bb, ww = N.city_anom(n, key)
        f = lambda z: float(norm.cdf((0 - (cc + z)) / 3.0).sum())
        fr[key] = dict(N=round(f(0 * aa)), A=round(f(aa)), B=round(f(bb)))
    o['frost'] = fr['tmin']; o['ice'] = fr['tmax']
    if n in N.MM:
        aa, bb, ww = N.city_anom(n, 'tmean')
        H = lambda z: np.cumsum(np.maximum(0, 20 - (cl + z)))
        o['hdd'] = dict(N=r1(H(0 * aa), 0), A=r1(H(aa), 0), B=r1(H(bb), 0), gg=N.MM[n][1])
    cities[n] = o
D['cities'] = cities
D['gasPrice'] = 1.79
# snow line
sl = {}
for n, r in X['mnt'].items():
    q = lambda s, i: max(0, (r[s][i]['tsl'] + r[s][i]['off'] + r[s][i]['tmean'] - 0.8) / 0.0055 - 500)
    sl[n] = dict(A=[round(q('A', i)) for i in range(6)], B=[round(q('B', i)) for i in range(6)],
                 N=[round(max(0, (r['A'][i]['tsl'] + r['A'][i]['off'] - 0.8) / 0.0055 - 500)) for i in range(6)])
D['snowline'] = sl
# risk calendar
R = X['reg']; fog_base = {'Nord-Ovest': 1.0, 'Nord-Est': 1.0, 'Centro tirrenico': 0.55, 'Centro adriatico': 0.35, 'Sud': 0.3, 'Sicilia': 0.1, 'Sardegna': 0.15}
sig = N.sig
def val(kind, n, i):
    v = 0
    for s, w in (('A', 1 - N.PB[i]), ('B', N.PB[i])):
        r = R[n][s][i]
        if kind == 'freddo': x = sig((-r['tmean'] - 1.0) / 0.5)
        elif kind == 'neve': x = np.clip(r['snow'] / 12, 0, 1) * sig((-r['tmean'] - 0.3) / 0.5)
        elif kind == 'pioggia': x = sig((r['p'] - 30) / 9)
        else: x = 0.8 * fog_base[n] * sig((r['z'] - 10) / 8)
        v += w * x
    return int(np.digitize(v, [0.15, 0.3, 0.5]))
D['risk'] = {k: {n: [val(k, n, N.per_of(d)) for d in N.WD] for n in R} for k in ('freddo', 'neve', 'pioggia', 'nebbia')}
S = X['sea']
def dirname(u, v):
    ang = (np.degrees(np.arctan2(-u, -v)) + 360) % 360
    return ['Tramontana', 'Grecale/Bora', 'Levante', 'Scirocco', 'Ostro', 'Libeccio', 'Ponente', 'Maestrale'][int(((ang + 22.5) % 360) // 45)]
D['wind'] = {}
for n in S:
    lv = []
    for d in N.WD:
        i = N.per_of(d); r = sum(w * np.clip((S[n][s][i]['sp'] - 2) / 6, 0, 1) for s, w in (('A', 1 - N.PB[i]), ('B', N.PB[i])))
        lv.append(0 if r < 0.25 else 1 if r < 0.45 else 2)
    D['wind'][n] = dict(lv=lv, dirA=dirname(S[n]['A'][3]['u'], S[n]['A'][3]['v']), dirB=dirname(S[n]['B'][3]['u'], S[n]['B'][3]['v']))
Z = {'Pianura Padana': 7.0, 'Valdarno fiorentino': 3.0, 'Frusinate (Valle del Sacco)': 4.5, 'Valle Umbra e Conca ternana': 4.0, 'Conca aquilana': 3.0, 'Piana di Benevento': 3.5}
SEAS = [1.0, 1.0, 0.95, 0.8, 0.65, 0.45]; D['fog'] = {}
for n, base in Z.items():
    c = X['city'][n]; o = {'A': [], 'B': [], 'N': []}
    for i in range(6):
        nd = 15 if i != 4 else 13
        for s in 'AB':
            o[s].append(round(min(nd, base * SEAS[i] * np.exp(c[s][i]['z'] / 35) * (0.75 if s == 'B' else 1.0) * (1 - 0.004 * max(c[s][i]['panom'], 0))), 1))
        o['N'].append(round(base * SEAS[i], 1))
    D['fog'][n] = o
# sources
src = open('g_meta.py').read()
nsm = {}
exec(src.split('fig, (ax, ax2)')[0].replace('from g_common import *', ''), nsm)
D['weights'] = {'periods': nsm['PER'], 'sources': [dict(n=a, col=b, w=c) for a, b, c in nsm['SRC']], 'rel': nsm['REL']}
rows_src = src[src.index('ROWS = ['):src.index("cm = plt.get_cmap('RdBu_r')")]
nr = {}; exec(rows_src, nr)
D['outlooks'] = [dict(n=a, area=b, v=c) for a, b, c in nr['ROWS']]
ST = json.load(open('/home/claude/work/hr/stats.json'))
SLEAD = [0.5, 0.8, 1.0, 1.15, 1.25, 1.3]
D['uncert'] = {n: [round(float(np.sqrt(N.PB[i] * (1 - N.PB[i]) * (rows[i]['tA'] - rows[i]['tB']) ** 2 + SLEAD[i] ** 2)), 2) for i in range(6)] for n, rows in ST['areas'].items()}
D['verif'] = {'forecast': [round(float(v), 2) for v in N.daily([np.mean([ST['areas'][a][i]['t'] for a in ST['areas']]) for i in range(6)])[N.WD]], 'observed': [None] * 13}
D['maps'] = {'kinds': {'t': 'T massima', 'n': 'T minima', 'p': 'Precipitazioni', 's': 'Neve', 'z': 'Pressione 850 hPa', 'j': 'Corrente a getto', 'u': 'Incertezza'}, 'regions': {'it': 'Italia', 'eu': 'Europa'}}
D['credits'] = ('ECMWF (corsa a 46 giorni, SEAS5, AIFS) · Copernicus C3S · Met Office · Météo-France · DWD · CMCC · NOAA (CPC, NMME) · ARPA Piemonte · Aeronautica Militare · '
                'polarvortex.earth · NASA Ozone Watch · WMO · ARERA · orografia NOAA ETOPO 2022 · cartografia Natural Earth')
json.dump(D, open('/home/claude/work/app/data/data.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print('ok', os.path.getsize('/home/claude/work/app/data/data.json'))
