"""One-off: why METAR gives nothing."""
import sys, os, runpy, traceback
sys.argv = ['obs.py', '/tmp/x']
src = open('tools/obs.py').read().split("for f in (metar, arpae")[0]
g = {'__name__': 'x'}; exec(compile(src, 'obs', 'exec'), g)
try: g['metar']()
except Exception: traceback.print_exc()
print('LOG', g['LOG'], 'S', len(g['S']), g['S'][:3])
