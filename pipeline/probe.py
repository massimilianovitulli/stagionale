"""Check which open data sources are reachable from GitHub Actions."""
import os, json, time, urllib.request, traceback
def get(url, n=400):
    t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'season-weatherz/1.0'}), timeout=60) as r:
            b = r.read(); return f'OK {r.status} {len(b)}B {time.time()-t:.1f}s :: ' + b[:n].decode('utf-8', 'replace').replace('\n', ' ')
    except Exception as e:
        return f'FAIL {type(e).__name__}: {e}'
tests = {
 'ecmwf_opendata_root': 'https://data.ecmwf.int/forecasts/',
 'om_seasonal': 'https://seasonal-api.open-meteo.com/v1/seasonal?latitude=45.46&longitude=9.19&daily=temperature_2m_max&forecast_days=120',
 'om_ensemble_ecmwf': 'https://ensemble-api.open-meteo.com/v1/ensemble?latitude=45.46&longitude=9.19&daily=temperature_2m_max&models=ecmwf_ifs025&forecast_days=15',
 'om_ec46': 'https://ensemble-api.open-meteo.com/v1/ensemble?latitude=45.46&longitude=9.19&daily=temperature_2m_mean&models=ecmwf_ec46&forecast_days=46',
 'om_airquality': 'https://air-quality-api.open-meteo.com/v1/air-quality?latitude=45.46&longitude=9.19&hourly=european_aqi,pm10,pm2_5&domains=cams_europe&forecast_days=4',
 'om_archive_era5': 'https://archive-api.open-meteo.com/v1/archive?latitude=45.46&longitude=9.19&start_date=2026-12-01&end_date=2026-12-10&daily=temperature_2m_max',
 'cpc_nao': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.nao.cdas.z500.19500101_current.csv',
 'cpc_ao_fcst': 'https://ftp.cpc.ncep.noaa.gov/cwlinks/norm.daily.ao.gefs.z1000.120days.csv',
 'cpc_oni': 'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt',
}
import re, urllib.error
def body(u):
    try: return urllib.request.urlopen(u, timeout=60).read().decode()[:600]
    except urllib.error.HTTPError as e: return 'HTTP %s %s' % (e.code, e.read().decode()[:600])
print('### ec46 error:', body(tests['om_ec46']))
for m in ['ecmwf_ifs025_ensemble', 'ecmwf_ec46', 'ecmwf_aifs025_ensemble', 'ecmwf_extended']:
    print('### ens model', m, body(f'https://ensemble-api.open-meteo.com/v1/ensemble?latitude=45.46&longitude=9.19&daily=temperature_2m_mean&models={m}&forecast_days=35')[:160])
print('### seasonal models', body('https://seasonal-api.open-meteo.com/v1/seasonal?latitude=45.46&longitude=9.19&weekly=temperature_2m_mean_anomaly&models=ecmwf_seas5')[:300])
print('### seasonal weekly', body('https://seasonal-api.open-meteo.com/v1/seasonal?latitude=45.46&longitude=9.19&weekly=temperature_2m_anomaly')[:300])
for d in ['https://data.ecmwf.int/forecasts/20261215/00z/ifs/0p25/', 'https://data.ecmwf.int/forecasts/20261215/00z/aifs-ens/0p25/', 'https://data.ecmwf.int/forecasts/20261215/00z/']:
    t = body(d); print('### dir', d, sorted(set(re.findall(r'href="[^"]*/([a-z0-9_-]+)/"', t)))[:30])
import sys; sys.exit(0)
for k, u in tests.items(): print(f'### {k}: {get(u)}\n')
# CDS seasonal (needs key + licence)
try:
    import cdsapi
    c = cdsapi.Client(url='https://cds.climate.copernicus.eu/api', key=os.environ.get('CDS_API_KEY', ''), quiet=True)
    t = time.time()
    c.retrieve('seasonal-postprocessed-single-levels', {
        'originating_centre': 'ecmwf', 'system': '51', 'variable': ['2m_temperature_anomaly'], 'product_type': ['ensemble_mean'],
        'year': ['2026'], 'month': ['12'], 'leadtime_month': ['2'], 'data_format': 'grib', 'area': [48, 6, 36, 19]}, '/tmp/cds_test.grib')
    print(f'### cds_seasonal: OK {os.path.getsize("/tmp/cds_test.grib")}B {time.time()-t:.0f}s')
except Exception as e:
    print('### cds_seasonal: FAIL', type(e).__name__, str(e)[:600])
try:
    from ecmwf.opendata import Client
    t = time.time(); r = Client(source='ecmwf').retrieve(type='em', param='2t', step=168, target='/tmp/em.grib2')
    print(f'### ecmwf_opendata_em: OK {os.path.getsize("/tmp/em.grib2")}B {time.time()-t:.0f}s date={r.datetime}')
except Exception as e:
    print('### ecmwf_opendata_em: FAIL', type(e).__name__, str(e)[:400])
