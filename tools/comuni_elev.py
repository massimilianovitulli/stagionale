"""Height of the Italian towns (data/comuni.json) at the town hall, from the Copernicus DEM (90 m, middle of the nine nearest points). The old heights came from a coarse grid: Potenza 713 m instead of 819,
Rovereto 455 instead of 204. The height corrects the temperature, so every 100 m wrong is more than half a degree. Prints the list of heights as JSON, one per town, null where there is no tile."""
import json, math, os, collections, concurrent.futures as cf
os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif', GDAL_HTTP_MAX_RETRY='4', GDAL_HTTP_RETRY_DELAY='2', AWS_NO_SIGN_REQUEST='YES')
import rasterio, numpy as np
C = json.load(open('data/comuni.json')); G = collections.defaultdict(list); o = [None] * len(C)
for i, c in enumerate(C): G[(math.floor(c[2]), math.floor(c[3]))].append(i)
def one(t):
    y, x = t; k = f'Copernicus_DSM_COG_30_N{y:02d}_00_E{x:03d}_00_DEM'
    try:
        with rasterio.open(f'/vsicurl/https://copernicus-dem-90m.s3.amazonaws.com/{k}/{k}.tif') as d:
            A = d.read(1)
            for i in G[t]:
                r, c = d.index(C[i][3], C[i][2]); o[i] = round(float(np.median(A[max(0, r - 1):r + 2, max(0, c - 1):c + 2])))
    except Exception as e: print('#', k, repr(e)[:120])
list(cf.ThreadPoolExecutor(8).map(one, G)); print(json.dumps(o))
