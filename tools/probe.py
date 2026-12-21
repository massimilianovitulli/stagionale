import urllib.request, re, datetime as dt
B='https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/'
def ls(prefix='', sa='', delim='/'):
    t=urllib.request.urlopen(B+f'?list-type=2&prefix={prefix}&delimiter={delim}&max-keys=1000&start-after={sa}',timeout=60).read().decode()
    return re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:], re.findall(r'<Key>([^<]*)</Key>',t), re.findall(r'<Size>([^<]*)</Size>',t)
d=(dt.datetime.utcnow()-dt.timedelta(days=2)).strftime('%Y%m%d')
P,_,_=ls('uk-deterministic-2km/', 'uk-deterministic-2km/'+d); print('RUNS',P,flush=True)
for q in P[::-1][:8]:
    _,K,S=ls(q); print(q,'files',len(K),flush=True)
    if len(K)>300: break
names=sorted(set(re.sub(r'.*-PT\d+H\d+M-','',k) for k in K)); print('PARAMS',names,flush=True)
steps=sorted(set(re.search(r'-PT(\d+H\d+M)-',k).group(1) for k in K)); print('STEPS',steps[:5],steps[-5:],len(steps),flush=True)
pk=[k for k in K if 'precipitation' in k or 'snow' in k or 'rain' in k][:6]; print(pk)
import subprocess
k=next(k for k in K if 'precipitation_accumulation' in k or 'rainfall_accumulation' in k)
open('/tmp/x.nc','wb').write(urllib.request.urlopen(B+k,timeout=120).read())
subprocess.run('pip -q install netCDF4 >/dev/null 2>&1; python3 -c "import netCDF4 as n;d=n.Dataset(\'/tmp/x.nc\');print(d);[print(v,d[v].dimensions,d[v].shape,getattr(d[v],\'units\',\'\'),getattr(d[v],\'grid_mapping_name\',\'\')) for v in d.variables];g=[v for v in d.variables if \'grid_mapping_name\' in d[v].ncattrs()];print({a:d[g[0]].getncattr(a) for a in d[g[0]].ncattrs()} if g else \'\');x=d[\'projection_x_coordinate\'][:];y=d[\'projection_y_coordinate\'][:];print(x[0],x[-1],y[0],y[-1])"', shell=True)
