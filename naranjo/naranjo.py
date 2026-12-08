import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# NARANJO (Citrus x sinensis) — árbol ligero para juego
# ==============================================================================
# Tronco y ramas de malla con la corteza del atlas, copa con "tarjetas" de follaje
# recortadas de los dos atlas que mandó el usuario (fondo magenta quitado) y un
# núcleo verde oscuro que tapa los huecos. Todo usa UNA imagen de 1024 px:
#   /assets/naranjo/naranjo_atlas.png  (la generan naranjo/atlas/*.py)
# Medidas de un naranjo adulto de huerto: unos 3,8 m de alto, copa redondeada de
# unos 3,4 m de diámetro que baja casi hasta 1 m del suelo, tronco corto (0,9 m)
# que se abre en 3 ramas madre. Son medidas típicas, no de un árbol concreto.
# Ejes: X = ancho, Y = profundidad, Z = altura. Metros. Colores lineales.
# ==============================================================================

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.95, bloom=0.03)
bpy.ops.render.set_lighting(intensity=1.5, angle=48)
bpy.ops.render.set_ssao(intensity=1.1)

ATLAS = "/assets/naranjo/naranjo_atlas.png"

# Rectángulos del atlas: [u0, v0, u1, v1, ancho/alto]
UV = {
    "A": [0.0059, 0.7422, 0.3965, 0.9941, 1.55],
    "C": [0.4023, 0.749, 0.7734, 0.9941, 1.514],
    "D": [0.0059, 0.5127, 0.3965, 0.7363, 1.747],
    "B": [0.4023, 0.5293, 0.7148, 0.7363, 1.509],
    "Bc": [0.1777, 0.3105, 0.4902, 0.5068, 1.592],
    "G": [0.0059, 0.1162, 0.2891, 0.3027, 1.518],
    "E": [0.7207, 0.5352, 0.9258, 0.7363, 1.019],
    "F": [0.6777, 0.3193, 0.873, 0.5068, 1.042],
    "t2": [0.0059, 0.3086, 0.1719, 0.5068, 0.837],
    "s5": [0.4961, 0.3174, 0.6719, 0.5068, 0.928],
    "s3": [0.2949, 0.1191, 0.4707, 0.3027, 0.957],
    "s1": [0.4766, 0.126, 0.6523, 0.3027, 0.994],
    "s7": [0.6582, 0.126, 0.8242, 0.3027, 0.939],
    "bark": [0.9375, 0.0078, 0.9922, 0.9922, 0.0],
}
GRANDES = ["A", "C", "D", "B", "Bc", "G"]
RAMITAS = ["E", "F", "t2", "s5", "s3", "s1", "s7"]

# ---------------------------------------------------------------- utilidades
def rnd(i, k):
    x = math.sin(i * 12.9898 + k * 78.233) * 43758.5453
    return x - math.floor(x)

def norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if l < 1e-6:
        return [0.0, 0.0, 1.0]
    return [v[0] / l, v[1] / l, v[2] / l]

def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def suma(a, b, s):
    return [a[0] + b[0] * s, a[1] + b[1] * s, a[2] + b[2] * s]

def limitar(n, th, nz_max):
    # ninguna tarjeta casi horizontal: desde el lado se verían de canto como una raya
    if abs(n[2]) <= nz_max:
        return n
    h = math.sqrt(n[0] * n[0] + n[1] * n[1])
    hx = math.cos(th)
    hy = math.sin(th)
    if h > 1e-3:
        hx = n[0] / h
        hy = n[1] / h
    hz = math.sqrt(1.0 - nz_max * nz_max)
    sz = nz_max
    if n[2] < 0:
        sz = -nz_max
    return [hx * hz, hy * hz, sz]

def sesgar(n, i):
    # gira la normal +-35..55 grados sobre la vertical: en el contorno de la copa la tarjeta
    # se ve sesgada en vez de exactamente de canto (que en pantalla sale como una raya borrosa)
    a = (0.6 + rnd(i, 30) * 0.35)
    if i % 2 == 0:
        a = -a
    ca = math.cos(a)
    sa = math.sin(a)
    return norm([n[0] * ca - n[1] * sa, n[0] * sa + n[1] * ca, n[2]])

def mat_atlas(nombre, recorte):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.75
    bsdf.inputs["Metallic"].default_value = 0.0
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(ATLAS)
    mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    if recorte:
        mat.blend_method = 'CLIP'
    return mat

def mat_color(nombre, color, rug):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rug
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat

def crear_malla(nombre, verts, caras, uvs, mat):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(verts, [], caras)
    capa = me.uv_layers.new(name="UVMap")
    for i in range(len(uvs)):
        capa.data[i].uv = uvs[i]
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

M_HOJAS = mat_atlas("NJ_Hojas", True)
M_CORTEZA = mat_atlas("NJ_Corteza", False)
M_INTERIOR = mat_color("NJ_Interior", (0.03, 0.07, 0.018, 1.0), 0.9)

# ---------------------------------------------------------------- tronco y ramas
# Cada rama es un tubo que sigue una lista de puntos con su radio.
T_V = []
T_F = []
T_UV = []
LADOS = 9
BK = UV["bark"]

def tubo(puntos, radios):
    n = len(puntos)
    base = len(T_V)
    for j in range(n):
        p = puntos[j]
        if j < n - 1:
            d = norm([puntos[j + 1][0] - p[0], puntos[j + 1][1] - p[1], puntos[j + 1][2] - p[2]])
        else:
            d = norm([p[0] - puntos[j - 1][0], p[1] - puntos[j - 1][1], p[2] - puntos[j - 1][2]])
        ref = [0.0, 0.0, 1.0]
        if abs(d[2]) > 0.9:
            ref = [1.0, 0.0, 0.0]
        a = norm(cruz(d, ref))
        b = cruz(d, a)
        for k in range(LADOS + 1):
            ang = 2.0 * math.pi * k / LADOS
            c = math.cos(ang) * radios[j]
            s = math.sin(ang) * radios[j]
            T_V.append([p[0] + a[0] * c + b[0] * s, p[1] + a[1] * c + b[1] * s, p[2] + a[2] * c + b[2] * s])
    largo = 0.0
    vs = [0.0]
    for j in range(1, n):
        dx = puntos[j][0] - puntos[j - 1][0]
        dy = puntos[j][1] - puntos[j - 1][1]
        dz = puntos[j][2] - puntos[j - 1][2]
        largo = largo + math.sqrt(dx * dx + dy * dy + dz * dz)
        vs.append(largo)
    for j in range(n - 1):
        for k in range(LADOS):
            i0 = base + j * (LADOS + 1) + k
            i1 = i0 + 1
            i2 = i1 + LADOS + 1
            i3 = i0 + LADOS + 1
            T_F.append([i0, i1, i2, i3])
            # la franja de corteza mide ~3,4 m reales: v avanza con la longitud
            u0 = BK[0] + (BK[2] - BK[0]) * k / LADOS
            u1 = BK[0] + (BK[2] - BK[0]) * (k + 1) / LADOS
            va = BK[1] + (BK[3] - BK[1]) * (0.05 + vs[j] / 3.6)
            vb = BK[1] + (BK[3] - BK[1]) * (0.05 + vs[j + 1] / 3.6)
            T_UV.append((u0, va))
            T_UV.append((u1, va))
            T_UV.append((u1, vb))
            T_UV.append((u0, vb))

def rama(origen, rumbo, subida, largo, r0, r1, curva, segs):
    pts = []
    rs = []
    for i in range(segs + 1):
        t = i / segs
        # se abre hacia fuera y se va curvando hacia arriba
        inc = subida + curva * t
        h = largo * t
        x = origen[0] + math.cos(rumbo) * h * math.cos(inc)
        y = origen[1] + math.sin(rumbo) * h * math.cos(inc)
        z = origen[2] + h * math.sin(inc)
        pts.append([x, y, z])
        rs.append(r0 + (r1 - r0) * t)
    tubo(pts, rs)
    return pts[segs]

# Tronco: 0,9 m con una ligera curva y pie ensanchado
tubo([[0.0, 0.0, -0.05], [0.0, 0.0, 0.12], [0.02, 0.01, 0.45], [0.03, -0.01, 0.7], [0.02, 0.0, 0.9]],
     [0.17, 0.13, 0.115, 0.11, 0.10])

# Tres ramas madre y dos secundarias por rama
FORK = [0.02, 0.0, 0.85]
RUMBOS = [0.3, 2.4, 4.3]
for i in range(3):
    rb = RUMBOS[i] + (rnd(i, 1) - 0.5) * 0.4
    fin = rama(FORK, rb, 0.7, 1.3, 0.085, 0.045, 0.4, 4)
    rama(fin, rb + 0.7, 0.55, 0.7, 0.04, 0.018, 0.45, 3)
    rama(fin, rb - 0.6, 0.9, 0.65, 0.04, 0.018, 0.3, 3)
    medio = [FORK[0] + math.cos(rb) * 0.5, FORK[1] + math.sin(rb) * 0.5, FORK[2] + 0.55]
    rama(medio, rb + 1.4, 0.35, 0.6, 0.035, 0.015, 0.5, 3)

crear_malla("NJ_Tronco", T_V, T_F, T_UV, M_CORTEZA)

# ---------------------------------------------------------------- copa
# Cúpula algo aplastada y con lóbulos: más ancha que alta, la falda baja hasta ~0,9 m
CX = 0.0
CY = 0.0
CZ = 2.2
RX = 1.85
RZ_ARR = 1.5     # semieje hacia arriba
RZ_ABA = 1.2     # semieje hacia abajo (la falda)

def radio(th, z):
    # irregularidad suave por dirección: copa de árbol podado, no esfera perfecta
    return 1.0 + 0.09 * math.sin(3.0 * th + 0.7) + 0.06 * math.sin(5.0 * th + 2.1 + z * 2.0) + 0.05 * math.cos(2.0 * th - z * 3.0)

def punto_copa(th, z, k):
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    f = radio(th, z) * k
    rz = RZ_ARR
    if z < 0:
        rz = RZ_ABA
    return [CX + math.cos(th) * rr * RX * f, CY + math.sin(th) * rr * RX * f, CZ + z * rz * f]

# Núcleo oscuro: tapa los huecos entre tarjetas (la sombra interior de la copa)
bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=9, radius=1.0, location=(CX, CY, CZ + 0.05))
nuc = bpy.context.active_object
nuc.name = "NJ_Copa_Interior"
nuc.scale = (RX * 0.86, RX * 0.86, RZ_ARR * 0.86)
nuc.data.materials.append(M_INTERIOR)

F_V = []
F_F = []
F_UV = []

def tarjeta(c, n, ancho, clave, giro):
    r = UV[clave]
    alto = ancho / r[4]
    ref = [0.0, 0.0, 1.0]
    if abs(n[2]) > 0.92:
        ref = [1.0, 0.0, 0.0]
    der = norm(cruz(ref, n))
    arr = cruz(n, der)
    # giro alrededor de la normal
    cg = math.cos(giro)
    sg = math.sin(giro)
    d2 = [der[0] * cg + arr[0] * sg, der[1] * cg + arr[1] * sg, der[2] * cg + arr[2] * sg]
    a2 = [arr[0] * cg - der[0] * sg, arr[1] * cg - der[1] * sg, arr[2] * cg - der[2] * sg]
    hw = ancho * 0.5
    hh = alto * 0.5
    b = len(F_V)
    F_V.append(suma(suma(c, d2, -hw), a2, -hh))
    F_V.append(suma(suma(c, d2, hw), a2, -hh))
    F_V.append(suma(suma(c, d2, hw), a2, hh))
    F_V.append(suma(suma(c, d2, -hw), a2, hh))
    F_F.append([b, b + 1, b + 2, b + 3])
    F_UV.append((r[0], r[1]))
    F_UV.append((r[2], r[1]))
    F_UV.append((r[2], r[3]))
    F_UV.append((r[0], r[3]))

# Capa exterior: puntos repartidos en espiral de Fibonacci por la superficie
N_EXT = 120
oro = math.pi * (3.0 - math.sqrt(5.0))
for i in range(N_EXT):
    z = 1.0 - 1.8 * (i + 0.5) / N_EXT          # de arriba (1) hasta -0,8
    th = oro * i
    p = punto_copa(th, z, 0.93 + rnd(i, 1) * 0.08)
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    # normal hacia fuera, con bastante desorden para que pocas tarjetas queden de canto
    n = norm([math.cos(th) * rr + (rnd(i, 2) - 0.5) * 0.45, math.sin(th) * rr + (rnd(i, 3) - 0.5) * 0.45, z * 0.85 + (rnd(i, 18) - 0.5) * 0.3])
    n = sesgar(limitar(n, th, 0.62), i)
    if z > 0.75:
        p = punto_copa(th, z, 0.86)
    clave = GRANDES[int(rnd(i, 4) * len(GRANDES)) % len(GRANDES)]
    ancho = 1.2 + rnd(i, 5) * 0.4
    tarjeta(p, n, ancho, clave, (rnd(i, 6) - 0.5) * 0.7)

# Capa interior cruzada: rellena la copa vista desde cualquier ángulo
N_INT = 30
for i in range(N_INT):
    th = rnd(i, 7) * 2.0 * math.pi
    z = (rnd(i, 9) - 0.35) * 1.1
    p = punto_copa(th, z, 0.3 + rnd(i, 8) * 0.25)
    # tarjetas inclinadas a medio camino entre radial y tangencial, sin asomar fuera de la copa
    n = norm([math.cos(th + 0.8), math.sin(th + 0.8), (rnd(i, 10) - 0.5) * 0.8])
    n = limitar(n, th, 0.6)
    clave = GRANDES[int(rnd(i, 11) * len(GRANDES)) % len(GRANDES)]
    tarjeta(p, n, 0.8 + rnd(i, 12) * 0.25, clave, (rnd(i, 13) - 0.5) * 0.6)

# Ramitas sueltas en el borde: rompen la silueta redonda
N_RAM = 44
for i in range(N_RAM):
    th = oro * i * 2.3 + 0.4
    z = 0.85 - 1.6 * rnd(i, 14)
    p = punto_copa(th, z, 1.0 + rnd(i, 19) * 0.06)
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    n = norm([math.cos(th) * rr + (rnd(i, 20) - 0.5) * 0.35, math.sin(th) * rr + (rnd(i, 21) - 0.5) * 0.35, z * 0.4])
    n = sesgar(limitar(n, th, 0.6), i + 7)
    clave = RAMITAS[int(rnd(i, 15) * len(RAMITAS)) % len(RAMITAS)]
    tarjeta(p, n, 0.55 + rnd(i, 16) * 0.3, clave, (rnd(i, 17) - 0.5) * 0.9)

# Ramitas que cuelgan bajo la falda (boca abajo): la copa no acaba en un corte recto
N_COL = 18
for i in range(N_COL):
    th = 2.0 * math.pi * i / N_COL + rnd(i, 22) * 0.3
    z = -0.72 - rnd(i, 23) * 0.15
    p = punto_copa(th, z, 0.95)
    p[2] = p[2] - 0.15
    n = sesgar(norm([math.cos(th), math.sin(th), -0.25]), i + 3)
    clave = RAMITAS[int(rnd(i, 24) * len(RAMITAS)) % len(RAMITAS)]
    tarjeta(p, n, 0.6 + rnd(i, 25) * 0.25, clave, math.pi + (rnd(i, 26) - 0.5) * 0.8)

crear_malla("NJ_Follaje", F_V, F_F, F_UV, M_HOJAS)

print("Naranjo listo")
