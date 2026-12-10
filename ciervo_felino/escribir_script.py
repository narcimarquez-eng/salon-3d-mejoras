import json, sys
d=json.load(open(sys.argv[1])); out=sys.argv[2]
ESC=0.0036
def lista(nombre, vals, por=24):
    s=[nombre+' = [']
    for i in range(0,len(vals),por):
        s.append('    '+', '.join(str(v) for v in vals[i:i+por])+',')
    s.append(']')
    return '\n'.join(s)
cab='''import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# CIERVO FELINO (hoja de 5 vistas + profundidad + rugosidad + metálico): felino blanco de
# hombros fuertes, con astas de bronce, escamas verde oscuro en el lomo y las hombreras, y
# garras de bronce en la borla de la cola. Hecho con Python desde las fotos del usuario.
# ==============================================================================
# Hoja (2576 x 644 px) alineada con sus mapas: frente, perfil izquierdo, perfil derecho (es el
# espejo del izquierdo), espalda y cenital. Escala 0,0036 m por píxel (1,67 m hasta la punta
# de las astas, 1,07 m a la cruz). La cenital está a 0,77 de la escala del perfil.
# Forma: volumen tallado (generar_forma.py): se parte de la intersección de las siluetas del
# frente, la espalda, el perfil y la cenital (rejilla de 2 px) y se recorta con los mapas de
# profundidad del perfil, el frente y la espalda (gris -> metros, ajustado contra las otras
# vistas). Las patas del otro lado salen oscuras en la profundidad del perfil: con eso se
# quitan del costado cercano, y el lado derecho es el espejo del izquierdo. Las patas y la
# barriga se redondean por cortes horizontales (elipse dentro de su caja). Superficie con
# marching cubes, suavizada y reducida. Las astas son una pieza aparte ("CF_Astas", no cuentan
# para la altura del esqueleto de cuadrúpedo).
# Rugosidad y metálico: public/textures/ciervo_felino_atlas_mr.jpg (verde = rugosidad,
# azul = metálico), con el mismo encuadre que la foto; la app lo carga junto al atlas.
# Ejes: X = ancho (lado derecho del animal en -X), Y = largo (el hocico mira a -Y), Z = altura.
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.7, bloom=0.03)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.1)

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

def malla(nombre, verts, caras, mat, suave=True):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    obj = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(obj)
    if suave:
        bpy.ops.object.shade_smooth()
    return asignar_mat(obj, mat)

# ==========================================
# 1. ESCALA, ATLAS Y VISTAS
# ==========================================
HOJA = "ciervo_felino_atlas"   # 1590 x 590: frente, perfil, espalda y cenital (filas 40-630 de la hoja)
E = 0.0036
CX = 214.5       # eje del cuerpo en el frente
CXE = 1931.5     # eje del cuerpo en la espalda (la derecha de la foto es -X)
CT = 2357.5      # eje en la cenital (la derecha de la foto es -X)
K_CEN = 0.77     # px de la cenital por px del perfil
Y_REF = 700.0    # columna del perfil que es y = 0
SUELO = 550.0

def z_de(fila):
    return (SUELO - fila) * E

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

V_FRENTE = vista("y", -1, 0, 0, 330, 590, (50 - CX) * E, (380 - CX) * E, z_de(40), z_de(630), 1.15)
# El perfil derecho de la hoja es el espejo del izquierdo: una vista "x" por los dos lados
V_PERFIL = vista("x", 0, 330, 0, 976, 590, (422 - Y_REF) * E, (1068 - Y_REF) * E, z_de(40), z_de(630), 1.4)
V_ESPALDA = vista("y", 1, 976, 0, 1300, 590, (CXE - 1770) * E, (CXE - 2094) * E, z_de(40), z_de(630), 1.15)
# Cenital con la cabeza arriba ("zr": horizontal = X, vertical = Y); fila 50 = columna 435 del perfil
Y_CEN0 = (435 + (40 - 50) / K_CEN - Y_REF) * E
Y_CEN1 = (435 + (630 - 50) / K_CEN - Y_REF) * E
V_CENITAL = vista("zr", 1, 1300, 0, 1590, 590, (CT - 2212) / K_CEN * E, (CT - 2502) / K_CEN * E, Y_CEN0, Y_CEN1, 1.0)

def material_foto(nombre, vistas, rugosidad=0.85):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_cuerpo = material_foto("CF_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA])
m_astas = material_foto("CF_Astas", [V_FRENTE, V_PERFIL, V_ESPALDA, V_CENITAL], 0.5)

# ==========================================
# 2. MALLAS (vértices en mm: x, y, z; caras: tríos de índices)
# ==========================================
def montar(nombre, V, F, mat):
    verts = []
    for i in range(0, len(V), 3):
        verts.append((V[i] * 0.001, V[i + 1] * 0.001, V[i + 2] * 0.001))
    caras = []
    for i in range(0, len(F), 3):
        caras.append((F[i], F[i + 1], F[i + 2]))
    return malla(nombre, verts, caras, mat)

'''
partes=[cab]
partes.append(lista('CUERPO_V', d['cuerpo']['v'])); partes.append(lista('CUERPO_F', d['cuerpo']['f'],30))
partes.append(lista('ASTAS_V', d['astas']['v'])); partes.append(lista('ASTAS_F', d['astas']['f'],30))
partes.append('''
montar("CF_Cuerpo", CUERPO_V, CUERPO_F, m_cuerpo)
montar("CF_Astas", ASTAS_V, ASTAS_F, m_astas)
''')
open(out,'w').write('\n'.join(partes)); print('ok')
