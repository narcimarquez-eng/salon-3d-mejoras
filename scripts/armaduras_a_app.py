"""Convierte las animaciones de un GLB de Armaduras-glb al esqueleto humanoide de la app.

Uso:
    python3 scripts/armaduras_a_app.py personaje_armaduras.glb src/human/armorClips.json

El GLB de origen es cualquier personaje o pieza de Armaduras-glb (los aldeanos de la rama
ccr-063f7737-0xseqy traen las 50 animaciones). Para cada animación y cada hueso de la app se
guarda su giro local, calculado como en .claude/skills/salon3d-glb/scripts/pasar_animaciones.py:
el giro de la articulación en el mundo respecto a su pose de reposo, menos el de su padre. Como
los huesos de la app no tienen giro en reposo, ese giro no depende del personaje y vale para
todos. La subida y bajada de la pelvis se guarda dividida por el largo de pierna de la armadura;
la app la multiplica por el largo de pierna de cada personaje (src/human/armorClips.ts).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '.claude', 'skills', 'salon3d-glb', 'scripts'))
from pasar_animaciones import MAPA, acc, leer, qinv, qmul, slerp_tabla  # noqa: E402

# Jerarquía del humanoide de la app (src/human/humanRig.ts). Chest y los *Shoulder no tienen
# pareja en la armadura: se quedan quietos y sus hijos se miden respecto al último con pareja.
PADRE = {'Spine': 'Hips', 'Chest': 'Spine', 'Neck': 'Chest', 'Head': 'Neck',
         'RightShoulder': 'Chest', 'RightArm': 'RightShoulder', 'RightForeArm': 'RightArm',
         'RightHand': 'RightForeArm', 'LeftShoulder': 'Chest', 'LeftArm': 'LeftShoulder',
         'LeftForeArm': 'LeftArm', 'LeftHand': 'LeftForeArm', 'RightUpLeg': 'Hips',
         'RightLeg': 'RightUpLeg', 'RightFoot': 'RightLeg', 'LeftUpLeg': 'Hips',
         'LeftLeg': 'LeftUpLeg', 'LeftFoot': 'LeftLeg'}


def main():
    ent, sal = sys.argv[1], sys.argv[2]
    A, AB = leer(ent)
    an = A['nodes']
    nombre = {nd.get('name'): i for i, nd in enumerate(an)}
    padre_a = {c: i for i, nd in enumerate(an) for c in nd.get('children', [])}
    rest_q = {i: np.array(nd.get('rotation', [0, 0, 0, 1.0])) for i, nd in enumerate(an)}
    rest_t = {i: np.array(nd.get('translation', [0, 0, 0.0])) for i, nd in enumerate(an)}
    pierna = sum(np.linalg.norm(an[nombre[n]].get('translation', [0, 0, 0])) for n in ('Knee_L', 'Ankle_L'))
    clips = []
    for anim in A['animations']:
        canales, tiempos = {}, set()
        for c in anim['channels']:
            s = anim['samplers'][c['sampler']]
            tt = acc(A, AB, s['input'])[:, 0]
            canales[(c['target']['node'], c['target']['path'])] = (tt, acc(A, AB, s['output']))
            tiempos.update(np.round(tt, 4).tolist())
        T = np.array(sorted(tiempos))
        nT = len(T)
        cache = {}

        def mundo(i, reposo):
            if (i, reposo) not in cache:
                if not reposo and (i, 'rotation') in canales:
                    q = slerp_tabla(T, *canales[(i, 'rotation')])
                else:
                    q = np.tile(rest_q[i], (nT, 1))
                if i in padre_a:
                    q = qmul(mundo(padre_a[i], reposo), q)
                cache[(i, reposo)] = q
            return cache[(i, reposo)]

        W = {h: qmul(mundo(nombre[a], False), qinv(mundo(nombre[a], True))) for h, a in MAPA.items()}
        q_out = {}
        for h in W:
            p = PADRE.get(h)
            while p is not None and p not in W:
                p = PADRE.get(p)
            q = W[h] if p is None else qmul(qinv(W[p]), W[h])
            for i in range(1, nT):
                if np.dot(q[i - 1], q[i]) < 0:
                    q[i] = -q[i]
            q_out[h] = [round(float(x), 4) for x in q.reshape(-1)]
        clip = {'nombre': anim['name'], 't': [round(float(x), 4) for x in T], 'q': q_out}
        jp = nombre['Pelvis']
        if (jp, 'translation') in canales:
            tt, vv = canales[(jp, 'translation')]
            tr = np.stack([np.interp(T, tt, vv[:, d]) for d in range(3)], -1)
            clip['cadera'] = [round(float(x), 4) for x in ((tr - rest_t[jp]) / pierna).reshape(-1)]
        clips.append(clip)
    # posiciones de hombros, codos y muñecas en reposo: la app gira cada tramo del brazo del
    # personaje hasta que apunte como el de la armadura (armorClips.ts)
    def pos_mundo(i):
        p = np.zeros(3)
        q = np.array([0, 0, 0, 1.0])
        cadena = []
        while i is not None:
            cadena.append(i)
            i = padre_a.get(i)
        for j in reversed(cadena):
            t = np.array(an[j].get('translation', [0, 0, 0.0]))
            u, w = q[:3], q[3]
            p = p + t + 2 * np.cross(u, np.cross(u, t) + w * t)
            q = qmul(q, rest_q[j])
        return [round(float(x), 5) for x in p]
    reposo = {n: pos_mundo(nombre[n]) for n in ('Shoulder_R', 'Elbow_R', 'Wrist_R', 'Shoulder_L', 'Elbow_L', 'Wrist_L')}
    with open(sal, 'w') as f:
        json.dump({'origen': os.path.basename(ent), 'reposo': reposo, 'clips': clips}, f, separators=(',', ':'))
    print(len(clips), 'animaciones,', round(os.path.getsize(sal) / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
