"""Finds texts still in Italian when the app is shown in another language, by walking its pages in a real browser.
For every page it reads the visible text nodes and the labels (aria-label, title, placeholder) and keeps those that look Italian:
they contain common Italian words and none of the common words of the target language. Prints them with the page where they were seen,
most frequent first, and writes them to a JSON file, ready to be translated with tools/i18n_add.py.
Texts put together from data (a sentence written by a pipeline, a place name) are listed too: they need a look, not all are keys.
Usage: python tools/i18n_walk.py [--url http://localhost:8792/] [--lang en] [--out /tmp/i18n_walk.json] [--harness DIR]
  --harness DIR  a folder with fs_common.py (open_page with the test mocks) for machines without a free network; without it the pages
                 are opened as they are. Needs: pip install playwright && playwright install chromium"""
import sys, re, json, asyncio, argparse, collections
ap = argparse.ArgumentParser(); ap.add_argument('--url', default='http://localhost:8792/'); ap.add_argument('--lang', default='en'); ap.add_argument('--out', default='/tmp/i18n_walk.json'); ap.add_argument('--harness', default=''); A = ap.parse_args()
PAGES = ['home', 'citta', 'mappe', 'outdoor', 'mv', 'indici', 'altro', 'preferiti', 'cambiato', 'condividi', 'impostazioni', 'fiumi', 'montagna', 'percorso', 'viaggio', 'agricoltura', 'sport', 'surf', 'adesso', 'radar', 'chiedi', 'widget', 'bollettino', 'sci', 'segnala', 'mare', 'rischi', 'bolletta', 'fonti', 'incert', 'info']
MAPM = ['now', 'deep', 'sin', 'meteo', 'rean', 'prem', 'rischi']
IT = set('il lo la gli le di del della dello dei delle degli che per con una uno non più è sono nel nella nei nelle sul sulla sui sulle tra fra oggi domani ieri anche come quando dove ogni tutti tutte questo questa quello quella alla alle allo agli dal dalla dai dalle ore giorni settimana settimane pioggia neve vento caldo freddo mare tempo previsione previsioni mappa mappe rischio città scegli tocca apri mostra cerca vicino prossimi prossime ultimi ultime nessun nessuna molto poco meno fino dopo prima senza solo qui ora adesso passato cosa indossare corsa bici fiumi montagna sentieri oppure acqua radici muta marea aperto risponde segnala spiegazioni fonti frane alluvioni regimi meteorologici europei da'.split())
OTHER = {'en': set('the of and to in is for on with at by from this that are as it be or an not you your all more most next last days day weeks week rain snow wind sea weather forecast map maps risk city choose tap open show search near no very less until after before without only here now past what when where how'.split()),
         'de': set('der die das und in ist für auf mit von dem den des ein eine nicht du dein alle mehr tage tag wochen woche regen schnee wind meer wetter vorhersage karte karten risiko stadt wähle tippe öffnen zeigen suche nähe kein sehr weniger bis nach vor ohne nur hier jetzt was wann wo wie zu am im um bei aus oder'.split()),
         'fr': set('le la les de du des et en est pour sur avec par ce cette sont un une ne pas vous votre tous plus jours jour semaines semaine pluie neige vent mer météo prévision carte cartes risque ville choisir touchez ouvrir afficher chercher près aucun très moins jusqu après avant sans seulement ici maintenant quoi quand où comment au aux ou à'.split()),
         'es': set('el la los las de del y en es para sobre con por este esta son un una no tu todos más días día semanas semana lluvia nieve viento mar tiempo previsión mapa mapas riesgo ciudad elige toca abrir mostrar buscar cerca ningún muy menos hasta después antes sin solo aquí ahora qué cuándo dónde cómo al o a'.split())}
# words that Italian shares with another language say nothing there
SHARED = {'fr': set('la le non come solo mare a da per'.split()), 'es': set('la le lo con una uno non come solo mare tempo previsione meno fino ora cosa corsa a da'.split()), 'de': set('die da'.split()), 'en': set()}
JS = """() => { const out = [], vis = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { const t = n.textContent.replace(/\\s+/g, ' ').trim(), p = n.parentElement; if (t.length < 3 || !p || p.closest('script, style, noscript, [data-notr], .notr, option') || !vis(p)) continue; out.push(['text', t]); }
  document.querySelectorAll('[aria-label], [title], [placeholder]').forEach(e => { if (!vis(e)) return; ['aria-label', 'title', 'placeholder'].forEach(a => { const t = (e.getAttribute(a) || '').trim(); if (t.length >= 3) out.push([a, t]); }); });
  document.querySelectorAll('select').forEach(s => { if (vis(s) && s.selectedOptions[0]) out.push(['option', s.selectedOptions[0].text.trim()]); });
  return out; }"""
def italian(t, lang):
    w = re.findall(r"[a-zàèéìòùA-ZÀÈÉÌÒÙ']+", t.lower()); w = [x.strip("'") for x in w]
    if not w: return False
    sh = SHARED.get(lang, set()); it = sum(1 for x in w if x in IT and x not in OTHER.get(lang, ()) and x not in sh); ot = sum(1 for x in w if x in OTHER.get(lang, ()))
    acc = bool(re.search(r'[àèìòù]\b', t.lower()))                      # a final accented vowel: almost only Italian among the app's languages
    if len(w) == 1: return (w[0] in IT and w[0] not in OTHER.get(lang, ()) and w[0] not in sh and len(w[0]) > 3) or (acc and lang not in ('fr', 'es'))
    return (it >= 1 and ot == 0 and it / len(w) >= 0.2) or (acc and ot == 0 and lang not in ('fr', 'es'))
async def main():
    from playwright.async_api import async_playwright
    seen = collections.OrderedDict()
    async with async_playwright() as p:
        if A.harness:
            sys.path.insert(0, A.harness); import fs_common as FC; b, cx, pg, errs = await FC.open_page(p, 390, 844, False, A.lang)
        else:
            b = await p.chromium.launch(); cx = await b.new_context(viewport={'width': 390, 'height': 844}, locale=A.lang); pg = await cx.new_page(); await pg.add_init_script("localStorage.setItem('lang', '\"%s\"'); localStorage.setItem('onb', '1'); localStorage.setItem('tutorialDone', '1')" % A.lang)
        await pg.goto(A.url + '#home'); await pg.wait_for_timeout(6000)
        todo = [(n, f"location.hash = '{n}'") for n in PAGES] + [('mappe:' + m, f"store.set('mapMode','{m}'); location.hash = 'mappe'; render()") for m in MAPM]
        for name, js in todo:
            try:
                await pg.evaluate(js); await pg.wait_for_timeout(3500)
                for kind, t in await pg.evaluate(JS):
                    if italian(t, A.lang): seen.setdefault(t, {'kind': kind, 'pages': []})['pages'].append(name)
            except Exception as e: print('  page', name, 'failed:', str(e)[:100])
        await b.close()
    rows = sorted(seen.items(), key=lambda q: -len(q[1]['pages'])); json.dump([{'text': t, **v} for t, v in rows], open(A.out, 'w'), ensure_ascii=False, indent=1)
    print(f'{len(rows)} texts look Italian in "{A.lang}" (written to {A.out})')
    for t, v in rows: print(f"  [{v['kind']:<11}] {t[:110]!r}  · {', '.join(dict.fromkeys(v['pages']))[:60]}")
asyncio.run(main())
