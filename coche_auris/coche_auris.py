import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# TOYOTA AURIS 2007 (E150, hatchback 5 puertas) -- RUTA A: script de salon-3d
# ==============================================================================
# Carroceria construida como un "loft": 15 secciones transversales a lo largo
# del eje X unidas por cuadrilateros, con el material elegido por zonas
# (cristal en ventanillas, parabrisas y luneta; pintura en pilares y techo).
# Ruedas, faros, pilotos y detalles con las primitivas del motor.
#
# Fuentes de las medidas: Parkers (ficha del hatchback 2007-2013), autocade y
# fichas de catalogo japonesas del 150X.
#   largo 4220 mm, ancho 1760 mm, alto 1515 mm, batalla 2600 mm,
#   vias 1535/1530 mm, neumatico 195/65 R15 (635 mm de diametro).
# Aproximado (no hay planos publicos): la curvatura exacta de capo, luneta y
# parachoques, el reparto de voladizos delantero/trasero y el dibujo de faros,
# pilotos y llantas. Con fotos del coche real se afinaria.
#
# Ejes: X = largo (+X = morro), Y = ancho, Z = altura. Medidas en metros.
# Los colores van en lineal, como en Blender (el visor los pasa a sRGB).
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.6, bloom=0.06)
bpy.ops.render.set_lighting(intensity=1.35, angle=42)
bpy.ops.render.set_ssao(intensity=1.1)


def material(nombre, color, rugosidad=0.6, metalico=0.0, alfa=1.0, barniz=0.0, emision=0.0):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metalico
        if alfa < 1.0:
            bsdf.inputs["Alpha"].default_value = alfa
        if barniz > 0:
            bsdf.inputs["Coat Weight"].default_value = barniz
        if emision > 0:
            bsdf.inputs["Emission Color"].default_value = color
            bsdf.inputs["Emission Strength"].default_value = emision
    return mat


def asignar_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return obj


def caja(nombre, centro, tamano, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = tamano
    return asignar_mat(obj, mat)


def cilindro(nombre, centro, radio, alto, mat, vertices=12, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radio, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def malla(nombre, verts, caras, mat):
    mesh = bpy.data.meshes.new(nombre + "_Mesh")
    mesh.from_pydata(verts, [], caras)
    obj = bpy.data.objects.new(nombre, mesh)
    bpy.context.collection.objects.link(obj)
    return asignar_mat(obj, mat)


# ==========================================
# 1. MATERIALES (pocos y compartidos)
# ==========================================
m_pintura = material("Au_Pintura", (0.54, 0.56, 0.59, 1.0), 0.26, 0.55, barniz=0.9)
m_cristal = material("Au_Cristal", (0.055, 0.075, 0.09, 1.0), 0.05, alfa=0.22, barniz=1.0)
m_goma = material("Au_Goma", (0.016, 0.016, 0.018, 1.0), 0.85)
m_llanta = material("Au_Llanta", (0.60, 0.62, 0.64, 1.0), 0.22, 0.95)
m_rejilla = material("Au_Rejilla", (0.013, 0.013, 0.015, 1.0), 0.5, 0.3)
m_faro = material("Au_Faro", (0.78, 0.82, 0.88, 1.0), 0.06, alfa=0.55, barniz=1.0)
m_piloto = material("Au_Piloto", (0.32, 0.012, 0.012, 1.0), 0.18, alfa=0.75, emision=0.35)
m_ambar = material("Au_Ambar", (0.45, 0.10, 0.006, 1.0), 0.18, alfa=0.8, emision=0.3)
m_matricula = material("Au_Matricula", (0.82, 0.82, 0.78, 1.0), 0.45)
m_llanta.texture = "brushed_metal"

# ==========================================
# 2. CARROCERIA: loft de 15 secciones
# ==========================================
# [x, semiancho_bajo, semiancho_max, semiancho_techo, z_bajo, z_cintura, z_techo]
ESTACIONES = [
    [-2.030, 0.560, 0.720, 0.640, 0.440, 0.820, 1.060],
    [-1.985, 0.650, 0.820, 0.680, 0.330, 0.960, 1.235],
    [-1.900, 0.705, 0.860, 0.700, 0.300, 1.010, 1.360],
    [-1.750, 0.745, 0.875, 0.710, 0.288, 1.015, 1.452],
    [-1.500, 0.770, 0.880, 0.718, 0.282, 1.008, 1.496],
    [-1.150, 0.785, 0.880, 0.720, 0.280, 1.000, 1.512],
    [-0.700, 0.795, 0.880, 0.720, 0.280, 0.995, 1.515],
    [-0.230, 0.795, 0.880, 0.720, 0.280, 0.995, 1.515],
    [0.150, 0.795, 0.880, 0.715, 0.280, 0.995, 1.505],
    [0.480, 0.790, 0.880, 0.705, 0.285, 1.000, 1.430],
    [0.860, 0.785, 0.880, 0.690, 0.290, 1.015, 1.215],
    [1.050, 0.785, 0.880, 0.705, 0.292, 1.030, 1.162],
    [1.300, 0.780, 0.880, 0.740, 0.295, 1.045, 1.120],
    [1.750, 0.770, 0.870, 0.760, 0.310, 1.030, 1.085],
    [2.060, 0.730, 0.830, 0.740, 0.380, 0.975, 1.030],
    [2.200, 0.660, 0.770, 0.690, 0.470, 0.900, 0.960],
]

VENT_1 = [-1.500, -0.260]   # ventanilla trasera
VENT_2 = [-0.260, 0.420]    # ventanilla delantera
PARABRISAS = [0.480, 0.860]
LUNETA = [-1.985, -1.750]


def seccion(est):
    hb = est[1]
    hm = est[2]
    ht = est[3]
    zb = est[4]
    zc = est[5]
    zt = est[6]
    zm = (zc + zt) / 2.0
    hh = ht + (hm - ht) * 0.45
    s = []
    s.append([hb, zb])
    s.append([hm, zb + 0.25 * (zc - zb)])
    s.append([hm, zc - 0.10])
    s.append([hm * 0.975, zc + 0.02])
    s.append([hh, zm])
    s.append([ht, zt - 0.06])
    s.append([ht * 0.80, zt])
    s.append([ht * 0.28, zt])
    s.append([-ht * 0.28, zt])
    s.append([-ht * 0.80, zt])
    s.append([-ht, zt - 0.06])
    s.append([-hh, zm])
    s.append([-hm * 0.975, zc + 0.02])
    s.append([-hm, zc - 0.10])
    s.append([-hm, zb + 0.25 * (zc - zb)])
    s.append([-hb, zb])
    return s


def dentro(x, r):
    if x >= r[0]:
        if x <= r[1]:
            return 1
    return 0


def grupo_de(j, xm):
    # Devuelve a que material pertenece el cuadrilatero del anillo j
    if j == 15:
        return 2                      # bajo del coche: goma
    if j == 4 or j == 11:              # costado por encima de la cintura
        if dentro(xm, VENT_1) == 1:
            return 1
        if dentro(xm, VENT_2) == 1:
            return 1
        return 0
    if j == 6 or j == 7 or j == 8:     # techo, parabrisas y luneta
        if dentro(xm, PARABRISAS) == 1:
            return 1
        if dentro(xm, LUNETA) == 1:
            return 1
        return 0
    return 0


# rejilla de puntos del loft
rejilla = []
for i in range(len(ESTACIONES)):
    est = ESTACIONES[i]
    sec = seccion(est)
    fila = []
    for j in range(len(sec)):
        p = sec[j]
        fila.append([est[0], p[0], p[1]])
    rejilla.append(fila)

N_EST = len(rejilla)
N_ANI = 16

# tres grupos: 0 pintura, 1 cristal, 2 goma
v_pintura = []
f_pintura = []
v_cristal = []
f_cristal = []
v_goma = []
f_goma = []


def agrega(verts, caras, p0, p1, p2, p3):
    b = len(verts)
    verts.append(p0)
    verts.append(p1)
    verts.append(p2)
    verts.append(p3)
    caras.append((b, b + 1, b + 2, b + 3))


for i in range(N_EST - 1):
    xm = (rejilla[i][0][0] + rejilla[i + 1][0][0]) / 2.0
    for j in range(N_ANI):
        j1 = j + 1
        if j1 >= N_ANI:
            j1 = 0
        p0 = rejilla[i][j]
        p1 = rejilla[i][j1]
        p2 = rejilla[i + 1][j1]
        p3 = rejilla[i + 1][j]
        g = grupo_de(j, xm)
        if g == 1:
            agrega(v_cristal, f_cristal, p0, p1, p2, p3)
        elif g == 2:
            agrega(v_goma, f_goma, p0, p1, p2, p3)
        else:
            agrega(v_pintura, f_pintura, p0, p1, p2, p3)

# tapas de los extremos (abanico desde el centro de la seccion)
for t in range(2):
    idx = 0
    if t == 1:
        idx = N_EST - 1
    anillo = rejilla[idx]
    cx = 0.0
    cy = 0.0
    cz = 0.0
    for j in range(N_ANI):
        cx = cx + anillo[j][0]
        cy = cy + anillo[j][1]
        cz = cz + anillo[j][2]
    centro = [cx / N_ANI, cy / N_ANI, cz / N_ANI]
    for j in range(N_ANI):
        j1 = j + 1
        if j1 >= N_ANI:
            j1 = 0
        b = len(v_pintura)
        v_pintura.append(centro)
        if t == 1:
            v_pintura.append(anillo[j])
            v_pintura.append(anillo[j1])
        else:
            v_pintura.append(anillo[j1])
            v_pintura.append(anillo[j])
        f_pintura.append((b, b + 1, b + 2))

malla("Au_Carroceria", v_pintura, f_pintura, m_pintura)
malla("Au_Cristales", v_cristal, f_cristal, m_cristal)
malla("Au_Bajos", v_goma, f_goma, m_goma)

# ==========================================
# 3. RUEDAS
# ==========================================
EJE_DEL = 1.300
EJE_TRA = -1.300
R_NEUM = 0.3175
VIA = 0.76625
ROT_Y = (math.pi / 2, 0, 0)

for r in range(2):
    x = EJE_DEL
    if r == 1:
        x = EJE_TRA
    for s_ in range(2):
        lado = 1
        if s_ == 1:
            lado = -1
        y = lado * VIA
        et = str(r) + "_" + str(s_)
        cilindro("Au_Neum_" + et, (x, y, R_NEUM), R_NEUM, 0.195, m_goma, vertices=24, rot=ROT_Y)
        cilindro("Au_Llanta_" + et, (x, y + lado * 0.012, R_NEUM), 0.198, 0.175, m_llanta, vertices=24, rot=ROT_Y)
        cilindro("Au_Buje_" + et, (x, y + lado * 0.10, R_NEUM), 0.055, 0.030, m_llanta, vertices=12, rot=ROT_Y)
        for k in range(5):
            a = 2 * math.pi * k / 5 + 0.3
            caja("Au_Radio_" + et + "_" + str(k),
                 (x + 0.105 * math.cos(a), y + lado * 0.095, R_NEUM + 0.105 * math.sin(a)),
                 (0.17, 0.028, 0.030), m_llanta, rot=(0, -a, 0))

# ==========================================
# 4. FRENTE: parrillas, faros, matricula
# ==========================================
caja("Au_Parrilla_Alta", (2.178, 0.0, 0.905), (0.075, 0.90, 0.085), m_rejilla)
caja("Au_Parrilla_Baja", (2.145, 0.0, 0.645), (0.110, 1.05, 0.215), m_rejilla)
caja("Au_Matricula_Del", (2.188, 0.0, 0.630), (0.05, 0.52, 0.12), m_matricula)
caja("Au_Labio_Del", (2.120, 0.0, 0.498), (0.15, 1.30, 0.09), m_rejilla)

for s_ in range(2):
    lado = 1
    if s_ == 1:
        lado = -1
    e = str(s_)
    caja("Au_Faro_" + e, (2.070, lado * 0.560, 1.000), (0.28, 0.40, 0.155), m_faro, rot=(0, 0.26, 0))
    caja("Au_Faro_Int_" + e, (2.098, lado * 0.300, 0.978), (0.17, 0.21, 0.115), m_faro, rot=(0, 0.26, 0))
    caja("Au_Intermit_" + e, (2.030, lado * 0.700, 0.980), (0.14, 0.115, 0.105), m_ambar, rot=(0, 0.26, 0))
    caja("Au_Antinieb_" + e, (2.140, lado * 0.560, 0.555), (0.07, 0.17, 0.10), m_faro)

# ==========================================
# 5. ZAGA: pilotos verticales, paragolpes
# ==========================================
caja("Au_Paragolpes_Tra", (-2.035, 0.0, 0.660), (0.085, 1.33, 0.26), m_pintura)
caja("Au_Faldon_Tra", (-2.030, 0.0, 0.480), (0.095, 1.28, 0.13), m_rejilla)
caja("Au_Matricula_Tra", (-2.055, 0.0, 0.860), (0.045, 0.52, 0.12), m_matricula)
caja("Au_Aleron", (-1.770, 0.0, 1.408), (0.20, 1.24, 0.05), m_pintura)
caja("Au_Tirador_Porton", (-2.005, 0.0, 1.045), (0.04, 0.34, 0.045), m_pintura)

for s_ in range(2):
    lado = 1
    if s_ == 1:
        lado = -1
    e = str(s_)
    caja("Au_Piloto_" + e, (-1.944, lado * 0.722, 1.010), (0.125, 0.175, 0.320), m_piloto)
    caja("Au_Piloto_Alto_" + e, (-1.922, lado * 0.742, 1.140), (0.100, 0.095, 0.175), m_piloto)
    caja("Au_Piloto_Amb_" + e, (-1.950, lado * 0.722, 0.850), (0.12, 0.170, 0.090), m_ambar)

# ==========================================
# 6. DETALLES: espejos, manillas, molduras
# ==========================================
for s_ in range(2):
    lado = 1
    if s_ == 1:
        lado = -1
    e = str(s_)
    caja("Au_Espejo_" + e, (0.690, lado * 0.945, 1.115), (0.165, 0.115, 0.085), m_pintura, rot=(0, 0.14, 0))
    caja("Au_Espejo_Cri_" + e, (0.636, lado * 0.945, 1.115), (0.03, 0.10, 0.07), m_cristal)
    caja("Au_Espejo_Pie_" + e, (0.690, lado * 0.878, 1.072), (0.085, 0.085, 0.06), m_pintura)
    caja("Au_Manilla_Del_" + e, (0.265, lado * 0.884, 0.952), (0.165, 0.035, 0.045), m_pintura)
    caja("Au_Manilla_Tra_" + e, (-0.880, lado * 0.884, 0.952), (0.165, 0.035, 0.045), m_pintura)
    caja("Au_Moldura_" + e, (0.0, lado * 0.866, 0.330), (2.38, 0.055, 0.115), m_goma)
    caja("Au_Pilar_B_" + e, (-0.230, lado * 0.812, 1.215), (0.075, 0.045, 0.40), m_rejilla)

caja("Au_Limpia_1", (0.800, -0.290, 1.118), (0.075, 0.56, 0.035), m_goma, rot=(0, 0.25, 0))
caja("Au_Limpia_2", (0.800, 0.345, 1.118), (0.075, 0.48, 0.035), m_goma, rot=(0, 0.25, 0))
caja("Au_Antena", (-1.270, 0.0, 1.528), (0.17, 0.05, 0.042), m_goma)
caja("Au_Escape", (-2.060, 0.45, 0.455), (0.10, 0.065, 0.065), m_llanta)

print("Toyota Auris 2007 (E150) construido: loft de 15 secciones + ruedas y detalles")
