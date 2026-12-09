import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# PINA VERDE DE PINO PINONERO (Pinus pinea) - tamano real, para juego
# ==============================================================================
# A partir de la foto del usuario (pina/fotos/pina_vistas.jpg): cuatro vistas de
# lado y una desde arriba. Pina ovoide, mas ancha por debajo de la mitad, con la
# punta algo apuntada y un rabillo corto de madera cortado.
# Cada escama (apofisis) es una pieza en relieve: un rombo con forma de piramide
# redondeada (quilla horizontal y otra vertical que se cruzan en el ombligo).
# Las escamas siguen la espiral de la filotaxis (angulo aureo, 137,5 grados),
# como en la vista de arriba: los vecinos de cada escama son 5/8/13/21 escamas
# mas alla en la espiral, y las esquinas de su rombo salen de esos vecinos.
# Cerca de la punta y del rabillo las escamas se hacen mas pequenas.
# Texturas sacadas de la misma foto (pina/generar_texturas_pina.py):
#   public/pina/pina.png: 6 escamas reales, corteza del rabillo y su corte.
# Medidas: 13 cm de alto y 9,2 cm de ancho (proporcion de la foto). Z = altura.
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.8, bloom=0.02)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.0)

SEMILLA = 5
estado = [SEMILLA * 7919 + 13]

def azar():
    estado[0] = (estado[0] * 16807) % 2147483647
    return estado[0] / 2147483647.0

def entre(a, b):
    return a + (b - a) * azar()

def suma(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]

def resta(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]

def por(a, s):
    return [a[0] * s, a[1] * s, a[2] * s]

def punto(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def modulo(a):
    return math.sqrt(punto(a, a))

def unit(a):
    l = modulo(a)
    if l < 0.0000001:
        return [0.0, 0.0, 1.0]
    return [a[0] / l, a[1] / l, a[2] / l]

# ------------------------------------------------------------------
# Perfil de la pina (superficie de revolucion)
# ------------------------------------------------------------------
ALTO = 0.13
RADIO = 0.046
Z0 = 0.012          # la pina empieza encima del rabillo
N_ESCAMAS = 180
AUREO = 2.399963    # angulo aureo en radianes

def radio_t(t):
    if t <= 0.0 or t >= 1.0:
        return 0.0
    # ovoide: base roma y ancha, punta redondeada (mas ancha por debajo de la mitad)
    s = math.sin(math.pi * math.pow(t, 0.92))
    return RADIO * math.pow(s, 0.36 + 0.24 * t) * (1.0 - 0.08 * t * t * t)

def sobre(x, y, z, extra):
    # punto de la superficie (mas 'extra' hacia fuera) a la altura z y en el angulo de (x, y)
    t = (z - Z0) / ALTO
    if t < 0.0:
        t = 0.0
    if t > 1.0:
        t = 1.0
    r = radio_t(t)
    ang = math.atan2(y, x)
    zz = Z0 + t * ALTO
    n = normal_t(t, ang)
    return [r * math.cos(ang) + n[0] * extra, r * math.sin(ang) + n[1] * extra, zz + n[2] * extra]

def normal_t(t, ang):
    e = 0.002
    t0 = max(0.0, t - e)
    t1 = min(1.0, t + e)
    dr = (radio_t(t1) - radio_t(t0)) / (t1 - t0)
    dz = ALTO
    nr = dz
    nz = -dr
    l = math.sqrt(nr * nr + nz * nz)
    return [math.cos(ang) * nr / l, math.sin(ang) * nr / l, nz / l]

# tabla: posicion a lo largo de la pina para cada escama. Se reparte la superficie
# con un peso que hace las escamas mas pequenas hacia la punta y el rabillo
MUESTRAS = 600
TABLA_T = []
TABLA_W = []
acum = 0.0
for k in range(MUESTRAS + 1):
    t = k / MUESTRAS
    if k > 0:
        tp = (k - 1) / MUESTRAS
        rm = (radio_t(t) + radio_t(tp)) / 2
        dr0 = radio_t(t) - radio_t(tp)
        dz0 = ALTO / MUESTRAS
        ds = math.sqrt(dr0 * dr0 + dz0 * dz0)
        f = 0.28 + 0.72 * math.pow(rm / RADIO, 0.9)
        if t > 0.6:
            f = f * (1.0 - 0.35 * (t - 0.6) / 0.4)
        acum = acum + 2 * math.pi * rm * ds / (f * f)
    TABLA_T.append(t)
    TABLA_W.append(acum)

def t_de_indice(j):
    obj = (j + 0.5) / N_ESCAMAS * acum
    if obj <= 0.0:
        return 0.0
    if obj >= acum:
        return 1.0
    lo = 0
    hi = MUESTRAS
    while hi - lo > 1:
        m = int((lo + hi) / 2)
        if TABLA_W[m] < obj:
            lo = m
        else:
            hi = m
    a = (obj - TABLA_W[lo]) / max(0.0000001, TABLA_W[hi] - TABLA_W[lo])
    return TABLA_T[lo] + a * (TABLA_T[hi] - TABLA_T[lo])

def centro(j):
    t = t_de_indice(j)
    r = radio_t(t)
    ang = j * AUREO
    return [r * math.cos(ang), r * math.sin(ang), Z0 + t * ALTO]

FIB = [3, 5, 8, 13, 21, 34]

def media4(a, b, c, d):
    return por(suma(suma(a, b), suma(c, d)), 0.25)

# ------------------------------------------------------------------
# Escamas
# ------------------------------------------------------------------
E_VERTS = []
E_CARAS = []
E_UVS = []
E_NORM = []
E_COL = []
G = 7               # subdivisiones de cada escama

def celda_uv(celda, u, v):
    cx = celda % 4
    cy = int(celda / 4)
    u = 0.012 + 0.976 * u
    v = 0.012 + 0.976 * v
    return [(cx + u) / 4.0, 1.0 - (cy + 1 - v) / 4.0]

def escama(i):
    P = centro(i)
    ti = t_de_indice(i)
    # vecinos mas cercanos en la espiral
    mejor = 0
    dmejor = 99.0
    for k in range(len(FIB)):
        f = FIB[k]
        q = centro(i + f)
        if i + f >= N_ESCAMAS:
            q = centro(i - f)
        d = modulo(resta(q, P))
        if d < dmejor:
            dmejor = d
            mejor = k
    k2 = mejor + 1
    if k2 >= len(FIB):
        k2 = mejor - 1
    if mejor > 0 and k2 > mejor:
        fa = FIB[mejor - 1]
        qa = centro(i + fa)
        if i + fa >= N_ESCAMAS:
            qa = centro(i - fa)
        fb = FIB[k2]
        qb = centro(i + fb)
        if i + fb >= N_ESCAMAS:
            qb = centro(i - fb)
        if modulo(resta(qa, P)) < modulo(resta(qb, P)):
            k2 = mejor - 1
    a = FIB[min(mejor, k2)]
    b = FIB[max(mejor, k2)]
    # junto a la punta y al rabillo la espiral se deforma: alli van las tapas con la roseta de la foto
    if i + a + b >= N_ESCAMAS or i - a - b < 0:
        return
    esq = [media4(P, centro(i + a), centro(i + b), centro(i + a + b)),
           media4(P, centro(i + a), centro(i - b), centro(i + a - b)),
           media4(P, centro(i - a), centro(i - b), centro(i - a - b)),
           media4(P, centro(i - a), centro(i + b), centro(i - a + b))]
    # cada esquina sobre la superficie
    for k in range(4):
        esq[k] = sobre(esq[k][0], esq[k][1], esq[k][2], 0.0)
    ang = math.atan2(P[1], P[0])
    n = normal_t(ti, ang)
    arriba = unit(resta([0.0, 0.0, 1.0], por(n, n[2])))
    derecha = cruz(arriba, n)
    # ordenar las esquinas: arriba, izquierda, abajo, derecha (vistas desde fuera)
    angs = []
    for k in range(4):
        d = resta(esq[k], P)
        angs.append(math.atan2(punto(d, arriba), punto(d, derecha)))
    sup = 0
    for k in range(4):
        if abs(angs[k] - 1.5708) < abs(angs[sup] - 1.5708):
            sup = k
    orden = [sup]
    resto = []
    for k in range(4):
        if k != sup:
            resto.append(k)
    # las otras tres en sentido antihorario desde la de arriba
    while len(resto) > 0:
        ult = angs[orden[len(orden) - 1]]
        mej = 0
        dmin = 99.0
        for m in range(len(resto)):
            da = angs[resto[m]] - ult
            while da <= 0.0:
                da = da + 6.2832
            if da < dmin:
                dmin = da
                mej = m
        orden.append(resto[mej])
        resto.pop(mej)
    T = esq[orden[0]]
    L = esq[orden[1]]
    B = esq[orden[2]]
    R = esq[orden[3]]
    tam = (modulo(resta(T, B)) + modulo(resta(L, R))) / 2
    if tam < 0.002:
        return
    alto_esc = tam * entre(0.26, 0.32)
    hundir = tam * 0.05
    celda = int(azar() * 6) % 6
    if celda > 5:
        celda = 5
    luz = entre(0.9, 1.05)
    # rejilla (p, q): B(0,0) R(1,0) T(1,1) L(0,1)
    rej = []
    for jq in range(G + 1):
        fila = []
        for ip in range(G + 1):
            p = ip / G
            q = jq / G
            x = suma(suma(por(B, (1 - p) * (1 - q)), por(R, p * (1 - q))), suma(por(T, p * q), por(L, (1 - p) * q)))
            # punto sobre la superficie y relieve de la escama
            dx = abs(p - 0.5) * 2
            dy = abs(q - 0.5) * 2
            d = max(dx, dy)
            h = math.pow(max(0.0, 1.0 - math.pow(d, 1.8)), 0.7)
            # la quilla horizontal (p + q = 1 es la linea izquierda-derecha) algo mas marcada
            quilla = max(0.0, 1.0 - abs(p + q - 1.0) * 2.2)
            h = h * (0.85 + 0.15 * quilla)
            s = sobre(x[0], x[1], x[2], 0.0)
            fila.append([s, alto_esc * h - hundir, d])
        rej.append(fila)
    # desplazar por la normal de la pina en cada punto
    pts = []
    for jq in range(G + 1):
        fp = []
        for ip in range(G + 1):
            s = rej[jq][ip][0]
            tt = (s[2] - Z0) / ALTO
            nn = normal_t(min(1.0, max(0.0, tt)), math.atan2(s[1], s[0]))
            fp.append(suma(s, por(nn, rej[jq][ip][1])))
        pts.append(fp)
    # normales por diferencias
    nor = []
    for jq in range(G + 1):
        fn = []
        for ip in range(G + 1):
            i0 = max(0, ip - 1)
            i1 = min(G, ip + 1)
            j0 = max(0, jq - 1)
            j1 = min(G, jq + 1)
            dp = resta(pts[jq][i1], pts[jq][i0])
            dq = resta(pts[j1][ip], pts[j0][ip])
            nv = unit(cruz(dp, dq))
            if punto(nv, n) < 0:
                nv = por(nv, -1.0)
            fn.append(nv)
        nor.append(fn)
    base = len(E_VERTS)
    for jq in range(G + 1):
        for ip in range(G + 1):
            E_VERTS.append(pts[jq][ip])
    for jq in range(G):
        for ip in range(G):
            v00 = base + jq * (G + 1) + ip
            v10 = v00 + 1
            v11 = v00 + G + 2
            v01 = v00 + G + 1
            tri = [[v00, v10, v11], [v00, v11, v01]]
            for c in range(2):
                E_CARAS.append(tri[c])
                for e in range(3):
                    vi = tri[c][e] - base
                    jj = int(vi / (G + 1))
                    ii = vi - jj * (G + 1)
                    p = ii / G
                    q = jj / G
                    uv = celda_uv(celda, 0.5 + 0.5 * (p - q), 0.5 * (p + q))
                    E_UVS.append(uv[0])
                    E_UVS.append(uv[1])
                    E_NORM.append(nor[jj][ii])
                    d = rej[jj][ii][2]
                    o = luz * (0.78 + 0.22 * (1.0 - math.pow(d, 3.0)))
                    E_COL.append(o)
                    E_COL.append(o)
                    E_COL.append(o)
                    E_COL.append(1.0)

for i in range(N_ESCAMAS):
    escama(i)

# ------------------------------------------------------------------
# Nucleo oscuro por debajo de las escamas (tapa cualquier rendija entre ellas)
# y rabillo de madera con su corte
# ------------------------------------------------------------------
LADOS = 24
TR = 30
uv_hueco = celda_uv(0, 0.03, 0.5)
for k in range(TR + 1):
    t = k / TR
    for l in range(LADOS + 1):
        ang = l / LADOS * 6.2832
        r = radio_t(t) * 0.97
        E_VERTS.append([r * math.cos(ang), r * math.sin(ang), Z0 + t * ALTO])
for k in range(TR):
    for l in range(LADOS):
        a0 = len(E_VERTS) - (TR + 1) * (LADOS + 1) + k * (LADOS + 1) + l
        tri = [[a0, a0 + 1, a0 + LADOS + 2], [a0, a0 + LADOS + 2, a0 + LADOS + 1]]
        for c in range(2):
            E_CARAS.append(tri[c])
            for e in range(3):
                E_UVS.append(uv_hueco[0])
                E_UVS.append(uv_hueco[1])
                vv = E_VERTS[tri[c][e]]
                tt = (vv[2] - Z0) / ALTO
                E_NORM.append(normal_t(min(1.0, max(0.0, tt)), math.atan2(vv[1], vv[0])))
                E_COL.append(0.3)
                E_COL.append(0.3)
                E_COL.append(0.25)
                E_COL.append(1.0)

# tapas de la punta y de la base: casquete un poco por fuera de la superficie con la
# roseta de escamas pequenas de la vista de arriba de la foto
def tapa(ta, tb, arriba):
    rc = max(radio_t(ta), radio_t(tb))
    NT = 6
    base = len(E_VERTS)
    for k in range(NT + 1):
        t = ta + (tb - ta) * k / NT
        for l in range(LADOS + 1):
            ang = l / LADOS * 6.2832
            E_VERTS.append(sobre(math.cos(ang), math.sin(ang), Z0 + t * ALTO, 0.0012))
    for k in range(NT):
        for l in range(LADOS):
            a0 = base + k * (LADOS + 1) + l
            tri = [[a0, a0 + 1, a0 + LADOS + 2], [a0, a0 + LADOS + 2, a0 + LADOS + 1]]
            for c in range(2):
                E_CARAS.append(tri[c])
                for e in range(3):
                    vv = E_VERTS[tri[c][e]]
                    su = vv[0] / rc
                    if arriba == False:
                        su = -su
                    uv = celda_uv(8, 0.5 + 0.47 * su, 0.5 + 0.47 * vv[1] / rc)
                    E_UVS.append(uv[0])
                    E_UVS.append(uv[1])
                    tt = (vv[2] - Z0) / ALTO
                    E_NORM.append(normal_t(min(1.0, max(0.0, tt)), math.atan2(vv[1], vv[0])))
                    E_COL.append(1.0)
                    E_COL.append(1.0)
                    E_COL.append(1.0)
                    E_COL.append(1.0)

T_PUNTA = t_de_indice(N_ESCAMAS - 17)
T_BASE = t_de_indice(14)
tapa(T_PUNTA, 1.0, True)
tapa(0.0, T_BASE, False)

# rabillo: cilindro irregular algo inclinado, de la base de la pina hacia abajo
R_RAB = 0.0085
fases = [entre(0, 6.28), entre(0, 6.28)]
anillos = []
NA = 6
for k in range(NA + 1):
    t = k / NA
    z = Z0 + 0.012 - t * 0.026
    cen = [0.0012 * t, 0.0006 * t, z]
    anillo = []
    for l in range(LADOS + 1):
        ang = l / LADOS * 6.2832
        rr = R_RAB * (1.0 + 0.1 * math.sin(3 * ang + fases[0]) + 0.06 * math.sin(5 * ang + fases[1] + t * 2))
        if k == NA:
            rr = rr * 1.06
        anillo.append(suma(cen, [rr * math.cos(ang), rr * math.sin(ang), 0.0]))
    anillos.append(anillo)
base = len(E_VERTS)
for k in range(NA + 1):
    for l in range(LADOS + 1):
        E_VERTS.append(anillos[k][l])
for k in range(NA):
    for l in range(LADOS):
        a0 = base + k * (LADOS + 1) + l
        tri = [[a0, a0 + LADOS + 2, a0 + 1], [a0, a0 + LADOS + 1, a0 + LADOS + 2]]
        for c in range(2):
            E_CARAS.append(tri[c])
            for e in range(3):
                vi = tri[c][e] - base
                kk = int(vi / (LADOS + 1))
                ll = vi - kk * (LADOS + 1)
                uv = celda_uv(6, ll / LADOS, 1.0 - kk / NA)
                E_UVS.append(uv[0])
                E_UVS.append(uv[1])
                vv = anillos[kk][ll]
                E_NORM.append(unit([vv[0] - 0.0012 * kk / NA, vv[1] - 0.0006 * kk / NA, 0.0]))
                o = 1.0
                if kk == 0:
                    o = 0.6
                E_COL.append(o)
                E_COL.append(o)
                E_COL.append(o)
                E_COL.append(1.0)
# corte del rabillo (madera clara), mirando hacia abajo
cz = anillos[NA][0][2]
cc = [0.0012, 0.0006, cz]
ic = len(E_VERTS)
E_VERTS.append(cc)
for l in range(LADOS + 1):
    E_VERTS.append(anillos[NA][l])
for l in range(LADOS):
    tri = [ic, ic + 2 + l, ic + 1 + l]
    E_CARAS.append(tri)
    for e in range(3):
        vv = E_VERTS[tri[e]]
        d = resta(vv, cc)
        uv = celda_uv(7, 0.5 + d[0] / (R_RAB * 2.3), 0.5 + d[1] / (R_RAB * 2.3))
        E_UVS.append(uv[0])
        E_UVS.append(uv[1])
        E_NORM.append([0.0, 0.0, -1.0])
        E_COL.append(1.0)
        E_COL.append(1.0)
        E_COL.append(1.0)
        E_COL.append(1.0)

mesh = bpy.data.meshes.new("Pina")
mesh.from_pydata(E_VERTS, [], E_CARAS)
uvl = mesh.uv_layers.new(name="UVMap")
uvl.data.foreach_set("uv", E_UVS)
mesh.normals_split_custom_set(E_NORM)
col = mesh.color_attributes.new(name="Sombra", type='FLOAT_COLOR', domain='CORNER')
col.data.foreach_set("color", E_COL)
pina = bpy.data.objects.new("Pina_Verde", mesh)
bpy.context.collection.objects.link(pina)

img = bpy.data.images.load("pina/pina.png")
mat = bpy.data.materials.new(name="Pina_Escamas")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")
bsdf.inputs["Roughness"].default_value = 0.6
bsdf.inputs["Metallic"].default_value = 0.0
tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = img
mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
pina.data.materials.append(mat)

print("Pina verde: " + str(N_ESCAMAS) + " escamas, " + str(len(E_CARAS)) + " triangulos")
