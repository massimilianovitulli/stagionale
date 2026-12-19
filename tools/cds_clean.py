"""Deletes this account's CDS requests that are still queued or running (left behind by cancelled or timed-out runs).
CDS limits how many requests per dataset a user may have in the queue; stale ones block every new request."""
import os, json, urllib.request
URL = 'https://cds.climate.copernicus.eu/api/retrieve/v1/jobs'; H = {'PRIVATE-TOKEN': os.environ['CDSAPI_KEY']}
def call(u, m='GET'):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=H, method=m), timeout=60).read() or b'{}')
n = 0
for st in ('accepted', 'running'):
    try: jobs = call(f'{URL}?status={st}&limit=100').get('jobs', [])
    except Exception as e: print('elenco non disponibile', st, str(e)[:120]); continue
    for j in jobs:
        try: call(f"{URL}/{j['jobID']}", 'DELETE'); n += 1
        except Exception as e: print('non cancellata', j.get('jobID'), str(e)[:80])
print('richieste CDS in coda cancellate:', n, flush=True)
