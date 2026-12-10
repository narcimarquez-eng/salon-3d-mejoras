import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# LOBO GRIS (Canis lupus) hecho con Python y la piel sacada de la hoja de 5 vistas
# ==============================================================================
# Hoja del usuario (2576 x 644 px): frente, perfil mirando a la izquierda, el mismo perfil en
# espejo, espalda y cenital (cabeza arriba). Las medidas salen de la silueta de cada foto:
# 0,0024 m por píxel (orejas a 0,96 m, cruz a 0,84 m: un lobo adulto). La cenital está a
# 0,95 veces la escala del perfil. La piel es la propia foto proyectada (mat.color_map_views).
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
# Las medidas van en píxeles de la hoja; cada vista se pasa al atlas con su desplazamiento
# (lo imprime atlas_vistas.py con lobo/fotos/vistas_atlas.json).
HOJA = "lobo_rojizo_atlas"   # el mismo atlas que el lobo gris, recoloreado con recolorear_rojizo.py
ESC = 0.0024
K_CEN = 0.95               # la cenital mide 0,95 px por cada px del perfil
SUELO = 533
Y_HOCICO = -0.70
MARGEN_PX = 6

def y_de(px):
    return Y_HOCICO + (px - 392) * ESC

def z_de(py):
    return (SUELO - py) * ESC

def p(px, py, x=0.0):
    return [x, y_de(px), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

# Perfil (2.ª figura, hocico a la izquierda); vale para los dos costados (la 3.ª es su espejo)
V_PERFIL = vista("x", 0, 380 - 370, 120 - 110, 1010 - 370, 533 - 110, y_de(380), y_de(1010), z_de(120), 0.0, 1.4)
# Frente: la columna 190,5 es el centro; la derecha de la foto es +X
V_FRENTE = vista("y", -1, 90 + 570, 120 - 110, 290 + 570, 533 - 110, (90 - 190.5) * ESC, (290 - 190.5) * ESC, z_de(120), 0.0, 1.15)
# Espalda: centro en 1875,5; la derecha de la foto es -X
V_ESPALDA = vista("y", 1, 1775 - 895, 120 - 110, 1975 - 895, 533 - 110, (1875.5 - 1775) * ESC, (1875.5 - 1975) * ESC, z_de(120), 0.0, 1.15)
# Cenital con la cabeza arriba ("zr": horizontal = X, vertical = Y); el hocico está en la fila 34
V_CENITAL = vista("zr", 1, 2216 - 1116, 34 - 15, 2416 - 1116, 620 - 15, (2316 - 2216) / K_CEN * ESC, (2316 - 2416) / K_CEN * ESC,
                  Y_HOCICO, Y_HOCICO + (620 - 34) / K_CEN * ESC, 1.0)

def material_foto(nombre, vistas, rugosidad=0.85):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_piel = material_foto("LG_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_pata = material_foto("LG_Patas", [V_PERFIL, V_FRENTE, V_ESPALDA])

# ==========================================
# 2. CUERPO: del hocico a la grupa en una pieza
# ==========================================
# Perfil: [px, arriba, abajo] (sin orejas; entre las patas, la línea del pecho y la barriga)
PERFIL = [
    [392, 228, 231], [400, 222, 242], [408, 218, 249], [416, 213, 252], [424, 208, 270],
    [432, 202, 276], [440, 204, 236], [448, 186, 248], [456, 170, 257], [464, 160, 264],
    [472, 158, 264], [480, 158, 266], [488, 159, 275], [496, 160, 285], [504, 162, 292],
    [512, 163, 303], [520, 163, 306], [528, 162, 312], [536, 160, 319], [544, 156, 327],
    [552, 153, 333], [560, 153, 341], [568, 157, 348], [576, 158, 356], [584, 158, 361],
    [592, 160, 367], [600, 166, 380], [616, 169, 392], [632, 177, 398], [648, 184, 400],
    [656, 186, 397], [664, 189, 382], [680, 189, 377], [700, 191, 375], [720, 195, 375],
    [740, 198, 368], [760, 196, 365], [780, 198, 358], [800, 198, 356], [820, 199, 355],
    [840, 200, 352], [860, 204, 348], [880, 211, 340], [900, 216, 325], [915, 222, 305],
    [925, 234, 284],
]
# Cenital: [fila, medio ancho en px] (hocico en la fila 34; orejas recortadas)
CENITAL = [
    [34, 2], [44, 12], [54, 11], [64, 15], [74, 22], [84, 28], [94, 35], [104, 42], [114, 47],
    [124, 51], [134, 54], [144, 56], [154, 58], [174, 60], [194, 63], [214, 64], [234, 66],
    [254, 70], [264, 70], [284, 69], [304, 66], [344, 66], [364, 62], [384, 57], [404, 54],
    [424, 60], [444, 64], [474, 66], [494, 66], [514, 64], [524, 60], [532, 50], [540, 34],
]

def seccion(y, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX):
    px = (y - Y_HOCICO) / ESC + 392
    # El pelo del borde de las fotos es ralo y claro: el cuerpo queda unos px por dentro de la
    # silueta para que la costura entre perfil y cenital caiga en pelo tupido
    top = z_de(interp(tabla, px, 1) + margen)
    bot = z_de(interp(tabla, px, 2) - margen * 0.5)
    fila = 34 + (px - 392) * K_CEN
    hw = (interp(CENITAL, fila, 1) * ancho - margen) / K_CEN * ESC
    if hw < 0.006:
        hw = 0.006
    zc = bot + (top - bot) * 0.5
    return [zc, top - zc, zc - bot, hw]

def pieza(nombre, px0, px1, mat, tabla=PERFIL, ancho=1.0, margen=MARGEN_PX, NS=64, NT=24, cuadrado=0.15):
    # Tubo cerrado cuyo contorno sale del perfil (arriba/abajo) y de la cenital (ancho).
    # cuadrado: 0.15 = sección redondeada; 0.4 = más de caja (cráneo, hocico)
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

# Cráneo, cuello, tronco y grupa (el hocico y la mandíbula van aparte: la boca está abierta)
pieza("LG_Cuerpo", 440, 925, m_piel, NS=62)

# ==========================================
# 2b. CABEZA: hocico, mandíbula y boca abierta (medidos en el perfil ampliado)
# ==========================================
# Hocico y mandíbula: la foto de frente solo para la punta (en la caña del hocico, que sube en
# cuesta, salía estirada y con costura); el resto, perfil y cenital como el cuerpo
m_cabeza = material_foto("LG_Cabeza", [V_PERFIL, V_CENITAL, vista("y", -1, V_FRENTE[2], V_FRENTE[3], V_FRENTE[4], V_FRENTE[5],
                                       V_FRENTE[6], V_FRENTE[7], V_FRENTE[8], V_FRENTE[9], 0.55)])
# Hocico (mandíbula de arriba): [px, arriba, labio de arriba]
HOCICO = [[392, 224, 236], [400, 218, 240], [410, 214, 242], [420, 211, 242], [430, 206, 241],
          [440, 196, 240], [450, 186, 239], [460, 172, 238], [470, 164, 240]]
pieza("LG_Hocico", 393, 462, m_cabeza, HOCICO, ancho=0.9, margen=2.0, NS=24, NT=32, cuadrado=0.25)
# Mandíbula de abajo: [px, labio de abajo, borde de abajo]
MANDIBULA = [[417, 262, 268], [425, 261, 274], [435, 259, 276], [445, 256, 274], [455, 251, 270],
             [465, 245, 266], [478, 240, 262]]
pieza("LG_Mandibula", 418, 478, m_cabeza, MANDIBULA, ancho=0.72, margen=1.0, NS=14, NT=24, cuadrado=0.3)
# Boca por dentro (encías y lengua oscuras) entre las dos mandíbulas
m_boca = material("LG_Boca", (0.11, 0.025, 0.03, 1.0), 0.55)
BOCA = [[422, 240, 262], [440, 238, 259], [455, 237, 252], [466, 238, 244]]
pieza("LG_Boca", 423, 466, m_boca, BOCA, ancho=0.5, margen=0.0, NS=8, NT=14, cuadrado=0.2)
# Colmillos (arriba y abajo, a cada lado)
m_diente = material("LG_Diente", (0.86, 0.82, 0.72, 1.0), 0.35)
for lado in [-1, 1]:
    xc = lado * 0.016
    cono("LG_Colmillo_Arr_" + str(lado), (xc, y_de(424), z_de(248)), 0.0055, 0.0005, 0.03, m_diente, vertices=6, rot=(math.pi, 0, 0))
    cono("LG_Colmillo_Ab_" + str(lado), (xc * 0.85, y_de(421), z_de(257)), 0.005, 0.0005, 0.024, m_diente, vertices=6)

# ==========================================
# 3. OREJAS, medidas en la foto (se usa la oreja cercana del perfil, que es la que se proyecta):
#    perfil: punta en (531, 134); en la fila 172 va de la columna 497 a la 541.
#    frente: puntas en las columnas 120 y 263 (fila 136); en la fila 165 cada oreja mide unos
#    35 px de ancho con el centro a ±50 px del eje. Forma de cono aplastado y con el frente
#    hundido como un cuenco; la base queda metida en la cabeza. (Antes se aplastaban con
#    obj.scale, que escala desde el origen del mundo y las llevaba 17 cm hacia el cuello.)
# ==========================================
def oreja(nombre, lado, mat, n=16, anillos=9):
    base = p(520, 184, lado * 0.088)
    punta = p(531, 134, lado * 0.150)
    t = unit(restar(punta, base))
    a = unit(cruz(t, [1.0, 0.0, 0.0]))   # casi +Y: hacia la nuca
    b = cruz(t, a)                       # de lado
    verts = []
    caras = []
    for i in range(anillos):
        f = i / (anillos - 1.0)
        c = sumar(base, por(restar(punta, base), f))
        ry = 0.058 * (1.0 - 0.97 * f) ** 0.55
        rl = 0.056 * (1.0 - 0.97 * f) ** 0.5
        hondo = 0.8 * math.sin(math.pi * min(1.0, f * 1.15)) if f > 0.25 else 0.0
        for k in range(n):
            ang = 2 * math.pi * k / n
            cy = math.cos(ang)
            if cy < 0:
                cy = cy * (1.0 - hondo * (-cy))   # el frente se mete hacia dentro: cuenco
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
    oreja("LG_Oreja_" + str(lado), lado, m_piel)

# ==========================================
# 4. COLA (línea central medida en el perfil; cuelga de la grupa)
# ==========================================
cola = [p(906, 250), p(918, 268), p(932, 292), p(947, 328), p(962, 364), p(977, 395), p(989, 420), p(999, 438)]
radios = [0.042, 0.058, 0.075, 0.082, 0.076, 0.062, 0.042, 0.01]
tubo("LG_Cola", cola, radios, m_piel, n=14, aplastar=0.8)

# ==========================================
# 5. PATAS (frente y espalda: a ±0,11 m del centro)
# ==========================================
def zarpa(nombre, centro):
    esfera(nombre, centro, 1.0, m_pata, escala=(0.046, 0.062, 0.03), segmentos=14, anillos=8)

for lado in [-1, 1]:
    s = lado
    delantera = [p(626, 350, s * 0.075), p(627, 410, s * 0.103), p(625, 455, s * 0.11), p(621, 490, s * 0.112),
                 p(615, 512, s * 0.113), p(610, 522, s * 0.113)]
    tubo("LG_Pata_Del_" + str(lado), delantera, [0.07, 0.05, 0.042, 0.037, 0.035, 0.033], m_pata, n=12)
    zarpa("LG_Zarpa_Del_" + str(lado), p(600, 524, s * 0.113))
    trasera = [p(860, 320, s * 0.07), p(878, 378, s * 0.092), p(893, 418, s * 0.105), p(907, 445, s * 0.11),
               p(911, 470, s * 0.11), p(905, 496, s * 0.11), p(896, 514, s * 0.11)]
    tubo("LG_Pata_Tras_" + str(lado), trasera, [0.1, 0.085, 0.06, 0.045, 0.04, 0.036, 0.034], m_pata, n=12,
         aplastar=[0.7, 0.7, 0.8, 0.9, 1.0, 1.0, 1.0])
    zarpa("LG_Zarpa_Tras_" + str(lado), p(886, 524, s * 0.11))

# Suelo pequeño para que la vista general encuadre bien
bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.85, depth=0.02, location=(0, 0.0, -0.01))
suelo = bpy.context.active_object
suelo.name = "LG_Suelo"
asignar_mat(suelo, material("LG_SueloMat", (0.32, 0.31, 0.29, 1.0), 0.9))
