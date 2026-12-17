"""Hombrera del león POR RELIEVE (como los personajes), para comparar con el tallado
(construir_hombrera.py).

- La silueta del frente da el contorno.
- La profundidad del frente da la cara de delante y la de la espalda (en espejo) la de detrás.
- El lateral solo da el grosor de cada altura (dónde está delante y detrás) y su centro.
- Los bordes se redondean: en cada punto la media pieza no puede ser más gruesa que 1,3 veces su
  distancia al contorno (los cuernos y aletas quedan finos y redondos, el cuerpo grueso).
- Maciza: el hueco del brazo (HUECO=1, como en el tallado) agujereaba las láminas de abajo.

Uso: python3 construir_relieve.py   (escribe malla_relieve.npz, mismas coordenadas que el tallado)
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
RB = 925
V = dict(frente=(102, 661, 83, 925), lado=(788, 1305, 81, 939), espalda=(2109, 2668, 85, 923),
         abajo=(3453, 4010, 220, 860))
cen = {k: ((v[0] + v[1]) / 2, (v[2] + v[3]) / 2) for k, v in V.items()}
SY_B = (V['lado'][1] - V['lado'][0]) / (V['abajo'][3] - V['abajo'][2])


def suave(a, med=21, sig=6):
    i = np.arange(len(a)); ok = np.isfinite(a)
    a = np.interp(i, i[ok], a[ok])
    return ndi.gaussian_filter1d(ndi.median_filter(a, med), sig)


def muestra(img, c, r):
    r = np.clip(r, 0, H - 1.001); c = np.clip(c, 0, W - 1.001)
    r0 = np.floor(r).astype(int); c0 = np.floor(c).astype(int); fr = r - r0; fc = c - c0
    return (img[r0, c0] * (1 - fr) * (1 - fc) + img[r0, c0 + 1] * (1 - fr) * fc
            + img[r0 + 1, c0] * fr * (1 - fc) + img[r0 + 1, c0 + 1] * fr * fc)


# ---- grosor por fila (lateral): delante Ymin, detrás Ymax ----
c0, c1 = V['lado'][:2]
Ymin = np.full(H, np.nan); Ymax = np.full(H, np.nan)
for r in range(H):
    q = np.nonzero(alfa[r, c0:c1 + 1])[0]
    if len(q): Ymin[r] = cen['lado'][0] - (c0 + q[-1]); Ymax[r] = cen['lado'][0] - (c0 + q[0])
Ymin = suave(Ymin); Ymax = suave(Ymax); Ymid = (Ymin + Ymax) / 2


# ---- profundidad: lo más cercano de cada fila va a Ymin / Ymax ----
def dmax_filas(v):
    c0, c1, r0, r1 = V[v]
    me = ndi.binary_erosion(alfa[:, c0:c1 + 1], iterations=3); d = prof[:, c0:c1 + 1]
    out = np.full(H, np.nan)
    for r in range(r0, r1 + 1):
        if me[r].sum() > 5: out[r] = np.percentile(d[r][me[r]], 98)
    return suave(out)


dmf = dmax_filas('frente'); dmb = dmax_filas('espalda')
K = float(os.environ.get('K', 2.2))      # px de fondo por nivel de gris

# ---- rejilla ----
gx = np.arange(-300, 300, VX); gy = np.arange(-280, 280, VX); gz = np.arange(-30, 880, VX)
X, Z = np.meshgrid(gx, gz, indexing='ij')
cf, rf = cen['frente'][0] + X, RB - Z
cb = cen['espalda'][0] - X
ri = np.clip(np.round(rf).astype(int), 0, H - 1)
sil = alfa[:, V['frente'][0] - 20:V['frente'][1] + 21]
dist = ndi.distance_transform_edt(sil)
S = ndi.distance_transform_edt(~sil) - dist
off = V['frente'][0] - 20
d_sil = muestra(S.astype(np.float32), cf - off, rf)
d_in = muestra(dist.astype(np.float32), cf - off, rf)
df = muestra(prof, cf, rf); db = muestra(prof, cb, rf)
inb = muestra(alfa.astype(np.float32), cb, rf) > 0.5
hf = (Ymid - Ymin)[ri] - K * (dmf[ri] - df)            # media pieza hacia delante
hb = (Ymax - Ymid)[ri] - K * (dmb[ri] - db)            # y hacia atrás
hb = np.where(inb, hb, hf * 0.6)
cap = 1.3 * d_in + 3                                    # bordes redondeados
hf = np.clip(np.minimum(hf, cap), 3, None); hb = np.clip(np.minimum(hb, cap), 3, None)
hf = ndi.gaussian_filter(hf, 1.0); hb = ndi.gaussian_filter(hb, 1.0)
ym = Ymid[ri]
Yf = ym - hf; Yb = ym + hb
gyy = gy[None, :, None]
campo = np.maximum(d_sil[:, None, :], np.maximum(Yf[:, None, :] - gyy, gyy - Yb[:, None, :]))
campo = np.minimum(campo, 4).astype(np.float32)

# ---- hueco del brazo (como en el tallado) ----
Xa, Ya = np.meshgrid(gx, gy, indexing='ij')
c_, r_ = cen['abajo'][0] - Xa, cen['abajo'][1] - Ya / SY_B
mb = ndi.binary_erosion(alfa[:, V['abajo'][0]:V['abajo'][1] + 1], iterations=3)
d_borde = np.percentile(prof[:, V['abajo'][0]:V['abajo'][1] + 1][mb], 97)
dbo = muestra(prof, c_, r_)
huella = ndi.binary_opening((muestra(alfa.astype(np.float32), c_, r_) > 0.5) & (dbo < d_borde - 25), iterations=2)
col_c = int(cen['frente'][0]); z_tapa = RB - np.nonzero(alfa[:, col_c - 30:col_c + 30].any(1))[0].min()
d_fondo = np.percentile(prof[:, V['abajo'][0]:V['abajo'][1] + 1][mb], 1)
Zb = (d_borde - dbo) * (0.8 * z_tapa / (d_borde - d_fondo))
PARED = float(os.environ.get('PARED', 12))
solido = campo < 0
ext = solido.copy()
hz = np.where(solido.any(2), solido.argmax(2), 0)
for k in range(len(gz)):
    ext[:, :, k] |= huella & (k < hz + 3)
prof_in = ndi.distance_transform_edt(np.pad(ext, ((0, 0), (0, 0), (8, 0)), mode='edge'))[:, :, 8:] * VX
hueco = huella[:, :, None] & (prof_in > PARED) & (gz[None, None, :] < Zb[:, :, None] + 4)
# maciza por defecto: con el hueco las láminas de abajo, más finas en relieve, se agujereaban; la
# pieza va pegada al hombro y desde abajo se ve el hueco pintado. HUECO=1 lo talla
if not os.environ.get('HUECO'): hueco[:] = False
campo = np.where(hueco, np.maximum(campo, np.minimum(prof_in - PARED, 4)), campo)
campo = ndi.gaussian_filter(campo, 1.2)
print('lleno', round(float((campo < 0).mean()), 3), 'hueco', round(float(hueco.sum() / max(solido.sum(), 1)), 3))
v, f, n, _ = measure.marching_cubes(campo, 0.0, spacing=(VX, VX, VX))
v += np.array([gx[0], gy[0], gz[0]])
v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=40000, agg=5)
print('marching cubes', len(f), '-> reducido', len(f2))
np.savez(os.environ.get('SALIDA', os.path.join(AQUI, 'malla_relieve.npz')), v=v2, f=f2)
