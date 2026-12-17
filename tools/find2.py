"""One-off: strongest mistral, tramontane and cierzo days since 2022 (ERA5), for the example cases."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from find_cases import arch, dirin, top
V = 'wind_gusts_10m_max,wind_direction_10m_dominant,temperature_2m_max'
for nm, lat, lon, a, b in [('mistral Marignane', 43.44, 5.22, 300, 20), ('mistral Montélimar', 44.56, 4.75, 320, 20), ('tramontane Perpignan', 42.74, 2.87, 280, 340),
                           ('cierzo Saragozza', 41.66, -0.88, 270, 330), ('tramontana Empordà', 42.27, 2.96, 330, 40)]:
    D = arch(lat, lon, V, '2022-01-01', '2026-12-15'); g = np.array(D['wind_gusts_10m_max'], float); d = np.array(D['wind_direction_10m_dominant'], float)
    top(nm, D, g, dirin(d, a, b), lambda i: f"dir {D['wind_direction_10m_dominant'][i]}", 6)
