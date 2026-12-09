import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# MONASTERIO DE SANTA CLARA (Moguer, Huelva) - version 9
# ==============================================================================
# Conjunto gotico-mudejar fundado en 1337. Monumento Nacional desde 1931.
# Partes modeladas:
#   - Iglesia de tres naves con contrafuertes, espadana de dos campanas,
#     portada blanca con hornacina, oculos y absides poligonal de 6 contrafuertes.
#   - Claustro de las Madres: 4 galerias bajas de arcos apuntados con alfiz y
#     dos logias altas de once arcos de medio punto sobre columnas (lados N y E).
#   - Pabellon de dormitorios al norte, claustrillo mudejar y enfermeria al oeste.
#   - Plaza de las Monjas al sur: banda empedrada de 12,4 m con medallones de
#     8 m cada 12 m alternando con anillos de 5 m, dos hileras de naranjos y
#     el monumento a Colon. Medido sobre la captura cenital de la plaza
#     (barra de escala de 30 m).
#   - Portada de la iglesia en la muralla, con su arco, su fronton y su cruz.
#   - Muralla encalada con almenas cuadradas cerrando el compas por la plaza
#     (de punta a punta, con el hueco de la portada) y por las calles laterales.
#   - Dos patios chicos de una sola planta, enlazados entre si y con la plaza
#     por dos zaguanes: el del compas (arcos de medio punto, empedrado y
#     maceton) y el claustrillo (arcos de herradura de ladrillo y rosaleda).
#   - Segunda puerta en la muralla, en el eje de esos dos patios.
#   - Zona de levante: plaza Portocarrero empedrada delante de la cabecera,
#     cerca de ladrillo con almenas, porton de medio punto con reja de hierro
#     y crujia baja de teja por dentro.
#   - Jardin del norte dentro de la cerca: cesped, setos, andenes, pinos y pozo.
#
# PLANTA: replanteada midiendo la captura de Google Earth con una rejilla de
#   10 m (la barra de escala de 70 m da 7,71 px/m). De ahi salen: recinto de
#   unos 126 x 77 m (~9.700 m2, cerca de los 9.834 m2 publicados); pabellon
#   norte de 69 x 9 m; claustro de las Madres de 34 x 34 m al poniente de la
#   iglesia, no al norte; iglesia de 45 x 19 m en el angulo sureste; patio
#   ajardinado de levante entre el claustro y la cerca de ladrillo; franja
#   ajardinada al norte entre el pabellon y la cerca; y todo el lado oeste y
#   noroeste ocupado por el jardin grande.
#
# FUENTES (medidas tomadas de Wikipedia es, "Monasterio de Santa Clara (Moguer)"):
#   superficie total 9.834 m2; nave central 8,80 m de ancho, ~32 m de largo y 15 m
#   de alto; naves laterales 12,60 m de alto; coro bajo 16,90 m de largo; claustro
#   de las Madres 34,27 x 34,66 m con galerias de 5,88 m de alto y 2,70 m de ancho;
#   claustrillo mudejar 13,65 x 16,41 m con tres arcos por lado; dormitorios de
#   6,78 x 68,45 m; refectorio 22,95 m de largo. Absides poligonal con 6
#   contrafuertes y 4 a cada lado del cuerpo. Logias altas de once arcos sobre
#   columnas de marmol blanco; los lados sur y oeste no tienen arqueria alta.
#
# APROXIMADO (no viene en las fuentes, sale de medir las fotos del usuario):
#   numero de arcos de la galeria baja (6 por lado), altura de la planta alta del
#   claustro, forma y altura exactas de la espadana, reparto de huecos y oculos,
#   contorno de las alas de poniente y del pabellon norte, y todos los colores.
#   Tambien el trazado y la altura de la muralla almenada, la posicion de los dos
#   patios chicos y de sus zaguanes, el tamano del jardin del norte y la planta de
#   la crujia de levante: estan medidos a ojo sobre las fotos de la plaza, de la
#   plaza Portocarrero, de los dos patios y de la vista aerea de Google Earth.
#
# Ejes: X = este (la iglesia se alarga en X, la cabecera al este),
#       Y = norte (la fachada de la iglesia y la plaza miran a Y negativo),
#       Z = altura. Medidas en metros. Colores en lineal, como en Blender.
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.6, bloom=0.05)
bpy.ops.render.set_lighting(intensity=1.3, angle=38)
bpy.ops.render.set_ssao(intensity=1.3)

# ==========================================
# 0. AYUDAS
# ==========================================

def material(nombre, color, rugosidad=0.85, metalico=0.0, alfa=1.0, emision=0.0):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metalico
        if alfa < 1.0:
            bsdf.inputs["Alpha"].default_value = alfa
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


def cono(nombre, centro, r1, r2, alto, mat, vertices=10, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def esfera(nombre, centro, radio, mat, escala=(1.0, 1.0, 1.0), segmentos=10, anillos=7):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segmentos, ring_count=anillos, radius=radio, location=centro)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = escala
    return asignar_mat(obj, mat)


def lw(ox, oy, rz, u, v):
    # Punto local (u a lo largo del muro, v hacia el interior de la galeria) a mundo
    c = math.cos(rz)
    s = math.sin(rz)
    return [ox + u * c - v * s, oy + u * s + v * c]


def cajal(nombre, ox, oy, rz, u, v, z, tam, mat):
    # Caja colocada en coordenadas locales (u, v) y girada rz en planta
    p = lw(ox, oy, rz, u, v)
    return caja(nombre, (p[0], p[1], z), tam, mat, rot=(0, 0, rz))


def tejado_x(prefijo, x0, x1, y0, y1, z_alero, altura, mat, volado=0.7, grosor=0.26):
    # Cubierta a dos aguas con la cumbrera paralela a X.
    # Faldon +Y: giro X = -theta (su borde baja). Faldon -Y: +theta.
    yc = (y0 + y1) / 2.0
    semi = (y1 - y0) / 2.0 + volado
    theta = math.atan2(altura, semi)
    largo_faldon = math.hypot(semi, altura)
    z_c = z_alero + altura
    xc = (x0 + x1) / 2.0
    largo = (x1 - x0) + 2 * volado
    for lado in [-1, 1]:
        d = semi / 2.0
        caja(prefijo + "_Faldon_" + str(lado), (xc, yc + lado * d, z_c - d * math.tan(theta) - grosor / 2.0),
             (largo, largo_faldon, grosor), mat, rot=(-lado * theta, 0, 0))
    caja(prefijo + "_Cumbrera", (xc, yc, z_c + 0.06), (largo, 0.45, 0.2), mat)
    return z_c


def faldon_y(nombre, xc, largo_x, y0, y1, z0, z1, mat, grosor=0.24):
    # Un solo faldon (colgadizo) que sube de y0/z0 a y1/z1
    dy = y1 - y0
    dz = z1 - z0
    largo = math.hypot(dy, dz)
    th = math.atan2(dz, dy)
    return caja(nombre, (xc, (y0 + y1) / 2.0, (z0 + z1) / 2.0), (largo_x, largo, grosor), mat, rot=(th, 0, 0))


def faldon_local(nombre, ox, oy, rz, u, v0, v1, z0, z1, largo_u, mat, grosor=0.24):
    # Colgadizo en coordenadas locales: sube de v0/z0 a v1/z1. Primero se inclina
    # en X y luego se orienta en Z, asi el eje de inclinacion gira con la galeria.
    dv = v1 - v0
    dz = z1 - z0
    largo = math.hypot(dv, dz)
    th = math.atan2(dz, dv)
    p = lw(ox, oy, rz, u, (v0 + v1) / 2.0)
    return caja(nombre, (p[0], p[1], (z0 + z1) / 2.0), (largo_u, largo, grosor), mat, rot=(th, 0, rz))


def ancho_medio_punto(r, h):
    d = r * r - h * h
    if d <= 0:
        return 0.0
    return 2.0 * math.sqrt(d)


def ancho_apuntado(s, h):
    # Arco apuntado de dos centros: centros a +-s/4, radio 0.75*s. Flecha = 0.707*s
    d = s / 4.0
    r = 0.75 * s
    q = r * r - h * h
    if q <= 0:
        return 0.0
    w = 2.0 * (math.sqrt(q) - d)
    if w < 0:
        return 0.0
    return w


def hueco_arco(pref, ox, oy, rz, u, v, zb, span, grosor, z_top, mat, tipo=1, pasos=9, fuera=0):
    # Rellena el muro alrededor de un arco, dejando el vano abierto.
    # tipo 1 = apuntado, 0 = medio punto. zb = linea de imposta.
    if tipo == 1:
        flecha = 0.7071 * span
    else:
        flecha = span / 2.0
    paso = flecha / pasos
    for k in range(pasos):
        h = (k + 0.5) * paso
        if tipo == 1:
            w = ancho_apuntado(span, h)
        else:
            w = ancho_medio_punto(span / 2.0, h)
        if fuera == 1:
            hb = k * paso
            if tipo == 1:
                w = ancho_apuntado(span, hb)
            else:
                w = ancho_medio_punto(span / 2.0, hb)
        relleno = (span - w) / 2.0
        if relleno > 0.03:
            for s in [-1, 1]:
                cajal(pref + "_R" + str(k) + "_" + str(s), ox, oy, rz,
                      u + s * (span + w) / 4.0, v, zb + h,
                      (relleno, grosor, paso + 0.03), mat)
    # Enjuta sobre la clave hasta la coronacion del muro
    z_ap = zb + flecha
    if z_top > z_ap + 0.05:
        cajal(pref + "_Enjuta", ox, oy, rz, u, v, (z_ap + z_top) / 2.0,
              (span + 0.1, grosor, z_top - z_ap), mat)


def vano_arco(pref, ox, oy, rz, u, v, zb, span, grosor, alto_recto, mat, tipo=1, pasos=8):
    # Hueco oscuro rematado en arco, pegado a la cara de un muro macizo.
    # zb = linea de imposta; el tramo recto baja alto_recto por debajo.
    if alto_recto > 0.05:
        cajal(pref + "_V", ox, oy, rz, u, v, zb - alto_recto / 2.0, (span, grosor, alto_recto), mat)
    if tipo == 1:
        flecha = 0.7071 * span
    else:
        flecha = span / 2.0
    paso = flecha / pasos
    for k in range(pasos):
        h = (k + 0.5) * paso
        if tipo == 1:
            w = ancho_apuntado(span, h)
        else:
            w = ancho_medio_punto(span / 2.0, h)
        if w > 0.04:
            cajal(pref + "_A" + str(k), ox, oy, rz, u, v, zb + h, (w, grosor, paso + 0.03), mat)


def arco_herradura(pref, ox, oy, rz, u, v, zb, hueco, grosor, z_top, mat, pasos=10):
    # Arco de herradura: en la imposta es mas estrecho que el hueco entre
    # machones y se abre por encima hasta tocarlos. Rellena el muro alrededor.
    d = 0.04 * hueco
    r = 0.46 * hueco
    c = 0.2985 * hueco
    flecha = c + r
    paso = flecha / pasos
    for k in range(pasos):
        hlo = k * paso
        hhi = (k + 1) * paso
        h = (hlo + hhi) / 2.0
        w = 0.0
        q = r * r - (hlo - c) * (hlo - c)
        if q > 0:
            w = 2.0 * (math.sqrt(q) + d)
        q = r * r - (hhi - c) * (hhi - c)
        if q > 0:
            w2 = 2.0 * (math.sqrt(q) + d)
            if w2 > w:
                w = w2
        if w > hueco:
            w = hueco
        relleno = (hueco - w) / 2.0
        if relleno > 0.03:
            for sg in [-1, 1]:
                cajal(pref + "_R" + str(k) + "_" + str(sg), ox, oy, rz,
                      u + sg * (hueco + w) / 4.0, v, zb + h,
                      (relleno, grosor, paso + 0.03), mat)
    z_ap = zb + flecha
    if z_top > z_ap + 0.05:
        cajal(pref + "_Enjuta", ox, oy, rz, u, v, (z_ap + z_top) / 2.0,
              (hueco + 0.1, grosor, z_top - z_ap), mat)


def rosca_local(pref, ox, oy, rz, u, v, zb, hueco, grosor, ancho, mat, n=15, herradura=0):
    # Rosca de ladrillo sobre el arco, en coordenadas locales de la galeria.
    # Tapa el escalonado del relleno y marca la curva, como en el claustrillo.
    R = hueco / 2.0 + ancho / 2.0
    cz = 0.0
    a0 = 0.0
    a1 = math.pi
    if herradura == 1:
        cz = 0.2985 * hueco
        a0 = -0.70
        a1 = math.pi + 0.70
    paso = (a1 - a0) / n
    for k in range(n):
        a = a0 + (k + 0.5) * paso
        p = lw(ox, oy, rz, u - R * math.cos(a), v)
        caja(pref + "_D" + str(k), (p[0], p[1], zb + cz + R * math.sin(a)),
             (ancho, grosor, R * paso * 1.18), mat, rot=(0, a, rz))


def rosca(pref, x, y, zb, span, grosor, ancho, mat, n=11):
    # Rosca de dovelas sobre un arco de medio punto que mira a Y negativo
    r = span / 2.0 + ancho / 2.0
    for k in range(n):
        a = math.pi * (k + 0.5) / n
        caja(pref + "_D" + str(k), (x - r * math.cos(a), y, zb + r * math.sin(a)),
             (ancho, grosor, 2.0 * math.pi * r / n * 1.15), mat, rot=(0, a, 0))


# ==========================================
# 1. MATERIALES
# ==========================================
m_cal = material("SC_Cal_Blanca", (0.93, 0.92, 0.885, 1.0), 0.9)

m_ladrillo = material("SC_Ladrillo", (0.47, 0.30, 0.155, 1.0), 0.88)
m_ladrillo.texture = "brick_mudejar"
m_ladrillo.texture_repeat = 7

m_teja = material("SC_Teja_Arabe", (0.42, 0.195, 0.088, 1.0), 0.84)
m_teja.texture = "terracotta_roof"
m_teja.texture_repeat = 12

m_piedra = material("SC_Piedra_Clara", (0.62, 0.59, 0.53, 1.0), 0.72)
m_hueco = material("SC_Hueco_Sombra", (0.022, 0.020, 0.018, 1.0), 0.96)
m_madera = material("SC_Madera", (0.115, 0.055, 0.024, 1.0), 0.72)
m_hierro = material("SC_Hierro", (0.040, 0.040, 0.046, 1.0), 0.45, 0.75)
m_bronce = material("SC_Bronce", (0.40, 0.26, 0.095, 1.0), 0.35, 0.85)
m_albero = material("SC_Albero", (0.47, 0.31, 0.125, 1.0), 0.96)
m_verde = material("SC_Hoja", (0.045, 0.125, 0.030, 1.0), 0.9)
m_tronco = material("SC_Tronco", (0.095, 0.062, 0.035, 1.0), 0.9)
m_ladrillo_claro = material("SC_Ladrillo_Claro", (0.56, 0.425, 0.255, 1.0), 0.9)
m_ladrillo_claro.texture = "brick_mudejar"
m_ladrillo_claro.texture_repeat = 3.4
m_tierra = material("SC_Tierra", (0.14, 0.095, 0.062, 1.0), 0.95)
m_rosa_a = material("SC_Rosa_Blanca", (0.85, 0.80, 0.76, 1.0), 0.8)
m_rosa_b = material("SC_Rosa_Roja", (0.42, 0.055, 0.075, 1.0), 0.8)
m_losa = material("SC_Losa_Plaza", (0.58, 0.565, 0.525, 1.0), 0.8)
m_rojizo = material("SC_Empedrado_Rojo", (0.26, 0.095, 0.055, 1.0), 0.9)

# ==========================================
# 2. PLAZA DE LAS MONJAS (al sur) Y SUELO
# ==========================================
caja("SC_Suelo_General", (-24.0, 24.0, -0.35), (160.0, 112.0, 0.5), m_albero)
caja("SC_Plaza_Losa", (-20.0, -14.0, -0.04), (168.0, 24.0, 0.18), m_losa)

# Empedrado de la plaza: medallones grandes alternando con anillos pequenos
caja("SC_Plaza_Banda", (-18.0, -13.5, 0.03), (152.0, 12.4, 0.14), m_losa)
for sg in [-1, 1]:
    caja("SC_Plaza_Filete_" + str(sg), (-18.0, -13.5 + sg * 6.0, 0.06), (152.0, 0.35, 0.1), m_rojizo)
for k in range(13):
    cx = -90.0 + k * 12.0
    cilindro("SC_Med_A_" + str(k), (cx, -13.5, 0.08), 4.00, 0.07, m_rojizo, vertices=26)
    cilindro("SC_Med_B_" + str(k), (cx, -13.5, 0.10), 3.70, 0.07, m_losa, vertices=26)
    cilindro("SC_Med_C_" + str(k), (cx, -13.5, 0.12), 2.90, 0.07, m_rojizo, vertices=24)
    cilindro("SC_Med_D_" + str(k), (cx, -13.5, 0.14), 2.60, 0.07, m_losa, vertices=24)
    cilindro("SC_Med_E_" + str(k), (cx, -13.5, 0.16), 1.50, 0.07, m_rojizo, vertices=20)
for k in range(13):
    cx = -84.0 + k * 12.0
    cilindro("SC_Ani_A_" + str(k), (cx, -13.5, 0.08), 2.60, 0.07, m_rojizo, vertices=22)
    cilindro("SC_Ani_B_" + str(k), (cx, -13.5, 0.10), 2.30, 0.07, m_losa, vertices=22)
    cilindro("SC_Ani_C_" + str(k), (cx, -13.5, 0.12), 1.55, 0.07, m_rojizo, vertices=18)
    cilindro("SC_Ani_D_" + str(k), (cx, -13.5, 0.14), 1.25, 0.07, m_losa, vertices=18)

# Monumento a Cristobal Colon, en el eje del empedrado
MCX = -27.0
cilindro("SC_Colon_Grada1", (MCX, -13.5, 0.12), 4.2, 0.2, m_losa, vertices=24)
cilindro("SC_Colon_Grada2", (MCX, -13.5, 0.28), 3.2, 0.22, m_piedra, vertices=22)
cilindro("SC_Colon_Grada3", (MCX, -13.5, 0.48), 2.3, 0.22, m_piedra, vertices=20)
caja("SC_Colon_Plinto", (MCX, -13.5, 1.15), (2.0, 2.0, 1.4), m_piedra, rot=(0, 0, 0.785))
caja("SC_Colon_Dado", (MCX, -13.5, 2.6), (1.35, 1.35, 1.5), m_piedra)
caja("SC_Colon_Cornisa", (MCX, -13.5, 3.45), (1.7, 1.7, 0.25), m_piedra)
caja("SC_Colon_Figura", (MCX, -13.5, 4.6), (0.75, 0.6, 2.0), m_piedra)
esfera("SC_Colon_Cabeza", (MCX, -13.5, 5.78), 0.26, m_piedra)

# Naranjos en dos hileras, a los lados del empedrado
def naranjo(nombre, x, y, escala=1.0):
    cilindro(nombre + "_Tronco", (x, y, 0.95 * escala), 0.16 * escala, 1.9 * escala, m_tronco, vertices=8)
    esfera(nombre + "_Copa", (x, y, 2.55 * escala), 1.45 * escala, m_verde, escala=(1.0, 1.0, 0.82))
    cilindro(nombre + "_Alcorque", (x, y, 0.1), 0.75 * escala, 0.2, m_rojizo, vertices=10)


for k in range(23):
    naranjo("SC_Naranjo_N" + str(k), -90.0 + k * 6.3, -7.1, 1.0)
for k in range(21):
    naranjo("SC_Naranjo_S" + str(k), -86.0 + k * 6.3, -19.9, 0.95)

# ==========================================
# 3. IGLESIA: CUERPOS PRINCIPALES
# ==========================================
IY0 = 0.0
IY1 = 17.6
NY0 = 4.4      # nave central
NY1 = 13.2
H_LAT = 12.4   # alto de las naves laterales
H_CEN = 16.0   # alto de la nave central
CX0, CX1 = 0.0, 14.0      # bloque del coro (a los pies)
BX0, BX1 = 14.0, 38.0     # cuerpo de tres naves
PX0, PX1 = 38.0, 44.5     # presbiterio / crucero (mas alto)
AX = 44.5                 # arranque del abside

# --- Bloque del coro (coro bajo y alto, antecoro) ---
caja("SC_Coro_Cuerpo", ((CX0 + CX1) / 2.0, (IY0 + IY1) / 2.0, 6.6), (CX1 - CX0, IY1 - IY0, 13.2), m_ladrillo)
tejado_x("SC_Coro_Tejado", CX0, CX1, IY0, IY1, 13.2, 2.4, m_teja, volado=0.75)

# --- Cuerpo de tres naves ---
caja("SC_Nave_Central", ((BX0 + BX1) / 2.0, (NY0 + NY1) / 2.0, H_CEN / 2.0), (BX1 - BX0, NY1 - NY0, H_CEN), m_ladrillo)
caja("SC_Nave_Sur", ((BX0 + BX1) / 2.0, (IY0 + NY0) / 2.0, H_LAT / 2.0), (BX1 - BX0, NY0 - IY0, H_LAT), m_ladrillo)
caja("SC_Nave_Norte", ((BX0 + BX1) / 2.0, (NY1 + IY1) / 2.0, H_LAT / 2.0), (BX1 - BX0, IY1 - NY1, H_LAT), m_ladrillo)
tejado_x("SC_Nave_Tejado", BX0, BX1, NY0, NY1, H_CEN, 3.3, m_teja, volado=0.75)
faldon_y("SC_Lat_Sur_Tejado", (BX0 + BX1) / 2.0, BX1 - BX0 + 1.2, IY0 - 0.7, NY0 + 0.2, H_LAT, H_LAT + 2.6, m_teja)
faldon_y("SC_Lat_Norte_Tejado", (BX0 + BX1) / 2.0, BX1 - BX0 + 1.2, IY1 + 0.7, NY1 - 0.2, H_LAT, H_LAT + 2.6, m_teja)

# --- Presbiterio: bloque mas alto, con el oculo y el ventanal ojival ---
caja("SC_Presbiterio", ((PX0 + PX1) / 2.0, (IY0 + IY1) / 2.0, 8.4), (PX1 - PX0, IY1 - IY0, 16.8), m_ladrillo)
tejado_x("SC_Presb_Tejado", PX0, PX1, IY0, IY1, 16.8, 2.6, m_teja, volado=0.8)

# --- Abside poligonal (misma anchura que la nave central, 6 contrafuertes) ---
AR = 4.25
AYC = (NY0 + NY1) / 2.0
cilindro("SC_Abside_Muro", (AX, AYC, 7.5), AR, 15.0, m_ladrillo, vertices=8, rot=(0, 0, math.pi / 8.0))
cilindro("SC_Abside_Cornisa", (AX, AYC, 15.2), AR + 0.35, 0.5, m_ladrillo, vertices=8, rot=(0, 0, math.pi / 8.0))
cilindro("SC_Abside_Pretil", (AX, AYC, 15.75), AR - 0.15, 0.6, m_ladrillo, vertices=8, rot=(0, 0, math.pi / 8.0))
cono("SC_Abside_Tejado", (AX, AYC, 16.3), AR - 0.25, 0.6, 1.5, m_teja, vertices=8, rot=(0, 0, math.pi / 8.0))
# Seis contrafuertes en las aristas del poligono
for k in range(6):
    a = math.radians(-112.5 + k * 45.0)
    bx = AX + (AR + 0.3) * math.cos(a)
    by = AYC + (AR + 0.3) * math.sin(a)
    caja("SC_Abside_Contraf_" + str(k), (bx + 0.55 * math.cos(a), by + 0.55 * math.sin(a), 7.2), (1.15, 2.0, 14.4), m_ladrillo, rot=(0, 0, a))
    caja("SC_Abside_Cor1_" + str(k), (bx + 0.55 * math.cos(a), by + 0.55 * math.sin(a), 14.55), (1.45, 2.3, 0.28), m_ladrillo, rot=(0, 0, a))
    caja("SC_Abside_Cor2_" + str(k), (bx + 0.55 * math.cos(a), by + 0.55 * math.sin(a), 14.92), (1.25, 2.1, 0.46), m_teja, rot=(0, 0, a))
# Ventanas estrechas del abside
for k in range(3):
    a = math.radians(-45.0 + k * 45.0)
    wx = AX + (AR - 0.05) * math.cos(a)
    wy = AYC + (AR - 0.05) * math.sin(a)
    vano_arco("SC_Abside_Vent_" + str(k), wx, wy, a + math.pi / 2.0, 0.0, 0.0, 12.0, 1.0, 0.55, 6.4, m_hueco, tipo=1, pasos=7)
    cajal("SC_Abside_Jamba_" + str(k), wx, wy, a + math.pi / 2.0, 0.0, 0.1, 9.0, (1.7, 0.3, 7.2), m_ladrillo)
    cilindro("SC_Abside_Oculo_" + str(k), (wx + 0.08 * math.cos(a), wy + 0.08 * math.sin(a), 12.35), 0.34, 0.4, m_hueco, vertices=10, rot=(math.pi / 2.0, 0, a))

# ==========================================
# 4. IGLESIA: CONTRAFUERTES, CORNISAS Y HUECOS DEL MURO SUR
# ==========================================
def cornisa_canes(pref, x, y, ancho, fondo, z, mat, n=6):
    # Cornisa de ladrillo volada sobre canecillos, como la de los contrafuertes
    caja(pref + "_C1", (x, y, z), (ancho + 0.2, fondo + 0.2, 0.16), mat)
    caja(pref + "_C2", (x, y, z + 0.22), (ancho + 0.5, fondo + 0.5, 0.18), mat)
    caja(pref + "_C3", (x, y, z + 0.44), (ancho + 0.8, fondo + 0.8, 0.2), mat)
    for k in range(n):
        xx = x - ancho / 2.0 + (k + 0.5) * ancho / n
        caja(pref + "_Cane_" + str(k), (xx, y - fondo / 2.0 - 0.25, z - 0.18), (ancho / n * 0.55, 0.5, 0.26), mat)

# Contrafuertes del muro sur (4 en el cuerpo, como dicen las fuentes, y 2 mas en el coro)
for k in range(4):
    x = 16.6 + k * 6.2
    caja("SC_Contraf_S_" + str(k), (x, IY0 - 0.85, 6.6), (2.3, 2.1, 13.2), m_ladrillo)
    cornisa_canes("SC_Contraf_S_" + str(k), x, IY0 - 0.85, 2.3, 2.1, 13.3, m_ladrillo, n=5)
    caja("SC_Contraf_S_Remate_" + str(k), (x, IY0 - 0.85, 14.1), (2.5, 2.3, 0.6), m_ladrillo)
    caja("SC_Contraf_S_Remate2_" + str(k), (x, IY0 - 0.85, 14.6), (1.9, 1.7, 0.45), m_ladrillo)
for k in range(2):
    x = 3.2 + k * 7.0
    caja("SC_Contraf_Coro_" + str(k), (x, IY0 - 0.8, 5.6), (2.1, 2.0, 11.2), m_ladrillo)
    cornisa_canes("SC_Contraf_Coro_" + str(k), x, IY0 - 0.8, 2.1, 2.0, 11.3, m_ladrillo, n=5)
# Contrafuerte grande del presbiterio
caja("SC_Contraf_Presb", (41.0, IY0 - 0.9, 8.4), (2.6, 2.2, 16.8), m_ladrillo)
cornisa_canes("SC_Contraf_Presb", 41.0, IY0 - 0.9, 2.6, 2.2, 16.9, m_ladrillo, n=6)

# Cornisa corrida de ladrillo bajo los aleros
caja("SC_Cornisa_Sur_Lat", ((BX0 + BX1) / 2.0, IY0 - 0.28, H_LAT + 0.1), (BX1 - BX0, 0.55, 0.45), m_ladrillo)
caja("SC_Cornisa_Norte_Lat", ((BX0 + BX1) / 2.0, IY1 + 0.28, H_LAT + 0.1), (BX1 - BX0, 0.55, 0.45), m_ladrillo)
caja("SC_Cornisa_Coro", ((CX0 + CX1) / 2.0, IY0 - 0.28, 13.05), (CX1 - CX0, 0.55, 0.45), m_ladrillo)

# Hornacinas ciegas apuntadas entre contrafuertes (muro sur de la nave lateral)
for k in range(5):
    x = 13.6 + k * 6.2
    vano_arco("SC_Hornacina_" + str(k), x, IY0 - 0.02, 0.0, 0.0, 0.0, 9.4, 1.35, 0.5, 2.9, m_hueco, tipo=1, pasos=7)

# Oculos de la nave central (se ven por encima del tejado de la lateral)
for k in range(3):
    x = 18.5 + k * 7.5
    cilindro("SC_Oculo_Marco_" + str(k), (x, NY0 - 0.02, 14.5), 1.05, 0.35, m_ladrillo, vertices=18, rot=(math.pi / 2.0, 0, 0))
    cilindro("SC_Oculo_Hueco_" + str(k), (x, NY0 - 0.12, 14.5), 0.78, 0.2, m_hueco, vertices=18, rot=(math.pi / 2.0, 0, 0))
# Oculo grande del presbiterio (el de la celosia de estrellas)
cilindro("SC_Oculo_Presb_Marco", (43.0, IY0 - 0.04, 12.6), 1.35, 0.4, m_piedra, vertices=20, rot=(math.pi / 2.0, 0, 0))
cilindro("SC_Oculo_Presb_Hueco", (43.0, IY0 - 0.16, 12.6), 1.02, 0.25, m_hueco, vertices=20, rot=(math.pi / 2.0, 0, 0))
for k in range(4):
    a = math.radians(k * 45.0)
    caja("SC_Oculo_Presb_Celosia_" + str(k), (43.0, IY0 - 0.26, 12.6), (2.0, 0.06, 0.09), m_piedra, rot=(0, a, 0))

# Ventanal ojival del presbiterio
vano_arco("SC_Ventanal", 39.6, IY0 - 0.04, 0.0, 0.0, 0.0, 12.6, 2.0, 0.55, 5.0, m_hueco, tipo=1, pasos=9)
for k in range(3):
    caja("SC_Ventanal_Parteluz_" + str(k), (39.0 + k * 0.6, IY0 - 0.22, 10.6), (0.1, 0.16, 5.6), m_piedra)
caja("SC_Ventanal_Alfeizar", (39.6, IY0 - 0.22, 7.5), (2.5, 0.3, 0.3), m_piedra)

# Ventanitas altas del coro
for k in range(2):
    vano_arco("SC_Coro_Vent_" + str(k), 4.0 + k * 6.0, IY0 - 0.03, 0.0, 0.0, 0.0, 10.6, 1.0, 0.45, 1.8, m_hueco, tipo=0, pasos=6)

# ==========================================
# 5. ESPADANA DE DOS CAMPANAS (a los pies, mira a poniente)
# ==========================================
EX = 2.0
EY = 8.8
EW = 7.2        # ancho de la espadana (en Y)
ED = 4.0        # fondo (en X)
# Cuerpo de ladrillo que sube desde los pies de la iglesia
caja("SC_Espadana_Torre", (EX, EY, 9.2), (ED, EW, 18.4), m_ladrillo)
caja("SC_Espadana_Imposta", (EX, EY, 13.6), (ED + 0.4, EW + 0.4, 0.32), m_ladrillo)
# Panel con dos celosias de ladrillo bajo el cuerpo de campanas
for k in range(2):
    caja("SC_Espadana_Celosia_" + str(k), (EX - ED / 2.0 - 0.02, EY - 1.75 + k * 3.5, 16.4), (0.2, 1.3, 1.7), m_hueco)
    for j2 in range(4):
        caja("SC_Esp_Cel_B_" + str(k) + "_" + str(j2), (EX - ED / 2.0 - 0.12, EY - 1.75 + k * 3.5, 15.75 + j2 * 0.44), (0.12, 1.3, 0.1), m_piedra)
    for j2 in range(3):
        caja("SC_Esp_Cel_V_" + str(k) + "_" + str(j2), (EX - ED / 2.0 - 0.12, EY - 2.1 + k * 3.5 + j2 * 0.35, 16.4), (0.12, 0.1, 1.7), m_piedra)
caja("SC_Espadana_Cornisa1", (EX, EY, 18.7), (ED + 0.7, EW + 0.7, 0.5), m_ladrillo)
caja("SC_Espadana_Cornisa1b", (EX, EY, 19.1), (ED + 0.4, EW + 0.4, 0.3), m_ladrillo)

# Cuerpo de campanas: dos vanos de medio punto entre pilastras
EBZ = 19.3      # arranque del cuerpo de campanas
EIM = 21.0      # linea de imposta de los arcos
ETOP = 24.0     # coronacion del cuerpo
EBD = 2.6       # fondo del cuerpo de campanas
caja("SC_Esp_Pil_C", (EX, EY, (EBZ + ETOP) / 2.0), (EBD, 1.0, ETOP - EBZ), m_ladrillo)
for sg in [-1, 1]:
    caja("SC_Esp_Pil_L_" + str(sg), (EX, EY + sg * 3.05, (EBZ + ETOP) / 2.0), (EBD, 1.1, ETOP - EBZ), m_ladrillo)
    caja("SC_Esp_Pil_Cap_" + str(sg), (EX, EY + sg * 3.05, ETOP + 0.15), (EBD + 0.3, 1.4, 0.3), m_ladrillo)
    # Vano del campanario y su campana
    hueco_arco("SC_Esp_Vano_" + str(sg), EX, EY + sg * 1.78, math.pi / 2.0, 0.0, 0.0, EIM, 2.0, EBD, ETOP, m_ladrillo, tipo=0, pasos=8)
    cilindro("SC_Esp_Yugo_" + str(sg), (EX, EY + sg * 1.78, EIM + 0.75), 0.07, 1.8, m_madera, vertices=6, rot=(0, math.pi / 2.0, 0))
    cono("SC_Campana_" + str(sg), (EX, EY + sg * 1.78, EIM + 0.15), 0.52, 0.28, 1.05, m_bronce, vertices=12)
    esfera("SC_Campana_Rem_" + str(sg), (EX, EY + sg * 1.78, EIM + 0.72), 0.19, m_bronce)
caja("SC_Esp_Pie_Campanas", (EX, EY, EBZ + 0.35), (EBD + 0.5, EW - 0.6, 0.7), m_ladrillo)

# Cornisa de coronacion, atico y remates
caja("SC_Esp_Cornisa2", (EX, EY, ETOP + 0.3), (EBD + 0.9, EW - 0.4, 0.45), m_ladrillo)
caja("SC_Esp_Cornisa2b", (EX, EY, ETOP + 0.65), (EBD + 0.6, EW - 0.8, 0.3), m_ladrillo)
caja("SC_Esp_Atico", (EX, EY, ETOP + 1.2), (EBD - 0.4, 2.6, 0.9), m_ladrillo)
for sg in [-1, 1]:
    caja("SC_Esp_Voluta_" + str(sg), (EX, EY + sg * 2.1, ETOP + 1.0), (EBD - 0.5, 1.5, 0.55), m_ladrillo, rot=(sg * 0.35, 0, 0))
    cilindro("SC_Esp_Pinaculo_" + str(sg), (EX, EY + sg * 3.05, ETOP + 0.85), 0.33, 0.9, m_ladrillo, vertices=8)
    esfera("SC_Esp_Bola_" + str(sg), (EX, EY + sg * 3.05, ETOP + 1.45), 0.3, m_ladrillo)
cilindro("SC_Esp_Cruz_Poste", (EX, EY, ETOP + 2.6), 0.06, 2.0, m_hierro, vertices=6)
caja("SC_Esp_Cruz_Brazo", (EX, EY, ETOP + 3.05), (0.1, 1.1, 0.1), m_hierro)
caja("SC_Esp_Cruz_Brazo2", (EX, EY, ETOP + 3.45), (0.1, 0.55, 0.1), m_hierro)

# ==========================================
# 6. TAPIA BLANCA DEL COMPAS Y PORTADA DE LA IGLESIA
# ==========================================
TY = -2.6
H_MUR = 4.9

def muro_almenado(pref, x0, x1, y0, y1, alto, n, mat, sin0=1.0, sin1=0.0):
    # Muro encalado rematado con almenas cuadradas, como el de la Plaza de las
    # Monjas. sin0..sin1 marca el tramo (en x o en y) que se queda sin almena.
    caja(pref, ((x0 + x1) / 2.0, (y0 + y1) / 2.0, alto / 2.0),
         (x1 - x0, y1 - y0, alto), mat)
    caja(pref + "_Zocalo", ((x0 + x1) / 2.0, (y0 + y1) / 2.0, 0.6),
         (x1 - x0 + 0.1, y1 - y0 + 0.1, 1.2), mat)
    ax = x1 - x0
    ay = y1 - y0
    if ax > ay:
        paso = (ax - 1.0) / (n - 1)
        for k in range(n):
            c = x0 + 0.5 + k * paso
            if c < sin0 or c > sin1:
                caja(pref + "_Alm_" + str(k), (c, (y0 + y1) / 2.0, alto + 0.34),
                     (0.78, ay + 0.18, 0.68), mat)
                caja(pref + "_Alc_" + str(k), (c, (y0 + y1) / 2.0, alto + 0.74),
                     (0.58, ay + 0.08, 0.13), mat)
    else:
        paso = (ay - 1.0) / (n - 1)
        for k in range(n):
            c = y0 + 0.5 + k * paso
            if c < sin0 or c > sin1:
                caja(pref + "_Alm_" + str(k), ((x0 + x1) / 2.0, c, alto + 0.34),
                     (ax + 0.18, 0.78, 0.68), mat)
                caja(pref + "_Alc_" + str(k), ((x0 + x1) / 2.0, c, alto + 0.74),
                     (ax + 0.08, 0.58, 0.13), mat)

# Frente del compas sobre la plaza: almenado de punta a punta, con el hueco
# de la portada de la iglesia. La iglesia asoma por detras.
PC = -46.5      # puerta de la muralla, en el eje del primer patio
muro_almenado("SC_Muralla_Sur_O", -98.0, PC - 2.0, TY - 0.3, TY + 0.3, H_MUR, 33, m_cal)
muro_almenado("SC_Muralla_Sur_E", PC + 2.0, 33.0, TY - 0.3, TY + 0.3, H_MUR, 55, m_cal, 17.4, 24.6)
muro_almenado("SC_Muralla_Oeste", -98.6, -98.0, TY - 0.3, 74.0, H_MUR, 50, m_cal)

# --- Segunda puerta del compas: entra al primer patio, que enlaza con el segundo ---
for sg in [-1, 1]:
    caja("SC_Puerta_Jamba_" + str(sg), (PC + sg * 1.6, TY, 3.1), (0.8, 0.72, 6.2), m_cal)
hueco_arco("SC_Puerta_Arco", PC, TY, 0.0, 0.0, 0.0, 3.1, 2.4, 0.72, 6.2, m_cal, tipo=0, pasos=15)
rosca("SC_Puerta_Rosca", PC, TY - 0.44, 3.1, 2.4, 0.26, 0.42, m_ladrillo_claro, n=13)
caja("SC_Puerta_Cornisa", (PC, TY, 6.42), (4.5, 0.98, 0.34), m_cal)
for k in range(3):
    caja("SC_Puerta_Almena_" + str(k), (PC - 1.3 + k * 1.3, TY, 6.95), (0.8, 0.8, 0.72), m_cal)
# Hojas de madera con sus tablas
vano_arco("SC_Puerta_Hoja", PC, TY - 0.3, 0.0, 0.0, 0.0, 3.1, 2.3, 0.14, 3.1, m_madera, tipo=0, pasos=11)
for k in range(6):
    caja("SC_Puerta_Tabla_" + str(k), (PC - 0.95 + k * 0.38, TY - 0.38, 1.6), (0.3, 0.05, 3.1), m_madera)
caja("SC_Puerta_Umbral", (PC, TY, 0.09), (3.0, 1.6, 0.22), m_piedra)

# --- Portada de la iglesia en la muralla de la plaza ---
PX = 21.0
for sg in [-1, 1]:
    caja("SC_Portada_Jamba_" + str(sg), (PX + sg * 2.0, TY - 0.12, 3.5), (1.4, 0.95, 7.0), m_cal)
    caja("SC_Portada_Resalto_" + str(sg), (PX + sg * 1.55, TY - 0.44, 2.4), (0.5, 0.32, 4.8), m_cal)
hueco_arco("SC_Portada_Arco", PX, TY - 0.12, 0.0, 0.0, 0.0, 3.5, 2.6, 0.95, 7.0, m_cal, tipo=0, pasos=15)
caja("SC_Portada_Friso", (PX, TY - 0.2, 7.2), (6.0, 1.1, 0.42), m_cal)
caja("SC_Portada_Cornisa", (PX, TY - 0.3, 7.58), (6.6, 1.3, 0.3), m_cal)
# Hornacina con fronton y cruz encima
caja("SC_Portada_Atico", (PX, TY - 0.12, 8.5), (2.8, 0.75, 1.5), m_cal)
for sg in [-1, 1]:
    caja("SC_Portada_Fronton_" + str(sg), (PX + sg * 0.75, TY - 0.12, 9.42), (1.75, 0.8, 0.3), m_cal, rot=(0, -sg * 0.52, 0))
    caja("SC_Portada_Voluta_" + str(sg), (PX + sg * 1.95, TY - 0.12, 8.3), (1.2, 0.6, 0.45), m_cal, rot=(0, sg * 0.5, 0))
caja("SC_Portada_Hornacina", (PX, TY - 0.42, 8.5), (1.0, 0.22, 1.1), m_hueco)
cilindro("SC_Portada_Cruz_Poste", (PX, TY - 0.12, 10.2), 0.07, 1.1, m_piedra, vertices=6)
caja("SC_Portada_Cruz_Brazo", (PX, TY - 0.12, 10.45), (0.08, 0.08, 0.6), m_piedra, rot=(0, 1.5708, 0))
# Hojas de madera con postigo y gradas de piedra
vano_arco("SC_Portada_Hoja", PX, TY - 0.56, 0.0, 0.0, 0.0, 3.5, 2.5, 0.16, 3.5, m_madera, tipo=0, pasos=12)
for k in range(7):
    caja("SC_Portada_Tabla_" + str(k), (PX - 1.08 + k * 0.36, TY - 0.64, 1.75), (0.28, 0.06, 3.5), m_madera)
caja("SC_Portada_Postigo", (PX - 0.6, TY - 0.68, 1.3), (0.9, 0.05, 2.1), m_madera)
caja("SC_Portada_Clavo", (PX, TY - 0.68, 2.6), (2.2, 0.05, 0.1), m_hierro)
for k in range(2):
    caja("SC_Portada_Grada_" + str(k), (PX, TY - 1.05 - k * 0.5, 0.2 - k * 0.1), (5.0 + k * 0.7, 1.0, 0.4), m_piedra)

# ==========================================
# 7. CLAUSTRO DE LAS MADRES
# ==========================================
CLX = -12.0     # centro del patio
CLY = 33.0
HP = 17.0       # semilado del patio (34,27 x 34,66 m segun la fuente)
GAL = 3.2       # fondo de la galeria
NB = 7          # arcos de la galeria baja por lado
PASO_B = (2 * HP) / NB
SPAN_B = 3.35   # luz del arco bajo
IMP_B = 3.5     # linea de imposta
Z_MURO_B = 6.9  # coronacion del muro bajo
Z_CANES = 6.55
Z_PLINTO = 7.35
NA = 11         # arcos de la logia alta por lado
PASO_A = (2 * HP) / NA
SPAN_A = 2.30
Z_CAP = 9.75    # capiteles
Z_ENTAB = 11.1
Z_ALERO = 11.9
Z_CUMBRE = 13.5

def galeria(pref, ox, oy, rz, alta):
    # Suelo y muro de fondo de la galeria
    cajal(pref + "_Suelo", ox, oy, rz, 0.0, GAL / 2.0 + 0.1, 0.18, (2 * HP + 2.0, GAL + 0.4, 0.36), m_piedra)
    cajal(pref + "_Fondo", ox, oy, rz, 0.0, GAL + 0.55, 6.6, (2 * HP + 2.0, 1.1, 13.2), m_cal)
    cajal(pref + "_Techo", ox, oy, rz, 0.0, 2.15, 6.5, (2 * HP + 1.0, 2.5, 0.5), m_hueco)
    cajal(pref + "_Sombra", ox, oy, rz, 0.0, GAL * 0.75, 3.1, (2 * HP, GAL * 0.5, 6.2), m_hueco)

    # Cara exterior del muro de fondo: no puede ser un paredon liso
    cajal(pref + "_Fondo_Imposta", ox, oy, rz, 0.0, GAL + 1.1, 7.1, (2 * HP + 2.0, 0.22, 0.4), m_cal)
    cajal(pref + "_Fondo_Cornisa", ox, oy, rz, 0.0, GAL + 1.1, 12.9, (2 * HP + 2.3, 0.45, 0.5), m_cal)
    for k in range(9):
        u = -HP + 1.7 + k * (2 * HP - 3.4) / 8.0
        cajal(pref + "_Fondo_VentB_" + str(k), ox, oy, rz, u, GAL + 1.1, 4.4, (1.0, 0.22, 1.7), m_hueco)
        cajal(pref + "_Fondo_VentA_" + str(k), ox, oy, rz, u, GAL + 1.1, 10.1, (1.0, 0.22, 1.6), m_hueco)

    # Arqueria baja: pilares, arcos apuntados y alfiz
    for k in range(NB + 1):
        u = -HP + k * PASO_B
        ancho = PASO_B - SPAN_B
        if k == 0:
            u = -HP - 0.5
            ancho = PASO_B - SPAN_B + 1.0
        if k == NB:
            u = HP + 0.5
            ancho = PASO_B - SPAN_B + 1.0
        cajal(pref + "_Pilar_" + str(k), ox, oy, rz, u, 0.42, Z_MURO_B / 2.0, (ancho, 0.85, Z_MURO_B), m_cal)
    for k in range(NB):
        u = -HP + (k + 0.5) * PASO_B
        cajal(pref + "_Antepecho_" + str(k), ox, oy, rz, u, 0.42, IMP_B / 2.0, (SPAN_B + 0.05, 0.85, IMP_B), m_hueco)
        hueco_arco(pref + "_Arco_" + str(k), ox, oy, rz, u, 0.42, IMP_B, SPAN_B, 0.85, Z_MURO_B, m_cal, tipo=1, pasos=10)
        # Alfiz: jambas y dintel resaltados sobre el muro
        for s in [-1, 1]:
            cajal(pref + "_Alfiz_J_" + str(k) + "_" + str(s), ox, oy, rz, u + s * (SPAN_B / 2.0 + 0.33), -0.08, 3.15,
                  (0.66, 0.22, 6.3), m_cal)
        cajal(pref + "_Alfiz_D_" + str(k), ox, oy, rz, u, -0.08, 6.1, (SPAN_B + 1.32, 0.22, 0.4), m_cal)

    # Canecillos y plinto de la planta alta
    ncan = 30
    for k in range(ncan):
        u = -HP - 0.4 + (k + 0.5) * (2 * HP + 0.8) / ncan
        cajal(pref + "_Cane_" + str(k), ox, oy, rz, u, -0.22, Z_CANES, (0.34, 0.75, 0.3), m_cal)
    cajal(pref + "_Imposta", ox, oy, rz, 0.0, 0.3, Z_MURO_B + 0.22, (2 * HP + 1.2, 1.0, 0.44), m_cal)
    cajal(pref + "_Plinto", ox, oy, rz, 0.0, 0.42, Z_PLINTO - 0.22, (2 * HP + 1.0, 0.9, 0.9), m_cal)

    if alta:
        # Logia alta: once arcos de medio punto sobre columnas
        cajal(pref + "_Alta_Sombra", ox, oy, rz, 0.0, GAL * 0.72, (Z_PLINTO + Z_ENTAB) / 2.0,
              (2 * HP, GAL * 0.55, Z_ENTAB - Z_PLINTO), m_hueco)
        for k in range(NA + 1):
            u = -HP + k * PASO_A
            if k == 0:
                u = -HP - 0.3
            if k == NA:
                u = HP + 0.3
            if k == 0 or k == NA:
                cajal(pref + "_Alta_Pilar_" + str(k), ox, oy, rz, u, 0.35,
                      (Z_PLINTO + Z_CAP) / 2.0, (1.1, 0.75, Z_CAP - Z_PLINTO), m_cal)
            else:
                pc = lw(ox, oy, rz, u, 0.35)
                cilindro(pref + "_Columna_" + str(k), (pc[0], pc[1], (Z_PLINTO + Z_CAP) / 2.0 + 0.1),
                         0.145, Z_CAP - Z_PLINTO - 0.2, m_piedra, vertices=10)
                cajal(pref + "_Capitel_" + str(k), ox, oy, rz, u, 0.35, Z_CAP - 0.12, (0.42, 0.42, 0.26), m_piedra)
                cajal(pref + "_Basa_" + str(k), ox, oy, rz, u, 0.35, Z_PLINTO + 0.12, (0.42, 0.42, 0.24), m_piedra)
        for k in range(NA):
            u = -HP + (k + 0.5) * PASO_A
            hueco_arco(pref + "_ArcoAlto_" + str(k), ox, oy, rz, u, 0.3, Z_CAP, SPAN_A, 0.6, Z_ENTAB, m_cal, tipo=0, pasos=7)
    else:
        # Lados sin arqueria alta: muro liso con ventanitas
        cajal(pref + "_Alta_Muro", ox, oy, rz, 0.0, 0.35, (Z_PLINTO + Z_ENTAB) / 2.0,
              (2 * HP + 1.0, 0.75, Z_ENTAB - Z_PLINTO), m_cal)
        for k in range(5):
            u = -HP + 2.5 + k * (2 * HP - 5.0) / 4.0
            cajal(pref + "_Alta_Vent_" + str(k), ox, oy, rz, u, 0.05, 9.2, (0.95, 0.3, 1.5), m_hueco)

    # Entablamento, dentellones y tejado a un agua
    cajal(pref + "_Entablamento", ox, oy, rz, 0.0, 0.3, Z_ENTAB + 0.28, (2 * HP + 1.2, 1.0, 0.56), m_cal)
    ndent = 44
    for k in range(ndent):
        u = -HP - 0.5 + (k + 0.5) * (2 * HP + 1.0) / ndent
        cajal(pref + "_Dentellon_" + str(k), ox, oy, rz, u, -0.3, Z_ENTAB + 0.75, (0.26, 0.5, 0.3), m_cal)
    faldon_local(pref + "_Tejado", ox, oy, rz, 0.0, -0.55, GAL + 1.3, Z_ALERO, Z_CUMBRE, 2 * HP + 9.4, m_teja)

galeria("SC_Cl_Sur", CLX, CLY - HP, math.pi, False)
galeria("SC_Cl_Norte", CLX, CLY + HP, 0.0, True)
galeria("SC_Cl_Oeste", CLX - HP, CLY, math.pi / 2.0, False)
galeria("SC_Cl_Este", CLX + HP, CLY, -math.pi / 2.0, True)

# Esquinas del claustro: machones que cierran las cuatro galerias
for sx in [-1, 1]:
    for sy in [-1, 1]:
        caja("SC_Cl_Esquina_" + str(sx) + "_" + str(sy), (CLX + sx * (HP + 2.2), CLY + sy * (HP + 2.2), 5.6),
             (4.8, 4.8, 11.2), m_cal)
        caja("SC_Cl_Esquina_Cor_" + str(sx) + "_" + str(sy), (CLX + sx * (HP + 2.2), CLY + sy * (HP + 2.2), 11.4),
             (5.2, 5.2, 0.45), m_cal)

# --- Patio: albero, andenes de ladrillo, brocal de pozo, humilladero y platanos
caja("SC_Patio_Suelo", (CLX, CLY, 0.02), (2 * HP, 2 * HP, 0.1), m_albero)
for sg in [-1, 1]:
    caja("SC_Patio_Anden_X_" + str(sg), (CLX, CLY + sg * (HP - 1.3), 0.12), (2 * HP, 2.4, 0.16), m_rojizo)
    caja("SC_Patio_Anden_Y_" + str(sg), (CLX + sg * (HP - 1.3), CLY, 0.12), (2.4, 2 * HP, 0.16), m_rojizo)
caja("SC_Patio_Cruz_X", (CLX, CLY, 0.12), (2 * HP - 2.6, 1.8, 0.16), m_rojizo)
caja("SC_Patio_Cruz_Y", (CLX, CLY, 0.12), (1.8, 2 * HP - 2.6, 0.16), m_rojizo)

# Brocal de pozo octogonal con azulejos (el de la foto, delante de la galeria sur)
BPX = CLX - 3.4
BPY = CLY - HP + 2.6
cilindro("SC_Brocal", (BPX, BPY, 0.55), 0.78, 1.1, m_piedra, vertices=8, rot=(0, 0, math.pi / 8.0))
cilindro("SC_Brocal_Borde", (BPX, BPY, 1.15), 0.86, 0.14, m_piedra, vertices=8, rot=(0, 0, math.pi / 8.0))
cilindro("SC_Brocal_Boca", (BPX, BPY, 1.18), 0.5, 0.12, m_hueco, vertices=8, rot=(0, 0, math.pi / 8.0))

# Humilladero: hornacina con cruz entre dos arcos de la galeria sur
HHX = CLX - 7.2
HHY = CLY - HP + 0.5
caja("SC_Humilladero_Cuerpo", (HHX, HHY, 1.6), (1.9, 0.55, 3.2), m_cal)
caja("SC_Humilladero_Hueco", (HHX, HHY - 0.3, 1.9), (1.1, 0.25, 2.0), m_hueco)
caja("SC_Humilladero_Cornisa", (HHX, HHY - 0.1, 3.3), (2.2, 0.75, 0.25), m_cal)
cilindro("SC_Humilladero_Cruz_P", (HHX, HHY - 0.1, 3.95), 0.045, 1.1, m_hierro, vertices=6)
caja("SC_Humilladero_Cruz_B", (HHX, HHY - 0.1, 4.2), (0.65, 0.07, 0.07), m_hierro)

# Platanos del patio
def platano(nombre, x, y, alto=4.6):
    cilindro(nombre + "_Tronco", (x, y, alto / 2.0), 0.22, alto, m_tronco, vertices=8)
    for k in range(9):
        a = math.radians(k * 40.0)
        caja(nombre + "_Hoja_" + str(k), (x + 1.6 * math.cos(a), y + 1.6 * math.sin(a), alto + 0.6),
             (3.6, 1.0, 0.12), m_verde, rot=(0, -0.38, a))

platano("SC_Platano_1", CLX - 6.5, CLY - 6.5, 5.4)
platano("SC_Platano_2", CLX + 6.0, CLY - 6.8, 4.8)
platano("SC_Platano_3", CLX + 6.8, CLY + 6.5, 5.2)
platano("SC_Platano_4", CLX - 6.2, CLY + 6.8, 4.6)
for k in range(8):
    a = math.radians(22.5 + k * 45.0)
    esfera("SC_Patio_Arbusto_" + str(k), (CLX + 9.6 * math.cos(a), CLY + 9.6 * math.sin(a), 0.75),
           0.8, m_verde, escala=(1.0, 1.0, 0.85))

# ==========================================
# 8. PABELLON DE DORMITORIOS (norte) Y REFECTORIO
# ==========================================
DX0, DX1 = -38.0, 31.0
DY0, DY1 = 51.0, 60.0
caja("SC_Dormitorios", ((DX0 + DX1) / 2.0, (DY0 + DY1) / 2.0, 6.0), (DX1 - DX0, DY1 - DY0, 12.0), m_cal)
caja("SC_Dorm_Imposta", ((DX0 + DX1) / 2.0, DY0 - 0.1, 7.3), (DX1 - DX0, 0.4, 0.35), m_cal)
tejado_x("SC_Dorm_Tejado", DX0, DX1, DY0, DY1, 12.0, 2.3, m_teja, volado=0.8)
for k in range(13):
    x = DX0 + 2.6 + k * (DX1 - DX0 - 5.2) / 12.0
    caja("SC_Dorm_Vent_B_" + str(k), (x, DY0 - 0.05, 4.2), (1.15, 0.35, 1.9), m_hueco)
    caja("SC_Dorm_Vent_A_" + str(k), (x, DY0 - 0.05, 9.4), (1.15, 0.35, 1.7), m_hueco)
    for j in range(3):
        caja("SC_Dorm_Reja_" + str(k) + "_" + str(j), (x - 0.35 + j * 0.35, DY0 - 0.22, 4.2), (0.05, 0.05, 1.8), m_hierro)

# Refectorio: nave larga pegada al claustro por poniente
RX0, RX1 = -37.0, -25.0
RY0, RY1 = 14.0, 50.0
caja("SC_Refectorio", ((RX0 + RX1) / 2.0, (RY0 + RY1) / 2.0, 5.1), (RX1 - RX0, RY1 - RY0, 10.2), m_cal)
tejado_x("SC_Refect_Tejado", RX0, RX1, RY0, RY1, 10.2, 2.1, m_rojizo, volado=0.7)

# ==========================================
# 9. CLAUSTRILLO MUDEJAR Y ENFERMERIA (poniente)
# ==========================================
def galeria_chica(pref, ox, oy, rz, largo, n, fondo, imp, z_muro, z_alero,
                  herradura, mat_arco, mat_muro, paso_u=999.0):
    # Galeria de una sola planta: machones de ladrillo, arcos de ladrillo y
    # colgadizo de teja que vierte al patio (los dos patios chicos del convento).
    paso = largo / n
    for k in range(n + 1):
        u = -largo / 2.0 + k * paso
        cajal(pref + "_Machon_" + str(k), ox, oy, rz, u, 0.0, z_muro / 2.0,
              (0.55, 0.78, z_muro), mat_arco)
        cajal(pref + "_Imposta_" + str(k), ox, oy, rz, u, 0.0, imp + 0.09,
              (0.74, 0.88, 0.16), mat_arco)
    for k in range(n):
        u = -largo / 2.0 + (k + 0.5) * paso
        if herradura == 1:
            arco_herradura(pref + "_Arco_" + str(k), ox, oy, rz, u, 0.0, imp + 0.18,
                           paso - 0.55, 0.78, z_muro, mat_arco, pasos=12)
            rosca_local(pref + "_Rosca_" + str(k), ox, oy, rz, u, -0.40, imp + 0.18,
                        paso - 0.55, 0.26, 0.42, mat_arco, n=13, herradura=1)
        else:
            hueco_arco(pref + "_Arco_" + str(k), ox, oy, rz, u, 0.0, imp + 0.18,
                       paso - 0.55, 0.78, z_muro, mat_arco, tipo=0, pasos=11, fuera=1)
            rosca_local(pref + "_Rosca_" + str(k), ox, oy, rz, u, -0.40, imp + 0.18,
                        paso - 0.55, 0.26, 0.42, mat_arco, n=10, herradura=0)
    cajal(pref + "_Solado", ox, oy, rz, 0.0, fondo / 2.0 + 0.3, 0.12,
          (largo + 0.6, fondo + 0.7, 0.24), m_rojizo)
    if paso_u > 90.0:
        cajal(pref + "_Fondo", ox, oy, rz, 0.0, fondo + 0.3, z_alero / 2.0,
              (largo + 2.0 * fondo + 1.4, 0.6, z_alero), mat_muro)
    else:
        # Muro del fondo con el hueco de paso al zaguan que une los dos patios
        lado = (largo + 2.0 * fondo + 1.4 - 2.6) / 2.0
        for sg in [-1, 1]:
            cajal(pref + "_Fondo" + str(sg), ox, oy, rz, paso_u + sg * (1.3 + lado / 2.0),
                  fondo + 0.3, z_alero / 2.0, (lado, 0.6, z_alero), mat_muro)
        hueco_arco(pref + "_FondoArco", ox, oy, rz, paso_u, fondo + 0.3, 2.9, 2.6, 0.6,
                   z_alero, mat_muro, tipo=0, pasos=12)
    cajal(pref + "_Cornisa", ox, oy, rz, 0.0, 0.1, z_muro + 0.17, (largo + 1.4, 1.1, 0.32), mat_arco)
    faldon_local(pref + "_Tejado", ox, oy, rz, 0.0, -0.6, fondo + 0.95,
                 z_muro + 0.5, z_alero + 0.45, largo + 2.0 * fondo + 1.8, m_teja)


def patio_chico(pref, cx, cy, hx, hy, fondo, nx, ny, herradura,
                mat_arco, mat_muro, suelo, imp=2.85, z_muro=5.3, z_alero=6.9,
                paso_sur=999.0, paso_norte=999.0, paso_oeste=999.0, paso_este=999.0):
    galeria_chica(pref + "_S", cx, cy - hy, math.pi, 2.0 * hx, nx, fondo, imp,
                  z_muro, z_alero, herradura, mat_arco, mat_muro, paso_sur)
    galeria_chica(pref + "_N", cx, cy + hy, 0.0, 2.0 * hx, nx, fondo, imp,
                  z_muro, z_alero, herradura, mat_arco, mat_muro, paso_norte)
    galeria_chica(pref + "_O", cx - hx, cy, math.pi / 2.0, 2.0 * hy, ny, fondo, imp,
                  z_muro, z_alero, herradura, mat_arco, mat_muro, paso_oeste)
    galeria_chica(pref + "_E", cx + hx, cy, -math.pi / 2.0, 2.0 * hy, ny, fondo, imp,
                  z_muro, z_alero, herradura, mat_arco, mat_muro, paso_este)
    caja(pref + "_Suelo", (cx, cy, 0.09), (2.0 * hx + 1.5, 2.0 * hy + 1.5, 0.22), suelo)


# --- Primer patio (puntos azules): arcos de medio punto, empedrado y maceton ---
P2X = -46.5
P2Y = 8.2
patio_chico("SC_Pat2", P2X, P2Y, 3.15, 6.45, 2.8, 2, 4, 0, m_ladrillo_claro, m_cal, m_albero,
            paso_sur=0.0, paso_norte=0.0)
caja("SC_Pat2_Peana", (P2X, P2Y, 0.26), (1.35, 1.35, 0.34), m_piedra, rot=(0, 0, 0.52))
cono("SC_Pat2_Maceton", (P2X, P2Y, 0.78), 0.5, 0.33, 0.7, m_rojizo, vertices=14)
esfera("SC_Pat2_Flores", (P2X, P2Y, 1.2), 0.44, m_verde, escala=(1.0, 1.0, 0.55), segmentos=8, anillos=5)
for k in range(3):
    esfera("SC_Pat2_Flor_" + str(k), (P2X - 0.3 + k * 0.3, P2Y - 0.12 + k * 0.12, 1.38),
           0.1, m_rosa_b, segmentos=6, anillos=4)
for sx in [-1, 1]:
    for sy in [-1, 1]:
        nb = str(sx) + str(sy)
        cono("SC_Pat2_Tiesto_" + nb, (P2X + sx * 2.4, P2Y + sy * 5.0, 0.32), 0.3, 0.2, 0.52, m_rojizo, vertices=10)
        for j in range(6):
            ang = math.pi * 2.0 * j / 6.0
            caja("SC_Pat2_Palma_" + nb + "_" + str(j),
                 (P2X + sx * 2.4 + 0.30 * math.cos(ang), P2Y + sy * 5.0 + 0.30 * math.sin(ang), 0.85),
                 (0.78, 0.1, 0.05), m_verde, rot=(0.0, -0.62, ang))

# --- Segundo patio (puntos rojos): el claustrillo, con su diseno original ---
QX = -48.0
QY = 30.65
patio_chico("SC_Qll", QX, QY, 3.3, 6.65, 2.9, 2, 4, 1, m_ladrillo_claro, m_ladrillo_claro, m_rojizo,
            paso_sur=0.0)
for sy in [-1, 1]:
    caja("SC_Qll_Cuadro_" + str(sy), (QX, QY + sy * 3.2, 0.24), (5.4, 4.6, 0.14), m_tierra)
    for k in range(3):
        rx = QX - 1.7 + k * 1.7
        for j in range(2):
            ry = QY + sy * 3.2 - 1.05 + j * 2.1
            nb = str(sy) + str(k) + str(j)
            cilindro("SC_Qll_Rosal_" + nb, (rx, ry, 0.5), 0.045, 0.6, m_verde, vertices=5)
            esfera("SC_Qll_Mata_" + nb, (rx, ry, 1.0), 0.42, m_verde,
                   escala=(1.0, 1.0, 1.15), segmentos=7, anillos=5)
            mr = m_rosa_a
            if (k + j) == 1:
                mr = m_rosa_b
            esfera("SC_Qll_Flor_" + nb, (rx, ry, 1.34), 0.14, mr, segmentos=6, anillos=4)

# --- Zaguanes: de la puerta al primer patio y del primer patio al segundo ---
def zaguan(pref, eje, fijo, a0, a1, ancho, alto):
    # Paso cubierto entre dos sitios. eje 0 = corre en Y (x = fijo);
    # eje 1 = corre en X (y = fijo). a0/a1 son los extremos sobre ese eje.
    largo = a1 - a0
    cen = (a0 + a1) / 2.0
    if eje == 0:
        for sg in [-1, 1]:
            caja(pref + "_Muro_" + str(sg), (fijo + sg * (ancho / 2.0 + 0.3), cen, alto / 2.0),
                 (0.6, largo, alto), m_cal)
        caja(pref + "_Techo", (fijo, cen, alto + 0.22), (ancho + 1.4, largo, 0.44), m_cal)
        caja(pref + "_Solado", (fijo, cen, 0.1), (ancho, largo, 0.2), m_rojizo)
        caja(pref + "_Sombra", (fijo, cen, alto / 2.0), (ancho, largo - 0.3, alto - 0.3), m_hueco)
        tejado_x(pref + "_Tejado", fijo - ancho / 2.0 - 0.6, fijo + ancho / 2.0 + 0.6,
                 a0, a1, alto + 0.44, 0.9, m_teja, volado=0.5)
    else:
        for sg in [-1, 1]:
            caja(pref + "_Muro_" + str(sg), (cen, fijo + sg * (ancho / 2.0 + 0.3), alto / 2.0),
                 (largo, 0.6, alto), m_cal)
        caja(pref + "_Techo", (cen, fijo, alto + 0.22), (largo, ancho + 1.4, 0.44), m_cal)
        caja(pref + "_Solado", (cen, fijo, 0.1), (largo, ancho, 0.2), m_rojizo)
        caja(pref + "_Sombra", (cen, fijo, alto / 2.0), (largo - 0.3, ancho, alto - 0.3), m_hueco)
        faldon_y(pref + "_Tejado", cen, largo + 1.2, fijo - ancho / 2.0 - 0.6,
                 fijo + ancho / 2.0 + 0.6, alto + 0.44, alto + 1.1, m_teja)

zaguan("SC_Zaguan_1", 0, -47.2, P2Y + 9.95, QY - 10.25, 2.4, 4.2)

# --- Enfermeria renacentista, asomada al jardin de poniente ---
EFX0, EFX1 = -43.0, -31.0
EFY0, EFY1 = 52.0, 64.0
caja("SC_Enfermeria", ((EFX0 + EFX1) / 2.0, (EFY0 + EFY1) / 2.0, 4.8), (EFX1 - EFX0, EFY1 - EFY0, 9.6), m_cal)
tejado_x("SC_Enfermeria_Tejado", EFX0, EFX1, EFY0, EFY1, 9.6, 1.9, m_teja, volado=0.7)
for k in range(4):
    x = EFX0 + 1.6 + k * 2.8
    cilindro("SC_Enf_Columna_" + str(k), (x, EFY0 - 0.25, 1.75), 0.14, 3.5, m_piedra, vertices=10)
    vano_arco("SC_Enf_Arco_" + str(k), x + 1.45, EFY0 - 0.12, 0.0, 0.0, 0.0, 3.5, 2.1, 0.5, 3.5, m_hueco, tipo=0, pasos=8)
    vano_arco("SC_Enf_ArcoAlto_" + str(k), x + 1.45, EFY0 - 0.12, 0.0, 0.0, 0.0, 7.8, 2.1, 0.5, 2.4, m_hueco, tipo=0, pasos=8)



# --- Edificio del jardin de poniente (el del circulo rojo grande) ---
GBX0, GBX1 = -92.0, -60.0
GBY0, GBY1 = 20.0, 43.0
caja("SC_Casa_Jardin", ((GBX0 + GBX1) / 2.0, (GBY0 + GBY1) / 2.0, 4.9), (GBX1 - GBX0, GBY1 - GBY0, 9.8), m_cal)
caja("SC_Casa_Jardin_Imposta", ((GBX0 + GBX1) / 2.0, (GBY0 + GBY1) / 2.0, 5.1), (GBX1 - GBX0 + 0.4, GBY1 - GBY0 + 0.4, 0.3), m_cal)
faldon_y("SC_Casa_Jardin_Tej_S", (GBX0 + GBX1) / 2.0, GBX1 - GBX0 + 1.4, GBY0 - 0.7, (GBY0 + GBY1) / 2.0, 9.8, 12.0, m_teja)
faldon_y("SC_Casa_Jardin_Tej_N", (GBX0 + GBX1) / 2.0, GBX1 - GBX0 + 1.4, GBY1 + 0.7, (GBY0 + GBY1) / 2.0, 9.8, 12.0, m_teja)
for k in range(7):
    xv = GBX0 + 2.6 + k * (GBX1 - GBX0 - 5.2) / 6.0
    caja("SC_Casa_Jardin_VB_" + str(k), (xv, GBY0 - 0.08, 3.3), (1.1, 0.3, 1.8), m_hueco)
    caja("SC_Casa_Jardin_VA_" + str(k), (xv, GBY0 - 0.08, 7.3), (1.1, 0.3, 1.6), m_hueco)
    caja("SC_Casa_Jardin_VN_" + str(k), (xv, GBY1 + 0.08, 3.3), (1.1, 0.3, 1.8), m_hueco)
vano_arco("SC_Casa_Jardin_Puerta", GBX0 + 16.0, GBY0 - 0.12, 0.0, 0.0, 0.0, 3.0, 1.8, 0.4, 3.0, m_madera, tipo=0, pasos=9)

# ==========================================
# 9a. CUERPO CUBIERTO DELANTE DE LA ESPADANA
# ==========================================
# No es un patio: es una crujia cubierta a los pies de la iglesia, que repite
# en bajo su seccion de tres naves (asi se ve en las vistas de Google Earth).
CBX0, CBX1 = -22.0, 0.0
CBL = CBX1 - CBX0
caja("SC_Cubierta_Central", ((CBX0 + CBX1) / 2.0, (NY0 + NY1) / 2.0, 5.3), (CBL, NY1 - NY0, 10.6), m_cal)
caja("SC_Cubierta_Sur", ((CBX0 + CBX1) / 2.0, (IY0 + NY0) / 2.0, 4.1), (CBL, NY0 - IY0, 8.2), m_cal)
caja("SC_Cubierta_Norte", ((CBX0 + CBX1) / 2.0, (NY1 + IY1) / 2.0, 4.1), (CBL, IY1 - NY1, 8.2), m_cal)
tejado_x("SC_Cubierta_Tejado", CBX0, CBX1, NY0, NY1, 10.6, 2.2, m_teja, volado=0.7)
faldon_y("SC_Cubierta_Fald_S", (CBX0 + CBX1) / 2.0, CBL + 1.1, IY0 - 0.6, NY0 + 0.2, 8.2, 10.2, m_teja)
faldon_y("SC_Cubierta_Fald_N", (CBX0 + CBX1) / 2.0, CBL + 1.1, IY1 + 0.6, NY1 - 0.2, 8.2, 10.2, m_teja)
caja("SC_Cubierta_Cornisa_S", ((CBX0 + CBX1) / 2.0, IY0 - 0.1, 8.35), (CBL + 0.5, 0.5, 0.3), m_cal)
caja("SC_Cubierta_Cornisa_N", ((CBX0 + CBX1) / 2.0, IY1 + 0.1, 8.35), (CBL + 0.5, 0.5, 0.3), m_cal)
# Arcos ciegos sobre la plaza, como los de la foto
for k in range(4):
    xa = CBX0 + 2.8 + k * 5.0
    vano_arco("SC_Cubierta_Arco_" + str(k), xa, IY0 - 0.12, 0.0, 0.0, 0.0, 4.6, 2.4, 0.4, 2.4, m_hueco, tipo=0, pasos=9)
    rosca("SC_Cubierta_Rosca_" + str(k), xa, IY0 - 0.3, 4.6, 2.4, 0.3, 0.4, m_ladrillo_claro, n=11)
# Puerta a la iglesia por el frente de poniente de esta crujia
vano_arco("SC_Puerta_Igl_O", CBX0 + 0.16, 8.8, math.pi / 2.0, 0.0, 0.0, 3.3, 2.3, 0.42, 3.3, m_madera, tipo=0, pasos=11)
rosca_local("SC_Puerta_Igl_Rosca", CBX0 - 0.12, 8.8, math.pi / 2.0, 0.0, 0.0, 3.3, 2.3, 0.3, 0.45, m_ladrillo_claro, n=13)
for sg in [-1, 1]:
    cajal("SC_Puerta_Igl_Jamba_" + str(sg), CBX0 - 0.2, 8.8, math.pi / 2.0, sg * 1.8, 0.0, 3.0, (0.9, 0.24, 6.0), m_cal)
cajal("SC_Puerta_Igl_Dintel", CBX0 - 0.2, 8.8, math.pi / 2.0, 0.0, 0.0, 6.15, (4.5, 0.3, 0.4), m_cal)
for k in range(6):
    cajal("SC_Puerta_Igl_Tabla_" + str(k), CBX0 - 0.3, 8.8, math.pi / 2.0, -0.95 + k * 0.38, 0.0, 1.65, (0.3, 0.06, 3.3), m_madera)
caja("SC_Puerta_Igl_Grada", (CBX0 - 0.9, 8.8, 0.12), (1.6, 3.4, 0.24), m_piedra)

# ==========================================
# 9b. JARDINES DE DENTRO DE LA CERCA
# ==========================================
def pino(nombre, x, y, alto=7.5):
    cilindro(nombre + "_Tronco", (x, y, alto * 0.38), 0.26, alto * 0.76, m_tronco, vertices=8)
    esfera(nombre + "_Copa1", (x, y, alto * 0.86), alto * 0.33, m_verde, escala=(1.0, 1.0, 0.42), segmentos=10, anillos=6)
    esfera(nombre + "_Copa2", (x - 0.7, y + 0.5, alto * 0.74), alto * 0.24, m_verde, escala=(1.0, 1.0, 0.45), segmentos=9, anillos=5)
    esfera(nombre + "_Copa3", (x + 0.8, y - 0.4, alto * 0.78), alto * 0.22, m_verde, escala=(1.0, 1.0, 0.45), segmentos=9, anillos=5)


def jardin(pref, x0, x1, y0, y1, nx, ny, cruz=1):
    # Cuadro ajardinado: albero, cesped, andenes empedrados y setos recortados
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    caja(pref + "_Suelo", (cx, cy, 0.08), (x1 - x0, y1 - y0, 0.2), m_albero)
    caja(pref + "_Cesped", (cx, cy, 0.17), (x1 - x0 - 3.0, y1 - y0 - 3.0, 0.1), m_verde)
    if cruz == 1:
        caja(pref + "_Anden_X", (cx, cy, 0.22), (x1 - x0 - 2.0, 1.9, 0.12), m_losa)
        caja(pref + "_Anden_Y", (cx, cy, 0.22), (1.9, y1 - y0 - 2.0, 0.12), m_losa)
    for sg in [-1, 1]:
        caja(pref + "_Seto_X" + str(sg), (cx, cy + sg * ((y1 - y0) / 2.0 - 1.9), 0.6),
             (x1 - x0 - 4.0, 0.9, 1.0), m_verde)
        caja(pref + "_Seto_Y" + str(sg), (cx + sg * ((x1 - x0) / 2.0 - 1.9), cy, 0.6),
             (0.9, y1 - y0 - 4.0, 1.0), m_verde)


# Jardin largo del norte, entre el pabellon de dormitorios y la cerca
jardin("SC_Jard_N", -39.0, 31.0, 60.5, 73.0, 14, 4, cruz=0)
for k in range(5):
    pino("SC_Jard_N_Pino_" + str(k), -32.0 + k * 15.0, 66.8, 7.4)

# Jardin grande de poniente: toda la zona oeste-noroeste del recinto
jardin("SC_Jard_O", -96.0, -60.0, 46.0, 71.0, 7, 6)
jardin("SC_Jard_SO", -96.0, -58.0, -1.0, 17.0, 7, 4, cruz=0)
for k in range(4):
    pino("SC_Jard_SO_Pino_" + str(k), -90.0 + k * 9.0, 5.0 + (k % 2) * 6.0, 7.0)
for k in range(4):
    pino("SC_Jard_O_Pino_" + str(k), -91.0 + k * 8.5, 52.0 + (k % 2) * 9.0, 8.4)
for k in range(3):
    pino("SC_Jard_O_Pin2_" + str(k), -64.0, 50.0 + k * 7.0, 7.2)
for k in range(4):
    platano("SC_Jard_O_Palma_" + str(k), -78.0, 49.0 + k * 6.0, 4.6)

# Patio ajardinado de levante, detras de la muralla de ladrillo
jardin("SC_Jard_E", 9.0, 32.0, 21.0, 52.0, 5, 8)
for k in range(4):
    pino("SC_Jard_E_Pino_" + str(k), 13.0 + (k % 2) * 11.0, 27.0 + k * 7.5, 6.8)
for k in range(3):
    platano("SC_Jard_E_Palma_" + str(k), 28.5, 27.0 + k * 10.0, 4.2)
cilindro("SC_Jard_E_Brocal", (20.5, 36.5, 0.55), 0.62, 0.9, m_piedra, vertices=12)
cilindro("SC_Jard_E_Boca", (20.5, 36.5, 1.02), 0.42, 0.1, m_hueco, vertices=12)

# ==========================================
# 9c. ZONA ESTE: PLAZA PORTOCARRERO, CERCA DE LADRILLO Y PORTON CON REJA
# ==========================================
EX0, EX1 = 32.6, 33.4     # cerca de ladrillo que cierra el convento por levante
EGY = 34.0                # eje del porton de la reja
EH = 5.4

def cerca_ladrillo(pref, y0, y1, n):
    caja(pref, ((EX0 + EX1) / 2.0, (y0 + y1) / 2.0, EH / 2.0), (EX1 - EX0, y1 - y0, EH), m_ladrillo)
    paso = (y1 - y0 - 1.0) / (n - 1)
    for k in range(n):
        yc = y0 + 0.5 + k * paso
        caja(pref + "_Alm_" + str(k), ((EX0 + EX1) / 2.0, yc, EH + 0.3),
             (EX1 - EX0 + 0.14, 0.82, 0.6), m_ladrillo)
        caja(pref + "_Alc_" + str(k), ((EX0 + EX1) / 2.0, yc, EH + 0.7),
             (EX1 - EX0 + 0.3, 0.6, 0.2), m_ladrillo)

cerca_ladrillo("SC_Cerca_Este_S", 18.6, EGY - 2.2, 10)
cerca_ladrillo("SC_Cerca_Este_N", EGY + 2.2, 74.0, 25)

# --- Porton de medio punto con reja de hierro (el de la plaza Portocarrero) ---
for sg in [-1, 1]:
    caja("SC_Porton_Jamba_" + str(sg), ((EX0 + EX1) / 2.0, EGY + sg * 1.75, 3.7),
         (EX1 - EX0 + 0.5, 0.9, 7.4), m_ladrillo)
hueco_arco("SC_Porton_Arco", (EX0 + EX1) / 2.0, EGY, math.pi / 2.0, 0.0, 0.0, 3.5, 2.6,
           EX1 - EX0 + 0.5, 7.4, m_ladrillo, tipo=0, pasos=15)
caja("SC_Porton_Cornisa", ((EX0 + EX1) / 2.0, EGY, 7.62), (EX1 - EX0 + 1.1, 5.0, 0.36), m_ladrillo)
for k in range(5):
    alt = 0.6
    if k == 2:
        alt = 1.1
    if k == 1 or k == 3:
        alt = 0.85
    caja("SC_Porton_Alm_" + str(k), ((EX0 + EX1) / 2.0, EGY - 1.8 + k * 0.9, 7.8 + alt / 2.0),
         (EX1 - EX0 + 0.5, 0.78, alt), m_ladrillo)
# Reja de hierro
for k in range(11):
    yb = EGY - 1.2 + k * 0.24
    caja("SC_Porton_Barrote_" + str(k), ((EX0 + EX1) / 2.0, yb, 2.2), (0.07, 0.07, 4.4), m_hierro)
caja("SC_Porton_Travesano_1", ((EX0 + EX1) / 2.0, EGY, 0.9), (0.09, 2.6, 0.1), m_hierro)
caja("SC_Porton_Travesano_2", ((EX0 + EX1) / 2.0, EGY, 3.4), (0.09, 2.6, 0.1), m_hierro)
caja("SC_Porton_Sombra", (EX0 - 0.9, EGY, 2.3), (0.4, 2.5, 4.6), m_hueco)

# --- Plaza Portocarrero: empedrado y aparcamiento delante de la cabecera ---
caja("SC_Portocarrero_Suelo", (44.8, 26.0, -0.02), (22.4, 52.0, 0.16), m_losa)
caja("SC_Portocarrero_Atrio", (48.0, 7.0, -0.02), (18.0, 22.0, 0.16), m_losa)
for k in range(12):
    caja("SC_Portocarrero_Linea_" + str(k), (50.6, 2.0 + k * 4.3, 0.07), (8.0, 0.12, 0.06), m_cal)

# ==========================================
# 10. CERCA ALMENADA DEL CONJUNTO
# ==========================================
muro_almenado("SC_Cerca_Norte", -98.6, 33.0, 73.4, 74.0, H_MUR, 86, m_cal)

print("Monasterio de Santa Clara de Moguer v1 generado")
