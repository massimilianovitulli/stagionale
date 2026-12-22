import urllib.request, eccodes, collections
eccodes.codes_grib_multi_support_on()
u='http://database.rish.kyoto-u.ac.jp/arch/jmadata/data/gpv/original/2026/12/22/Z__C_RJTD_20261222000000_MSM_GPV_Rjp_Lsurf_FH00-15_grib2.bin'
open('/tmp/m.bin','wb').write(urllib.request.urlopen(u, timeout=600).read())
C=collections.Counter(); ex={}
with open('/tmp/m.bin','rb') as fh:
    while True:
        g=eccodes.codes_grib_new_from_file(fh)
        if g is None: break
        k=tuple(str(eccodes.codes_get(g,n)) for n in ('shortName','parameterName','parameterCategory','parameterNumber','typeOfLevel'))
        C[k]+=1; ex.setdefault(k, (eccodes.codes_get(g,'stepRange'), eccodes.codes_get(g,'productDefinitionTemplateNumber'), eccodes.codes_get(g,'Ni'), eccodes.codes_get(g,'Nj')))
        eccodes.codes_release(g)
for k,v in C.items(): print('MSG', k, v, ex[k])
