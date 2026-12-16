"""Tela que se mueve como tela: huesos propios + movimiento simulado y grabado en cada animación.

Para paños, faldones, capas, colas o pelo largo de un personaje animado (GLB con esqueleto):

1. Añade a cada paño una cadena de huesos que cuelga de un hueso del cuerpo (p. ej. Hips).
2. Pasa los vértices del paño a esos huesos, con fundido arriba (donde se cose al cuerpo) y en los
   lados (donde sigue la ropa de alrededor); el resto conserva sus pesos.
3. En cada animación simula la cadena como partículas con peso (verlet): gravedad, inercia,
   amortiguación, un muelle que la devuelve a su sitio respecto al cuerpo, choques con cápsulas
   (muslos) y un plano que no la deja meterse en el cuerpo.
4. Graba el giro de cada hueso de la cadena como pistas de la animación. El GLB lleva el
   movimiento dentro: lo reproduce cualquier visor o motor sin programar nada.

Uso: python3 tela_huesos.py config.json entrada.glb salida.glb
     VER=1 ... imprime, por animación, cuánto se aparta la punta de cada paño
     SOLO=armadura_run,armadura_kick ... simula solo esas (para probar ajustes)

config.json (coordenadas del GLB en reposo: x = derecha del modelo, y = arriba, z = delante):
{
  "malla": "SO_Cuerpo",               # nodo con la malla del paño
  "padre": "Hips",                     # hueso del que cuelga
  "fps": 30,                           # muestras por segundo de las pistas nuevas
  "capsulas": [["RightUpLeg", "RightLeg", 0.09], ...],   # hueso inicio, hueso fin, radio (m)
  "panos": [{
     "nombre": "Tela_Delante",
     "puntos": [[0, 0.93, 0.15], [0, 0.81, 0.15], ...],  # articulaciones de arriba abajo (la
                                                          # última es la punta, sin hueso)
     "zona": {"x": 0.09, "fundido_x": 0.03,               # |x| <= 0.09 entero, se funde hasta 0.12
              "y_arriba": 0.93, "y_lleno": 0.80,          # peso 0 en y_arriba, entero en y_lleno
              "y_abajo": 0.40, "z_min": 0.04,             # z_min / z_max: qué cara (delante/detrás)
              "recorte": [[0.62, 0.068]]},                # bajo la entrepierna, solo el paño suelto
     "ancho": 0.1,                     # medio ancho del paño para los choques (pequeño: solo el
                                       # centro choca; si no, un muslo levantado se lleva el paño entero)
     "angulo_max": 50,                 # grados que puede apartarse cada tramo de su sitio
     "rigidez": 25, "amortiguacion": 4, "gravedad": 9.8,
     "lado": 1                         # 1: no pasa por detrás de su sitio (paño de delante);
  }]                                   # -1: no pasa por delante (paño de detrás); 0: libre
}
"""
import json
import os
import sys

import numpy as np
import pygltflib


# ---------------------------------------------------------------- cuaterniones (x, y, z, w)
def qmul(a, b):
    ax, ay, az, aw = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bx, by, bz, bw = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw * bx + ax * bw + ay * bz - az * by,
                     aw * by - ax * bz + ay * bw + az * bx,
                     aw * bz + ax * by - ay * bx + az * bw,
                     aw * bw - ax * bx - ay * by - az * bz], -1)


def qinv(q):
    return q * np.array([-1, -1, -1, 1.0])


def qrot(q, v):
    u, w = q[:3], q[3]
    return v + 2 * np.cross(u, np.cross(u, v) + w * v)


def q_entre(a, b):
    """giro mínimo que lleva la dirección a a la b"""
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    c = np.dot(a, b)
    if c < -0.999999:
        eje = np.cross(a, [1, 0, 0])
        if np.linalg.norm(eje) < 1e-6:
            eje = np.cross(a, [0, 1, 0])
        eje /= np.linalg.norm(eje)
        return np.array([*eje, 0.0])
    q = np.array([*np.cross(a, b), 1 + c])
    return q / np.linalg.norm(q)


def slerp_n(q0, q1, f):
    if np.dot(q0, q1) < 0:
        q1 = -q1
    q = q0 * (1 - f) + q1 * f
    return q / np.linalg.norm(q)


# ---------------------------------------------------------------- GLB
class Glb:
    def __init__(self, ruta):
        self.g = pygltflib.GLTF2().load(ruta)
        self.blob = bytearray(self.g.binary_blob())

    def leer(self, i):
        g = self.g; a = g.accessors[i]; bv = g.bufferViews[a.bufferView]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a.type]
        dt = {5126: np.float32, 5123: np.uint16, 5121: np.uint8, 5125: np.uint32}[a.componentType]
        it = np.dtype(dt).itemsize
        st = bv.byteStride or n * it
        off = (bv.byteOffset or 0) + (a.byteOffset or 0)
        raw = np.frombuffer(bytes(self.blob), np.uint8, st * (a.count - 1) + n * it, off)
        return np.lib.stride_tricks.as_strided(raw, (a.count, n * it), (st, 1)).copy().view(dt).reshape(a.count, n)

    def escribir(self, i, arr):
        """sobrescribe un accesor contiguo con datos del mismo tamaño"""
        g = self.g; a = g.accessors[i]; bv = g.bufferViews[a.bufferView]
        assert not bv.byteStride or bv.byteStride == arr.dtype.itemsize * arr.shape[1]
        off = (bv.byteOffset or 0) + (a.byteOffset or 0)
        b = arr.tobytes(); self.blob[off:off + len(b)] = b

    def leer_pesos(self, prim):
        """articulaciones y pesos (0-1, suman 1) de una primitiva, sea cual sea su formato"""
        J = self.leer(prim.attributes.JOINTS_0).astype(int)
        W = self.leer(prim.attributes.WEIGHTS_0).astype(float)
        ct = self.g.accessors[prim.attributes.WEIGHTS_0].componentType
        if ct == 5123:
            W /= 65535.0
        elif ct == 5121:
            W /= 255.0
        return J, W / np.maximum(W.sum(1, keepdims=True), 1e-9)

    def escribir_pesos(self, prim, J, W):
        """escribe articulaciones y pesos en el mismo formato que tenían"""
        ja = self.g.accessors[prim.attributes.JOINTS_0]; wa = self.g.accessors[prim.attributes.WEIGHTS_0]
        assert J.max() < {5121: 256, 5123: 65536}[ja.componentType]
        self.escribir(prim.attributes.JOINTS_0, J.astype({5121: np.uint8, 5123: np.uint16}[ja.componentType]))
        if wa.componentType == 5126:
            self.escribir(prim.attributes.WEIGHTS_0, W.astype(np.float32))
        else:
            tope = 65535 if wa.componentType == 5123 else 255
            Wi = np.round(W * tope).astype(np.int64)
            Wi[np.arange(len(Wi)), Wi.argmax(1)] += tope - Wi.sum(1)       # que sumen exacto
            self.escribir(prim.attributes.WEIGHTS_0, Wi.astype(np.uint16 if tope == 65535 else np.uint8))

    def nuevo(self, arr, tipo, minmax=False):
        """añade un accesor float32 al final del buffer"""
        while len(self.blob) % 4:
            self.blob.append(0)
        arr = np.ascontiguousarray(arr, np.float32)
        bv = pygltflib.BufferView(buffer=0, byteOffset=len(self.blob), byteLength=arr.nbytes)
        self.blob.extend(arr.tobytes())
        self.g.bufferViews.append(bv)
        a = pygltflib.Accessor(bufferView=len(self.g.bufferViews) - 1, componentType=5126,
                               count=len(arr), type=tipo)
        if minmax:
            a.min = [float(x) for x in arr.min(0)]; a.max = [float(x) for x in arr.max(0)]
        self.g.accessors.append(a)
        return len(self.g.accessors) - 1

    def guardar(self, ruta):
        while len(self.blob) % 4:
            self.blob.append(0)
        self.g.buffers[0].byteLength = len(self.blob)
        self.g.set_binary_blob(bytes(self.blob))
        self.g.save_binary(ruta)


class Pose:
    """posiciones y giros en el mundo de los huesos en cualquier instante de una animación"""

    def __init__(self, glb, anim):
        g = glb.g
        self.g = g
        self.padre = {c: i for i, n in enumerate(g.nodes) for c in (n.children or [])}
        self.canal = {}
        if anim is not None:
            for ch in anim.channels:
                sm = anim.samplers[ch.sampler]
                self.canal[(ch.target.node, ch.target.path)] = (glb.leer(sm.input)[:, 0], glb.leer(sm.output))
        self.dur = max([t[-1] for t, _ in self.canal.values()] + [0])

    def local(self, i, t):
        n = self.g.nodes[i]
        T = np.array(n.translation or [0, 0, 0.0]); R = np.array(n.rotation or [0, 0, 0, 1.0])
        if (i, 'translation') in self.canal:
            ts, v = self.canal[(i, 'translation')]
            T = np.array([np.interp(t, ts, v[:, k]) for k in range(3)])
        if (i, 'rotation') in self.canal:
            ts, v = self.canal[(i, 'rotation')]
            k = int(np.clip(np.searchsorted(ts, t) - 1, 0, len(ts) - 1))
            if k + 1 < len(ts) and t > ts[k]:
                R = slerp_n(v[k].astype(float), v[k + 1].astype(float), (t - ts[k]) / (ts[k + 1] - ts[k]))
            else:
                R = v[min(k, len(ts) - 1)].astype(float)
        return T, R / np.linalg.norm(R)

    def mundo(self, i, t):
        cadena = []
        while i is not None:
            cadena.append(i); i = self.padre.get(i)
        P = np.zeros(3); Q = np.array([0, 0, 0, 1.0])
        for j in reversed(cadena):
            T, R = self.local(j, t)
            P = P + qrot(Q, T); Q = qmul(Q, R)
        return P, Q


def cerca_capsula(p, a, b):
    ab = b - a
    f = np.clip(np.dot(p - a, ab) / max(np.dot(ab, ab), 1e-12), 0, 1)
    return a + f * ab


def simular(pose, cfg, pano, idx_padre, caps):
    """devuelve los tiempos y, por hueso de la cadena, su giro local en cada tiempo"""
    pts = np.array(pano['puntos'], float)
    o = pts - pano['_padre_reposo']                 # puntos en el marco del padre (reposo sin giro)
    lon = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    r = [(o[i + 1] - o[i]) / lon[i] for i in range(len(lon))]
    k = pano.get('rigidez', 25.0); amort = pano.get('amortiguacion', 4.0)
    gvec = np.array([0, -pano.get('gravedad', 9.8), 0])
    hw = pano.get('ancho', 0.1); lado = pano.get('lado', 0)
    dt = 1 / 120.0
    dur = max(pose.dur, 1e-3)
    # ¿bucle? (la pose del principio y la del final coinciden)
    def firma(t):
        v = [pose.mundo(idx_padre, t)[0]]
        for c0, c1, _ in caps:
            v.append(pose.mundo(c1, t)[0])
        return np.concatenate(v)
    bucle = np.abs(firma(0) - firma(dur)).max() < 0.01
    previo = dur if bucle else 1.0                   # vuelta de calentamiento / 1 s quieto
    nsteps = int(np.ceil((previo + dur) / dt))
    P = None; Pa = None
    fps = cfg.get('fps', 30)
    tiempos = np.round(np.arange(0, dur + 1e-6, 1 / fps), 5)
    if tiempos[-1] < dur - 1e-4:
        tiempos = np.append(tiempos, dur)
    salida = {}
    desvio = 0.0
    sig = 0
    for s in range(nsteps + 1):
        tt = s * dt - previo                        # tiempo de la animación (< 0: calentamiento)
        ta = (tt % dur) if (bucle and tt < 0) else min(max(tt, 0.0), dur)
        Hp, Hq = pose.mundo(idx_padre, ta)
        obj = np.array([Hp + qrot(Hq, oi) for oi in o])
        if P is None:
            P = obj.copy(); Pa = obj.copy()
        V = (P - Pa); Pa = P.copy()
        acel = gvec + k * (obj - P)
        P = P + V * max(0.0, 1 - amort * dt) + acel * dt * dt
        P[0] = obj[0]
        cap_w = [(pose.mundo(c0, ta)[0], pose.mundo(c1, ta)[0], rad) for c0, c1, rad in caps]
        for _ in range(6):
            for i in range(len(lon)):               # largos fijos (la de arriba está cosida)
                d = P[i + 1] - P[i]; n = np.linalg.norm(d)
                if n > 1e-9:
                    P[i + 1] = P[i] + d * (lon[i] / n)
            for i in range(1, len(P)):
                for a, b, rad in cap_w:             # muslos: el paño tiene ancho (hw) en x
                    c = cerca_capsula(P[i], a, b)
                    dl = qrot(qinv(Hq), P[i] - c)
                    dl[0] = np.sign(dl[0]) * max(0.0, abs(dl[0]) - hw)
                    n = np.linalg.norm(dl)
                    if n < rad:
                        dl = dl / n * rad if n > 1e-9 else np.array([0, 0, rad * lado or rad])
                        dl[0] = qrot(qinv(Hq), P[i] - c)[0]
                        P[i] = c + qrot(Hq, dl)
            amax = np.radians(pano.get('angulo_max', 180))
            if amax < np.pi:                        # cada tramo se aparta como mucho amax de su
                for i in range(len(lon)):           # dirección en reposo respecto al cuerpo
                    rw = qrot(Hq, r[i]); d = P[i + 1] - P[i]; d = d / max(np.linalg.norm(d), 1e-9)
                    ang = np.arccos(np.clip(np.dot(rw, d), -1, 1))
                    if ang > amax:
                        eje = np.cross(rw, d); ne = np.linalg.norm(eje)
                        eje = eje / ne if ne > 1e-9 else np.array([1.0, 0, 0])
                        qa = np.array([*(eje * np.sin(amax / 2)), np.cos(amax / 2)])
                        P[i + 1] = P[i] + qrot(qa, rw) * lon[i]
            for i in range(1, len(P)):
                if lado:                            # no se mete en el cuerpo
                    loc = qrot(qinv(Hq), P[i] - Hp)
                    lim = o[i][2] - 0.03 * lado
                    if lado * (loc[2] - lim) < 0:
                        loc[2] = lim
                        P[i] = Hp + qrot(Hq, loc)
        if tt >= -1e-9 and sig < len(tiempos) and tt >= tiempos[sig] - dt / 2:
            W = []
            for i in range(len(lon)):
                W.append(qmul(q_entre(qrot(Hq, r[i]), P[i + 1] - P[i]), Hq))
            loc = [qmul(qinv(Hq), W[0])] + [qmul(qinv(W[i - 1]), W[i]) for i in range(1, len(W))]
            salida[sig] = np.array(loc)
            desvio = max(desvio, np.linalg.norm(P[-1] - obj[-1]))
            sig += 1
    while sig < len(tiempos):
        salida[sig] = salida[sig - 1]; sig += 1
    rot = np.array([salida[i] for i in range(len(tiempos))])   # (tiempos, huesos, 4)
    for b in range(1, len(rot)):                    # mismo hemisferio, sin saltos
        sg = np.sign(np.sum(rot[b] * rot[b - 1], -1)); sg[sg == 0] = 1
        rot[b] *= sg[:, None]
    return tiempos, rot, desvio, bucle


def main():
    cfg = json.load(open(sys.argv[1]))
    glb = Glb(sys.argv[2]); g = glb.g
    nombre = {n.name: i for i, n in enumerate(g.nodes)}
    idx_padre = nombre[cfg.get('padre', 'Hips')]
    reposo = Pose(glb, None)
    Hp, Hq = reposo.mundo(idx_padre, 0)
    assert np.allclose(Hq, [0, 0, 0, 1], atol=1e-5), 'el hueso padre tiene giro en reposo: no soportado'
    caps = [(nombre[a], nombre[b], r) for a, b, r in cfg.get('capsulas', [])]
    nodo = g.nodes[nombre[cfg['malla']]]
    prim = g.meshes[nodo.mesh].primitives[0]
    skin = g.skins[nodo.skin]
    pos = glb.leer(prim.attributes.POSITION).astype(float)
    J, Wt = glb.leer_pesos(prim)
    # el GLB puede ser la malla tal cual en reposo (matriz de enlace inversa = traslación)
    ibm = glb.leer(skin.inverseBindMatrices).reshape(-1, 4, 4).transpose(0, 2, 1)
    nuevos_ibm = []
    peso_total = np.zeros((len(pos), len(skin.joints) + 64))
    peso_total[np.arange(len(pos))[:, None], J] += Wt
    tela_c = np.zeros(len(pos))
    for pano in cfg['panos']:
        pts = np.array(pano['puntos'], float)
        pano['_padre_reposo'] = Hp
        # huesos de la cadena
        anterior = idx_padre; base = Hp
        pano['_huesos'] = []
        for i in range(len(pts) - 1):
            n = pygltflib.Node(name=f"{pano['nombre']}_{i}", translation=[float(x) for x in pts[i] - base])
            g.nodes.append(n); ni = len(g.nodes) - 1
            g.nodes[anterior].children = (g.nodes[anterior].children or []) + [ni]
            anterior = ni; base = pts[i]
            pano['_huesos'].append(ni)
            skin.joints.append(ni)
            m = np.eye(4); m[:3, 3] = -pts[i]
            nuevos_ibm.append(m)
        # pesos: fundido arriba y a los lados, y entre huesos por la altura
        z = pano['zona']
        c = np.clip((z['y_arriba'] - pos[:, 1]) / (z['y_arriba'] - z['y_lleno']), 0, 1)
        c = c * c * (3 - 2 * c)
        c *= np.clip((z['x'] + z.get('fundido_x', 0.03) - np.abs(pos[:, 0])) / z.get('fundido_x', 0.03), 0, 1)
        c *= (pos[:, 1] >= z.get('y_abajo', -9))
        for y_max, x_max in z.get('recorte', []):  # por debajo de y_max, solo |x| <= x_max (entre
            c *= ~((pos[:, 1] < y_max) & (np.abs(pos[:, 0]) > x_max))   # las piernas: no los muslos)
        if 'z_min' in z:
            c *= pos[:, 2] >= z['z_min']
        if 'z_max' in z:
            c *= pos[:, 2] <= z['z_max']
        ys = pts[:, 1]
        sp = np.interp(-pos[:, 1], -ys, np.arange(len(ys)))          # 0 arriba ... n-1 punta
        nb = len(pts) - 1
        cad = np.zeros((len(pos), nb))
        for b in range(nb):
            cad[:, b] = np.clip(1 - np.abs(sp - (b + 0.5)), 0, 1)
        cad[sp < 0.5, 0] = 1; cad[sp > nb - 0.5, nb - 1] = 1
        cad /= cad.sum(1, keepdims=True)
        sel = c > 1e-3
        pano['_vertices'] = int(sel.sum())
        primero = len(skin.joints) - nb
        peso_total[sel] *= (1 - c[sel])[:, None]
        for b in range(nb):
            peso_total[sel, primero + b] += c[sel] * cad[sel, b]
        tela_c = np.maximum(tela_c, c)
    # 4 influencias como mucho
    orden = np.argsort(-peso_total, 1)[:, :4]
    Wn = np.take_along_axis(peso_total, orden, 1)
    Wn /= np.maximum(Wn.sum(1, keepdims=True), 1e-9)
    Jn = np.where(Wn > 0, orden, 0)
    glb.escribir_pesos(prim, Jn, Wn)
    todas = np.concatenate([ibm, np.array(nuevos_ibm)]).transpose(0, 2, 1).reshape(-1, 16)
    skin.inverseBindMatrices = glb.nuevo(todas, 'MAT4')
    print('vértices de tela', {p['nombre']: p['_vertices'] for p in cfg['panos']})
    # simulación por animación
    ver = bool(os.environ.get('VER'))
    solo = [x for x in os.environ.get('SOLO', '').split(',') if x]
    for an in list(g.animations):
        if solo and an.name not in solo:            # SOLO=a,b para probar rápido
            continue
        pose = Pose(glb, an)
        for pano in cfg['panos']:
            t, rot, desvio, bucle = simular(pose, cfg, pano, idx_padre, caps)
            ti = glb.nuevo(t[:, None], 'SCALAR', minmax=True)
            for b, ni in enumerate(pano['_huesos']):
                oi = glb.nuevo(rot[:, b, :], 'VEC4')
                an.samplers.append(pygltflib.AnimationSampler(input=ti, output=oi, interpolation='LINEAR'))
                an.channels.append(pygltflib.AnimationChannel(
                    sampler=len(an.samplers) - 1, target=pygltflib.AnimationChannelTarget(node=ni, path='rotation')))
            if ver:
                print(f"  {an.name:32s} {pano['nombre']}: punta se aparta hasta {desvio * 100:.0f} cm{' (bucle)' if bucle else ''}")
    glb.guardar(sys.argv[3])
    print('guardado', sys.argv[3], round(len(glb.blob) / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
