"""Cabeza del guerrero león en 3D desde su hoja de cabeza (6 vistas de 4096 x 1024, fondo transparente):
frente 72-612, perfil izquierdo (mira a la izquierda) 763-1317, perfil derecho 1409-1963, espalda
2118-2662 (arriba y abajo van en perspectiva y no se usan).

Talla un volumen (como un escultor con 4 cámaras): un vóxel es sólido si cae dentro de la silueta en
las cuatro vistas y no está por delante de la superficie que ve cada vista según su mapa de
profundidad (frente y espalda dan Y, los perfiles dan X). Luego marching cubes, suavizado suave y
reducción de triángulos. Escribe cabeza.glb en las coordenadas del GLB quieto del guerrero
(x = X, y arriba, z delante) y cabeza_px.npz con la transformación.

Uso (desde guerrero_leon/cabeza): python3 generar_cabeza.py [paso_px=3] [triangulos=60000] [fila_corte=950]
"""
import os
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure

V = int(sys.argv[1]) if len(sys.argv) > 1 else 3
TRI = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
CORTE = int(sys.argv[3]) if len(sys.argv) > 3 else 950

# columnas y centros (medidos con la simetría de las siluetas)
F0, F1 = 72, 612
I0, I1 = 763, 1317
D0, D1 = 1409, 1963
B0, B1 = 2118, 2662
CX = 341.5                 # frente: X = c - CX (derecha del personaje en -X)
CB = 2730 - CX             # espalda: X = CB - c
CYD = 1576.5               # perfil derecho (mira a la derecha): Y = CYD - c (delante = -Y)
CYI = 2725 - CYD           # perfil izquierdo (mira a la izquierda): Y = c - CYI
# a metros del GLB quieto del guerrero (encajado con las siluetas de su hoja: escala 0,25 de la hoja
# de cabeza a la del cuerpo, 1,87 m / 993 px)
E = 1.87 / 993
K = 0.25 * E
Y0 = (1010 - 3.6) * E      # altura de la fila 0
Z0 = 0.000424              # z = Z0 - Y*K

al = np.asarray(Image.open('fotos/color.webp'))[..., 3] > 128
al = ndi.binary_fill_holes(ndi.binary_opening(al, iterations=2))
# El gris tiene 8 bits y cada nivel son ~3 px de fondo: en las zonas de poca pendiente (lados de la
# cabeza, mejillas) cada nivel es una meseta ancha y la talla salía en terrazas (rayas horizontales).
# Se rehace cada meseta como rampa (desescalonar.py) y luego un alisado suave solo con lo de dentro.
from desescalonar import desescalonar
_m = np.asarray(Image.open('fotos/color.webp'))[..., 3] > 128
dep = desescalonar(np.asarray(Image.open('fotos/profundidad.png').convert('L')).astype(float), _m)
# Además el gris trae el grano de la piel y los mechones del pelo, y cada nivel son ~3,4 px de fondo:
# 3-5 niveles de mechón eran 10-15 px de surco y salían como rayas. Se talla con la forma grande
# (alisado SIG_FORMA) y solo una parte (DETALLE) de lo fino; el resto lo da el mapa de normales.
SIG_DEP, SIG_FORMA, DETALLE = 1.5, 6.0, 0.5
_mf = _m.astype(float)
def _lisa(a, sg):
    return ndi.gaussian_filter(a * _mf, sg) / np.maximum(ndi.gaussian_filter(_mf, sg), 1e-3)
_fino = _lisa(dep, SIG_DEP); _forma = _lisa(dep, SIG_FORMA)
dep = _forma + DETALLE * (_fino - _forma)
H, W = al.shape
# distancia con signo a la silueta (px, positiva dentro): da una superficie continua, sin escalones
SD = (ndi.distance_transform_edt(al) - ndi.distance_transform_edt(~al)).astype(np.float32)


def cal(c0, c1, extremo, cerca_mayor=True):
    """recta gris -> coordenada con el punto más cercano de cada fila (percentil 99,5 del gris)"""
    g, e = [], []
    mi = ndi.binary_erosion(al, iterations=4)
    for r in range(80, CORTE, 6):
        v = dep[r, c0:c1][mi[r, c0:c1]]
        if len(v) < 20 or not np.isfinite(extremo[r]):
            continue
        g.append(np.percentile(v, 99.5)); e.append(extremo[r])
    a, b = np.polyfit(g, e, 1)
    res = np.array(e) - (a * np.array(g) + b)
    print('  recta %.3f*g + %.1f  error medio %.1f px' % (a, b, np.abs(res).mean()))
    return a, b


def extremos(c0, c1, f):
    lo = np.full(H, np.nan); hi = np.full(H, np.nan)
    for r in range(H):
        xs = np.where(al[r, c0:c1])[0]
        if len(xs):
            v = f(xs + c0); lo[r], hi[r] = v.min(), v.max()
    return lo, hi


Yd_lo, Yd_hi = extremos(D0, D1, lambda c: CYD - c)
X_lo, X_hi = extremos(F0, F1, lambda c: c - CX)
print('frente (Y):'); af, bf = cal(F0, F1, Yd_lo)
# La profundidad es relativa (la relación gris-distancia cambia con la altura): en cada fila y vista,
# lo más cercano se lleva a lo más saliente de la silueta de la otra vista en esa fila, y el resto se
# coloca por detrás con la pendiente del frente (A px por nivel de gris). Sin anclar, las puntas de la
# corona quedaban por detrás y se tallaban; sin usar espalda y costados, salían varillas desde las
# puntas laterales y la nuca quedaba cuadrada.
A = abs(af)
NSE = 2.1
mi4 = ndi.binary_erosion(al, iterations=2)
def gmax(c0, c1):
    G = np.full(H, np.nan)
    for r in range(H):
        v = dep[r, c0:c1][mi4[r, c0:c1]]
        if len(v) >= 3:
            G[r] = np.percentile(v, 99.5)
    return G
GF, GB, GD, GI = gmax(F0, F1), gmax(B0, B1), gmax(D0, D1), gmax(I0, I1)
def suaviza(a, n=9):
    # quita los saltos de fila a fila (bandas horizontales) sin mover los cambios grandes
    b = a.copy(); ok = np.isfinite(a)
    b[ok] = ndi.uniform_filter1d(ndi.median_filter(a[ok], n), 5)
    return b
# Ancla de cada fila: la superficie que ve una vista es sup = OFF[r] - sg*A*gris, con
# OFF[r] = extremo[r] + sg*A*G[r]. OFF salta un poco de fila a fila (ruido del gris y del borde dentado
# del pelo) y esos saltos eran las rayas horizontales de la cara: se alisa OFF a lo alto.
SIG_FILAS = 15.0     # bordes de silueta (superelipse)
SIG_ANCLA = float(os.environ.get('SIG_ANCLA', 35))   # ancla: el punto más cercano de cada fila cambia (oreja, pelo, corona)
def ancla(G, ext, sg):
    o = ext + sg * A * G; ok = np.isfinite(o); b = np.full(H, np.nan)
    rr = np.where(ok)[0]
    v = ndi.median_filter(o[ok], 7)
    b[ok] = ndi.gaussian_filter1d(v, SIG_ANCLA, mode='nearest')
    return b
def lisa(a):
    b = np.full(H, np.nan); ok = np.isfinite(a)
    b[ok] = ndi.gaussian_filter1d(ndi.median_filter(a[ok], 7), SIG_FILAS, mode='nearest'); return b
SX_lo, SX_hi, SY_lo, SY_hi = lisa(X_lo), lisa(X_hi), lisa(Yd_lo), lisa(Yd_hi)
OFF = {'F': ancla(GF, Yd_lo, 1), 'B': ancla(GB, Yd_hi, -1), 'D': ancla(GD, X_lo, 1), 'I': ancla(GI, X_hi, -1)}

# rejilla en px de la hoja de cabeza
xs = np.arange(-275, 276, V, dtype=float)
ys = np.arange(-400, 221, V, dtype=float)
rs = np.arange(50, CORTE, V, dtype=float)
Xg, Yg = np.meshgrid(xs, ys, indexing='ij')           # (nx, ny)
MARG = 4.0                                            # px de margen a la profundidad
occ = np.zeros((len(xs), len(ys), len(rs)), np.float32)   # campo: px dentro (+) / fuera (-)
mi = ndi.binary_erosion(al, iterations=2)
for k, r in enumerate(rs):
    r = int(r)
    cf = np.round(CX + Xg).astype(int); cb = np.round(CB - Xg).astype(int)
    cd = np.round(CYD - Yg).astype(int); ci = np.round(CYI + Yg).astype(int)
    f = np.full(Xg.shape, 50.0, np.float32)
    for col, c0, c1 in ((cf, F0, F1), (cb, B0, B1), (cd, D0, D1), (ci, I0, I1)):
        v = SD[r, np.clip(col, 0, W - 1)]
        f = np.minimum(f, np.where((col >= c0) & (col < c1), v, -50))
    # profundidad (solo lejos del borde, donde es fiable): no por delante de lo que ve cada vista
    for col, c0, c1, o, eje, sg in ((cf, F0, F1, OFF['F'], Yg, 1), (cb, B0, B1, OFF['B'], Yg, -1),
                                    (cd, D0, D1, OFF['D'], Xg, 1), (ci, I0, I1, OFF['I'], Xg, -1)):
        if not np.isfinite(o[r]):
            continue
        cc = np.clip(col, 0, W - 1)
        g = dep[r, cc]; u = mi[r, cc] & (col >= c0) & (col < c1)
        sup = o[r] - sg * A * g                     # superficie que ve la vista
        f = np.minimum(f, np.where(u, sg * (eje - sup) + MARG, 50))
    # la mitad de atrás, además, redondeada (superelipse en la caja de las siluetas de la fila):
    # la talla con cuatro vistas deja esquinas en la nuca
    if np.isfinite(Yd_lo[r]) and np.isfinite(X_lo[r]):
        ym = (SY_lo[r] + SY_hi[r]) / 2; ay = max((SY_hi[r] - SY_lo[r]) / 2, 1)
        xm = (SX_lo[r] + SX_hi[r]) / 2; ax = max((SX_hi[r] - SX_lo[r]) / 2, 1)
        if ax > 60 and ay > 60:          # solo la cabeza; las puntas de la corona no
            q = (np.abs(Xg - xm) / ax) ** NSE + (np.clip(Yg - ym, 0, None) / ay) ** NSE
            if os.environ.get('SIN_SE') != '1':
                f = np.minimum(f, (1 - q ** (1 / NSE)) * min(ax, ay))
    occ[:, :, k] = np.clip(f, -8, 8)
print('vóxeles sólidos', int((occ > 0).sum()))
lab, n = ndi.label(occ > 0)
if n > 1:
    sz = ndi.sum(occ > 0, lab, range(1, n + 1)); occ[(lab != np.argmax(sz) + 1) & (occ > 0)] = -1
occ = ndi.gaussian_filter(occ, (0.7, 0.7, 1.0))
occ = np.pad(occ, 1, constant_values=-8)
vt, fc, _, _ = measure.marching_cubes(occ, 0.0)
vt -= 1
px = xs[0] + vt[:, 0] * V; py = ys[0] + vt[:, 1] * V; pr = rs[0] + vt[:, 2] * V
print('marching cubes', len(vt), 'vértices', len(fc), 'triángulos')
# a coordenadas del GLB: x = X, y = altura, z = delante (-Y)
P = np.stack([px * K, Y0 - pr * K, Z0 - py * K], 1)
# marching cubes da caras con la orientación de (i,j,k) = (x, y_script=-z, fila=-y): dos ejes
# invertidos -> conserva el sentido; comprobamos con el volumen con signo
vol = np.einsum('ij,ij->i', P[fc[:, 0]], np.cross(P[fc[:, 1]], P[fc[:, 2]])).sum() / 6
if vol < 0:
    fc = fc[:, ::-1]
try:
    if TRI >= len(fc):
        raise ImportError
    import fast_simplification
    P2, fc2 = fast_simplification.simplify(P.astype(np.float32), fc.astype(np.int32), 1 - TRI / len(fc))
    P, fc = P2.astype(float), fc2
    print('reducida a', len(fc), 'triángulos')
except ImportError:
    print('sin fast_simplification: no se reduce')
np.savez('cabeza_malla.npz', P=P, F=fc)
print('caja x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f' % (P[:, 0].min(), P[:, 0].max(), P[:, 1].min(), P[:, 1].max(), P[:, 2].min(), P[:, 2].max()))
