import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# CURRO, EL ALCALDE DE MONTEMAYOR
# ==============================================================================
# Vecino de pie, 1,72 m, para el juego de aventura de Mundos-nuevos: es quien te
# manda a buscar las caracolas a la orilla del lago. Va de calle andaluza de pueblo:
# pantalón oscuro, camisa blanca remangada, chaleco pardo, faja granate, sombrero
# cordobés de ala plana y su vara de alcalde.
# No lleva esqueleto: está quieto en la plaza y solo se habla con él.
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
# 1. MATERIALES (ocho, compartidos)
# ==========================================
m_piel = material("Cu_Piel", (0.58, 0.37, 0.26, 1.0), 0.72)
m_camisa = material("Cu_Camisa", (0.80, 0.78, 0.72, 1.0), 0.86)
m_chaleco = material("Cu_Chaleco", (0.095, 0.070, 0.042, 1.0), 0.84)
m_pantalon = material("Cu_Pantalon", (0.045, 0.050, 0.065, 1.0), 0.88)
m_faja = material("Cu_Faja", (0.26, 0.030, 0.035, 1.0), 0.86)
m_cuero = material("Cu_Cuero", (0.055, 0.028, 0.014, 1.0), 0.65)
m_pelo = material("Cu_Pelo", (0.035, 0.026, 0.020, 1.0), 0.9)
m_madera = material("Cu_Vara", (0.14, 0.075, 0.032, 1.0), 0.7)
m_ojo = material("Cu_Ojo", (0.02, 0.02, 0.025, 1.0), 0.25)

# ==========================================
# 2. PIES Y PIERNAS
# ==========================================
# De pie, con los pies un poco abiertos: así no parece un maniquí.
for i in range(2):
    sx = i * 2 - 1                       # -1 izquierda, +1 derecha
    caja("Cu_Zapato_" + str(i), (sx * 0.115, -0.045, 0.045), (0.115, 0.265, 0.09), m_cuero, rot=(0, 0, sx * 0.14))
    cilindro("Cu_Pierna_" + str(i), (sx * 0.112, 0.0, 0.50), 0.082, 0.92, m_pantalon)
    cilindro("Cu_Muslo_" + str(i), (sx * 0.118, 0.0, 0.78), 0.098, 0.40, m_pantalon)

# ==========================================
# 3. TRONCO: faja, camisa y chaleco
# ==========================================
cilindro("Cu_Cadera", (0, 0, 0.96), 0.155, 0.20, m_pantalon, vertices=12)
cilindro("Cu_Faja", (0, 0, 1.075), 0.163, 0.17, m_faja, vertices=12)       # la faja granate, bien visible
cilindro("Cu_Torso", (0, 0, 1.26), 0.168, 0.30, m_camisa, vertices=12)
# Chaleco: una pieza que envuelve el torso (en paneles sueltos parecía un tirante colgando) y
# una tira de camisa a la vista por delante, que es donde iría la botonadura.
cilindro("Cu_Chaleco", (0, 0, 1.25), 0.181, 0.30, m_chaleco, vertices=14)
caja("Cu_Camisa_Pecho", (0, -0.168, 1.27), (0.085, 0.045, 0.30), m_camisa)
# Hombros, anchos: sin esto los brazos parecen pegados con alfileres
esfera("Cu_Hombros", (0, 0, 1.395), 0.19, m_chaleco, escala=(1.18, 0.78, 0.46))

# ==========================================
# 4. BRAZOS: el derecho con la vara, el izquierdo caído
# ==========================================
for i in range(2):
    sx = i * 2 - 1
    esfera("Cu_Hombro_" + str(i), (sx * 0.195, 0.0, 1.375), 0.072, m_camisa)
    cilindro("Cu_Brazo_" + str(i), (sx * 0.207, 0.0, 1.215), 0.060, 0.34, m_camisa, rot=(0, sx * 0.07, 0))
    # Antebrazo remangado: piel
    cilindro("Cu_Antebrazo_" + str(i), (sx * 0.232, -0.015, 0.935), 0.052, 0.31, m_piel, rot=(0, sx * 0.05, 0))
    esfera("Cu_Mano_" + str(i), (sx * 0.243, -0.025, 0.775), 0.057, m_piel, escala=(1.0, 1.25, 0.85))

# Vara de alcalde en la mano derecha (lado +X)
cilindro("Cu_Vara", (0.272, -0.025, 0.66), 0.018, 1.32, m_madera, vertices=8)
esfera("Cu_Vara_Pomo", (0.272, -0.025, 1.33), 0.035, m_cuero)

# ==========================================
# 5. CABEZA: cuello, cara, bigote, patillas y sombrero cordobés
# ==========================================
cilindro("Cu_Cuello", (0, 0, 1.455), 0.052, 0.09, m_piel, vertices=10)
esfera("Cu_Cabeza", (0, 0, 1.565), 0.108, m_piel, escala=(1.0, 1.08, 1.15))
# Orejas
for i in range(2):
    sx = i * 2 - 1
    esfera("Cu_Oreja_" + str(i), (sx * 0.107, 0.005, 1.565), 0.030, m_piel, escala=(0.45, 0.9, 1.1), segmentos=8, anillos=6)
# Ojos
for i in range(2):
    sx = i * 2 - 1
    esfera("Cu_Ojo_" + str(i), (sx * 0.042, -0.100, 1.585), 0.016, m_ojo, segmentos=8, anillos=6)
# Nariz
cono("Cu_Nariz", (0, -0.112, 1.556), 0.026, 0.012, 0.055, m_piel, vertices=8, rot=(math.pi / 2, 0, 0))
# Bigote y patillas, que es lo que le da la cara de alcalde de pueblo
caja("Cu_Bigote", (0, -0.104, 1.518), (0.085, 0.030, 0.022), m_pelo)
for i in range(2):
    sx = i * 2 - 1
    caja("Cu_Patilla_" + str(i), (sx * 0.098, -0.028, 1.545), (0.022, 0.060, 0.085), m_pelo)
# Pelo: casquete por detrás (el sombrero tapa lo demás)
esfera("Cu_Pelo", (0, 0.034, 1.588), 0.108, m_pelo, escala=(0.98, 0.88, 0.80))

# Sombrero cordobés: copa cilíndrica baja y ala plana ancha
cilindro("Cu_Sombrero_Ala", (0, 0.030, 1.668), 0.210, 0.022, m_pelo, vertices=20, rot=(-0.26, 0, 0))
cilindro("Cu_Sombrero_Copa", (0, 0.044, 1.717), 0.118, 0.105, m_pelo, vertices=16, rot=(-0.26, 0, 0))
cilindro("Cu_Sombrero_Cinta", (0, 0.034, 1.680), 0.122, 0.030, m_cuero, vertices=16, rot=(-0.26, 0, 0))
