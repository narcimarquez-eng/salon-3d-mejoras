"""Guantelete del león POR RELIEVE (como el peto, peto/construir_peto.py).

- La silueta del frente da el contorno.
- La profundidad del frente da la cara de delante y la de la espalda (en espejo) la de detrás.
- El lateral (el del meñique, sin el ala) da el grosor de cada altura.
- Los bordes se redondean (la media pieza no pasa de 1,3 veces su distancia al contorno).
- Macizo: la mano del humano queda dentro.

Uso: python3 construir_guantelete.py   (escribe malla_guantelete.npz; X a lo ancho del frente (el
pulgar en +X), Y hacia la palma, Z arriba (hacia el puño), en px; Z = 990 - fila)
"""
import numpy as np, os
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
import fast_simplification

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, 'fotos', n)
VX = 2.0
alfa = ndi.binary_opening(np.asarray(Image.open(F('color.png')))[..., 3] > 128, iterations=2)
prof = ndi.gaussian_filter(ndi.median_filter(np.asarray(Image.open(F('profundidad.png')).convert('L')).astype(np.float32), 5), 2.5)
H, W = alfa.shape
RB = 990
V = dict(frente=(182, 660, 76, 990), lado=(1539, 1884, 77, 990), espalda=(2109, 2577, 77, 991))
cen = {k: ((v[0] + v[1]) / 2, (v[2] + v[3]) / 2) for k, v in V.items()}


def suave(a, med=21, sig=6):
    i = np.arange(len(a)); ok = np.isfinite(a)
    a = np.interp(i, i[ok], a[ok])
    return ndi.gaussian_filter1d(ndi.median_filter(a, med), sig)


def muestra(img, c, r):
    r = np.clip(r, 0, img.shape[0] - 1.001); c = np.clip(c, 0, img.shape[1] - 1.001)
    r0 = np.floor(r).astype(int); c0 = np.floor(c).astype(int); fr = r - r0; fc = c - c0
    return (img[r0, c0] * (1 - fr) * (1 - fc) + img[r0, c0 + 1] * (1 - fr) * fc
            + img[r0 + 1, c0] * fr * (1 - fc) + img[r0 + 1, c0 + 1] * fr * fc)


# ---- grosor por fila (lateral, mira a la izquierda): delante Ymin, detrás Ymax ----
c0, c1 = V['lado'][:2]
lado = alfa[:, c0:c1 + 1]
Ymin = np.full(H, np.nan); Ymax = np.full(H, np.nan)
for r in range(H):
    q = np.nonzero(lado[r])[0]
    if len(q): Ymin[r] = (c0 + q[0]) - cen['lado'][0]; Ymax[r] = (c0 + q[-1]) - cen['lado'][0]
Ymin = suave(Ymin, 15, 3); Ymax = suave(Ymax, 15, 3); Ymid = (Ymin + Ymax) / 2


def dmax_filas(v):
    c0, c1, r0, r1 = V[v]
    me = ndi.binary_erosion(alfa[:, c0:c1 + 1], iterations=3); d = prof[:, c0:c1 + 1]
    out = np.full(H, np.nan)
    for r in range(r0, r1 + 1):
        if me[r].sum() > 5: out[r] = np.percentile(d[r][me[r]], 98)
    return suave(out)


dmf = dmax_filas('frente'); dmb = dmax_filas('espalda')
K = float(os.environ.get('K', 1.6))      # px de fondo por nivel de gris

# ---- rejilla ----
gx = np.arange(-260, 260, VX); gy = np.arange(-200, 200, VX); gz = np.arange(-20, 940, VX)
X, Z = np.meshgrid(gx, gz, indexing='ij')
cf, rf = cen['frente'][0] + X, RB - Z
cb = cen['espalda'][0] - X
ri = np.clip(np.round(rf).astype(int), 0, H - 1)
off = V['frente'][0] - 20
sil = alfa[:, off:V['frente'][1] + 21]
dist = ndi.distance_transform_edt(sil)
S = ndi.distance_transform_edt(~sil) - dist
d_sil = muestra(S.astype(np.float32), cf - off, rf)
d_in = muestra(dist.astype(np.float32), cf - off, rf)
df = muestra(prof, cf, rf); db = muestra(prof, cb, rf)
inb = muestra(alfa.astype(np.float32), cb, rf) > 0.5
hf = (Ymid - Ymin)[ri] - K * (dmf[ri] - df)
hb = (Ymax - Ymid)[ri] - K * (dmb[ri] - db)
hb = np.where(inb, hb, hf * 0.6)
cap = float(os.environ.get('CAP', 1.3)) * d_in + 3   # CAP mayor: tronco más lleno en los costados
hf = np.clip(np.minimum(hf, cap), 3, None); hb = np.clip(np.minimum(hb, cap), 3, None)
hf = ndi.gaussian_filter(hf, 1.0); hb = ndi.gaussian_filter(hb, 1.0)
ym = Ymid[ri]
Yf = ym - hf; Yb = ym + hb
gyy = gy[None, :, None]
campo = np.maximum(d_sil[:, None, :], np.maximum(Yf[:, None, :] - gyy, gyy - Yb[:, None, :]))

campo = np.minimum(campo, 4).astype(np.float32)
campo = ndi.gaussian_filter(campo, 1.0)
print('lleno', round(float((campo < 0).mean()), 3))
v, f, n, _ = measure.marching_cubes(campo, 0.0, spacing=(VX, VX, VX))
v += np.array([gx[0], gy[0], gz[0]])
v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=40000, agg=5)
print('marching cubes', len(f), '-> reducido', len(f2))
np.savez(os.environ.get('SALIDA', os.path.join(AQUI, 'malla_guantelete.npz')), v=v2, f=f2)
