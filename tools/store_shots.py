"""Pictures of the real app for the stores, and a walk of the live site, with one browser (Playwright).
  --mode shots   opens the site as a phone and saves 8 pictures 1080x1920 (JPEG) in OUT: Home, Meteo in viaggio, Neve adriatica on the whole
                 screen, risk map, Adesso, 10 giorni, the chat with a question, Città. Each one is the screen as it is, under a short title
                 band in the app's colours and font (Inter from the site itself). Also OUT/shots.json: what was taken and what failed.
  --mode check   walks every page and map period at 390x844 and writes OUT/report.md and OUT/report.json: page errors, pages slower
                 than 5 s, pages still loading after 15 s, requests that failed, and every host the phone contacted.
It behaves as a quiet visitor: anonymous statistics switched off before the first page (localStorage 'stats' = false), one browser,
no form is submitted, no notification is asked for, nothing is typed except one question in the chat (which stays on the device).
Usage: python tools/store_shots.py --url https://foreclime.com/ --out /tmp/shots [--mode shots|check] [--place "Bologna,BO,44.4949,11.3426,54"]
       [--from "Milano,45.4642,9.19"] [--to "Bologna,44.4949,11.3426"] [--question "Mi serve l'ombrello domani?"] [--harness DIR]
  --harness DIR  for a machine without a free network: a folder with fs_common.py whose open_page() answers the outside requests with test data.
Needs: pip install playwright && playwright install chromium"""
import os, re, sys, json, time, asyncio, argparse, collections
from urllib.parse import urlparse
ap = argparse.ArgumentParser()
ap.add_argument('--url', default='https://foreclime.com/'); ap.add_argument('--out', default='/tmp/shots'); ap.add_argument('--mode', default='shots', choices=['shots', 'check', 'mappa'])
ap.add_argument('--place', default='Bologna,BO,44.4949,11.3426,54'); ap.add_argument('--from', dest='a', default='Milano,45.4642,9.19'); ap.add_argument('--to', dest='b', default='Bologna,44.4949,11.3426')
ap.add_argument('--question', default="Mi serve l'ombrello domani?"); ap.add_argument('--harness', default=''); A = ap.parse_args()
URL = A.url if A.url.endswith('/') else A.url + '/'; os.makedirs(A.out, exist_ok=True)
pn, pp, pla, plo, pel = A.place.split(','); PLACE = {'name': pn, 'prov': pp, 'lat': float(pla), 'lon': float(plo), 'elev': float(pel)}
def way(t): n, la, lo = t.split(','); return {'name': n, 'lat': float(la), 'lon': float(lo), 'cc': 'IT'}
TRIP = {'a': way(A.a), 'b': way(A.b), 'via': []}
# a returning, quiet visitor: language and first-run screens already done, statistics off, the chosen town, the trip to resume
INIT = """(() => { try { const S = (k, v) => localStorage.setItem(k, JSON.stringify(v));
  S('lang', 'it'); S('onb', 1); S('tutorialDone', 1); localStorage.setItem('installDismissed', String(Date.now() + 1e10)); S('stats', false); S('mapTip', 9); S('world', 'home');
  if (!localStorage.getItem('place')) S('place', %s); if (!localStorage.getItem('tvTrip')) S('tvTrip', %s); } catch (e) {} })()""" % (json.dumps(PLACE), json.dumps(TRIP))
async def browser(p, w, h, scale):
    if A.harness:
        sys.path.insert(0, A.harness); import fs_common as FC
        b = await p.chromium.launch(); cx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=scale, is_mobile=True, has_touch=True, locale='it-IT', timezone_id='Europe/Rome', service_workers='block'); pg = await cx.new_page()
        await pg.route(re.compile(r'^https?://(?!localhost|127\.0\.0\.1).*'), FC.route)
    else:
        b = await p.chromium.launch(); cx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=scale, is_mobile=True, has_touch=True, locale='it-IT', timezone_id='Europe/Rome', service_workers='block'); pg = await cx.new_page()
    await pg.add_init_script(INIT); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
    return b, cx, pg, errs
async def settle(pg, most=15.0):
    """wait until the page has text and no placeholder is left; returns (seconds, still loading)"""
    t0 = time.time()
    while time.time() - t0 < most:
        await pg.wait_for_timeout(250)
        st = await pg.evaluate("(() => { const m = document.querySelector('#main'), s = document.getElementById('splash'); return [m ? m.innerText.length : 0, m ? m.querySelectorAll('.skel').length : 1, !!s, !!document.querySelector('#tvFS')]; })()")      # the travel page hides the main column and has its own full screen
        if (st[0] > 40 or st[3]) and st[1] == 0 and not st[2]: return round(time.time() - t0, 1), False
    return round(time.time() - t0, 1), True

# ------------------------------------------------------------------ shots
BAND = 240; VW, VH, SC = 400, 622, 2.7      # 400 x 622 at 2.7x = 1080 x 1680, plus the band of 240 = 1080 x 1920
SHOTS = [
 ('1-home', 'Il meteo della tua città', "location.hash = 'home'", None),
 ('2-viaggio', 'Il tempo lungo la strada', "location.hash = 'viaggio'", 'trip'),
 ('3-storico', "Com'è andata, dal 2015", "store.set('f3KS', 'St'); location.hash = 'storico'", None),
 ('4-rischi', 'I rischi, comune per comune', "location.hash = 'rischi'", 'rischi'),
 ('5-adesso', 'Il radar in diretta', "location.hash = 'adesso'", None),
 ('6-dieci-giorni', 'I prossimi 10 giorni', "location.hash = 'membro'", None),
 ('7-chat', 'Chiedi, risponde il meteo', "location.hash = 'home'", 'chat'),
 ('8-citta', 'Ora per ora, giorno per giorno', "location.hash = 'citta'", None)]
COMPOSE = """<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:Inter;font-weight:100 900;src:url(%(url)svendor/inter-latin-wght-normal.woff2) format("woff2")}
html,body{margin:0;width:1080px;height:1920px;background:#0b1830;overflow:hidden}
.band{height:%(band)dpx;display:flex;align-items:center;gap:26px;padding:0 54px;box-sizing:border-box;background:linear-gradient(135deg,#0b1830,#1b2f4e)}
.band img{width:96px;height:96px;border-radius:22px;flex:none}
.band div{font:800 58px/1.08 Inter,system-ui,sans-serif;color:#fff;letter-spacing:-.5px}
.shot{display:block;width:1080px;height:%(sh)dpx}
</style></head><body><div class="band"><img src="%(url)sicons/icon-192.png" alt=""><div>%(title)s</div></div><img class="shot" src="data:image/png;base64,%(png)s"></body></html>"""
async def shots():
    import base64
    from playwright.async_api import async_playwright
    done = []
    async with async_playwright() as p:
        b, cx, pg, errs = await browser(p, VW, VH, SC)
        await pg.goto(URL + '#home'); await settle(pg, 20); await pg.wait_for_timeout(12000)
        cx2 = await b.new_context(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1); comp = await cx2.new_page()      # the composed picture at its own size, 1 pixel = 1 pixel
        for name, title, js, kind in SHOTS:
            r = {'name': name, 'title': title}; e0 = len(errs)
            try:
                await pg.evaluate("(() => { const f = document.querySelector('.mapfull'); if (f && window.mapFull) mapFull(f, false); if (window.closeChat) try { closeChat(); } catch (e) {} scrollTo(0, 0); })()")
                await pg.evaluate(js); r['wait'], r['stuck'] = await settle(pg, 18); await pg.wait_for_timeout(9000)
                if kind == 'trip':      # the last trip is offered again: one tap computes it (route and weather come from the real services)
                    await pg.evaluate("(() => { const b = document.querySelector('[data-tvresume]'); if (b) b.click(); })()")
                    for _ in range(60):
                        await pg.wait_for_timeout(500)
                        if await pg.evaluate("typeof TV !== 'undefined' && !!(TV.alts && TV.alts.length && TV.adv)"): break
                    await pg.wait_for_timeout(6000); r['route'] = await pg.evaluate("typeof TV !== 'undefined' && !!(TV.alts && TV.alts.length)")
                    await pg.evaluate("(() => { tvSheetTo(0); const s = document.querySelector('#tvT'); if (s) { s.value = Math.round(+s.max * 0.45); s.dispatchEvent(new Event('input', {bubbles: true})); s.dispatchEvent(new Event('change', {bubbles: true})); } })()"); await pg.wait_for_timeout(4000); r['fit'] = await pg.evaluate("(() => { try { const a = TV.a, b = TV.b, m = TV.map; const go = () => { const h = m.getContainer().clientHeight, w = m.getContainer().clientWidth, la = (a.lat + b.lat) / 2, lo = (a.lon + b.lon) / 2, z = Math.log2(Math.min((w - 110) / (512 * Math.abs(a.lon - b.lon) / 360), 260 / (512 * Math.abs(a.lat - b.lat) / 360 / Math.cos(la * Math.PI / 180)))); m.stop && m.stop(); m.jumpTo({ center: [lo, la], zoom: z - .1, padding: { top: 60, bottom: 150, left: 0, right: 0 } }); return [w, h, z]; }; setTimeout(go, 1500); return go(); } catch (e) { return String(e); } })()"); await pg.wait_for_timeout(5000)      # the road in view, the vehicle halfway
                if kind == 'rischi': await pg.evaluate("(() => { const o = document.querySelector('#pnBox [data-pn=menu], #pnBox .f3pick, #pnBox [aria-expanded]'); if (o) o.click(); setTimeout(() => { const b = document.querySelector('#pnBox [data-pnl=nebbia]'); if (b) b.click(); }, 800); })()"); await pg.wait_for_timeout(5000)
                if kind == 'map': await pg.evaluate("(() => { const m = document.querySelector('#main .mlbar') || document.querySelector('#main .mlmap'); if (m) { m.scrollIntoView({block: 'start'}); scrollBy(0, -64); } })()"); await pg.wait_for_timeout(2500)
                if kind == 'full': await pg.wait_for_timeout(3000); await pg.evaluate("(() => { const f = document.querySelector('#main .mfull'); if (f) mapFull(f.parentElement, true); })()"); await pg.wait_for_timeout(3500)
                if kind == 'chat':      # a question typed in the chat: it is answered on the device, nothing is sent as a form
                    await pg.evaluate("openChat()"); await pg.wait_for_timeout(700); await pg.fill('#chIn', A.question); await pg.keyboard.press('Enter'); await pg.wait_for_timeout(6000)
                png = await pg.screenshot(); html = COMPOSE % {'url': URL, 'band': BAND, 'sh': 1920 - BAND, 'title': title.replace('&', '&amp;').replace('<', '&lt;'), 'png': base64.b64encode(png).decode()}
                await comp.set_content(html, wait_until='load'); await comp.evaluate("document.fonts.ready"); await comp.wait_for_timeout(300)
                fn = os.path.join(A.out, name + '.jpg'); await comp.screenshot(path=fn, type='jpeg', quality=90, clip={'x': 0, 'y': 0, 'width': 1080, 'height': 1920}); r['file'] = name + '.jpg'; r['kB'] = os.path.getsize(fn) // 1024      # JPEG 90: light files, accepted by the stores
            except Exception as e: r['error'] = str(e)[:240]
            r['page_errors'] = errs[e0:][:3]; done.append(r); print(json.dumps(r, ensure_ascii=False), flush=True)
        await b.close()
    json.dump({'url': URL, 'place': PLACE['name'], 'trip': [TRIP['a']['name'], TRIP['b']['name']], 'taken': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'shots': done}, open(os.path.join(A.out, 'shots.json'), 'w'), ensure_ascii=False, indent=1)
    return all('file' in r for r in done)

# ------------------------------------------------------------------ check
PAGES = ['home', 'citta', 'mappe', 'outdoor', 'mv', 'indici', 'altro', 'preferiti', 'cambiato', 'condividi', 'impostazioni', 'fiumi', 'montagna', 'percorso', 'viaggio', 'agricoltura', 'sport', 'surf', 'adesso', 'radar', 'chiedi', 'widget', 'bollettino', 'sci', 'segnala', 'mare', 'rischi', 'bolletta', 'fonti', 'incert', 'info']
MAPM = ['now', 'deep', 'sin', 'meteo', 'rean', 'prem', 'rischi']
async def check():
    from playwright.async_api import async_playwright
    rows = []; hosts = collections.defaultdict(lambda: [0, 0, set()]); failed = collections.Counter(); cur = ['start']
    async with async_playwright() as p:
        b, cx, pg, errs = await browser(p, 390, 844, 2); own = urlparse(URL).hostname
        def on_req(r):
            h = urlparse(r.url).hostname or ''
            if h and not r.url.startswith(('data:', 'blob:')): hosts[h][0] += 1; hosts[h][2].add(cur[0])
        def on_fail(r):
            h = urlparse(r.url).hostname or ''; hosts[h][1] += 1; failed[(cur[0], h, urlparse(r.url).path[-50:], (r.failure or '')[:40])] += 1
        def on_resp(r):
            if r.status >= 400: h = urlparse(r.url).hostname or ''; hosts[h][1] += 1; failed[(cur[0], h, urlparse(r.url).path[-50:], str(r.status))] += 1
        pg.on('request', on_req); pg.on('requestfailed', on_fail); pg.on('response', on_resp)
        t0 = time.time(); await pg.goto(URL + '#home', wait_until='commit'); first = None
        while time.time() - t0 < 30:
            await pg.wait_for_timeout(200)
            if await pg.evaluate("(() => { const m = document.querySelector('#main'); return !!m && m.innerText.length > 80 && !document.getElementById('splash'); })()"): first = round(time.time() - t0, 1); break
        stats = await pg.evaluate("localStorage.getItem('stats')")
        todo = [(n, f"location.hash = '{n}'") for n in PAGES] + [('mappe:' + m, f"store.set('mapMode', '{m}'); location.hash = 'mappe'; render()") for m in MAPM]
        for name, js in todo:
            cur[0] = name; e0 = len(errs)
            try:
                await pg.evaluate("scrollTo(0, 0)"); await pg.evaluate(js); wait, stuck = await settle(pg, 15); await pg.wait_for_timeout(1200)
                m = await pg.evaluate("(() => { const M = document.querySelector('#main'); return { txt: M.innerText.length, skel: M.querySelectorAll('.skel').length, ov: document.documentElement.scrollWidth - innerWidth, screens: +(document.documentElement.scrollHeight / innerHeight).toFixed(1) }; })()")
                rows.append(dict(m, page=name, wait=wait, stuck=stuck, errors=errs[e0:][:3]))
            except Exception as e: rows.append({'page': name, 'fail': str(e)[:200]})
        await b.close()
    H = {h: {'requests': v[0], 'failed': v[1], 'pages': sorted(v[2])[:8]} for h, v in sorted(hosts.items())}
    bad = [r for r in rows if r.get('fail') or r.get('errors') or r.get('stuck') or (r.get('wait') or 0) > 5 or r.get('ov', 0) > 2]
    json.dump({'url': URL, 'when': time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime()), 'first_content_s': first, 'stats_setting': stats, 'pages': rows, 'hosts': H, 'failed': [list(k) + [n] for k, n in failed.most_common(80)]}, open(os.path.join(A.out, 'report.json'), 'w'), ensure_ascii=False, indent=1)
    L = [f'# Giro del sito {URL}', '', f"{time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())} · telefono 390x844 · statistiche anonime: {'spente' if stats == 'false' else 'ACCESE (' + str(stats) + ')'}", '',
         f'- Primo contenuto dopo **{first} s** (schermata iniziale compresa).', f'- Pagine e mappe viste: {len(rows)}; con problemi: **{len(bad)}**.', '', '## Pagine con problemi', '']
    L += [f"- **{r['page']}**: " + '; '.join(x for x in [r.get('fail') and 'non aperta: ' + r['fail'], r.get('errors') and 'errore: ' + ' | '.join(r['errors']), r.get('stuck') and f"ancora in caricamento dopo 15 s ({r.get('skel')} riquadri vuoti)", (not r.get('stuck')) and (r.get('wait') or 0) > 5 and f"lenta: {r['wait']} s", r.get('ov', 0) > 2 and f"esce dallo schermo di {r['ov']} px"] if x) for r in bad] or ['Nessuna.']
    L += ['', '## Tutte le pagine', '', '| pagina | pronta dopo (s) | schermate | testo |', '|---|---|---|---|'] + [f"| {r['page']} | {r.get('wait', '—')}{' (ferma)' if r.get('stuck') else ''} | {r.get('screens', '—')} | {r.get('txt', '—')} |" for r in rows]
    L += ['', '## Host contattati dal telefono', '', '| host | richieste | fallite | pagine |', '|---|---|---|---|'] + [f"| {h}{' (il sito)' if h == own else ''} | {v['requests']} | {v['failed']} | {', '.join(v['pages'][:5])} |" for h, v in H.items()]
    L += ['', '## Richieste fallite (le prime 40)', ''] + ([f'- {n}× {pg_} · {h}{pa} · {why}' for (pg_, h, pa, why), n in failed.most_common(40)] or ['Nessuna.'])
    open(os.path.join(A.out, 'report.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L[:14]), flush=True)
    return True
async def mappa():
    """--mode mappa: the full-screen map of "Adesso" with its real streets and names, a few views, on a phone and on a wide screen"""
    from playwright.async_api import async_playwright; V = [('citta', '1'), ('europa', "document.querySelector('[data-ax=eu]').click()"), ('strade', "AX.map.jumpTo({center:[getPlace().lon,getPlace().lat],zoom:9})"), ('futuro', "axSeek(AX.I.last+90*6e4);AX.map.jumpTo({center:[14,42],zoom:5})"),
        ('strati', "store.set('axL',{tc:1,st:1,wind:1,vx:1,lt:1,cl:0,cm:0,ch:0});axShow();axObs();axLows();axWind();AX.map.jumpTo({center:[12,45],zoom:4.5})"), ('zanzibar', "store.set('axL',{});axShow();axObs();axLows();axWind();axSeek(AX.I.last);AX.map.jumpTo({center:[39.3,-6.2],zoom:5.5})"), ('mondo', "AX.map.jumpTo({center:[0,25],zoom:1.2})")]
    async with async_playwright() as p:
        for tag, w, h in (('tel', 390, 844), ('pc', 1440, 860)):
            b = await p.chromium.launch(args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']); cx = await b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=2 if w < 900 else 1, is_mobile=w < 900, has_touch=w < 900, locale='it-IT', timezone_id='Europe/Rome', service_workers='block'); pg = await cx.new_page(); E = []
            pg.on('pageerror', lambda e: E.append(str(e)[:300])); pg.on('console', lambda m: E.append(m.text[:300]) if m.type == 'error' else None)
            await pg.add_init_script("localStorage.setItem('lang','\"it\"');localStorage.setItem('onb','1');localStorage.setItem('stats','false');localStorage.setItem('tutorialDone','1');localStorage.setItem('installDismissed',String(Date.now()+1e10))"); await pg.goto(A.url + '#adesso'); await pg.wait_for_timeout(15000)
            for n, js in V:
                try: await pg.evaluate(js); await pg.wait_for_timeout(9000); await pg.screenshot(path=os.path.join(A.out, f'{tag}-{n}.jpg'), type='jpeg', quality=85)
                except Exception as e: E.append(n + ' ' + repr(e)[:200])
            open(os.path.join(A.out, tag + '.txt'), 'w').write('\n'.join(E)); await b.close()
    return True

if __name__ == '__main__':
    ok = asyncio.run(mappa() if A.mode == 'mappa' else shots() if A.mode == 'shots' else check()); sys.exit(0 if ok or A.mode == 'check' else 2)
