import sys,os,io,json,gzip,csv,re,math,time,datetime as dt,urllib.request,urllib.parse,unicodedata,numpy as np
sys.path.insert(0,'tools'); sys.stderr=sys.stdout; from PIL import Image
OUT='/tmp/o'; os.makedirs(OUT,exist_ok=True); UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
def get(u,data=None,h={}):
    for k in range(3):
        try: return urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h},data=data),timeout=170).read()
        except Exception as e: err=repr(e)[:150]; time.sleep(6)
    print('ERR',u[:90],err); return None
import subprocess; r_=subprocess.run([sys.executable,'-u','tools/city_official.py',OUT],capture_output=True,text=True); print(r_.stdout[-9000:],r_.stderr[-1500:]); import shutil
for f in ('citta_eu','mondo','nordamerica','caraibi','giapponecorea','sudestasiatico','europa','comuni','quote'): shutil.copy(f'data/{f}.json',OUT)
# --- 2) clouds and rain of the map "Adesso" against the airports
import adx,adx_world as aw
raw=get('https://aviationweather.gov/data/cache/metars.cache.csv.gz'); t=gzip.decompress(raw).decode('utf8','ignore'); i=t.index('raw_text,'); rows=list(csv.reader(io.StringIO(t[i:]))); H=rows[0]; print('metar',len(rows),H[:12],H[20:34])
RB='https://raw.githubusercontent.com/massimilianovitulli/stagionale/'
idx=json.loads(get(RB+'adxw/index.json?x=%d'%time.time())); print('adxw',idx['w'],idx['h'],[f['n'] for f in idx['frames']])
F=[f for f in idx['frames'] if not f.get('fc')][-3:]; P=[]
im={}
for f in F:
    a=Image.open(io.BytesIO(get(RB+f'adxw/W{f["n"]}.webp'))).convert('L'); c=Image.open(io.BytesIO(get(RB+f'adxw/C{f["n"]}.webp'))).convert('RGB'); im[f['n']]=(f['t']/1000,adx.dec(np.array(a)),np.array(c))
print('forme',{k:(v[1].shape,v[2].shape) for k,v in im.items()})
ML=float(aw.merc(aw.LA)); I={h:k for k,h in enumerate(H)}; sk=[k for k,h in enumerate(H) if h=='sky_cover']; sb=[k for k,h in enumerate(H) if h.startswith('cloud_base')]
O=dict(CLR=0,SKC=0,NSC=0,NCD=0,CAVOK=.1,FEW=.19,SCT=.44,BKN=.75,OVC=1,OVX=1)
for r in rows[1:]:
    try: la,lo=float(r[I['latitude']]),float(r[I['longitude']]); T=dt.datetime.fromisoformat(r[I['observation_time']].replace('Z','+00:00')).timestamp()
    except Exception: continue
    if abs(la)>75: continue
    k=min(im,key=lambda n:abs(im[n][0]-T)); 
    if abs(im[k][0]-T)>1500: continue
    A,CC=im[k][1],im[k][2]; y=(ML-float(aw.merc(la)))/(2*ML); x=(lo+180)/360; wy,wx=min(int(y*A.shape[0]),A.shape[0]-1),min(int(x*A.shape[1]),A.shape[1]-1); q=A[max(0,wy-1):wy+2,max(0,wx-1):wx+2]; c=CC[min(int(y*CC.shape[0]),CC.shape[0]-1),min(int(x*CC.shape[1]),CC.shape[1]-1)]/255
    s=[(O[r[a]],float(r[b] or 0)) for a,b in zip(sk,sb) if r[a] in O]; auto='AUTO' in r[0]; wx_=r[I['wx_string']]; 
    P.append((la,lo,float(A[wy,wx]),float(q.max()),*map(float,c),max([z[0] for z in s],default=-1),min([z[1] for z in s if z[0]>=.4],default=0),int(auto),wx_,r[0][:90],T))
json.dump(P,open(OUT+'/met.json','w')); print('punti',len(P))
