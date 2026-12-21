import subprocess, re
def cu(u): 
    r=subprocess.run(['curl','-4','-s','-L','-m','120','-A','Foreclime/1.0','-D','/tmp/h',u],capture_output=True); return r.stdout, open('/tmp/h').read()
G='https://geo.weather.gc.ca/geomet?'
b,h=cu(G+'service=WCS&version=2.0.1&request=DescribeCoverage&coverageid=RADAR_1KM_RRAI'); print('DESC', b[:1500])
b,h=cu(G+'service=WCS&version=2.0.1&request=GetCoverage&coverageid=RADAR_1KM_RRAI&format=image/tiff&subsettingcrs=EPSG:4326&outputcrs=EPSG:4326&subset=Lat(43,46)&subset=Long(-80,-75)&resolution=Lat(0.01)&resolution=Long(0.01)')
print('COV', len(b), re.findall(r'Content-Type: [^\r\n]*',h), b[:300] if len(b)<3000 else b[:8])
if b[:2] in (b'II',b'MM'):
    open('/tmp/r.tif','wb').write(b)
    import rasterio, numpy as np
    with rasterio.open('/tmp/r.tif') as s: a=s.read(1); print('TIF',a.shape,a.dtype,s.nodata,np.unique(a)[:20], np.nanmax(a), s.bounds, s.tags())
b,h=cu(G+'service=WMS&version=1.3.0&request=GetCapabilities&layer=RADAR_1KM_RRAI'); 
print('STY', re.findall(r'<Style>\s*<Name>([^<]*)</Name>',b.decode('utf8','ignore'))[:10])
