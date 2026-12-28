"""The spaghetti of the day before, kept beside the new ones for the comparison in the chart: data/mv_prev.json and grid/mv_prev_t8h.png.
Run after pipeline/build.py and before the commit: the version of the last commit is the one of yesterday. If it is of the same day (second run) what is there stays. Argument: another commit"""
import json, subprocess, sys
sha = sys.argv[1] if len(sys.argv) > 1 else 'HEAD'; show = lambda f: subprocess.run(['git', 'show', f'{sha}:{f}'], capture_output=True, check=True).stdout
now = json.load(open('data/mv.json')); old = json.loads(show('data/mv.json')); S = old.get('spag') or {}
if old['updated'] < now['updated'] and S.get('h12'):
    open('grid/mv_prev_t8h.png', 'wb').write(show(S['h12']['t8'])); json.dump({'updated': old['updated'], 'd0': old['d0'], 'days': S['h12']['days'], 'n': S['n'], 'main': S['main'], 'pts': S['pts'], 'scale': S['t8']['scale'], 'off': S['t8']['off']}, open('data/mv_prev.json', 'w'), separators=(',', ':')); print('spaghetti del giorno prima:', old['updated'])
else: print('spaghetti del giorno prima: nessun cambio', old['updated'], now['updated'])
