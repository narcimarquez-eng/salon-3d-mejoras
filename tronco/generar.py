"""Tronco con muñones de ramas desde una hoja de 5 vistas (sin mapa de profundidad).

Hoja (2576 x 1104): frente (A), costado (B), el otro costado (C, espejo de B), espalda (D,
espejo de A) y vista de arriba (el corte con los anillos).
1. Silueta de cada vista lateral; el borde del tronco es la mediana móvil (61 filas) del borde,
   así los muñones no lo ensanchan.
2. Cuerpo: un anillo elíptico por altura, ancho y centro en x desde A y en y desde B (sigue la
   curva del tronco).
3. Muñones: lo que sobresale del borde en A (hacia +-X) y en B (hacia +-Y), con su grosor, largo
   e inclinación medidos en la foto. Si uno de A y otro de B están a la misma altura (menos de
   12 px) son el mismo muñón visto en diagonal: se pone uno a 45 grados (no salen dobles).
4. Tapas: el disco de madera de la vista de arriba (arriba y abajo).
5. Atlas de color (las 4 vistas y el disco, con el fondo relleno del color del borde) y atlas
   de rugosidad (las grietas oscuras más rugosas; nada metálico).

Uso: python3 tronco/generar.py   (escribe tronco/tronco.py y public/textures/tronco_atlas*.jpg)
"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
from scipy import ndimage as nd

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
I = np.asarray(Image.open(AQUI + '/fotos/hoja.jpg').convert('RGB')).astype(float)
M = (I.min(2) < 225) | ((I.max(2) - I.min(2)) > 25)
M = nd.binary_opening(M, iterations=1); M = nd.binary_fill_holes(M)
R0, R1 = 71, 1033           # filas de arriba y abajo del tronco
E = 0.0026                  # m por px: 2,5 m de alto y unos 28 cm de grueso (aproximado)
VIS = {'A': (150, 370), 'B': (680, 860), 'C': (1200, 1385), 'D': (1690, 1915)}


def bordes(c0, c1):
    m = M[:, c0:c1]
    L = np.full(M.shape[0], np.nan); R = np.full(M.shape[0], np.nan)
    for r in range(R0, R1):
        cs = np.where(m[r])[0]
        if len(cs):
            L[r] = cs.min() + c0; R[r] = cs.max() + c0
    def med(a, w=61):
        out = a.copy()
        for r in range(R0, R1):
            s = a[max(R0, r - w // 2):min(R1, r + w // 2 + 1)]; s = s[~np.isnan(s)]
            out[r] = np.median(s)
        return out
    return L, R, med(L), med(R)


def munones(c0, c1, L, R, Lm, Rm):
    """Muñones que sobresalen del borde: fila, grosor (px), largo (px), subida (rad), lado."""
    out = []
    for lado, p in ((-1, np.nan_to_num(Lm - L)), (1, np.nan_to_num(R - Rm))):
        lb, n = nd.label(p > 4.5)
        for j in range(1, n + 1):
            rr = np.where(lb == j)[0]
            if len(rr) < 6:
                continue
            largo = p[rr].max()
            # grosor en la base: se amplía mientras sobresale algo (> 1,5 px)
            a0, a1 = rr.min(), rr.max()
            while a0 > R0 and p[a0 - 1] > 1.5: a0 -= 1
            while a1 < R1 - 1 and p[a1 + 1] > 1.5: a1 += 1
            # inclinación: fila media de la silueta a cada distancia del borde
            pts = []
            for r in range(rr.min() - 4, rr.max() + 5):
                edge = Rm[r] if lado > 0 else Lm[r]
                for c in range(c0, c1):
                    d = (c - edge) * lado
                    if d > 1 and M[r, c]:
                        pts.append((d, r))
            pts = np.array(pts, float)
            subida = 0.0
            if len(pts) > 10 and np.ptp(pts[:, 0]) > 4:
                a = np.polyfit(pts[:, 0], pts[:, 1], 1)[0]
                subida = float(np.clip(math.atan(-a), -0.2, 0.9))
            grosor = (a1 - a0 + 1) * 0.9
            out.append(dict(fila=float(rr.mean()), grosor=float(grosor), largo=float(largo),
                            subida=subida, lado=lado))
    return out


ed = {k: bordes(*VIS[k]) for k in VIS}
LA, RA, LmA, RmA = ed['A']; LB, RB, LmB, RmB = ed['B']
CA = float(np.nanmean((LmA + RmA) / 2)); CB = float(np.nanmean((LmB + RmB) / 2))
_, _, LmC, RmC = ed['C']; _, _, LmD, RmD = ed['D']
CC = float(np.nanmean((LmC + RmC) / 2)); CD = float(np.nanmean((LmD + RmD) / 2))
print('centros', CA, CB, CC, CD)


def z_de(fila):
    return (R1 - fila) * E


# ---------------- cuerpo
SEG = 48
filas = list(range(R0, R1 + 1, 6))
if filas[-1] != R1 - 1:
    filas[-1] = R1 - 1
verts = []; caras = []
anillos = []
for f in filas:
    rx = (RmA[f] - LmA[f]) / 2 * E; ry = (RmB[f] - LmB[f]) / 2 * E
    cx = ((RmA[f] + LmA[f]) / 2 - CA) * E; cy = ((RmB[f] + LmB[f]) / 2 - CB) * E
    idx = []
    for s in range(SEG):
        t = 2 * math.pi * s / SEG
        idx.append(len(verts)); verts.append((cx + rx * math.cos(t), cy + ry * math.sin(t), z_de(f)))
    anillos.append(idx)
for a, b in zip(anillos[:-1], anillos[1:]):
    for s in range(SEG):
        s2 = (s + 1) % SEG
        caras.append((a[s], b[s], b[s2])); caras.append((a[s], b[s2], a[s2]))
cuerpo = (verts, caras)


def tapa(idx_anillo, z, arriba):
    vs = [verts[i] for i in idx_anillo]
    cx = sum(v[0] for v in vs) / len(vs); cy = sum(v[1] for v in vs) / len(vs)
    V = [(v[0], v[1], z) for v in vs] + [(cx, cy, z)]
    c = len(vs); F = []
    for s in range(len(vs)):
        s2 = (s + 1) % len(vs)
        F.append((s, s2, c) if not arriba else (s2, s, c))
    # anillo de madera un poco hacia dentro para que la corteza no se pinte en la tapa
    return V, F, cx, cy


tapa_arriba = tapa(anillos[0], z_de(filas[0]), False)
tapa_abajo = tapa(anillos[-1], z_de(filas[-1]), True)
# el anillo 0 está arriba (fila menor): sus caras deben mirar a +Z
def orientar(V, F, signo):
    a = np.array(V[F[0][0]]); b = np.array(V[F[0][1]]); c = np.array(V[F[0][2]])
    n = np.cross(b - a, c - a)
    if n[2] * signo < 0:
        F = [(f[0], f[2], f[1]) for f in F]
    return F
tapa_arriba = (tapa_arriba[0], orientar(tapa_arriba[0], tapa_arriba[1], 1)) + tapa_arriba[2:]
tapa_abajo = (tapa_abajo[0], orientar(tapa_abajo[0], tapa_abajo[1], -1)) + tapa_abajo[2:]
# caras del cuerpo hacia fuera
Vc = np.array(cuerpo[0]); Fc = np.array(cuerpo[1])
n = np.cross(Vc[Fc[:, 1]] - Vc[Fc[:, 0]], Vc[Fc[:, 2]] - Vc[Fc[:, 0]])
cen = Vc[Fc].mean(1); eje = np.c_[np.zeros(len(cen)), np.zeros(len(cen)), cen[:, 2]]
if (n * (cen - eje) * np.array([1, 1, 0])).sum(1).mean() < 0:
    Fc = Fc[:, [0, 2, 1]]
volteado = bool((np.array(caras)[:, 0] != Fc[:, 0]).any() or (np.array(caras)[:, 1] != Fc[:, 1]).any())
cuerpo = (cuerpo[0], [tuple(f) for f in Fc.tolist()])

# ---------------- cuerpo con la corteza desenrollada (UV: u = ángulo, v = altura)
import trimesh
import corteza
NRM = trimesh.Trimesh(np.array(cuerpo[0]), np.array(cuerpo[1]), process=False).vertex_normals
uv_V = []; uv_N = []; uv_UV = []; uv_F = []
ani_uv = []
for i, f in enumerate(filas):
    idx = []
    for s_ in range(SEG + 1):          # la última columna repite la primera con u = 1
        k = anillos[i][s_ % SEG]
        idx.append(len(uv_V)); uv_V.append(verts[k]); uv_N.append(tuple(NRM[k]))
        uv_UV.append((s_ / SEG, 1.0 - (f - R0) / float(R1 - R0)))
    ani_uv.append(idx)
for a, b in zip(ani_uv[:-1], ani_uv[1:]):
    for s_ in range(SEG):
        t1 = (a[s_], b[s_], b[s_ + 1]); t2 = (a[s_], b[s_ + 1], a[s_ + 1])
        if volteado:
            t1 = (t1[0], t1[2], t1[1]); t2 = (t2[0], t2[2], t2[1])
        uv_F += [t1, t2]
_idx = nd.distance_transform_edt(~nd.binary_erosion(M, iterations=2), return_distances=False, return_indices=True)
I_lleno = I[_idx[0], _idx[1]]   # el fondo blanco toma el color de la corteza más cercana
corteza.hacer(I_lleno, R0, R1, {'A': (LmA, RmA), 'B': (LmB, RmB), 'C': (LmC, RmC), 'D': (LmD, RmD)},
              RAIZ + '/public/tronco/corteza.jpg')
print('corteza desenrollada: public/tronco/corteza.jpg')

# ---------------- muñones
mA = munones(*VIS['A'], LA, RA, LmA, RmA)
mB = munones(*VIS['B'], LB, RB, LmB, RmB)
lista = []
usadosB = set()
for a in mA:
    ang = 0.0 if a['lado'] > 0 else math.pi          # A: +X a la derecha de la foto
    pareja = None
    for j, b in enumerate(mB):
        if j not in usadosB and abs(b['fila'] - a['fila']) < 12 and min(a['largo'], b['largo']) > 9:
            pareja = j; break
    if pareja is not None:
        b = mB[pareja]; usadosB.add(pareja)
        angb = math.pi / 2 if b['lado'] > 0 else -math.pi / 2   # B: +Y a la derecha de la foto
        ang = math.atan2(math.sin(ang) + math.sin(angb), math.cos(ang) + math.cos(angb))
        a = dict(a, largo=max(a['largo'], b['largo']), grosor=(a['grosor'] + b['grosor']) / 2,
                 subida=(a['subida'] + b['subida']) / 2, diagonal=True)
    lista.append(dict(a, ang=ang))
for j, b in enumerate(mB):
    if j in usadosB:
        continue
    lista.append(dict(b, ang=math.pi / 2 if b['lado'] > 0 else -math.pi / 2))
print('muñones', len(lista), '(diagonales: %d)' % sum(1 for m in lista if m.get('diagonal')))


def radio_en(fila, ang):
    f = int(round(min(max(fila, R0), R1 - 1)))
    rx = (RmA[f] - LmA[f]) / 2; ry = (RmB[f] - LmB[f]) / 2
    cx = (RmA[f] + LmA[f]) / 2 - CA; cy = (RmB[f] + LmB[f]) / 2 - CB
    c, s = math.cos(ang), math.sin(ang)
    r = 1.0 / math.sqrt((c / rx) ** 2 + (s / ry) ** 2)
    return r, cx, cy


def munon(m, seg=10):
    r_t, cx, cy = radio_en(m['fila'], m['ang'])
    dirh = np.array([math.cos(m['ang']), math.sin(m['ang']), 0.0])
    d = dirh * math.cos(m['subida']) + np.array([0, 0, math.sin(m['subida'])])
    base_c = np.array([cx, cy, R1 - m['fila']]) + dirh * r_t * 0.55
    # la punta: largo medido desde el borde, a lo largo de la dirección
    largo = (r_t * 0.45 + m['largo']) / max(math.cos(m['subida']), 0.5)
    tip_c = base_c + d * largo
    rb = max(m['grosor'] / 2, 3.0); rt = rb * 0.85
    u = np.cross(d, [0, 0, 1.0]); u = u / (np.linalg.norm(u) + 1e-9); w = np.cross(u, d)
    V = []; F = []
    for c, rr in ((base_c, rb * 1.15), (tip_c, rt)):
        for s in range(seg):
            t = 2 * math.pi * s / seg
            V.append(tuple((c + rr * (math.cos(t) * u + math.sin(t) * w)) * E))
    for s in range(seg):
        s2 = (s + 1) % seg
        F.append((s, s2, seg + s2)); F.append((s, seg + s2, seg + s))
    V.append(tuple(tip_c * E)); ci = len(V) - 1
    for s in range(seg):
        F.append((seg + s, seg + (s + 1) % seg, ci))
    Va = np.array(V); Fa = np.array(F)
    nn = np.cross(Va[Fa[:, 1]] - Va[Fa[:, 0]], Va[Fa[:, 2]] - Va[Fa[:, 0]])
    cc = Va[Fa].mean(1)
    rad = cc - (base_c * E + np.outer(((cc - base_c * E) @ d), d))
    lado = (nn[:2 * seg] * rad[:2 * seg]).sum(1).mean()
    if lado < 0:
        Fa = Fa[:, [0, 2, 1]]
    return V, [tuple(f) for f in Fa.tolist()]


ramas_V = []; ramas_F = []
for m in lista:
    V, F = munon(m)
    o = len(ramas_V); ramas_V += V; ramas_F += [(a + o, b + o, c + o) for a, b, c in F]

# ---------------- atlas
FILA0, FILA1 = 60, 1045
cortes = [('A', 150, 370), ('B', 680, 860), ('C', 1200, 1385), ('D', 1690, 1915)]
# disco de madera de la vista de arriba
T = I[440:670, 2200:2440]
claro = (T[..., 0] > 140) & (T[..., 0] - T[..., 2] > 35)
claro = nd.binary_closing(claro, iterations=4); claro = nd.binary_fill_holes(claro)
claro = nd.binary_opening(claro, iterations=3)
lb, n = nd.label(claro); sz = nd.sum(claro, lb, range(1, n + 1)); claro = lb == (1 + np.argmax(sz))
rr, cc = np.where(claro)
DCY = rr.mean() + 440; DCX = cc.mean() + 2200
DR = math.sqrt(claro.sum() / math.pi)
print('disco', DCX, DCY, DR)
anchos = [c1 - c0 for _, c0, c1 in cortes]
DISCO = int(2 * DR + 20)
AW = sum(anchos) + DISCO; AH = FILA1 - FILA0
atlas = np.zeros((AH, AW, 3)); rug = np.zeros((AH, AW))
x = 0; U = {}
def rellenar(img, mask):
    idx = nd.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return img[idx[0], idx[1]]
for k, c0, c1 in cortes:
    trozo = I[FILA0:FILA1, c0:c1]; mk = nd.binary_erosion(M[FILA0:FILA1, c0:c1], iterations=2)
    atlas[:, x:x + c1 - c0] = rellenar(trozo, mk)
    U[k] = (x, c0); x += c1 - c0
# disco centrado en su cuadro
d0r = int(DCY - DISCO / 2); d0c = int(DCX - DISCO / 2)
trozo = I[d0r:d0r + DISCO, d0c:d0c + DISCO]; mk = claro.copy()
mk2 = np.zeros((DISCO, DISCO), bool)
rr2, cc2 = rr + 440 - d0r, cc + 2200 - d0c
ok = (rr2 >= 0) & (rr2 < DISCO) & (cc2 >= 0) & (cc2 < DISCO)
mk2[rr2[ok], cc2[ok]] = True
mk2 = nd.binary_erosion(mk2, iterations=3)
atlas[:DISCO, x:x + DISCO] = rellenar(trozo, mk2)
U['disco'] = x
gris = atlas.mean(2)
rug = np.clip(215 + (np.median(gris) - gris) * 0.35, 175, 250)   # grietas oscuras: más rugosas
rug[:DISCO, x:x + DISCO] = 205                                      # madera cortada: algo menos
mr = np.zeros((AH, AW, 3)); mr[..., 1] = rug
os.makedirs(RAIZ + '/public/textures', exist_ok=True)
Image.fromarray(np.clip(atlas, 0, 255).astype(np.uint8)).save(RAIZ + '/public/textures/tronco_atlas.jpg', quality=90)
Image.fromarray(mr.astype(np.uint8)).save(RAIZ + '/public/textures/tronco_atlas_mr.jpg', quality=90)
print('atlas', AW, AH)

# ---------------- vistas (eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso)
def vista_lado(k, eje, lado, centro, al_reves):
    x0, c0 = U[k]; w = dict((kk, c1 - cc0) for kk, cc0, c1 in cortes)[k]
    h0 = (c0 - centro) * E; h1 = (c0 + w - centro) * E
    if al_reves:
        h0, h1 = -h0, -h1
    return [eje, lado, x0, 0, x0 + w, AH, round(h0, 5), round(h1, 5), round(z_de(FILA0), 5), round(z_de(FILA1), 5), 1.0]
VISTAS = {
    'FRENTE': vista_lado('A', 'y', -1, CA, False),   # cámara en -Y: derecha de la foto = +X
    'COSTADO': vista_lado('B', 'x', 1, CB, False),   # cámara en +X: derecha de la foto = +Y
    'COSTADO2': vista_lado('C', 'x', -1, CC, True),  # cámara en -X: derecha de la foto = -Y
    'ESPALDA': vista_lado('D', 'y', 1, CD, True),    # cámara en +Y: derecha de la foto = -X
}
# disco: el radio de la foto se lleva al radio de la tapa (x e y por separado)
def vista_disco(tap, lado):
    V, F, cx, cy = tap
    rx = (max(v[0] for v in V) - min(v[0] for v in V)) / 2
    ry = (max(v[1] for v in V) - min(v[1] for v in V)) / 2
    x0 = U['disco']; half = DISCO / 2
    sx = rx / (DR * 0.97); sy = ry / (DR * 0.97)
    # "zr": horizontal = X (la derecha de la foto es -X), vertical = Y
    return ['zr', lado, x0, 0, x0 + DISCO, DISCO, round(cx + half * sx, 5), round(cx - half * sx, 5),
            round(cy - half * sy, 5), round(cy + half * sy, 5), 1.0]
VISTAS['ARRIBA'] = vista_disco(tapa_arriba, 1)
VISTAS['ABAJO'] = vista_disco(tapa_abajo, -1)

json.dump(dict(cuerpo_uv=[uv_V, uv_F, uv_N, uv_UV], cuerpo=cuerpo, ramas=[ramas_V, ramas_F], tapa_arriba=tapa_arriba[:2], tapa_abajo=tapa_abajo[:2],
               vistas=VISTAS, atlas=[AW, AH], munones=lista), open(AQUI + '/forma.json', 'w'))
print('cuerpo', len(cuerpo[1]), 'ramas', len(ramas_F), 'tris')
