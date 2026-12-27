# Graupel and snow at European airports: how warm is the air near the ground when each falls (wet-bulb temperature), from the METAR archive of Iowa State University
import urllib.request, csv, io, time, collections, numpy as np
print('PROBE-GRAUPEL')
ST='LIML LIMC LIMF LIME LIPX LIPZ LIPE LIPY LIRF LIRN LIBD LIBR LICC LICJ LIEE LIEO LIRQ LIRP LIMJ LIPQ LIBP LICA LGAV LGTS LGIR LDZA LDSP LDDU LJLJ LQSA LYBE LBSF LROP LHBP LOWW LOWS LOWI LSZH LSGG LFML LFMN LFLL LFBO LFPG LEBL LEMD LEBB EDDM EDDF EDDH EGLL EGPH EGPF EIDW EHAM EBBR EKCH ENBR ENGM ESGG LTBA LTFM LATI LWSK LYPG'.split()
G=[]; bad=[]
for s in ST:
    u=f'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station={s}&data=tmpc&data=dwpc&data=wxcodes&year1=2019&month1=10&day1=1&year2=2026&month2=5&day2=1&tz=Etc/UTC&format=onlycomma&latlon=no&missing=M&trace=T&direct=no&report_type=3&report_type=4'
    try: t=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'foreclime.com (weather app, study of graupel)'}),timeout=240).read().decode()
    except Exception as e: bad.append((s,repr(e)[:60])); time.sleep(5); continue
    n=0
    for r in csv.DictReader(io.StringIO(t)):
        w=r.get('wxcodes') or 'M'
        if w=='M' or r['tmpc']=='M' or r['dwpc']=='M': continue
        W=w.replace('+',' ').replace('-',' ').split(); J=' '.join(W)
        k='GS' if 'GS' in J else 'GR' if 'GR' in J else 'RASN' if ('RA' in J and 'SN' in J) else 'SHSN' if 'SHSN' in J else 'SN' if 'SN' in J else 'SHRA' if 'SHRA' in J or 'TSRA' in J else 'RA' if 'RA' in J else None
        if not k: continue
        T,D=float(r['tmpc']),float(r['dwpc'])
        rh=100*np.exp(17.625*D/(243.04+D)-17.625*T/(243.04+T)); rh=min(rh,100)
        tw=T*np.arctan(.151977*(rh+8.313659)**.5)+np.arctan(T+rh)-np.arctan(rh-1.676331)+.00391838*rh**1.5*np.arctan(.023101*rh)-4.686035
        G.append((k,T,tw,'TS' in J,int(r['valid'][5:7]),s)); n+=1
    print(s,n,end=' ',flush=True); time.sleep(1.5)
print('\nsenza',bad)
C=collections.Counter(g[0] for g in G); print(C)
for k in C:
    for q in (('tutti',lambda g:True),('inverno nov-mar',lambda g:g[4] in (11,12,1,2,3))):
        a=np.array([(g[1],g[2]) for g in G if g[0]==k and q[1](g)])
        if len(a)>30: print(k,q[0],len(a),'T',np.percentile(a[:,0],[10,25,50,75,90]).round(1),'Tw',np.percentile(a[:,1],[10,25,50,75,90]).round(1))
print('quota di ogni tipo per temperatura di bulbo umido, mesi freddi, solo rovesci (GS, GR, SHSN, SHRA, RASN)')
for b in range(-4,11):
    x=[g[0] for g in G if g[4] in (10,11,12,1,2,3,4) and b<=g[2]<b+1 and g[0] in ('GS','GR','SHSN','SHRA','RASN')]; c=collections.Counter(x)
    if x: print(b,len(x),{k:round(100*c[k]/len(x),1) for k in ('GS','GR','SHSN','RASN','SHRA')})
