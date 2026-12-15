"""Pasa las animaciones de una pieza de Armaduras-glb a un personaje animado de salon-3d.

Uso:
    python3 pasar_animaciones.py personaje_animado.glb pieza_armadura.glb salida.glb [conservar=0] [abrir=0] [sin_abrir=run,...]

personaje_animado.glb: un GLB exportado con "Animar" humanoide (19 huesos: Hips, Spine, Chest,
Neck, Head, Left/RightShoulder, Arm, ForeArm, Hand, UpLeg, Leg, Foot), con los huesos sin giro
en reposo. pieza_armadura.glb: cualquier pieza del repositorio Armaduras-glb (todas llevan las
mismas 14 animaciones sobre Pelvis, Torso, Neck, Head, Shoulder, Elbow, Wrist, Hip, Knee y
Ankle). conservar=1 deja también las animaciones que ya tenía el personaje.
IGUALAR=1 (variable de entorno): en vez de "abrir", cada tramo del brazo (brazo y antebrazo)
se gira en su pose de reposo hasta apuntar como el de la armadura: así los brazos y lo que
lleve la mano (la espada de las armaduras va en la muñeca, hoja hacia +Z local) se mueven
igual que en Armaduras-glb. PREFIJO=armadura_ pone ese prefijo a los nombres y, con
conservar=1, quita antes las animaciones del personaje que ya lo llevaban.
abrir: grados que se separan los brazos del cuerpo (hacia fuera, de lado) en todas las
animaciones; para un personaje más ancho de hombros que el de las armaduras (capa, hombreras),
cuyos brazos si no se meten en el tronco. sin_abrir: animaciones que se dejan como vienen.

Cómo se pasan: para cada articulación se mide su giro en el mundo respecto a la pose de
reposo de la armadura (delta = mundo(t) · mundo_reposo⁻¹) y se pone ese mismo giro en el
mundo al hueso del personaje; el giro local sale de quitarle el de su padre. Así no importa
que los brazos estén en otra postura de reposo. La pelvis sube y baja escalada por el largo
de las piernas de cada uno. Los dos miran a +Z (glTF), con la izquierda del personaje en +X.
"""
import json
import struct
import sys

import numpy as np

MAPA = {  # hueso del personaje: articulación de la armadura
    'Hips': 'Pelvis', 'Spine': 'Torso', 'Neck': 'Neck', 'Head': 'Head',
    'LeftArm': 'Shoulder_L', 'LeftForeArm': 'Elbow_L', 'LeftHand': 'Wrist_L',
    'RightArm': 'Shoulder_R', 'RightForeArm': 'Elbow_R', 'RightHand': 'Wrist_R',
    'LeftUpLeg': 'Hip_L', 'LeftLeg': 'Knee_L', 'LeftFoot': 'Ankle_L',
    'RightUpLeg': 'Hip_R', 'RightLeg': 'Knee_R', 'RightFoot': 'Ankle_R',
}


def leer(p):
    f = open(p, 'rb').read()
    n = struct.unpack('<I', f[12:16])[0]
    g = json.loads(f[20:20 + n])
    o = 20 + n
    bin_ = b''
    if o < len(f):
        m = struct.unpack('<I', f[o:o + 4])[0]
        bin_ = f[o + 8:o + 8 + m]
    return g, bytearray(bin_)


def acc(g, b, i):
    a = g['accessors'][i]
    v = g['bufferViews'][a['bufferView']]
    k = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
    dt = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5122: np.int16, 5120: np.int8}[a['componentType']]
    off = v.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = v.get('byteStride', 0)
    isz = np.dtype(dt).itemsize
    if stride and stride != k * isz:
        out = np.array([np.frombuffer(b, dt, k, off + i2 * stride) for i2 in range(a['count'])])
    else:
        out = np.frombuffer(b, dt, a['count'] * k, off).reshape(a['count'], k)
    out = out.astype(np.float64)
    if a.get('normalized'):
        out = out / {np.int16: 32767.0, np.int8: 127.0, np.uint16: 65535.0, np.uint8: 255.0}[dt]
    return out


def qmul(a, b):
    x1, y1, z1, w1 = np.moveaxis(a, -1, 0)
    x2, y2, z2, w2 = np.moveaxis(b, -1, 0)
    return np.stack([w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
                     w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
                     w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2], -1)


def qinv(q):
    return q * np.array([-1, -1, -1, 1.0])


def q_entre(a, b):
    # giro mínimo que lleva la dirección a a la b
    a = np.asarray(a, float) / np.linalg.norm(a)
    b = np.asarray(b, float) / np.linalg.norm(b)
    c = np.cross(a, b)
    w = 1.0 + float(np.dot(a, b))
    if w < 1e-8:
        c = np.cross(a, [1.0, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1.0, 0])
        w = 0.0
    q = np.array([c[0], c[1], c[2], w])
    return q / np.linalg.norm(q)


def mundo_reposo(nodes, padre, i):
    # posición y giro en el mundo de un nodo en reposo
    p = np.zeros(3)
    q = np.array([0, 0, 0, 1.0])
    cadena = []
    while i is not None:
        cadena.append(i)
        i = padre.get(i)
    for j in reversed(cadena):
        t = np.array(nodes[j].get('translation', [0, 0, 0.0]))
        p = p + rotar(q, t)
        q = qmul(q, np.array(nodes[j].get('rotation', [0, 0, 0, 1.0])))
    return p, q


def rotar(q, v):
    u = np.asarray(q[:3]); w = q[3]
    v = np.asarray(v, float)
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def slerp_tabla(t, tt, qs):
    # interpola cuaterniones de una tabla (tt, qs) en los tiempos t
    out = np.zeros((len(t), 4))
    for i, x in enumerate(t):
        j = int(np.clip(np.searchsorted(tt, x) - 1, 0, len(tt) - 2)) if len(tt) > 1 else 0
        if len(tt) == 1:
            out[i] = qs[0]
            continue
        u = float(np.clip((x - tt[j]) / max(tt[j + 1] - tt[j], 1e-9), 0, 1))
        a, b = qs[j], qs[j + 1].copy()
        if np.dot(a, b) < 0:
            b = -b
        q = a * (1 - u) + b * u
        out[i] = q / np.linalg.norm(q)
    return out


def main():
    pers, arm, sal = sys.argv[1], sys.argv[2], sys.argv[3]
    conservar = len(sys.argv) > 4 and sys.argv[4] == '1'
    abrir = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    sin_abrir = set(sys.argv[6].split(',')) if len(sys.argv) > 6 and sys.argv[6] else set()
    G, B = leer(pers)
    A, AB = leer(arm)
    an = A['nodes']
    nombre_a = {nd.get('name'): i for i, nd in enumerate(an)}
    padre_a = {}
    for i, nd in enumerate(an):
        for c in nd.get('children', []):
            padre_a[c] = i
    rest_q = {i: np.array(nd.get('rotation', [0, 0, 0, 1.0])) for i, nd in enumerate(an)}
    rest_t = {i: np.array(nd.get('translation', [0, 0, 0.0])) for i, nd in enumerate(an)}

    gn = G['nodes']
    nombre_g = {nd.get('name'): i for i, nd in enumerate(gn)}
    padre_g = {}
    for i, nd in enumerate(gn):
        for c in nd.get('children', []):
            padre_g[c] = i
    huesos = [nombre_g[h] for h in ['Hips', 'Spine', 'Chest', 'Neck', 'Head', 'RightShoulder', 'RightArm',
                                    'RightForeArm', 'RightHand', 'LeftShoulder', 'LeftArm', 'LeftForeArm',
                                    'LeftHand', 'RightUpLeg', 'RightLeg', 'RightFoot', 'LeftUpLeg', 'LeftLeg', 'LeftFoot']]
    for h in huesos:
        r = gn[h].get('rotation', [0, 0, 0, 1])
        if abs(r[3]) < 0.9999:
            sys.exit('El hueso %s tiene giro en reposo: esta herramienta espera huesos sin giro' % gn[h]['name'])

    # escala de la subida y bajada de la pelvis: largo de pierna del personaje / de la armadura
    def largo(nodes, ids):
        return sum(np.linalg.norm(nodes[i].get('translation', [0, 0, 0])) for i in ids)
    pierna_g = largo(gn, [nombre_g['LeftLeg'], nombre_g['LeftFoot']])
    pierna_a = largo(an, [nombre_a['Knee_L'], nombre_a['Ankle_L']])
    k_pelvis = pierna_g / pierna_a
    print('escala de la pelvis %.3f' % k_pelvis)

    import os
    igualar = os.environ.get('IGUALAR') == '1'
    prefijo = os.environ.get('PREFIJO', '')
    correccion = {}
    if igualar:
        for lado, L in (('Right', 'R'), ('Left', 'L')):
            pg = {h: mundo_reposo(gn, padre_g, nombre_g[lado + h])[0] for h in ('Arm', 'ForeArm', 'Hand')}
            pa = {h: mundo_reposo(an, padre_a, nombre_a[h + '_' + L])[0] for h in ('Shoulder', 'Elbow', 'Wrist')}
            ca = q_entre(pg['ForeArm'] - pg['Arm'], pa['Elbow'] - pa['Shoulder'])
            cf = q_entre(pg['Hand'] - pg['ForeArm'], pa['Wrist'] - pa['Elbow'])
            correccion[nombre_g[lado + 'Arm']] = ca
            correccion[nombre_g[lado + 'ForeArm']] = cf
            correccion[nombre_g[lado + 'Hand']] = cf
            # giro en reposo que debe tener lo que se lleva en la mano para que se mueva como en
            # la armadura: T = cf⁻¹ · giro de la muñeca de la armadura en reposo
            T = qmul(qinv(cf), mundo_reposo(an, padre_a, nombre_a['Wrist_' + L])[1])
            print('mano %s: giro en reposo de lo que lleva (x,y,z,w) %s' % (lado, np.round(T, 4).tolist()))
    nuevas = []
    for anim in A['animations']:
        canales = {}
        tiempos = set()
        for c in anim['channels']:
            s = anim['samplers'][c['sampler']]
            tt = acc(A, AB, s['input'])[:, 0]
            vv = acc(A, AB, s['output'])
            canales[(c['target']['node'], c['target']['path'])] = (tt, vv)
            tiempos.update(np.round(tt, 5).tolist())
        T = np.array(sorted(tiempos))
        nT = len(T)

        def local_q(i):
            if (i, 'rotation') in canales:
                tt, vv = canales[(i, 'rotation')]
                return slerp_tabla(T, tt, vv)
            return np.tile(rest_q[i], (nT, 1))

        cache = {}

        def mundo(i, reposo):
            key = (i, reposo)
            if key in cache:
                return cache[key]
            q = np.tile(rest_q[i], (nT, 1)) if reposo else local_q(i)
            if i in padre_a:
                q = qmul(mundo(padre_a[i], reposo), q)
            cache[key] = q
            return q

        # giro en el mundo de cada hueso del personaje
        W = {}
        for h in huesos:
            nm = gn[h]['name']
            if nm in MAPA:
                j = nombre_a[MAPA[nm]]
                W[h] = qmul(mundo(j, False), qinv(mundo(j, True)))
                lado = 1.0 if nm.startswith('Left') else -1.0
                if abrir and anim['name'] not in sin_abrir and nm[len('Left' if lado > 0 else 'Right'):] in ('Arm', 'ForeArm', 'Hand'):
                    # el brazo entero se abre en su pose de reposo (giro sobre el eje Z, hacia fuera)
                    a = np.radians(abrir) * lado / 2
                    W[h] = qmul(W[h], np.tile([0, 0, np.sin(a), np.cos(a)], (nT, 1)))
                if h in correccion:
                    W[h] = qmul(W[h], np.tile(correccion[h], (nT, 1)))
            else:
                W[h] = None   # sin pareja: sigue a su padre
        sal_canales = []
        for h in huesos:
            p = padre_g.get(h)
            wp = None
            while p is not None and p in W:
                wp = W[p] if W[p] is not None else None
                if wp is not None:
                    break
                p = padre_g.get(p)
            if W[h] is None:
                continue
            q = W[h] if wp is None else qmul(qinv(wp), W[h])
            # continuidad del signo
            for i in range(1, nT):
                if np.dot(q[i - 1], q[i]) < 0:
                    q[i] = -q[i]
            sal_canales.append((h, 'rotation', q))
        # los huesos sin pareja dejan su giro local en cero: el padre de un hueso mapeado se toma
        # como el último antepasado con giro, y los intermedios (Chest, *Shoulder) quedan quietos
        jp = nombre_a['Pelvis']
        if (jp, 'translation') in canales:
            tt, vv = canales[(jp, 'translation')]
            tr = np.stack([np.interp(T, tt, vv[:, d]) for d in range(3)], -1)
            base = np.array(gn[nombre_g['Hips']].get('translation', [0, 0, 0]))
            sal_canales.append((nombre_g['Hips'], 'translation', base + (tr - rest_t[jp]) * k_pelvis))
        nuevas.append((prefijo + anim['name'], T, sal_canales))

    # escribir: los datos nuevos se añaden al final del buffer
    if not conservar:
        G['animations'] = []
    elif prefijo:
        G['animations'] = [a for a in G.get('animations', []) if not a['name'].startswith(prefijo)]
    G.setdefault('animations', [])

    def añadir(arr, tipo):
        nonlocal B
        while len(B) % 4:
            B.append(0)
        off = len(B)
        a32 = np.ascontiguousarray(arr, dtype=np.float32)
        B += a32.tobytes()
        G['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': a32.nbytes})
        d = {'bufferView': len(G['bufferViews']) - 1, 'componentType': 5126, 'count': len(a32), 'type': tipo}
        if tipo == 'SCALAR':
            d['min'] = [float(a32.min())]
            d['max'] = [float(a32.max())]
        G['accessors'].append(d)
        return len(G['accessors']) - 1

    for nombre, T, can in nuevas:
        it = añadir(T.reshape(-1, 1), 'SCALAR')
        samplers, channels = [], []
        for nodo, path, v in can:
            io = añadir(v, 'VEC4' if path == 'rotation' else 'VEC3')
            samplers.append({'input': it, 'output': io, 'interpolation': 'LINEAR'})
            channels.append({'sampler': len(samplers) - 1, 'target': {'node': nodo, 'path': path}})
        G['animations'].append({'name': nombre, 'samplers': samplers, 'channels': channels})
    G['buffers'][0]['byteLength'] = len(B)
    js = json.dumps(G, separators=(',', ':')).encode()
    while len(js) % 4:
        js += b' '
    while len(B) % 4:
        B.append(0)
    total = 12 + 8 + len(js) + 8 + len(B)
    with open(sal, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
        f.write(struct.pack('<II', len(B), 0x004E4942) + bytes(B))
    print('animaciones:', [a['name'] for a in G['animations']])


if __name__ == '__main__':
    main()
