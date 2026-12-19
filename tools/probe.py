"""probe: tide signal (sea_level_height_msl) at a few surf spots"""
import json, urllib.request
S = [('Mundaka', 43.43, -2.70), ('Peniche', 39.34, -9.38), ('Hossegor', 43.67, -1.47), ('Capo Mannu', 40.04, 8.33), ('Varazze', 44.34, 8.58), ('Senigallia', 43.74, 13.27), ('Malibu', 34.02, -118.68), ('Pipeline', 21.68, -158.06), ('Montauk', 41.03, -71.92)]
u = 'https://marine-api.open-meteo.com/v1/marine?latitude=' + ','.join(str(x[1]) for x in S) + '&longitude=' + ','.join(str(x[2]) for x in S) + '&hourly=sea_level_height_msl&forecast_days=2&timezone=auto&cell_selection=sea'
J = json.loads(urllib.request.urlopen(u, timeout=60).read())
for x, j in zip(S, J):
    v = j['hourly']['sea_level_height_msl']; print(x[0], j.get('timezone'), j.get('utc_offset_seconds'), 'range', round(max(a for a in v if a is not None) - min(a for a in v if a is not None), 2), [None if a is None else round(a, 2) for a in v[:26]])
