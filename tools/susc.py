"""Hydrogeological susceptibility per comune (0 low, 1 medium, 2 high) from ISPRA IdroGEO indicators (CC BY 4.0)."""
import json, collections
d = json.load(open('pipeline/static/idrogeo_raw.json')); out = {}; cnt = collections.Counter()
for code, x in d.items():
    area = x.get('ar_frp3p4p', 0) + x.get('aridp3_p', 0) + 0.5 * x.get('aridp2_p', 0)       # % of the territory at high landslide / flood hazard
    pop = x.get('popfrp3p4p', 0) + x.get('popidp3_p', 0) + 0.5 * x.get('popidp2_p', 0)      # % of residents exposed
    s = max(area, 1.5 * pop); lv = 0 if s < 5 else 1 if s < 25 else 2; cnt[lv] += 1
    out[f'{int(code):06d}'] = lv; out[x['nome'] + '|' + x['prov']] = lv
json.dump(out, open('data/geo/susc.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(cnt, len(out))
