"""Mueve huesos de un GLB animado (en reposo) sin mover la malla ni los huesos hijos.

Uso:
    python3 mover_huesos.py entrada.glb salida.glb Hueso=x,y,z [Hueso=x,y,z ...]

x,y,z: posición nueva del hueso en el mundo (glTF: Y arriba, metros). Sirve para poner el
giro de un hueso donde de verdad empieza su pieza: en un personaje con los brazos aparte y
la parte alta del brazo dentro del cuerpo (bajo una capa o una hombrera), el brazo gira desde
el hombro del esqueleto, por encima de la pieza, y al alzarlo se abre un hueco; con el hueso
"LeftArm"/"RightArm" en lo alto de la pieza del brazo, gira desde ahí y no se separa.

Cambia la posición local del hueso, la de sus hijos (que se quedan donde estaban) y su matriz
de enlace inversa en todas las pieles. Solo para huesos sin giro en reposo (los del "Animar"
humanoide de la app). Las animaciones de giro siguen valiendo; si alguna mueve la posición de
ese hueso, se avisa.
"""
import json
import struct
import sys

import numpy as np

from pasar_animaciones import acc, leer


def main():
    ent, sal = sys.argv[1], sys.argv[2]
    G, B = leer(ent)
    nodes = G['nodes']
    padre = {}
    for i, nd in enumerate(nodes):
        for c in nd.get('children', []):
            padre[c] = i
    nombre = {nd.get('name'): i for i, nd in enumerate(nodes)}

    def mundo(i):
        p = np.zeros(3)
        while i is not None:
            p = p + np.array(nodes[i].get('translation', [0, 0, 0.0]))
            i = padre.get(i)
        return p

    for arg in sys.argv[3:]:
        hueso, xyz = arg.split('=')
        nuevo = np.array([float(v) for v in xyz.split(',')])
        h = nombre[hueso]
        r = nodes[h].get('rotation', [0, 0, 0, 1])
        if abs(r[3]) < 0.9999:
            sys.exit('%s tiene giro en reposo: esta herramienta no lo admite' % hueso)
        viejo = mundo(h)
        d = nuevo - viejo
        nodes[h]['translation'] = (np.array(nodes[h].get('translation', [0, 0, 0.0])) + d).tolist()
        for c in nodes[h].get('children', []):
            nodes[c]['translation'] = (np.array(nodes[c].get('translation', [0, 0, 0.0])) - d).tolist()
        # matriz de enlace inversa (columna mayor): la traslación es -posición en el mundo
        for sk in G.get('skins', []):
            if h not in sk['joints'] or 'inverseBindMatrices' not in sk:
                continue
            k = sk['joints'].index(h)
            a = G['accessors'][sk['inverseBindMatrices']]
            v = G['bufferViews'][a['bufferView']]
            off = v.get('byteOffset', 0) + a.get('byteOffset', 0) + k * 64
            m = np.frombuffer(bytes(B[off:off + 64]), np.float32).reshape(4, 4).copy()
            m[3, :3] = m[3, :3] - d.astype(np.float32)
            B[off:off + 64] = m.astype(np.float32).tobytes()
        for an in G.get('animations', []):
            for ch in an['channels']:
                if ch['target']['node'] == h and ch['target']['path'] == 'translation':
                    print('aviso: la animación %s mueve la posición de %s' % (an['name'], hueso))
        print('%s: %s -> %s' % (hueso, viejo.round(3).tolist(), nuevo.round(3).tolist()))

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


if __name__ == '__main__':
    main()
