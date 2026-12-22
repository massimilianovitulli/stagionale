import urllib.request, re
def ls(u):
    try: y = urllib.request.urlopen(u, timeout=60).read().decode(); L = [h for h in re.findall(r'href="([^"]+)"', y) if h != '../']; print('LS', u.split('/p/')[-1], L[:14])
    except Exception as e: print('ERR', u.split('/p/')[-1], e)
ls('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/FI/lvt1/')
ls('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/FI/lvt1/100/lv1/')
ls('https://opendata.dwd.de/weather/nwp/v1/m/icon-eu/p/HSURF/')
