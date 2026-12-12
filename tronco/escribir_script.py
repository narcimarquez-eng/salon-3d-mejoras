"""Escribe tronco/tronco.py (script para salon-3d) desde tronco/forma.json (generar.py)."""
import json, os
AQUI = os.path.dirname(os.path.abspath(__file__))
d = json.load(open(AQUI + '/forma.json'))


def lista(nombre, vals, por=30):
    s = [nombre + ' = [']
    for i in range(0, len(vals), por):
        s.append('    ' + ','.join(str(v) for v in vals[i:i + por]) + ',')
    s.append(']')
    return '\n'.join(s)


def mm(V):
    return [int(round(c * 1000)) for v in V for c in v]


def plano(F):
    return [i for f in F for i in f]


V = d['vistas']
def vt(n):
    v = V[n]
    return 'vista("%s", %d, %d, %d, %d, %d, %s, %s, %s, %s, %s)' % tuple(v)


cab = '''import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# TRONCO CON MUÑONES DE RAMAS (hoja de 5 vistas: frente, costado, el otro costado, espalda y
# vista de arriba; sin mapa de profundidad). Hecho con Python desde las fotos del usuario.
# ==============================================================================
# Forma (tronco/generar.py): un anillo por altura con el ancho y el centro del frente (x) y del
# costado (y), así sigue la curva del tronco. Muñones: lo que sobresale de los bordes del frente
# y del costado, con su grosor, largo e inclinación medidos en la foto; los que salen a la
# misma altura en las dos vistas son uno solo en diagonal. Tapas: el corte de la vista de arriba.
# Medidas aproximadas: 2,5 m de alto y unos 28 cm de grueso (la hoja no trae escala).
# Piel: la corteza desenrollada (public/tronco/corteza.jpg: las 4 fotos en una sola imagen, sin
# franjas a 45 grados), las fotos proyectadas en los muñones y el disco de madera en las tapas. Rugosidad: tronco_atlas_mr.jpg (verde; las grietas más rugosas), nada metálico.
# Ejes: X = ancho del frente, Y = fondo, Z = altura.
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.7, bloom=0.02)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.1)

def material(nombre, color, rugosidad=0.9, metalico=0.0):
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

def montar(nombre, V, F, mat, suave=True):
    verts = []
    for i in range(0, len(V), 3):
        verts.append((V[i] * 0.001, V[i + 1] * 0.001, V[i + 2] * 0.001))
    caras = []
    for i in range(0, len(F), 3):
        caras.append((F[i], F[i + 1], F[i + 2]))
    return malla(nombre, verts, caras, mat, suave)

# ==========================================
# 1. ATLAS Y VISTAS (eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso)
# ==========================================
HOJA = "tronco_atlas"   # frente, costado, otro costado, espalda y el disco de madera

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

def material_foto(nombre, vistas, rugosidad=0.9):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

'''
cab += 'V_FRENTE = %s      # cámara en -Y\n' % vt('FRENTE')
cab += 'V_COSTADO = %s     # cámara en +X\n' % vt('COSTADO')
cab += 'V_COSTADO2 = %s    # cámara en -X (espejo del costado)\n' % vt('COSTADO2')
cab += 'V_ESPALDA = %s     # cámara en +Y (espejo del frente)\n' % vt('ESPALDA')
cab += 'V_ARRIBA = %s      # el corte, desde arriba\n' % vt('ARRIBA')
cab += 'V_ABAJO = %s       # el mismo disco en la tapa de abajo\n' % vt('ABAJO')
cab += '''
# Muñones: las 4 fotos proyectadas
CORTEZA = material_foto("TR_Corteza", [V_FRENTE, V_COSTADO, V_COSTADO2, V_ESPALDA])

# Tronco: la corteza desenrollada (tronco/corteza.py), una sola imagen alrededor: u = ángulo,
# v = altura. Cada foto pone su cuarto, con el tono igualado y la costura por las grietas.
CORTEZA_UV = bpy.data.materials.new(name="TR_Corteza_Tronco")
CORTEZA_UV.use_nodes = True
bsdf_c = CORTEZA_UV.node_tree.nodes.get("Principled BSDF")
bsdf_c.inputs["Roughness"].default_value = 0.92
bsdf_c.inputs["Metallic"].default_value = 0.0
tex_c = CORTEZA_UV.node_tree.nodes.new('ShaderNodeTexImage')
tex_c.image = bpy.data.images.load("tronco/corteza.jpg")
CORTEZA_UV.node_tree.links.new(tex_c.outputs['Color'], bsdf_c.inputs['Base Color'])

def montar_uv(nombre, V, F, N, UV, mat):
    # V en mm, N normales x100 por vértice, UV x10000 por vértice
    verts = []
    normales = []
    for i in range(0, len(V), 3):
        verts.append((V[i] * 0.001, V[i + 1] * 0.001, V[i + 2] * 0.001))
        normales.append((N[i] * 0.01, N[i + 1] * 0.01, N[i + 2] * 0.01))
    caras = []
    uvs = []
    for i in range(0, len(F), 3):
        caras.append((F[i], F[i + 1], F[i + 2]))
        for j in range(3):
            k = F[i + j]
            uvs.append(UV[k * 2] * 0.0001)
            uvs.append(UV[k * 2 + 1] * 0.0001)
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    capa = me.uv_layers.new(name="UVMap")
    capa.data.foreach_set("uv", uvs)
    me.normals_split_custom_set_from_vertices(normales)
    obj = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(obj)
    return asignar_mat(obj, mat)
CORTE_ARRIBA = material_foto("TR_Corte_Arriba", [V_ARRIBA], 0.8)
CORTE_ABAJO = material_foto("TR_Corte_Abajo", [V_ABAJO], 0.8)

# ==========================================
# 2. MALLAS (vértices en mm: x, y, z; caras: tríos de índices)
# ==========================================
'''
partes = [cab]
cu = d['cuerpo_uv']
partes.append(lista('TRONCO_V', mm(cu[0])))
partes.append(lista('TRONCO_F', plano(cu[1])))
partes.append(lista('TRONCO_N', [int(round(c * 100)) for n in cu[2] for c in n]))
partes.append(lista('TRONCO_UV', [int(round(c * 10000)) for uv in cu[3] for c in uv]))
partes.append('montar_uv("TR_Tronco", TRONCO_V, TRONCO_F, TRONCO_N, TRONCO_UV, CORTEZA_UV)\n')
partes.append('# Muñones de ramas cortadas (%d)' % len(d['munones']))
partes.append(lista('RAMAS_V', mm(d['ramas'][0])))
partes.append(lista('RAMAS_F', plano(d['ramas'][1])))
partes.append('montar("TR_Munones", RAMAS_V, RAMAS_F, CORTEZA)\n')
partes.append(lista('TAPA_ARRIBA_V', mm(d['tapa_arriba'][0])))
partes.append(lista('TAPA_ARRIBA_F', plano(d['tapa_arriba'][1])))
partes.append('montar("TR_Corte_Arriba", TAPA_ARRIBA_V, TAPA_ARRIBA_F, CORTE_ARRIBA, False)\n')
partes.append(lista('TAPA_ABAJO_V', mm(d['tapa_abajo'][0])))
partes.append(lista('TAPA_ABAJO_F', plano(d['tapa_abajo'][1])))
partes.append('montar("TR_Corte_Abajo", TAPA_ABAJO_V, TAPA_ABAJO_F, CORTE_ABAJO, False)\n')
open(AQUI + '/tronco.py', 'w').write('\n'.join(partes))
print('ok', os.path.getsize(AQUI + '/tronco.py'))
