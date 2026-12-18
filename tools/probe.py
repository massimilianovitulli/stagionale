"""One-off: run the app's OpenStreetMap trail functions (from index.html) with Node on real Overpass data."""
import re, subprocess, os
s = open(os.path.join(os.path.dirname(__file__), '..', 'index.html'), encoding='utf8').read()
grab = lambda start: s[s.index(start):s.index('\n}', s.index(start)) + 2] if start.startswith('async function') else None
kmto = re.search(r'const kmTo = .*', s).group(0)
f1 = s[s.index('async function osmTrails('):s.index('async function osmTrail(')]
f2 = s[s.index('async function osmTrail('):s.index('function rtGpxOut(')]
js = kmto + '\n' + f1 + '\n' + f2 + r"""
(async () => { for (const [n, la, lo] of [['Rifugio Auronzo', 46.6125, 12.2953], ['Courmayeur', 45.7915, 6.9727], ['Campo Imperatore', 42.4430, 13.5590]]) {
  const T = await osmTrails(la, lo); console.log(n, T.length, 'sentieri', T.slice(0, 5).map(t => t.n + (t.dif ? ' [' + t.dif + ']' : '')).join(' | '));
  for (const t of T.slice(0, 3)) { const r = await osmTrail(t.id); if (!r) { console.log('  vuoto', t.id); continue; }
    let km = 0, jumps = 0; for (let i = 1; i < r.pts.length; i++) { const d = kmTo(r.pts[i-1][0], r.pts[i-1][1], r.pts[i][0], r.pts[i][1]); km += d; if (d > 0.3) jumps++; }
    console.log('  ', r.name, r.pts.length, 'punti', km.toFixed(1), 'km', 'salti>300m:', jumps); } } })();
"""
open('/tmp/t.mjs', 'w').write(js); R = subprocess.run(['node', '/tmp/t.mjs'], capture_output=True, text=True, timeout=300); print('OUT', R.stdout[-3000:]); print('ERR', R.stderr[-1500:])
