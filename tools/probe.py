import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
import fetch as F
c = F.cpc()
print('DMI', (c.get('dmi') or '')[-300:])
print('TELE', [l for l in (c.get('tele') or '').splitlines() if l.strip()[:4].isdigit()][-2:])
