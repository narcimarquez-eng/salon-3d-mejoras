import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# ROSARIO, LA DEL MOLINO (Valle de Montemayor)
# ==============================================================================
# Vecina de pie, 1,66 m, para el juego de aventura de Mundos-nuevos: es quien te
# presta la cometa con la que se plancha hasta la isla del lago. Va de faena en el
# molino: falda larga granate, blusa blanca, mandil de lona manchado de harina,
# pañuelo a la cabeza, moño y la cometa recogida bajo el brazo.
# No lleva esqueleto: está quieta en el mirador y solo se habla con ella.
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
m_piel = material("Ro_Piel", (0.60, 0.40, 0.29, 1.0), 0.72)
m_blusa = material("Ro_Blusa", (0.80, 0.78, 0.73, 1.0), 0.88)
m_falda = material("Ro_Falda", (0.22, 0.035, 0.045, 1.0), 0.90)
m_mandil = material("Ro_Mandil", (0.56, 0.52, 0.42, 1.0), 0.92)
m_panuelo = material("Ro_Panuelo", (0.52, 0.47, 0.38, 1.0), 0.90)
m_pelo = material("Ro_Pelo", (0.050, 0.030, 0.018, 1.0), 0.9)
m_cuero = material("Ro_Cuero", (0.055, 0.028, 0.014, 1.0), 0.65)
m_vara = material("Ro_Cana", (0.17, 0.10, 0.042, 1.0), 0.7)
m_tela_cometa = material("Ro_Cometa", (0.34, 0.085, 0.035, 1.0), 0.9)
m_ojo = material("Ro_Ojo", (0.02, 0.02, 0.025, 1.0), 0.25)

# ==========================================
# 2. PIES Y FALDA (la falda tapa las piernas: un tronco de cono hasta el tobillo)
# ==========================================
for i in range(2):
    sx = i * 2 - 1
    caja("Ro_Zapato_" + str(i), (sx * 0.085, -0.035, 0.04), (0.10, 0.225, 0.08), m_cuero, rot=(0, 0, sx * 0.10))
    cilindro("Ro_Tobillo_" + str(i), (sx * 0.085, 0.0, 0.14), 0.045, 0.14, m_piel, vertices=8)

cono("Ro_Falda", (0, 0, 0.56), 0.30, 0.145, 0.90, m_falda, vertices=16)
cilindro("Ro_Falda_Ruedo", (0, 0, 0.125), 0.305, 0.07, m_falda, vertices=16)

# ==========================================
# 3. TRONCO: blusa, mandil y cintura
# ==========================================
cilindro("Ro_Torso", (0, 0, 1.15), 0.145, 0.34, m_blusa, vertices=12)
cilindro("Ro_Cintura", (0, 0, 1.00), 0.150, 0.09, m_falda, vertices=12)
# Mandil: peto por delante y faldón hasta media falda
caja("Ro_Mandil_Peto", (0, -0.140, 1.16), (0.17, 0.030, 0.27), m_mandil)
cono("Ro_Mandil_Falda", (0, -0.105, 0.78), 0.20, 0.145, 0.46, m_mandil, vertices=14)
for i in range(2):
    sx = i * 2 - 1
    caja("Ro_Mandil_Tirante_" + str(i), (sx * 0.075, -0.075, 1.33), (0.045, 0.16, 0.035), m_mandil, rot=(sx * 0.0, 0.0, 0))
esfera("Ro_Hombros", (0, 0, 1.33), 0.170, m_blusa, escala=(1.15, 0.78, 0.44))

# ==========================================
# 4. BRAZOS: el izquierdo lleva la cometa recogida
# ==========================================
for i in range(2):
    sx = i * 2 - 1
    esfera("Ro_Hombro_" + str(i), (sx * 0.158, 0.0, 1.315), 0.063, m_blusa)
    cilindro("Ro_Brazo_" + str(i), (sx * 0.168, 0.0, 1.165), 0.052, 0.32, m_blusa, rot=(0, sx * 0.07, 0))
    cilindro("Ro_Antebrazo_" + str(i), (sx * 0.192, -0.025, 0.905), 0.045, 0.28, m_piel, rot=(0, sx * 0.05, 0))
    esfera("Ro_Mano_" + str(i), (sx * 0.202, -0.035, 0.765), 0.050, m_piel, escala=(1.0, 1.25, 0.85))

# La cometa: dos cañas en cruz y el paño, recogida bajo el brazo izquierdo (lado -X)
cilindro("Ro_Cometa_Cana_L", (-0.245, -0.03, 0.98), 0.012, 0.72, m_vara, vertices=6, rot=(0.18, 0, 0))
cilindro("Ro_Cometa_Cana_T", (-0.245, -0.03, 0.98), 0.011, 0.38, m_vara, vertices=6, rot=(0, math.pi / 2, 0))
caja("Ro_Cometa_Pano", (-0.245, -0.022, 0.98), (0.30, 0.02, 0.50), m_tela_cometa, rot=(0.18, 0, 0))
cilindro("Ro_Cometa_Cola", (-0.245, -0.03, 0.56), 0.006, 0.40, m_tela_cometa, vertices=5)

# ==========================================
# 5. CABEZA: cuello, cara, moño y pañuelo
# ==========================================
cilindro("Ro_Cuello", (0, 0, 1.385), 0.046, 0.08, m_piel, vertices=10)
esfera("Ro_Cabeza", (0, 0, 1.485), 0.102, m_piel, escala=(1.0, 1.08, 1.14))
for i in range(2):
    sx = i * 2 - 1
    esfera("Ro_Ojo_" + str(i), (sx * 0.040, -0.095, 1.503), 0.015, m_ojo, segmentos=8, anillos=6)
cono("Ro_Nariz", (0, -0.106, 1.476), 0.023, 0.010, 0.048, m_piel, vertices=8, rot=(math.pi / 2, 0, 0))
# Pelo recogido: flequillo por delante y moño detrás
esfera("Ro_Pelo", (0, 0.020, 1.500), 0.104, m_pelo, escala=(1.0, 0.95, 0.90))
esfera("Ro_Mono", (0, 0.108, 1.470), 0.058, m_pelo, escala=(1.0, 0.9, 1.0))
# Pañuelo: casquete sobre la coronilla y el nudo por detrás
esfera("Ro_Panuelo", (0, 0.010, 1.528), 0.114, m_panuelo, escala=(1.0, 1.02, 0.74))
cilindro("Ro_Panuelo_Cinta", (0, 0.010, 1.556), 0.116, 0.042, m_panuelo, vertices=18)
caja("Ro_Panuelo_Nudo", (0, 0.102, 1.556), (0.085, 0.07, 0.05), m_panuelo, rot=(0, 0, 0.5))
