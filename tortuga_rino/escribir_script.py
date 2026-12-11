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
# TORTUGA-RINOCERONTE (hoja de 6 vistas + profundidad + rugosidad + metálico): rinoceronte
# gris con caparazón de tortuga de placas con runas doradas, cristales turquesa en el lomo,
# cuerno de cristal con anillos de bronce, brazaletes en las patas y punta de bronce en la cola.
# Hecho con Python desde las fotos del usuario.
# ==============================================================================
# Hoja (2576 x 644 px): frente, perfil izquierdo, perfil derecho (espejo del izquierdo),
# espalda, cenital y vista de abajo. Escala 0,0042 m por píxel (1,40 m hasta los cristales).
# Forma: volumen tallado (generar_forma.py): siluetas de frente, espalda, perfil, cenital y
# vista de abajo, recortadas con las profundidades del perfil, el frente, la espalda y la de
# abajo (bajo el borde del caparazón). Lado derecho = espejo del izquierdo.
# Piel: la foto proyectada desde frente, perfil, espalda, cenital y abajo (la barriga, el
# peto de tortuga, sale de la vista de abajo).
# Rugosidad y metálico: public/textures/tortuga_rino_atlas_mr.jpg (verde = rugosidad,
# azul = metálico: anillos, brazaletes y runas).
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
HOJA = "tortuga_rino_atlas"   # 1781 x 596: frente, perfil, espalda, cenital y abajo (filas 30-626)
E = 0.0042
CX = 200.0       # eje del cuerpo en el frente
CXE = 1608.0     # eje en la espalda (la derecha de la foto es -X)
CT = 1976.5      # eje en la cenital (la derecha de la foto es -X)
CB = 2354.0      # eje en la vista de abajo (la derecha de la foto es +X)
KY = 0.925       # cenital y abajo: px de largo por px del perfil
Y_REF = 640.0    # columna del perfil que es y = 0
SUELO = 560.0

def z_de(fila):
    return (SUELO - fila) * E

def y_cen(fila):
    # fila de la cenital o de la vista de abajo -> y (la fila 225 es la columna 510 del perfil)
    return (510.0 + (fila - 225.0) / KY - Y_REF) * E

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

V_FRENTE = vista("y", -1, 0, 0, 310, 596, (45 - CX) * E, (355 - CX) * E, z_de(30), z_de(626), 1.0)
# El perfil derecho de la hoja es el espejo del izquierdo: una vista "x" por los dos lados
V_PERFIL = vista("x", 0, 310, 0, 845, 596, (365 - Y_REF) * E, (900 - Y_REF) * E, z_de(30), z_de(626), 1.7)
V_ESPALDA = vista("y", 1, 845, 0, 1155, 596, (CXE - 1453) * E, (CXE - 1763) * E, z_de(30), z_de(626), 1.0)
# Cenital y abajo con la cabeza arriba ("zr": horizontal = X, vertical = Y)
V_CENITAL = vista("zr", 1, 1155, 0, 1464, 596, (CT - 1822) * E, (CT - 2131) * E, y_cen(30), y_cen(626), 1.0)
# Abajo con poco peso: solo las caras que miran casi derechas al suelo (en esa vista las patas
# están abiertas hacia fuera y mancharían los costados de las patas)
V_ABAJO = vista("zr", -1, 1464, 0, 1781, 596, (2195 - CB) * E, (2512 - CB) * E, y_cen(30), y_cen(626), 0.5)

def material_foto(nombre, vistas, rugosidad=0.85):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_cuerpo = material_foto("TR_Piel", [V_PERFIL, V_CENITAL, V_FRENTE, V_ESPALDA, V_ABAJO])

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

partes.append('''
montar("TR_Cuerpo", CUERPO_V, CUERPO_F, m_cuerpo)
''')
open(out,'w').write('\n'.join(partes)); print('ok')
