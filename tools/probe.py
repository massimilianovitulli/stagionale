"""Probe: a look at one answer, then the study in hand"""
import urllib.request as U
for s in ('LIRE', 'LIML', 'KOAX'):
    u = f'https://mesonet.agron.iastate.edu/cgi-bin/request/raob.py?station={s}&sts=2020-01-10T00:00Z&ets=2020-01-12T00:00Z'
    try: b = U.urlopen(U.Request(u, headers={'User-Agent': 'foreclime.com'}), timeout=60).read().decode(); print('ESITO', s, len(b), repr(b[:500]))
    except Exception as e: print('ESITO', s, repr(e), getattr(e, 'read', lambda: b'')()[:400])
