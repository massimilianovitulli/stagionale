import urllib.request
for q in ['anom[(last)][(0.0)][(-10.0):2:(10.0)][(50.0):2:(110.0)]', 'anom[(last)][(0.0)][(-9.875):2:(9.875)][(50.125):2:(109.875)]', 'anom[(last)][(0.0)][(30.0):2:(72.0)][(-25.0):2:(45.0)]']:
    u = 'https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21NrtAgg_LonPM180.csv?' + q
    try: r = urllib.request.urlopen(u, timeout=120).read().decode(); print('OK', q, r[:300].replace('\n', ' | '))
    except urllib.error.HTTPError as e: print('ERR', q, e.code, e.read()[:400])
