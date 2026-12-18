"""Relieve cerrado del guerrero león (hoja de 4096 x 1024 con fondo transparente) y su profundidad.

Se ejecuta desde guerrero_leon/fotos (lee profundidad.png y la transparencia de hoja.png) y escribe
datos.py. Copia de elfo_mago/generar_relieve.py con las medidas de esta hoja (otra disposición:
frente 22-490, perfil izquierdo 670-894, derecho 1154-1379, espalda 1556-2029, arriba, abajo y los
dos perfiles con el brazo levantado 3230-3455 y 3714-3939). Sin bastón ni orejas aparte; brazos
aparte, manos en 3D (las dos abiertas) y botas con la forma del perfil.
"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

PASO = 4
E = 1.87 / (1010 - 17)    # 1,87 m con la corona
CX, CB, CY = 256, 1792, 1236
SUELO = 1010
F0, F1 = 15, 500          # frente
B0, B1 = 1545, 2040       # espalda
P0, P1 = 1145, 1390       # perfil derecho (mira a la derecha)

dep0 = np.asarray(Image.open('profundidad.png').convert('RGB')).astype(float).mean(2)
dep = ndi.median_filter(dep0, 7)
mask = np.asarray(Image.open('hoja.png'))[..., 3] > 128
mask = ndi.binary_opening(mask, iterations=1)
mask = ndi.binary_fill_holes(mask)
H, W = mask.shape
cols = np.arange(W)[None, :]; rows = np.arange(H)[:, None]

mi = ndi.binary_erosion(mask, iterations=5).astype(float)
num = ndi.uniform_filter(dep * mi, 15)
den = ndi.uniform_filter(mi, 15)
mm = mask.astype(float)
dep_fino = ndi.gaussian_filter(dep * mm, 6) / np.maximum(ndi.gaussian_filter(mm, 6), 1e-6)
dep_in = np.where(den > 0.05, num / np.maximum(den, 1e-6), dep_fino)
dep = np.where(mi > 0, dep, dep_in)
fr = np.zeros_like(mask); fr[:, F0:F1] = mask[:, F0:F1]
bk = np.zeros_like(mask); bk[:, B0:B1] = mask[:, B0:B1]
lab, n = ndi.label(ndi.binary_opening(fr))
tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
cuerpo = lab == (int(np.argmax(tam)) + 1)
cuerpo = ndi.binary_fill_holes(cuerpo)
cuerpo = ndi.binary_opening(cuerpo)
completa = cuerpo.copy()
# las manos van aparte, en 3D (abiertas, como en el dibujo). El guantelete acaba en la fila 498.
MANO_F = 498
cuerpo[MANO_F:640, :125] = False
MANO_I = 498
cuerpo[MANO_I:640, 392:500] = False
cuerpo = ndi.binary_opening(cuerpo)

def perfil_ext(r):
    xs = np.where(mask[r, P0:P1])[0]
    if len(xs) < 4:
        return None
    return -(xs.max() + P0 - CY) * E, -(xs.min() + P0 - CY) * E

EXT = np.full((H, 2), np.nan)
for r in range(H):
    e = perfil_ext(r)
    if e is not None:
        EXT[r] = e

F, B = [], []
for r in range(60, 995, 4):
    if not np.isfinite(EXT[r, 0]):
        continue
    gf = dep[r, F0:F1][cuerpo[r, F0:F1]]
    gb = dep[r, B0:B1][bk[r, B0:B1]]
    if len(gf) < 5 or len(gb) < 5:
        continue
    F.append((np.percentile(gf, 98), EXT[r, 0]))
    B.append((np.percentile(gb, 98), EXT[r, 1]))
F = np.array(F); B = np.array(B)
kf, cf = np.polyfit(F[:, 0], F[:, 1], 1)
kb, cb = np.polyfit(B[:, 0], B[:, 1], 1)
print('# delante y = %.5f*g + %.4f   detras y = %.5f*g + %.4f' % (kf, cf, kb, cb), file=sys.stderr)

YF = np.full((H, W), np.nan); YB = np.full((H, W), np.nan)
ys, xs = np.where(completa)
YF[ys, xs] = kf * dep[ys, xs] + cf
bx = np.round(CB - (xs - CX)).astype(int)
okb = (bx >= 0) & (bx < W)
gb = np.full(len(xs), np.nan)
gb[okb] = np.where(bk[ys[okb], bx[okb]], dep[ys[okb], bx[okb]], np.nan)
YB[ys, xs] = kb * gb + cb

off_f = np.zeros(H); off_b = np.zeros(H)
for r in range(H):
    rf = YF[r][cuerpo[r]]; rb = YB[r][cuerpo[r]]
    if not np.isfinite(EXT[r, 0]) or len(rf) < 5:
        continue
    if np.isfinite(rf).sum() > 4:
        off_f[r] = np.clip(EXT[r, 0] - np.nanpercentile(rf, 2), -0.06, 0.06)
    if np.isfinite(rb).sum() > 4:
        off_b[r] = np.clip(EXT[r, 1] - np.nanpercentile(rb, 98), -0.06, 0.06)
off_f = ndi.uniform_filter1d(ndi.median_filter(off_f, 49), 24)
off_b = ndi.uniform_filter1d(ndi.median_filter(off_b, 49), 24)
YF += off_f[:, None]; YB += off_b[:, None]
inval = completa & ~np.isfinite(YB)
if inval.any():
    valid = completa & np.isfinite(YB)
    idx = ndi.distance_transform_edt(~valid, return_distances=False, return_indices=True)
    YB[inval] = YB[idx[0][inval], idx[1][inval]]

dist = ndi.distance_transform_edt(cuerpo)
ancho_loc = ndi.maximum_filter(dist, size=49)
R = 22.0
MIN_T = 0.035
radio_loc = ndi.maximum_filter(dist, size=15)
FINO = 14.0
BOTAS = 9999     # las botas van aparte (pies con la forma del perfil)
CORTE_PIE = 952  # las piernas llegan hasta aquí (caña de la bota)
FILA_PIE = 940   # por debajo, el pie de la bota con la forma del perfil

def nodo(r, c, borde):
    yf, yb = YF[r, c], YB[r, c]
    if np.isfinite(EXT[r, 0]):
        yf = min(max(yf, EXT[r, 0] - 0.01), EXT[r, 1] - 0.02)
        yb = min(max(yb, EXT[r, 0] + 0.02), EXT[r, 1] + 0.01)
        if yb < yf + 0.01:
            yb = yf + 0.01
    bota = r >= BOTAS
    tmax = 1.25 * ancho_loc[r, c] * E
    if yb - yf > 2 * tmax and not bota:
        yb = yf + 2 * tmax
    if bota and np.isfinite(EXT[r, 0]):
        yf = min(yf, EXT[r, 0] + 0.01); yb = max(yb, EXT[r, 1] - 0.01)
    mid = (yf + yb) / 2
    t = max((yb - yf) / 2, MIN_T / 2)
    d = min(max(0.0, dist[r, c] - 3.0), 6.0 if bota else R) / ((6.0 if bota else R) / R)
    f = np.sqrt(max(0.0, 1 - (1 - d / R) ** 2))
    t = t * max(f, 0.08)
    Wl = radio_loc[r, c]
    if Wl < FINO + 5:
        dd = min(max(dist[r, c] - 0.5, 0.0), Wl)
        t_red = np.sqrt(max(0.0, dd * (2 * Wl - dd))) * E
        a = min(1.0, max(0.0, (FINO + 5 - Wl) / 5.0))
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

# Brazos aparte, por debajo de la axila (las hombreras y la manga de arriba se quedan en el
# tronco). Brazo y túnica se solapan en columnas, así que se separan por piezas, no por columna.
FILA_HOMBRO = 352
_zona = cuerpo & (rows >= FILA_HOMBRO) & (rows < 665)
lab, n = ndi.label(_zona)
brazo_d = lab == lab[450, 70]
brazo = lab == lab[450, 440]
assert lab[450, 70] and lab[450, 440] and lab[450, 70] != lab[450, 440] and lab[450, 256] not in (lab[450, 70], lab[450, 440])
# los 12 px de arriba del brazo se quedan también en el tronco (solape, sin hueco en la axila)
tronco = cuerpo & ~((brazo | brazo_d) & (rows >= FILA_HOMBRO + 12))
# Cabeza aparte (hasta la barbilla): toma los costados de los perfiles normales; en los de
# brazo levantado la cabeza no está en el mismo sitio y salían manchas de piel en el pelo
FILA_CUELLO = 168
# La barbilla baja hasta la fila 213 (soldado 2: 214), por debajo del corte: si se queda en el tronco sale plana,
# como un escalón (la "línea al lado de la barbilla"). Se busca por el color de piel la zona
# unida a la cara bajo el corte y pasa entera a la cabeza (con 3 px de margen para su contorno).
_c = np.asarray(Image.open('hoja.png').convert('RGB')).astype(int)
_piel = (_c[..., 0] > 140) & (_c[..., 0] > _c[..., 1] + 12) & (_c[..., 1] > _c[..., 2] + 8) \
    & (_c[..., 0] - _c[..., 2] > 45) & (rows >= FILA_CUELLO - 25) & (rows <= FILA_CUELLO + 30) \
    & (abs(cols - CX) < 110)
_lab, _n = ndi.label(_piel)
menton = (_lab == _lab[FILA_CUELLO, int(CX)]) & (rows > FILA_CUELLO - 2) if _lab[FILA_CUELLO, int(CX)] else np.zeros_like(_piel)
menton = ndi.binary_dilation(menton, iterations=3) & tronco & (rows > FILA_CUELLO - 2)
if menton.any(): print('# barbilla: filas', np.nonzero(menton)[0].min(), np.nonzero(menton)[0].max(), file=sys.stderr)
# Con la costura sin pared (COSTURA_CUELLO) el corte puede ser recto aunque pase por la barbilla:
# la punta de la barbilla sigue en el tronco con la misma superficie. Si la cabeza baja en el centro
# para llevársela, su borde se ve en la nuca como un escalón
SIN_MENTON = True
if SIN_MENTON:
    menton = np.zeros_like(menton)
cabeza = tronco & ((rows <= FILA_CUELLO + 3) | menton)
tronco = tronco & (rows >= FILA_CUELLO - 1) & (rows <= CORTE_PIE) & ~ndi.binary_erosion(menton, iterations=1)
cu = rejilla(tronco, nodo, completa=completa, limite=EXT)

# --- Pies: relieve en el plano Y-Z sacado del perfil derecho; el valor es X (ancho del frente) ---
CYD = 1236
CYI = 811.5
PI0, PI1 = 660, 905
# En el perfil se ven los dos pies: el cercano es claro en la profundidad (~170) y el lejano
# oscuro (~90). Cada pierna sale de su perfil: la derecha del perfil derecho y la izquierda del
# izquierdo, volteado a las columnas del derecho.
def cercana(c0, c1):
    m = np.zeros_like(mask); m[:, c0:c1] = mask[:, c0:c1] & (dep0[:, c0:c1] > 150)   # las dos piernas se tapan
    m = ndi.binary_opening(m, iterations=1)
    lab, n = ndi.label(m); m = lab == np.bincount(lab[lab > 0]).argmax()
    return ndi.binary_fill_holes(m)
perf_d = cercana(P0, P1)
perf_i0 = cercana(PI0, PI1)
perf_i = np.zeros_like(mask)
ys_, xs_ = np.where(perf_i0)
xd = np.round(CYD - (xs_ - CYI)).astype(int)
perf_i[ys_, xd] = True
perf_i = ndi.binary_closing(perf_i)
def datos_perfil(perf):
    pie_m = perf & (rows >= FILA_PIE)
    pad = perf.copy(); pad[SUELO + 1:SUELO + 24, :] = perf[SUELO - 2:SUELO - 1, :]   # suela plana
    dpie = ndi.distance_transform_edt(pad)
    cs_pie = np.where(pie_m.any(0))[0]
    return pie_m, dpie, cs_pie.min(), cs_pie.max()
def blob_frente(r, lado):
    xs = np.where(cuerpo[r, F0:F1] if r <= SUELO else False)[0] + F0
    xs = xs[xs < CX] if lado < 0 else xs[xs > CX]
    return (xs.min(), xs.max()) if len(xs) else None
def blob_espalda(r, lado):
    xs = np.where(bk[r])[0]
    xs = np.round(CB + CX - xs).astype(int)   # a columnas del frente
    xs = xs[xs < CX] if lado < 0 else xs[xs > CX]
    return (xs.min(), xs.max()) if len(xs) else None
def pie_de(lado, perf):
    pie_m, dpie, C_TALON, C_PUNTA = datos_perfil(perf)
    filas_f = {}
    for r in range(FILA_PIE - 3, SUELO + 1):
        b = blob_frente(r, lado)
        if b: filas_f[r] = b
    ult = max(filas_f)
    punta = np.mean([sum(filas_f[r]) / 2 for r in range(ult - 13, ult - 3) if r in filas_f])
    talon = np.mean([sum(blob_espalda(r, lado)) / 2 for r in range(978, 998)])
    def fn(r, c, borde):
        rr = min(r, ult - 6)
        while rr not in filas_f: rr -= 1
        a, b = filas_f[rr]
        W = (b - a) / 2 * E
        u = (c - C_TALON) / max(C_PUNTA - C_TALON, 1)
        xc = ((a + b) / 2 + (u - 0.5) * (punta - talon) - CX) * E
        # planta redondeada: en cada fila, el tramo del perfil (talón -> puntera) es una
        # superelipse; hacia la puntera más afilada
        xs_r = np.where(perf[min(r, SUELO), P0:P1])[0] + P0
        c0, c1 = xs_r.min(), xs_r.max() + 1
        s_ = (c + 0.5 - c0) / max(c1 - c0, 1)
        q = abs(2 * s_ - 1)
        pexp = 2.6 if s_ < 0.5 else 1.7
        g = max(0.0, 1 - q ** pexp) ** (1 / pexp)
        dt = (C_PUNTA - c) * E
        taper = 0.45 + 0.55 * np.sqrt(min(1.0, dt / 0.09))
        # canto de arriba (empeine) redondeado
        Rr = 8.0
        d = min(dpie[r, c], Rr)
        f = np.sqrt(max(0.0, 1 - (1 - d / Rr) ** 2))
        t = W * min(g * taper, 1.0) * max(f, 0.25)
        t = max(t, 0.004)
        if borde:
            t = min(t, 0.006)
        return xc - t, xc + t
    return fn
pid = rejilla(datos_perfil(perf_d)[0], pie_de(-1, perf_d), completa=perf_d)
pii = rejilla(datos_perfil(perf_i)[0], pie_de(1, perf_i), completa=perf_i)
print('# piernas: talon/punta', datos_perfil(perf_d)[2:], datos_perfil(perf_i)[2:], 'nodos', sum(x[2] for x in pid), sum(x[2] for x in pii), file=sys.stderr)
br = rejilla(brazo, nodo, completa=completa, limite=EXT)
brd = rejilla(brazo_d, nodo, completa=completa, limite=EXT)
ca = rejilla(cabeza, nodo, completa=completa, limite=EXT)
print('# nodos cabeza', sum(x[2] for x in ca), file=sys.stderr)
print('# nodos tronco', sum(x[2] for x in cu), 'brazo i', sum(x[2] for x in br), 'brazo d', sum(x[2] for x in brd), file=sys.stderr)

# manos: muñeca (arriba del guante) y fondo (Y) de cada una
def muneca(c0, c1):
    mano = completa & ~cuerpo & (rows >= MANO_F) & (cols >= c0) & (cols < c1)
    ys_m, xs_m = np.where(mano)
    arriba = ys_m < MANO_F + 12
    yc = float(np.nanmedian((YF[ys_m, xs_m] + YB[ys_m, xs_m]) / 2))
    abajo = ys_m > ys_m.max() - 15
    print('# mano: muñeca fila %d col %.1f, punta fila %d col %.1f, y %.3f' % (MANO_F, xs_m[arriba].mean(), ys_m.max(), xs_m[abajo].mean(), yc), file=sys.stderr)
    return [round(float(xs_m[arriba].mean() - CX) * E, 4), round(yc, 4), round(float(SUELO - MANO_F) * E, 4)], \
        [round(float(xs_m[abajo].mean() - CX) * E, 4), round(yc, 4), round(float(SUELO - ys_m.max()) * E, 4)]
MD = muneca(0, 125)
MI = muneca(392, 500)

def lista(nombre, filas):
    return nombre + ' = [\n' + ''.join('  [' + ','.join(str(v) for v in f) + '],\n' for f in filas) + ']\n'
s = lista('REL_CUERPO', cu) + lista('REL_BRAZO_D', brd) + lista('REL_BRAZO_I', br)
s += lista('REL_CABEZA', ca)
# Costura cabeza/tronco: nodos que tienen las dos piezas (fila del corte). En ellos no se cierra el
# borde (relieve(..., costura)): esa pared, al suavizar, dejaba una línea alrededor de la cabeza
def _nodos(g):
    return set(r * 10000 + f[1] + k * PASO for f in g for r in [f[0]] for k in range(f[2]))
_cos = sorted(k for k in (_nodos(ca) & _nodos(cu)) if FILA_CUELLO - 5 <= k // 10000 <= FILA_CUELLO + 4)
print('# costura cabeza/tronco: nodos', len(_cos), file=sys.stderr)
s += 'COSTURA_CUELLO = [' + ','.join(str(k) for k in _cos) + ']\n'
s += lista('REL_PIE_D', pid) + lista('REL_PIE_I', pii)
s += lista('AJ_CUERPO', AJ[0]) + lista('AJ_PIE_D', AJ[1]) + lista('AJ_PIE_I', AJ[2])
s += lista('AJ_BRAZO_I', AJ[3]) + lista('AJ_BRAZO_D', AJ[4]) + lista('AJ_CABEZA', AJ[5])
s += 'MANO_D = %s\nMANO_I = %s\n' % (list(MD), list(MI))
open('datos.py', 'w').write(s)
