"""One-off: METAR sources and Italian regional weather networks open data."""
import urllib.request, gzip, json
UA = {'User-Agent': 'SeasonWeatherz/1.0 (github.com/massimilianovitulli/stagionale)'}
def get(u, n=600):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
            b = r.read(); print('OK', r.status, len(b), u[:110]); return b
    except Exception as e: print('ERR', str(e)[:100], u[:110])
b = get('https://aviationweather.gov/data/cache/metars.cache.csv.gz')
if b is not None and len(b): print(gzip.decompress(b)[:300])
b = get('https://aviationweather.gov/api/data/metar?bbox=35,6,48,19&format=json&hours=2')
if b: j = json.loads(b); print(len(j), j[:1])
for u in [
 'https://www.arpa.piemonte.it/', 'https://utility.arpa.piemonte.it/meteoidro/', 'https://www.arpa.veneto.it/bollettini/meteo/h24/img07/Tmax.xml',
 'https://meteo.arpa.veneto.it/meteo/dati_meteo/xml/', 'https://www.sir.toscana.it/', 'https://www.cfr.toscana.it/monitoraggio/stazioni.php?type=termo',
 'https://dati.toscana.it/api/3/action/package_search?q=temperatura', 'https://dati.regione.liguria.it/', 'https://omirl.regione.liguria.it/Omirl/rest/stations/temperature',
 'https://www.meteo.fvg.it/', 'https://dati.veneto.it/api/3/action/package_search?q=meteo', 'https://dati.piemonte.it/api/3/action/package_search?q=temperatura',
 'https://www.dati.lazio.it/api/3/action/package_search?q=meteo', 'https://dati.regione.sardegna.it/api/3/action/package_search?q=meteo',
 'https://www.protezionecivile.marche.it/', 'https://app.protezionecivile.marche.it/sol/', 'https://allertameteo.regione.marche.it/',
 'https://www.arpacal.it/', 'https://centrofunzionale.regione.umbria.it/', 'https://www.meteoam.it/', 'https://api.meteonetwork.it/v3/', 
 'https://dati.retecivica.bz.it/services/meteo/v1/stations', 'https://dati-simc.arpae.it/opendata/osservati/meteo/realtime/realtime.jsonl',
 'https://www.arpa.vda.it/', 'https://presidi2.regione.vda.it/', 'https://www.arpal.liguria.it/', 'https://www.regione.abruzzo.it/', 'https://allarmeteo.regione.abruzzo.it/',
 'https://www.cfd.regione.campania.it/', 'https://centrofunzionale.regione.basilicata.it/', 'https://www.sias.regione.sicilia.it/', 'https://www.protezionecivilepuglia.it/',
 'https://api.weather.com/', 'https://www.wunderground.com/']:
    get(u)
