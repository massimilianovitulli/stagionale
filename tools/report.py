"""Monthly PDF bulletin of Season Weatherz (Italian), built from the published data:
report/Season-Weatherz-YYYY-MM.pdf  +  report/latest.pdf  +  report/index.json
Pages: cover and summary · temperature and rain maps · indices · risks and snow · public verification register."""
import os, json, datetime as dt, numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap, BoundaryNorm
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'report'); os.makedirs(OUT, exist_ok=True)
D = json.load(open(os.path.join(ROOT, 'data', 'data.json'))); GM = json.load(open(os.path.join(ROOT, 'grid', 'meta.json')))
NAVY, MUTE, RED, BLUE = '#1b2f4e', '#677284', '#b2182b', '#2166ac'
MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre']
today = dt.date.fromisoformat(D['updated']); NP = len(D['periods'])
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#c9d0da', 'axes.labelcolor': '#1c2430', 'xtick.color': MUTE, 'ytick.color': MUTE})
fmt = lambda v, d=1: (f'+{v:.{d}f}' if v > 0 else f'{v:.{d}f}').replace('.', ',').replace('-', '−')

def page():
    f = plt.figure(figsize=(8.27, 11.69)); f.patch.set_facecolor('white'); return f
def header(f, title, sub=''):
    f.patches.append(plt.Rectangle((0, 0.94), 1, 0.06, transform=f.transFigure, color=NAVY, zorder=0))
    f.text(0.05, 0.968, 'Season Weatherz', color='white', fontsize=13, weight='bold', va='center')
    f.text(0.95, 0.968, f'Bollettino di {MESI[today.month - 1]} {today.year}', color='white', fontsize=9, ha='right', va='center')
    f.text(0.05, 0.905, title, fontsize=17, weight='bold', color='#1c2430');
    if sub: f.text(0.05, 0.885, sub, fontsize=9, color=MUTE)
def footer(f, n):
    f.text(0.05, 0.02, 'Proiezioni stagionali: tendenze probabilistiche, non previsioni del tempo. Fonti: ECMWF (EC46, SEAS5), Copernicus C3S/ERA5, NOAA, Open-Meteo (CC BY 4.0).', fontsize=6.5, color=MUTE)
    f.text(0.95, 0.02, str(n), fontsize=8, color=MUTE, ha='right')
def w_at(k):
    mid = round((D['edges'][k] + D['edges'][k + 1] - 1) / 2); a, b = D['pDaily']['A'][mid], D['pDaily']['B'][mid]; t = a + b or 1; return a / t, b / t
def field(key, k, r='it'):
    im = np.array(Image.open(os.path.join(ROOT, 'grid', f'{key}_{r}_{k}.png')).convert('RGB')).astype(float)
    lo, hi = GM['enc'][key][0], GM['enc'][key][1]; v = lo + im / 254 * (hi - lo); a, b = w_at(k); return a * v[..., 0] + b * v[..., 1]
def scale(key):
    S = GM['scales'][key]; return ListedColormap(S['col']), BoundaryNorm(S['lev'], len(S['col'])), S['lev']
def italy_map(ax, Z, key, title):
    st = np.array(Image.open(os.path.join(ROOT, 'grid', 'static_it.png')).convert('RGB'))[..., 0] > 127
    base = Image.open(os.path.join(ROOT, 'grid', 'base_it.jpg')); ax.imshow(base, extent=(0, 1, 0, 1), aspect='auto')
    cm, nm, _ = scale(key); Zm = np.ma.masked_where(~st, Z)
    ax.imshow(Zm, cmap=cm, norm=nm, extent=(0, 1, 0, 1), aspect='auto', alpha=0.9, interpolation='bilinear')
    lines = Image.open(os.path.join(ROOT, 'grid', 'lines_it.png')); ax.imshow(lines, extent=(0, 1, 0, 1), aspect='auto')
    ax.set_title(title, fontsize=9, loc='left'); ax.set_xticks([]); ax.set_yticks([])
def colorbar(f, key, rect, label):
    cm, nm, lev = scale(key); ax = f.add_axes(rect); cb = matplotlib.colorbar.ColorbarBase(ax, cmap=cm, norm=nm, orientation='horizontal', ticks=lev[::2]); ax.tick_params(labelsize=7); ax.set_title(label, fontsize=7.5, color=MUTE, loc='left')

pdf_path = os.path.join(OUT, f'Season-Weatherz-{today:%Y-%m}.pdf')
with PdfPages(pdf_path) as pdf:
    # ---- 1. cover and summary
    f = page(); header(f, 'La stagione in sintesi', f'Aggiornamento del {today.day} {MESI[today.month - 1]} {today.year} · Italia')
    ph = D['phases']; n = min(NP, 9)
    def mean_phase(area, k): a, b = w_at(k); return a * ph[area]['A'][D['edges'][k] + 3 if False else min(len(ph[area]['A']) - 1, round((D['edges'][k] + D['edges'][k + 1] - 1) / 2))] + b * ph[area]['B'][min(len(ph[area]['B']) - 1, round((D['edges'][k] + D['edges'][k + 1] - 1) / 2))]
    rows = []
    for k in range(n):
        cn, cs = mean_phase('CN', k), mean_phase('CS', k); a, b = w_at(k)
        word = lambda v: 'nella norma' if abs(v) < 0.6 else ('più mite' if v > 0 else 'più freddo') + (' (marcato)' if abs(v) > 2 else '')
        rows.append([D['periods'][k], f'{fmt(cn)} °C · {word(cn)}', f'{fmt(cs)} °C · {word(cs)}', f'{round(a * 100)}% / {round(b * 100)}%'])
    ax = f.add_axes([0.05, 0.50, 0.9, 0.36]); ax.axis('off')
    t = ax.table(cellText=rows, colLabels=['Periodo', 'Centro-Nord (T max)', 'Centro-Sud (T max)', 'Scenari A / B'], loc='upper left', cellLoc='left', colLoc='left')
    t.auto_set_font_size(False); t.set_fontsize(8.5); t.scale(1, 1.55)
    for (r_, c_), cell in t.get_celld().items():
        cell.set_edgecolor('#e3e7ee')
        if r_ == 0: cell.set_facecolor('#eef2f6'); cell.set_text_props(weight='bold')
    f.text(0.05, 0.47, 'Probabilità degli scenari nel tempo', fontsize=11, weight='bold')
    ax = f.add_axes([0.08, 0.27, 0.86, 0.18]); x = np.arange(D['ndays']); pa = np.array(D['pDaily']['A']); ax.fill_between(x, 0, pa, color='#d08a00', alpha=.85, label='A · più mite'); ax.fill_between(x, pa, 1, color='#3b6fb6', alpha=.85, label='B · più freddo')
    ax.set_ylim(0, 1); ax.set_xlim(0, len(x) - 1); ax.set_yticks([0, .5, 1]); ax.set_yticklabels(['0%', '50%', '100%'])
    ax.set_xticks([D['edges'][k] for k in range(0, NP, 2)]); ax.set_xticklabels([D['periods'][k].split('–')[0] for k in range(0, NP, 2)], fontsize=7); ax.legend(loc='upper right', fontsize=7, frameon=False)
    txt = ('Come leggere: i membri dei modelli stagionali sono divisi in due famiglie secondo la temperatura. A raccoglie quelli più miti, '
           'B quelli più freddi; la percentuale è la quota di membri di ciascuna famiglia. I valori sono scostamenti dalla media 1991–2020.')
    f.text(0.05, 0.2, txt, fontsize=8.5, color='#1c2430', wrap=True)
    footer(f, 1); pdf.savefig(f); plt.close(f)
    # ---- 2. maps
    f = page(); header(f, 'Temperature e piogge', 'Media pesata degli scenari · prime quattro settimane')
    for k in range(min(4, NP)):
        ax = f.add_axes([0.05 + (k % 2) * 0.46, 0.625 - (k // 2) * 0.235, 0.42, 0.215])
        italy_map(ax, (field('t', k) + field('n', k)) / 2, 't', f'Temperatura · {D["periods"][k]}')
    colorbar(f, 't', [0.15, 0.36, 0.7, 0.011], 'Scostamento della temperatura dalla media (°C)')
    for k in range(min(2, NP)):
        ax = f.add_axes([0.05 + k * 0.46, 0.1, 0.42, 0.215]); italy_map(ax, field('p', k), 'p', f'Pioggia · {D["periods"][k]}')
    colorbar(f, 'p', [0.15, 0.065, 0.7, 0.011], 'Scostamento della pioggia dalla media (%)')
    footer(f, 2); pdf.savefig(f); plt.close(f)
    # ---- 3. indices
    f = page(); header(f, 'Indici della circolazione', 'Valore di oggi e proiezione · area = forbice tra gli scenari')
    I = D['indices'][:8]
    for i, o in enumerate(I):
        ax = f.add_axes([0.07 + (i % 2) * 0.47, 0.70 - (i // 2) * 0.19, 0.39, 0.13]); A = np.array([np.nan if v is None else v for v in o['A']], float); B = np.array([np.nan if v is None else v for v in (o.get('B') or o['A'])], float)
        x = np.arange(len(A)); ax.fill_between(x, np.minimum(A, B), np.maximum(A, B), color='#9ec3e6' if np.nanmean(A + B) < 0 else '#f1b199', alpha=.8); ax.plot(x, (A + B) / 2, color='#1c2430', lw=1.4)
        ax.axhline(0, color='#444', lw=.8); ax.set_ylim(-o['lim'], o['lim']); ax.set_xlim(0, len(x) - 1); ax.grid(color='#eceff3', lw=.6); ax.set_xticks([D['edges'][k] for k in range(0, NP, 3)]); ax.set_xticklabels([D['periods'][k].split('–')[0] for k in range(0, NP, 3)], fontsize=6.5)
        ax.set_title(f"{o['n'].split(' –')[0]} · oggi {fmt(o['today'], 1)}", fontsize=8.5, loc='left'); ax.tick_params(labelsize=6.5)
    footer(f, 3); pdf.savefig(f); plt.close(f)
    # ---- 4. risks and snow line
    f = page(); header(f, 'Rischi per area e quota neve', 'Livello settimanale: 0 basso · 1 moderato · 2 elevato · 3 alto')
    cols = ['#e8f3e8', '#f6e08a', '#f0a04b', '#c9302c']; names = {'freddo': 'Freddo', 'neve': 'Neve', 'pioggia': 'Piogge', 'nebbia': 'Nebbia', 'smog': 'Ristagno'}
    y = 0.84
    for rk, nmr in names.items():
        R = D['risk'][rk]; regs = list(R); W = len(D['weeks'])
        ax = f.add_axes([0.22, y - 0.095, 0.73, 0.088]); M = np.array([R[r] for r in regs])
        ax.imshow(M, cmap=ListedColormap(cols), vmin=-.5, vmax=3.5, aspect='auto'); ax.set_yticks(range(len(regs))); ax.set_yticklabels(regs, fontsize=6.5); ax.set_xticks(range(W)); ax.set_xticklabels(D['weeks'], fontsize=6, rotation=0)
        f.text(0.05, y - 0.05, nmr, fontsize=10, weight='bold'); y -= 0.122
    ax = f.add_axes([0.1, 0.06, 0.85, 0.13]); SL = D['snowline']
    for m, v in SL.items(): ax.plot(range(len(v['A'])), [(w_at(k)[0] * v['A'][k] + w_at(k)[1] * v['B'][k]) for k in range(len(v['A']))], marker='o', ms=3, lw=1.3, label=m)
    ax.set_xticks(range(NP)); ax.set_xticklabels([p.split('–')[0] for p in D['periods']], fontsize=6.5); ax.set_ylabel('m'); ax.grid(color='#eceff3'); ax.legend(fontsize=6.5, frameon=False, ncol=4); ax.set_title('Quota neve durante le precipitazioni', fontsize=9, loc='left')
    footer(f, 4); pdf.savefig(f); plt.close(f)
    # ---- 5. verification register
    f = page(); header(f, 'Quanto ci abbiamo preso', 'Registro pubblico: ogni settimana prevista viene confrontata con le temperature osservate (ERA5)')
    V = D.get('verif') or {}; H, P = V.get('history', []), V.get('pending', [])
    rows = [[h['start'], fmt(h['fc']), fmt(h['obs']) if h.get('obs') is not None else '—', str(h.get('grade', '—'))] for h in H[-12:]] + [[p['start'], fmt(p['fc']), 'in attesa', '—'] for p in P[:6]]
    ax = f.add_axes([0.05, 0.35, 0.9, 0.5]); ax.axis('off')
    if rows:
        t = ax.table(cellText=rows, colLabels=['Settimana dal', 'Previsto (°C)', 'Osservato (°C)', 'Voto'], loc='upper left', cellLoc='left', colLoc='left'); t.auto_set_font_size(False); t.set_fontsize(8.5); t.scale(1, 1.5)
        for (r_, c_), cell in t.get_celld().items():
            cell.set_edgecolor('#e3e7ee')
            if r_ == 0: cell.set_facecolor('#eef2f6'); cell.set_text_props(weight='bold')
    avg = np.mean([h['grade'] for h in H]) if H else None
    f.text(0.05, 0.3, f'Voto medio: {avg:.1f}/10 su {len(H)} settimane'.replace('.', ',') if avg else 'Le prime verifiche arriveranno nelle prossime settimane.', fontsize=11, weight='bold')
    f.text(0.05, 0.26, 'Anomalia della temperatura massima in Italia. Voto 10 con errore sotto 0,5 °C, 8 fino a 1 °C, 6 fino a 1,5 °C, 4 fino a 2,5 °C, 2 oltre.', fontsize=8.5, color=MUTE)
    f.text(0.05, 0.2, 'App gratuita: massimilianovitulli.github.io/stagionale · Developed by Massimiliano Vitulli', fontsize=9, color=NAVY)
    footer(f, 5); pdf.savefig(f); plt.close(f)
    d = pdf.infodict(); d['Title'] = f'Season Weatherz – Bollettino di {MESI[today.month - 1]} {today.year}'; d['Author'] = 'Massimiliano Vitulli'
import shutil; shutil.copy(pdf_path, os.path.join(OUT, 'latest.pdf'))
idx_p = os.path.join(OUT, 'index.json'); idx = json.load(open(idx_p)) if os.path.exists(idx_p) else []
name = os.path.basename(pdf_path); idx = [i for i in idx if i['file'] != name] + [{'file': name, 'month': f'{MESI[today.month - 1]} {today.year}', 'date': today.isoformat()}]
json.dump(sorted(idx, key=lambda i: i['date'], reverse=True), open(idx_p, 'w'), ensure_ascii=False)
print('[report] scritto', pdf_path)
