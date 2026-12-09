import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# CONEJO DE LAS ESPINAS: conejo monstruoso de pelo rojo, encorvado, con orejas largas,
# colmillos y pinchos de hueso en el lomo, hecho con Python y la piel sacada de la hoja de
# 5 vistas del usuario
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil mirando a la izquierda, el mismo perfil en espejo,
# espalda y cenital (cabeza arriba). Las medidas salen de la silueta de cada foto (máscara de
# píxeles no blancos): 0,0022 m por píxel (cruz a 0,8 m del suelo, 1,18 m con las orejas,
# 1,2 m del hocico a la grupa). La cenital está a la misma escala que el perfil; de frente
# el tronco es 1,05 veces más ancho que en la cenital.
# La piel es la propia foto proyectada (mat.color_map_views). Orejas: hoja curvada medida
# fila a fila en el perfil y abierta hacia fuera como en el frente. Boca, colmillos, garras y
# pinchos van aparte.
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
# atlas_vistas.py con conejo/fotos/vistas_atlas.json): perfil -418/-38, frente +560/-34,
# espalda -714/-34, cenital -2136/+550.
HOJA = "conejo_espinas_atlas"   # atlas de 1311 x 1190 px con solo las 4 vistas (225 KB)
ESC = 0.0022
K_CEN = 1.0                # la cenital está a la misma escala que el perfil
SUELO = 595
PX_HOCICO = 434            # punta de la nariz en el perfil
FILA_HOCICO = 45           # punta de la nariz en la cenital
Y_HOCICO = -0.62
MARGEN_PX = 5
FX = ESC                   # frente y espalda: metros por píxel en horizontal
KX_CEN = 1.05              # la cenital se proyecta 1,05 veces más ancha, como el tronco

def y_de(px):
    return Y_HOCICO + (px - PX_HOCICO) * ESC

def z_de(py):
    return (SUELO - py) * ESC

def p(px, py, x=0.0):
    return [x, y_de(px), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

V_PERFIL = vista("x", 0, 428 - 418, 48 - 38, 1030 - 418, SUELO - 38, y_de(428), y_de(1030), z_de(48), 0.0, 1.4)
# Frente: centro en la columna 234; la derecha de la foto es +X
V_FRENTE = vista("y", -1, 72 + 560, 44 - 34, 396 + 560, SUELO - 34, (72 - 234) * FX, (396 - 234) * FX, z_de(44), 0.0, 1.1)
# Espalda: centro en 1852,5; la derecha de la foto es -X
V_ESPALDA = vista("y", 1, 1690 - 714, 44 - 34, 2015 - 714, SUELO - 34, (1852.5 - 1690) * FX, (1852.5 - 2015) * FX, z_de(44), 0.0, 0.8)
# Cenital con la cabeza arriba ("zr"); la nariz está en la fila 45, el eje en la columna 2317
V_CENITAL = vista("zr", 1, 2146 - 2136, FILA_HOCICO + 550, 2488 - 2136, 630 + 550,
                  (2317 - 2146) / K_CEN * ESC * KX_CEN, (2317 - 2488) / K_CEN * ESC * KX_CEN,
                  Y_HOCICO, Y_HOCICO + (630 - FILA_HOCICO) / K_CEN * ESC, 1.0)

def material_foto(nombre, vistas, rugosidad=0.85):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

def frente_con_peso(peso):
    return vista("y", -1, V_FRENTE[2], V_FRENTE[3], V_FRENTE[4], V_FRENTE[5], V_FRENTE[6], V_FRENTE[7], V_FRENTE[8], V_FRENTE[9], peso)

m_piel = material_foto("CO_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_pata = material_foto("CO_Patas", [V_PERFIL, V_FRENTE, V_ESPALDA])
m_cabeza = material_foto("CO_Cabeza", [V_PERFIL, V_CENITAL, frente_con_peso(0.7)])
m_oreja = material_foto("CO_Oreja", [V_PERFIL, frente_con_peso(1.2), V_ESPALDA])
m_hueso = material("CO_Hueso", (0.56, 0.49, 0.35, 1.0), 0.55)
m_garra = material("CO_Garra", (0.14, 0.11, 0.10, 1.0), 0.45)
m_diente = material("CO_Diente", (0.84, 0.78, 0.62, 1.0), 0.4)
m_boca = material("CO_Boca", (0.12, 0.03, 0.035, 1.0), 0.85)

# ==========================================
# 2. TRONCO: de la cabeza a la grupa, encorvado
# ==========================================
# Perfil: [px, arriba, abajo] sin orejas ni pinchos; entre las patas, la línea de la barriga
PERFIL = [
    [505, 203, 310], [520, 193, 335], [540, 186, 345], [560, 194, 360], [580, 204, 385],
    [600, 214, 405], [620, 224, 425], [640, 231, 435], [660, 237, 438], [700, 242, 442],
    [740, 247, 444], [780, 252, 444], [820, 258, 442], [860, 270, 440], [880, 279, 440],
    [900, 290, 438], [920, 305, 435], [940, 326, 430], [952, 348, 422], [960, 372, 412],
    [964, 395, 402],
]
# Cenital: [fila, medio ancho en px] del cuerpo, sin las orejas ni las patas
CENITAL = [
    [45, 3], [55, 22], [70, 30], [85, 39], [100, 44], [115, 50], [130, 55], [150, 57], [175, 56],
    [190, 55], [210, 64], [235, 92], [260, 104], [280, 110], [300, 112], [330, 104], [360, 96],
    [385, 90], [410, 100], [440, 118], [470, 124], [500, 124], [520, 118], [540, 104], [555, 90],
    [568, 70], [578, 40], [584, 15],
]

def fila_de(px):
    return FILA_HOCICO + (px - PX_HOCICO) * K_CEN

def seccion(y, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX):
    px = (y - Y_HOCICO) / ESC + PX_HOCICO
    top = z_de(interp(tabla, px, 1) + margen)
    bot = z_de(interp(tabla, px, 2) - margen * 0.5)
    k = 1.0 if px < 600 else KX_CEN
    hw = (interp(CENITAL, fila_de(px), 1) * ancho * k - margen) / K_CEN * ESC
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

pieza("CO_Cuerpo", 505, 964, m_piel, NS=64, NT=26, cuadrado=0.1)

# ==========================================
# 3. CABEZA: hocico, mandíbula y boca abierta (perfil ampliado a 5x)
# ==========================================
HOCICO = [[435, 262, 280], [440, 250, 285], [450, 240, 290], [460, 232, 292], [470, 226, 292],
          [480, 220, 290], [490, 212, 292], [500, 205, 300], [510, 198, 310], [520, 193, 322],
          [530, 188, 332]]
pieza("CO_Hocico", 435, 528, m_cabeza, HOCICO, ancho=0.95, margen=2.0, NS=30, NT=32, cuadrado=0.25)
MANDIBULA = [[462, 318, 326], [465, 320, 330], [475, 318, 338], [485, 316, 342], [495, 313, 342],
             [505, 310, 340], [515, 314, 335], [525, 320, 332]]
pieza("CO_Mandibula", 463, 525, m_cabeza, MANDIBULA, ancho=0.8, margen=1.0, NS=16, NT=24, cuadrado=0.3)
BOCA = [[466, 292, 320], [475, 292, 318], [485, 291, 316], [495, 298, 313], [503, 306, 311]]
pieza("CO_Boca", 467, 503, m_boca, BOCA, ancho=0.65, margen=0.0, NS=10, NT=16, cuadrado=0.2)

def hw_cen(px, ancho=1.0):
    return interp(CENITAL, fila_de(px), 1) * ancho / K_CEN * ESC

def diente(nombre, base, punta, r):
    medio = sumar(por(base, 0.5), por(punta, 0.5))
    tubo(nombre, [base, medio, punta], [r, r * 0.6, r * 0.08], m_diente, n=8)

for lado in [-1, 1]:
    s = lado
    # colmillos de arriba (columnas 452 y 465, de la fila 285 a la 313)
    diente("CO_Colmillo_Arr_" + str(s), p(453, 284, s * hw_cen(453) * 0.6), p(454, 313, s * hw_cen(453) * 0.58), 0.008)
    diente("CO_Diente_Arr_" + str(s), p(466, 287, s * hw_cen(466) * 0.65), p(467, 312, s * hw_cen(466) * 0.63), 0.007)
    # colmillo de abajo, hacia delante y arriba (de (478, 322) a (462, 316))
    diente("CO_Colmillo_Ab_" + str(s), p(479, 324, s * hw_cen(478) * 0.55), p(463, 316, s * hw_cen(470) * 0.5), 0.007)

# ==========================================
# 4. OREJAS: hoja curvada medida fila a fila en el perfil, abierta hacia delante y afuera
# ==========================================
# [fila, columna delantera, columna trasera] de la oreja en el perfil
OREJA = [[212, 552, 598], [195, 542, 600], [180, 538, 612], [165, 544, 628], [150, 548, 637],
         [135, 552, 647], [120, 557, 640], [105, 565, 646], [90, 586, 657], [75, 591, 660], [62, 609, 630]]
# distancia del centro de la oreja al eje (frente): [fila, px]
OREJA_X = [[212, 34], [190, 44], [150, 62], [110, 80], [70, 100], [60, 104]]

def oreja(nombre, lado, mat, NW=9, grosor=0.007):
    s = lado
    filas = len(OREJA)
    frente = []
    atras = []
    for i in range(filas):
        f = OREJA[i]
        r = f[0]
        c = (f[1] + f[2]) * 0.5
        w = (f[2] - f[1]) * 0.5 - 3.0
        if w < 1.0:
            w = 1.0
        xc = s * interp(OREJA_X, r, 1) * FX
        # la hoja va en diagonal: el borde de atrás más afuera (0,8 de su anchura en X)
        n = unit([s * 1.0, -0.8, 0.0])        # hacia donde mira la parte abierta
        for j in range(NW):
            t = -1.0 + 2.0 * j / (NW - 1.0)
            hondo = 0.35 * w * ESC * (1.0 - t * t)
            q = [xc + s * t * w * 0.8 * ESC, y_de(c + t * w), z_de(r)]
            q = sumar(q, por(n, -hondo))
            frente.append(q)
            atras.append(sumar(q, por(n, -grosor)))
    verts = []
    for q in frente:
        verts.append(q)
    for q in atras:
        verts.append(q)
    off = len(frente)
    caras = []
    for i in range(filas - 1):
        for j in range(NW - 1):
            a = i * NW + j
            caras.append((a, a + 1, a + NW + 1, a + NW))
            caras.append((off + a, off + a + NW, off + a + NW + 1, off + a + 1))
    # cantos: los dos bordes y la punta
    for i in range(filas - 1):
        a = i * NW
        caras.append((a, a + NW, off + a + NW, off + a))
        b = i * NW + NW - 1
        caras.append((b, off + b, off + b + NW, b + NW))
    t0 = (filas - 1) * NW
    for j in range(NW - 1):
        caras.append((t0 + j, off + t0 + j, off + t0 + j + 1, t0 + j + 1))
    return malla(nombre, verts, caras, mat)

for lado in [-1, 1]:
    oreja("CO_Oreja_" + str(lado), lado, m_oreja)

# ==========================================
# 5. PATAS: delanteras rectas y traseras de salto (muslo, rodilla, corvejón y pie largo)
# ==========================================
def garras(prefijo, px_punta, fila, ancho_pata, xc, n=4):
    for i in range(n):
        xo = xc + (i - (n - 1) / 2.0) * ancho_pata * 2.0 / n
        y0 = y_de(px_punta + 18)
        pts = [[xo, y0, z_de(fila)], [xo, y0 - 0.03, z_de(fila) - 0.008], [xo, y0 - 0.05, 0.004]]
        tubo(prefijo + "_" + str(i), pts, [0.009, 0.006, 0.0015], m_garra, n=6)

for lado in [-1, 1]:
    s = lado
    # Delantera (perfil): fila 450 de 632 a 715, fila 510 de 621 a 686, mano de 552 a 666;
    # de frente a ±0,185 m
    delantera = [p(676, 400, s * 0.17), p(673, 450, s * 0.18), p(667, 480, s * 0.185), p(653, 510, s * 0.185),
                 p(644, 540, s * 0.185), p(632, 562, s * 0.185)]
    tubo("CO_Pata_Del_" + str(s), delantera, [0.095, 0.09, 0.08, 0.072, 0.068, 0.062], m_pata, n=14)
    esfera("CO_Mano_" + str(s), p(606, 579, s * 0.185), 1.0, m_pata, escala=(0.065, 0.11, 0.03), segmentos=14, anillos=8)
    garras("CO_Garra_Del_" + str(s), 556, 578, 0.06, s * 0.185)
    # Trasera: muslo (cadera 880,370 → rodilla 820,455), espinilla hasta el corvejón (925,505)
    # y el pie largo por el suelo hasta los dedos (750,582); de espaldas a ±0,18 m
    trasera = [p(880, 370, s * 0.15), p(845, 420, s * 0.17), p(822, 455, s * 0.18), p(880, 490, s * 0.18),
               p(918, 512, s * 0.18), p(912, 545, s * 0.18), p(880, 570, s * 0.18), p(820, 580, s * 0.18),
               p(772, 583, s * 0.18)]
    tubo("CO_Pata_Tras_" + str(s), trasera, [0.14, 0.13, 0.11, 0.09, 0.085, 0.075, 0.055, 0.045, 0.035], m_pata, n=16)
    garras("CO_Garra_Tras_" + str(s), 752, 580, 0.055, s * 0.18)

# Rabo: mechón de pelo de la grupa (columnas 950-1024, filas 380-440)
tubo("CO_Rabo", [p(948, 388), p(972, 400), p(996, 412), p(1018, 424)], [0.05, 0.05, 0.038, 0.008], m_piel, n=10)

# ==========================================
# 6. PINCHOS DE HUESO por el espinazo (perfil) y un par a los lados en los hombros (cenital)
# ==========================================
def pincho(nombre, base, punta, r):
    d = restar(punta, base)
    medio = sumar(base, sumar(por(d, 0.5), [0.0, -0.08 * abs(d[2]), 0.0]))
    hundida = sumar(base, por(unit(d), -r * 1.2))
    tubo(nombre, [hundida, base, medio, punta], [r * 1.05, r, r * 0.55, r * 0.05], m_hueso, n=8)

def lomo(px):
    return interp(PERFIL, px, 1)

# [px base, px punta, fila punta, radio]
ESPINAZO = [[600, 610, 228, 0.008], [628, 642, 216, 0.011], [685, 705, 194, 0.017], [735, 752, 211, 0.015],
            [765, 778, 228, 0.012], [790, 800, 239, 0.011], [815, 822, 245, 0.010], [848, 858, 257, 0.010],
            [874, 882, 275, 0.009], [905, 916, 297, 0.008]]
for i, e in enumerate(ESPINAZO):
    pincho("CO_Pincho_Lomo_" + str(i), p(e[0], lomo(e[0]) + 6), p(e[1], e[2]), e[3])
    if 2 <= i <= 6:
        for lado in [-1, 1]:
            pincho("CO_Pincho_Lado_" + str(lado) + "_" + str(i), p(e[0] + 6, lomo(e[0]) + 16, lado * 0.06),
                   p(e[0] + 18, lomo(e[0]) - 6, lado * 0.085), e[3] * 0.7)

# Suelo
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.85, depth=0.02, location=(0, 0, -0.01))
suelo = bpy.context.active_object
suelo.name = "CO_Suelo"
asignar_mat(suelo, material("CO_Suelo", (0.78, 0.76, 0.70, 1.0), 0.9))
