# Genera el Toyota Auris 2007 (E150, 5 puertas) a partir de medidas reales y de la foto
# coche_auris/foto_referencia.jpg, y escribe el script de salon-3d auris_e150.py.
#   python3 coche_auris/generar_e150.py
# Medidas: largo 4220, ancho 1760, alto 1515, batalla 2600 mm; neumático 205/55 R16.
# Ejes: X = largo (+X = morro), Y = ancho, Z = altura, metros. Suelo en z = 0.
import os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator as P

AQUI = os.path.dirname(os.path.abspath(__file__))
XF, XR = 2.11, -2.11          # morro y zaga
EJE_D, EJE_T = 1.22, -1.38    # ejes (batalla 2,60 m)
R_RUEDA = 0.316               # 205/55 R16
VIA = 0.765                   # media vía
R_ARCO = 0.372                # radio del paso de rueda

def curva(pts):
    pts = sorted(pts)
    x = np.array([p[0] for p in pts]); y = np.array([p[1] for p in pts])
    return P(x, y, extrapolate=True)

# --- líneas de la carrocería (perfil y planta) ---
TOP = curva([(XR - 0.005, 0.50), (-2.105, 0.62), (-2.085, 0.73), (-2.045, 0.84), (-1.99, 0.94),
             (-1.93, 1.04), (-1.85, 1.17), (-1.77, 1.29), (-1.69, 1.38), (-1.60, 1.435),
             (-1.30, 1.475), (-0.80, 1.505), (-0.35, 1.515), (0.00, 1.49), (0.20, 1.43),
             (0.50, 1.30), (0.80, 1.15), (1.06, 0.99), (1.12, 0.965), (1.40, 0.925),
             (1.70, 0.88), (1.85, 0.858), (1.96, 0.832), (2.03, 0.80), (2.065, 0.765),
             (2.09, 0.70), (2.105, 0.60), (XF + 0.005, 0.50)])
BOT = curva([(XR - 0.005, 0.46), (-2.10, 0.36), (-2.06, 0.30), (-1.95, 0.27), (-1.70, 0.22),
             (-1.40, 0.20), (0.0, 0.185), (1.20, 0.19), (1.70, 0.21), (1.95, 0.22),
             (2.05, 0.25), (2.095, 0.32), (XF + 0.005, 0.46)])
CINT = curva([(-2.2, 0.96), (-1.90, 1.04), (-1.60, 1.075), (-1.30, 1.06), (-0.60, 1.03),
              (0.30, 1.0), (1.06, 0.975), (1.5, 0.92), (2.2, 0.82)])     # línea de cintura
TECHO_W = curva([(-2.2, 0.55), (-1.75, 0.58), (-1.3, 0.62), (-0.4, 0.64), (0.2, 0.63),
                 (0.7, 0.68), (1.06, 0.74), (1.5, 0.76), (2.2, 0.70)])  # media anchura arriba
RT = curva([(-2.2, 0.08), (-1.6, 0.11), (-0.5, 0.12), (0.4, 0.11), (1.06, 0.07), (2.2, 0.06)])
CORONA = curva([(-2.2, 0.02), (-1.5, 0.05), (0.0, 0.05), (1.06, 0.03), (2.2, 0.04)])

def ancho(x):
    """media anchura máxima en planta (redondeo superelíptico en morro y zaga)"""
    W = 0.875
    x = np.asarray(x, float)
    w = np.full_like(x, W)
    f0, n = 1.70, 2.6
    m = x > f0
    t = np.clip((x[m] - f0) / (XF + 0.006 - f0), 0, 1)
    w[m] = W * np.clip(1 - t ** n, 0, 1) ** (1 / n)
    r0, nr = -1.78, 3.2
    m = x < r0
    t = np.clip((r0 - x[m]) / (r0 - (XR - 0.006)), 0, 1)
    w[m] = W * np.clip(1 - t ** nr, 0, 1) ** (1 / nr)
    return w

# --- sección transversal ---
NA, NB, NC, ND = 6, 34, 18, 20       # suelo, costado bajo, costado de cristal, techo
def seccion(x):
    zt = float(TOP(x)); zb = float(BOT(x)); w = float(ancho(x))
    alto = max(zt - zb, 1e-4)
    zc = min(float(CINT(x)), zt - 0.05)
    zc = max(zc, zb + 0.55 * alto)
    zc = min(zc, zt - 0.08 * alto)
    zm = zb + 0.42 * (zc - zb)                      # altura de la anchura máxima
    wc = w - 0.045 * min(1, w / 0.6)                # hombro
    wg = wc - 0.03 * min(1, w / 0.6)                # arranque del cristal
    wt = min(float(TECHO_W(x)), wg - 0.03 * min(1, w / 0.6))
    wt = max(wt, 0.2 * w)
    rt = min(float(RT(x)), 0.45 * (zt - zc), 0.6 * wt)
    cor = min(float(CORONA(x)), 0.3 * (zt - zc))
    rb = min(0.07, 0.4 * (zm - zb), 0.5 * w)
    pts = []; seg = []
    # A: suelo plano
    for i in range(NA):
        s = i / NA
        pts.append((s * (w - rb), zb)); seg.append(0)
    # B: esquina de abajo + costado (superelipse) y metida hasta el hombro
    for i in range(NB):
        s = i / NB
        if s < 0.45:
            a = (s / 0.45) * np.pi / 2                    # de abajo a la anchura máxima
            ce = np.cos(a); se = np.sin(a)
            y = (w - rb) + rb * np.sign(se) * abs(se) ** 0.7 if False else 0
            # superelipse con centro (w-rb... ) -> uso cuarto de superelipse ancho rb, alto zm-zb
            p = 3.0
            yy = (w - rb) + rb * (abs(np.sin(a)) ** (2 / p))
            zz = zm - (zm - zb) * (abs(np.cos(a)) ** (2 / p))
            pts.append((yy, zz))
        else:
            t = (s - 0.45) / 0.55
            zz = zm + (zc - zm) * t
            yy = w - (w - wc) * t ** 2
            pts.append((yy, zz))
        seg.append(1)
    # C: repisa del hombro y costado de cristal hasta la esquina del techo
    for i in range(NC):
        s = i / NC
        if s < 0.12:
            t = s / 0.12
            pts.append((wc - (wc - wg) * t, zc + 0.012 * t))
        else:
            t = (s - 0.12) / 0.88
            z0 = zc + 0.012; z1 = zt - cor - rt
            zz = z0 + (z1 - z0) * t
            yy = wg + (wt - wg) * t - 0.012 * np.sin(np.pi * t)   # ligera curva hacia fuera? (hacia dentro)
            yy = wg + (wt - wg) * (t ** 1.15)
            pts.append((yy, zz))
        seg.append(2)
    # D: esquina del techo y techo hasta el centro (con corona)
    for i in range(ND + 1):
        s = i / ND
        if s < 0.4:
            a = (s / 0.4) * np.pi / 2
            yy = (wt - rt) + rt * np.cos(a)
            zz = (zt - cor - rt) + rt * np.sin(a)
        else:
            t = (s - 0.4) / 0.6
            yy = (wt - rt) * (1 - t)
            zz = zt - cor * (yy / max(wt, 1e-6)) ** 2
        pts.append((yy, zz)); seg.append(3)
    return np.array(pts), np.array(seg), dict(zt=zt, zb=zb, zc=zc, w=w, wt=wt, rt=rt)

# --- estaciones a lo largo del coche, más densas donde cambia la forma ---
xs = np.linspace(XR, XF, 6000)
zt_ = TOP(xs); zb_ = BOT(xs); w_ = ancho(xs)
ds = np.sqrt(np.diff(xs) ** 2 + np.diff(zt_) ** 2 + np.diff(zb_) ** 2 + 2 * np.diff(w_) ** 2)
peso = np.ones_like(ds)
xm = 0.5 * (xs[1:] + xs[:-1])
peso[xm > 1.45] = 2.4; peso[xm < -1.75] = 1.5
cum = np.concatenate([[0], np.cumsum(ds * peso)])
NEST = 210
xest = np.interp(np.linspace(0, cum[-1], NEST), cum, xs)
xest[0] = XR; xest[-1] = XF

anillos = []; segs = None; info = []
for x in xest:
    p, sg, inf = seccion(x)
    anillos.append(p); segs = sg; info.append(inf)
NH = len(segs)                       # puntos de media sección (incluye centro abajo y arriba)
# anillo completo: derecha (y+) del 0..NH-1, izquierda espejo NH-2..1
idx_ring = list(range(NH)) + list(range(NH - 2, 0, -1))
lado_ring = [1] * NH + [-1] * (NH - 2)
NR = len(idx_ring)
V = np.zeros((NEST, NR, 3))
for i, x in enumerate(xest):
    p = anillos[i]
    for k, (j, sgn) in enumerate(zip(idx_ring, lado_ring)):
        V[i, k] = (x, sgn * p[j, 0], p[j, 1])
# en las puntas el anillo se cierra en un punto
for i in (0, NEST - 1):
    c = V[i].mean(0); V[i] = c
SEGR = np.array([segs[j] for j in idx_ring])
PARAM = np.array([j for j in idx_ring])          # índice dentro de la media sección

Vf = V.reshape(-1, 3)
F = []; Fst = []; Fk = []
for i in range(NEST - 1):
    for k in range(NR):
        a = i * NR + k; b = i * NR + (k + 1) % NR
        c = (i + 1) * NR + (k + 1) % NR; d = (i + 1) * NR + k
        F.append((a, d, c)); F.append((a, c, b))
        Fst += [i, i]; Fk += [k, k]
F = np.array(F); Fst = np.array(Fst); Fk = np.array(Fk)

# orientar caras hacia fuera
def normales_cara(Vv, Ff):
    n = np.cross(Vv[Ff[:, 1]] - Vv[Ff[:, 0]], Vv[Ff[:, 2]] - Vv[Ff[:, 0]])
    return n
cen = Vf[F].mean(1)
n = normales_cara(Vf, F)
# prueba con caras del costado derecho
m = (cen[:, 1] > 0.5) & (cen[:, 2] > 0.4) & (cen[:, 2] < 0.8) & (abs(cen[:, 0]) < 1)
if (n[m, 1] < 0).mean() > 0.5:
    F = F[:, [0, 2, 1]]

import trimesh
LOFT = trimesh.Trimesh(Vf.copy(), F.copy(), process=False)
# --- pasos de rueda: se proyectan al círculo los vértices de dentro y se quitan las caras ---
Y_ARCO = 0.50
dentro_v = np.zeros(len(Vf), bool)
for xa in (EJE_D, EJE_T):
    dx = Vf[:, 0] - xa; dz = Vf[:, 2] - R_RUEDA
    r = np.hypot(dx, dz)
    m = (np.abs(Vf[:, 1]) > Y_ARCO) & (r < R_ARCO)
    dentro_v |= m
quitar = dentro_v[F].all(1)
# también caras con el centro dentro del arco
cen = Vf[F].mean(1)
for xa in (EJE_D, EJE_T):
    r = np.hypot(cen[:, 0] - xa, cen[:, 2] - R_RUEDA)
    quitar |= (np.abs(cen[:, 1]) > Y_ARCO) & (r < R_ARCO)
usados = np.unique(F[~quitar])
borde = np.zeros(len(Vf), bool); borde[usados] = True
borde &= dentro_v
for xa in (EJE_D, EJE_T):
    dx = Vf[:, 0] - xa; dz = Vf[:, 2] - R_RUEDA
    r = np.hypot(dx, dz)
    m = borde & (np.abs(dx) < R_ARCO + 0.01) & (r < R_ARCO)
    arriba = m & (dz >= 0)
    s = R_ARCO / np.maximum(r[arriba], 1e-6)
    Vf[arriba, 0] = xa + dx[arriba] * s; Vf[arriba, 2] = R_RUEDA + dz[arriba] * s
    abajo = m & (dz < 0)       # mitad de abajo: se mueve en horizontal, sin bajar del suelo del coche
    Vf[abajo, 0] = xa + np.sign(dx[abajo]) * np.sqrt(np.maximum(R_ARCO ** 2 - dz[abajo] ** 2, 0))
# moldura del paso de rueda: un leve abultado alrededor
for xa in (EJE_D, EJE_T):
    r = np.hypot(Vf[:, 0] - xa, Vf[:, 2] - R_RUEDA)
    m = (np.abs(Vf[:, 1]) > 0.6) & (r >= R_ARCO - 1e-4) & (r < R_ARCO + 0.08) & (Vf[:, 2] > 0.2)
    Vf[m, 1] += np.sign(Vf[m, 1]) * 0.010 * (1 - (r[m] - R_ARCO) / 0.08)
F = F[~quitar]; Fst = Fst[~quitar]; Fk = Fk[~quitar]

# --- normales de vértice de toda la carrocería ---
def normales_vert(Vv, Ff):
    n = normales_cara(Vv, Ff)
    N = np.zeros_like(Vv)
    for j in range(3):
        np.add.at(N, Ff[:, j], n)
    l = np.linalg.norm(N, axis=1); l[l == 0] = 1
    return N / l[:, None]
Nv = normales_vert(Vf, F)

# --- materiales de la carrocería por zonas ---
cen = Vf[F].mean(1); fn = normales_cara(Vf, F)
fn /= np.maximum(np.linalg.norm(fn, axis=1), 1e-9)[:, None]
sg = SEGR[Fk]; ay = np.abs(cen[:, 1]); cx = cen[:, 0]; cz = cen[:, 2]
mat = np.full(len(F), 'pintura', dtype=object)
zc_f = np.array([info[i]['zc'] for i in Fst]); zt_f = np.array([info[i]['zt'] for i in Fst])
wt_f = np.array([info[i]['wt'] for i in Fst]); rt_f = np.array([info[i]['rt'] for i in Fst])
# posición dentro del costado de cristal (0 = cintura, 1 = esquina del techo)
pc = (PARAM[Fk] - (NA + NB)) / NC

def en_poligono(px, py, poly):
    poly = np.asarray(poly); n = len(poly); dentro = np.zeros(len(px), bool)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]; xj, yj = poly[j]
        c = ((yi > py) != (yj > py)) & (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi)
        dentro ^= c; j = i
    return dentro

# ventanillas laterales (vista de perfil, x-z)
lado = (sg == 2) & (fn[:, 2] < 0.75)
ventana = lado & (pc > 0.22) & (pc < 0.93)
cristal_lat = ventana & (cx < 1.00) & (cx > -1.50)
pilar_b = (cx > -0.07) & (cx < 0.05)
pilar_c = (cx < -1.00) & (cx > -1.12)
marco_cuarto = (cx > 0.78) & (cx < 0.815)
mat[cristal_lat] = 'cristal'
mat[ventana & (pilar_b | pilar_c | marco_cuarto)] = 'negro'
# el cristal de atrás se estrecha hacia la zaga (cuarto trasero en punta)
cola = ventana & (cx < -1.12) & (cx > -1.60)
lim = 0.30 + 0.62 * np.clip((cx + 1.12) / -0.40, 0, 1)
# marco negro alrededor de los cristales laterales
marco = lado & (cx < 1.02) & (cx > -1.62) & (((pc > 0.15) & (pc <= 0.22)) | ((pc >= 0.93) & (pc < 0.99)))
mat[marco] = 'negro'
# parabrisas: la parte de arriba de la sección entre la base y el techo

# luneta trasera


tras = cx < -1.55
mat[tras & (cz < 0.31) & (fn[:, 0] < -0.2)] = 'rejilla'      # difusor negro
# juntas de puertas (una fila de caras oscura)
for xg in (1.02, 0.0, -1.0):
    i0 = np.searchsorted(xest, xg) - 1
    j = (Fst == i0) & ((sg == 1) | (sg == 2)) & (cz > 0.28) & (mat == 'pintura')
    mat[j] = 'junta'
# taloneras: junta horizontal a la altura de la parte baja de las puertas


piezas = []   # (nombre, V, F, N, material)
def partir(nombre, Vv, Ff, Nn, mats):
    for mname in sorted(set(mats)):
        sel = Ff[mats == mname]
        u, inv = np.unique(sel, return_inverse=True)
        piezas.append((nombre + '_' + mname, Vv[u], inv.reshape(-1, 3), Nn[u], mname))
partir('Carroceria', Vf, F, Nv, mat)

# --- piezas pegadas a la carrocería (faros, pilotos, rejillas, matrículas) ---
# Coordenadas (u, z): u = distancia medida sobre la carrocería desde el centro del morro (o
# de la zaga) alrededor del costado derecho; z = altura. El lado izquierdo es el espejo.
from scipy.spatial import cKDTree
arbol = cKDTree(Vf)
MEDIA = list(range(NH))           # índices del anillo del lado derecho (abajo -> arriba)
_cache_c = {}
def contorno(z, delante=True):
    """corte de la carrocería a la altura z, lado derecho, desde el centro del morro (o zaga)"""
    clave = (round(z, 6), delante)
    if clave in _cache_c: return _cache_c[clave]
    seg = trimesh.intersections.mesh_plane(LOFT, [0, 0, 1], [0, 0, z])
    seg = seg[(seg[:, :, 1] >= -1e-7).all(1)]
    seg = seg[(seg[:, :, 0] > 0).all(1)] if delante else seg[(seg[:, :, 0] < 0).all(1)]
    clave_p = lambda q: (round(q[0], 5), round(q[1], 5))
    vecinos = {}
    for a_, b_ in seg:
        ka, kb = clave_p(a_), clave_p(b_)
        if ka == kb: continue
        vecinos.setdefault(ka, []).append((kb, b_)); vecinos.setdefault(kb, []).append((ka, a_))
    todos = seg.reshape(-1, 3)
    i0 = np.argmax(todos[:, 0] * (1 if delante else -1) - 5 * np.abs(todos[:, 1]))
    actual = clave_p(todos[i0]); pts = [todos[i0]]; visto = {actual}
    while True:
        sig = [v for v in vecinos.get(actual, []) if v[0] not in visto]
        if not sig: break
        actual, q = sig[0]; visto.add(actual); pts.append(q)
    pts = np.array(pts)
    if len(pts) > 1 and pts[-1, 1] < pts[0, 1]: pts = pts[::-1]
    pts[0, 1] = 0.0
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1))])
    _cache_c[clave] = (pts, arc)
    return pts, arc
def punto(u, z, delante):
    pts, arc = contorno(z, delante)
    return np.array([np.interp(u, arc, pts[:, k]) for k in range(3)])
def intervalo(poly, z):
    xs_ = []
    n_ = len(poly)
    for i in range(n_):
        (x1, z1), (x2, z2) = poly[i], poly[(i + 1) % n_]
        if (z1 <= z <= z2) or (z2 <= z <= z1):
            if abs(z2 - z1) < 1e-9: xs_ += [x1, x2]
            else: xs_.append(x1 + (x2 - x1) * (z - z1) / (z2 - z1))
    return (min(xs_), max(xs_)) if xs_ else None
def elipse(u0, z0, ru, rz, n_=28):
    return [(u0 + ru * np.cos(t), z0 + rz * np.sin(t)) for t in np.linspace(0, 2 * np.pi, n_, endpoint=False)]
def calco(nombre, poly, mname, delante=True, sep=0.0040, filas=22, cols=26):
    poly = np.asarray(poly, float)
    z0, z1 = poly[:, 1].min(), poly[:, 1].max()
    zs = np.linspace(z0 + 1e-4, z1 - 1e-4, filas)
    rejilla = []
    for z in zs:
        iv = intervalo(poly, z)
        us = np.linspace(iv[0], iv[1], cols)
        pts, arc = contorno(z, delante)
        fila = np.stack([np.interp(us, arc, pts[:, k]) for k in range(3)], 1)
        rejilla.append(fila)
    G = np.array(rejilla)                       # filas x cols x 3
    _, ii = arbol.query(G.reshape(-1, 3))
    nn = Nv[ii].reshape(G.shape)
    G = G + nn * sep
    for sgn, lad in ((1, 'der'), (-1, 'izq')):
        if sgn < 0 and poly[:, 0].min() < 0.003:
            continue                              # las piezas del centro ya cubren los dos lados
        vv = G.reshape(-1, 3).copy(); vv[:, 1] *= sgn
        nv = nn.reshape(-1, 3).copy(); nv[:, 1] *= sgn
        ff = []
        for r in range(filas - 1):
            for c_ in range(cols - 1):
                a_ = r * cols + c_; b_ = a_ + 1; d_ = a_ + cols; e_ = d_ + 1
                ff += [(a_, b_, e_), (a_, e_, d_)]
        ff = np.array(ff)
        ff = orientar(vv, ff, lambda q, nv=nv, ff=ff: None) if False else ff
        nf = normales_cara(vv, ff); nm = nv[ff].mean(1)
        malas = (nf * nm).sum(1) < 0; ff[malas] = ff[malas][:, [0, 2, 1]]
        piezas.append(('%s_%s' % (nombre, lad), vv, ff, normales_vert(vv, ff), mname))
def centro(poly):
    """pieza que cruza el centro: se hace con u de -max a +max"""
    poly = np.asarray(poly, float)
    return poly

def calco_centro(nombre, u_max_f, z0, z1, mname, delante=True, sep=0.0040, filas=8, cols=40):
    zs = np.linspace(z0, z1, filas)
    rej = []
    for z in zs:
        pts, arc = contorno(z, delante)
        um = u_max_f(z)
        us = np.linspace(-um, um, cols)
        fila = np.stack([np.interp(np.abs(us), arc, pts[:, k]) for k in range(3)], 1)
        fila[:, 1] *= np.sign(us + 1e-12)
        rej.append(fila)
    G = np.array(rej)
    _, ii = arbol.query(np.abs(G.reshape(-1, 3)) * [1, 1, 1] * 1)
    q = G.reshape(-1, 3).copy(); qa = q.copy(); qa[:, 1] = np.abs(qa[:, 1])
    _, ii = arbol.query(qa)
    nv = Nv[ii].copy(); nv[:, 1] *= np.sign(q[:, 1] + 1e-12)
    vv = q + nv * sep
    ff = []
    for r in range(filas - 1):
        for c_ in range(cols - 1):
            a_ = r * cols + c_; b_ = a_ + 1; d_ = a_ + cols; e_ = d_ + 1
            ff += [(a_, b_, e_), (a_, e_, d_)]
    ff = np.array(ff)
    nf = normales_cara(vv, ff); nm = nv[ff].mean(1)
    malas = (nf * nm).sum(1) < 0; ff[malas] = ff[malas][:, [0, 2, 1]]
    piezas.append((nombre, vv, ff, normales_vert(vv, ff), mname))


# parabrisas y luneta: piezas de cristal pegadas, con el borde a la distancia del pilar
def x_de_altura(z, x0, x1):
    xx = np.linspace(x0, x1, 400); zz = TOP(xx)
    return xx[np.argmin(np.abs(zz - z))]
def calco_cristal(nombre, z0, z1, x0, x1, pilar, delante, filas, cols=36):
    zs = np.linspace(z0, z1, filas); rej = []
    for z in zs:
        pts, arc = contorno(z, delante)
        x = x_de_altura(z, x0, x1)
        _, inf = seccion(x)[0:2], seccion(x)[2]
        ylim = inf['wt'] - pilar
        k = np.argmax(pts[:, 1] >= ylim) if (pts[:, 1] >= ylim).any() else len(pts) - 1
        um = np.interp(ylim, pts[:k + 1, 1], arc[:k + 1]) if k > 0 else arc[-1]
        us = np.linspace(-um, um, cols)
        fila = np.stack([np.interp(np.abs(us), arc, pts[:, c]) for c in range(3)], 1)
        fila[:, 1] *= np.sign(us + 1e-12)
        rej.append(fila)
    q = np.array(rej).reshape(-1, 3); qa = q.copy(); qa[:, 1] = np.abs(qa[:, 1])
    _, ii = arbol.query(qa)
    nv = Nv[ii].copy(); nv[:, 1] *= np.sign(q[:, 1] + 1e-12)
    vv = q + nv * 0.007
    ff = []
    for r in range(filas - 1):
        for c_ in range(cols - 1):
            a_ = r * cols + c_; b_ = a_ + 1; d_ = a_ + cols; e_ = d_ + 1
            ff += [(a_, b_, e_), (a_, e_, d_)]
    ff = np.array(ff)
    nf = normales_cara(vv, ff); nm = nv[ff].mean(1)
    malas = (nf * nm).sum(1) < 0; ff[malas] = ff[malas][:, [0, 2, 1]]
    piezas.append((nombre, vv, ff, normales_vert(vv, ff), 'cristal'))
calco_cristal('Parabrisas', 1.005, 1.445, 0.0, 1.10, 0.05, True, 40)
calco_cristal('Luneta', 1.02, 1.395, -2.0, -1.55, 0.06, False, 24)

# faro: lágrima que sube por la aleta hasta la línea del capó
FARO = [(0.30, 0.765), (0.50, 0.785), (0.75, 0.800), (0.98, 0.815), (1.12, 0.825), (1.18, 0.822),
        (1.14, 0.800), (1.02, 0.770), (0.86, 0.720), (0.70, 0.672), (0.55, 0.640), (0.40, 0.628),
        (0.31, 0.640)]
calco('Faro', FARO, 'faro', sep=0.0040)
calco('Faro_ribete', [(0.34, 0.652), (0.42, 0.640), (0.56, 0.652), (0.72, 0.686), (0.88, 0.734),
                      (1.04, 0.782), (1.01, 0.786), (0.86, 0.746), (0.70, 0.702), (0.54, 0.670),
                      (0.42, 0.662), (0.34, 0.668)], 'negro', sep=0.0075, filas=8)
calco('Faro_proyector', elipse(0.47, 0.712, 0.066, 0.045), 'cromo', sep=0.0055, filas=14, cols=18)
calco('Faro_proyector_lente', elipse(0.47, 0.712, 0.032, 0.026), 'negro', sep=0.0065, filas=8, cols=10)
calco('Faro_reflector', elipse(0.68, 0.740, 0.080, 0.036), 'cromo', sep=0.0055, filas=12, cols=18)
calco('Faro_intermitente', [(0.86, 0.774), (1.05, 0.800), (1.14, 0.814), (1.09, 0.797), (0.90, 0.762)], 'ambar', sep=0.0055, filas=6)
# parrilla superior estrecha con barra cromada (cruza el centro)
calco_centro('Parrilla', lambda z: 0.335, 0.630, 0.700, 'rejilla', filas=8)
calco_centro('Parrilla_barra', lambda z: 0.32, 0.657, 0.673, 'cromo', sep=0.0055, filas=3)
# toma de aire baja (trapecio) con lamas
calco_centro('Toma_aire', lambda z: 0.47 + 0.10 * (0.52 - z) / 0.27, 0.285, 0.52, 'rejilla', filas=14)
for zl in (0.31, 0.50):
    calco_centro('Toma_lama_%d' % int(zl * 100), lambda z, zl=zl: 0.46 + 0.10 * (0.52 - z) / 0.27 - 0.02, zl, zl + 0.012, 'negro', sep=0.0052, filas=2)
calco_centro('Matricula', lambda z: 0.26, 0.375, 0.478, 'matricula', sep=0.0060, filas=4, cols=20)
# antinieblas
calco('Antiniebla_hueco', elipse(0.68, 0.36, 0.095, 0.062), 'rejilla', sep=0.0045, filas=12, cols=18)
calco('Antiniebla', elipse(0.68, 0.36, 0.046, 0.038), 'faro', sep=0.0060, filas=10, cols=14)
calco('Antiniebla_aro', elipse(0.68, 0.36, 0.056, 0.047), 'cromo', sep=0.0054, filas=10, cols=14)
# zaga: pilotos que doblan la esquina, matrícula
PILOTO = [(0.50, 0.86), (0.52, 0.99), (0.70, 1.035), (1.02, 1.04), (1.05, 0.96), (0.82, 0.86), (0.62, 0.83)]
calco('Piloto', PILOTO, 'piloto', delante=False, sep=0.004, filas=26, cols=44)
calco('Piloto_interior', elipse(0.66, 0.93, 0.07, 0.045), 'piloto_claro', delante=False, sep=0.0055, filas=10, cols=14)
calco('Piloto_marcha_atras', [(0.52, 0.955), (0.62, 0.955), (0.62, 0.975), (0.52, 0.975)], 'faro', delante=False, sep=0.0065, filas=3, cols=6)
calco_centro('Matricula_tras', lambda z: 0.26, 0.585, 0.69, 'matricula', delante=False, sep=0.0060, filas=4, cols=20)
calco_centro('Moldura_tras', lambda z: 0.36, 0.700, 0.715, 'cromo', delante=False, sep=0.0050, filas=2, cols=24)
calco('Catadioptrico', elipse(0.72, 0.42, 0.07, 0.018), 'piloto', delante=False, sep=0.0050, filas=6, cols=12)

# --- forro de los pasos de rueda (negro) ---
def forro(xa, sgn):
    angs = np.linspace(-0.25, np.pi + 0.25, 40)
    vv = []; ff = []
    yin, yout = Y_ARCO - 0.02, 0.905
    for a in angs:
        x = xa + R_ARCO * np.cos(a); z = R_RUEDA + R_ARCO * np.sin(a)
        if z < 0.16: z = 0.16
        vv.append((x, sgn * yin, z)); vv.append((x, sgn * yout, z))
    k = len(angs)
    for i in range(k - 1):
        a, b, c, d = 2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2
        ff += [(a, b, c), (a, c, d)] if sgn > 0 else [(a, c, b), (a, d, c)]
    # pared interior
    c0 = len(vv); vv.append((xa, sgn * yin, R_RUEDA - 0.05))
    for i in range(k - 1):
        a, b = 2 * i, 2 * (i + 1)
        ff.append((c0, b, a) if sgn > 0 else (c0, a, b))
    vv = np.array(vv); ff = np.array(ff)
    # las caras miran hacia el centro de la rueda
    return vv, ff
for xa in (EJE_D, EJE_T):
    for sgn in (1, -1):
        vv, ff = forro(xa, sgn)
        cen_ = vv[ff].mean(1); nn = normales_cara(vv, ff)
        haciac = np.array([xa, sgn * 0.7, R_RUEDA]) - cen_
        if ((nn * haciac).sum(1) < 0).mean() > 0.5: ff = ff[:, [0, 2, 1]]
        piezas.append(('Paso_%s_%s' % ('del' if xa > 0 else 'tras', 'der' if sgn > 0 else 'izq'),
                       vv, ff, normales_vert(vv, ff), 'paso'))

# --- ruedas: neumático (torno) y llanta de 5 radios dobles ---
def torno(perfil, nseg, sgn):
    """perfil: lista (r, y) ; gira alrededor del eje Y"""
    vv = []; ff = []
    P_ = len(perfil)
    for s in range(nseg):
        a = 2 * np.pi * s / nseg
        for r, y in perfil:
            vv.append((r * np.cos(a), sgn * y, r * np.sin(a)))
    for s in range(nseg):
        s2 = (s + 1) % nseg
        for j in range(P_ - 1):
            a = s * P_ + j; b = s * P_ + j + 1; c = s2 * P_ + j + 1; d = s2 * P_ + j
            ff += [(a, b, c), (a, c, d)]
    return np.array(vv), np.array(ff)

def orientar(vv, ff, fuera):
    """fuera(cen) -> vector hacia fuera"""
    nn = normales_cara(vv, ff); cc = vv[ff].mean(1)
    malas = (nn * fuera(cc)).sum(1) < 0
    ff = ff.copy(); ff[malas] = ff[malas][:, [0, 2, 1]]
    return ff

def rueda(sgn):
    out = []
    pf = [(0.206, -0.085), (0.235, -0.100), (0.275, -0.104), (0.302, -0.097), (0.313, -0.083),
          (0.316, -0.060), (0.317, 0.0), (0.316, 0.060), (0.313, 0.083), (0.302, 0.097),
          (0.275, 0.104), (0.235, 0.100), (0.206, 0.085)]
    vv, ff = torno(pf, 72, sgn)
    def fuera_t(c):
        r = np.hypot(c[:, 0], c[:, 2])[:, None]
        radial = np.stack([c[:, 0], np.zeros(len(c)), c[:, 2]], 1) / np.maximum(r, 1e-6)
        return radial * (r > 0.31) + np.stack([np.zeros(len(c)), np.sign(c[:, 1]), np.zeros(len(c))], 1) * (r <= 0.31)
    ff = orientar(vv, ff, fuera_t)
    out.append(('neumatico', vv, ff))
    # cara de la llanta en malla polar
    NA_, NRr = 120, 20
    rr = np.linspace(0.0, 0.207, NRr)
    ang = np.linspace(0, 2 * np.pi, NA_, endpoint=False)
    def es_metal(r, a):
        if r < 0.075 or r > 0.188: return True
        for k in range(5):
            c = 2 * np.pi * k / 5 + np.pi / 2
            d = 0.010 + 0.042 * (r - 0.075) / 0.113          # los dos radios se abren en V
            for s in (-1, 1):
                ac = c + s * d / r
                da = np.angle(np.exp(1j * (a - ac)))
                if abs(da) * r < 0.0095: return True
        return False
    def y_cara(r):
        # cara cóncava: centro hundido y labio fuera
        if r > 0.188: return 0.086 - 0.010 * (r - 0.188) / 0.019
        return 0.060 + 0.024 * (r / 0.188) ** 1.5
    vv = []; idx = {}
    for i, r in enumerate(rr):
        for j, a in enumerate(ang):
            idx[(i, j)] = len(vv)
            vv.append((r * np.cos(a), sgn * y_cara(r), r * np.sin(a)))
    met = []; hueco = []
    for i in range(NRr - 1):
        rm = 0.5 * (rr[i] + rr[i + 1])
        for j in range(NA_):
            j2 = (j + 1) % NA_; am = ang[j] + np.pi / NA_
            q = (idx[(i, j)], idx[(i + 1, j)], idx[(i + 1, j2)], idx[(i, j2)])
            (met if es_metal(rm, am) else hueco).append(q)
    vv = np.array(vv)
    ffm = np.array([t for q in met for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))])
    ffm = orientar(vv, ffm, lambda c: np.stack([np.zeros(len(c)), np.full(len(c), sgn), np.zeros(len(c))], 1))
    out.append(('llanta', vv, ffm))
    # tapa central
    vc, fc = torno([(0.0, 0.088), (0.03, 0.087), (0.045, 0.080)], 24, sgn)
    fc = orientar(vc, fc, lambda c: np.stack([np.zeros(len(c)), np.full(len(c), sgn), np.zeros(len(c))], 1))
    out.append(('cromo', vc, fc))
    # fondo oscuro tras los radios (barril) y disco de freno
    vb, fb = torno([(0.0, 0.035), (0.19, 0.035), (0.205, 0.07)], 48, sgn)
    fb = orientar(vb, fb, lambda c: np.stack([np.zeros(len(c)), np.full(len(c), sgn), np.zeros(len(c))], 1))
    out.append(('barril', vb, fb))
    vd, fd = torno([(0.06, 0.045), (0.15, 0.045)], 48, sgn)
    fd = orientar(vd, fd, lambda c: np.stack([np.zeros(len(c)), np.full(len(c), sgn), np.zeros(len(c))], 1))
    out.append(('freno', vd, fd))
    return out

for xa, nom in ((EJE_D, 'del'), (EJE_T, 'tras')):
    for sgn, lad in ((1, 'der'), (-1, 'izq')):
        for mname, vv, ff in rueda(sgn):
            v2 = vv + np.array([xa, sgn * VIA, R_RUEDA])
            nn = normales_vert(v2, ff)
            if mname in ('llanta', 'cromo', 'barril', 'freno'):
                nn = np.tile([0, sgn, 0], (len(v2), 1)).astype(float) * 0.6 + nn * 0.4
                nn /= np.linalg.norm(nn, axis=1)[:, None]
            piezas.append(('Rueda_%s_%s_%s' % (nom, lad, mname), v2, ff, nn, mname))

# --- retrovisores, alerón, limpias, antena ---
def superelipsoide(c, s, n=3.0, nu=24, nv=14):
    vv = []; ff = []
    for i in range(nv + 1):
        v = -np.pi / 2 + np.pi * i / nv
        for j in range(nu):
            u = 2 * np.pi * j / nu
            cv, sv, cu, su = np.cos(v), np.sin(v), np.cos(u), np.sin(u)
            f = lambda t: np.sign(t) * abs(t) ** (2 / n)
            vv.append((c[0] + s[0] * f(cv) * f(cu), c[1] + s[1] * f(cv) * f(su), c[2] + s[2] * f(sv)))
    for i in range(nv):
        for j in range(nu):
            a = i * nu + j; b = i * nu + (j + 1) % nu; cc = (i + 1) * nu + (j + 1) % nu; d = (i + 1) * nu + j
            ff += [(a, b, cc), (a, cc, d)]
    vv = np.array(vv); ff = np.array(ff)
    ff = orientar(vv, ff, lambda q: q - np.array(c))
    return vv, ff
for sgn, lad in ((1, 'der'), (-1, 'izq')):
    vv, ff = superelipsoide((0.80, sgn * 0.975, 1.035), (0.085, 0.105, 0.062), 2.6)
    # el espejo mira hacia atrás: aplastar la cara trasera
    vv[:, 0] = np.maximum(vv[:, 0], 0.765)
    piezas.append(('Retrovisor_' + lad, vv, ff, normales_vert(vv, ff), 'pintura'))
    vv, ff = superelipsoide((0.84, sgn * 0.89, 1.005), (0.05, 0.05, 0.022), 2.2)
    piezas.append(('Pie_retrovisor_' + lad, vv, ff, normales_vert(vv, ff), 'negro'))
    vv, ff = superelipsoide((0.762, sgn * 0.975, 1.035), (0.004, 0.088, 0.048), 3.0)
    piezas.append(('Espejo_' + lad, vv, ff, normales_vert(vv, ff), 'espejo'))
# alerón sobre la luneta
vv, ff = superelipsoide((-1.635, 0.0, 1.435), (0.07, 0.56, 0.02), 3.5, 40, 10)
vv[:, 2] -= 0.30 * (vv[:, 0] + 1.635)          # caída hacia atrás
piezas.append(('Aleron', vv, ff, normales_vert(vv, ff), 'pintura'))
# limpiaparabrisas
for y0, y1 in ((-0.62, -0.05), (0.0, 0.48)):
    t = np.linspace(0, 1, 2)
    p0 = np.array([1.02, y0, 1.005]); p1 = np.array([0.84, y1 + 0.02, 1.10])
    if y0 < -0.1: p0 = np.array([1.02, y1, 1.005]); p1 = np.array([0.88, y0, 1.08])
    d = p1 - p0; L = np.linalg.norm(d)
    vv, ff = superelipsoide(tuple((p0 + p1) / 2), (0.012, L / 2, 0.008), 2.0, 12, 6)
    ang_ = np.arctan2(d[0], d[1])
    # girar alrededor de z y luego inclinar con la pendiente del cristal
    c = (p0 + p1) / 2; q = vv - c
    ca, sa = np.cos(-ang_), np.sin(-ang_)
    q = np.stack([q[:, 0] * ca - q[:, 1] * sa, q[:, 0] * sa + q[:, 1] * ca, q[:, 2]], 1)
    q[:, 2] += -0.55 * q[:, 0]
    vv = q + c
    piezas.append(('Limpia_%d' % len(piezas), vv, ff, normales_vert(vv, ff), 'negro'))
vv, ff = superelipsoide((-1.53, 0.0, 1.512), (0.07, 0.012, 0.03), 2.0, 12, 8)
vv[:, 0] -= 0.8 * (vv[:, 2] - 1.512)
piezas.append(('Antena', vv, ff, normales_vert(vv, ff), 'negro'))
# emblema delantero (óvalo cromado sin marca)
i_em = np.argmin(abs(xest - 2.09))
vv, ff = superelipsoide((2.098, 0.0, 0.665), (0.012, 0.060, 0.040), 2.0, 24, 10)
piezas.append(('Emblema', vv, ff, normales_vert(vv, ff), 'cromo'))
# tirador de las puertas
for xh in (0.62, -0.42):
    for sgn, lad in ((1, 'der'), (-1, 'izq')):
        # anchura de la carrocería a esa altura
        sel = (np.abs(Vf[:, 0] - xh) < 0.02) & (np.abs(Vf[:, 2] - 0.90) < 0.02) & (np.sign(Vf[:, 1]) == sgn)
        yh = np.abs(Vf[sel, 1]).max() if sel.any() else 0.85
        vv, ff = superelipsoide((xh, sgn * (yh + 0.004), 0.90), (0.075, 0.012, 0.016), 2.6, 16, 8)
        piezas.append(('Tirador_%s_%d' % (lad, int(xh * 100)), vv, ff, normales_vert(vv, ff), 'pintura'))

tri = sum(len(p[2]) for p in piezas)
print('piezas', len(piezas), 'triángulos', tri)

# --- materiales (lineales) ---
MATS = {
    'pintura': ('AU_Pintura_Negra', (0.006, 0.007, 0.009), 0.22, 0.35, 1.0),
    'negro': ('AU_Negro_Piano', (0.003, 0.003, 0.004), 0.18, 0.0, 0.6),
    'junta': ('AU_Junta', (0.0, 0.0, 0.0), 0.9, 0.0, 0.0),
    'cristal': ('AU_Cristal', (0.035, 0.045, 0.055), 0.04, 0.0, 1.0),
    'faro': ('AU_Faro', (0.30, 0.31, 0.33), 0.06, 0.85, 1.0),
    'cromo': ('AU_Cromo', (0.80, 0.80, 0.80), 0.12, 1.0, 0.0),
    'rejilla': ('AU_Rejilla', (0.008, 0.008, 0.009), 0.65, 0.0, 0.0),
    'matricula': ('AU_Matricula', (0.85, 0.85, 0.83), 0.5, 0.0, 0.0),
    'piloto': ('AU_Piloto', (0.30, 0.004, 0.006), 0.10, 0.0, 0.8),
    'piloto_claro': ('AU_Piloto_Claro', (0.70, 0.03, 0.02), 0.10, 0.0, 0.8),
    'ambar': ('AU_Intermitente', (0.55, 0.20, 0.02), 0.15, 0.0, 0.6),
    'paso': ('AU_Paso_Rueda', (0.006, 0.006, 0.006), 0.95, 0.0, 0.0),
    'neumatico': ('AU_Neumatico', (0.018, 0.018, 0.019), 0.88, 0.0, 0.0),
    'llanta': ('AU_Llanta', (0.78, 0.79, 0.81), 0.22, 0.9, 0.0),
    'barril': ('AU_Barril', (0.05, 0.05, 0.055), 0.6, 0.5, 0.0),
    'freno': ('AU_Disco_Freno', (0.20, 0.20, 0.20), 0.5, 0.8, 0.0),
    'espejo': ('AU_Espejo', (0.6, 0.62, 0.65), 0.03, 1.0, 0.0),
}

def lista(nombre, vals, por=30):
    s = [nombre + '=[']
    for i in range(0, len(vals), por):
        s.append(','.join(str(int(v)) for v in vals[i:i + por]) + ',')
    s.append(']')
    return '\n'.join(s)

cab = '''import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# TOYOTA AURIS 2007 (E150, 5 puertas), negro, desde la foto del usuario
# ==============================================================================
# Medidas reales: largo 4220, ancho 1760, alto 1515, batalla 2600 mm, vias 1530 mm,
# neumatico 205/55 R16 (632 mm). Aproximado: curvas exactas de capo, luneta y
# parachoques, y el dibujo de faros, pilotos y llantas (sacados de una sola foto de 3/4).
# Carroceria de una pieza (secciones a lo largo del coche) generada por generar_e150.py;
# cristales, faros, rejillas y juntas son zonas de la misma superficie.
# Ejes: X = largo (+X = morro), Y = ancho, Z = altura. Metros.
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.9, bloom=0.03)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.0)

def material(nombre, color, rugosidad, metalico, barniz):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (color[0], color[1], color[2], 1.0)
    bsdf.inputs["Roughness"].default_value = rugosidad
    bsdf.inputs["Metallic"].default_value = metalico
    if barniz > 0:
        bsdf.inputs["Coat Weight"].default_value = barniz
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    return mat

def montar(nombre, V, F, N, mat):
    verts = []
    normales = []
    for i in range(0, len(V), 3):
        verts.append((V[i] * 0.001, V[i + 1] * 0.001, V[i + 2] * 0.001))
        normales.append((N[i] * 0.01, N[i + 1] * 0.01, N[i + 2] * 0.01))
    caras = []
    for i in range(0, len(F), 3):
        caras.append((F[i], F[i + 1], F[i + 2]))
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    me.normals_split_custom_set_from_vertices(normales)
    obj = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj

'''
txt = [cab]
for k, (nm, col, ro, me_, ba) in MATS.items():
    txt.append('%s = material("%s", (%.4f,%.4f,%.4f), %.2f, %.2f, %.2f)' % (k.upper(), nm, col[0], col[1], col[2], ro, me_, ba))
txt.append('')
for i, (nombre, vv, ff, nn, mname) in enumerate(piezas):
    vm = np.round(vv * 1000).astype(int).ravel()
    nm_ = np.round(nn * 100).astype(int).ravel()
    txt.append(lista('V', vm)); txt.append(lista('F', ff.ravel())); txt.append(lista('N', nm_))
    txt.append('montar("AU_%s", V, F, N, %s)' % (nombre, mname.upper()))
open(os.path.join(AQUI, 'auris_e150.py'), 'w').write('\n'.join(txt) + '\n')
print('script', os.path.getsize(os.path.join(AQUI, 'auris_e150.py')) // 1024, 'KB')
# guardar la carrocería para revisar
import trimesh
trimesh.Trimesh(Vf, F, process=False).export('/tmp/claude-0/s/377954083481/scratchpad/auris_cuerpo.ply')

# --- GLB local para revisar sin la app (colores aproximados en sRGB) ---
if os.environ.get('PREVIA'):
    import trimesh
    from trimesh.visual.material import PBRMaterial
    esc = trimesh.Scene()
    for nombre, vv, ff, nn, mname in piezas:
        nm, col, ro, me_, ba = MATS[mname]
        c = [int(255 * min(1, max(0, v)) ** (1 / 2.2)) for v in col] + [255]
        m = trimesh.Trimesh(vv[:, [0, 2, 1]] * [1, 1, -1], ff, vertex_normals=nn[:, [0, 2, 1]] * [1, 1, -1], process=False)
        m.visual = trimesh.visual.TextureVisuals(material=PBRMaterial(baseColorFactor=c, roughnessFactor=ro, metallicFactor=me_))
        esc.add_geometry(m, node_name=nombre)
    esc.export(os.environ['PREVIA'])
