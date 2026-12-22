import urllib.request, re, html
def g(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Foreclime/1.0'}), timeout=60) as r: return r.read()
t = html.unescape(g('https://alerts.kde.org/sources/status').decode('utf-8', 'replace'))
W = set('ao-inamet-pt bf-meteo-fr bh-meteo-ar bh-meteo-en bi-igebu-fr bj-meteo-fr br-inmet-pt bw-met-en by-belhydromet-en by-belhydromet-ru bz-nms-en ca-aema-xx ca-msc-xx cd-mettelsat-fr cg-anac-fr cl-meteo-es cm-meteo-en cm-meteo-fr cr-imn-es cw-meteo-en cw-meteo-nl cw-meteo-pap dj-meteo-fr do-indomet-es dz-meteo-en ec-inamhi-es eg-ema-en es-aemet-es et-emi-en fi-fmi-en gh-gmet-en gm-dwr-en gn-anm-fr gw-inm-pt gy-hms-en hk-hko-xx id-bmkg-en id-bmkg-id ir-irimo-en ir-irimo-fa jo-meteo-ar jo-meteo-en ke-kmd-en kg-meteo-en kg-meteo-ru km-anacm-fr kr-kma-weather-en kw-dom-en kz-kazhydromet-en kz-kazhydromet-ru lc-ms-en lr-meteo-en ly-nmc-ar mg-meteo-en ml-meteo-fr mn-namem-en mo-smg-xx mr-onm-fr mu-mms-en mv-met-en mw-met-en mz-inam-pt ng-nimet-en no-met-en no-nve-xx pa-imhpa-es pk-pmd-en py-dmh-es qa-caa-ar qa-caa-en ru-roshydromet-en ru-roshydromet-ru sa-ncm-ar sa-ncm-en sb-met-en sc-meteo-en sd-sma-en sl-slmet-en so-snma-en ss-ssms-en sy-moeadm-ar sz-met-en tc-gov-en tc-gov-es tc-gov-ht td-anam-fr tg-anamet-fr tl-dnmg-en tt-ttms-en tz-tma-en tz-tma-sw uk-env-en uy-inumet-es uz-hydromet-en uz-hydromet-ru vu-vmgd-en zm-zmd-en zw-msd-en '.split())
for r in re.findall(r'<tr.*?</tr>', t, re.S):
    sid = re.sub(r'<[^>]+>', ' ', r).split()
    sid = sid[0] if sid else ''
    if sid in W:
        urls = [u for u in re.findall(r'https?://[^\s"<>\']+', r) if '/images/' not in u]
        print('URL', sid, urls[0] if urls else '')
