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
R = 9.0
MIN_T = 0.035

def nodo_cuerpo(r, c):
    yf, yb = YF[r, c], YB[r, c]
    if not np.isfinite(yb):
        yb = yf + 0.1
    mid = (yf + yb) / 2
    t = max((yb - yf) / 2, MIN_T / 2)
    d = min(dist[r, c], R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    t = t * max(f, 0.25)
    return mid - t, mid + t


# --- bastón: silueta inflada, centro a la profundidad del frente ---
distb = ndi.distance_transform_edt(baston)
rad_loc = ndi.maximum_filter(distb, size=15)

def nodo_baston(r, c):
    d = distb[r, c]
    Wl = max(rad_loc[r, c], 1.0)
    t = np.sqrt(max(0.0, d * (2 * Wl - d))) * E
    t = max(t, 0.25 * Wl * E)
    # el plano medio del bastón: superficie delantera más el radio local
    yfront = yf_de(dep[r, c]) + off_f[r]
    mid = yfront + Wl * E * 0.8
    return mid - t, mid + t


def rejilla(m, fn):
    """Filas: [fila_px, col0_px, yf..., yb...] en mm, nodos contiguos."""
    out = []
    for r in range(1, H, PASO):
        c = 0
        while c < W:
            if m[r, c] and c % PASO == 0:
                c0 = c
                vals_f, vals_b = [], []
                while c < W and m[r, c]:
                    a, b = fn(r, c)
                    vals_f.append(int(round(a * 1000)))
                    vals_b.append(int(round(b * 1000)))
                    c += PASO
                out.append([r, c0] + [len(vals_f)] + vals_f + vals_b)
            else:
                c += 1
    return out


def snap(m):
    # alinea a la rejilla: solo cuentan columnas múltiplo de PASO
    return m

cu = rejilla(cuerpo, nodo_cuerpo)
ba = rejilla(baston, nodo_baston)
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

# puntos del bastón por encima y por debajo de la mano (para el tubo que la cruza)
for r in (224, 297):
    xs = np.where(baston[r])[0]
    xs = xs[xs < 145]
    c = xs.mean()
    a, b = nodo_baston(r, int(round(c)) if baston[r, int(round(c))] else xs[len(xs)//2])
    print('# baston fila', r, 'col %.1f' % c, 'ancho', xs.max() - xs.min() + 1, 'ymid %.3f' % ((a + b) / 2), file=sys.stderr)
