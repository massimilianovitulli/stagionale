"""Study (by hand, workflow "probe"): rain, snow or both at the ground, from temperature and dew point? Against what the observers and sensors of 30 European airports reported (METAR, archive of Iowa State University), November-March 2024-26.
Used by wxFix() in index.html: the hours of the city page have the temperature of seven models and the rain of one, and could say rain at 1 degree."""
import urllib.request as U, csv, io, time, numpy as np
S = 'LIMC LIMF LIME LIPZ LIPE LIRP LIBP LIBD LFLL LFST LFPG LSZH LSGG LOWI LOWW LOWS EDDM EDDF EDDB EPWA EPKK LKPR LHBP LYBE LROP LBSF EKCH ESSA ENGM EFHK UKBB LZIB LDZA LJLJ'.split(); R = []
for y in (2024, 2025):
    for i in range(0, len(S), 6):
        u = 'https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?' + '&'.join('station=' + s for s in S[i:i + 6]) + f'&data=tmpc&data=dwpc&data=wxcodes&year1={y}&month1=11&day1=1&year2={y + 1}&month2=3&day2=31&tz=Etc/UTC&format=onlycomma&latlon=no&missing=empty&trace=empty&direct=no&report_type=3&report_type=4'
        try: t = U.urlopen(U.Request(u, headers={'User-Agent': 'foreclime.com'}), timeout=300).read().decode()
        except Exception as e: print('manca', S[i:i + 6], repr(e)[:80]); continue
        for r in csv.DictReader(io.StringIO(t)):
            w = r['wxcodes']
            if not w or not r['tmpc'] or not r['dwpc']: continue
            w = [x for x in w.split() if not x.startswith('VC') and 'BL' not in x and 'DR' not in x]; s = any('SN' in x or 'SG' in x for x in w); p = any('RA' in x or 'DZ' in x for x in w); z = any('FZ' in x and ('RA' in x or 'DZ' in x) for x in w); mix = any(('RA' in x or 'DZ' in x) and 'SN' in x for x in w) or (s and p)
            if s or p: R.append((float(r['tmpc']), float(r['dwpc']), 3 if z else 1 if mix else 2 if s else 0))
        time.sleep(6)
T, D, K = (np.array(x) for x in zip(*R)); rh = 100 * np.exp(17.625 * D / (243.04 + D) - 17.625 * T / (243.04 + T)); rh = np.clip(rh, 5, 100)
W = T * np.arctan(.151977 * np.sqrt(rh + 8.313659)) + np.arctan(T + rh) - np.arctan(rh - 1.676331) + .00391838 * rh ** 1.5 * np.arctan(.023101 * rh) - 4.686035
print('osservazioni', len(T))
for n, X in (('temperatura', T), ('bulbo umido', W)):
    print(n); [print(f'  {a:5.1f}..{a + .5:4.1f}  n {m.sum():6}  pioggia {np.mean(K[m] == 0):.2f} mista {np.mean(K[m] == 1):.2f} neve {np.mean(K[m] == 2):.2f} gelicidio {np.mean(K[m] == 3):.2f}') for a in np.arange(-3, 5, .5) for m in [(X >= a) & (X < a + .5)] if m.sum() > 50]
