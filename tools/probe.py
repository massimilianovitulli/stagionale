"""One-off: Venice tide data sources."""
import urllib.request, json, urllib.parse
U = ['https://dati.venezia.it/sites/default/files/dataset/opendata/previsione.json',
     'https://dati.venezia.it/sites/default/files/dataset/opendata/livello.json',
     'https://www.comune.venezia.it/sites/default/files/publicCPSM2/stazioni/temporeale/Punta_Salute.html',
     'https://marine-api.open-meteo.com/v1/marine?latitude=45.42&longitude=12.43&hourly=sea_level_height_msl&forecast_days=3']
for u in U:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=60).read()
        print('OK', u, len(r)); print(r[:900].decode('utf8', 'replace'))
    except Exception as e: print('ERR', u, str(e)[:150])
