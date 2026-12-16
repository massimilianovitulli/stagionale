"""Push alerts with the app closed: reads the subscriptions from Supabase, checks the forecast of each subscribed place
(next 48 h) against the user's own thresholds and sends a Web Push notification, once per alert and day.
Needs data/config.json (supaUrl, vapidPublic) and the secrets SUPABASE_SERVICE_KEY, VAPID_PRIVATE_KEY."""
import os, json, datetime as dt, urllib.request, urllib.parse
from pywebpush import webpush, WebPushException
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG = json.load(open(os.path.join(ROOT, 'data', 'config.json')))
URL, KEY, VPRIV = CFG.get('supaUrl', '').rstrip('/'), os.environ.get('SUPABASE_SERVICE_KEY', ''), os.environ.get('VAPID_PRIVATE_KEY', '')
def log(*a): print('[push]', *a, flush=True)
if not (URL and KEY and VPRIV and CFG.get('vapidPublic')): log('non configurato: niente da fare'); raise SystemExit(0)
H = {'apikey': KEY, 'Content-Type': 'application/json', **({'Authorization': 'Bearer ' + KEY} if KEY.startswith('eyJ') else {})}
def rest(path, method='GET', body=None, extra=None):
    rq = urllib.request.Request(f'{URL}/rest/v1/{path}', data=json.dumps(body).encode() if body is not None else None, method=method, headers={**H, **(extra or {})})
    with urllib.request.urlopen(rq, timeout=60) as r: t = r.read(); return json.loads(t) if t else None
subs = rest('push_subs?select=endpoint,sub,lat,lon,place,alerts,sent') or []
log('iscrizioni', len(subs))
# one forecast per distinct place (points are already rounded to ~2 km)
places = {}
for s in subs: places.setdefault((float(s['lat']), float(s['lon'])), []).append(s)
DEF = {'gelo': ('🥶 Gelo', 'minima', 'temperature_2m_min', lambda v, th: v <= th, '°C'), 'neve': ('❄ Neve', 'neve', 'snowfall_sum', lambda v, th: v >= th, 'cm'),
       'pioggia': ('🌧 Pioggia forte', 'pioggia', 'precipitation_sum', lambda v, th: v >= th, 'mm'), 'vento': ('💨 Vento forte', 'raffiche', 'wind_gusts_10m_max', lambda v, th: v >= th, 'km/h'),
       'caldo': ('🥵 Caldo', 'massima', 'temperature_2m_max', lambda v, th: v >= th, '°C')}
sent_n = 0
for (la, lo), group in places.items():
    q = urllib.parse.urlencode({'latitude': la, 'longitude': lo, 'daily': 'temperature_2m_min,temperature_2m_max,snowfall_sum,precipitation_sum,wind_gusts_10m_max', 'forecast_days': 3, 'timezone': 'Europe/Rome'})
    try: d = json.loads(urllib.request.urlopen('https://api.open-meteo.com/v1/forecast?' + q, timeout=60).read())['daily']
    except Exception as e: log('previsione non letta', la, lo, e); continue
    for s in group:
        A, sent, new = s.get('alerts') or {}, dict(s.get('sent') or {}), []
        for k, (title, what, var, test, u) in DEF.items():
            a = A.get(k) or {}
            if not a.get('on'): continue
            for i in range(2):                                   # today and tomorrow
                v = (d.get(var) or [None] * 3)[i]
                if v is None or not test(v, a.get('th', 0)): continue
                tag = f"{k}|{d['time'][i]}"
                if tag in sent: break
                when = 'oggi' if i == 0 else 'domani'
                new.append((tag, title, f"{s.get('place') or 'La tua località'}, {when}: {what} {round(v)} {u} (tua soglia {a.get('th')} {u})")); break
        for tag, title, body in new:
            try:
                webpush(subscription_info=s['sub'], data=json.dumps({'title': title, 'body': body, 'tag': tag, 'url': CFG.get('url', './')}), vapid_private_key=VPRIV, vapid_claims={'sub': 'mailto:noreply@github.com'})
                sent[tag] = dt.date.today().isoformat(); sent_n += 1
            except WebPushException as e:
                if e.response is not None and e.response.status_code in (404, 410):    # the phone has unsubscribed
                    rest('push_subs?endpoint=eq.' + urllib.parse.quote(s['endpoint'], safe=''), 'DELETE'); log('iscrizione scaduta rimossa'); break
                log('invio non riuscito', e)
        if new:
            keep = {t: v for t, v in sent.items() if v >= (dt.date.today() - dt.timedelta(days=5)).isoformat()}
            rest('push_subs?endpoint=eq.' + urllib.parse.quote(s['endpoint'], safe=''), 'PATCH', {'sent': keep}, {'Prefer': 'return=minimal'})
log('notifiche inviate', sent_n, 'per', len(places), 'luoghi')
