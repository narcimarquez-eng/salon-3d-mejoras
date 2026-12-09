import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# ÑU DE LAS ASTAS: ñu con astas ramificadas, crin y barba, hecho con Python y la piel sacada
# de la hoja de 5 vistas del usuario
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil mirando a la izquierda, el mismo perfil en espejo,
# espalda y cenital (cabeza arriba). Las medidas salen de la silueta de cada foto (máscara de
# píxeles no blancos): 0,003 m por píxel (cruz a 1,3 m del suelo, 1,6 m del hocico a la
# grupa). La cenital está a 0,92 veces la escala del perfil. De frente el tronco es 1,12 veces
# más ancho que en la cenital y la cabeza 1,35 veces (la crin y el pelo de la cara).
# La piel es la propia foto proyectada (mat.color_map_views). Las astas se han medido en el
# frente (ancho y alto), el perfil (largo) y la cenital (puntas que se curvan hacia atrás).
# La crin y la barba son láminas finas con la foto del perfil.
# Ejes: Y = largo (el hocico mira a Y negativo), X = ancho, Z = altura. Metros.
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.7, bloom=0.03)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.1)

def material(nombre, color, rugosidad=0.6, metalico=0.0, barniz=0.0):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metalico
        if barniz > 0:
            bsdf.inputs["Coat Weight"].default_value = barniz
    return mat

def asignar_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return obj

def malla(nombre, verts, caras, mat, suave=True):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    obj = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(obj)
    if suave:
        # une los vértices y suaviza las normales (si no, la piel sale a facetas)
        bpy.ops.object.shade_smooth()
    return asignar_mat(obj, mat)

def esfera(nombre, centro, radio, mat, escala=(1.0, 1.0, 1.0), segmentos=16, anillos=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segmentos, ring_count=anillos, radius=radio, location=centro)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = escala
    return asignar_mat(obj, mat)

def cono(nombre, centro, r1, r2, alto, mat, vertices=8, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)

def caja(nombre, centro, tamano, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = tamano
    return asignar_mat(obj, mat)

# --- Vectores ---
def sumar(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]

def restar(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]

def por(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]

def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def unit(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-9:
        return [0.0, 0.0, 1.0]
    return [a[0] / l, a[1] / l, a[2] / l]

def tubo(nombre, pts, radios, mat, n=12, aplastar=1.0):
    # Tubo liso que sigue una lista de puntos con un radio en cada uno (patas, dedos).
    # aplastar < 1 estrecha el tubo de lado (en X); puede ser un número o uno por punto.
    verts = []
    caras = []
    m = len(pts)
    for i in range(m):
        if i == 0:
            t = restar(pts[1], pts[0])
        elif i == m - 1:
            t = restar(pts[m - 1], pts[m - 2])
        else:
            t = restar(pts[i + 1], pts[i - 1])
        t = unit(t)
        ref = [1.0, 0.0, 0.0]
        if abs(t[0]) > 0.9:
            ref = [0.0, 1.0, 0.0]
        a = unit(cruz(t, ref))
        b = unit(cruz(t, a))
        r = radios[i]
        ap = aplastar
        if isinstance(aplastar, list):
            ap = aplastar[i]
        for k in range(n):
            ang = 2 * math.pi * k / n
            d = sumar(por(a, math.cos(ang) * r), por(b, math.sin(ang) * r))
            d[0] = d[0] * ap
            verts.append(sumar(pts[i], d))
    for i in range(m - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    # tapas
    c0 = len(verts)
    verts.append(pts[0])
    c1 = len(verts)
    verts.append(pts[m - 1])
    for k in range(n):
        k2 = (k + 1) % n
        caras.append((c0, k2, k))
        caras.append((c1, (m - 1) * n + k, (m - 1) * n + k2))
    return malla(nombre, verts, caras, mat)

def interp(tabla, x, col):
    if x <= tabla[0][0]:
        return tabla[0][col]
    for i in range(len(tabla) - 1):
        a = tabla[i]
        b = tabla[i + 1]
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return a[col] + (b[col] - a[col]) * t
    return tabla[len(tabla) - 1][col]

def aleta3d(nombre, contorno, grosor, mat):
    # Aleta plana a partir de su contorno en 3D; el centro es más grueso que los bordes.
    n = len(contorno)
    c = [0.0, 0.0, 0.0]
    for q in contorno:
        c = sumar(c, q)
    c = por(c, 1.0 / n)
    nrm = [0.0, 0.0, 0.0]
    for i in range(n):
        a = restar(contorno[i], c)
        b = restar(contorno[(i + 1) % n], c)
        nrm = sumar(nrm, cruz(a, b))
    nrm = unit(nrm)
    verts = []
    for q in contorno:
        verts.append(sumar(q, por(nrm, grosor * 0.15)))
        verts.append(sumar(q, por(nrm, -grosor * 0.15)))
    ia = len(verts)
    verts.append(sumar(c, por(nrm, grosor)))
    ib = len(verts)
    verts.append(sumar(c, por(nrm, -grosor)))
    caras = []
    for i in range(n):
        j = (i + 1) % n
        caras.append((ia, 2 * i, 2 * j))
        caras.append((ib, 2 * j + 1, 2 * i + 1))
        caras.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    return malla(nombre, verts, caras, mat)

def plano_yz(puntos, x=0.0):
    out = []
    for q in puntos:
        out.append([x, q[0], q[1]])
    return out

# ==========================================
# 1. ESCALAS Y VISTAS DE LA HOJA
# ==========================================
# Medidas en píxeles de la hoja; cada vista pasa al atlas con su desplazamiento (lo imprime
# atlas_vistas.py con nu/fotos/vistas_atlas.json): perfil -390/-35, frente +600/-30,
# espalda -770/-35, cenital -2160/+556.
HOJA = "nu_astas_atlas"    # atlas de 1262 x 1194 px con solo las 4 vistas (190 KB)
ESC = 0.003
K_CEN = 0.92               # la cenital mide 0,92 px por cada px del perfil
SUELO = 597
PX_HOCICO = 409            # punta de la nariz en el perfil
FILA_HOCICO = 47           # punta de la nariz en la cenital
COL_CEN = 2316             # eje de la cenital
Y_HOCICO = -0.81
MARGEN_PX = 4
FX = ESC                   # frente y espalda a la misma escala que el perfil
KX_CEN = 1.22              # la cenital se proyecta 1,22 veces más ancha, como el tronco

def y_de(px):
    return Y_HOCICO + (px - PX_HOCICO) * ESC

def z_de(py):
    return (SUELO - py) * ESC

def p(px, py, x=0.0):
    return [x, y_de(px), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

V_PERFIL = vista("x", 0, 400 - 390, 45 - 35, 1030 - 390, SUELO - 35, y_de(400), y_de(1030), z_de(45), 0.0, 1.4)
# Frente: centro en la columna 207,5; la derecha de la foto es +X
V_FRENTE = vista("y", -1, 60 + 600, 40 - 30, 350 + 600, SUELO - 30, (60 - 207.5) * FX, (350 - 207.5) * FX, z_de(40), 0.0, 1.1)
# Espalda: centro en 1879; la derecha de la foto es -X
V_ESPALDA = vista("y", 1, 1740 - 770, 45 - 35, 2022 - 770, SUELO - 35, (1879 - 1740) * FX, (1879 - 2022) * FX, z_de(45), 0.0, 0.8)
# Cenital con la cabeza arriba ("zr")
V_CENITAL = vista("zr", 1, 2170 - 2160, FILA_HOCICO + 556, 2458 - 2160, 628 + 556,
                  (COL_CEN - 2170) / K_CEN * ESC * KX_CEN, (COL_CEN - 2458) / K_CEN * ESC * KX_CEN,
                  Y_HOCICO, Y_HOCICO + (628 - FILA_HOCICO) / K_CEN * ESC, 1.0)

def material_foto(nombre, vistas, rugosidad=0.9):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

def con_peso(v, peso):
    return [v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], peso]

m_piel = material_foto("NU_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_pata = material_foto("NU_Patas", [V_PERFIL, V_FRENTE, V_ESPALDA])
m_cabeza = material_foto("NU_Cabeza", [V_PERFIL, con_peso(V_CENITAL, 0.3), con_peso(V_FRENTE, 0.9)])
m_lamina = material_foto("NU_Crin", [V_PERFIL])
m_oreja = material_foto("NU_Oreja", [con_peso(V_FRENTE, 1.5), con_peso(V_ESPALDA, 1.0), con_peso(V_CENITAL, 0.5)])
m_asta = material("NU_Asta", (0.09, 0.075, 0.06, 1.0), 0.7)
m_asta_punta = material("NU_Asta_Punta", (0.13, 0.11, 0.09, 1.0), 0.8)
m_hueso = material("NU_Hueso", (0.36, 0.32, 0.27, 1.0), 0.7)
m_pezuna = material("NU_Pezuna", (0.05, 0.045, 0.04, 1.0), 0.45)

# ==========================================
# 2. TRONCO: del cráneo a la grupa en una pieza
# ==========================================
# Perfil: [px, arriba, abajo]; arriba, la base de la crin; entre las patas, la barriga
PERFIL = [
    [488, 182, 336], [500, 180, 336], [520, 178, 336], [540, 178, 336], [560, 178, 340],
    [580, 176, 345], [600, 175, 352], [620, 172, 365], [640, 172, 382], [660, 174, 393],
    [680, 176, 392], [700, 181, 390], [720, 188, 393], [740, 197, 396], [760, 206, 398],
    [790, 209, 397], [820, 212, 390], [840, 214, 398], [860, 217, 415], [880, 222, 425],
    [900, 232, 422], [910, 240, 414], [920, 250, 398], [927, 261, 380], [932, 278, 358], [934, 300, 338],
]
# Cenital: [fila, medio ancho en px] del cuerpo, sin astas ni orejas
CENITAL = [
    [47, 4], [52, 14], [60, 20], [70, 23], [90, 23], [100, 28], [110, 31], [140, 34], [180, 38],
    [200, 41], [215, 45], [230, 50], [240, 60], [260, 68], [290, 71], [310, 66], [330, 68],
    [350, 75], [380, 77], [400, 75], [420, 67], [435, 63], [450, 68], [470, 71], [490, 66],
    [510, 58], [525, 46], [535, 36], [541, 22], [545, 10],
]

def fila_de(px):
    return FILA_HOCICO + (px - PX_HOCICO) * K_CEN

def kx(px):
    if px <= 520:
        return 1.35
    if px <= 640:
        return 1.35 - 0.15 * (px - 520) / 120.0
    if px <= 800:
        return 1.20
    if px <= 880:
        return 1.20 - 0.10 * (px - 800) / 80.0
    return 1.10 - 0.12 * min(1.0, (px - 880) / 55.0)

def seccion(y, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX):
    px = (y - Y_HOCICO) / ESC + PX_HOCICO
    top = z_de(interp(tabla, px, 1) + margen)
    bot = z_de(interp(tabla, px, 2) - margen * 0.5)
    hw = (interp(CENITAL, fila_de(px), 1) * ancho * kx(px) - margen) / K_CEN * ESC
    if hw < 0.006:
        hw = 0.006
    zc = bot + (top - bot) * 0.5
    return [zc, top - zc, zc - bot, hw]

def pieza(nombre, px0, px1, mat, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX, NS=64, NT=24, cuadrado=0.15):
    # Tubo cerrado cuyo contorno sale del perfil (arriba/abajo) y de la cenital (ancho).
    Y0 = y_de(px0)
    Y1 = y_de(px1)
    verts = []
    for i in range(NS + 1):
        y = Y0 + (Y1 - Y0) * i / NS
        q = seccion(y, tabla, ancho, margen)
        for k in range(NT):
            ang = 2 * math.pi * k / NT
            c = math.cos(ang)
            sn = math.sin(ang)
            if sn >= 0:
                z = q[0] + math.pow(sn, 0.8 - cuadrado * 0.6) * q[1]
            else:
                z = q[0] - math.pow(-sn, 0.85 - cuadrado * 0.6) * q[2]
            x = c * q[3] * (1.0 - 0.10 * sn)
            if abs(c) > 0.0:
                x = x * math.pow(abs(c), -cuadrado)
            verts.append((x, y, z))
    caras = []
    for i in range(NS):
        for k in range(NT):
            k2 = (k + 1) % NT
            caras.append((i * NT + k, (i + 1) * NT + k, (i + 1) * NT + k2, i * NT + k2))
    ip = len(verts)
    verts.append((0.0, Y0 - 0.004, seccion(Y0, tabla, ancho, margen)[0]))
    iq = len(verts)
    verts.append((0.0, Y1 + 0.004, seccion(Y1, tabla, ancho, margen)[0]))
    for k in range(NT):
        k2 = (k + 1) % NT
        caras.append((ip, k2, k))
        caras.append((iq, NS * NT + k, NS * NT + k2))
    return malla(nombre, verts, caras, mat)

pieza("NU_Cuerpo", 488, 934, m_piel, NS=64, NT=26, cuadrado=0.1)

# ==========================================
# 3. CABEZA: hocico largo de ñu (perfil ampliado a 4x)
# ==========================================
HOCICO = [[409, 300, 322], [414, 275, 330], [420, 262, 333], [428, 240, 336], [438, 222, 338],
          [448, 206, 338], [458, 194, 339], [470, 186, 339], [482, 181, 337], [495, 180, 335],
          [508, 181, 335]]
pieza("NU_Hocico", 409, 508, m_cabeza, HOCICO, ancho=1.0, margen=1.5, NS=30, NT=32, cuadrado=0.25)

# Crin: lámina sobre el cuello con el pelo de punta del perfil
CRIN = [[505, 182], [515, 174], [530, 166], [548, 160], [565, 160], [585, 161], [600, 159], [620, 162],
        [640, 166], [660, 170], [680, 174], [700, 180], [718, 188], [735, 198],
        [720, 196], [690, 186], [650, 182], [600, 182], [560, 186], [520, 190]]
crin = []
for q in CRIN:
    crin.append(p(q[0], q[1]))
aleta3d("NU_Crin", crin, 0.03, m_lamina)

# Barba: lámina que cuelga del cuello (perfil, filas 335-387)
BARBA = [[462, 334], [470, 348], [480, 348], [495, 342], [510, 336], [525, 344], [540, 350],
         [552, 358], [560, 366], [572, 364], [585, 362], [598, 364],
         [590, 355], [560, 345], [520, 332], [490, 330]]
barba = []
for q in BARBA:
    barba.append(p(q[0], q[1]))
# (la barba en lámina se veía como una repisa: se deja la de la propia piel)

# Orejas: salen de lado bajo las astas; de frente van de ±47 a ±112 px, filas 180-205
def oreja(nombre, lado, mat, n=12, anillos=8):
    base = p(512, 194, lado * 0.13)
    punta = p(528, 192, lado * 0.335)
    t = unit(restar(punta, base))
    a = unit(cruz(t, [0.0, 0.0, 1.0]))
    b = cruz(t, a)
    verts = []
    caras = []
    for i in range(anillos):
        f = i / (anillos - 1.0)
        c = sumar(base, por(restar(punta, base), f))
        g = math.pow(1.0 - 0.97 * f, 0.55) * (0.75 + 0.5 * math.sin(math.pi * min(1.0, f * 1.4)))
        r1 = 0.046 * g   # alto
        r2 = 0.012 * g   # grueso
        for k in range(n):
            ang = 2 * math.pi * k / n
            # cara de delante algo hundida (cuenco)
            ra = r2
            if math.cos(ang) < 0:
                ra = r2 * 0.4
            verts.append(sumar(c, sumar(por(a, math.cos(ang) * ra), por(b, math.sin(ang) * r1))))
    for i in range(anillos - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    return malla(nombre, verts, caras, mat)

for lado in [-1, 1]:
    oreja("NU_Oreja_" + str(lado), lado, m_oreja)

# ==========================================
# 4. ASTAS RAMIFICADAS
# ==========================================
# Puntos [x en px desde el eje (frente), px del perfil, fila]. La viga sale del cráneo hacia
# fuera (frente: columna 180 -> 110, filas 165-150), sube en una punta larga hasta la fila 45 y
# echa tres candiles: uno hacia delante y fuera, uno corto hacia arriba junto a la base y otro
# hacia fuera y atrás que se curva como en la cenital.
def q3(lado, q):
    return p(q[1], q[2], lado * q[0] * ESC)

VIGA = [[20, 492, 172], [42, 498, 162], [68, 510, 153], [88, 524, 146], [99, 536, 132],
        [101, 542, 108], [96, 543, 82], [88, 540, 60], [80, 537, 45]]
VIGA_R = [12, 11, 10, 9.5, 8.5, 7, 5.5, 3.8, 1.2]
CANDILES = [
    [[[68, 510, 153], [92, 494, 136], [112, 480, 118], [124, 472, 104]], [8, 6.5, 4.5, 1.2]],
    [[[40, 499, 162], [37, 497, 140], [34, 495, 120], [33, 494, 104]], [7.5, 6, 4, 1.0]],
    [[[96, 532, 138], [116, 538, 146], [128, 546, 156], [124, 556, 164], [108, 564, 160]], [7, 6, 5, 3.5, 1.0]],
]

def asta(lado):
    pts = []
    rs = []
    for i in range(len(VIGA)):
        pts.append(q3(lado, VIGA[i]))
        rs.append(VIGA_R[i] * ESC)
    tubo("NU_Asta_" + str(lado), pts, rs, m_asta, n=12)
    for j in range(len(CANDILES)):
        c = CANDILES[j]
        pts = []
        rs = []
        for i in range(len(c[0])):
            pts.append(q3(lado, c[0][i]))
            rs.append(c[1][i] * ESC)
        tubo("NU_Candil_" + str(lado) + "_" + str(j), pts, rs, m_asta, n=10)
    # roseta en la base, más clara y rugosa
    tubo("NU_Roseta_" + str(lado), [q3(lado, [10, 490, 176]), q3(lado, [24, 493, 170])],
         [15 * ESC, 14 * ESC], m_asta_punta, n=12)

for lado in [-1, 1]:
    asta(lado)

# ==========================================
# 5. PATAS (medidas en la máscara del perfil; de frente a ±40 px y de espaldas a ±42 px)
# ==========================================
def pezuna(nombre, centro):
    esfera(nombre, centro, 1.0, m_pezuna, escala=(0.04, 0.06, 0.028), segmentos=12, anillos=8)

for lado in [-1, 1]:
    s = lado
    delantera = [p(656, 370, s * 0.12), p(652, 420, s * 0.12), p(650, 465, s * 0.12), p(651, 510, s * 0.12),
                 p(650, 550, s * 0.12), p(644, 568, s * 0.12), p(636, 578, s * 0.12)]
    tubo("NU_Pata_Del_" + str(s), delantera, [0.085, 0.066, 0.062, 0.05, 0.052, 0.05, 0.045], m_pata, n=14)
    pezuna("NU_Pezuna_Del_" + str(s), p(628, 586, s * 0.12))

# Traseras: una adelantada (fila 500 en 864-888) y otra atrasada (913-936), como en la foto
TRASERA_A = [p(878, 330), p(884, 420), p(884, 470), p(877, 500), p(868, 530), p(860, 555), p(852, 570), p(846, 578)]
TRASERA_B = [p(905, 330), p(915, 420), p(924, 465), p(925, 500), p(924, 530), p(922, 556), p(915, 570), p(910, 578)]
RADIOS_T = [0.07, 0.095, 0.06, 0.042, 0.04, 0.038, 0.044, 0.042]
for lado, pts, fin in [[-1, TRASERA_A, p(840, 587)], [1, TRASERA_B, p(904, 588)]]:
    ptsx = []
    for q in pts:
        xx = lado * 0.125
        if q[2] > z_de(380):
            xx = lado * 0.10
        ptsx.append([xx, q[1], q[2]])
    tubo("NU_Pata_Tras_" + str(lado), ptsx, RADIOS_T, m_pata, n=14)
    pezuna("NU_Pezuna_Tras_" + str(lado), [lado * 0.125, fin[1], fin[2]])

# Cola: sale de la grupa y cuelga; la borla de pelo negro es una lámina con la foto del perfil
m_cola = material_foto("NU_Cola", [V_PERFIL, con_peso(V_ESPALDA, 0.7)])
tubo("NU_Cola", [p(930, 268), p(938, 300), p(943, 340), p(948, 380), p(955, 405)],
     [0.024, 0.022, 0.02, 0.016, 0.005], m_cola, n=10)
COLA = [[928, 262], [938, 290], [944, 330], [950, 372], [962, 405], [980, 432], [998, 458], [1008, 488],
        [1000, 494], [984, 478], [966, 466], [950, 455], [940, 430], [936, 395], [934, 350], [930, 300]]
cola = []
for q in COLA:
    cola.append(p(q[0], q[1]))
aleta3d("NU_Cola_Pelo", cola, 0.022, m_cola)

# ==========================================
# 6. BULTOS DEL ESPINAZO (vértebras que asoman en la cenital y la espalda)
# ==========================================
def lomo(px):
    return interp(PERFIL, px, 1)

for i in range(9):
    px = 770 + i * 19
    esfera("NU_Vertebra_" + str(i), p(px, lomo(px) + 1), 1.0, m_hueso, escala=(0.010, 0.016, 0.008), segmentos=10, anillos=6)

# Suelo
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=0.02, location=(0, 0, -0.01))
suelo = bpy.context.active_object
suelo.name = "NU_Suelo"
asignar_mat(suelo, material("NU_Suelo", (0.78, 0.76, 0.70, 1.0), 0.9))
