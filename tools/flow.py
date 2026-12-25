"""Motion of rain and clouds, measured on the last pictures and used to carry them forward (maps "Adesso", radar).
flow():  dense optical flow (OpenCV, DIS) between two pictures: a displacement at every point, with fractions of a pixel. The squares used until 25 December 2026 saw only whole pixels, over 10 degrees at a
         time: near the equator, where clouds move less than one pixel in half an hour, they took the direction of the mid-latitude winds.
mean():  the motion of the last half hour, from several pairs of pictures; the latest weigh more. Tried on 25 December 2026 (13 European radar pictures, 7 of the world): carrying on the change of speed
         as well (acceleration) makes the forecast worse, so slowing down enters only through the latest pictures.
carry(): follows the curved paths of the flow, step by step (rain and clouds turn around a low), not a straight line.
python tools/flow.py  = test"""
import numpy as np, cv2
def _blur(x, s, m=cv2.BORDER_REFLECT): return cv2.GaussianBlur(x, (0, 0), s, borderType=m)
def flow(a, b, minutes, top=2.5, sig=1.5, ss=5, edge=False):
    """pixels per minute (east, south) from a to b (b later): rain as log1p of mm/h, or cloud height with its own top. The raw flow is averaged around with the weight of what is there (edge: of the outlines, for clouds)"""
    a, b = np.nan_to_num(a).astype(np.float32), np.nan_to_num(b).astype(np.float32); q = lambda x: np.clip(_blur(x, sig) / top * 255, 0, 255).astype(np.uint8)
    d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); d.setFinestScale(1); d.setPatchSize(12); d.setPatchStride(4); d.setVariationalRefinementIterations(5); f = d.calc(q(a), q(b), None)
    if edge: z = _blur(b, 1); k = np.clip(_blur(np.hypot(cv2.Sobel(z, cv2.CV_32F, 1, 0), cv2.Sobel(z, cv2.CV_32F, 0, 1)), 2), .02 * top / 11, None)
    else: k = _blur(b, 2)
    g = lambda x: _blur(x, ss) + .02 * _far(x, ss * 6); n = np.maximum(g(k), 1e-6); return g(f[..., 0] * k) / n / minutes, g(f[..., 1] * k) / n / minutes
def cap(u, v, top):
    """no faster than top (same unit): beyond it a match is an error, not a motion"""
    k = np.minimum(1, top / np.maximum(np.hypot(u, v), 1e-6)).astype(np.float32); return u * k, v * k
def _far(x, s):      # a wide blur on a grid eight times coarser
    h, w = x.shape; y = cv2.resize(x, (max(4, w // 8), max(4, h // 8)), interpolation=cv2.INTER_AREA); return cv2.resize(_blur(y, s / 8), (w, h), interpolation=cv2.INTER_LINEAR)
def mean(F):
    """several (u, v), oldest first: the last weighs twice the first"""
    w = np.linspace(1, 2, len(F)) if len(F) > 1 else np.ones(1); w = w / w.sum(); return tuple(sum(k * f[i] for k, f in zip(w, F)).astype(np.float32) for i in (0, 1))
def path(shape, U, V, minutes, step=10, start=None):
    """where every point was so many minutes before: rows, columns; start = a path to go on from"""
    yy, xx = (q.copy() for q in start) if start is not None else np.mgrid[0:shape[0], 0:shape[1]].astype(np.float32); U, V = U.astype(np.float32), V.astype(np.float32); n = max(1, int(np.ceil(abs(minutes) / step))); m = minutes / n
    for _ in range(n): u, v = cv2.remap(U, xx, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE), cv2.remap(V, xx, yy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); xx -= m * u; yy -= m * v
    return yy, xx
def carry(F, U, V, minutes, order=1):
    """the field F carried for some minutes (also back in time) along the paths of the flow"""
    yy, xx = path(F.shape, U, V, minutes); return cv2.remap(F.astype(np.float32), xx, yy, cv2.INTER_LINEAR if order else cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
def test():
    ok = []; c = lambda t, x: (ok.append(bool(x)), print('ok ' if x else 'NO ', t)); y, x = np.mgrid[0:400, 0:600].astype(np.float32); r = np.random.default_rng(1); P = [(r.uniform(60, 540), r.uniform(60, 340), r.uniform(8, 20), r.uniform(.6, 2)) for _ in range(40)]
    im = lambda f: np.clip(sum(a * np.exp(-((x - f(p, q)[0]) ** 2 + (y - f(p, q)[1]) ** 2) / 2 / s ** 2) for p, q, s, a in P), 0, 2.5); A = im(lambda p, q: (p, q)); wet = A > .5
    B = im(lambda p, q: (p - .6, q + .3)); u, v = flow(A, B, 30); c(f'a slow drift to the west is not lost ({np.median(u[wet]) * 30:.2f}, {np.median(v[wet]) * 30:.2f} pixels, true -0.6, 0.3)', abs(np.median(u[wet]) * 30 + .6) < .15 and abs(np.median(v[wet]) * 30 - .3) < .15)
    rot = lambda g: (lambda p, q: (300 + (p - 300) * np.cos(g) - (q - 200) * np.sin(g), 200 + (p - 300) * np.sin(g) + (q - 200) * np.cos(g))); u, v = flow(A, im(rot(.06)), 15); F, T = carry(im(rot(.06)), u, v, 120), im(rot(.54)); D = im(rot(.06)); m = (x - 300) ** 2 + (y - 200) ** 2 < 150 ** 2; e = lambda G: float(np.sqrt(((G - T)[m] ** 2).mean()))
    c(f'a turning system goes on turning (error {e(F):.2f}, standing still {e(D):.2f})', e(F) < .55 * e(D)); print(sum(ok), 'su', len(ok)); return all(ok)
if __name__ == '__main__': raise SystemExit(0 if test() else 1)
