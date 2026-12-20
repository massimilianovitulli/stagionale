import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
import fetch as F
for u in ['https://psl.noaa.gov/mjo/mjoindex/romi.1x.txt', 'https://psl.noaa.gov/mjo/mjoindex/omi.1x.txt', 'http://www.bom.gov.au/climate/mjo/graphics/rmm.74toRealtime.txt',
          'https://www.cpc.ncep.noaa.gov/products/precip/CWlink/daily_mjo_index/proj_norm_order.ascii', 'https://www.ncei.noaa.gov/pub/data/cmb/ersst/v5/index/ersst.v5.pdo.dat',
          'https://psl.noaa.gov/data/correlation/pdo.data']:
    try: t = F.get(u, tries=2).decode(errors='replace'); L = [l for l in t.splitlines() if l.strip()]; print('OK', u, '|', L[-3:])
    except Exception as e: print('ERR', u, str(e)[:120])
