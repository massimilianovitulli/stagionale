import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "eccodes", "numpy"])
import urllib.request, json
for kind, path in (('aifs', 'aifs-ens/0p25/enfo/20261219120000-{f}h-enfo-pf'), ('ifs', 'ifs/0p25/enfo/20261219120000-{f}h-enfo-ef')):
    for f in (12, 96):
        u = f'https://data.ecmwf.int/forecasts/20261219/12z/{path.format(f=f)}.index'
        L = [json.loads(l) for l in urllib.request.urlopen(u, timeout=30).read().decode().strip().split('\n')]
        x = [l for l in L if l.get('param') == 'tp' and l.get('type') == 'pf'][:1]; print(kind, f, x)
        g = urllib.request.urlopen(urllib.request.Request(u.replace('.index', '.grib2'), headers={'Range': f"bytes={x[0]['_offset']}-{x[0]['_offset'] + x[0]['_length'] - 1}"}), timeout=60).read(); open('/tmp/t.grb', 'wb').write(g)
        import eccodes, numpy as np
        with open('/tmp/t.grb', 'rb') as fh:
            m = eccodes.codes_grib_new_from_file(fh); v = eccodes.codes_get_values(m)
            print('  units', eccodes.codes_get(m, 'units'), 'stepRange', eccodes.codes_get(m, 'stepRange'), 'max', float(np.nanmax(v)), 'mean', float(np.nanmean(v)))
