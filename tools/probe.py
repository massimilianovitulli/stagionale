import subprocess, re
def cu(u): return subprocess.run(['curl','-4','-s','-L','-m','300','-A','Foreclime/1.0',u],capture_output=True).stdout
B='https://dd.weather.gc.ca/today/model_hrdps/continental/2.5km/12/024/'
t=cu(B).decode(); L=re.findall(r'href="([^"?/][^"]*)"',t)
print('NOMI', sorted({re.sub(r'^.*WEonG_|^.*HRDPS_','',x).replace('_RLatLon0.0225_PT024H.grib2','') for x in L if 'Sfc' in x or 'AGL' in x}))
import eccodes
for v in ['APCP_Sfc','SNOWFALL_Sfc','WEASN_Sfc','ASNOW_Sfc','SDEN_Sfc']:
    f=[x for x in L if f'_{v}_' in x and 'WEonG' not in x] or [x for x in L if f'_{v}_' in x]
    if not f: print('manca',v); continue
    raw=cu(B+f[0]); open('/tmp/g','wb').write(raw)
    with open('/tmp/g','rb') as fh:
        g=eccodes.codes_grib_new_from_file(fh)
        print('VAR',f[0],len(raw)//1024,'kB',{k:eccodes.codes_get(g,k) for k in ('gridType','Ni','Nj','shortName','units','stepRange','typeOfLevel')})
        la=eccodes.codes_get_array(g,'latitudes'); lo=eccodes.codes_get_array(g,'longitudes'); v_=eccodes.codes_get_values(g)
        print('  lat',la.min(),la.max(),'lon',lo.min(),lo.max(),'val',v_.min(),v_.max(),v_.mean())
