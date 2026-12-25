import re,sys; sys.path.insert(0,'tools'); from adx import get
b='https://opendata.dwd.de/weather/'
for p in ('','nwp/','maritime/wave_models/ewam/','maritime/wave_models/','nwp/v1/','nwp/v1/m/','nwp/v1/m/icon-eu/','nwp/v1/m/icon-eu/p/','nwp/v1/m/icon-eu/p/H_SNOW/r/','maritime/wave_models/ewam/grib/','nwp/v1/m/ewam/p/','nwp/v1/m/icon-eu/lt/'):
    r=(get(b+p,40) or b'').decode('utf8','replace'); L=re.findall(r'href="([^"?]+)"',r); print(p,len(L),L[:150])
