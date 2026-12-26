"""Ready-made walks and rides of the big cities (page "Meteo del percorso"): data/percorsi.json, made once from the points below with the public OSRM of FOSSGIS (OpenStreetMap data, ODbL), one request every 1.2 s.
[{c city, cc, m piedi|bici, n name, km, wp [[lat, lon]...], g: encoded line (precision 5)}]      python tools/percorsi_citta.py OUT.json"""
import json, sys, time, urllib.request
R = '''Milano|IT|piedi|Parco Sempione e Arco della Pace|45.4712,9.1787 45.4757,9.1810 45.4757,9.1727 45.4722,9.1740 45.4712,9.1787
Milano|IT|piedi|Naviglio Grande fino a San Cristoforo|45.4528,9.1772 45.4487,9.1652 45.4463,9.1535 45.4487,9.1652 45.4528,9.1772
Milano|IT|bici|Naviglio della Martesana|45.4955,9.2062 45.5130,9.2650 45.5290,9.3280 45.5310,9.4040
Roma|IT|piedi|Dal Colosseo a San Pietro|41.8908,12.4912 41.8960,12.4825 41.8986,12.4769 41.8992,12.4731 41.9018,12.4664 41.9022,12.4585
Roma|IT|piedi|Villa Borghese|41.9109,12.4763 41.9116,12.4797 41.9142,12.4915 41.9095,12.4882 41.9062,12.4834 41.9109,12.4763
Roma|IT|piedi|Appia Antica|41.8735,12.5018 41.8580,12.5150 41.8522,12.5208 41.8440,12.5310
Roma|IT|bici|Lungo il Tevere|41.9356,12.4668 41.9100,12.4740 41.8905,12.4735 41.8790,12.4720
Firenze|IT|piedi|Parco delle Cascine|43.7765,11.2380 43.7830,11.2190 43.7890,11.2010 43.7830,11.2190 43.7765,11.2380
Firenze|IT|piedi|Duomo e Piazzale Michelangelo|43.7731,11.2558 43.7680,11.2531 43.7629,11.2650 43.7594,11.2651 43.7648,11.2646 43.7686,11.2622 43.7731,11.2558
Torino|IT|piedi|Il Po e il Valentino|45.0710,7.6855 45.0648,7.6955 45.0543,7.6868 45.0492,7.6853 45.0543,7.6868 45.0710,7.6855
Bologna|IT|piedi|Portici di San Luca|44.4905,11.3295 44.4898,11.3085 44.4793,11.2985
Napoli|IT|piedi|Lungomare da Plebiscito a Mergellina|40.8359,14.2487 40.8300,14.2480 40.8325,14.2340 40.8279,14.2195
Genova|IT|piedi|Corso Italia e Boccadasse|44.3962,8.9470 44.3908,8.9718
Venezia|IT|piedi|Rialto, San Marco e Zattere|45.4410,12.3215 45.4380,12.3358 45.4342,12.3380 45.4315,12.3288 45.4295,12.3270 45.4410,12.3215
Verona|IT|piedi|Arena, Ponte Pietra e Castelvecchio|45.4390,10.9944 45.4419,10.9987 45.4476,10.9998 45.4397,10.9882 45.4390,10.9944
Padova|IT|piedi|Prato della Valle e le piazze|45.3985,11.8765 45.4014,11.8800 45.4073,11.8753 45.4115,11.8795 45.3985,11.8765
Trieste|IT|piedi|Da Barcola a Miramare|45.6810,13.7530 45.7022,13.7135
Ferrara|IT|bici|Giro delle mura|44.8475,11.6130 44.8480,11.6280 44.8335,11.6375 44.8270,11.6240 44.8330,11.6050 44.8475,11.6130
Rimini|IT|bici|Lungomare fino a Riccione|44.0740,12.5760 44.0400,12.6120 44.0070,12.6590
Pescara|IT|bici|Lungomare fino a Montesilvano|42.4660,14.2170 42.4950,14.1840 42.5180,14.1580
Bari|IT|piedi|Città vecchia e lungomare|41.1300,16.8680 41.1250,16.8740 41.1150,16.8900
Matera|IT|piedi|Giro dei Sassi|40.6672,16.6062 40.6688,16.6105 40.6667,16.6110 40.6640,16.6122 40.6637,16.6080 40.6672,16.6062
Palermo|IT|piedi|Centro storico e Foro Italico|38.1250,13.3565 38.1202,13.3573 38.1145,13.3561 38.1155,13.3620 38.1190,13.3740 38.1205,13.3685 38.1250,13.3565
Catania|IT|piedi|Dal Duomo a Villa Bellini|37.5026,15.0873 37.5100,15.0850 37.5117,15.0830 37.5026,15.0873
Cagliari|IT|piedi|Lungomare del Poetto|39.1965,9.1600 39.2080,9.1790 39.2160,9.1950
Paris|FR|piedi|Torre Eiffel, Louvre e Notre-Dame|48.8584,2.2945 48.8656,2.3212 48.8606,2.3376 48.8530,2.3499 48.8462,2.3372 48.8570,2.3130 48.8584,2.2945
Lyon|FR|piedi|Presqu'île e Vieux Lyon|45.7578,4.8320 45.7674,4.8340 45.7620,4.8270 45.7605,4.8260 45.7578,4.8320
London|GB|piedi|Hyde Park e Kensington|51.5075,-0.1520 51.5117,-0.1755 51.5055,-0.1860 51.5045,-0.1660 51.5075,-0.1520
London|GB|piedi|Da Westminster a Tower Bridge|51.5007,-0.1246 51.5076,-0.0994 51.5055,-0.0754
Barcelona|ES|piedi|Barceloneta e Bogatell|41.3780,2.1920 41.3870,2.2010 41.3945,2.2070 41.3870,2.2010 41.3780,2.1920
Madrid|ES|piedi|Parque del Retiro|40.4200,-3.6885 40.4170,-3.6830 40.4110,-3.6805 40.4088,-3.6870 40.4200,-3.6885
Lisboa|PT|bici|Lungo il Tago fino a Belém|38.7057,-9.1450 38.6990,-9.1780 38.6925,-9.2150
Berlin|DE|piedi|Tiergarten|52.5163,13.3777 52.5145,13.3501 52.5110,13.3450 52.5096,13.3750 52.5163,13.3777
München|DE|piedi|Englischer Garten|48.1445,11.5880 48.1525,11.5920 48.1600,11.5960 48.1525,11.5920 48.1445,11.5880
Hamburg|DE|piedi|Giro dell'Alster|53.5570,9.9950 53.5790,9.9990 53.5850,10.0110 53.5700,10.0170 53.5570,9.9950
Wien|AT|piedi|Il Ring e il centro|48.2030,16.3690 48.2108,16.3590 48.2085,16.3731 48.2045,16.3795 48.2030,16.3690
Zürich|CH|piedi|Lungolago|47.3667,8.5430 47.3540,8.5520 47.3667,8.5430
Amsterdam|NL|bici|Vondelpark e canali|52.3613,4.8830 52.3565,4.8600 52.3676,4.8840 52.3730,4.8930 52.3613,4.8830
Praha|CZ|piedi|Città vecchia, Ponte Carlo e Castello|50.0875,14.4213 50.0865,14.4114 50.0900,14.4005 50.0835,14.3950 50.0812,14.4140 50.0875,14.4213
Budapest|HU|piedi|Isola Margherita|47.5160,19.0440 47.5290,19.0510 47.5160,19.0440
København|DK|bici|Dal porto alla Sirenetta|55.6740,12.5790 55.6800,12.5890 55.6928,12.5990
Warszawa|PL|piedi|Città vecchia e Parco Łazienki|52.2497,21.0120 52.2297,21.0220 52.2150,21.0350
Athens|GR|piedi|Attorno all'Acropoli|37.9755,23.7345 37.9695,23.7300 37.9690,23.7230 37.9760,23.7230 37.9755,23.7345
New York|US|piedi|Giro di Central Park|40.7681,-73.9819 40.7760,-73.9660 40.7967,-73.9520 40.7990,-73.9590 40.7810,-73.9720 40.7681,-73.9819'''
def enc(P):
    o, a, b = [], 0, 0
    for la, lo in P:
        for v, p in ((round(la * 1e5), a), (round(lo * 1e5), b)):
            d = v - p; d = ~(d << 1) if d < 0 else d << 1
            while d >= 32: o.append(chr((32 | d & 31) + 63)); d >>= 5
            o.append(chr(d + 63))
        a, b = round(la * 1e5), round(lo * 1e5)
    return ''.join(o)
O = []
for l in R.split('\n'):
    c, cc, m, n, w = l.split('|'); W = [tuple(map(float, q.split(','))) for q in w.split()]
    u = f"https://routing.openstreetmap.de/routed-{'bike' if m == 'bici' else 'foot'}/route/v1/driving/" + ';'.join(f'{b:.5f},{a:.5f}' for a, b in W) + '?overview=full&geometries=geojson'
    try: j = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0 (github.com/massimilianovitulli/stagionale)'}), timeout=60).read()); r = j['routes'][0]
    except Exception as e: print('NO', c, n, repr(e)[:100]); time.sleep(2); continue
    G = [(b, a) for a, b in r['geometry']['coordinates']]; snap = max(q['distance'] for q in j['waypoints']); print(f'{c:12s} {n:42s} {m} {r["distance"] / 1000:5.1f} km  punti {len(G)}  scarto max {snap:.0f} m'); O.append({'c': c, 'cc': cc, 'm': m, 'n': n, 'km': round(r['distance'] / 1000, 1), 'wp': [[round(q['location'][1], 5), round(q['location'][0], 5)] for q in j['waypoints']], 'g': enc(G)}); time.sleep(1.2)
json.dump(O, open(sys.argv[1], 'w'), ensure_ascii=False, separators=(',', ':')); print(len(O), 'percorsi')
