import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# SOLDADO (hoja de 7 vistas + albedo + profundidad + rugosidad + metálico): caballero de
# armadura de placas plateada con filos dorados, cota de malla en los brazos, cinturones de
# cuero, faldón azul con tabardo rojo y espada larga en la mano derecha. Hecho con Python
# desde las imágenes del usuario.
# ==============================================================================
# Hoja (2576 x 644 px) alineada con sus mapas. Escala 0,0032 m por píxel (1,85 m de alto).
# Color: la IMAGEN REALISTA (public/textures/soldado_foto_atlas.jpg), elegida por el usuario como
# principal; soldado_albedo.py es la misma forma con el albedo (sin luces). Rugosidad y metálico:
# public/textures/soldado_atlas_mr.jpg (verde = rugosidad, azul = metálico), mismo encuadre.
# Cuerpo en relieve cerrado (rejilla de 3 px de la vista de frente y el borde ajustado al píxel
# exacto del contorno; delante, gris del frente; detrás, gris de la espalda en el píxel espejo;
# ajustados al perfil). Los brazos van aparte ("SO_Brazo_*"), por debajo de las hombreras.
# Costados del tronco: perfiles con el brazo levantado (sin el brazo tapando el costado); la
# hoja los trae los dos mirando a la derecha, así que el izquierdo es el espejo de uno de ellos.
# La mano derecha es un puño cerrado sobre la empuñadura; la espada es un relieve plano en el
# plano Y-Z con la foto de su vista. Las normales de la hoja no se usan (cada vista las da
# respecto a su cámara); la forma sale de la profundidad. La cenital no se usa en un bípedo.
# Datos: soldado/generar_relieve.py; texturas: soldado/preparar_texturas.py.
# Ejes: X = ancho (lado derecho del personaje en -X), Y = fondo (mira a -Y), Z = altura.
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.ops.render.set_engine(engine='BLENDER_EEVEE_NEXT', env_intensity=0.7, bloom=0.03)
bpy.ops.render.set_lighting(intensity=1.3, angle=40)
bpy.ops.render.set_ssao(intensity=1.1)

def material(nombre, color, rugosidad=0.6, metalico=0.0, barniz=0.0):
    mat = bpy.data.materials.new(name=nombre)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = rugosidad
        bsdf.inputs["Metallic"].default_value = metalico
        if barniz > 0:
            bsdf.inputs["Coat Weight"].default_value = barniz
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
        # une los vértices y suaviza las normales (si no, la piel sale a facetas)
        bpy.ops.object.shade_smooth()
    return asignar_mat(obj, mat)

def esfera(nombre, centro, radio, mat, escala=(1.0, 1.0, 1.0), segmentos=16, anillos=10):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segmentos, ring_count=anillos, radius=radio, location=centro)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = escala
    return asignar_mat(obj, mat)

def cono(nombre, centro, r1, r2, alto, mat, vertices=8, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=alto, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    return asignar_mat(obj, mat)

def caja(nombre, centro, tamano, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centro, rotation=rot)
    obj = bpy.context.active_object
    obj.name = nombre
    obj.scale = tamano
    return asignar_mat(obj, mat)

# --- Vectores ---
def sumar(a, b):
    return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]

def restar(a, b):
    return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]

def por(a, k):
    return [a[0] * k, a[1] * k, a[2] * k]

def cruz(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]

def unit(a):
    l = math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2])
    if l < 1e-9:
        return [0.0, 0.0, 1.0]
    return [a[0] / l, a[1] / l, a[2] / l]

def tubo(nombre, pts, radios, mat, n=12, aplastar=1.0):
    # Tubo liso que sigue una lista de puntos con un radio en cada uno (patas, dedos).
    # aplastar < 1 estrecha el tubo de lado (en X); puede ser un número o uno por punto.
    verts = []
    caras = []
    m = len(pts)
    for i in range(m):
        if i == 0:
            t = restar(pts[1], pts[0])
        elif i == m - 1:
            t = restar(pts[m - 1], pts[m - 2])
        else:
            t = restar(pts[i + 1], pts[i - 1])
        t = unit(t)
        ref = [1.0, 0.0, 0.0]
        if abs(t[0]) > 0.9:
            ref = [0.0, 1.0, 0.0]
        a = unit(cruz(t, ref))
        b = unit(cruz(t, a))
        r = radios[i]
        ap = aplastar
        if isinstance(aplastar, list):
            ap = aplastar[i]
        for k in range(n):
            ang = 2 * math.pi * k / n
            d = sumar(por(a, math.cos(ang) * r), por(b, math.sin(ang) * r))
            d[0] = d[0] * ap
            verts.append(sumar(pts[i], d))
    for i in range(m - 1):
        for k in range(n):
            k2 = (k + 1) % n
            caras.append((i * n + k, i * n + k2, (i + 1) * n + k2, (i + 1) * n + k))
    # tapas
    c0 = len(verts)
    verts.append(pts[0])
    c1 = len(verts)
    verts.append(pts[m - 1])
    for k in range(n):
        k2 = (k + 1) % n
        caras.append((c0, k2, k))
        caras.append((c1, (m - 1) * n + k, (m - 1) * n + k2))
    return malla(nombre, verts, caras, mat)

def interp(tabla, x, col):
    if x <= tabla[0][0]:
        return tabla[0][col]
    for i in range(len(tabla) - 1):
        a = tabla[i]
        b = tabla[i + 1]
        if x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0])
            return a[col] + (b[col] - a[col]) * t
    return tabla[len(tabla) - 1][col]

def aleta3d(nombre, contorno, grosor, mat):
    # Aleta plana a partir de su contorno en 3D; el centro es más grueso que los bordes.
    n = len(contorno)
    c = [0.0, 0.0, 0.0]
    for q in contorno:
        c = sumar(c, q)
    c = por(c, 1.0 / n)
    nrm = [0.0, 0.0, 0.0]
    for i in range(n):
        a = restar(contorno[i], c)
        b = restar(contorno[(i + 1) % n], c)
        nrm = sumar(nrm, cruz(a, b))
    nrm = unit(nrm)
    verts = []
    for q in contorno:
        verts.append(sumar(q, por(nrm, grosor * 0.15)))
        verts.append(sumar(q, por(nrm, -grosor * 0.15)))
    ia = len(verts)
    verts.append(sumar(c, por(nrm, grosor)))
    ib = len(verts)
    verts.append(sumar(c, por(nrm, -grosor)))
    caras = []
    for i in range(n):
        j = (i + 1) % n
        caras.append((ia, 2 * i, 2 * j))
        caras.append((ib, 2 * j + 1, 2 * i + 1))
        caras.append((2 * i, 2 * i + 1, 2 * j + 1, 2 * j))
    return malla(nombre, verts, caras, mat)

def plano_yz(puntos, x=0.0):
    out = []
    for q in puntos:
        out.append([x, q[0], q[1]])
def con_peso(v, peso):
    return [v[0], v[1], v[2], v[3], v[4], v[5], v[6], v[7], v[8], v[9], peso]

# ==========================================
# 1. ESCALA, ATLAS Y VISTAS
# ==========================================
HOJA = "soldado_foto_atlas"   # versión principal: imagen realista; soldado_albedo.py usa "soldado_atlas"
E = 0.0032
SUELO = 621
CX = 258         # eje del cuerpo en el frente
CB = 1269        # eje del cuerpo en la espalda
CYD = 896.5      # centro del cuerpo en el perfil derecho (mira a la derecha)
CYI = 636.5      # centro del cuerpo en el perfil izquierdo (mira a la izquierda)
CT6 = 2057.5     # perfil con el brazo hacia atrás (mira a la derecha)
CT7 = 2312.5     # perfil con el brazo hacia delante (mira a la derecha)

def x_de(px):
    return (px - CX) * E

def z_de(py):
    return (SUELO - py) * E

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

# Espada en la mano derecha: en el plano Y-Z, vertical, la empuñadura (fila 291, columna 455,5
# de la vista de la espada) en el puño
S_ESP = 0.70
X_ESP = x_de(139)
Z_AGARRE = z_de(374)
Y_MANO = -0.025

def y_esp(px):
    return Y_MANO + (px - 455.5) * S_ESP * E

def z_esp(py):
    return Z_AGARRE + (291 - py) * S_ESP * E

# Atlas de 1418 x 610 a escala 1: cada vista es la hoja recortada (fila del atlas = fila - 20)
V_FRENTE = vista("y", -1, 0, 0, 320, 610, x_de(100), x_de(420), z_de(20), z_de(630), 1.3)
V_PERFIL_I = vista("x", 1, 320, 0, 465, 610, (566 - CYI) * E, (711 - CYI) * E, z_de(20), z_de(630), 0.8)
V_PERFIL_D = vista("x", -1, 465, 0, 610, 610, -(823 - CYD) * E, -(968 - CYD) * E, z_de(20), z_de(630), 0.8)
V_ESPALDA = vista("y", 1, 610, 0, 910, 610, (CB - 1119) * E, (CB - 1419) * E, z_de(20), z_de(630), 1.3)
V_T_I = vista("x", 1, 910, 0, 1155, 610, -(1887 - CT6) * E, -(2132 - CT6) * E, z_de(20), z_de(630), 0.8)
V_T_D = vista("x", -1, 1155, 0, 1310, 610, -(2240 - CT7) * E, -(2395 - CT7) * E, z_de(20), z_de(630), 0.8)
V_ESPADA = vista("x", 0, 1310, 0, 1418, 610, y_esp(402), y_esp(510), z_esp(20), z_esp(630), 1.0)

def material_foto(nombre, vistas, rugosidad=0.8):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_cuerpo = material_foto("SO_Cuerpo", [V_FRENTE, V_ESPALDA, V_T_D, V_T_I])
m_cabeza = material_foto("SO_Cabeza", [V_FRENTE, V_ESPALDA, V_PERFIL_D, V_PERFIL_I])
m_brazos = material_foto("SO_Brazos", [V_FRENTE, V_ESPALDA, V_PERFIL_D, V_PERFIL_I])
m_espada = material_foto("SO_Espada_Foto", [V_ESPADA], 0.4)
# ==========================================
# 2. RELIEVE CERRADO DESDE LA PROFUNDIDAD
# ==========================================
def relieve(nombre, filas, mat, paso, ajustes, pie=False):
    # pie=True: relieve en el plano del perfil derecho (columna -> Y); los valores son X
    # filas: [fila_px, col0_px, n, n valores delante (mm), n valores detrás (mm)]
    # ajustes: [fila_px, col_px, dx, dz] en décimas de píxel: lleva los nodos del borde
    # al contorno exacto de la foto
    ajx = {}
    ajz = {}
    for a in ajustes:
        ajx[a[0] * 10000 + a[1]] = a[2] * 0.1
        ajz[a[0] * 10000 + a[1]] = a[3] * 0.1
    idx = {}
    verts = []
    for f in filas:
        r = f[0]
        c0 = f[1]
        n = f[2]
        for k in range(n):
            c = c0 + k * paso
            key = r * 10000 + c
            idx[key] = len(verts)
            cx = c + ajx.get(key, 0.0)
            rz = r + ajz.get(key, 0.0)
            if pie:
                verts.append([f[3 + k] * 0.001, -(cx - CYD) * E, z_de(rz)])
                verts.append([f[3 + n + k] * 0.001, -(cx - CYD) * E, z_de(rz)])
            else:
                verts.append([x_de(cx), f[3 + k] * 0.001, z_de(rz)])
                verts.append([x_de(cx), f[3 + n + k] * 0.001, z_de(rz)])
    caras = []
    bordes = {}
    claves = []
    def tri(a, b, c):
        # a, b, c en sentido antihorario visto de frente (cara delantera hacia -Y)
        caras.append((a, b, c))
        caras.append((c + 1, b + 1, a + 1))
        for e in [[a, b], [b, c], [c, a]]:
            if e[0] < e[1]:
                k = e[0] * 100000 + e[1]
            else:
                k = e[1] * 100000 + e[0]
            if k in bordes:
                bordes[k] = [0, 0]
            else:
                bordes[k] = [e[0], e[1]]
                claves.append(k)
    for f in filas:
        r = f[0]
        for k in range(f[2]):
            c = f[1] + k * paso
            tl = idx.get(r * 10000 + c, -1)
            tr = idx.get(r * 10000 + c + paso, -1)
            bl = idx.get((r + paso) * 10000 + c, -1)
            br = idx.get((r + paso) * 10000 + c + paso, -1)
            nv = 0
            for v in [tl, tr, bl, br]:
                if v >= 0:
                    nv = nv + 1
            if nv == 4:
                tri(bl, br, tr)
                tri(bl, tr, tl)
            elif nv == 3:
                if tl < 0:
                    tri(bl, br, tr)
                elif tr < 0:
                    tri(bl, br, tl)
                elif bl < 0:
                    tri(br, tr, tl)
                else:
                    tri(bl, tr, tl)
    # Paredes en el contorno: unen la cara delantera con la trasera
    for k in claves:
        e = bordes[k]
        if e[0] != e[1]:
            a = e[0]
            b = e[1]
            caras.append((b, a, a + 1, b + 1))
    return malla(nombre, verts, caras, mat)



def relieve_espada(nombre, filas, mat, paso):
    # Igual que relieve(), pero en el plano Y-Z de la espada: los valores son el grueso en X
    idx = {}
    verts = []
    for f in filas:
        r = f[0]
        n = f[2]
        for k in range(n):
            c = f[1] + k * paso
            idx[r * 10000 + c] = len(verts)
            verts.append([X_ESP + f[3 + k] * 0.001, y_esp(c), z_esp(r)])
            verts.append([X_ESP + f[3 + n + k] * 0.001, y_esp(c), z_esp(r)])
    caras = []
    for f in filas:
        r = f[0]
        for k in range(f[2]):
            c = f[1] + k * paso
            tl = idx.get(r * 10000 + c, -1)
            tr = idx.get(r * 10000 + c + paso, -1)
            bl = idx.get((r + paso) * 10000 + c, -1)
            br = idx.get((r + paso) * 10000 + c + paso, -1)
            tris = []
            if tl >= 0 and tr >= 0 and bl >= 0 and br >= 0:
                tris = [[bl, br, tr], [bl, tr, tl]]
            elif tl < 0 and tr >= 0 and bl >= 0 and br >= 0:
                tris = [[bl, br, tr]]
            elif tr < 0 and tl >= 0 and bl >= 0 and br >= 0:
                tris = [[bl, br, tl]]
            elif bl < 0 and tl >= 0 and tr >= 0 and br >= 0:
                tris = [[br, tr, tl]]
            elif br < 0 and tl >= 0 and tr >= 0 and bl >= 0:
                tris = [[bl, tr, tl]]
            for t in tris:
                caras.append((t[0], t[1], t[2]))
                caras.append((t[2] + 1, t[1] + 1, t[0] + 1))
    return malla(nombre, verts, caras, mat)

def puno(pref, centro, eje, palma, mat, r_mango=0.013, k=0.62):
    # Puño cerrado alrededor de un mango: palma hacia el cuerpo, cuatro dedos que lo rodean y el
    # pulgar cruzado por encima. eje = dirección del mango; palma = hacia dónde queda la palma.
    a = unit(eje)
    u = unit(restar(palma, por(a, palma[0] * a[0] + palma[1] * a[1] + palma[2] * a[2])))
    v = cruz(a, u)
    esfera(pref + "_Palma", sumar(centro, por(u, r_mango + 0.028 * k)), 1.0, mat,
           escala=(0.05 * k, 0.05 * k * 1.15, 0.05 * k * 1.6), segmentos=12, anillos=8)
    rd = 0.021 * k
    R = r_mango + rd * 0.8
    for d in range(4):
        t = (d - 1.5) * 0.043 * k
        pts = []
        for j in range(6):
            ang = math.radians(-20 + j * 48)
            dirr = sumar(por(u, math.cos(ang)), por(v, math.sin(ang)))
            pts.append(sumar(centro, sumar(por(a, t), por(dirr, R))))
        tubo(pref + "_Dedo_" + str(d), pts, [0.024 * k, rd, rd, rd, rd * 0.95, rd * 0.8], mat, n=8)
    pts = []
    for j in range(4):
        ang = math.radians(-60 - j * 40)
        dirr = sumar(por(u, math.cos(ang)), por(v, math.sin(ang)))
        pts.append(sumar(centro, sumar(por(a, (-0.075 + j * 0.012) * k), por(dirr, R * 1.05))))
    tubo(pref + "_Pulgar", pts, [0.024 * k, 0.022 * k, 0.02 * k, 0.016 * k], mat, n=8)
