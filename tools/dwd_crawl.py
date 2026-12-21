import urllib.request, re, sys
def ls(u):
    t=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Foreclime/1.0'}),timeout=60).read().decode('utf8','replace')
    return [h for h in re.findall(r'href="([^"]+)"',t) if h!='../']
for m in ('icon-eu','icon'):
    U=f'https://opendata.dwd.de/weather/nwp/v1/m/{m}/p/'
    try:
        L=ls(U); print(m, len(L), [x for x in L if x.startswith(('TOT','SNOW','CLAT','CLON','T_2M'))])
        R=ls(U+'TOT_PREC/r/'); print(' runs',R[-3:]); S=ls(U+'TOT_PREC/r/'+R[-1]+'s/'); print(' steps',len(S),S[:3],S[-3:])
        raw=urllib.request.urlopen(U+'TOT_PREC/r/'+R[-1]+'s/'+S[-1],timeout=120).read()
        open('/tmp/x.grib2','wb').write(raw)
        import eccodes
        with open('/tmp/x.grib2','rb') as fh:
            g=eccodes.codes_grib_new_from_file(fh)
            print(' grid',eccodes.codes_get(g,'gridType'),eccodes.codes_get(g,'numberOfDataPoints'), len(raw))
            if eccodes.codes_get(g,'gridType')=='regular_ll':
                print(' ',[eccodes.codes_get(g,k) for k in ('Ni','Nj','latitudeOfFirstGridPointInDegrees','latitudeOfLastGridPointInDegrees','longitudeOfFirstGridPointInDegrees','longitudeOfLastGridPointInDegrees')])
    except Exception as e: print(m,'errore',e)
