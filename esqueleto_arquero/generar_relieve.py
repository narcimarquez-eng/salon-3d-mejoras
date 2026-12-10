"""Relieve cerrado del esqueleto arquero desde la hoja de 7 vistas y su mapa de profundidad."""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = 3
E = 0.0035
CX, CB, CY = 258, 1269, 887
SUELO = 621
F0, F1 = 105, 410         # frente (sin el arco)
B0, B1 = 1118, 1420       # espalda
P0, P1 = 785, 965         # perfil derecho (mira a la derecha)

im = np.asarray(Image.open('orig.jpg').convert('RGB')).astype(int)
dep = np.asarray(Image.open('prof.jpg').convert('L')).astype(float)
dep = ndi.median_filter(dep, 5)
dep0 = np.asarray(Image.open('prof.jpg').convert('L')).astype(float)
# la silueta sale de la profundidad (fondo negro): el cráneo es casi blanco en la foto
mask = (dep0 > 30) & ((765 - im.sum(2)) > 20)
mask = ndi.binary_opening(mask, iterations=1)
mask = ndi.binary_fill_holes(mask)
H, W = mask.shape
mi = ndi.binary_erosion(mask, iterations=3).astype(float)
num = ndi.uniform_filter(dep * mi, 9)
den = ndi.uniform_filter(mi, 9)
# piezas finas (costillas, dedos) se quedan sin interior al erosionar: media cercana de la silueta
mm = mask.astype(float)
dep_fino = ndi.gaussian_filter(dep * mm, 4) / np.maximum(ndi.gaussian_filter(mm, 4), 1e-6)
dep_in = np.where(den > 0.05, num / np.maximum(den, 1e-6), dep_fino)
dep = np.where(mi > 0, dep, dep_in)

cols = np.arange(W)[None, :]; rows = np.arange(H)[:, None]
# El carcaj va como pieza aparte: se borra de la profundidad de la espalda (banda alrededor de
# su eje) y se rellena con el cuerpo de alrededor
QA = np.array([1322.0, 145.0]); QB = np.array([1227.0, 290.0])
u = (QB - QA) / np.linalg.norm(QB - QA)
tq = (cols - QA[0]) * u[0] + (rows - QA[1]) * u[1]
pq = np.abs(-(cols - QA[0]) * u[1] + (rows - QA[1]) * u[0])
banda = (pq < 30) & (tq > -110) & (tq < np.linalg.norm(QB - QA) + 12) & (cols > 1150) & (cols < 1420)
cerca = mask & ~banda & (cols > 1110) & (cols < 1425)
num = ndi.gaussian_filter(dep * cerca, 12); den = ndi.gaussian_filter(cerca.astype(float), 12)
dep = np.where(banda & mask, num / np.maximum(den, 1e-6), dep)
# las flechas que asoman por encima de la espalda se quitan de la silueta de detrás
mask_b = mask & ~(banda & (rows < 150))
fr = np.zeros_like(mask); fr[:, F0:F1] = mask[:, F0:F1]
bk = np.zeros_like(mask); bk[:, B0:B1] = mask_b[:, B0:B1]
lab, n = ndi.label(fr)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
cuerpo = lab == (int(np.argmax(tam)) + 1)
cuerpo = ndi.binary_fill_holes(cuerpo)
# las flechas del carcaj que asoman por el hombro van en la pieza del carcaj
cuerpo[:142, :212] = False
# la mano derecha va aparte (puño cerrado sobre el arco)
cuerpo[335:408, :160] = False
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
    if not (50 < r < 305):          # filas del carcaj en el perfil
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
off_b[50:305] = np.linspace(off_b[49], off_b[305], 255)   # filas del carcaj en el perfil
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

# límite de cada fila: la silueta del perfil (nada sale por delante ni por detrás de ella)
EXT = np.full((H, 2), np.nan)
for r in range(H):
    e = perfil_ext(r)
    if e is not None:
        EXT[r] = e

# grosor local de cada pieza (radio de su sección): brazos, piernas, dedos y huesos finos
radio_loc = ndi.maximum_filter(dist, size=9)
FINO = 9.0     # px: por debajo, la pieza es un hueso o un dedo y su sección es redonda

def nodo(r, c, borde):
    yf, yb = YF[r, c], YB[r, c]
    if np.isfinite(EXT[r, 0]):
        yf = min(max(yf, EXT[r, 0] - 0.01), EXT[r, 1] - 0.02)
        yb = min(max(yb, EXT[r, 0] + 0.02), EXT[r, 1] + 0.01)
        if yb < yf + 0.01:
            yb = yf + 0.01
    tmax = 1.25 * ancho_loc[r, c] * E
    if yb - yf > 2 * tmax:
        yb = yf + 2 * tmax
    mid = (yf + yb) / 2
    t = max((yb - yf) / 2, MIN_T / 2)
    d = min(max(0.0, dist[r, c] - 2.0), R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    t = t * max(f, 0.08)
    Wl = radio_loc[r, c]
    if Wl < FINO + 3:
        # sección redonda (tubo): el grueso es el ancho que se ve de frente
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
            if limite is not None and np.isfinite(limite[r, 0]):
                mid = min(max(mid, limite[r, 0] - 0.01 + t), limite[r, 1] + 0.01 - t)
            v[0], v[1] = mid - t, mid + t
    out = []
    for r, c0, cs in filas:
        out.append([r, c0, len(cs)] + [int(round(nodos[(r, c)][0] * 1000)) for c in cs]
                   + [int(round(nodos[(r, c)][1] * 1000)) for c in cs])
    AJ.append(ajustes)
    return out

# Brazo izquierdo (a la derecha en la foto) aparte: el corte pasa bajo la hombrera, que se queda en
# el cuerpo; el cuerpo se queda 8 px más para que se solapen
corte = np.interp(np.arange(H), [190, 210], [370, 328])
brazo = cuerpo & (cols >= corte[:, None]) & (rows < 420)
lab, n = ndi.label(brazo)
brazo = lab == lab[240, 350]
# Brazo derecho (el del arco): el hueso sale del hombro por fuera de las costillas
corte_d = np.full(H, 190.0)
brazo_d = cuerpo & (cols <= corte_d[:, None]) & (rows < 420)
lab, n = ndi.label(brazo_d)
brazo_d = lab == lab[230, 168]
tronco = cuerpo & ~(brazo & (cols >= corte[:, None] + 8)) & ~(brazo_d & (cols <= corte_d[:, None] - 8))
# --- Caja torácica hueca: en la profundidad, entre las costillas hay negro (se ve a través).
# Se hace con dos capas finas, las costillas de delante (gris del frente) y las de detrás (gris
# de la espalda), con los huecos de verdad; los lados y el resto del tronco siguen macizos.
valido = dep0 > 30
dl = ndi.gaussian_filter(dep0 * valido, 1.5) / np.maximum(ndi.gaussian_filter(valido.astype(float), 1.5), 1e-6)
jaula = cuerpo & (rows >= 158) & (rows <= 298) & (cols >= 196) & (cols <= 322)
jaula &= ~((rows < 214) & (cols > 286))          # la hombrera se queda maciza
jaula &= ndi.distance_transform_edt(cuerpo) > 5  # el borde de fuera, macizo (lados de la jaula)
bxs = np.clip(CB - (cols - CX), 0, W - 1) + 0 * rows
# hueco = negro, o mucho más hondo que las costillas de alrededor (se ve lo de detrás)
hondo = dl < ndi.maximum_filter(dl, 13) - 38
hueco_f = jaula & (~valido | hondo)
hueco_b = jaula & ~banda[rows + 0 * cols, bxs] & (~valido | hondo)[rows + 0 * cols, bxs]
capa_f = ndi.binary_opening(ndi.binary_closing(jaula & ~hueco_f))
capa_b = ndi.binary_opening(ndi.binary_closing(jaula & ~hueco_b))
print('# jaula px', int(jaula.sum()), 'huecos delante', int(hueco_f.sum()), 'detras', int(hueco_b.sum()), file=sys.stderr)
YFL = kf * dl + cf + off_f[:, None]
YBL = kb * dl[rows + 0 * cols, bxs] + cb + off_b[:, None]
def nodo_capa(capa, delante):
    dc = ndi.distance_transform_edt(capa)
    rc = ndi.maximum_filter(dc, size=7)
    def fn(r, c, borde):
        Wl = max(rc[r, c], 1.0); d = min(max(dc[r, c] - 0.5, 0.0), Wl)
        t = min(max(np.sqrt(max(0.0, d * (2 * Wl - d))) * E, 0.003), 0.016)
        if delante:
            y = YFL[r, c]
            if np.isfinite(EXT[r, 0]):
                y = min(max(y, EXT[r, 0] - 0.01), EXT[r, 1] - 0.05)
            return y, y + 2 * t
        # la capa de detrás nunca por delante de la de delante ni fuera del perfil
        y = max(YBL[r, c], YFL[r, c] + 0.06)
        if np.isfinite(EXT[r, 1]):
            y = max(min(y, EXT[r, 1] + 0.01), EXT[r, 0] + 0.05)
        return y - 2 * t, y
    return fn
# el tronco se queda 4 px dentro de la jaula para que las capas solapen con él (sin grieta)
tronco = tronco & ~ndi.binary_erosion(jaula, iterations=4)
jf = rejilla(capa_f, nodo_capa(capa_f, True), 2, completa=capa_f | (cuerpo & ~jaula))
jb = rejilla(capa_b, nodo_capa(capa_b, False), 2, completa=capa_b | (cuerpo & ~jaula))
AJ_J = AJ[-2:]; del AJ[-2:]
cu = rejilla(tronco, nodo, completa=cuerpo, limite=EXT)
br = rejilla(brazo, nodo, completa=cuerpo, limite=EXT)
brd = rejilla(brazo_d, nodo, completa=cuerpo, limite=EXT)
print('# nodos tronco', sum(x[2] for x in cu), 'brazo', sum(x[2] for x in br), 'brazo d', sum(x[2] for x in brd), file=sys.stderr)
print('# nodos', sum(x[2] for x in cu), file=sys.stderr)
s = 'REL_CUERPO = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in cu) + ']\n'
s += 'REL_BRAZO_D = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in brd) + ']\n'
s += 'REL_BRAZO_I = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in br) + ']\n'
def lista(nombre, filas):
    return nombre + ' = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in filas) + ']\n'
s += lista('REL_JAULA_F', jf) + lista('REL_JAULA_B', jb) + lista('AJ_JAULA_F', AJ_J[0]) + lista('AJ_JAULA_B', AJ_J[1])
s += lista('AJ_CUERPO', AJ[0]) + lista('AJ_BRAZO_I', AJ[1]) + lista('AJ_BRAZO_D', AJ[2])
print('# ajustes', [len(a) for a in AJ], file=sys.stderr)
open('datos.py', 'w').write(s)
np.save('cuerpo.npy', cuerpo)

# --- arco (la primera vista, columnas 420-505): relieve plano en su plano, cuerda aparte ---
arco = np.zeros_like(mask)
arco[110:621, 420:506] = mask[110:621, 420:506]
arco[150:588, 420:431] = False          # la cuerda
arco = ndi.binary_opening(arco)
lab, n = ndi.label(arco)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
arco = lab == (int(np.argmax(tam)) + 1)
da = ndi.distance_transform_edt(arco)
wa = ndi.maximum_filter(da, size=9)
def nodo_arco(r, c, borde):
    d = da[r, c]; Wl = max(wa[r, c], 1.0)
    t = np.sqrt(max(0.0, d * (2 * Wl - d))) * E * 0.8
    t = min(max(t, 0.002), 0.016)
    if borde:
        t = 0.002
    return -t, t
ar = rejilla(arco, nodo_arco, 3)
print('# nodos arco', sum(x[2] for x in ar), file=sys.stderr)
open('datos.py', 'a').write('REL_ARCO = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in ar) + ']\n')
np.save('brazos.npy', np.stack([brazo, brazo_d, tronco, capa_f, capa_b]))
