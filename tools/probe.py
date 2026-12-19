import subprocess, sys, json, os
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'eccodes'])
os.makedirs('/tmp/x', exist_ok=True)
subprocess.run([sys.executable, '-u', 'tools/cyclones.py', '/tmp/x', '--force'])
d = json.load(open('/tmp/x/cyclones.json'))
for s in d['storms']: print('GDACS', s['name'], s['wind'], s['lat'], s['lon'], 'past', s['past'][:3], 'fc', s['fc'][:3])
if d['ens']:
    for s in d['ens']['storms'][:8]: print('ENS', s['id'], s['name'], len(s['members']), s['members'][0][:4], s['members'][0][-1])
