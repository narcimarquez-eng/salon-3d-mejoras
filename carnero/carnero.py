import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# CARNERO DE LAS ESPINAS: carnero monstruoso con cuernos en espiral y pinchos de hueso en el
# lomo, hecho con Python y la piel sacada de la hoja de 5 vistas del usuario
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil mirando a la izquierda, el mismo perfil en espejo,
# espalda y cenital (cabeza arriba). Las medidas salen de la silueta de cada foto (máscara de
# píxeles no blancos): 0,0026 m por píxel (cruz a 1,0 m del suelo, 1,5 m del hocico a la
# grupa). La cenital está a 0,935 veces la escala del perfil. De frente el tronco es 1,18 veces
# más ancho que en la cenital (pelo ahuecado); la cabeza, igual.
# La piel es la propia foto proyectada (mat.color_map_views). Los cuernos son una espiral medida
# en el perfil (centro, radio en cada ángulo) que se abre hacia fuera como en el frente y la
# cenital, con la textura de la propia foto. Boca, colmillos, pezuñas y pinchos van aparte.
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
# atlas_vistas.py con carnero/fotos/vistas_atlas.json): perfil -415/-50, frente +623/-52,
# espalda -1750/+502, cenital -1786/+548.
HOJA = "carnero_espinas_atlas"   # atlas de 1029 x 1180 px con solo las 4 vistas (225 KB)
ESC = 0.0026
K_CEN = 0.935              # la cenital mide 0,935 px por cada px del perfil
SUELO = 592
PX_HOCICO = 430            # punta de la nariz en el perfil
FILA_HOCICO = 30           # punta de la nariz en la cenital
Y_HOCICO = -0.80
MARGEN_PX = 5
FX = ESC / K_CEN           # frente y espalda: metros por píxel en horizontal (cabeza igual que en la cenital)
KX_CEN = 1.18              # la cenital se proyecta 1,18 veces más ancha, como el tronco

def y_de(px):
    return Y_HOCICO + (px - PX_HOCICO) * ESC

def z_de(py):
    return (SUELO - py) * ESC

def p(px, py, x=0.0):
    return [x, y_de(px), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

V_PERFIL = vista("x", 0, 425 - 415, 60 - 50, 1046 - 415, SUELO - 50, y_de(425), y_de(1046), z_de(60), 0.0, 1.4)
# Frente: centro en la columna 213,5; la derecha de la foto es +X
V_FRENTE = vista("y", -1, 28 + 623, 62 - 52, 396 + 623, SUELO - 52, (28 - 213.5) * FX, (396 - 213.5) * FX, z_de(62), 0.0, 1.1)
# Espalda: centro en 1938; la derecha de la foto es -X
V_ESPALDA = vista("y", 1, 1760 - 1750, 68 + 502, 2116 - 1750, SUELO + 502, (1938 - 1760) * FX, (1938 - 2116) * FX, z_de(68), 0.0, 0.8)
# Cenital con la cabeza arriba ("zr"); la nariz está en la fila 30, el eje en la columna 2343,5
V_CENITAL = vista("zr", 1, 2172 - 1786, FILA_HOCICO + 548, 2516 - 1786, 622 + 548,
                  (2343.5 - 2172) / K_CEN * ESC * KX_CEN, (2343.5 - 2516) / K_CEN * ESC * KX_CEN,
                  Y_HOCICO, Y_HOCICO + (622 - FILA_HOCICO) / K_CEN * ESC, 1.0)

def material_foto(nombre, vistas, rugosidad=0.9):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_piel = material_foto("CA_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_pata = material_foto("CA_Patas", [V_PERFIL, V_FRENTE, V_ESPALDA])
m_cabeza = material_foto("CA_Cabeza", [V_PERFIL, V_CENITAL, vista("y", -1, V_FRENTE[2], V_FRENTE[3], V_FRENTE[4], V_FRENTE[5],
                                       V_FRENTE[6], V_FRENTE[7], V_FRENTE[8], V_FRENTE[9], 0.7)])
m_hueso = material("CA_Hueso", (0.56, 0.48, 0.35, 1.0), 0.55)
m_cuerno_liso = material("CA_Cuerno", (0.50, 0.43, 0.32, 1.0), 0.55)
m_diente = material("CA_Diente", (0.82, 0.76, 0.62, 1.0), 0.4)
m_boca = material("CA_Boca", (0.10, 0.025, 0.03, 1.0), 0.85)
m_pezuna = material("CA_Pezuna", (0.10, 0.09, 0.08, 1.0), 0.5)

# ==========================================
# 2. TRONCO: de la cabeza a la grupa en una pieza
# ==========================================
# Perfil: [px, arriba, abajo] sin cuernos ni pinchos; entre las patas, la línea de la barriga
PERFIL = [
    [505, 153, 279], [520, 148, 281], [540, 149, 292], [560, 152, 325], [580, 165, 347],
    [600, 184, 368], [620, 199, 392], [640, 207, 405], [680, 206, 414], [720, 206, 418],
    [780, 210, 419], [840, 218, 419], [880, 216, 414], [920, 218, 411], [950, 226, 406],
    [980, 240, 399], [995, 250, 392], [1003, 262, 386], [1008, 278, 376], [1011, 298, 362], [1012, 318, 350],
]
# Cenital: [fila, medio ancho en px] del cuerpo, sin los cuernos
CENITAL = [
    [30, 4], [45, 16], [60, 25], [75, 30], [90, 40], [105, 50], [120, 55], [150, 56], [180, 60],
    [210, 62], [225, 64], [240, 78], [255, 85], [270, 92], [300, 94], [330, 88], [360, 90],
    [390, 93], [420, 90], [450, 87], [480, 94], [510, 92], [540, 85], [560, 78], [575, 70],
    [588, 45], [596, 20], [600, 10],
]

def fila_de(px):
    return FILA_HOCICO + (px - PX_HOCICO) * K_CEN

def kx(px):
    if px <= 600:
        return 1.0
    if px <= 680:
        return 1.0 + 0.18 * (px - 600) / 80.0
    if px <= 980:
        return 1.18
    return 1.18 - 0.12 * min(1.0, (px - 980) / 38.0)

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

pieza("CA_Cuerpo", 505, 1012, m_piel, NS=64, NT=26, cuadrado=0.1)

# ==========================================
# 3. CABEZA: hocico, mandíbula y boca abierta (perfil ampliado a 5x)
# ==========================================
HOCICO = [[431, 226, 240], [435, 220, 243], [440, 213, 246], [450, 204, 248], [460, 196, 250],
          [470, 188, 252], [480, 175, 254], [490, 162, 256], [500, 155, 259], [510, 150, 264],
          [520, 148, 270], [530, 148, 276]]
pieza("CA_Hocico", 431, 528, m_cabeza, HOCICO, ancho=0.95, margen=2.0, NS=30, NT=32, cuadrado=0.25)
MANDIBULA = [[448, 263, 272], [455, 263, 276], [465, 262, 279], [475, 260, 281], [485, 258, 281],
             [495, 257, 280], [505, 258, 279], [515, 262, 280]]
pieza("CA_Mandibula", 449, 515, m_cabeza, MANDIBULA, ancho=0.8, margen=1.0, NS=16, NT=24, cuadrado=0.3)
BOCA = [[443, 246, 262], [455, 249, 263], [465, 251, 262], [475, 252, 260], [486, 254, 258]]
pieza("CA_Boca", 444, 486, m_boca, BOCA, ancho=0.65, margen=0.0, NS=10, NT=16, cuadrado=0.2)

def hw_cen(px, ancho=1.0):
    return interp(CENITAL, fila_de(px), 1) * ancho / K_CEN * ESC

def diente(nombre, base, punta, r):
    medio = sumar(por(base, 0.5), por(punta, 0.5))
    tubo(nombre, [base, medio, punta], [r, r * 0.6, r * 0.08], m_diente, n=8)

for lado in [-1, 1]:
    s = lado
    diente("CA_Colmillo_Arr_" + str(s), p(446, 245, s * hw_cen(446) * 0.7), p(447, 263, s * hw_cen(446) * 0.68), 0.008)
    diente("CA_Diente_Arr_" + str(s), p(456, 248, s * hw_cen(456) * 0.72), p(457, 259, s * hw_cen(456) * 0.7), 0.006)
    diente("CA_Colmillo_Ab_" + str(s), p(452, 266, s * hw_cen(452) * 0.6), p(451, 253, s * hw_cen(452) * 0.58), 0.007)

# ==========================================
# 4. CUERNOS EN ESPIRAL
# ==========================================
# En el perfil (ampliado a 4x) la espiral gira alrededor del hueco de la oreja, (582, 172): sale
# de lo alto de la cabeza (515, 140), sube hasta la fila 95-140, baja por detrás (columnas
# 600-650), pasa por debajo (filas 205-240) y la punta vuelve hacia delante y arriba en
# (530, 172). De frente se abre de ±0,06 m a ±0,36 m.
# [ángulo en grados (0 = atrás, 90 = abajo en la foto), radio en px]
ESPIRAL = [[-160, 76], [-135, 70], [-110, 62], [-90, 56], [-45, 50], [0, 45], [45, 46], [90, 50],
           [135, 52], [170, 52], [186, 50]]
# grosor (radio en px) a lo largo del cuerno, de la base (0) a la punta (1)
GROSOR = [[0.0, 25], [0.45, 24], [0.7, 17], [0.88, 10], [1.0, 2]]
# Solo el perfil: la espiral está medida ahí, así que toda la superficie cae sobre el cuerno de la foto
m_cuerno = material_foto("CA_Cuerno_Foto", [V_PERFIL], 0.6)

def cuerno(nombre, lado, mat, N=70, n=14):
    verts = []
    caras = []
    a0 = ESPIRAL[0][0]
    a1 = ESPIRAL[len(ESPIRAL) - 1][0]
    centros = []
    for i in range(N + 1):
        u = i / float(N)
        ang = a0 + (a1 - a0) * u
        R = interp(ESPIRAL, ang, 1)
        px = 582 + R * math.cos(math.radians(ang))
        py = 172 + R * math.sin(math.radians(ang))
        x = lado * (0.06 + 0.30 * (1.0 - (1.0 - u) * (1.0 - u)))
        centros.append(p(px, py, x))
    for i in range(N + 1):
        u = i / float(N)
        c = centros[i]
        if i == 0:
            t = restar(centros[1], centros[0])
        elif i == N:
            t = restar(centros[N], centros[N - 1])
        else:
            t = restar(centros[i + 1], centros[i - 1])
        t = unit(t)
        a = unit(cruz(t, [1.0, 0.0, 0.0]))
        b = unit(cruz(t, a))
        r = interp(GROSOR, u, 1) * ESC * (1.0 + 0.07 * math.sin(u * 2 * math.pi * 24))
        for k in range(n):
            ang = 2 * math.pi * k / n
            verts.append(sumar(c, sumar(por(a, math.cos(ang) * r), por(b, math.sin(ang) * r * 0.85))))
    for i in range(N):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    ip = len(verts)
    verts.append(centros[N])
    for k in range(n):
        caras.append((ip, N * n + k, N * n + (k + 1) % n))
    return malla(nombre, verts, caras, mat)

for lado in [-1, 1]:
    cuerno("CA_Cuerno_" + str(lado), lado, m_cuerno)

# Orejas: dentro del aro del cuerno, apuntando atrás y abajo (perfil 555-605, filas 145-180)
def oreja(nombre, lado, mat, n=12, anillos=7):
    base = p(565, 168, lado * 0.07)
    punta = p(598, 172, lado * 0.15)
    t = unit(restar(punta, base))
    a = unit(cruz(t, [0.0, 0.0, 1.0]))
    b = cruz(t, a)
    verts = []
    caras = []
    for i in range(anillos):
        f = i / (anillos - 1.0)
        c = sumar(base, por(restar(punta, base), f))
        r1 = 0.032 * math.pow(1.0 - 0.95 * f, 0.6)
        r2 = 0.014 * math.pow(1.0 - 0.95 * f, 0.6)
        for k in range(n):
            ang = 2 * math.pi * k / n
            verts.append(sumar(c, sumar(por(a, math.cos(ang) * r2), por(b, math.sin(ang) * r1))))
    for i in range(anillos - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    return malla(nombre, verts, caras, mat)

for lado in [-1, 1]:
    oreja("CA_Oreja_" + str(lado), lado, m_cabeza)

# ==========================================
# 5. PATAS (medidas en la máscara del perfil; de frente y de espaldas a ±0,16 m)
# ==========================================
def pezuna(nombre, centro):
    esfera(nombre, centro, 1.0, m_pezuna, escala=(0.045, 0.065, 0.03), segmentos=12, anillos=8)

for lado in [-1, 1]:
    s = lado
    # Delantera: fila 450 de 656 a 721, fila 500 de 659 a 710, pezuña de 627 a 703
    delantera = [p(692, 360, s * 0.15), p(690, 410, s * 0.155), p(688, 450, s * 0.16), p(685, 500, s * 0.16),
                 p(684, 535, s * 0.16), p(678, 558, s * 0.16), p(670, 574, s * 0.16)]
    tubo("CA_Pata_Del_" + str(s), delantera, [0.075, 0.072, 0.068, 0.058, 0.05, 0.05, 0.046], m_pata, n=14)
    pezuna("CA_Pezuna_Del_" + str(s), p(664, 584, s * 0.16))

# Traseras: una adelantada (fila 500 de 937 a 973) y otra atrasada (de 999 a 1035), como en la foto
TRASERA_A = [p(955, 320), p(958, 420), p(966, 465), p(958, 490), p(950, 520), p(942, 540), p(930, 560), p(922, 572)]
TRASERA_B = [p(975, 320), p(992, 420), p(1010, 460), p(1016, 490), p(1017, 520), p(1016, 545), p(1010, 565), p(1002, 578)]
RADIOS_T = [0.105, 0.09, 0.062, 0.052, 0.048, 0.046, 0.046, 0.043]
for lado, pts, fin in [[-1, TRASERA_A, p(916, 584)], [1, TRASERA_B, p(996, 586)]]:
    ptsx = []
    for q in pts:
        ptsx.append([lado * 0.16, q[1], q[2]])
    tubo("CA_Pata_Tras_" + str(lado), ptsx, RADIOS_T, m_pata, n=14)
    pezuna("CA_Pezuna_Tras_" + str(lado), [lado * 0.16, fin[1], fin[2]])

# Rabo: cuelga de la grupa (columnas 1005-1040, filas 255-360)
tubo("CA_Rabo", [p(1004, 264), p(1018, 285), p(1026, 310), p(1026, 334), p(1023, 348)], [0.038, 0.038, 0.032, 0.022, 0.006], m_piel, n=10)

# ==========================================
# 6. PINCHOS DE HUESO por el espinazo (perfil) y dos filas más pequeñas a los lados (cenital)
# ==========================================
def pincho(nombre, base, punta, r):
    d = restar(punta, base)
    medio = sumar(base, sumar(por(d, 0.5), [0.0, -0.08 * abs(d[2]), 0.0]))
    hundida = sumar(base, por(unit(d), -r * 1.2))
    tubo(nombre, [hundida, base, medio, punta], [r * 1.05, r, r * 0.55, r * 0.05], m_hueso, n=8)

def lomo(px):
    return interp(PERFIL, px, 1)

# [px base, px punta, fila punta, radio]
ESPINAZO = [[615, 630, 188, 0.010], [640, 652, 175, 0.013], [668, 680, 165, 0.016], [695, 707, 158, 0.018],
            [725, 738, 160, 0.017], [750, 762, 166, 0.015], [780, 792, 190, 0.011], [808, 818, 200, 0.010],
            [838, 848, 205, 0.010], [865, 875, 204, 0.010], [893, 903, 203, 0.010], [922, 932, 204, 0.010],
            [950, 958, 213, 0.009], [978, 986, 228, 0.008]]
for i, e in enumerate(ESPINAZO):
    pincho("CA_Pincho_Lomo_" + str(i), p(e[0], lomo(e[0]) + 6), p(e[1], e[2]), e[3])
    if 1 <= i <= 8:
        for lado in [-1, 1]:
            pincho("CA_Pincho_Lado_" + str(lado) + "_" + str(i), p(e[0] + 8, lomo(e[0]) + 12, lado * 0.07),
                   p(e[0] + 20, lomo(e[0]) - 4, lado * 0.095), e[3] * 0.6)

# Suelo
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.0, depth=0.02, location=(0, 0, -0.01))
suelo = bpy.context.active_object
suelo.name = "CA_Suelo"
asignar_mat(suelo, material("CA_Suelo", (0.78, 0.76, 0.70, 1.0), 0.9))
