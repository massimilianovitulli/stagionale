import urllib.request, re
def g(u, t=60):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 Foreclime/1.0'}), timeout=t) as r: return r.read()
    except Exception as e: print('ERR', u[:90], e); return None
for u in ('https://data.esa.act.gov.au/feeds/esa-cap-incidents.xml', 'https://www.rfs.nsw.gov.au/feeds/majorIncidentsCAP.xml', 'https://publiccontent-gis-psba-qld-gov-au.s3.amazonaws.com/content/Feeds/BushfireCurrentIncidents/bushfireAlert_capau.xml', 'https://data.eso.sa.gov.au/prod/cfs/criimson/cfs_cap_incidents.xml', 'https://alert.tas.gov.au/data/cap-au.xml', 'https://api.emergency.wa.gov.au/v1/capau', 'https://emergency.vic.gov.au/public/osom-cap.xml', 'https://www.emergency.vic.gov.au/public/events-cap.xml'):
    x = g(u) or b''
    al = re.findall(rb'<(?:\w+:)?alert[ >].*?</(?:\w+:)?alert>', x, re.S)
    print('FEED', u, len(x), 'alerts', len(al), x[:150].replace(b'\n', b' '))
    if al:
        a = al[0]; print('   ', b'polygon>' in a, b'circle>' in a, re.findall(rb'event>([^<]+)', a)[:1], re.findall(rb'severity>([^<]+)', a)[:1], re.findall(rb'expires>([^<]+)', a)[:1], re.findall(rb'headline>([^<]+)', a)[:1])
