import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# EL ERMITAÑO DE MONTEMAYOR
# ==============================================================================
# Vecino de pie, 1,70 m, para el juego de aventura de Mundos-nuevos: vive junto a la
# ermita de la cumbre y es quien te pide la campana de la isla del lago. Hábito pardo
# de sayal con capucha echada atrás, cuerda a la cintura, barba blanca, sandalias y
# un bastón de madera que le llega al hombro.
# No lleva esqueleto: está quieto en la cumbre y solo se habla con él.
#
# Ejes: X = ancho, Y = profundidad (la cara mira a Y negativo), Z = altura.
# Pies en Z = 0. Medidas en metros. Colores en lineal (el visor los pasa a sRGB).
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.6, bloom=0.05)
bpy.ops.render.set_lighting(intensity=1.3, angle=35)
bpy.ops.render.set_ssao(intensity=1.2)


def material(nombre, color, rugosidad=0.75, metalico=0.0):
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


def cilindro(nombre, centro, radio, alto, mat, vertices=10, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radio, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def cono(nombre, centro, r1, r2, alto, mat, vertices=10, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)


def esfera(nombre, centro, radio, mat, escala=(1.0, 1.0, 1.0), segmentos=14, anillos=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segmentos, ring_count=anillos, radius=radio, location=centro)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = escala
    return asignar_mat(obj, mat)


# ==========================================
# 1. MATERIALES
# ==========================================
m_piel = material("Er_Piel", (0.56, 0.36, 0.25, 1.0), 0.74)
m_sayal = material("Er_Sayal", (0.145, 0.095, 0.050, 1.0), 0.93)      # pardo de hábito
m_sayal_claro = material("Er_Sayal_Claro", (0.195, 0.135, 0.075, 1.0), 0.93)
m_cuerda = material("Er_Cuerda", (0.44, 0.36, 0.20, 1.0), 0.9)
m_pelo = material("Er_Pelo", (0.70, 0.69, 0.66, 1.0), 0.88)           # cana
m_cuero = material("Er_Cuero", (0.085, 0.048, 0.024, 1.0), 0.7)
m_madera = material("Er_Baston", (0.155, 0.085, 0.038, 1.0), 0.72)
m_ojo = material("Er_Ojo", (0.02, 0.02, 0.025, 1.0), 0.25)

# ==========================================
# 2. PIES Y HÁBITO (el sayal llega al tobillo: no se ven las piernas)
# ==========================================
for i in range(2):
    sx = i * 2 - 1
    # Sandalias: suela y dos tiras
    caja("Er_Sandalia_" + str(i), (sx * 0.092, -0.040, 0.022), (0.098, 0.245, 0.044), m_cuero, rot=(0, 0, sx * 0.11))
    caja("Er_Tira_" + str(i), (sx * 0.092, -0.080, 0.055), (0.095, 0.035, 0.030), m_cuero)
    cilindro("Er_Pie_" + str(i), (sx * 0.092, -0.025, 0.065), 0.044, 0.05, m_piel, vertices=8)
    cilindro("Er_Tobillo_" + str(i), (sx * 0.092, 0.0, 0.135), 0.046, 0.14, m_piel, vertices=8)

cono("Er_Habito", (0, 0, 0.60), 0.255, 0.160, 0.95, m_sayal, vertices=16)
cilindro("Er_Habito_Ruedo", (0, 0, 0.145), 0.262, 0.07, m_sayal, vertices=16)

# ==========================================
# 3. TRONCO: sayal y cuerda a la cintura
# ==========================================
cilindro("Er_Torso", (0, 0, 1.22), 0.152, 0.33, m_sayal, vertices=12)
# La cuerda, con el nudo y los dos cabos colgando por delante
cilindro("Er_Cuerda", (0, 0, 1.065), 0.178, 0.045, m_cuerda, vertices=14)
esfera("Er_Cuerda_Nudo", (0.050, -0.172, 1.062), 0.034, m_cuerda, segmentos=10, anillos=8)
cilindro("Er_Cuerda_Cabo_0", (0.040, -0.172, 0.925), 0.011, 0.22, m_cuerda, vertices=6)
cilindro("Er_Cuerda_Cabo_1", (0.078, -0.168, 0.955), 0.011, 0.16, m_cuerda, vertices=6)
esfera("Er_Hombros", (0, 0, 1.350), 0.160, m_sayal, escala=(1.18, 0.80, 0.46))
# Capucha echada a la espalda
esfera("Er_Capucha", (0, 0.135, 1.370), 0.135, m_sayal_claro, escala=(1.0, 0.78, 1.00))

# ==========================================
# 4. BRAZOS: mangas anchas de sayal y las manos a la vista
# ==========================================
for i in range(2):
    sx = i * 2 - 1
    esfera("Er_Hombro_" + str(i), (sx * 0.186, 0.0, 1.335), 0.068, m_sayal)
    cono("Er_Manga_" + str(i), (sx * 0.206, 0.0, 1.175), 0.066, 0.090, 0.34, m_sayal, vertices=10, rot=(0, sx * 0.07, 0))
    cilindro("Er_Antebrazo_" + str(i), (sx * 0.228, -0.020, 0.925), 0.048, 0.30, m_sayal, rot=(0, sx * 0.05, 0))
    esfera("Er_Mano_" + str(i), (sx * 0.238, -0.030, 0.770), 0.052, m_piel, escala=(1.0, 1.25, 0.85))

# Bastón en la mano derecha (lado +X), más alto que él
cilindro("Er_Baston", (0.266, -0.030, 0.78), 0.021, 1.56, m_madera, vertices=8)
esfera("Er_Baston_Puno", (0.266, -0.030, 1.575), 0.040, m_madera, escala=(1.0, 1.0, 0.8))

# ==========================================
# 5. CABEZA: calva, barba larga y cejas
# ==========================================
cilindro("Er_Cuello", (0, 0, 1.425), 0.046, 0.11, m_piel, vertices=10)
esfera("Er_Cabeza", (0, 0, 1.540), 0.107, m_piel, escala=(1.0, 1.08, 1.15))
for i in range(2):
    sx = i * 2 - 1
    esfera("Er_Oreja_" + str(i), (sx * 0.106, 0.005, 1.538), 0.030, m_piel, escala=(0.45, 0.9, 1.1), segmentos=8, anillos=6)
    esfera("Er_Ojo_" + str(i), (sx * 0.042, -0.099, 1.562), 0.015, m_ojo, segmentos=8, anillos=6)
    caja("Er_Ceja_" + str(i), (sx * 0.044, -0.095, 1.590), (0.046, 0.022, 0.016), m_pelo)
cono("Er_Nariz", (0, -0.111, 1.530), 0.026, 0.012, 0.055, m_piel, vertices=8, rot=(math.pi / 2, 0, 0))
# Pelo: coronilla despejada y una corona de canas de oreja a oreja
cilindro("Er_Corona_Pelo", (0, 0.012, 1.530), 0.111, 0.085, m_pelo, vertices=16)
# Bigote y barba larga, que es lo que lo hace ermitaño
caja("Er_Bigote", (0, -0.103, 1.494), (0.088, 0.030, 0.024), m_pelo)
cono("Er_Barba", (0, -0.062, 1.370), 0.098, 0.040, 0.26, m_pelo, vertices=12)
esfera("Er_Barba_Mejillas", (0, -0.030, 1.486), 0.104, m_pelo, escala=(1.0, 0.95, 0.62))
