import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# ORCO DEL HACHA: orco guerrero con armadura de cuero y placas, pieles, hacha y escudo
# redondo, hecho con Python y la piel sacada de la hoja de 5 vistas del usuario
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil mirando a la izquierda (con el escudo delante),
# perfil mirando a la derecha (con el hacha delante), espalda y una vista desde arriba que no
# se usa. Escala 0,0035 m por píxel (2,0 m de alto). Piel: atlas de 1546 x 608 px con el
# frente, el perfil derecho, la espalda y el perfil izquierdo (solo para la cara del escudo).
# Las vistas no coinciden del todo (en los perfiles el brazo del hacha va doblado y el hacha
# en horizontal): la postura sale del frente y la espalda, y el perfil pesa menos en el tronco.
# "OR_Hacha" y "OR_Escudo" van rígidos con su mano al animar como humanoide.
# Ejes: X = ancho (el lado derecho del personaje en -X), Y = fondo (mira a -Y), Z = altura.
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
# 1. ESCALA, ATLAS Y VISTAS
# ==========================================
# Desplazamientos de la hoja al atlas (atlas_vistas.py con orco_hacha/fotos/vistas_atlas.json):
# frente -18/-30, perfil derecho -698/-30, espalda -804/-30, perfil izquierdo +631/-30.
HOJA = "orco_hacha_atlas"
E = 0.0035
SUELO = 620
CX = 260         # eje del cuerpo en el frente
CB = 1806        # eje del cuerpo en la espalda
CY = 1272        # centro del cuerpo en el perfil derecho

def x_de(px):
    return (px - CX) * E

def y_de(px):
    # el perfil mira a la derecha de la foto y el personaje a -Y: se voltea
    return -(px - CY) * E

def z_de(py):
    return (SUELO - py) * E

def q(fx, sx, py):
    return [x_de(fx), y_de(sx), z_de(py)]

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

def con_peso(v, peso):
    return [v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], peso]

def con_lado(v, lado):
    return [v[0], lado, v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], v[10]]

V_FRENTE = vista("y", -1, 28 - 18, 40 - 30, 472 - 18, SUELO - 30, x_de(28), x_de(472), z_de(40), 0.0, 1.3)
V_ESPALDA = vista("y", 1, 1586 - 804, 40 - 30, 2030 - 804, SUELO - 30, (CB - 1586) * E, (CB - 2030) * E, z_de(40), 0.0, 1.3)
V_PERFIL = vista("x", 0, 1172 - 698, 40 - 30, 1460 - 698, SUELO - 30, y_de(1172), y_de(1460), z_de(40), 0.0, 1.0)

def material_foto(nombre, vistas, rugosidad=0.8):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_cuerpo = material_foto("OR_Cuerpo", [V_FRENTE, V_PERFIL, V_ESPALDA])
# En el perfil el brazo y el hacha tapan el costado: ahí pesa menos
m_tronco = material_foto("OR_Tronco", [V_FRENTE, con_peso(V_PERFIL, 0.5), V_ESPALDA])
m_metal = material("OR_Metal", (0.30, 0.30, 0.31, 1.0), 0.45, 0.6)

# ==========================================
# 2. CABEZA, OREJAS Y CUELLO: [fila, medio ancho (frente), medio fondo (perfil), centro en el perfil]
# ==========================================
# Medido fila a fila en la silueta (sin orejas): la cara tiene de 21 a 31 px de medio ancho
CABEZA = [[47, 8, 12, 1296], [54, 17, 22, 1297], [62, 24, 31, 1296], [72, 27, 36, 1296],
          [84, 29, 38, 1297], [96, 30, 37, 1299], [108, 31, 36, 1302], [120, 31, 32, 1306],
          [132, 28, 27, 1310], [143, 19, 17, 1310]]
pts = []
rad = []
apl = []
for t in CABEZA:
    pts.append(q(257, t[3], t[0]))
    rad.append(t[2] * E)
    apl.append(t[1] / t[2])
tubo("OR_Cabeza", pts, rad, m_cuerpo, n=20, aplastar=apl)
# Orejas: del borde de la cara (columna 231 / 285, fila 96) a la punta (219 / 297, fila 79)
for lado in [-1, 1]:
    tubo("OR_Oreja_" + str(lado), [q(257 + lado * 26, 1270, 97), q(257 + lado * 33, 1267, 88), q(257 + lado * 40, 1263, 78)],
         [0.028, 0.018, 0.003], m_cuerpo, n=8, aplastar=0.45)

# ==========================================
# 3. TRONCO Y FALDA
# ==========================================
TRONCO = [[112, 30, 28, 1282], [130, 58, 46, 1278], [150, 80, 58, 1276], [180, 82, 62, 1280],
          [220, 76, 64, 1282], [260, 70, 62, 1278], [300, 77, 62, 1272], [330, 92, 66, 1272],
          [370, 98, 68, 1272], [410, 98, 66, 1272], [432, 90, 58, 1272]]
pts = []
rad = []
apl = []
for t in TRONCO:
    pts.append(q(CX, t[3], t[0]))
    rad.append(t[2] * E)
    apl.append(t[1] / t[2])
tubo("OR_Tronco", pts, rad, m_tronco, n=26, aplastar=apl)

# Hombreras: placas sobre los hombros (frente: 135-215 y 300-390, filas 105-178)
for lado in [-1, 1]:
    esfera("OR_Hombrera_" + str(lado), [lado * 0.30, y_de(1262), z_de(150)], 1.0, m_cuerpo, escala=(0.15, 0.19, 0.12), segmentos=18, anillos=10)
# Pincho de la hombrera derecha
tubo("OR_Pincho_Hombro", [q(165, 1262, 132), q(158, 1262, 118), q(150, 1262, 104)], [0.03, 0.018, 0.003], m_metal, n=8)

# ==========================================
# 4. BRAZOS, PUÑOS, PIERNAS Y BOTAS
# ==========================================
# Brazos medidos en el frente a 4x: el derecho baja en diagonal hacia fuera hasta el puño
# del hacha (118, 365); el izquierdo baja recto hasta el asa del escudo (370, 362).
BRAZO_D = [[160, 170], [155, 215], [145, 262], [132, 300], [121, 336]]
BRAZO_I = [[355, 170], [362, 215], [362, 262], [365, 300], [367, 336]]
for lado in [-1, 1]:
    b = BRAZO_I
    if lado < 0:
        b = BRAZO_D
    brazo = [q(b[0][0], 1258, b[0][1]), q(b[1][0], 1258, b[1][1]), q(b[2][0], 1262, b[2][1]),
             q(b[3][0], 1268, b[3][1]), q(b[4][0], 1272, b[4][1])]
    tubo("OR_Brazo_" + str(lado), brazo, [0.105, 0.095, 0.09, 0.11, 0.085], m_cuerpo, n=16)

def puno(pref, centro, eje, palma, mat, r_mango=0.032):
    # Puño cerrado alrededor de un mango: palma detrás, cuatro dedos que lo rodean por delante
    # y el pulgar cruzado por encima. eje = dirección del mango; palma = hacia dónde queda la palma.
    a = unit(eje)
    u = unit(restar(palma, por(a, palma[0] * a[0] + palma[1] * a[1] + palma[2] * a[2])))
    v = cruz(a, u)
    esfera(pref + "_Palma", sumar(centro, por(u, r_mango + 0.028)), 1.0, mat, escala=(0.05, 0.05, 0.05), segmentos=12, anillos=8)
    rd = 0.021
    R = r_mango + rd * 0.8
    for d in range(4):
        t = (d - 1.5) * 0.043
        pts = []
        for k in range(6):
            ang = math.radians(-20 + k * 48)
            dirr = sumar(por(u, math.cos(ang)), por(v, math.sin(ang)))
            pts.append(sumar(centro, sumar(por(a, t), por(dirr, R))))
        tubo(pref + "_Dedo_" + str(d), pts, [0.024, rd, rd, rd, rd * 0.95, rd * 0.8], mat, n=8)
    pts = []
    for k in range(4):
        ang = math.radians(-60 - k * 40)
        dirr = sumar(por(u, math.cos(ang)), por(v, math.sin(ang)))
        pts.append(sumar(centro, sumar(por(a, -0.075 + k * 0.012), por(dirr, R * 1.05))))
    tubo(pref + "_Pulgar", pts, [0.024, 0.022, 0.02, 0.016], mat, n=8)

# Puño derecho alrededor del mango del hacha (el mango va de (156, 340) a (40, 424))
EJE_HACHA = restar(q(40, 1276, 424), q(156, 1276, 340))
puno("OR_Mano_-1", q(118, 1276, 366), EJE_HACHA, [0.4, 1.0, 0.3], m_cuerpo)
# Puño izquierdo en el asa del escudo, detrás del disco (asa horizontal en el plano del escudo)
puno("OR_Mano_1", q(370, 1274, 362), [math.sin(math.radians(28)), math.cos(math.radians(28)), 0.0], [-1.0, 0.0, 0.3], m_cuerpo)

# Pinchos del brazal derecho (frente: puntas hacia fuera en la columna 85-90)
PINCHOS = [[108, 276, 89, 276], [101, 299, 86, 300], [97, 322, 84, 323]]
for i in range(len(PINCHOS)):
    c = PINCHOS[i]
    tubo("OR_Pincho_Brazal_" + str(i), [q(c[0], 1268, c[1]), q((c[0] + c[2]) / 2, 1268, (c[1] + c[3]) / 2), q(c[2], 1268, c[3])],
         [0.022, 0.013, 0.002], m_metal, n=7)

for lado in [-1, 1]:
    if lado < 0:
        cad, rod, tob = 215, 208, 200
    else:
        cad, rod, tob = 305, 315, 330
    pierna = [q(cad, 1270, 415), q((cad + rod) / 2, 1270, 445), q(rod, 1268, 475), q(rod, 1266, 500),
              q((rod + tob) / 2, 1264, 530), q(tob, 1262, 565), q(tob, 1262, 590)]
    tubo("OR_Pierna_" + str(lado), pierna, [0.14, 0.135, 0.125, 0.17, 0.13, 0.12, 0.13], m_cuerpo, n=18)
    esfera("OR_Pie_" + str(lado), q(tob, 1290, 600), 1.0, m_cuerpo, escala=(0.14, 0.23, 0.075), segmentos=16, anillos=8)

# ==========================================
# 5. HACHA EN LA MANO DERECHA (medida en el frente, ampliado a 4x)
# ==========================================
V_FRENTE_2 = con_lado(V_FRENTE, 0)
m_hacha = material_foto("OR_HachaMat", [V_FRENTE_2], 0.5)
YH = y_de(1276)
def hp(px, py):
    return [x_de(px), YH, z_de(py)]

tubo("OR_Hacha", [hp(160, 337), hp(120, 366), hp(80, 395), hp(40, 424)], [0.032, 0.03, 0.03, 0.034], m_hacha, n=10)
HOJA_HACHA = [[47, 361], [55, 378], [62, 398], [72, 408], [88, 418], [92, 428], [76, 438], [72, 440], [83, 450],
              [97, 437], [100, 447], [97, 465], [88, 483], [75, 492], [62, 496], [48, 497], [46, 480],
              [45, 455], [40, 440], [33, 432], [34, 418], [42, 410], [44, 395], [45, 375]]
contorno = []
for c in HOJA_HACHA:
    contorno.append(hp(c[0], c[1]))
aleta3d("OR_Hacha_Hoja", contorno, 0.022, m_hacha)

# ==========================================
# 6. ESCUDO REDONDO EN EL BRAZO IZQUIERDO
# ==========================================
# De frente se ve como una elipse (columnas 335-432, filas 192-400): está girado unos 28
# grados hacia delante. La cara sale del perfil izquierdo, donde se ve de frente: círculo
# de centro (781, 339) y radio 100 px.
R_ESC = 0.36
T_ESC = math.radians(28)
# centro algo más afuera que en la foto (x + 0,09 m) para que el antebrazo quede detrás
C_ESC = [x_de(383) + 0.09, -0.02, z_de(296)]
N_ESC = [math.cos(T_ESC), -math.sin(T_ESC), 0.0]
U_ESC = [math.sin(T_ESC), math.cos(T_ESC), 0.0]
ky = R_ESC * math.cos(T_ESC) / 100.0
kz = R_ESC / 100.0
V_ESCUDO = vista("x", 0, 675 + 631, 232 - 30, 885 + 631, 446 - 30,
                 C_ESC[1] + (675 - 781) * ky, C_ESC[1] + (885 - 781) * ky,
                 C_ESC[2] + (339 - 232) * kz, C_ESC[2] + (339 - 446) * kz, 1.0)
m_escudo = material_foto("OR_EscudoMat", [V_ESCUDO], 0.6)
# Perfil de revolución [radio, altura sobre el plano] de la cara al dorso: umbo, tablas y aro
PERFIL_ESC = [[0.0, 0.085], [0.04, 0.08], [0.07, 0.06], [0.095, 0.035], [0.11, 0.025], [0.30, 0.022],
              [0.33, 0.03], [0.355, 0.03], [0.365, 0.01], [0.36, -0.015], [0.30, -0.012], [0.0, -0.012]]
def escudo(nombre, mat, n=40):
    verts = []
    caras = []
    m = len(PERFIL_ESC)
    for i in range(m):
        r = PERFIL_ESC[i][0]
        h = PERFIL_ESC[i][1]
        for k in range(n):
            a = 2 * math.pi * k / n
            pnt = sumar(C_ESC, sumar(por(U_ESC, r * math.cos(a)), sumar([0.0, 0.0, r * math.sin(a)], por(N_ESC, h))))
            verts.append(pnt)
    for i in range(m - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    return malla(nombre, verts, caras, mat)

escudo("OR_Escudo", m_escudo)

bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=1.0, depth=0.02, location=(0, 0, -0.01))
suelo = bpy.context.active_object
suelo.name = "OR_Suelo"
asignar_mat(suelo, material("OR_SueloMat", (0.30, 0.30, 0.31, 1.0), 0.9))
