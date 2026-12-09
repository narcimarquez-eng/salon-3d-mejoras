import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# NARANJO (Citrus x sinensis) — árbol ligero para juego, montado por niveles
# ==============================================================================
# Se construye como un árbol de verdad, todo con piezas de las dos láminas del usuario
# (fondo magenta quitado y juntadas en UNA imagen de 1024 px):
#   1. Base: el tronco en Y con su raíz (lámina 1, fila de troncos), en 3 planos cruzados.
#   2. Ramas madre: la rama en Y y el palo de la lámina 2, saliendo de la horquilla.
#   3. Ramillas finas en la punta de cada rama.
#   4. Matojos grandes en las puntas de las ramas (copa principal).
#   5. Matojos medianos rellenando entre ramas.
#   6. Ramitas pequeñas con azahar y naranjas por fuera: dan el borde fino de la copa.
# Imagen: /assets/naranjo/naranjo_atlas.png (la generan naranjo/atlas/*.py).
# Medidas de un naranjo adulto de huerto: ~3,6 m de alto, copa en cúpula de ~3,4 m de
# diámetro, tronco corto que se abre en Y a ~1,1 m. Medidas típicas, no de un árbol concreto.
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
    "tr2": [0.0049, 0.585, 0.1309, 0.9951, 0.307],
    "rm4": [0.1357, 0.7314, 0.248, 0.9951, 0.426],
    "rm5": [0.2529, 0.751, 0.3135, 0.9951, 0.248],
    "rm1": [0.6113, 0.8096, 0.6729, 0.9951, 0.332],
    "A": [0.6777, 0.8096, 0.9648, 0.9951, 1.547],
    "C": [0.3184, 0.8047, 0.6064, 0.9951, 1.513],
    "D": [0.0049, 0.4141, 0.2939, 0.5801, 1.741],
    "B": [0.2988, 0.4189, 0.542, 0.5801, 1.509],
    "G": [0.5469, 0.4189, 0.791, 0.5801, 1.515],
    "Bc": [0.0049, 0.2529, 0.2539, 0.4092, 1.594],
    "E": [0.7959, 0.4238, 0.9551, 0.5801, 1.019],
    "F": [0.2588, 0.2529, 0.4209, 0.4092, 1.038],
    "H": [0.5576, 0.2627, 0.7305, 0.4092, 1.18],
    "I": [0.7354, 0.2627, 0.918, 0.4092, 1.247],
    "t1": [0.0049, 0.1016, 0.1602, 0.248, 1.06],
    "t2": [0.4258, 0.2578, 0.5527, 0.4092, 0.839],
    "t3": [0.165, 0.1016, 0.3047, 0.248, 0.953],
    "t4": [0.3096, 0.1016, 0.4453, 0.248, 0.927],
    "s1": [0.1357, 0.585, 0.2764, 0.7266, 0.993],
    "s2": [0.2812, 0.585, 0.4111, 0.7266, 0.917],
    "s3": [0.416, 0.585, 0.5518, 0.7266, 0.959],
    "s4": [0.5566, 0.585, 0.6865, 0.7266, 0.917],
    "s5": [0.6914, 0.585, 0.8232, 0.7266, 0.931],
    "s6": [0.8281, 0.585, 0.9746, 0.7266, 1.034],
    "s7": [0.4502, 0.1064, 0.583, 0.248, 0.938],
}
GRANDES = ["A", "C", "D", "B", "G", "Bc"]
MEDIANOS = ["E", "F", "H", "I", "t1", "t3", "t4"]
RAMITAS = ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "t2", "t1", "t4"]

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

def elegir(lista, i, k):
    return lista[int(rnd(i, k) * len(lista)) % len(lista)]

def sesgar(n, i):
    # gira la normal +-35..55 grados sobre la vertical: en el contorno de la copa la tarjeta
    # se ve sesgada en vez de exactamente de canto (que en pantalla sale como una raya borrosa)
    a = 0.6 + rnd(i, 30) * 0.35
    if i % 2 == 0:
        a = -a
    ca = math.cos(a)
    sa = math.sin(a)
    return norm([n[0] * ca - n[1] * sa, n[0] * sa + n[1] * ca, n[2]])

def limitar(n, nz_max):
    # ninguna tarjeta casi horizontal: desde el lado se vería de canto
    if abs(n[2]) <= nz_max:
        return n
    h = math.sqrt(n[0] * n[0] + n[1] * n[1])
    hx = 1.0
    hy = 0.0
    if h > 1e-3:
        hx = n[0] / h
        hy = n[1] / h
    hz = math.sqrt(1.0 - nz_max * nz_max)
    sz = nz_max
    if n[2] < 0:
        sz = -nz_max
    return [hx * hz, hy * hz, sz]

def material_atlas(nombre):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Roughness"].default_value = 0.75
    bsdf.inputs["Metallic"].default_value = 0.0
    tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(ATLAS)
    mat.node_tree.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    mat.blend_method = 'CLIP'      # recorte por la transparencia de la imagen
    return mat

def material_color(nombre, color, rug):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = rug
    bsdf.inputs["Metallic"].default_value = 0.0
    return mat

M_ATLAS = material_atlas("NJ_Atlas")
M_INTERIOR = material_color("NJ_Interior", (0.02, 0.05, 0.012, 1.0), 0.9)

# Cada malla acumula sus tarjetas: [vértices, caras, uvs]
def malla_nueva():
    return [[], [], []]

def quad(m, p0, p1, p2, p3, clave):
    r = UV[clave]
    b = len(m[0])
    m[0].append(p0)
    m[0].append(p1)
    m[0].append(p2)
    m[0].append(p3)
    m[1].append([b, b + 1, b + 2, b + 3])
    m[2].append((r[0], r[1]))
    m[2].append((r[2], r[1]))
    m[2].append((r[2], r[3]))
    m[2].append((r[0], r[3]))

def tarjeta(m, c, n, arriba, ancho, clave):
    # tarjeta centrada en c, mirando a n, con el "arriba" de la imagen hacia 'arriba'
    alto = ancho / UV[clave][4]
    der = cruz(arriba, n)
    if math.sqrt(der[0] * der[0] + der[1] * der[1] + der[2] * der[2]) < 1e-3:
        der = cruz([0.0, 0.0, 1.0], n)
    der = norm(der)
    arr = cruz(n, der)
    hw = ancho * 0.5
    hh = alto * 0.5
    quad(m, suma(suma(c, der, -hw), arr, -hh), suma(suma(c, der, hw), arr, -hh),
         suma(suma(c, der, hw), arr, hh), suma(suma(c, der, -hw), arr, hh), clave)

def tarjeta_eje(m, base, d, largo, clave, giro):
    # tarjeta a lo largo de un eje (tronco, rama): el pie de la imagen en 'base'
    ancho = largo * UV[clave][4]
    ref = [0.0, 0.0, 1.0]
    if abs(d[2]) > 0.9:
        ref = [1.0, 0.0, 0.0]
    a = norm(cruz(d, ref))
    b = cruz(d, a)
    ca = math.cos(giro)
    sa = math.sin(giro)
    lado = [a[0] * ca + b[0] * sa, a[1] * ca + b[1] * sa, a[2] * ca + b[2] * sa]
    hw = ancho * 0.5
    tope = suma(base, d, largo)
    quad(m, suma(base, lado, -hw), suma(base, lado, hw), suma(tope, lado, hw), suma(tope, lado, -hw), clave)

def cruzadas(m, base, d, largo, clave, giro0, planos):
    for k in range(planos):
        tarjeta_eje(m, base, d, largo, clave, giro0 + math.pi * k / planos)

def crear(nombre, m, mat):
    me = bpy.data.meshes.new(nombre)
    me.from_pydata(m[0], [], m[1])
    capa = me.uv_layers.new(name="UVMap")
    for i in range(len(m[2])):
        capa.data[i].uv = m[2][i]
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

# ---------------------------------------------------------------- 1. tronco
MT = malla_nueva()
ALTO_TRONCO = 1.35
cruzadas(MT, [0.0, 0.0, -0.04], [0.0, 0.0, 1.0], ALTO_TRONCO, "tr2", 0.2, 3)

# ---------------------------------------------------------------- 2-3. ramas
# Cinco ramas madre desde la horquilla, abiertas 40-55 grados, y una ramilla en cada punta
PUNTAS = []
N_RAMAS = 5
for i in range(N_RAMAS):
    rumbo = 2.0 * math.pi * i / N_RAMAS + 0.35 + (rnd(i, 1) - 0.5) * 0.5
    apertura = math.radians(40.0 + rnd(i, 2) * 15.0)
    d = [math.cos(rumbo) * math.sin(apertura), math.sin(rumbo) * math.sin(apertura), math.cos(apertura)]
    base = [math.cos(rumbo) * 0.08, math.sin(rumbo) * 0.08, 1.02 + rnd(i, 3) * 0.12]
    largo = 1.15 + rnd(i, 4) * 0.3
    clave = "rm4"
    if i % 2 == 1:
        clave = "rm5"
    cruzadas(MT, base, d, largo, clave, rnd(i, 5) * 3.0, 2)
    punta = suma(base, d, largo * 0.92)
    # ramilla fina que sigue hacia fuera y arriba
    d2 = norm([d[0] * 1.2, d[1] * 1.2, d[2] + 0.35])
    cruzadas(MT, punta, d2, 0.65, "rm1", rnd(i, 6) * 3.0, 2)
    PUNTAS.append([punta, d, rumbo])
    PUNTAS.append([suma(punta, d2, 0.55), d2, rumbo])

crear("NJ_Tronco_Ramas", MT, M_ATLAS)

# ---------------------------------------------------------------- copa
CX = 0.0
CY = 0.0
CZ = 2.25
RX = 1.75
RZ_ARR = 1.4
RZ_ABA = 1.05

def radio(th, z):
    return 1.0 + 0.09 * math.sin(3.0 * th + 0.7) + 0.06 * math.sin(5.0 * th + 2.1 + z * 2.0) + 0.05 * math.cos(2.0 * th - z * 3.0)

def punto_copa(th, z, k):
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    f = radio(th, z) * k
    rz = RZ_ARR
    if z < 0:
        rz = RZ_ABA
    return [CX + math.cos(th) * rr * RX * f, CY + math.sin(th) * rr * RX * f, CZ + z * rz * f]

def arriba_de(th, z):
    # arriba de la imagen: vertical en los lados y hacia fuera en la coronilla,
    # así el tallo de cada ramita apunta hacia dentro de la copa
    s = max(0.0, z)
    return norm([math.cos(th) * s, math.sin(th) * s, 1.0 - s * 0.7])

# Núcleo oscuro pequeño: sombra interior, tapa huecos sin verse
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=(CX, CY, CZ + 0.1))
nuc = bpy.context.active_object
nuc.name = "NJ_Copa_Interior"
nuc.scale = (RX * 0.55, RX * 0.55, RZ_ARR * 0.55)
nuc.data.materials.append(M_INTERIOR)

MF = malla_nueva()
oro = math.pi * (3.0 - math.sqrt(5.0))

# 4. Matojos grandes en las puntas de las ramas
for i in range(len(PUNTAS)):
    p = PUNTAS[i][0]
    rumbo = PUNTAS[i][2]
    for k in range(2):
        th = rumbo + (k - 0.5) * 0.7 + (rnd(i, 7 + k) - 0.5) * 0.3
        c = suma(p, [math.cos(th), math.sin(th), 0.15], 0.18)
        n = sesgar(limitar(norm([math.cos(th), math.sin(th), 0.35]), 0.6), i * 2 + k)
        tarjeta(MF, c, n, [0.0, 0.0, 1.0], 1.15 + rnd(i, 9 + k) * 0.35, elegir(GRANDES, i * 2 + k, 11))

# Coronilla: matojos grandes que cierran la parte de arriba
N_TOP = 14
for i in range(N_TOP):
    th = 2.0 * math.pi * i / N_TOP + rnd(i, 12)
    z = 0.55 + rnd(i, 13) * 0.35
    c = punto_copa(th, z, 0.82)
    n = sesgar(limitar(norm([math.cos(th), math.sin(th), 1.2]), 0.62), i + 40)
    tarjeta(MF, c, n, arriba_de(th, z), 1.1 + rnd(i, 14) * 0.3, elegir(GRANDES, i, 15))

# Capa interior: matojos entre las ramas, para que por los huecos se vea follaje y no un fondo liso
N_INT = 40
for i in range(N_INT):
    th = oro * i * 2.9 + 0.3
    z = 0.8 - 1.4 * (i + 0.5) / N_INT
    c = punto_copa(th, z, 0.62 + rnd(i, 26) * 0.12)
    n = sesgar(limitar(norm([math.cos(th), math.sin(th), z * 0.6]), 0.6), i + 300)
    tarjeta(MF, c, n, arriba_de(th, z), 0.85 + rnd(i, 27) * 0.2, elegir(GRANDES, i, 28))

# 5. Matojos medianos rellenando la superficie (espiral de Fibonacci)
N_MED = 105
for i in range(N_MED):
    z = 0.95 - 1.75 * (i + 0.5) / N_MED
    th = oro * i
    c = punto_copa(th, z, 0.9 + rnd(i, 16) * 0.06)
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    n = norm([math.cos(th) * rr + (rnd(i, 17) - 0.5) * 0.4, math.sin(th) * rr + (rnd(i, 18) - 0.5) * 0.4, z * 0.85])
    n = sesgar(limitar(n, 0.62), i + 100)
    tarjeta(MF, c, n, arriba_de(th, z), 0.8 + rnd(i, 19) * 0.25, elegir(MEDIANOS, i, 20))

# 6. Ramitas pequeñas por fuera: borde fino e irregular, con azahar y naranjas
N_PEQ = 140
for i in range(N_PEQ):
    z = 0.98 - 1.85 * (i + 0.5) / N_PEQ
    th = oro * i * 1.7 + 0.9
    c = punto_copa(th, z, 1.0 + rnd(i, 21) * 0.07)
    rr = math.sqrt(max(0.0, 1.0 - z * z))
    n = norm([math.cos(th) * rr + (rnd(i, 22) - 0.5) * 0.4, math.sin(th) * rr + (rnd(i, 23) - 0.5) * 0.4, z * 0.6])
    n = sesgar(limitar(n, 0.6), i + 200)
    up = arriba_de(th, z)
    if z < -0.55:
        # bajo la falda cuelgan: imagen boca abajo
        up = [-up[0], -up[1], -up[2]]
    tarjeta(MF, c, n, up, 0.5 + rnd(i, 24) * 0.2, elegir(RAMITAS, i, 25))

crear("NJ_Follaje", MF, M_ATLAS)

print("Naranjo listo")
