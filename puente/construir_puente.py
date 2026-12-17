"""Puente de piedra de fantasía desde su hoja de 6 vistas (lado A, extremo 1, extremo 2, lado B,
planta y vista de abajo) con mapa de profundidad.

Talla un bloque de vóxeles con las siluetas (lado: arcos y huecos de la balaustrada; extremo: el
paso bajo la torre; planta: tajamares hexagonales) y rebaja la parte de arriba con la profundidad de
la planta (calzada entre pretiles, tejadillos de las pilas). Las farolas se añaden aparte.

Uso: python3 construir_puente.py   (escribe malla_puente.npz)
Coordenadas de trabajo en píxeles del lateral: X a lo largo (0..946), Y a lo ancho (centro 0,
el lado A mira hacia -Y), Z arriba (0 = pie de las pilas). 1 px = E metros.
"""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
import fast_simplification
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, 'fotos', n)
VX = 1.5            # vóxel, en píxeles del lateral

hoja = np.asarray(Image.open(F('hoja.png')))
alfa = hoja[..., 3].astype(np.float32) / 255.0
prof = np.asarray(Image.open(F('profundidad.png')).convert('L')).astype(np.float32)

# ---- cajas de las vistas en la hoja ----
LADO = dict(c0=49, c1=995, r0=277, r1=746)          # X = col - 49, Z = 746 - fila
EXT1 = dict(c0=1032, c1=1347)                       # filas como el lado; centro 157.5
PLANTA = dict(c0=2878, c1=3223, r0=31, r1=994)      # filas a lo largo, centro col 172.5
LX = LADO['c1'] - LADO['c0']                        # 946
LZ = LADO['r1'] - LADO['r0']                        # 469
KX_PLANTA = LX / (PLANTA['r1'] - PLANTA['r0'])      # filas de la planta -> X


def ancho_ext_a_y(u):
    """columna centrada del extremo -> Y (la misma escala que el lateral)"""
    return u


def ancho_planta_a_y(u):
    """columna centrada de la planta -> Y. La planta no tiene la misma proporción que el extremo:
    el tablero mide 208 px en la planta y 221 en el extremo, y los tajamares 346 y 292. Se ajusta
    por tramos: tablero con 221/208, tajamares hasta el ancho de la pila en el extremo"""
    a = np.abs(u)
    y = np.where(a <= 104, a * 221 / 208, 110.5 + (a - 104) * (146 - 110.5) / (173 - 104))
    return np.sign(u) * y


def y_a_ancho_planta(y):
    a = np.abs(y)
    u = np.where(a <= 110.5, a * 208 / 221, 104 + (a - 110.5) * (173 - 104) / (146 - 110.5))
    return np.sign(y) * u


def sdf(m):
    """distancia con signo en píxeles (negativa dentro)"""
    m = ndi.binary_opening(m, iterations=1)
    return (ndi.distance_transform_edt(~m) - ndi.distance_transform_edt(m)).astype(np.float32)


def muestra(img, r, c):
    """bilineal con borde"""
    H, W = img.shape
    r = np.clip(r, 0, H - 1.001); c = np.clip(c, 0, W - 1.001)
    r0 = np.floor(r).astype(int); c0 = np.floor(c).astype(int)
    fr = r - r0; fc = c - c0
    return (img[r0, c0] * (1 - fr) * (1 - fc) + img[r0, c0 + 1] * (1 - fr) * fc
            + img[r0 + 1, c0] * fr * (1 - fc) + img[r0 + 1, c0 + 1] * fr * fc)


PAD = 12
reg = lambda d: (slice(d['r0'] - PAD, d['r1'] + PAD + 1), slice(d['c0'] - PAD, d['c1'] + PAD + 1))
# lateral
sl = reg(LADO)
S_lado = sdf(alfa[sl] > 0.5)
# extremo
e = dict(r0=LADO['r0'], r1=LADO['r1'], c0=EXT1['c0'], c1=EXT1['c1'])
S_ext = sdf(alfa[reg(e)] > 0.5)
# planta
S_pl = sdf(alfa[reg(PLANTA)] > 0.5)
P_pl = prof[reg(PLANTA)]

# ---- altura de la planta: profundidad -> Z (ajuste lineal con el pretil y lo alto de la torre) ----
mas = alfa[reg(PLANTA)] > 0.5
sil = alfa[reg(LADO)] > 0.5
topz = LZ + PAD - np.argmax(sil, 0)                 # Z de lo más alto del lateral por columna (con PAD)
xs_l = np.arange(sil.shape[1]) - PAD                # X de cada columna del lateral
px, pz = [], []
for fila in range(PAD, mas.shape[0] - PAD, 3):
    X = (fila - PAD) * KX_PLANTA
    ci = int(round(X)) + PAD
    if ci < PAD + 70 or ci > PAD + LX - 70:
        continue
    zt = topz[max(ci - 2, 0):ci + 3].min()
    tor = 430 < X < 515
    # pretil: banda de 20 px del borde del tablero (cols 70..90 y 255..275 de la planta)
    for cc in (80 + PAD, 265 + PAD):
        if tor:
            continue
        px.append(P_pl[fila, cc - 3:cc + 4].max()); pz.append(zt)
    if 445 < X < 500:
        px.append(P_pl[fila, PAD + 100:PAD + 250].max()); pz.append(zt)
px = np.array(px); pz = np.array(pz)
A = np.stack([px, np.ones_like(px)], 1)
k_h, b_h = np.linalg.lstsq(A, pz, rcond=None)[0]
print(f'altura = {k_h:.3f} * prof + {b_h:.1f}  (error medio {np.abs(A @ [k_h, b_h] - pz).mean():.1f} px, {len(px)} puntos)')
H_pl = k_h * ndi.median_filter(P_pl, 7) + b_h
# calzada (entre pretiles, |col - 172.5| < 74): el adoquinado mete ruido en la profundidad (±5
# niveles = ±18 px de altura). Se toma la mediana de cada fila y se suaviza a lo largo
cols = np.arange(P_pl.shape[1]) - PAD - 172.5
banda = np.abs(cols) < 74
P_f = ndi.median_filter(P_pl, 7)
med = np.array([P_f[i, banda].mean() for i in range(P_pl.shape[0])])
torre = ndi.binary_dilation(med > 170, iterations=3)            # filas de la torre: aparte
fil_ok = (mas[:, banda].mean(1) > 0.9) & ~torre
ii = np.arange(len(med))
med = np.interp(ii, ii[fil_ok], med[fil_ok])
# la profundidad de la planta da la calzada casi plana (sube 7 px) y torcida, mientras el pretil del
# lateral sube 30 px hacia la torre: la calzada sigue al pasamanos, 42 px (1,26 m) por debajo
xl = np.arange(LX + 1)
riel = ndi.minimum_filter1d(topz[PAD:PAD + LX + 1].astype(float), 61)
ok = ((xl > 60) & (xl < 425)) | ((xl > 520) & (xl < 886))
riel = ndi.gaussian_filter1d(np.interp(xl, xl[ok], riel[ok]), 10)
Xf = np.clip((ii - PAD) * KX_PLANTA, 0, LX)
calzada = np.interp(Xf, xl, riel) - 42
print('calzada Z: extremo', round(calzada[PAD + 20], 1), 'junto a la torre', round(np.interp(430, xl, riel) - 42, 1))
fade = np.clip((74 - np.abs(cols)) / 4, 0, 1)
fade = fade[None, :] * (~torre)[:, None]
H_pl = H_pl * (1 - fade) + calzada[:, None] * fade
H_pl = ndi.maximum_filter(H_pl, 5) + 3     # margen: no comerse bordes finos
H_pl[~ndi.binary_dilation(mas, iterations=4)] = 1e4               # fuera de la planta no rebaja

# ---- rejilla ----
YMAX = 150
gx = np.arange(-4, LX + 4, VX); gy = np.arange(-YMAX - 4, YMAX + 4, VX); gz = np.arange(-3, LZ + 4, VX)
print('rejilla', len(gx), len(gy), len(gz), f'{len(gx) * len(gy) * len(gz) / 1e6:.1f} M')
# lateral (X, Z)
XX, ZZ = np.meshgrid(gx, gz, indexing='ij')
d_lado = muestra(S_lado, (LZ - ZZ) + PAD, XX + PAD)                       # (nx, nz)
# extremo (Y, Z): el extremo 1 se mira desde -X, columnas crecen hacia -Y
YY, ZZ2 = np.meshgrid(gy, gz, indexing='ij')
d_ext = muestra(S_ext, (LZ - ZZ2) + PAD, 157.5 - ancho_ext_a_y(YY) + PAD)  # (ny, nz)
# planta (X, Y): filas = X, columnas crecen hacia +Y
XX3, YY3 = np.meshgrid(gx, gy, indexing='ij')
fr = XX3 / KX_PLANTA + PAD; cc = 172.5 + y_a_ancho_planta(YY3) + PAD
d_pl = muestra(S_pl, fr, cc) * 0.95
h_pl = muestra(H_pl, fr, cc)                                               # (nx, ny)

campo = np.maximum(d_lado[:, None, :], d_ext[None, :, :])
campo = np.maximum(campo, d_pl[:, :, None])
campo = np.maximum(campo, gz[None, None, :] - h_pl[:, :, None])
campo = np.minimum(campo, 4.0).astype(np.float32)
del d_lado, d_ext
campo = ndi.gaussian_filter(campo, 0.6)
print('lleno', float((campo < 0).mean()))
v, f, n, _ = measure.marching_cubes(campo, 0.0, spacing=(VX, VX, VX))
v += np.array([gx[0], gy[0], gz[0]])
print('marching cubes', len(v), 'vértices', len(f), 'triángulos')
v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=90000, agg=5)
print('reducido', len(v2), len(f2))
np.savez(os.path.join(AQUI, 'malla_puente.npz'), v=v2, f=f2, k_h=k_h, b_h=b_h)
