"""Monthly download of the Copernicus C3S multi-system seasonal forecasts (member anomalies of 2 m temperature and
precipitation, months 1–6) for the MV Model grid and the spaghetti points -> pipeline/static/c3s.npz + c3s.json.
Needs the secret CDS_API_KEY. Centres: UK Met Office, Météo-France, DWD, CMCC, NCEP, JMA, ECCC (ECMWF comes from Open-Meteo)."""
import os, sys, json, datetime as dt, urllib.request, urllib.error, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline'))
URL = 'https://cds.climate.copernicus.eu/api'; KEY = os.environ.get('CDSAPI_KEY', '')
DS = 'seasonal-postprocessed-single-levels'
CENTRES = {'ukmo': ['604', '603', '602', '601'], 'meteo_france': ['9', '8', '10'], 'dwd': ['22', '21', '23'], 'cmcc': ['4', '35', '36', '3'],
           'ncep': ['2'], 'jma': ['3', '4'], 'eccc': ['5', '4', '3', '6']}
VARS = ['2m_temperature_anomaly', 'total_precipitation_anomalous_rate_of_accumulation']
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'pipeline', 'static')
def log(*a): print('[c3s]', *a, flush=True)

def why(e):
    """the CDS error text of a failed job (the 400 on /results hides it)"""
    import re
    m_ = re.search(r'jobs/([0-9a-f-]{36})', str(e))
    if not m_: return ''
    out = []
    for suffix in ('/results', '?log=true&request=true'):
        try:
            rq = urllib.request.Request(f'{URL}/retrieve/v1/jobs/{m_.group(1)}{suffix}', headers={'PRIVATE-TOKEN': KEY})
            with urllib.request.urlopen(rq, timeout=60) as r: out.append(r.read().decode()[:600])
        except urllib.error.HTTPError as h: out.append(h.read().decode()[:600])
        except Exception as x: out.append(str(x)[:100])
    return ' | '.join(out)
def cleanup():
    """delete our own seasonal jobs still waiting in the CDS queue (left behind by cancelled runs): the queue per dataset is limited"""
    try:
        rq = urllib.request.Request(f'{URL}/retrieve/v1/jobs?limit=100', headers={'PRIVATE-TOKEN': KEY})
        jobs = json.loads(urllib.request.urlopen(rq, timeout=60).read()).get('jobs', [])
    except Exception as e: log('elenco richieste non letto:', str(e)[:120]); return
    n = 0
    for j in jobs:
        if j.get('status') in ('accepted', 'running') and str(j.get('processID', '')).startswith('seasonal-postprocessed'):
            try: urllib.request.urlopen(urllib.request.Request(f"{URL}/retrieve/v1/jobs/{j['jobID']}", headers={'PRIVATE-TOKEN': KEY}, method='DELETE'), timeout=60); n += 1
            except Exception as e: log('richiesta non cancellata', j.get('jobID'), str(e)[:80])
    log('richieste vecchie in coda cancellate:', n)
def get(c, ds, req, tgt, tag):
    """retrieve, waiting when the queue for the dataset is full"""
    import time
    for k in range(6):
        try: c.retrieve(ds, req, tgt); return True
        except Exception as e:
            w = why(e) or str(e)[:200]
            if 'Maximum number queued' in w: log(tag, 'coda piena, attendo'); time.sleep(120); continue
            log(tag, 'rifiutato:', w[:400]); return False
    return False
def systems(centre, y, m):
    """valid systems for this start date, from the CDS constraints service (falls back to a list of known systems)"""
    try:
        body = json.dumps({'inputs': {'originating_centre': centre, 'year': str(y), 'month': f'{m:02d}', 'product_type': 'monthly_mean', 'variable': VARS[0]}}).encode()
        rq = urllib.request.Request(f'{URL}/retrieve/v1/processes/{DS}/constraints', data=body, headers={'PRIVATE-TOKEN': KEY, 'Content-Type': 'application/json'})
        with urllib.request.urlopen(rq, timeout=60) as r: c = json.loads(r.read())
        s = sorted(c.get('system', []), key=lambda x: int(x) if str(x).isdigit() else 0, reverse=True)
        if s: log(centre, 'sistemi disponibili', s); return [str(x) for x in s]
    except Exception as e: log('vincoli non disponibili per', centre, str(e)[:120])
    return CENTRES[centre]

def main():
    import cdsapi
    import build                                   # MV grid points and spaghetti points
    import mv
    today = dt.date.today(); y, m = today.year, today.month
    if today.day < 13: y, m = (y, m - 1) if m > 1 else (y - 1, 12)       # forecasts are published on the 13th of the month
    init = f'{y}-{m:02d}-01'
    meta_p = os.path.join(OUT, 'c3s.json')
    old = json.load(open(meta_p)) if os.path.exists(meta_p) else {}
    if old.get('init') == init and len(old.get('centres', {})) >= len(CENTRES) and len(old.get('pl', {})) >= 1 + len(old.get('centres', {})) and '--force' not in sys.argv: log('già scaricato', init); return
    pts = [tuple(p) for p in mv.grid_points(build.DENSE)] + [tuple(p) for p in build.CLUS]
    c = cdsapi.Client(url=URL, key=KEY, quiet=True); cleanup()
    store, meta = {}, {'init': init, 'npts': len(pts), 'pts': [list(p) for p in pts], 'centres': {}}
    npz = os.path.join(OUT, 'c3s.npz')
    if old.get('init') == init and os.path.exists(npz):                 # resume: keep the centres already downloaded this month
        store = dict(np.load(npz)); meta['centres'] = old.get('centres', {}); meta['pl'] = old.get('pl', {}); log('ripresa: già presenti', list(meta['centres']))
    t0 = dt.datetime.now()
    def save():
        np.savez_compressed(npz, **store); json.dump(meta, open(meta_p, 'w')); log('salvati', len(meta['centres']), 'centri per', init)
    for centre in CENTRES:
        if centre in meta['centres']: continue
        if (dt.datetime.now() - t0).total_seconds() > 150 * 60: log('tempo esaurito: i centri mancanti al prossimo giro'); break
        for sysno in systems(centre, y, m):
            tgt = f'/tmp/c3s_{centre}.grib'
            base = {'originating_centre': centre, 'system': sysno, 'variable': VARS, 'product_type': ['monthly_mean'], 'year': [str(y)], 'month': [f'{m:02d}'],
                    'leadtime_month': ['1', '2', '3', '4', '5', '6'], 'data_format': 'grib', 'area': [72, -25, 33, 45]}
            variants = [base, {**base, 'leadtime_month': ['1', '2', '3', '4', '5']}, {k: v for k, v in base.items() if k != 'area'}, {**base, 'variable': VARS[:1]}]
            got = False
            for vi, req in enumerate(variants):
                if get(c, DS, req, tgt, f'{centre} sistema {sysno} tentativo {vi + 1}'): got = True; break
            if not got: continue
            log(centre, 'sistema', sysno, 'scaricato:', round(os.path.getsize(tgt) / 1e6, 1), 'MB')
            try:
                import cfgrib
                arrs = {}
                for d in cfgrib.open_datasets(tgt, backend_kwargs={'indexpath': ''}):
                    for v in d.data_vars:
                        u = str(d[v].attrs.get('units', ''))
                        arrs['p' if 'm s' in u else 't'] = d[v]
                T, P = arrs['t'], arrs['p']
                lat, lon = T.latitude.values, T.longitude.values; lon = np.where(lon > 180, lon - 360, lon)
                ii = [int(np.abs(lat - py).argmin()) for px, py in pts]; jj = [int(np.abs(lon - px).argmin()) for px, py in pts]
                def take(A):
                    lead = 'forecastMonth' if 'forecastMonth' in A.dims else 'step'              # cfgrib names the lead month 'step' for monthly means
                    if 'number' not in A.dims: A = A.expand_dims(number=[0])
                    slices = [A.isel(time=t) for t in range(A.sizes['time'])] if 'time' in A.dims else [A]   # lagged starts (UKMO): each start adds members
                    out = []
                    for S_ in slices:                                                          # one start date at a time: light on memory
                        a = S_.transpose('number', lead, 'latitude', 'longitude').values       # members x months x lat x lon
                        a = np.stack([a[:, :, i, j] for i, j in zip(ii, jj)], 0)                # pts x members x months
                        keep = ~np.isnan(a).all(axis=(0, 2)); out.append(a[:, keep])
                    return np.concatenate(out, 1)
                t = take(T).astype(np.float32); p = (take(P) * 86400 * 1000).astype(np.float32)     # K ; mm/day
                store[f'{centre}_t'] = t; store[f'{centre}_p'] = p
                meta['centres'][centre] = {'system': sysno, 'members': int(t.shape[1]), 'months': int(t.shape[2])}
                log(centre, 'sistema', sysno, t.shape[1], 'membri, Italia mese 1:', round(float(np.nanmean(t[:, :, 0])), 2), '°C'); save(); break
            except Exception as e: log(centre, 'file non leggibile:', str(e)[:200])
    # ---- temperature anomalies at 850 and 500 hPa (ensemble means), for the upper-air maps; ECMWF included here
    meta.setdefault('pl', {})
    for centre in ['ecmwf'] + list(meta['centres']):
        if centre in meta['pl'] or (dt.datetime.now() - t0).total_seconds() > 200 * 60: continue
        sysno = '51' if centre == 'ecmwf' else meta['centres'][centre]['system']; tgt = f'/tmp/c3s_pl_{centre}.grib'
        try:
            base = {'originating_centre': centre, 'system': sysno, 'variable': ['temperature_anomaly'], 'pressure_level': ['850', '500'],
                    'product_type': ['ensemble_mean'], 'year': [str(y)], 'month': [f'{m:02d}'], 'leadtime_month': ['1', '2', '3', '4', '5', '6'], 'data_format': 'grib', 'area': [72, -25, 33, 45]}
            got = None
            for vi, req in enumerate([base, {**base, 'product_type': ['monthly_mean']}, {k: v for k, v in base.items() if k != 'area'}]):
                if get(c, 'seasonal-postprocessed-pressure-levels', req, tgt, f'{centre} quota tentativo {vi + 1}'): got = req; break
            if not got: continue
            import cfgrib
            A = None
            for d in cfgrib.open_datasets(tgt, backend_kwargs={'indexpath': ''}):
                for v in d.data_vars: A = d[v]
            lat, lon = A.latitude.values, A.longitude.values; lon = np.where(lon > 180, lon - 360, lon)
            ii = [int(np.abs(lat - py).argmin()) for px, py in pts]; jj = [int(np.abs(lon - px).argmin()) for px, py in pts]
            lev = 'isobaricInhPa'; lead = 'forecastMonth' if 'forecastMonth' in A.dims else 'step'
            for dim in [d_ for d_ in A.dims if d_ not in (lev, lead, 'latitude', 'longitude')]: A = A.isel({dim: 0}) if A.sizes[dim] == 1 else A.mean(dim)
            A = A.sel({lev: [850, 500]}).transpose(lev, lead, 'latitude', 'longitude').values           # 2 x months x lat x lon
            store[f'pl_{centre}'] = np.stack([A[:, :, i, j] for i, j in zip(ii, jj)], 0).astype(np.float32)   # pts x 2 x months
            meta['pl'][centre] = sysno; log(centre, 'quota 850/500 hPa: Italia mese 1', round(float(np.nanmean(store[f'pl_{centre}'][:, 0, 0])), 2), '°C'); save()
        except Exception as e:
            det = ''
            try: det = e.response.text[:300]
            except Exception: pass
            log(centre, 'quota 850/500 hPa non disponibile:', str(e)[:200], det)
    if not store: log('nessun centro scaricato'); sys.exit(0)
    save()

if __name__ == '__main__': main()
