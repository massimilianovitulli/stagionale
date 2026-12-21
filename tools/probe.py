import urllib.request, re, datetime as dt
B='https://met-office-land-observations-data.s3.eu-west-2.amazonaws.com/'
def ls(prefix='', sa='', delim='/'):
    t=urllib.request.urlopen(B+f'?list-type=2&prefix={prefix}&delimiter={delim}&start-after={sa}&max-keys=1000',timeout=60).read().decode()
    return re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:] if prefix=='' else re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:], re.findall(r'<Key>([^<]*)</Key>',t)
sa=(dt.datetime.utcnow()-dt.timedelta(hours=4)).strftime('%Y%m%d%H')
P,K=ls('',sa); print('PREFIXES',P,flush=True)
for p in P[-2:]:
    _,K=ls(p); print(p,'n files',len(K),flush=True)
t=urllib.request.urlopen(B+K[0],timeout=60).read().decode('utf-8','replace').splitlines()
h=t[0].split('|'); print('NCOL',len(h)); print([c for c in h if not c.endswith('_qc')]); print('ROWS',len(t)); print(t[1][:600]); print(t[-1][:600])
