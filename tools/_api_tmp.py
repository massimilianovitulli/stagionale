import sys,os,io,json,re,time,random,zipfile,unicodedata,math,urllib.request,urllib.parse,subprocess,shutil
OUT='/tmp/o'; os.makedirs(OUT,exist_ok=True); sys.stderr=sys.stdout; UA={'User-Agent':'Foreclime/1.0 (+https://foreclime.com)'}
r_=subprocess.run([sys.executable,'-u','tools/city_official.py',OUT],capture_output=True,text=True); print(r_.stdout[-5000:],r_.stderr[-800:])
for f in ('citta_eu','mondo','nordamerica','caraibi','giapponecorea','sudestasiatico','europa','comuni','quote'): shutil.copy(f'data/{f}.json',OUT)
def get(u,data=None,t=120):
    try: return urllib.request.urlopen(urllib.request.Request(u,headers=UA,data=data),timeout=t).read()
    except Exception as e: print('ERR',u[:110],repr(e)[:140]); return None
IT={c[0]:c[4] for c in json.load(open('data/comuni.json'))}; print({k:IT.get(k) for k in ('Milano','Roma','Matera','Perugia','Quarto','Genova','Napoli','Marino','Torino','Aosta','Bolzano','Potenza','Enna','Siena','Urbino','Livigno','Altamura','Bari','Trieste','Frosinone','Cortina d\'Ampezzo','Corsico')}); EU={c[0]:c[4] for c in json.load(open('data/citta_eu.json'))[::-1]}; print({k:EU.get(k) for k in ('Lisbona','Madrid','Atene','Parigi','Londra','Mosca','Zurigo','Oslo','Tromsø','Barcellona','Istanbul','Monaco di Baviera')})
