"""Pasa la imagen realista (fotos/real.webp: frente, 3/4, perfil, 3/4 espalda, espalda) a la
disposición de la hoja (fotos/hoja_limpia.png), para usarla como color alternativo en la mezcla.

Para cada vista: escala y centra por la silueta (de la corona a la suela) y luego ajusta el detalle
con flujo óptico (DIS de OpenCV) entre las dos imágenes, suavizado, para que el león del peto, la
cara y los bordes caigan donde los tiene la hoja (que es la que dio la forma del modelo).
- frente, perfil derecho y espalda: de sus paneles.
- perfil izquierdo: el perfil de la foto en espejo, ajustado al perfil izquierdo de la hoja.
- perfiles con el brazo en alto (t_izq, t_der): los de la hoja, con el color llevado al de la foto.
Uso: python3 real_a_hoja.py  (escribe fotos/real_hoja.png)
"""
import numpy as np
import cv2
from PIL import Image
from scipy import ndimage as ndi

R = np.array(Image.open('fotos/real.webp').convert('RGBA'))
H = np.array(Image.open('fotos/hoja_limpia.png').convert('RGBA'))
hm = H[..., 3] > 128
OUT = H.copy()

# (columnas en la foto), (columnas en la hoja), espejo
PANELES = {
    'frente': ((37, 596), (10, 505), False),
    'perfil_der': ((1207, 1502), (1140, 1395), False),
    'espalda': ((2101, 2656), (1540, 2045), False),
    'perfil_izq': ((1207, 1502), (655, 910), True),
}


def gris(rgb, m):
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    g = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(g)
    return np.where(m, g, 0).astype(np.uint8)


def panel(nombre, a, b, c, d, espejo):
    rgba = R[:, a:b]
    if espejo:
        rgba = rgba[:, ::-1]
    rm = rgba[..., 3] > 128
    sm = hm[:, c:d]
    rr = np.where(rm.any(1))[0]; sr = np.where(sm.any(1))[0]
    sc = (sr.max() - sr.min()) / (rr.max() - rr.min())
    W = d - c
    rx = np.where(rm)[1].mean(); sx = np.where(sm)[1].mean()
    ox = sx - rx * sc; oy = sr.min() - rr.min() * sc
    # 1) escala y desplazamiento por la silueta
    A = np.array([[sc, 0, ox], [0, sc, oy]], np.float32)
    ini = cv2.warpAffine(rgba, A, (W, 1024), flags=cv2.INTER_LANCZOS4, borderValue=(0, 0, 0, 0))
    im = ini[..., 3] > 128
    # 2) detalle con flujo óptico: para cada píxel de la hoja, dónde está en la foto
    gs = gris(np.ascontiguousarray(H[:, c:d, :3]), sm)
    gr = gris(np.ascontiguousarray(ini[..., :3]), im)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    fl = dis.calc(gs, gr, None)
    fl[..., 0] = ndi.gaussian_filter(fl[..., 0], 5); fl[..., 1] = ndi.gaussian_filter(fl[..., 1], 5)
    print(nombre, 'escala', round(sc, 4), 'flujo medio px', round(float(np.abs(fl[sm]).mean()), 2),
          'máx', round(float(np.abs(fl[sm]).max()), 1))
    yy, xx = np.mgrid[0:1024, 0:W].astype(np.float32)
    res = cv2.remap(ini, xx + fl[..., 0], yy + fl[..., 1], cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))
    ok = res[..., 3] > 128
    # lo que la hoja tiene y la foto no: el color de la foto más cercano
    if (sm & ~ok).any():
        _, (iy, ix) = ndi.distance_transform_edt(~ok, return_indices=True)
        res = res[iy, ix]
    rgb = OUT[:, c:d, :3]
    rgb[sm] = res[..., :3][sm]
    return sm, H[:, c:d, :3], res[..., :3]


pares = [panel(k, a, b, c, d, e) for k, ((a, b), (c, d), e) in PANELES.items()]

# color de la hoja -> color de la foto (curva por canal, con frente y espalda), para las vistas T
src = np.concatenate([p[1][p[0]] for p in pares[:3:2]]); dst = np.concatenate([p[2][p[0]] for p in pares[:3:2]])
lut = np.zeros((3, 256), np.uint8)
for ch in range(3):
    qs = np.linspace(0, 100, 101)
    a = np.percentile(src[:, ch], qs); b = np.percentile(dst[:, ch], qs)
    lut[ch] = np.clip(np.interp(np.arange(256), a, b), 0, 255)
for c, d in ((3220, 3465), (3705, 3950)):
    sm = hm[:, c:d]; rgb = OUT[:, c:d, :3]
    for ch in range(3):
        canal = rgb[..., ch]; canal[sm] = lut[ch][canal[sm]]
Image.fromarray(OUT).save('fotos/real_hoja.png')
print('guardado fotos/real_hoja.png')
