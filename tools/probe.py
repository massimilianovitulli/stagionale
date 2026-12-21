import urllib.request, urllib.parse, re, datetime as dt, subprocess
B='https://s3.r1.cloud.eumetsat.int/openradar-24h/'
d=dt.datetime.utcnow()
pre=f'{d:%Y/%m/%d}/OPERA/COMP/'
t=urllib.request.urlopen(B+f'?list-type=2&prefix={pre}&max-keys=1000',timeout=60).read().decode()
K=re.findall(r'<Key>([^<]*)</Key>',t); S=re.findall(r'<Size>([^<]*)</Size>',t)
print('N',len(K), 'trunc', 'IsTruncated>true' in t); print(K[:4]); 
rk=[k for k in K if k.endswith('@RATE.h5')]; dk=[k for k in K if k.endswith('@DBZH.h5')]
print('RATE',len(rk), rk[-3:], 'DBZH', len(dk), dk[-2:]); print('sizes', [s for k,s in zip(K,S) if k in rk[-1:]+dk[-1:]])
print('now', d)
k=rk[-1] if rk else K[-1]
open('/tmp/o.h5','wb').write(urllib.request.urlopen(B+urllib.parse.quote(k,safe='/@'),timeout=120).read())
subprocess.run('pip -q install h5py >/dev/null 2>&1; python3 -c "import h5py,numpy as np;f=h5py.File(\'/tmp/o.h5\');f.visit(print);print(dict(f[\'where\'].attrs));print(dict(f[\'dataset1/what\'].attrs) if \'dataset1/what\' in f else \'\');d=f[\'dataset1/data1/data\'][:];print(d.shape,d.dtype,np.unique(d)[:10],np.unique(d)[-5:]);print(dict(f[\'dataset1/data1/what\'].attrs) if \'dataset1/data1/what\' in f else \'\')"', shell=True)
