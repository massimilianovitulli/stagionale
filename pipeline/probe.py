import os, json, urllib.request, urllib.error
key = os.environ.get('CDS_API_KEY', '')
print('### key length', len(key), 'has_colon', ':' in key, 'spaces', key != key.strip())
def call(url, data=None):
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers={'PRIVATE-TOKEN': key.strip(), 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return 'OK %s %s' % (r.status, r.read()[:500].decode())
    except urllib.error.HTTPError as e: return 'HTTP %s %s' % (e.code, e.read()[:800].decode())
print('### profile', call('https://cds.climate.copernicus.eu/api/profiles/v1/account/licences'))
print('### submit', call('https://cds.climate.copernicus.eu/api/retrieve/v1/processes/seasonal-postprocessed-single-levels/execution',
      {'inputs': {'originating_centre': 'ecmwf', 'system': '51', 'variable': ['2m_temperature_anomaly'], 'product_type': ['ensemble_mean'],
                  'year': ['2026'], 'month': ['12'], 'leadtime_month': ['2'], 'data_format': 'grib', 'area': [48, 6, 36, 19]}}))
# 1797351667
