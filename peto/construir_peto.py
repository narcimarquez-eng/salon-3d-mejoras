"""Peto del león POR RELIEVE (como la hombrera, hombrera/construir_relieve.py).

- La silueta del frente da el contorno.
- La profundidad del frente da la cara de delante y la de la espalda (en espejo) la de detrás.
- El lateral da el grosor de cada altura (dónde está delante y detrás) y el hueco de la sisa.
- Los bordes se redondean (la media pieza no pasa de 1,3 veces su distancia al contorno).
- Sisas: donde el lateral tiene el agujero del brazo, se vacía desde el costado hacia dentro
  AXILA px (por defecto 75), para que el brazo del humano salga por ahí.
- Macizo por dentro: el tronco del humano queda tapado.

Uso: python3 construir_peto.py   (escribe malla_peto.npz; X a lo ancho del frente, Y hacia atrás,
Z arriba, en px de la hoja; Z = 924 - fila)
"""
import numpy as np, os
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
import fast_simplification

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, 'fotos', n)
VX = 2.5
alfa = ndi.binary_opening(np.asarray(Image.open(F('color.png')))[..., 3] > 128, iterations=2)
prof = ndi.gaussian_filter(ndi.median_filter(np.asarray(Image.open(F('profundidad.png')).convert('L')).astype(np.float32), 5), 2.5)
H, W = alfa.shape
RB = 924
V = dict(frente=(105, 659, 132, 924), lado=(802, 1291, 125, 922), espalda=(2101, 2662, 132, 924))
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

# sisa: el agujero más grande del lateral
lleno = ndi.binary_fill_holes(lado); hu, n = ndi.label(lleno & ~lado)
tam = ndi.sum(np.ones_like(hu), hu, range(1, n + 1)); sisa = hu == (1 + int(np.argmax(tam)))
sisa = ndi.binary_dilation(sisa, iterations=2)
print('sisa', int(sisa.sum()), 'px')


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
gx = np.arange(-300, 300, VX); gy = np.arange(-260, 260, VX); gz = np.arange(-20, 820, VX)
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

# ---- sisas: dentro del agujero del lateral, se vacía desde el costado AXILA px hacia dentro ----
AXILA = float(os.environ.get('AXILA', 75))
semi = np.zeros(H)                       # media anchura del frente en cada fila
fr_ = alfa[:, V['frente'][0]:V['frente'][1] + 1]
for r in range(H):
    q = np.nonzero(fr_[r])[0]
    if len(q): semi[r] = max(abs(V['frente'][0] + q[0] - cen['frente'][0]), abs(V['frente'][0] + q[-1] - cen['frente'][0]))
semi = suave(np.where(semi > 0, semi, np.nan), 9, 2)
Yg, Zg = np.meshgrid(gy, gz, indexing='ij')
d_sisa = ndi.distance_transform_edt(sisa) - ndi.distance_transform_edt(~sisa)   # >0 dentro
ds = muestra(d_sisa.astype(np.float32), cen['lado'][0] - V['lado'][0] + Yg, RB - Zg)          # (y, z)
x_in = (semi[np.clip(np.round(RB - Zg).astype(int), 0, H - 1)] - AXILA)        # (y, z)
aire = np.minimum(ds[None, :, :], np.abs(gx)[:, None, None] - x_in[None, :, :])  # >0: aire
campo = np.maximum(campo, aire)
campo = np.minimum(campo, 4).astype(np.float32)
campo = ndi.gaussian_filter(campo, 1.0)
print('lleno', round(float((campo < 0).mean()), 3))
v, f, n, _ = measure.marching_cubes(campo, 0.0, spacing=(VX, VX, VX))
v += np.array([gx[0], gy[0], gz[0]])
v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=40000, agg=5)
print('marching cubes', len(f), '-> reducido', len(f2))
np.savez(os.environ.get('SALIDA', os.path.join(AQUI, 'malla_peto.npz')), v=v2, f=f2)
