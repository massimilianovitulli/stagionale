"""probe: does the marine model have data at every surf spot? (coordinates parsed from index.html)"""
import re, json, urllib.request
s = open('index.html').read(); blk = s[s.index('const SURF = {'):s.index('const SURF_C')]
spots = re.findall(r"\['([^']+(?:\\'[^']*)?)', '[^']*', (-?[\d.]+), (-?[\d.]+), (\d+)\]", blk)
print(len(spots), 'spot')
for i in range(0, len(spots), 20):
    S = spots[i:i + 20]
    u = 'https://marine-api.open-meteo.com/v1/marine?latitude=' + ','.join(x[1] for x in S) + '&longitude=' + ','.join(x[2] for x in S) + '&hourly=swell_wave_height,swell_wave_period,sea_surface_temperature&forecast_days=1&cell_selection=sea'
    J = json.loads(urllib.request.urlopen(u, timeout=60).read()); J = J if isinstance(J, list) else [J]
    for x, j in zip(S, J):
        h = j['hourly']; print(f"{x[0]:32s} {j['latitude']:.2f},{j['longitude']:.2f}  swell {h['swell_wave_height'][12]}  T {h['swell_wave_period'][12]}  sst {h['sea_surface_temperature'][12]}")
