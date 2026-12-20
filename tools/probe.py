import urllib.request, re
for u in ('https://data.ecmwf.int/forecasts/20261219/12z/', 'https://data.ecmwf.int/forecasts/20261219/12z/aifs-ens/', 'https://data.ecmwf.int/forecasts/20261219/12z/aifs-ens/0p25/', 'https://data.ecmwf.int/forecasts/20261219/12z/aifs-ens/0p25/enfo/', 'https://data.ecmwf.int/forecasts/20261219/00z/aifs-ens/0p25/enfo/'):
    try: h = urllib.request.urlopen(u, timeout=30).read().decode(); L = re.findall(r'href="([^"]+)"', h); print(u, len(L), L[:12], L[-4:])
    except Exception as e: print(u, 'ERR', e)
