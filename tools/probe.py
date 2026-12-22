import sys, datetime as dt
sys.path.insert(0, 'tools'); sys.argv = ['x', '/tmp/o']
import mvdeep_eu as M
m = M.meps_member(dt.datetime.utcnow())
if m: m = m[0]; import numpy as np; print('MEPS', m['run'], sorted(m['rain']), np.nanmax(m['rain'][max(m['rain'])]), np.isfinite(m['rain'][6]).mean(), m['snow'] is not None)
