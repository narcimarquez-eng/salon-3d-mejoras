"""Relieve cerrado del robot alado desde la hoja de 7 vistas y su mapa de profundidad."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = 3
E = 0.0035
CX, CB, CY = 258, 1269, 900.1
SUELO = 621
F0, F1 = 105, 410         # frente
B0, B1 = 1118, 1420       # espalda
P0, P1 = 795, 968         # perfil derecho (mira a la derecha)
A0, A1 = 140, 345         # filas de las alas en el perfil

im = np.asarray(Image.open('orig.jpg').convert('RGB')).astype(int)
dep0 = np.asarray(Image.open('prof.jpg').convert('L')).astype(float)
dep = ndi.median_filter(dep0, 5)
dm = ndi.median_filter(dep0, 3)
mask = dep0 > 30
mask = ndi.binary_opening(mask, iterations=1)
mask = ndi.binary_fill_holes(mask)
H, W = mask.shape
cols = np.arange(W)[None, :]; rows = np.arange(H)[:, None]

# Alas y mochila: de frente asoman detrás de los brazos (mucho más hondas que el cuerpo);
# de espaldas están mucho más cerca que la espalda. Van como pieza aparte.
ala_f = mask & (dm < 128) & (rows > 150) & (rows < 345) & (cols > F0) & (cols < F1)
ala_f = ndi.binary_dilation(ndi.binary_opening(ala_f), iterations=1) & mask
ala_b = mask & (dm > 183) & (rows > 130) & (rows < 345) & (cols > B0) & (cols < B1)
ala_b = ndi.binary_fill_holes(ndi.binary_closing(ndi.binary_opening(ala_b), iterations=2))
lab, n = ndi.label(ala_b)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
ala_b = np.isin(lab, [i + 1 for i in range(n) if tam[i] > 200])

mi = ndi.binary_erosion(mask & ~ala_f & ~ala_b, iterations=3).astype(float)
num = ndi.uniform_filter(dep * mi, 9)
den = ndi.uniform_filter(mi, 9)
mm = (mask & ~ala_f & ~ala_b).astype(float)
dep_fino = ndi.gaussian_filter(dep * mm, 4) / np.maximum(ndi.gaussian_filter(mm, 4), 1e-6)
dep_in = np.where(den > 0.05, num / np.maximum(den, 1e-6), dep_fino)
dep = np.where(mi > 0, dep, dep_in)
# la espalda debajo de las alas se rellena con el cuerpo de alrededor
cerca = mask & ~ala_b & (cols > B0) & (cols < B1)
lleno = np.zeros_like(mask)
for sg in (6, 12, 24, 48):
    num = ndi.gaussian_filter(dep * cerca, sg); den = ndi.gaussian_filter(cerca.astype(float), sg)
    nuevo = ala_b & ~lleno & (den > 0.05)
    dep = np.where(nuevo, num / np.maximum(den, 1e-6), dep)
    lleno |= nuevo
fr = np.zeros_like(mask); fr[:, F0:F1] = (mask & ~ala_f)[:, F0:F1]
bk = np.zeros_like(mask); bk[:, B0:B1] = mask[:, B0:B1]
lab, n = ndi.label(ndi.binary_opening(fr))
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
cuerpo = lab == (int(np.argmax(tam)) + 1)
cuerpo = ndi.binary_fill_holes(cuerpo)
cuerpo = ndi.binary_opening(cuerpo)

def perfil_ext(r):
    xs = np.where(mask[r, P0:P1])[0]
    if len(xs) < 4:
        return None
    return -(xs.max() + P0 - CY) * E, -(xs.min() + P0 - CY) * E

# límite de cada fila: la silueta del perfil; en las filas de las alas, la espalda del cuerpo
# se interpola entre arriba y abajo de ellas (el perfil incluye las alas)
EXT = np.full((H, 2), np.nan)
for r in range(H):
    e = perfil_ext(r)
    if e is not None:
        EXT[r] = e
EXT_ALAS = EXT.copy()
for r in range(A0, A1):
    t = (r - A0) / (A1 - A0)
    EXT[r, 1] = min(EXT[r, 1], (1 - t) * EXT[A0, 1] + t * EXT[A1, 1] + 0.05 + 0.06 * np.sin(np.pi * t))

F, B = [], []
for r in range(60, 615, 3):
    if not np.isfinite(EXT[r, 0]):
        continue
    gf = dep[r, F0:F1][cuerpo[r, F0:F1]]
    gb = dep[r, B0:B1][bk[r, B0:B1] & ~ala_b[r, B0:B1]]
    if len(gf) < 5 or len(gb) < 5:
        continue
    F.append((np.percentile(gf, 98), EXT[r, 0]))
    if not (A0 - 10 < r < A1 + 10):
        B.append((np.percentile(gb, 98), EXT[r, 1]))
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
    rf = YF[r][cuerpo[r]]; rb = YB[r][cuerpo[r]]
    if not np.isfinite(EXT[r, 0]) or len(rf) < 5:
        continue
    if np.isfinite(rf).sum() > 4:
        off_f[r] = np.clip(EXT[r, 0] - np.nanpercentile(rf, 2), -0.06, 0.06)
    if np.isfinite(rb).sum() > 4:
        off_b[r] = np.clip(EXT[r, 1] - np.nanpercentile(rb, 98), -0.06, 0.06)
off_f = ndi.uniform_filter1d(ndi.median_filter(off_f, 31), 15)
off_b[A0 - 10:A1 + 10] = np.linspace(off_b[A0 - 11], off_b[A1 + 10], A1 - A0 + 20)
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
radio_loc = ndi.maximum_filter(dist, size=9)
FINO = 9.0
BOTAS = 545      # fila donde empiezan las botas

def nodo(r, c, borde):
    yf, yb = YF[r, c], YB[r, c]
    if np.isfinite(EXT[r, 0]):
        yf = min(max(yf, EXT[r, 0] - 0.01), EXT[r, 1] - 0.02)
        yb = min(max(yb, EXT[r, 0] + 0.02), EXT[r, 1] + 0.01)
        if yb < yf + 0.01:
            yb = yf + 0.01
    bota = r >= BOTAS
    tmax = 1.25 * ancho_loc[r, c] * E
    if yb - yf > 2 * tmax and not bota:
        yb = yf + 2 * tmax
    if bota and np.isfinite(EXT[r, 0]):
        # botas: largas de punta a talón; el perfil manda (la profundidad de frente no lo ve)
        yf = min(yf, EXT[r, 0] + 0.01); yb = max(yb, EXT[r, 1] - 0.01)
    mid = (yf + yb) / 2
    t = max((yb - yf) / 2, MIN_T / 2)
    d = min(max(0.0, dist[r, c] - 2.0), 6.0 if bota else R) / ((6.0 if bota else R) / R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    t = t * max(f, 0.08)
    Wl = radio_loc[r, c]
    if Wl < FINO + 3:
        dd = min(max(dist[r, c] - 0.5, 0.0), Wl)
        t_red = np.sqrt(max(0.0, dd * (2 * Wl - dd))) * E
        a = min(1.0, max(0.0, (FINO + 3 - Wl) / 3.0))
        t = (1 - a) * t + a * max(t_red, 0.003)
        return mid - t, mid + t
    if borde:
        t = 0.004
    return mid - t, mid + t

AJ = []
def rejilla(m, fn, P=PASO, completa=None, limite=None):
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
            if limite is not None and np.isfinite(limite[r, 0]):
                mid = min(max(mid, limite[r, 0] - 0.01 + t), limite[r, 1] + 0.01 - t)
            v[0], v[1] = mid - t, mid + t
    out = []
    for r, c0, cs in filas:
        out.append([r, c0, len(cs)] + [int(round(nodos[(r, c)][0] * 1000)) for c in cs]
                   + [int(round(nodos[(r, c)][1] * 1000)) for c in cs])
    AJ.append(ajustes)
    return out

# Brazos aparte: bajo la capa (derecho del personaje = izquierda de la foto) y bajo la hombrera
CORTE_D, CORTE_I, FILA_HOMBRO = 182, 335, 238
brazo_d = cuerpo & (cols <= CORTE_D) & (rows >= FILA_HOMBRO) & (rows < 420)
lab, n = ndi.label(brazo_d)
brazo_d = lab == np.bincount(lab[lab > 0]).argmax() if n else brazo_d
brazo = cuerpo & (cols >= CORTE_I) & (rows >= FILA_HOMBRO - 20) & (rows < 420)
lab, n = ndi.label(brazo)
brazo = lab == np.bincount(lab[lab > 0]).argmax() if n else brazo
tronco = cuerpo & ~(brazo & (cols >= CORTE_I + 8)) & ~(brazo_d & (cols <= CORTE_D - 8))
cu = rejilla(tronco, nodo, completa=cuerpo, limite=EXT)
br = rejilla(brazo, nodo, completa=cuerpo, limite=EXT)
brd = rejilla(brazo_d, nodo, completa=cuerpo, limite=EXT)
print('# nodos tronco', sum(x[2] for x in cu), 'brazo i', sum(x[2] for x in br), 'brazo d', sum(x[2] for x in brd), file=sys.stderr)

# --- Alas y mochila desde la espalda: delante y detrás en coordenadas del frente (espejo) ---
alas = np.zeros_like(mask)
yy, xx = np.where(ala_b)
fx = CX + (CB - xx)
ok = (fx >= 0) & (fx < W)
alas[yy[ok], fx[ok]] = True
alas = ndi.binary_closing(alas) & ~np.zeros_like(alas)
YA = np.full((H, W), np.nan)
YA[yy[ok], fx[ok]] = kb * dm[yy[ok], xx[ok]] + cb + off_b[yy[ok]]
da = ndi.distance_transform_edt(alas)
# grosor: membranas y varillas finas; la mochila (centro) más gruesa
espesor = np.clip(da * E * 0.6, 0.004, 0.022)
centro = (np.abs(cols - CX) < 34) + np.zeros((H, 1), bool)
espesor = np.where(centro, np.clip(da * E * 1.4, 0.006, 0.07), espesor)
idx = ndi.distance_transform_edt(~np.isfinite(YA), return_distances=False, return_indices=True)
YA = YA[idx[0], idx[1]]
def nodo_ala(r, c, borde):
    yb = YA[r, c]
    if np.isfinite(EXT_ALAS[r, 1]):
        yb = min(yb, EXT_ALAS[r, 1] + 0.01)
    t = 0.004 if borde else espesor[r, c]
    ya = yb - 2 * t
    if centro[r, c] and cuerpo[r, c] and np.isfinite(YB[r, c]):
        # la mochila llega hasta la espalda (de perfil no queda hueco entre alas y cuerpo)
        ya = min(ya, YB[r, c] - 0.015)
    return ya, yb
al = rejilla(alas, nodo_ala, 2, limite=EXT_ALAS)
print('# nodos alas', sum(x[2] for x in al), file=sys.stderr)

def lista(nombre, filas):
    return nombre + ' = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in filas) + ']\n'
s = lista('REL_CUERPO', cu) + lista('REL_BRAZO_D', brd) + lista('REL_BRAZO_I', br) + lista('REL_ALAS', al)
s += lista('AJ_CUERPO', AJ[0]) + lista('AJ_BRAZO_I', AJ[1]) + lista('AJ_BRAZO_D', AJ[2]) + lista('AJ_ALAS', AJ[3])
open('datos.py', 'w').write(s)
np.save('partes.npy', np.stack([tronco, brazo, brazo_d, alas, ala_f]))
