import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
import fetch as F
for q in ['anom[(last)][(0.0)][(-10.0):2:(10.0)][(50.0):2:(110.0)]', 'anom[(last)][(0.0)][(-9.875):2:(9.875)][(50.125):2:(109.875)]', 'anom[(last)][(0.0)][(30.0):2:(72.0)][(-25.0):2:(45.0)]']:
    try: r = F.get('https://coastwatch.pfeg.noaa.gov/erddap/griddap/ncdcOisst21NrtAgg_LonPM180.csv?' + q, tries=1).decode(); print('OK', q, r[:200].replace('\n', ' | '))
    except Exception as e: print('ERR', q, str(e)[:600])
