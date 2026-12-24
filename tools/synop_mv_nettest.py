"""Offline tests of the downloads and of the rain of tools/synop_mv.py, with three fake ECMWF mirrors on this machine.
Nothing goes out to the network. The "GRIB" messages are small made-up records (member, field, value) and the reader is replaced by one that
understands them, so that the true value of every field is known and the rain can be compared with the truth.
Run: python tools/synop_mv_nettest.py            (about two minutes)"""
import os, sys, json, time, struct, random, threading, http.server, socketserver, datetime as dt
import numpy as np
sys.argv = [sys.argv[0], '/tmp/mvnettest']
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synop_mv as mv

CYC = dt.datetime(2027, 1, 10, 0, tzinfo=dt.timezone.utc); NMEM = 50; MSG = 2000; BLOCK = 1 << 20      # one member every MB of the file: 50 separate requests per step, as with the real files
PARAMS = [('sfc', 'msl', ''), ('sfc', '2t', ''), ('sfc', 'tp', ''), ('pl', 't', '850'), ('pl', 'gh', '500'), ('sfc', '10u', ''), ('sfc', '10v', '')]
def tot_mm(n, f): return 0.1 * n * (f / 6) ** 1.3                                                      # total rain of member n from the start of the run to +f h, in mm: the truth
def value(n, p, f): return {'msl': 101000 + 10 * n + f, '2t': 280 + 0.01 * n, 'tp': tot_mm(n, f) / 1000, 't': 270 + 0.01 * n, 'gh': 5500 + n, '10u': 3 + 0.1 * n, '10v': -2 - 0.1 * n}[p]
def index_of(f, drop=()):
    L = []
    for n in range(1, NMEM + 1):
        for k, (lt, p, lev) in enumerate(PARAMS):
            if (n, p, f) in drop or (n, '*', f) in drop: continue
            L.append(dict(type='pf', number=str(n), levtype=lt, param=p, levelist=lev, _offset=n * BLOCK + k * MSG, _length=MSG))
    return L
def payload(n, p, f): return struct.pack('<4sii d', b'FAKE', n, [x[1] for x in PARAMS].index(p), value(n, p, f)).ljust(MSG, b'\0')
def fake_grib_fields(path):
    b = open(path, 'rb').read(); tag, n, k, v = struct.unpack('<4sii d', b[:20]); assert tag == b'FAKE'
    yield {}, (np.full((len(mv.LAT), len(mv.LON)), v, np.float32), np.full((2, 2), v, np.float32), np.full((2, 2), v, np.float32))
mv.grib_fields = fake_grib_fields

class Mirror:
    """one fake server: p503 = share of the requests answered 503; burst = (seconds busy, seconds free) in turn; retry_after = header on the 503; down = always 503"""
    def __init__(self, name): self.name = name; self.p503 = 0.0; self.burst = None; self.retry_after = None; self.down = False; self.drop = (); self.lat = 0.02; self.log = []; self.t0 = time.time(); self.live = 0; self.peak = 0; self.lock = threading.Lock()
    def reset(self, **k): self.p503 = 0.0; self.burst = None; self.retry_after = None; self.down = False; self.drop = (); self.log = []; self.t0 = time.time(); self.peak = 0; self.__dict__.update(k)
def serve(M):
    class H(http.server.BaseHTTPRequestHandler):
        protocol_version = 'HTTP/1.0'
        def log_message(self, *a): pass
        def do_GET(self):
            with M.lock: M.live += 1; M.peak = max(M.peak, M.live)
            try:
                time.sleep(M.lat); now = time.time() - M.t0; busy = M.down or random.random() < M.p503 or (M.burst and now % sum(M.burst) < M.burst[0])
                M.log.append((now, 503 if busy else 200))
                if busy:
                    self.send_response(503)
                    if M.retry_after: self.send_header('Retry-After', str(M.retry_after))
                    self.end_headers(); return
                f = int(self.path.rsplit('0000-', 1)[1].split('h-')[0]); L = index_of(f, M.drop)
                if self.path.endswith('.index'): body = '\n'.join(json.dumps(x) for x in L).encode()
                else:
                    a, b = (int(x) for x in self.headers['Range'].split('=')[1].split('-')); buf = bytearray(b - a + 1)
                    for x in L:
                        if x['_offset'] + MSG > a and x['_offset'] <= b:
                            pl = payload(int(x['number']), x['param'], f); s0 = max(a, x['_offset']); s1 = min(b + 1, x['_offset'] + MSG); buf[s0 - a:s1 - a] = pl[s0 - x['_offset']:s1 - x['_offset']]
                    body = bytes(buf)
                self.send_response(200); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
            finally:
                with M.lock: M.live -= 1
    class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; request_queue_size = 128
    srv = S(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); return f'http://127.0.0.1:{srv.server_address[1]}/m'

MIR = [Mirror('S3'), Mirror('ECMWF'), Mirror('GCS')]; BASES = [serve(m) for m in MIR]; mv.ENS_BASES = list(BASES)
fails = 0
def chk(c, m):
    global fails; print(('PASS ' if c else 'FAIL ') + m); fails += 0 if c else 1
def run(name, steps=(6, 12, 18, 24), **conf):
    """one scenario: the four steps of the 50-member ensemble through ens_step(). Returns the members of each step and the seconds"""
    for m in MIR: m.reset(**conf.get(m.name, {}))
    mv.MIRRORS.clear(); mv.LIMS.clear(); mv.NET.clear(); prev = {}; out = {}; t0 = time.time(); logs = []; old = mv.log; mv.log = lambda *a: logs.append(' '.join(str(x) for x in a))
    try:
        for f in steps:
            mv.STEP.clear(); out[f] = mv.ens_step(CYC, f, prev)
            out[f] = (out[f], dict(mv.STEP))
    finally: mv.log = old
    secs = time.time() - t0; bad = 0; exact = 0; nan = 0
    for f, (M, st) in out.items():
        for m in M:
            n = int(m['id'].split()[1]); v = float(m['pr'][0, 0])
            if m.get('nr'): nan += 1; bad += 0 if np.isnan(m['pr']).all() else 1
            else:
                true = (tot_mm(n, f) - (tot_mm(n, f - 6) if f > 6 else 0)) / 6; ok = abs(v - true) < 1e-4 * max(1, true); exact += ok; bad += not ok
    mem = {f: len(M) for f, (M, st) in out.items()}; part = sum(st.get('ENS parziali', 0) for M, st in out.values()); rec = sum(st.get('ENS campi recuperati', 0) for M, st in out.values()); lost = sum(st.get('ENS campi persi', 0) for M, st in out.values())
    b503 = {m.name: sum(1 for t, c in m.log if c == 503) for m in MIR}; req = {m.name: len(m.log) for m in MIR}; peak = {m.name: m.peak for m in MIR}
    print(f'   {name}: {secs:5.1f} s · members per step {list(mem.values())} of {NMEM} · partial {part} · fields recovered at the second pass {rec}, lost {lost} · rain exact {exact}, absent {nan}, WRONG {bad} · requests {req} · 503 {b503} · most at once {peak} · log lines {len(logs)}')
    return dict(out=out, secs=secs, mem=mem, bad=bad, exact=exact, nan=nan, lost=lost, part=part, b503=b503, req=req, peak=peak, logs=logs)

print('== 1. the rain of a member that loses a step (pure function)')
P = {}; r6 = mv.rain6(P, 'a', np.float32(3.0), 6); r12 = mv.rain6(P, 'a', np.float32(9.0), 12); r24 = mv.rain6(P, 'a', np.float32(30.0), 24); r30 = mv.rain6(P, 'a', np.float32(36.0), 30)
chk(abs(r6 - 0.5) < 1e-6 and abs(r12 - 1.0) < 1e-6 and r24 is None and abs(r30 - 1.0) < 1e-6, '+6: 3 mm / 6 h; +12: 6 mm / 6 h; +18 lost, so +24 has NO value (the old rule gave 21 mm / 6 = 3.5 mm/h instead of the truth, unknown); +30 exact again')
P = {}; chk(mv.rain6(P, 'b', np.float32(40.0), 18) is None, 'first value seen at +18 h: no value (the old rule gave the 40 mm since the start as if fallen in 6 hours: 6.7 mm/h)')
like = np.zeros((len(mv.LAT), len(mv.LON)), np.float32)
g = lambda desc, f, prev, ap=12.0: mv.gefs_one({'msl': like + 101300, 't850': like + 270, 'apcp': None if ap is None else like + ap, 'apcp_desc': desc}, 'gep01', f, prev)
a = g('6-12 hour acc fcst', 12, {}); b = g('0-12 hour acc fcst', 12, {}); pv = {}; g('0-6 hour acc fcst', 6, pv, 4.0); c = g('0-12 hour acc fcst', 12, pv); d = g('0-18 hour acc fcst', 18, {'gep01': (like + 4, 6)}); e = g('', 12, {}, None)
chk(abs(float(a['pr'][0, 0]) - 2.0) < 1e-6 and not a['nr'], 'GEFS, bucket "6-12 hour acc": 12 mm / 6 h = 2 mm/h')
chk(b['nr'] and np.isnan(b['pr']).all(), 'GEFS, total "0-12" with no step before: no value (before: None, drawn as zero rain)')
chk(abs(float(c['pr'][0, 0]) - (12.0 - 4.0) / 6) < 1e-6 and not c['nr'], 'GEFS, total "0-12" with the +6 h total: (12 - 4) / 6')
chk(d['nr'] and e['nr'] and np.isnan(e['pr']).all(), 'GEFS, total "0-18" with only the +6 h total, or no precipitation field at all: no value, never zero')

print('== 2. fake mirrors: time and members in each scenario (50 members, 4 steps, 20 ms per request)')
A = run('no errors                     ')
chk(A['bad'] == 0 and all(v == NMEM for v in A['mem'].values()) and A['nan'] == 0 and A['exact'] == 200, 'no errors: 50 members at every step, every rain value exact')
chk(max(A['peak'].values()) <= 6 and len(A['logs']) <= 6, 'never more than 6 requests at once towards one server; the log has %d lines for 4 steps (the three mirrors found, no line per field)' % len(A['logs']))
R = {}
for p in (0.1, 0.3, 0.6):
    R[p] = run('503 on %2d %% of the requests   ' % (p * 100), S3={'p503': p}, ECMWF={'p503': p}, GCS={'p503': p})
    chk(R[p]['bad'] == 0 and all(v == NMEM for v in R[p]['mem'].values()) and R[p]['lost'] == 0, '503 at %d %% on all three: still 50 members at every step, nothing lost, rain exact (%.1f s against %.1f without errors)' % (p * 100, R[p]['secs'], A['secs']))
B = run('bursts on S3 (3 s busy, 3 free)', S3={'burst': (3, 3)})
chk(B['bad'] == 0 and all(v == NMEM for v in B['mem'].values()) and B['req']['ECMWF'] + B['req']['GCS'] > 0, 'bursts of 503 on the first mirror: the requests go to the others, 50 members at every step')
D = run('two mirrors down              ', S3={'down': True}, ECMWF={'down': True})
chk(D['bad'] == 0 and all(v == NMEM for v in D['mem'].values()), 'two mirrors that answer only 503: everything comes from the third, 50 members at every step')
chk(D['req']['S3'] + D['req']['ECMWF'] < 0.5 * D['req']['GCS'], 'the two dead mirrors are asked much less than the live one (%d and %d requests against %d): no storm of retries' % (D['req']['S3'], D['req']['ECMWF'], D['req']['GCS']))
E = run('Retry-After 2 s on S3 (30 %)  ', S3={'p503': 0.3, 'retry_after': 2})
gaps = []; L = sorted(MIR[0].log)
for i, (t, c) in enumerate(L):
    if c == 503 and i + 1 < len(L):
        nxt = min((t2 for t2, c2 in L[i + 1:] if t2 > t + 0.05), default=None)       # the next request that started after this 503 (those already on their way do not count)
        if nxt is not None: gaps.append(nxt - t)
chk(E['bad'] == 0 and all(v == NMEM for v in E['mem'].values()) and gaps and min(gaps) >= 1.8, 'Retry-After: 2 is obeyed by all the threads: after a 503 the next request to that server starts at least %.1f s later (%d cases)' % (min(gaps) if gaps else 0, len(gaps)))
Z = run('all three down                ', steps=(6,), S3={'down': True}, ECMWF={'down': True}, GCS={'down': True}) if False else None

print('== 3. a member that loses the rain field at step 2, one that is absent at step 2, one that loses the 2 m temperature')
drop = ((7, 'tp', 12), (9, '*', 12), (11, '2t', 18), (13, 'gh', 18))
G = run('missing fields                ', S3={'drop': drop}, ECMWF={'drop': drop}, GCS={'drop': drop}); O = G['out']
get = lambda f, n: next((m for m in O[f][0] if m['id'] == f'ENS {n}'), None); pr = lambda f, n: float(get(f, n)['pr'][0, 0]); true = lambda f, n: (tot_mm(n, f) - tot_mm(n, f - 6)) / 6
chk(G['bad'] == 0, 'every rain value is exact or absent (never a wrong number): exact %d, absent %d' % (G['exact'], G['nan']))
chk(get(12, 7) is not None and get(12, 7)['nr'] and np.isnan(get(12, 7)['pr']).all(), 'member 7 at +12 h (no rain field): the member is kept for pressure and temperature, with NO rain value')
chk(get(18, 7)['nr'] and np.isnan(pr(18, 7)), 'member 7 at +18 h: its last total is of +6 h, so NO value (the old rule gave %.3f mm/h, the truth is %.3f)' % ((tot_mm(7, 18) - tot_mm(7, 6)) / 6, true(18, 7)))
chk(not get(24, 7)['nr'] and abs(pr(24, 7) - true(24, 7)) < 1e-4, 'member 7 at +24 h: exact again (%.3f mm/h)' % pr(24, 7))
chk(get(12, 9) is None and get(18, 9)['nr'] and abs(pr(24, 9) - true(24, 9)) < 1e-4, 'member 9: absent at +12 h, no rain value at +18 h, exact at +24 h')
m11 = get(18, 11); chk(m11 is not None and not m11['nr'] and abs(pr(18, 11) - true(18, 11)) < 1e-4 and np.isnan(m11['t2']).all() and np.isfinite(m11['msl']).all(), 'member 11 without the 2 m temperature at +18 h: kept, rain exact, t2 absent (before: the whole member was dropped)')
m13 = get(18, 13); chk(m13 is not None and np.isnan(m13['z500']).all() and not m13['nr'], 'member 13 without 500 hPa at +18 h: kept')
chk(len(O[12][0]) == 49 and len(O[18][0]) == 50 and G['part'] >= 3, 'members: 49 at +12 h, 50 at +18 h; partial members counted (%d)' % G['part'])

print('== 4. the consensus and the hazard bits with members that have no rain value')
rng = np.random.default_rng(3); LO, LA = np.meshgrid(mv.LON, mv.LAT)
def members(garbage):
    M = []
    for i in range(24):
        x0 = 9 + (i % 5 - 2) * 0.6; msl = (1016 - 25 * np.exp(-((LO - x0) ** 2 + (LA - 44) ** 2) / 40)).astype(np.float32); pr_ = np.clip(4 * np.exp(-((LO - x0 - 3) ** 2 + (LA - 44) ** 2) / 9), 0, None).astype(np.float32); nr = i % 4 == 0
        M.append(dict(sys='gefs' if i % 2 else 'ens', id=('GEFS gep%02d' % (i // 2 + 1)) if i % 2 else 'ENS %d' % (i // 2 + 1), msl=msl, t850=(LA * 0 - 2).astype(np.float32), t2=(LA * 0 + 1).astype(np.float32), z500=(LA * 0 + 550).astype(np.float32),
                      pt=np.ones(LO.shape, np.int8), nr=nr, pr=(np.full(LO.shape, garbage, np.float32) if nr else pr_)))
    return M
sl = mv.sl_of(mv.DOM['eu']); F1, S1 = mv.consensus(members(np.nan), sl, 24); F2, S2 = mv.consensus(members(50.0), sl, 24)
only = [m for m in members(np.nan) if not m['nr']]; top = max(float(m['pr'][sl].max()) for m in only)
chk(np.array_equal(F1[0]['prate'], F2[0]['prate']) and np.isfinite(F1[0]['prate']).all() and F1[0]['nrain'] < F1[0]['n'], 'consensus: the rain map is the same whatever is written in the rain of the members without a value (%d of %d members have one): they are left out, not counted as dry' % (F1[0]['nrain'], F1[0]['n']))
chk(abs(float(F1[0]['prate'].max()) - top) < 0.5 and float(F1[0]['prate'].max()) > 3, 'consensus: the peak of the rain (%.1f mm/h) is the one of the members that have a value (%.1f), not thinned by the others' % (float(F1[0]['prate'].max()), top))
allnr = members(np.nan); [m.update(nr=True, pr=np.full(LO.shape, np.nan, np.float32)) for m in allnr]; F3, _ = mv.consensus(allnr, sl, 24); chk(np.isnan(F3[0]['prate']).all() and F3[0]['nrain'] == 0, 'consensus: when no member has a rain value the family has no rain field at all (not a dry map by numbers)')
mv.OUT = '/tmp/mvnettest'; os.makedirs(mv.OUT, exist_ok=True); S = mv.mem_new(CYC); Mh = members(np.nan); [m.update(pr=m['pr'] * 0 + 3.0) for m in Mh if not m['nr']]; mv.mem_step(S, Mh, 24); miss = S['miss'].get('24', [])
want = sorted(k for k, v in enumerate(S['ids']) if any(m['id'] == v and m['nr'] for m in Mh) or not any(m['id'] == v for m in Mh))
chk(miss == want and len([m for m in Mh if m['nr']]) == 6, 'hazard bits: the 6 members without a rain value are listed as missing at that step (with the roster members that are not there), so the app counts only the others')
from PIL import Image
im = np.array(Image.open(os.path.join(mv.OUT, 'mem', '024_r.png'))); bits = mv.mem_unpack(im, len(S['ids'])); k_nr = S['ids'].index(next(m['id'] for m in Mh if m['nr'])); k_ok = S['ids'].index(next(m['id'] for m in Mh if not m['nr']))
chk(not bits[k_nr].any() and bits[k_ok].all(), 'hazard bits: 18 mm in 6 h is "heavy rain" for a member with a value, and no bit is set for a member without one')
mv.LOW.clear(); mv.NORAIN.clear(); mv.note_step(48, Mh); mv.note_step(54, Mh * 6); I = mv.index_notes({})
chk(I.get('low', {}).get('48') == {'n': 24, 'of': 131, 'sys': {'GEFS': 12, 'ENS': 12, 'AIFS': 0}} and '54' not in I.get('low', {}) and I.get('norain', {}).get('48') == 6, 'index.json: a step with 24 of 131 members is written under "low" with the members by system; a full step is not; "norain" counts the members without a rain value: ' + json.dumps(I))

print('== 5. the drawing pool')
import concurrent.futures as cf
calls = []; real = mv._job
def fake_job(kind, a, k):
    if 'hang' in a[-1]: time.sleep(30)
    if 'boom' in a[-1]: raise ValueError('boom')
    open(a[-1], 'w').write(kind)
mv._job = fake_job; mv.MAP_MAX = 3.0; os.environ['MV_DRAW_WORKERS'] = '3'; mv.JOBS.update(pool=None, pend=[], n=None)
import synop; synop.dem_eu = lambda: None; synop.dem_world = lambda: None
d = '/tmp/mvnettest/pool'; os.makedirs(d, exist_ok=True); [os.remove(os.path.join(d, x)) for x in os.listdir(d)]
logs = []; old = mv.log; mv.log = lambda *a: logs.append(' '.join(str(x) for x in a))
mv.draw({}, 'eu', 'title', os.path.join(d, 'a.png')); mv.draw_polar({}, 'title', os.path.join(d, 'p.png')); mv.draw({}, 'eu', 't', os.path.join(d, 'boom.png')); mv.jobs_wait()
chk(os.path.exists(os.path.join(d, 'a.png')) and os.path.exists(os.path.join(d, 'p.png')) and not any('interrotto' in l for l in logs) and any('mappa non disegnata boom.png' in l for l in logs) and mv.JOBS['pool'] is not None, 'draw() and draw_polar() both go to the pool (the IndexError is gone); a map that fails is logged by name and the pool lives on')
t0 = time.time(); mv.draw({}, 'eu', 't', os.path.join(d, 'b.png')); mv.draw({}, 'eu', 't', os.path.join(d, 'hang.png')); mv.draw({}, 'eu', 't', os.path.join(d, 'c.png')); mv.draw_polar({}, 't', os.path.join(d, 'q.png')); mv.jobs_wait(); el = time.time() - t0
chk(el < 12 and all(os.path.exists(os.path.join(d, x)) for x in ('b.png', 'c.png', 'q.png')) and not os.path.exists(os.path.join(d, 'hang.png')) and mv.JOBS['pool'] is None and any('mappa non disegnata hang.png' in l for l in logs), 'a drawing process stuck for 30 s: after %.0f s the pool is killed, the other maps are there, the stuck one is given up with its name in the log, and from then on maps are drawn one by one' % el)
mv.draw({}, 'eu', 't', os.path.join(d, 'after.png')); chk(os.path.exists(os.path.join(d, 'after.png')), 'after that, a new map is drawn at once in this process')
mv.log = old; mv._job = real
print('== 5b. the check of the mirrors at the start of a run')
os.environ['MV_MIRROR_WAIT'] = '2.5'
for m in MIR: m.reset()
MIR[0].reset(burst=(2, 1000)); mv.MIRRORS.clear(); mv.LIMS.clear(); mv.NET.clear(); old = mv.log; mv.log = lambda *a: None; t0 = time.time(); B = mv.mirrors('ifs', CYC, 6); mv.log = old
chk(len(B) == 3 and time.time() - t0 >= 2, 'a mirror that answers 503 for the first 2 seconds is asked once more after the pause and is kept: %d mirrors of 3 (before: dropped for the whole run)' % len(B))
for m in MIR: m.reset()
MIR[1].reset(down=True); mv.MIRRORS.clear(); mv.LIMS.clear(); mv.log = lambda *a: None; B = mv.mirrors('ifs', CYC, 6); mv.log = old; chk(len(B) == 2 and BASES[1] not in B, 'a mirror that stays down is left out after the second try: %d mirrors' % len(B))
print('== 6. the values of the official member for the map drawn by the phone')
import io
from PIL import Image
sl = mv.sl_of(mv.DOM['eu']); la, lo = mv.LAT[sl[0]], mv.LON[sl[1]]; ny, nx = len(la), len(lo); LO2, LA2 = np.meshgrid(lo, la)
F = dict(msl=1013.23 + 18 * np.sin(LO2 / 9) * np.cos(LA2 / 7), z500=552.04 + 20 * np.cos(LO2 / 15) + 0.3 * (LA2 - 45), t850=-0.04 + 12 * np.sin(LA2 / 8) - 0.1 * LO2, t2=8.3 + 10 * np.sin(LA2 / 5) * np.cos(LO2 / 6),
         pr=np.clip(30 * np.exp(-((LO2 - 10) ** 2 + (LA2 - 45) ** 2) / 20) - 0.05, 0, None), u10=9.7 * np.sin(LA2 / 6), v10=-7.2 * np.cos(LO2 / 8))
F['z500'][:20, :30] = np.nan; F['pr'][100:110, 200:210] = np.nan; F['pr'][50, 50] = 180.0
U, size = {}, {}
for g in mv.VAL_FILES:
    A = mv.val_pack(g, F)
    if A is None: continue
    b = io.BytesIO(); Image.fromarray(A, 'L').save(b, 'PNG', optimize=True); size[g] = len(b.getvalue()); U.update(mv.val_unpack(g, np.array(Image.open(io.BytesIO(b.getvalue())))))      # through the PNG, as the phone gets it
worst = {k: (float(np.nanmax(np.abs(U[k] - F[k][::-1]))) if np.array_equal(np.isnan(U[k]), np.isnan(F[k][::-1])) else 1e9) for k in ('msl', 'z500', 't850', 't2', 'u10', 'v10')}
lim = dict(msl=0.0501, z500=0.0501, t850=0.0501, t2=0.2501, u10=0.2501, v10=0.2501)
chk(sorted(size) == ['msl', 'pr', 't2', 't850', 'w', 'z500'] and all(U[k].shape == (ny, nx) for k in U) and all(worst[k] <= lim[k] for k in lim), 'one file per field, every field on the full 0.25° grid (%d x %d); read back through the PNG within half a step: pressure %.3f hPa, 500 hPa %.3f dam, 850 hPa %.3f °C, 2 m %.3f °C, wind %.3f m/s; unknown cells stay unknown' % (nx, ny, worst['msl'], worst['z500'], worst['t850'], worst['t2'], worst['u10']))
pr0 = F['pr'][::-1]; d = np.abs(U['pr'] - pr0); chk(np.nanmax(d[pr0 < 1]) < 0.07 and np.nanmax(d / np.maximum(pr0, 1)) < 0.07 and bool((U['pr'][pr0 == 0] == 0).all()), 'precipitation: within 0.07 mm under 1 mm, within 7 %% above (180 mm read back as %.0f), a dry cell stays exactly 0' % U['pr'][ny - 1 - 50, 50])
i0 = int(np.argmin(np.abs(la[::-1] - 45.0))); j0 = int(np.argmin(np.abs(lo - 10.0))); chk(abs(U['pr'][i0, j0] - 29.95) < 2 and abs(U['msl'][0, 0] - F['msl'][-1, 0]) < 0.06, 'north is the first row and west the first column')
G = dict(F); G.pop('v10'); chk(mv.val_pack('w', G) is None and mv.val_pack('g', F) is None, 'wind with one component missing, or no gust field: no file (nothing is made up)')
print('   sizes for these made-up smooth fields:', {k: '%d kB' % (v // 1000) for k, v in size.items()}, '· total', sum(size.values()) // 1000, 'kB (real fields are rougher: the run logs the real size)')
# the member's own fields from the fake ECMWF mirrors: only the messages asked; the gust is not in the index
for m in MIR: m.reset()
mv.MIRRORS.clear(); mv.LIMS.clear(); mv.OFF.clear(); n0 = sum(len(m.log) for m in MIR); W = mv.off_more(CYC, 'ENS 7', 12, lambda u, r=None: mv.get(u, r)); n1 = sum(len(m.log) for m in MIR) - n0
chk(set(W) == {'u10', 'v10', 'msl', 'z500'} and abs(float(W['u10'][0, 0]) - 3.7) < 1e-5 and abs(float(W['v10'][0, 0]) + 2.7) < 1e-5 and abs(float(W['msl'][0, 0]) - 1010.82) < 1e-3 and abs(float(W['z500'][0, 0]) - 550.7) < 1e-3 and n1 == 5, 'member 7 at +12 h: wind u = 3.7, v = -2.7, pressure 1010.82 hPa (two decimals, not half hPa), 500 hPa 550.7 dam, with 5 requests (the index and four messages); the gust is not in the index and is not invented')
mv.OFF.clear(); D = mv.off_fetch(CYC, 'ENS 7', 12, {}, lambda u, r=None: mv.get(u, r)); chk(D is not None and 'u10' in D and 'v10' in D and 't2' in D and 'gust' not in D and D['u10'].shape == (ny, nx) and abs(float(D['t2'][0, 0]) - (280.07 - 273.15)) < 1e-3 and D['acc'] == 3, 'a step beyond the main run comes with its wind and 2 m temperature on the Europe grid')
print(('\n%d FAILED' % fails) if fails else '\nALL OK'); sys.stdout.flush(); os._exit(1 if fails else 0)
