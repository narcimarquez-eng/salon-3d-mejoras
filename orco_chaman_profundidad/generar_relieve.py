"""Genera la malla de relieve del chamán a partir del mapa de profundidad.

Salida: datos compactos (texto Python) para pegar en el script del motor.
Rejilla de nodos cada PASO px en la vista de frente. Para cada nodo dentro de la silueta:
  yf = superficie delantera (de la profundidad del frente)
  yb = superficie trasera (de la profundidad de la espalda, en el píxel espejo)
"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = int(sys.argv[1]) if len(sys.argv) > 1 else 5
E = 0.0035
CX, CB, CY = 258, 1803, 1262
SUELO = 621

im = np.asarray(Image.open('orig.jpg').convert('RGB')).astype(int)
dep = np.asarray(Image.open('prof.jpg').convert('L')).astype(float)
dep = ndi.median_filter(dep, 5)
mask = ((765 - im.sum(2)) > 150) & (dep > 25)
mask = ndi.binary_opening(mask, iterations=1)
mask = ndi.binary_fill_holes(mask)

H, W = mask.shape
# En el borde de la silueta el gris se funde con el negro del fondo: se toma la media de los
# píxeles interiores cercanos (máscara erosionada) para que el contorno no salga disparado
mi = ndi.binary_erosion(mask, iterations=3).astype(float)
num = ndi.uniform_filter(dep * mi, 9)
den = ndi.uniform_filter(mi, 9)
dep_in = np.where(den > 0.05, num / np.maximum(den, 1e-6), ndi.maximum_filter(dep, 9))
dep = np.where(mi > 0, dep, dep_in)
fr = np.zeros_like(mask)
fr[:, 30:430] = mask[:, 30:430]
bk = np.zeros_like(mask)
bk[:, 1625:2025] = mask[:, 1625:2025]

# Bastón en el frente: x < 145 fuera de las filas de la mano
cols = np.arange(W)[None, :]
rows = np.arange(H)[:, None]
f2 = fr.copy()
f2[228:293, :145] = False
lab, n = ndi.label(f2)
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
mayor = int(np.argmax(tam)) + 1
baston = f2 & (lab != mayor)
ys_, xs_ = np.where(lab == mayor)
print('# cuerpo x<150 filas', sorted(set(ys_[xs_ < 150]))[:3], sorted(set(ys_[xs_ < 150]))[-3:], file=sys.stderr)
# bajo la mano, el bastón es solo la franja estrecha: el resto a x<145 es mano
cuerpo = fr & ~baston
# el puño derecho va aparte (dedos alrededor de la vara): se quita del relieve
cuerpo[238:303, :119] = False
cuerpo = ndi.binary_opening(cuerpo)

# --- calibración global (calib.py) ---
def yf_de(g):
    return -0.00335 * g + 0.3241

def yb_de(g):
    return 0.00476 * g - 0.6303

# --- corrección por filas con el perfil derecho (cuerpo, sin bastón) ---
def perfil_ext(r):
    seg = mask[r, 1180:1352]
    xs = np.where(seg)[0]
    if len(xs) < 4:
        return None
    return -(xs.max() + 1180 - CY) * E, -(xs.min() + 1180 - CY) * E

YF = np.full((H, W), np.nan)
YB = np.full((H, W), np.nan)
ys, xs = np.where(cuerpo)
YF[ys, xs] = yf_de(dep[ys, xs])
bx = CB - (xs - CX)
okb = (bx >= 0) & (bx < W)
gb = np.zeros(len(xs))
gb[okb] = np.where(bk[ys[okb], bx[okb]], dep[ys[okb], bx[okb]], np.nan)
gb[~okb] = np.nan
YB[ys, xs] = yb_de(gb)

off_f = np.zeros(H)
off_b = np.zeros(H)
for r in range(H):
    ext = perfil_ext(r)
    row_f = YF[r][cuerpo[r]]
    row_b = YB[r][cuerpo[r]]
    if ext is None or len(row_f) < 5:
        continue
    if np.isfinite(row_f).sum() > 4:
        off_f[r] = np.clip(ext[0] - np.nanpercentile(row_f, 2), -0.06, 0.06)
    if np.isfinite(row_b).sum() > 4:
        off_b[r] = np.clip(ext[1] - np.nanpercentile(row_b, 98), -0.06, 0.06)
off_f = ndi.median_filter(off_f, 31)
off_b = ndi.median_filter(off_b, 31)
off_f = ndi.uniform_filter1d(off_f, 15)
off_b = ndi.uniform_filter1d(off_b, 15)
YF += off_f[:, None]
YB += off_b[:, None]

# huecos en la espalda: rellena con el vecino válido más cercano
inval = cuerpo & ~np.isfinite(YB)
if inval.any():
    valid = cuerpo & np.isfinite(YB)
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    YB[inval] = YB[idx[0][inval], idx[1][inval]]

dist = ndi.distance_transform_edt(cuerpo)
# grosor máximo según lo ancha que es la parte (brazos y manos no pueden ser más gruesos que anchos)
ancho_loc = ndi.maximum_filter(dist, size=31)
R = 14.0
MIN_T = 0.035

def nodo_cuerpo(r, c, borde=False):
    yf, yb = YF[r, c], YB[r, c]
    if not np.isfinite(yb):
        yb = yf + 0.1
    tmax = 1.25 * ancho_loc[r, c] * E
    if yb - yf > 2 * tmax:
        yb = yf + 2 * tmax
    mid = (yf + yb) / 2
    # la mano derecha rodea la vara: se lleva hasta ella poco a poco desde la muñeca
    if 222 <= r <= 300 and c < 180:
        w = min(1.0, max(0.0, (180 - c) / 40.0))
        w = w * min(1.0, (r - 222) / 10.0, (300 - r) / 10.0)
        objetivo = -0.45
        mid = mid + (objetivo - mid) * w
        yf = mid - (mid - yf) * (1 - w) - 0.06 * w
        yb = mid + (yb - mid) * (1 - w) + 0.06 * w
    t = max((yb - yf) / 2, MIN_T / 2)
    # canto redondeado que se cierra en el contorno: delante y detrás se juntan, sin pared
    d = min(max(0.0, dist[r, c] - 2.0), R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    if borde:
        f = 0.0
    t = t * max(f, 0.08)
    if borde:
        t = 0.004
    return mid - t, mid + t


# --- bastón: la vara va como tubo en el script; aquí solo la calavera y las plumas ---
# eje de la vara: [fila, columna en el frente, columna en el perfil derecho]
VARA = [[110, 104, 1398], [150, 102, 1393], [200, 105, 1390], [230, 100, 1393], [262, 102, 1389],
        [300, 106, 1384], [400, 112, 1378], [500, 117, 1371], [580, 119, 1368], [621, 122, 1365]]
def vara_en(r, col):
    t = VARA
    if r <= t[0][0]:
        return t[0][col]
    for a, b in zip(t, t[1:]):
        if r <= b[0]:
            u = (r - a[0]) / (b[0] - a[0])
            return a[col] + (b[col] - a[col]) * u
    return t[-1][col]
cabeza_b = baston.copy()
for r in range(H):
    if r >= 140:
        c = vara_en(r, 1)
        cabeza_b[r, int(c - 13):int(c + 14)] = False
cabeza_b[300:, :] = False
cabeza_b = ndi.binary_opening(cabeza_b)
baston = cabeza_b
distb = ndi.distance_transform_edt(baston)
rad_loc = ndi.maximum_filter(distb, size=15)

def nodo_baston(r, c, borde=False):
    d = distb[r, c]
    Wl = max(rad_loc[r, c], 1.0)
    t = np.sqrt(max(0.0, d * (2 * Wl - d))) * E
    t = min(max(t, 0.3 * Wl * E), 0.09 if r < 125 else 0.05)
    if borde:
        t = 0.003
    mid = -(vara_en(r, 2) - CY) * E
    # relieve de la cara de la calavera: lo más claro sale hacia delante
    mid = mid - float(np.clip((dep[r, c] - 215) * 0.0015, -0.03, 0.03))
    return mid - t, mid + t


def rejilla(m, fn, PASO=PASO):
    """Filas: [fila_px, col0_px, n, yf..., yb...] en mm, nodos contiguos."""
    nodos = {}
    filas = []
    for r in range(1, H, PASO):
        c = 0
        while c < W:
            if m[r, c] and c % PASO == 0:
                c0 = c
                cs = []
                while c < W and m[r, c]:
                    borde = False
                    for dr in (-PASO, 0, PASO):
                        for dc in (-PASO, 0, PASO):
                            rr, cc = r + dr, c + dc
                            if rr < 0 or rr >= H or cc < 0 or cc >= W or not m[rr, cc]:
                                borde = True
                    a, b = fn(r, c, borde)
                    nodos[(r, c)] = [a, b, borde]
                    cs.append(c)
                    c += PASO
                filas.append((r, c0, cs))
            else:
                c += 1
    # el contorno sigue el plano medio de sus vecinos interiores
    for (r, c), v in nodos.items():
        if not v[2]:
            continue
        mids = []
        for k in (1, 2):
            for dr in (-k * PASO, 0, k * PASO):
                for dc in (-k * PASO, 0, k * PASO):
                    w = nodos.get((r + dr, c + dc))
                    if w is not None and not w[2]:
                        mids.append((w[0] + w[1]) / 2)
            if mids:
                break
        if mids:
            mid = float(np.median(mids))
            t = (v[1] - v[0]) / 2
            v[0], v[1] = mid - t, mid + t
    out = []
    for r, c0, cs in filas:
        vf = [int(round(nodos[(r, c)][0] * 1000)) for c in cs]
        vb = [int(round(nodos[(r, c)][1] * 1000)) for c in cs]
        out.append([r, c0, len(cs)] + vf + vb)
    return out


def snap(m):
    # alinea a la rejilla: solo cuentan columnas múltiplo de PASO
    return m

cu = rejilla(cuerpo, nodo_cuerpo)
ba = rejilla(baston, nodo_baston, 3)
nf = sum(x[2] for x in cu)
nb = sum(x[2] for x in ba)
print('# nodos cuerpo', nf, 'baston', nb, file=sys.stderr)


def emit(nombre, filas):
    s = nombre + ' = [\n'
    for f in filas:
        s += '  [' + ','.join(str(v) for v in f) + '],\n'
    return s + ']\n'

open('datos.py', 'w').write(emit('REL_CUERPO', cu) + emit('REL_BASTON', ba))
np.save('mask_cuerpo.npy', cuerpo)

print('VARA = ' + str([[r, round((fc - CX) * E, 4), round(-(pc - CY) * E, 4), round((SUELO - r) * E, 4)] for r, fc, pc in VARA]))
