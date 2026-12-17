"""One-off: which forecast models return the variables we need."""
import json, urllib.request, urllib.parse
V = 'precipitation,cape,wind_speed_850hPa,wind_direction_850hPa,temperature_500hPa,wind_speed_10m,wind_direction_10m,wind_gusts_10m,cloud_cover'
for lat, lon, ms in [(44.1, 4.1, ['meteofrance_arome_france', 'meteofrance_arome_france_hd', 'meteofrance_seamless', 'icon_eu']), (41.6, -0.9, ['meteofrance_arome_france', 'icon_eu']),
                     (43.0, -78.5, ['ncep_hrrr_conus', 'gem_hrdps_continental', 'gfs_seamless', 'gem_seamless'])]:
    for m in ms:
        u = 'https://api.open-meteo.com/v1/forecast?' + urllib.parse.urlencode(dict(latitude=lat, longitude=lon, forecast_days=2, hourly=V + ',snowfall,temperature_850hPa', models=m))
        try:
            h = json.loads(urllib.request.urlopen(u, timeout=120).read())['hourly']
            print(m, lat, lon, {k: sum(v is not None for v in h[k]) for k in h if k != 'time'})
        except Exception as e: print(m, 'errore', str(e)[:150])
