"""Hombrera del león desde su hoja de 6 vistas (frente, lado, frente en espejo, espalda, arriba,
abajo) con profundidad. Misma técnica que el puente (puente/construir_puente.py), pero la pieza es
redondeada y hueca, así que además de las siluetas se usa la profundidad de cada vista:
- frente, espalda y lado: la superficie no puede estar más cerca de quien mira que lo que dice su
  profundidad (redondea la caja que darían solo las siluetas)
- abajo: el hueco por donde entra el brazo (lo oscuro = lejos = hacia arriba, dentro)
La profundidad de cada vista se pasa a píxeles anclando lo más cercano de cada fila al borde que da
la silueta de la otra vista, y suponiendo que el contorno de la vista está a media profundidad.

Coordenadas de trabajo (px de la hoja): X a lo ancho del frente, Y hacia atrás (el frente mira a
-Y), Z arriba (0 = borde inferior del frente).  Escribe malla_hombrera.npz.
"""
import numpy as np, os
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure
import fast_simplification

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, 'fotos', n)
VX = 2.5
alfa = np.asarray(Image.open(F('color.png')))[..., 3] > 128
alfa = ndi.binary_opening(alfa, iterations=2)
prof = ndi.gaussian_filter(ndi.median_filter(np.asarray(Image.open(F('profundidad.png')).convert('L')).astype(np.float32), 5), 4)   # forma grande; el detalle lo dan las normales
H, W = alfa.shape
RB = 925                                       # fila del borde de abajo del frente (Z = 0)

# vistas: (col0, col1, fila0, fila1)
V = dict(frente=(102, 661, 83, 925), lado=(788, 1305, 81, 939), espalda=(2109, 2668, 85, 923),
         arriba=(2791, 3343, 220, 867), abajo=(3453, 4010, 220, 860))
cen = {k: ((v[0] + v[1]) / 2, (v[2] + v[3]) / 2) for k, v in V.items()}
SY_A = (V['lado'][1] - V['lado'][0]) / (V['arriba'][3] - V['arriba'][2])   # la planta es más honda que el lado
SY_B = (V['lado'][1] - V['lado'][0]) / (V['abajo'][3] - V['abajo'][2])

# (X, Y, Z) -> (columna, fila) de cada vista
proy = {
    'frente': lambda X, Y, Z: (cen['frente'][0] + X, RB - Z),
    'espalda': lambda X, Y, Z: (cen['espalda'][0] - X, RB - Z),
    'lado': lambda X, Y, Z: (cen['lado'][0] - Y, RB - Z),          # se mira desde -X
    'lado_d': lambda X, Y, Z: (cen['lado'][0] - Y, RB - Z),        # el otro lado: el mismo dibujo en espejo
    'arriba': lambda X, Y, Z: (cen['arriba'][0] + X, cen['arriba'][1] - Y / SY_A),
    'abajo': lambda X, Y, Z: (cen['abajo'][0] - X, cen['abajo'][1] - Y / SY_B),
}


def sdf(m):
    return (ndi.distance_transform_edt(~m) - ndi.distance_transform_edt(m)).astype(np.float32)


S = sdf(alfa)


def muestra(img, c, r):
    r = np.clip(r, 0, H - 1.001); c = np.clip(c, 0, W - 1.001)
    r0 = np.floor(r).astype(int); c0 = np.floor(c).astype(int); fr = r - r0; fc = c - c0
    return (img[r0, c0] * (1 - fr) * (1 - fc) + img[r0, c0 + 1] * (1 - fr) * fc
            + img[r0 + 1, c0] * fr * (1 - fc) + img[r0 + 1, c0 + 1] * fr * fc)


# ---- extensiones por fila (de las siluetas) ----
def ext_filas(v):
    c0, c1, r0, r1 = V[v]
    m = alfa[:, c0:c1 + 1]
    cs = np.arange(c0, c1 + 1)
    mn = np.full(H, np.nan); mx = np.full(H, np.nan)
    for r in range(H):
        q = np.nonzero(m[r])[0]
        if len(q): mn[r] = cs[q[0]]; mx[r] = cs[q[-1]]
    return mn, mx


fmn, fmx = ext_filas('frente')         # X por fila: fmn - cen
lmn, lmx = ext_filas('lado')           # Y por fila: Y = cen - col -> Ymin = cen - lmx


def calibrar(v, ext_media):
    """profundidad -> distancia hacia dentro desde lo más cercano de la fila: k * (dmax(fila) - d).
    k: el contorno de la vista está a media profundidad de la pieza en esa fila"""
    c0, c1, r0, r1 = V[v]
    m = alfa[:, c0:c1 + 1]; d = prof[:, c0:c1 + 1]
    me = ndi.binary_erosion(m, iterations=3)
    borde = m & ~ndi.binary_erosion(m, iterations=10) & me
    dmax = np.full(H, np.nan); ks = []
    for r in range(r0, r1 + 1):
        if me[r].sum() < 5: continue
        dmax[r] = np.percentile(d[r][me[r]], 98)
        if borde[r].sum() and r0 + 40 < r < r1 - 40 and np.isfinite(ext_media[r]):
            dd = dmax[r] - d[r][borde[r]].mean()
            if dd > 8: ks.append(ext_media[r] / 2 / dd)
    k = float(np.clip(np.median(ks), 1, 8))
    dmax = pd_interp(dmax)
    print(f'  {v}: k = {k:.2f} px por nivel ({len(ks)} filas)')
    return k, dmax


def pd_interp(a, suave=True):
    i = np.arange(len(a)); ok = np.isfinite(a)
    a = np.interp(i, i[ok], a[ok])
    # por filas salían franjas: se suaviza a lo alto
    return ndi.gaussian_filter1d(ndi.median_filter(a, 21), 6) if suave else a


print('calibración')
k_f, dmax_f = calibrar('frente', lmx - lmn)          # fondo de la pieza en esa fila
k_b, dmax_b = calibrar('espalda', lmx - lmn)
k_s, dmax_s = calibrar('lado', fmx - fmn)
Ymin = pd_interp(cen['lado'][0] - lmx); Ymax = pd_interp(cen['lado'][0] - lmn)
Xmin = pd_interp(fmn - cen['frente'][0]); Xmax = pd_interp(fmx - cen['frente'][0])

# fondo del hueco (abajo): el borde (lo más claro) está a Z ~ 0; el centro (lo más oscuro), bajo
# la tapa de arriba, 30 px por debajo de lo alto del frente en el centro
c0, c1, r0, r1 = V['abajo']
mb = ndi.binary_erosion(alfa[:, c0:c1 + 1], iterations=3); db = prof[:, c0:c1 + 1][mb]
d_borde, d_fondo = np.percentile(db, 97), np.percentile(db, 1)
col_c = int(cen['frente'][0]); z_tapa = RB - np.nonzero(alfa[:, col_c - 30:col_c + 30].any(1))[0].min()
# la cresta del centro está alta; la tapa por dentro, a ~75 % de la altura
z_fondo = 0.8 * z_tapa
k_z = z_fondo / (d_borde - d_fondo)
print(f'  abajo: borde {d_borde:.0f} -> Z 0, fondo {d_fondo:.0f} -> Z {z_fondo:.0f} (k {k_z:.2f})')

# ---- rejilla ----
TOL = 6
gx = np.arange(-300, 300, VX); gy = np.arange(-280, 280, VX); gz = np.arange(-30, 880, VX)
print('rejilla', len(gx), len(gy), len(gz))
X, Z = np.meshgrid(gx, gz, indexing='ij')                        # (nx, nz)
c, r = proy['frente'](X, 0, Z); d_fr = muestra(S, c, r); df_ = muestra(prof, c, r); in_f = muestra(S, c, r) < -2
c, r = proy['espalda'](X, 0, Z); d_es = muestra(S, c, r); db_ = muestra(prof, c, r); in_b = muestra(S, c, r) < -2
ri = np.clip(np.round(RB - Z).astype(int), 0, H - 1)
FR = 0.35            # la profundidad rebaja como mucho este tanto del fondo de la fila
fondo = (Ymax - Ymin)[ri]
Yf = np.where(in_f, Ymin[ri] + np.clip(k_f * (dmax_f[ri] - df_) - TOL, 0, FR * fondo), -1e3)    # superficie de delante
Yb = np.where(in_b, Ymax[ri] - np.clip(k_b * (dmax_b[ri] - db_) - TOL, 0, FR * fondo), 1e3)
Y, Z2 = np.meshgrid(gy, gz, indexing='ij')                       # (ny, nz)
c, r = proy['lado'](0, Y, Z2); d_la = muestra(S, c, r); ds_ = muestra(prof, c, r); in_s = d_la < -2
ri2 = np.clip(np.round(RB - Z2).astype(int), 0, H - 1)
ancho = (Xmax - Xmin)[ri2]
FR_L = float(os.environ.get('FR_LADO', 0.18))
ins = np.clip(k_s * (dmax_s[ri2] - ds_) - 2 * TOL, 0, FR_L * ancho)
Xs_min = np.where(in_s, Xmin[ri2] + ins, -1e3)
Xs_max = np.where(in_s, Xmax[ri2] - ins, 1e3)
Xa, Ya = np.meshgrid(gx, gy, indexing='ij')                      # (nx, ny)
c, r = proy['arriba'](Xa, Ya, 0); d_ar = muestra(S, c, r)
c, r = proy['abajo'](Xa, Ya, 0); d_ab = muestra(S, c, r); dbo = muestra(prof, c, r)
Zb = np.where(d_ab < -6, (d_borde - dbo) * k_z, -1e3)            # techo del hueco visto desde abajo
huella = (d_ab < -6) & (dbo < d_borde - 25)                       # planta del hueco (lo hondo de la vista de abajo)
huella = ndi.binary_opening(huella, iterations=2)

campo = np.maximum(d_fr[:, None, :], d_la[None, :, :])
campo = np.maximum(campo, d_es[:, None, :])
campo = np.maximum(campo, d_ar[:, :, None])
gyy = gy[None, :, None]; gxx = gx[:, None, None]; gzz = gz[None, None, :]
campo = np.maximum(campo, Yf[:, None, :] - gyy)
if not os.environ.get('SIN_ESPALDA'):
    campo = np.maximum(campo, gyy - Yb[:, None, :])
if not os.environ.get('SIN_LADO'):
    campo = np.maximum(campo, Xs_min[None, :, :] - gxx)
    campo = np.maximum(campo, gxx - Xs_max[None, :, :])
campo = np.minimum(campo, 4).astype(np.float32)
# hueco con pared de grosor fijo: dentro del sólido a más de PARED px de su superficie, en la
# planta del hueco y por debajo de su techo. El sólido se alarga hacia abajo en esa planta para
# que el fondo no cuente como pared y el hueco quede abierto por abajo
PARED = 14
solido = campo < 0
ext = solido.copy()
hz = np.where(solido.any(2), solido.argmax(2), 0)
for k in range(len(gz)):
    ext[:, :, k] |= huella & (k < hz + 3)
prof_in = ndi.distance_transform_edt(np.pad(ext, ((0, 0), (0, 0), (8, 0)), mode='edge'))[:, :, 8:] * VX
hueco = huella[:, :, None] & (prof_in > PARED) & (gzz < Zb[:, :, None] + 4)
print('hueco', round(float(hueco.sum() / max(solido.sum(), 1)), 3), 'del sólido')
campo = np.where(hueco, np.maximum(campo, np.minimum(prof_in - PARED, 4)), campo)
campo = ndi.gaussian_filter(campo, float(os.environ.get('SIGMA', 1.8)))
print('lleno', round(float((campo < 0).mean()), 3))
v, f, n, _ = measure.marching_cubes(campo, 0.0, spacing=(VX, VX, VX))
v += np.array([gx[0], gy[0], gz[0]])
print('marching cubes', len(v), len(f))
v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32), target_count=40000, agg=5)
print('reducido', len(v2), len(f2))
np.savez(os.environ.get('SALIDA', os.path.join(AQUI, 'malla_hombrera.npz')), v=v2, f=f2)
