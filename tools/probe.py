import urllib.request, json, ssl
H={'User-Agent':'Mozilla/5.0 Foreclime probe'}
def g(u, n=700):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40); b=r.read(); print('OK',r.status,u,len(b)); print(b[:n].decode('utf8','replace')); print('---')
    except Exception as e: print('ERR',u,e); print('---')
for u in ['https://cloud.arpa.puglia.it/Meteo','https://cloud.arpa.puglia.it/Meteo?id_station=1&year=2026','https://cloud.arpa.puglia.it/Meteo/Stazioni','https://cloud.arpa.puglia.it/Meteo?JSONRequest=%7bformat:%22JSON%22,year:2026,id_station:1%7d',
          'https://www.cfd.calabria.it/index.php/dati-stazioni/dati-tempo-reale','https://www.cfd.calabria.it/DatiVari/Pluvio/pluvio.json',
          'https://centrofunzionale.regione.basilicata.it/it/','https://centrofunzionale.regione.basilicata.it/it/sensoriTempoReale.php',
          'https://www.sias.regione.sicilia.it/','https://www.arpal.liguria.it/','https://www.sardegnaambiente.it/arpas/','https://www.regione.marche.it/Regione-Utile/Protezione-Civile/Progetti-e-Pubblicazioni/Rete-Meteo-Idro-Pluviometrica']:
    g(u)
