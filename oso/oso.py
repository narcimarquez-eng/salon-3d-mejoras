import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# OSO DE LAS ESPINAS: oso pardo monstruoso con pinchos de hueso, hecho con Python y la piel
# sacada de la hoja de 5 vistas del usuario
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil mirando a la izquierda, el mismo perfil en espejo,
# espalda y cenital (cabeza arriba, patas abiertas como una alfombra). Las medidas salen de la
# silueta de cada foto: 0,0033 m por píxel (cruz a 1,15 m del suelo, 1,9 m de hocico a grupa:
# un oso pardo grande). La cenital está a 0,965 veces la escala del perfil; de ella solo se usa
# el ancho del cuerpo y de la cabeza (sus patas no están en la postura de pie). De frente y de
# espaldas el oso es más ancho que en la cenital (pelo ahuecado y hombros): el tronco se
# ensancha 1,3 veces sobre la cenital y la cabeza no.
# La piel es la propia foto proyectada (mat.color_map_views); boca, colmillos, garras y pinchos
# son piezas aparte.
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
# atlas_vistas.py con oso/fotos/vistas_atlas.json): perfil -415/-110, frente +568/-100,
# espalda -736/-100, cenital -2141/+448.
HOJA = "oso_espinas_atlas"   # atlas de 1331 x 1084 px con solo las 4 vistas (200 KB)
ESC = 0.0033
K_CEN = 0.965              # la cenital mide 0,965 px por cada px del perfil
SUELO = 546
PX_HOCICO = 436            # punta de la nariz en el perfil
FILA_HOCICO = 42           # punta de la nariz en la cenital
Y_HOCICO = -0.95
MARGEN_PX = 6
FX = ESC * 1.12            # frente y espalda: metros por píxel en horizontal
KX_CEN = 1.3               # la cenital se proyecta 1,3 veces más ancha, como el tronco

def y_de(px):
    return Y_HOCICO + (px - PX_HOCICO) * ESC

def z_de(py):
    return (SUELO - py) * ESC

def p(px, py, x=0.0):
    return [x, y_de(px), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

# Perfil (2.ª figura, hocico a la izquierda); vale para los dos costados (la 3.ª es su espejo)
V_PERFIL = vista("x", 0, 425 - 415, 120 - 110, 1035 - 415, SUELO - 110, y_de(425), y_de(1035), z_de(120), 0.0, 1.4)
# Frente: la columna 236,5 es el centro; la derecha de la foto es +X
V_FRENTE = vista("y", -1, 72 + 568, 110 - 100, 402 + 568, SUELO - 100, (72 - 236.5) * FX, (402 - 236.5) * FX, z_de(110), 0.0, 1.15)
# Espalda: centro en 1891; la derecha de la foto es -X
V_ESPALDA = vista("y", 1, 1726 - 736, 110 - 100, 2057 - 736, SUELO - 100, (1891 - 1726) * FX, (1891 - 2057) * FX, z_de(110), 0.0, 0.75)
# Cenital con la cabeza arriba ("zr": horizontal = X, vertical = Y); la nariz está en la fila 42
V_CENITAL = vista("zr", 1, 2151 - 2141, FILA_HOCICO + 448, 2487 - 2141, 626 + 448,
                  (2318 - 2151) / K_CEN * ESC * KX_CEN, (2318 - 2487) / K_CEN * ESC * KX_CEN,
                  Y_HOCICO, Y_HOCICO + (626 - FILA_HOCICO) / K_CEN * ESC, 1.0)

def material_foto(nombre, vistas, rugosidad=0.9):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_piel = material_foto("OS_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_pata = material_foto("OS_Patas", [V_PERFIL, V_FRENTE, V_ESPALDA])
m_cabeza = material_foto("OS_Cabeza", [V_PERFIL, V_CENITAL, vista("y", -1, V_FRENTE[2], V_FRENTE[3], V_FRENTE[4], V_FRENTE[5],
                                       V_FRENTE[6], V_FRENTE[7], V_FRENTE[8], V_FRENTE[9], 0.6)])
m_hueso = material("OS_Hueso", (0.66, 0.58, 0.42, 1.0), 0.5)
m_garra = material("OS_Garra", (0.62, 0.55, 0.40, 1.0), 0.45)
m_diente = material("OS_Diente", (0.80, 0.74, 0.60, 1.0), 0.4)
m_boca = material("OS_Boca", (0.09, 0.02, 0.022, 1.0), 0.85)

# ==========================================
# 2. TRONCO: del cráneo a la grupa en una pieza
# ==========================================
# Perfil: [px, arriba, abajo] sin pinchos ni pelos sueltos; entre las patas, la línea de la barriga
PERFIL = [
    [490, 232, 318], [500, 222, 330], [510, 216, 338], [520, 212, 345], [540, 205, 350],
    [560, 200, 350], [580, 194, 352], [600, 189, 357], [620, 184, 368], [640, 179, 382],
    [660, 174, 396], [700, 170, 408], [740, 179, 413], [760, 187, 415], [780, 195, 420],
    [800, 201, 424], [840, 200, 426], [880, 199, 424], [900, 206, 420], [920, 214, 415],
    [940, 225, 410], [960, 239, 404], [980, 251, 396], [995, 264, 390], [1003, 277, 384],
    [1008, 292, 374], [1011, 318, 358], [1013, 338, 346],
]
# Cenital: [fila, medio ancho en px] del cuerpo, sin las patas abiertas
CENITAL = [
    [42, 6], [50, 17], [60, 21], [80, 24], [92, 34], [100, 60], [110, 66], [130, 68], [150, 68],
    [170, 70], [190, 76], [210, 82], [240, 88], [280, 92], [330, 92], [380, 94], [430, 96],
    [470, 99], [520, 99], [550, 96], [565, 88], [580, 80], [590, 62], [596, 36], [600, 12],
]

def fila_de(px):
    return FILA_HOCICO + (px - PX_HOCICO) * K_CEN

def kx(px):
    # el tronco es 1,3 veces más ancho que en la cenital; la cabeza, igual
    if px <= 545:
        return 1.0
    if px <= 640:
        return 1.0 + 0.3 * (px - 545) / 95.0
    if px <= 960:
        return 1.3
    return 1.3 - 0.15 * min(1.0, (px - 960) / 40.0)

def seccion(y, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX):
    px = (y - Y_HOCICO) / ESC + PX_HOCICO
    # el cuerpo queda unos px por dentro de la silueta: la costura cae en pelo tupido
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

pieza("OS_Cuerpo", 490, 1013, m_piel, NS=66, NT=28, cuadrado=0.08)

# ==========================================
# 3. CABEZA: hocico, mandíbula y boca abierta (medidos en el perfil ampliado)
# ==========================================
# Hocico (mandíbula de arriba): [px, arriba, labio de arriba]
HOCICO = [[437, 272, 284], [442, 265, 290], [450, 261, 295], [460, 257, 299], [470, 250, 300],
          [480, 240, 302], [490, 230, 305], [500, 221, 310], [510, 215, 316], [520, 211, 322],
          [530, 208, 328]]
pieza("OS_Hocico", 437, 528, m_cabeza, HOCICO, ancho=0.95, margen=2.0, NS=30, NT=32, cuadrado=0.3)
# Mandíbula de abajo: [px, labio de abajo, borde de abajo]
MANDIBULA = [[463, 337, 350], [470, 332, 358], [480, 328, 361], [490, 323, 359], [500, 320, 356],
             [510, 322, 352], [520, 326, 348], [530, 330, 346]]
pieza("OS_Mandibula", 464, 530, m_cabeza, MANDIBULA, ancho=0.85, margen=1.0, NS=18, NT=24, cuadrado=0.3)
# Boca por dentro (encías y lengua) entre las dos mandíbulas
BOCA = [[446, 294, 318], [460, 298, 334], [475, 301, 331], [490, 305, 324], [505, 312, 322], [516, 318, 325]]
pieza("OS_Boca", 447, 516, m_boca, BOCA, ancho=0.7, margen=0.0, NS=12, NT=16, cuadrado=0.2)

def diente(nombre, base, punta, r):
    medio = sumar(por(base, 0.5), por(punta, 0.5))
    tubo(nombre, [base, medio, punta], [r, r * 0.6, r * 0.08], m_diente, n=8)

def hw_cen(px, ancho=1.0):
    return interp(CENITAL, fila_de(px), 1) * ancho / K_CEN * ESC

for lado in [-1, 1]:
    s = lado
    # colmillo grande de arriba (columna 457, de la fila 299 a la 323) y el pequeño de delante
    xa = s * hw_cen(457) * 0.75
    diente("OS_Colmillo_Arr_" + str(s), p(457, 296, xa), p(459, 325, xa * 0.95), 0.016)
    diente("OS_Diente_Arr_" + str(s), p(446, 291, s * hw_cen(446) * 0.6), p(447, 305, s * hw_cen(446) * 0.55), 0.008)
    # colmillo de abajo (columna 466, de la fila 340 a la 326) y otro detrás
    xb = s * hw_cen(467) * 0.7
    diente("OS_Colmillo_Ab_" + str(s), p(468, 342, xb), p(465, 325, xb * 0.95), 0.014)
    diente("OS_Diente_Ab_" + str(s), p(482, 334, xb * 1.05), p(481, 324, xb), 0.008)

# ==========================================
# 4. OREJAS redondas: perfil de la columna 533 a la 562, punta en la fila 205; cenital a ±67 px
# ==========================================
def oreja(nombre, lado, mat, n=16, anillos=9):
    base = p(548, 236, lado * 0.17)
    punta = p(549, 206, lado * 0.215)
    t = unit(restar(punta, base))
    a = unit(cruz(t, [1.0, 0.0, 0.0]))
    b = cruz(t, a)
    verts = []
    caras = []
    for i in range(anillos):
        f = i / (anillos - 1.0)
        c = sumar(base, por(restar(punta, base), f))
        ry = 0.050 * math.pow(1.0 - 0.94 * f, 0.4)
        rl = 0.034 * math.pow(1.0 - 0.94 * f, 0.4)
        hondo = 0.7 * math.sin(math.pi * min(1.0, f * 1.1)) if f > 0.3 else 0.0
        for k in range(n):
            ang = 2 * math.pi * k / n
            cy = math.cos(ang)
            if cy < 0:
                cy = cy * (1.0 - hondo * (-cy))
            verts.append(sumar(c, sumar(por(a, cy * ry), por(b, math.sin(ang) * rl))))
    for i in range(anillos - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    c0 = len(verts)
    verts.append(base)
    for k in range(n):
        caras.append((c0, (k + 1) % n, k))
    return malla(nombre, verts, caras, mat)

for lado in [-1, 1]:
    oreja("OS_Oreja_" + str(lado), lado, m_cabeza)

# ==========================================
# 5. PATAS: gruesas, con la pata de delante abierta hacia fuera como en la foto de frente
# ==========================================
def garras(prefijo, px_punta, ancho_pata, xc, n=5):
    for i in range(n):
        xo = xc + (i - (n - 1) / 2.0) * ancho_pata * 2.0 / n
        y0 = y_de(px_punta + 22)
        largo = 0.085 if i in (1, 2, 3) else 0.07
        pts = [[xo, y0, 0.07], [xo, y0 - largo * 0.6, 0.05], [xo, y0 - largo, 0.006]]
        tubo(prefijo + "_" + str(i), pts, [0.014, 0.010, 0.002], m_garra, n=8)

for lado in [-1, 1]:
    s = lado
    # Delantera (perfil, medido en la silueta): fila 420 de 653 a 754, fila 500 de 641 a 723,
    # la mano de 596 a 723; de frente va de ±0,25 a ±0,33 m
    delantera = [p(706, 320, s * 0.2), p(705, 370, s * 0.25), p(703, 420, s * 0.28), p(699, 460, s * 0.31), p(686, 500, s * 0.33),
                 p(680, 520, s * 0.335)]
    tubo("OS_Pata_Del_" + str(s), delantera, [0.14, 0.16, 0.15, 0.138, 0.125, 0.12], m_pata, n=16)
    esfera("OS_Mano_" + str(s), p(662, 531, s * 0.335), 1.0, m_pata, escala=(0.15, 0.19, 0.05), segmentos=16, anillos=10)
    garras("OS_Garra_Del_" + str(s), 598, 0.13, s * 0.335)
    # Trasera: fila 440 de 869 a 986, fila 500 de 905 a 1005, el pie de 862 a 1005; de espaldas,
    # a ±0,23 m
    trasera = [p(936, 290, s * 0.17), p(935, 340, s * 0.21), p(930, 420, s * 0.225), p(936, 460, s * 0.23), p(952, 500, s * 0.235),
               p(950, 520, s * 0.235)]
    tubo("OS_Pata_Tras_" + str(s), trasera, [0.16, 0.2, 0.18, 0.16, 0.148, 0.14], m_pata, n=16)
    esfera("OS_Pie_" + str(s), p(936, 531, s * 0.235), 1.0, m_pata, escala=(0.14, 0.225, 0.05), segmentos=16, anillos=10)
    garras("OS_Garra_Tras_" + str(s), 866, 0.12, s * 0.235)

# Rabo: el mechón corto de la grupa (columnas 1008-1026, filas 280-345)
tubo("OS_Rabo", [p(1004, 292), p(1016, 308), p(1021, 334)], [0.045, 0.04, 0.012], m_piel, n=10)

# ==========================================
# 6. PINCHOS DE HUESO: fila del espinazo (perfil) y dos filas en los hombros (cenital y frente)
# ==========================================
def pincho(nombre, base, punta, r):
    d = restar(punta, base)
    medio = sumar(base, sumar(por(d, 0.5), [0.0, -0.08 * abs(d[2]), 0.0]))
    hundida = sumar(base, por(unit(d), -r * 1.2))
    tubo(nombre, [hundida, base, medio, punta], [r * 1.05, r, r * 0.55, r * 0.05], m_hueso, n=10)

# Espinazo: [px base, fila base, px punta, fila punta, radio]
ESPINAZO = [[575, 204, 583, 183, 0.012], [600, 200, 612, 173, 0.017], [628, 195, 650, 150, 0.026],
            [668, 190, 706, 133, 0.034], [718, 192, 745, 157, 0.024], [752, 197, 772, 179, 0.016]]
for i, e in enumerate(ESPINAZO):
    pincho("OS_Pincho_Lomo_" + str(i), p(e[0], e[1] + 4), p(e[2], e[3]), e[4])

# Hombros, a cada lado: [px base, fila base, x base, px punta, fila punta, x punta, radio]
HOMBROS = [[600, 214, 0.17, 612, 196, 0.22, 0.012], [640, 218, 0.22, 652, 192, 0.30, 0.018],
           [686, 214, 0.25, 712, 178, 0.33, 0.024], [722, 220, 0.25, 742, 200, 0.31, 0.016],
           [760, 230, 0.24, 777, 218, 0.28, 0.012], [660, 240, 0.30, 666, 226, 0.35, 0.010],
           [700, 250, 0.33, 704, 238, 0.37, 0.009], [690, 200, 0.10, 700, 182, 0.12, 0.011]]
def borde_x(px, fila, cuadrado=0.08):
    # x de la superficie del tronco a esa altura (la base del pincho se apoya en la piel)
    q = seccion(y_de(px))
    z = z_de(fila)
    if z >= q[0]:
        sn = math.pow(min(1.0, (z - q[0]) / q[1]), 1.0 / (0.8 - cuadrado * 0.6))
    else:
        sn = 0.0 - math.pow(min(1.0, (q[0] - z) / q[2]), 1.0 / (0.85 - cuadrado * 0.6))
    c = math.sqrt(max(0.0, 1.0 - sn * sn))
    if c < 0.02:
        return 0.0
    return c * q[3] * (1.0 - 0.10 * sn) * math.pow(c, -cuadrado)

for lado in [-1, 1]:
    for i, h in enumerate(HOMBROS):
        xb = borde_x(h[0], h[1]) * 0.96
        xt = xb + (h[5] - h[2])
        pincho("OS_Pincho_Hombro_" + str(lado) + "_" + str(i), p(h[0], h[1], lado * xb), p(h[3], h[4], lado * xt), h[6])

# Suelo
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.15, depth=0.02, location=(0, 0, -0.01))
suelo = bpy.context.active_object
suelo.name = "OS_Suelo"
asignar_mat(suelo, material("OS_Suelo", (0.78, 0.76, 0.70, 1.0), 0.9))
