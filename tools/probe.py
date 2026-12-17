"""One-off: which historical-forecast models return the tornado/hail variables for a past date."""
import json, urllib.request, urllib.parse
V = 'cape,lifted_index,precipitation,temperature_2m,dew_point_2m,wind_speed_10m,wind_direction_10m,wind_speed_850hPa,wind_direction_850hPa,temperature_850hPa,wind_speed_500hPa,freezing_level_height'
for m in ['icon_seamless', 'icon_eu', 'icon_global', 'ecmwf_ifs025', 'gfs_seamless', 'meteofrance_seamless', 'italia_meteo_arpae_icon_2i']:
    u = 'https://historical-forecast-api.open-meteo.com/v1/forecast?' + urllib.parse.urlencode(dict(latitude=44.5, longitude=12.0, start_date='2023-07-22', end_date='2023-07-22', hourly=V, models=m))
    try:
        d = json.loads(urllib.request.urlopen(u, timeout=120).read()); h = d['hourly']
        print(m, {k: sum(v is not None for v in h[k]) for k in V.split(',')}, 'cape max', max([v for v in h['cape'] if v is not None] or [None]))
    except Exception as e: print(m, 'errore', str(e)[:150])
