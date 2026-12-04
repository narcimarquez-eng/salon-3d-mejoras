import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# MOLINO DE VIENTO MANCHEGO-ANDALUZ (el molino de Rosario, Valle de Montemayor)
# ==============================================================================
# Molino de torre encalada con caperuza cónica de madera y cuatro aspas de celosía,
# del tipo que se ve en el sur peninsular: torre troncocónica de mampostería encalada,
# una sola puerta, dos ventanucos y el palo de gobierno saliendo por detrás.
#
# Fuentes: no es un molino concreto con ficha. Las proporciones salen de las medidas
# habituales de los molinos de torre conservados (Consuegra, Vejer de la Frontera):
# torre de 6–8 m de alto y 6–7 m de diámetro en la base, aspas de 6–8 m de radio.
# Todo lo demás (colores, detalle de la celosía) es aproximado y así se dice.
#
# Ejes: X = ancho, Y = profundidad (las aspas miran a Y negativo), Z = altura.
# Pies en Z = 0. Alto total con aspas ~11 m. Medidas en metros.
# Los colores van en valores lineales, como en Blender (el visor los pasa a sRGB).
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.6, bloom=0.05)
bpy.ops.render.set_lighting(intensity=1.3, angle=35)
bpy.ops.render.set_ssao(intensity=1.2)


def material(nombre, color, rugosidad=0.6, metalico=0.0):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metalico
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


def cilindro(nombre, centro, radio, alto, mat, vertices=16, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radio, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def cono(nombre, centro, r1, r2, alto, mat, vertices=16, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def viga(nombre, a, b, grosor, mat):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    dz = b[2] - a[2]
    horiz = math.sqrt(dx * dx + dy * dy)
    largo = math.sqrt(horiz * horiz + dz * dz)
    centro = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2)
    return caja(nombre, centro, (largo, grosor, grosor), mat, rot=(0, -math.atan2(dz, horiz), math.atan2(dy, dx)))


# ==========================================
# 1. MATERIALES (pocos y compartidos)
# ==========================================
m_cal = material("MV_Cal", (0.78, 0.76, 0.70, 1.0), 0.88)            # encalado, casi blanco
m_zocalo = material("MV_Zocalo", (0.17, 0.15, 0.12, 1.0), 0.9)        # zócalo de piedra
m_madera = material("MV_Madera", (0.115, 0.055, 0.022, 1.0), 0.78)    # maderamen de la caperuza y las aspas
m_madera_clara = material("MV_Madera_Clara", (0.26, 0.15, 0.065, 1.0), 0.75)
m_lona = material("MV_Lona", (0.62, 0.58, 0.47, 1.0), 0.92)           # tela de las aspas
m_hierro = material("MV_Hierro", (0.042, 0.042, 0.048, 1.0), 0.45, 0.65)
# Sin textura en la cal: cualquier patrón de piedra se come el encalado y el molino deja de ser
# andaluz (lección del primer intento). La madera sí la lleva.
m_madera.texture = "wood_oak"

# Medidas de la torre
R_BASE = 3.1
R_ALTO = 2.4
H_TORRE = 6.4
Z_EJE = 7.0          # altura del eje de las aspas
R_ASPA = 5.2         # radio del aspa: en un molino de verdad las aspas son más altas que la torre

# ==========================================
# 2. TORRE (troncocónica encalada sobre zócalo de piedra)
# ==========================================
# Sin era ni plataforma: en el juego el molino se apoya en el terreno, y un disco de suelo propio
# se clavaría en la ladera. Solo un zócalo bajo de piedra, que además tapa la junta con el suelo.
cilindro("MV_Zocalo", (0, 0, 0.26), R_BASE + 0.16, 0.52, m_zocalo, vertices=20)
cono("MV_Torre", (0, 0, 0.6 + H_TORRE / 2), R_BASE, R_ALTO, H_TORRE, m_cal, vertices=20)
# Cornisa de remate, donde apoya la caperuza
cilindro("MV_Cornisa", (0, 0, 0.6 + H_TORRE + 0.1), R_ALTO + 0.22, 0.26, m_cal, vertices=20)

# Puerta en Y positivo (la espalda del molino, para que no la tapen las aspas)
caja("MV_Puerta_Hueco", (0, R_BASE - 0.12, 1.65), (1.05, 0.5, 2.1), m_madera)
caja("MV_Puerta_Dintel", (0, R_BASE - 0.05, 2.78), (1.35, 0.42, 0.2), m_madera_clara)

# Dos ventanucos a media altura, en los costados
for sx in [-1, 1]:
    caja("MV_Ventana_" + str(sx), (sx * (R_BASE - 0.55), 0, 4.3), (0.46, 0.46, 0.6), m_madera)

# Cuatro contrafuertes bajos, que es lo que da el aire de molino macizo
for i in range(2):
    a = i * math.pi + math.pi / 2
    caja("MV_Contrafuerte_" + str(i), (math.cos(a) * (R_BASE - 0.1), math.sin(a) * (R_BASE - 0.1), 1.0),
         (0.9, 0.5, 2.0), m_cal, rot=(0, 0, a))

# ==========================================
# 3. CAPERUZA (cono de madera que gira sobre la torre)
# ==========================================
cono("MV_Caperuza", (0, 0, 0.6 + H_TORRE + 0.23 + 1.0), R_ALTO + 0.3, 0.35, 2.0, m_madera, vertices=20)
esfera_r = 0.26
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=esfera_r, location=(0, 0, 0.6 + H_TORRE + 0.23 + 2.05))
_rem = bpy.context.active_object
_rem.name = "MV_Remate"
asignar_mat(_rem, m_hierro)

# Palo de gobierno: la viga larga que sale por detrás y con la que se orienta el molino al viento
viga("MV_Palo_Gobierno", (0, 0.9, Z_EJE + 0.6), (0, 6.2, 1.1), 0.18, m_madera_clara)
viga("MV_Palo_Tornapunta", (0, 4.6, 1.3), (0, 5.6, 1.5), 0.12, m_madera_clara)

# ==========================================
# 4. EJE Y ASPAS (cuatro, en cruz, sobre el plano XZ; miran a Y negativo)
# ==========================================
# El eje sale hacia -Y con un poco de caída, como en los molinos de verdad.
cilindro("MV_Eje", (0, -R_ALTO - 0.75, Z_EJE), 0.19, 2.2, m_madera_clara, vertices=12, rot=(math.pi / 2, 0, 0))
cilindro("MV_Eje_Brida", (0, -R_ALTO - 1.65, Z_EJE), 0.36, 0.22, m_hierro, vertices=14, rot=(math.pi / 2, 0, 0))

Y_ASPA = -R_ALTO - 1.85      # plano donde van las aspas, por delante de la caperuza

for i in range(4):
    a = i * math.pi / 2
    ux = math.cos(a)
    uz = math.sin(a)
    # Barrón: la viga larga del aspa, del eje a la punta. La caja va a lo largo de su X, así que se
    # gira en Y para ponerla en el ángulo del aspa (giro en Y positivo baja el extremo +X: por eso -a).
    caja("MV_Aspa_Barron_" + str(i), (ux * R_ASPA / 2, Y_ASPA, Z_EJE + uz * R_ASPA / 2),
         (R_ASPA, 0.14, 0.16), m_madera, rot=(0, -a, 0))
    # Travesaños de la celosía: siete por aspa, perpendiculares al barrón y cada vez más cortos
    for j in range(5):
        f = (j + 1) / 6.0
        d = R_ASPA * f
        ancho = 1.15 * (1.0 - 0.45 * f)
        caja("MV_Aspa_Trav_" + str(i) + "_" + str(j),
             (ux * d, Y_ASPA, Z_EJE + uz * d), (0.09, 0.09, ancho), m_madera, rot=(0, -a, 0))
    # Lona: el paño de tela que recoge el viento, en la mitad de fuera del aspa
    caja("MV_Aspa_Lona_" + str(i),
         (ux * R_ASPA * 0.68, Y_ASPA - 0.07, Z_EJE + uz * R_ASPA * 0.68),
         (R_ASPA * 0.46, 0.03, 1.05), m_lona, rot=(0, -a, 0))

# Cruceta central que ata las cuatro aspas
cilindro("MV_Cruceta", (0, Y_ASPA, Z_EJE), 0.42, 0.2, m_hierro, vertices=14, rot=(math.pi / 2, 0, 0))

