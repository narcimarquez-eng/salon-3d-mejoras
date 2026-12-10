"""Relieve cerrado del esqueleto guerrero desde la hoja de fotos y su mapa de profundidad."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = 3
E = 0.0035
CX, CB, CY = 258, 1804, 1275
SUELO = 621
F0, F1 = 100, 411         # frente (sin la espada)
B0, B1 = 1648, 1960       # espalda
P0, P1 = 1212, 1352       # perfil derecho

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

cols = np.arange(W)[None, :]; rows = np.arange(H)[:, None]
fr = np.zeros_like(mask); fr[:, F0:F1] = mask[:, F0:F1]
bk = np.zeros_like(mask); bk[:, B0:B1] = mask[:, B0:B1]
lab, n = ndi.label(fr)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
cuerpo = lab == (int(np.argmax(tam)) + 1)
cuerpo = ndi.binary_fill_holes(cuerpo)
# la mano derecha va aparte (puño cerrado sobre la empuñadura de la espada)
cuerpo[338:416, :152] = False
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
    F.append((np.percentile(gf, 98), ext[0]))
    B.append((np.percentile(gb, 98), ext[1]))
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

AJ = []
def rejilla(m, fn, P=PASO, completa=None):
    if completa is None:
        completa = m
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
                            if rr < 0 or rr >= H or cc < 0 or cc >= W or not completa[rr, cc]:
                                borde = True
                    a, b = fn(r, c, borde)
                    nodos[(r, c)] = [a, b, borde]; cs.append(c); c += P
                filas.append((r, c0, cs))
            else:
                c += 1
    _, ii = ndi.distance_transform_edt(completa, return_indices=True)
    ajustes = []
    for (r, c), v in nodos.items():
        if not v[2]:
            continue
        # el nodo del borde se lleva al contorno exacto de la foto (precisión de 1 px)
        qr, qc = ii[0][r, c], ii[1][r, c]
        vr, vc = qr - r, qc - c
        d = (vr * vr + vc * vc) ** 0.5
        if 0 < d <= 1.6 * P:
            k = min(d - 0.5, 0.9 * P) / d
            ajustes.append([r, c, int(round(vc * k * 10)), int(round(vr * k * 10))])
        mids = []
        for k in (1, 2, 3):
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
    AJ.append(ajustes)
    return out

# Brazo izquierdo (a la derecha en la foto) aparte: corte en diagonal de la axila (326, 240) a la
# hombrera (345, 160): la hombrera se queda en el cuerpo; el cuerpo se queda 8 px más (solape)
corte = np.interp(np.arange(H), [160, 240], [345, 326])
brazo = cuerpo & (cols >= corte[:, None]) & (rows < 430)
lab, n = ndi.label(brazo)
brazo = lab == lab[300, 377]
# Brazo derecho (el de la espada), con el corte reflejado: de la axila (190, 240) a la hombrera (171, 160)
corte_d = np.interp(np.arange(H), [160, 240], [171, 190])
brazo_d = cuerpo & (cols <= corte_d[:, None]) & (rows < 430)
lab, n = ndi.label(brazo_d)
brazo_d = lab == lab[300, 138]
tronco = cuerpo & ~(brazo & (cols >= corte[:, None] + 8)) & ~(brazo_d & (cols <= corte_d[:, None] - 8))
cu = rejilla(tronco, nodo, completa=cuerpo)
br = rejilla(brazo, nodo, completa=cuerpo)
brd = rejilla(brazo_d, nodo, completa=cuerpo)
print('# nodos tronco', sum(x[2] for x in cu), 'brazo', sum(x[2] for x in br), 'brazo d', sum(x[2] for x in brd), file=sys.stderr)
print('# nodos', sum(x[2] for x in cu), file=sys.stderr)
s = 'REL_CUERPO = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in cu) + ']\n'
s += 'REL_BRAZO_D = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in brd) + ']\n'
s += 'REL_BRAZO_I = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in br) + ']\n'
def lista(nombre, filas):
    return nombre + ' = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in filas) + ']\n'
s += lista('AJ_CUERPO', AJ[0]) + lista('AJ_BRAZO_I', AJ[1]) + lista('AJ_BRAZO_D', AJ[2])
print('# ajustes', [len(a) for a in AJ], file=sys.stderr)
open('datos.py', 'w').write(s)
np.save('cuerpo.npy', cuerpo)

# --- espada (primera vista, columnas 414-504): relieve plano en su plano ---
esp = np.zeros_like(mask)
esp[205:621, 412:506] = mask[205:621, 412:506]
esp = ndi.binary_opening(esp)
lab, n = ndi.label(esp)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
esp = lab == (int(np.argmax(tam)) + 1)
da = ndi.distance_transform_edt(esp)
wa = ndi.maximum_filter(da, size=7)
def nodo_esp(r, c, borde):
    d = da[r, c]; Wl = max(wa[r, c], 1.0)
    t = np.sqrt(max(0.0, d * (2 * Wl - d))) * E * 0.5
    t = min(max(t, 0.002), 0.012)
    if 312 < r:            # hoja: plana, con filo
        t = min(t, 0.006)
    if borde:
        t = 0.0015
    return -t, t
es = rejilla(esp, nodo_esp, 3)
print('# nodos espada', sum(x[2] for x in es), file=sys.stderr)
open('datos.py', 'a').write('REL_ESPADA = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in es) + ']\n')
