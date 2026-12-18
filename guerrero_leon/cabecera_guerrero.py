import bpy
import math

# COORD_MODE: Z_UP
# ==============================================================================
# GUERRERO LEÓN (hoja de 4096 x 1024 con fondo transparente: imagen, profundidad, gris, metálico y
# normales): caballero con corona, armadura negra con adornos dorados y cabezas de león en el peto,
# las hombreras, los brazales y las musleras, gemas turquesa, cota de malla, gambesón acolchado,
# calzas oscuras con correas y botas altas. Hecho con Python desde las imágenes del usuario con el
# método del elfo mago y el soldado 2.
# ==============================================================================
# Escala 1,87 m con la corona (993 px: 0,00188 m por píxel). Color: la imagen (sin albedo aparte).
# Rugosidad (sacada del metálico y del color) y metálico: public/textures/guerrero_leon_atlas_mr.jpg.
# Cuerpo en relieve cerrado (rejilla de 4 px de la vista de frente; delante, gris del frente; detrás,
# gris de la espalda en el píxel espejo; ajustados al perfil). Brazos aparte ("GL_Brazo_*"), cabeza
# aparte, botas aparte con la forma del perfil y manos en 3D abiertas.
# Datos: guerrero_leon/generar_relieve.py; texturas: guerrero_leon/preparar_texturas.py.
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
HOJA = "guerrero_leon_atlas"
E = 1.87 / (1010 - 17)
SUELO = 1010
CX = 256         # eje del cuerpo en el frente
CB = 1792        # eje del cuerpo en la espalda
CYD = 1236       # centro del cuerpo en el perfil derecho (mira a la derecha)
CYI = 811.5      # centro del cuerpo en el perfil izquierdo (mira a la izquierda)
CT1 = 3372       # perfil con el brazo izquierdo levantado (mira a la izquierda)
CT2 = 3796       # perfil con el brazo derecho levantado (mira a la derecha)

def x_de(px):
    return (px - CX) * E

def z_de(py):
    return (SUELO - py) * E

def vista(eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso):
    return [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]

# Atlas de 1960 x 1005 a escala 1: cada vista es la hoja recortada (fila del atlas = fila - 10)
V_FRENTE = vista("y", -1, 0, 0, 485, 1005, x_de(15), x_de(500), z_de(10), z_de(1015), 1.3)
V_PERFIL_I = vista("x", 1, 485, 0, 730, 1005, (660 - CYI) * E, (905 - CYI) * E, z_de(10), z_de(1015), 0.8)
V_PERFIL_D = vista("x", -1, 730, 0, 975, 1005, -(1145 - CYD) * E, -(1390 - CYD) * E, z_de(10), z_de(1015), 0.8)
V_ESPALDA = vista("y", 1, 975, 0, 1470, 1005, (CB - 1545) * E, (CB - 2040) * E, z_de(10), z_de(1015), 1.3)
V_T_I = vista("x", 1, 1470, 0, 1715, 1005, (3220 - CT1) * E, (3465 - CT1) * E, z_de(10), z_de(1015), 0.8)
V_T_D = vista("x", -1, 1715, 0, 1960, 1005, -(3705 - CT2) * E, -(3950 - CT2) * E, z_de(10), z_de(1015), 0.8)

def material_foto(nombre, vistas, rugosidad=0.8):
    mat = material(nombre, (1.0, 1.0, 1.0, 1.0), rugosidad)
    mat.color_map = HOJA
    mat.color_map_views = vistas
    return mat

m_cuerpo = material_foto("GL_Cuerpo", [V_FRENTE, V_ESPALDA, V_T_D, V_T_I])
m_cabeza = material_foto("GL_Cabeza", [V_FRENTE, V_ESPALDA, V_PERFIL_D, V_PERFIL_I])
m_brazos = material_foto("GL_Brazos", [V_FRENTE, V_ESPALDA, V_PERFIL_D, V_PERFIL_I])
# ==========================================
# 2. RELIEVE CERRADO DESDE LA PROFUNDIDAD
# ==========================================
def relieve(nombre, filas, mat, paso, ajustes, pie=False, costura=None):
    # costura: claves (fila * 10000 + columna) de los nodos que comparte con otra pieza (el corte
    # cabeza/tronco a la altura de la barbilla). Ahí no se cierra el borde: esa pared, al suavizar,
    # oscurecía el borde y salía una línea alrededor de la cabeza
    # pie=True: relieve en el plano del perfil derecho (columna -> Y); los valores son X
    # filas: [fila_px, col0_px, n, n valores delante (mm), n valores detrás (mm)]
    # ajustes: [fila_px, col_px, dx, dz] en décimas de píxel: lleva los nodos del borde
    # al contorno exacto de la foto
    ajx = {}
    ajz = {}
    en_costura = {}
    if costura is not None:
        for k in costura:
            en_costura[k] = 1
    cos_v = {}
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
            cos_v[len(verts)] = en_costura.get(key, 0)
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
            if cos_v[a] == 0 or cos_v[b] == 0:
                caras.append((b, a, a + 1, b + 1))
    return malla(nombre, verts, caras, mat)



# --- Manos en 3D (método del elfo): ejes locales X = palma (hacia el cuerpo), Y = hacia el codo,
# Z = hacia atrás (el pulgar va delante). Se sacan de la muñeca y la punta de cada mano en el frente.
def ejes_mano(muneca, punta, lado):
    ey = unit(restar(muneca, punta))
    x0 = [-lado, 0.0, 0.0]
    ex = unit(restar(x0, por(ey, x0[0] * ey[0] + x0[1] * ey[1] + x0[2] * ey[2])))
    ez = cruz(ex, ey)
    if lado < 0:
        ez = por(ez, -1.0)    # la derecha es la izquierda en espejo
    return ex, ey, ez

def en_mano(o, ex, ey, ez, l):
    return [o[0] + l[0] * ex[0] + l[1] * ey[0] + l[2] * ez[0],
            o[1] + l[0] * ex[1] + l[1] * ey[1] + l[2] * ez[1],
            o[2] + l[0] * ex[2] + l[1] * ey[2] + l[2] * ez[2]]

def spow(x, e):
    r = math.pow(abs(x), e)
    if x < 0:
        r = -r
    return r

def bloque(nombre, centro, ex, ey, ez, semi, mat, e=0.5, nu=14, nv=10):
    # Bloque redondeado (superelipsoide) con sus ejes: dorso de la mano
    verts = []
    caras = []
    for i in range(nv + 1):
        u = -math.pi / 2 + math.pi * i / nv
        for j in range(nu):
            v = -math.pi + 2 * math.pi * j / nu
            a = spow(math.cos(u), e) * spow(math.cos(v), e)
            b = spow(math.cos(u), e) * spow(math.sin(v), e)
            c = spow(math.sin(u), e)
            verts.append(en_mano(centro, ex, ey, ez, [a * semi[0], b * semi[1], c * semi[2]]))
    for i in range(nv):
        for j in range(nu):
            j2 = (j + 1) % nu
            caras.append((i * nu + j, i * nu + j2, (i + 1) * nu + j2, (i + 1) * nu + j))
    return malla(nombre, verts, caras, mat)

def dedo_arco(nombre, w, ex, ey, ez, z, cx, cy, rr, rad, mat):
    # Dedo que rodea la empuñadura (centro cx, cy en el plano X-Y de la mano)
    pts = [en_mano(w, ex, ey, ez, [-0.006, -0.084, z])]
    for g in [205, 240, 275, 310, 345, 380, 410]:
        a = math.radians(g)
        pts.append(en_mano(w, ex, ey, ez, [cx + rr * math.cos(a), cy + rr * math.sin(a), z]))
    radios = [rad * 1.05, rad, rad, rad * 0.98, rad * 0.95, rad * 0.9, rad * 0.75, rad * 0.45]
    tubo(nombre, pts, radios, mat, n=10)

def mano_cerrada(pref, w, ex, ey, ez, mat):
    tubo(pref + "_Munequera", [en_mano(w, ex, ey, ez, [0, 0.03, 0]), en_mano(w, ex, ey, ez, [0, 0.0, 0]),
                               en_mano(w, ex, ey, ez, [-0.002, -0.022, 0])], [0.04, 0.043, 0.039], mat, n=14)
    bloque(pref + "_Dorso", en_mano(w, ex, ey, ez, [-0.004, -0.05, 0.002]), ex, ey, ez,
           [0.021, 0.048, 0.047], mat)
    dedos = [[0.031, 0.031, 0.0115], [0.010, 0.032, 0.012], [-0.011, 0.031, 0.0115], [-0.030, 0.027, 0.0098]]
    for i in range(4):
        d = dedos[i]
        dedo_arco(pref + "_Dedo_" + str(i), w, ex, ey, ez, d[0], 0.036, -0.079, d[1], d[2], mat)
    pts = []
    for l in [[0.012, -0.03, 0.036], [0.035, -0.048, 0.05], [0.056, -0.066, 0.046], [0.066, -0.082, 0.03]]:
        pts.append(en_mano(w, ex, ey, ez, l))
    tubo(pref + "_Pulgar", pts, [0.014, 0.0125, 0.011, 0.007], mat, n=10)

def dedo_recto(nombre, w, ex, ey, ez, base, largos, curvas, rad, mat):
    # Dedo de tres falanges que se curva hacia la palma (+X) en cada nudillo
    p = list(base)
    ang = 0.0
    pts = [en_mano(w, ex, ey, ez, p)]
    radios = [rad * 1.05]
    for k in range(3):
        ang = ang + math.radians(curvas[k])
        d = [math.sin(ang), -math.cos(ang), 0.0]
        for paso in [0.5, 1.0]:
            q = [p[0] + d[0] * largos[k] * paso, p[1] + d[1] * largos[k] * paso, p[2]]
            pts.append(en_mano(w, ex, ey, ez, q))
            fin = 0.0
            if paso == 1.0:
                fin = 0.05
            radios.append(rad * (1.0 - 0.1 * k - fin))
        p = [p[0] + d[0] * largos[k], p[1] + d[1] * largos[k], p[2]]
    radios[-1] = rad * 0.5
    tubo(nombre, pts, radios, mat, n=10)

def mano_abierta(pref, w, ex, ey, ez, mat):
    tubo(pref + "_Munequera", [en_mano(w, ex, ey, ez, [0, 0.03, 0]), en_mano(w, ex, ey, ez, [0, 0.0, 0]),
                               en_mano(w, ex, ey, ez, [-0.002, -0.022, 0])], [0.04, 0.043, 0.039], mat, n=14)
    bloque(pref + "_Dorso", en_mano(w, ex, ey, ez, [-0.003, -0.05, 0.0]), ex, ey, ez, [0.019, 0.05, 0.046], mat)
    dedos = [[-0.031, 0.95, 0.0112], [-0.010, 1.0, 0.0118], [0.011, 0.95, 0.0112], [0.030, 0.78, 0.0098]]
    for i in range(4):
        d = dedos[i]
        dedo_recto(pref + "_Dedo_" + str(i), w, ex, ey, ez, [-0.002, -0.092, d[0]],
                   [0.045 * d[1], 0.030 * d[1], 0.024 * d[1]], [22, 38, 28], d[2], mat)
    pts = []
    for l in [[0.012, -0.025, -0.034], [0.03, -0.05, -0.05], [0.048, -0.072, -0.052], [0.06, -0.09, -0.045]]:
        pts.append(en_mano(w, ex, ey, ez, l))
    tubo(pref + "_Pulgar", pts, [0.015, 0.013, 0.011, 0.007], mat, n=10)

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
