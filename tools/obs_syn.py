"""Keeps the temperatures of the live stations of Europe (obs.json, all the networks but the airports) nearest to 00, 06, 12, 18 UTC, three days of them, in obs_syn.json.gz on the branch 'live':
once a day tools/stazioni.py takes them to learn what the model usually gets wrong at each place.   python tools/obs_syn.py /tmp/live        python tools/obs_syn.py test"""
import sys, os, json, gzip, datetime as dt
def add(H, j, near=40):
    """H = {'s': {key: [lat, lon, m]}, 'h': {'YYYYMMDDHH': {key: [°C, minutes away]}}}"""
    t = dt.datetime.strptime(j['t'], '%Y-%m-%dT%H:%MZ'); n = 0
    for x in j['s']:
        name, la, lo, el, T, src, m = x[0], x[1], x[2], x[3], x[4], x[7], x[8]
        if src in 'm' or None in (la, lo, el, T, m) or not (30 < la < 72 and -25 < lo < 45) or not -60 < T < 55: continue
        o = t - dt.timedelta(minutes=m); h = (o + dt.timedelta(hours=3)).replace(minute=0); h = h.replace(hour=h.hour // 6 * 6); d = round(abs((o - h).total_seconds()) / 60)
        if d > near: continue
        k = f'{src}|{la:.3f}|{lo:.3f}'; H['s'][k] = [la, lo, el]; q = H['h'].setdefault(f'{h:%Y%m%d%H}', {})
        if k not in q or q[k][1] > d: q[k] = [T, d]; n += 1
    H['h'] = {h: H['h'][h] for h in sorted(H['h'])[-13:]}; u = {k for q in H['h'].values() for k in q}; H['s'] = {k: v for k, v in H['s'].items() if k in u}; return n
def test():
    H = {'s': {}, 'h': {}}; a = lambda t, m, T, s='n': {'t': t, 's': [['x', 45.1, 9.2, 100, T, None, None, s, m, None]]}
    add(H, a('2026-12-31T12:50Z', 20, 5.)); add(H, a('2026-12-31T12:50Z', 45, 6.)); add(H, a('2026-12-31T12:50Z', 15, 9.)); add(H, a('2026-12-31T15:00Z', 0, 1.)); add(H, a('2026-12-31T12:00Z', 0, 1., 'm')); add(H, a('2026-12-31T23:40Z', 0, 2.))
    ok = H['h'] == {'2026123112': {'n|45.100|9.200': [6., 5]}, '2027010100': {'n|45.100|9.200': [2., 20]}}; print('ok' if ok else H); return ok
if __name__ == '__main__':
    if sys.argv[1] == 'test': sys.exit(0 if test() else 1)
    f = sys.argv[1] + '/obs_syn.json.gz'; H = json.loads(gzip.open(f).read()) if os.path.exists(f) else {'s': {}, 'h': {}}; n = add(H, json.load(open(sys.argv[1] + '/obs.json')))
    if n: open(f, 'wb').write(gzip.compress(json.dumps(H, separators=(',', ':')).encode(), mtime=0))
    print('[obs_syn] nuove', n, 'stazioni', len(H['s']), {h: len(q) for h, q in H['h'].items()})
