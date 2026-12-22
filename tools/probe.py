import urllib.request, re, datetime as dt
def g(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[-90:], e); return None
B = 'https://smn-ar-wrf.s3.us-west-2.amazonaws.com/'
d = dt.datetime.utcnow()
for back in range(0, 3):
    day = d - dt.timedelta(days=back)
    x = (g(B + f'?list-type=2&prefix=DATA/WRF/DET/{day:%Y/%m/%d}/&max-keys=60') or b'').decode()
    keys = re.findall(r'<Key>([^<]+)</Key>', x); print('DAY', day.date(), len(keys), keys[:8])
    if keys:
        k = [k for k in keys if k.endswith('.nc')][:1]
        if k:
            r = urllib.request.Request(B + k[0], headers={'Range': 'bytes=0-200000', 'User-Agent': 'Foreclime'})
            b = urllib.request.urlopen(r, timeout=60).read(); open('/tmp/a.nc', 'wb').write(b); print('HEAD', b[:8])
        break
x = (g(B + '?list-type=2&prefix=DATA/WRF/&delimiter=/') or b'').decode(); print('TOP', re.findall(r'<Prefix>([^<]+)</Prefix>', x)[:20])
