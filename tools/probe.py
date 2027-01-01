"""Probe: the ERA5 check of a finished week, 30 places in one request"""
import sys, time; sys.path.insert(0, 'pipeline')
import fetch as F
P = [(x, y) for x in range(-5, 25, 5) for y in range(35, 60, 5)]; t = time.time()
R = F.era5(P, '2026-12-21', '2026-12-27', 'temperature_2m_mean')
print(len(P), len(R), round(time.time() - t, 1), 's'); print([(p, round(r['longitude'], 1), round(r['latitude'], 1), r['daily']['temperature_2m_mean']) for p, r in list(zip(P, R))[:4]])
