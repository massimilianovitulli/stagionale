"""Orographic refinement of model precipitation with the linear theory of Smith and Barstow (2004).

The model gives precipitation on a coarse grid (0.25°). Moist air pushed against the relief rises, condenses and rains more
on the windward slopes, then dries and rains less in the lee. The linear theory computes this pattern on a fine relief
(here 0.02°, about 2 km, from Copernicus GLO-90) from the wind, the temperature and the moist stability of the air:

    P^(k,l) = Cw · i·σ·h^ / ((1 − i·m·Hw)(1 + i·σ·τc)(1 + i·σ·τf)),   σ = U·k + V·l

with h^ the Fourier transform of the relief, m the vertical wavenumber of the moist mountain waves, Hw the water-vapour
scale height, τc/τf the time to form cloud water and to let it fall. It is solved by FFT in overlapping tiles, each with
the wind of its own area, and the tiles are blended with smooth weights.

The model total is not changed: inside each coarse cell the precipitation is only redistributed (more on the slopes
facing the wind, less in the lee and in the valleys behind the ridges). This is applied to the stratiform / frontal part;
the convective part is handled separately (convergence zones, CAPE).
"""
import numpy as np

RV, LV = 461.5, 2.5e6


def _cw_hw(T):
    """condensation coefficient Cw (kg m^-3) and water-vapour scale height Hw (m) from the temperature (K) near 850 hPa"""
    es = 611.2 * np.exp(17.67 * (T - 273.15) / (T - 29.65))
    rho_v = es / (RV * T)
    gam = 0.0065                                                        # environmental lapse rate (K/m)
    q = 0.622 * es / 85000.0
    gam_m = 9.81 * (1 + LV * q / (287.0 * T)) / (1004.0 + LV ** 2 * q * 0.622 / (287.0 * T ** 2))   # moist adiabatic
    hw = RV * T ** 2 / (LV * gam)
    return rho_v * gam_m / gam, hw


def lt_tile(h, dx, dy, U, V, T=278.0, Nm=0.005, tau_c=1500.0, tau_f=1500.0):
    """orographic precipitation rate (mm/h, can be negative in the lee) of one tile of relief h (m) for a uniform wind"""
    ny, nx = h.shape
    k = 2 * np.pi * np.fft.fftfreq(nx, dx)[None, :]; l = 2 * np.pi * np.fft.fftfreq(ny, dy)[:, None]
    sig = U * k + V * l
    cw, hw = _cw_hw(T)
    s2 = np.where(np.abs(sig) < 1e-12, 1e-12, sig) ** 2
    mm = (Nm ** 2 - s2) / s2 * (k ** 2 + l ** 2)
    m = np.where(mm >= 0, np.sign(sig) * np.sqrt(np.abs(mm)), 1j * np.sqrt(np.abs(mm)))
    P = cw * 1j * sig * np.fft.fft2(h) / ((1 - 1j * m * hw) * (1 + 1j * sig * tau_c) * (1 + 1j * sig * tau_f))
    P[0, 0] = 0
    return np.real(np.fft.ifft2(P)) * 3600.0                             # kg m^-2 s^-1 -> mm/h


def oro_field(z, lat, lon, Uf, Vf, Tf=None, core=2.0, pad=0.75):
    """orographic precipitation (mm/h) on the fine grid (z on lat/lon ascending, regular). Uf, Vf, Tf: callables
    (lat, lon) -> wind (m/s) and temperature (K) of the coarse model at that point (e.g. bilinear on 0.25°)."""
    st = float(lat[1] - lat[0]); n = len(lat); m_ = len(lon)
    nc = int(round(core / st)); npd = int(round(pad / st)); w = nc + 2 * npd
    acc = np.zeros(z.shape, np.float32); wsum = np.zeros(z.shape, np.float32)
    # cosine bump over the core with half-width overlap (stride = core/2) so the weights sum smoothly
    b1 = np.sin(np.linspace(0, np.pi, nc + 2)[1:-1]) ** 2
    bump = np.outer(b1, b1).astype(np.float32)
    taper = np.ones(w); r = np.hanning(2 * npd + 2)[1:-1]; taper[:npd] = r[:npd]; taper[-npd:] = r[npd:]
    tap2 = np.outer(taper, taper)
    for i0 in range(-nc // 2, n, nc // 2):
        for j0 in range(-nc // 2, m_, nc // 2):
            ia, ib = max(0, i0), min(n, i0 + nc); ja, jb = max(0, j0), min(m_, j0 + nc)
            if ia >= ib or ja >= jb: continue
            # tile with padding (edge-replicated outside the domain)
            ii = np.clip(np.arange(i0 - npd, i0 + nc + npd), 0, n - 1); jj = np.clip(np.arange(j0 - npd, j0 + nc + npd), 0, m_ - 1)
            h = z[np.ix_(ii, jj)].astype(np.float64)
            if h.max() < 80: continue                                     # flat or sea: no orographic signal
            la_c = lat[min(n - 1, max(0, i0 + nc // 2))]; lo_c = lon[min(m_ - 1, max(0, j0 + nc // 2))]
            U, V = float(Uf(la_c, lo_c)), float(Vf(la_c, lo_c))
            if not np.isfinite(U + V) or U * U + V * V < 1.0: continue
            T = float(Tf(la_c, lo_c)) if Tf else 278.0
            dy = st * 111320.0; dx = dy * np.cos(np.radians(la_c))
            hm = h.mean(); P = lt_tile((h - hm) * tap2, dx, dy, U, V, T)
            sub = P[npd + (ia - i0):npd + (ib - i0), npd + (ja - j0):npd + (jb - j0)]
            wb = bump[ia - i0:ib - i0, ja - j0:jb - j0]
            acc[ia:ib, ja:jb] += sub * wb; wsum[ia:ib, ja:jb] += wb
    return np.where(wsum > 0, acc / np.maximum(wsum, 1e-6), 0).astype(np.float32)


def refine(Pc, clat, clon, z, lat, lon, Po, lo=0.3, hi=3.0):
    """redistribute the coarse model precipitation Pc (mm/h on clat/clon) on the fine grid using the orographic field Po:
    fine = coarse(upscaled) × (Pc_up + Po)+ / blockmean((Pc_up + Po)+). Totals per coarse cell are kept."""
    from scipy.ndimage import map_coordinates, uniform_filter
    fi = (lat - clat[0]) / (clat[1] - clat[0]); fj = (lon - clon[0]) / (clon[1] - clon[0])
    I, J = np.meshgrid(fi, fj, indexing='ij')
    Pu = map_coordinates(np.nan_to_num(Pc), [I, J], order=1, mode='nearest').astype(np.float32)
    L = np.maximum(Pu + Po, 0)
    k = max(1, int(round((clat[1] - clat[0]) / (lat[1] - lat[0]))))
    Lc = uniform_filter(L, k, mode='nearest'); Lc = uniform_filter(Lc, k, mode='nearest')    # smooth "cell mean" without blocky edges
    r = np.clip(L / np.maximum(Lc, 1e-3), lo, hi)
    return np.where(Pu > 0.02, Pu * r, Pu).astype(np.float32)
