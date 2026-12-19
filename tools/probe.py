"""One-off: which archives of past forecasts are reachable (ECMWF open data on AWS, IFS 46-day reforecasts, GEFS 35 days, C3S)."""
import urllib.request, re, json
import time
def get(u, n=None):
    h = {'User-Agent': 'SeasonWeatherz/1.0'}
    if n: h['Range'] = f'bytes=0-{n}'
    for k in range(5):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=60).read().decode('utf8', 'replace')
        except Exception as e: err = e; time.sleep(5 * (k + 1))
    raise err
def ls(bucket, region, prefix, delim='/'):
    u = f'https://{bucket}.s3.{region}.amazonaws.com/?list-type=2&delimiter={delim}&prefix={prefix}'
    try: t = get(u)
    except Exception as e: return ['ERR ' + str(e)[:120]]
    return re.findall(r'<Prefix>([^<]+)</Prefix>', t)[1:] + re.findall(r'<Key>([^<]+)</Key>', t)
print('ultime date', ls('ecmwf-forecasts', 'eu-central-1', '2026121')[-3:])
x = ls('ecmwf-forecasts', 'eu-central-1', '20251215/00z/ifs/0p25/oper/', '')
print('oper files', len(x), x[:3])
ix = [k for k in x if k.endswith('120h-oper-fc.index')]
if ix:
    t = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/' + ix[0]); L = [json.loads(l) for l in t.splitlines() if l.strip()]
    print('params', sorted({(l.get('param'), l.get('levelist', '')) for l in L})[:80])
for p in ('', ):
    P = ls('planette-ifs-46-day', 'us-east-2', p); print('PLANETTE', P[:20])
    for q in P[:4]: print('  ', q, ls('planette-ifs-46-day', 'us-east-2', q)[:10])
G = ls('noaa-gefs-pds', 'us-east-1', 'gefs.20251215/00/atmos/pgrb2ap5/', '')
print('GEFS pgrb2ap5', len(G), [g for g in G if 'f840' in g or 'f384' in g][:4])
G = ls('noaa-gefs-pds', 'us-east-1', 'gefs.20231215/00/atmos/pgrb2ap5/', ''); print('GEFS 2023', len(G), G[:2])

ix = [k for k in ls('ecmwf-forecasts', 'eu-central-1', '20251215/00z/ifs/0p25/enfo/', '') if k.endswith('240h-enfo-ef.index')]
if ix:
    t = get('https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com/' + ix[0]); L = [json.loads(l) for l in t.splitlines() if l.strip()]
    print('enfo params', sorted({(l.get('param'), l.get('levelist', ''), l.get('type')) for l in L if l.get('number', '1') in ('1', None) or l.get('type') != 'pf'})[:60], 'membri', len({l.get('number') for l in L}))
print('ECMWF 2024 0p4', ls('ecmwf-forecasts', 'eu-central-1', '20240115/00z/0p4-beta/enfo/', '')[:4])
for y in ('2017', '2020', '2024', '2025'):
    print('C3S? mmsf', y, ls('ecmwf-forecasts', 'eu-central-1', y + '1201/00z/ifs/0p25/mmsf/', '')[:3])
