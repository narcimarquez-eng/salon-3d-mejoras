"""Relieve cerrado del orco arquero desde la hoja de fotos y su mapa de profundidad."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = 5
E = 0.0035
CX, CB, CY = 257, 1803, 1270
SUELO = 621
F0, F1 = 96, 422          # frente (sin el arco)
B0, B1 = 1641, 1966       # espalda
P0, P1 = 1150, 1350       # perfil derecho

im = np.asarray(Image.open('orig.jpg').convert('RGB')).astype(int)
dep = np.asarray(Image.open('prof.jpg').convert('L')).astype(float)
dep = ndi.median_filter(dep, 5)
mask = ((765 - im.sum(2)) > 150) & (dep > 25)
mask = ndi.binary_opening(mask, iterations=1)
mask = ndi.binary_fill_holes(mask)
H, W = mask.shape
mi = ndi.binary_erosion(mask, iterations=3).astype(float)
num = ndi.uniform_filter(dep * mi, 9)
den = ndi.uniform_filter(mi, 9)
dep_in = np.where(den > 0.05, num / np.maximum(den, 1e-6), ndi.maximum_filter(dep, 9))
dep = np.where(mi > 0, dep, dep_in)

fr = np.zeros_like(mask); fr[:, F0:F1] = mask[:, F0:F1]
bk = np.zeros_like(mask); bk[:, B0:B1] = mask[:, B0:B1]
lab, n = ndi.label(fr)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
cuerpo = lab == (int(np.argmax(tam)) + 1)
cuerpo = ndi.binary_fill_holes(cuerpo)
# la mano derecha va aparte (puño cerrado sobre el arco)
cuerpo[342:416, :152] = False
cuerpo = ndi.binary_opening(cuerpo)

def perfil_ext(r):
    xs = np.where(mask[r, P0:P1])[0]
    if len(xs) < 4:
        return None
    return -(xs.max() + P0 - CY) * E, -(xs.min() + P0 - CY) * E

# --- calibración global gris -> metros contra la silueta del perfil ---
F, B = [], []
for r in range(60, 615, 3):
    ext = perfil_ext(r)
    if ext is None:
        continue
    gf = dep[r, F0:F1][cuerpo[r, F0:F1]]
    gb = dep[r, B0:B1][bk[r, B0:B1]]
    if len(gf) < 5 or len(gb) < 5:
        continue
    F.append((np.percentile(gf, 98), ext[0])); B.append((np.percentile(gb, 98), ext[1]))
F = np.array(F); B = np.array(B)
kf, cf = np.polyfit(F[:, 0], F[:, 1], 1)
kb, cb = np.polyfit(B[:, 0], B[:, 1], 1)
print('# delante y = %.5f*g + %.4f   detras y = %.5f*g + %.4f' % (kf, cf, kb, cb), file=sys.stderr)

YF = np.full((H, W), np.nan); YB = np.full((H, W), np.nan)
ys, xs = np.where(cuerpo)
YF[ys, xs] = kf * dep[ys, xs] + cf
bx = CB - (xs - CX)
okb = (bx >= 0) & (bx < W)
gb = np.full(len(xs), np.nan)
gb[okb] = np.where(bk[ys[okb], bx[okb]], dep[ys[okb], bx[okb]], np.nan)
YB[ys, xs] = kb * gb + cb

off_f = np.zeros(H); off_b = np.zeros(H)
for r in range(H):
    ext = perfil_ext(r)
    rf = YF[r][cuerpo[r]]; rb = YB[r][cuerpo[r]]
    if ext is None or len(rf) < 5:
        continue
    if np.isfinite(rf).sum() > 4:
        off_f[r] = np.clip(ext[0] - np.nanpercentile(rf, 2), -0.06, 0.06)
    if np.isfinite(rb).sum() > 4:
        off_b[r] = np.clip(ext[1] - np.nanpercentile(rb, 98), -0.06, 0.06)
off_f = ndi.uniform_filter1d(ndi.median_filter(off_f, 31), 15)
off_b = ndi.uniform_filter1d(ndi.median_filter(off_b, 31), 15)
YF += off_f[:, None]; YB += off_b[:, None]
inval = cuerpo & ~np.isfinite(YB)
if inval.any():
    valid = cuerpo & np.isfinite(YB)
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    YB[inval] = YB[idx[0][inval], idx[1][inval]]

dist = ndi.distance_transform_edt(cuerpo)
ancho_loc = ndi.maximum_filter(dist, size=31)
R = 14.0
MIN_T = 0.035

def nodo(r, c, borde):
    yf, yb = YF[r, c], YB[r, c]
    tmax = 1.25 * ancho_loc[r, c] * E
    if yb - yf > 2 * tmax:
        yb = yf + 2 * tmax
    mid = (yf + yb) / 2
    t = max((yb - yf) / 2, MIN_T / 2)
    d = min(max(0.0, dist[r, c] - 2.0), R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    t = t * max(f, 0.08)
    if borde:
        t = 0.004
    return mid - t, mid + t

def rejilla(m, fn, P=PASO):
    nodos = {}; filas = []
    for r in range(1, H, P):
        c = 0
        while c < W:
            if m[r, c] and c % P == 0:
                c0 = c; cs = []
                while c < W and m[r, c]:
                    borde = False
                    for dr in (-P, 0, P):
                        for dc in (-P, 0, P):
                            rr, cc = r + dr, c + dc
                            if rr < 0 or rr >= H or cc < 0 or cc >= W or not m[rr, cc]:
                                borde = True
                    a, b = fn(r, c, borde)
                    nodos[(r, c)] = [a, b, borde]; cs.append(c); c += P
                filas.append((r, c0, cs))
            else:
                c += 1
    for (r, c), v in nodos.items():
        if not v[2]:
            continue
        mids = []
        for k in (1, 2):
            for dr in (-k * P, 0, k * P):
                for dc in (-k * P, 0, k * P):
                    w = nodos.get((r + dr, c + dc))
                    if w is not None and not w[2]:
                        mids.append((w[0] + w[1]) / 2)
            if mids:
                break
        if mids:
            mid = float(np.median(mids)); t = (v[1] - v[0]) / 2
            v[0], v[1] = mid - t, mid + t
    out = []
    for r, c0, cs in filas:
        out.append([r, c0, len(cs)] + [int(round(nodos[(r, c)][0] * 1000)) for c in cs]
                   + [int(round(nodos[(r, c)][1] * 1000)) for c in cs])
    return out

cu = rejilla(cuerpo, nodo)
print('# nodos', sum(x[2] for x in cu), file=sys.stderr)
s = 'REL_CUERPO = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in cu) + ']\n'
open('datos.py', 'w').write(s)
np.save('cuerpo.npy', cuerpo)

# --- arco (la primera vista, columnas 423-520): relieve plano en su plano, cuerda aparte ---
arco = np.zeros_like(mask)
arco[110:621, 423:520] = mask[110:621, 423:520]
arco[150:575, 423:431] = False          # la cuerda
arco = ndi.binary_opening(arco)
lab, n = ndi.label(arco)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
arco = lab == (int(np.argmax(tam)) + 1)
da = ndi.distance_transform_edt(arco)
wa = ndi.maximum_filter(da, size=9)
def nodo_arco(r, c, borde):
    d = da[r, c]; Wl = max(wa[r, c], 1.0)
    t = np.sqrt(max(0.0, d * (2 * Wl - d))) * E * 0.8
    t = min(max(t, 0.002), 0.018)
    if borde:
        t = 0.002
    return -t, t
ar = rejilla(arco, nodo_arco, 3)
print('# nodos arco', sum(x[2] for x in ar), file=sys.stderr)
ys_, xs_ = np.where(mask[100:621, 423:432]); print('# cuerda filas', ys_.min() + 100, ys_.max() + 100, file=sys.stderr)
open('datos.py', 'a').write('REL_ARCO = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in ar) + ']\n')
