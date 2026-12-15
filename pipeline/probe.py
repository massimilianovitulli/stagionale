import json, urllib.request, urllib.error, re
def body(u, n=1500):
    try: return urllib.request.urlopen(u, timeout=90).read().decode()[:n]
    except urllib.error.HTTPError as e: return 'HTTP %s %s' % (e.code, e.read().decode()[:400])
    except Exception as e: return 'ERR %s' % e
B = 'https://seasonal-api.open-meteo.com/v1/seasonal?latitude=45.46&longitude=9.19'
for v in ['temperature_2m_anomaly', 'temperature_2m_max_anomaly', 'temperature_2m_min_anomaly', 'precipitation_anomaly', 'pressure_msl_anomaly', 'snowfall_anomaly', 'geopotential_height_500hPa_anomaly', 'wind_speed_10m_anomaly', 'temperature_2m_mean_anomaly', 'precipitation_sum_anomaly', 'snowfall_sum_anomaly', 'temperature_2m_max_mean_anomaly']:
    t = body(B + '&weekly=' + v, 600); print('### weekly', v, t[:70].replace('\n',' ') if t.startswith('HTTP') else 'OK ' + str(len(t)))
t = body(B + '&weekly=temperature_2m_anomaly', 200000); d = json.loads(t)
print('### weekly keys', list(d['weekly'].keys())[:8], len(d['weekly'].keys()), d['weekly']['time'][:3], d['weekly']['time'][-1])
print('### weekly vals', d['weekly'].get('temperature_2m_anomaly')[:14])
t = body(B + '&monthly=temperature_2m_anomaly', 3000); print('### monthly', t[:400])
lat = ','.join(str(34 + 2 * (i // 35)) for i in range(700)); lon = ','.join(str(-24 + 2 * (i % 35)) for i in range(700))
t = body(f'https://seasonal-api.open-meteo.com/v1/seasonal?latitude={lat}&longitude={lon}&weekly=temperature_2m_anomaly', 300)
print('### multi700', t[:300])
r = body('https://data.ecmwf.int/forecasts/20261215/00z/ifs/0p25/', 3000); print('### ecdir', re.findall(r'href="([^"]+)"', r)[:40])
