"""Cambia a qué huesos va pegada una zona de la malla (pesos de piel), por alturas.

Para piezas que la app pegó al hueso equivocado: una hombrera pegada a la clavícula
("Shoulder") no sigue al brazo y, al alzarlo, el brazo se separa de ella; la parte alta de un
brazo pegada al antebrazo se dobla por donde no es.

Uso: python3 repartir_pesos.py config.json entrada.glb salida.glb

config.json (coordenadas del GLB en reposo: x = derecha del modelo, y = arriba, z = delante):
{"reglas": [
  {"malla": "SO_Cuerpo",
   "caja": {"x": [-0.45, -0.2], "y": [1.25, 1.6]},   # vértices dentro (x, y, z opcionales)
   "piezas": true,              # opcional: solo piezas sueltas con el centro dentro de la caja
   "alturas": [[1.56, {"RightShoulder": 0.6, "RightArm": 0.4}],   # pesos por altura y, con
               [1.35, {"RightArm": 1.0}]],                         # paso lineal entre alturas
   "fuerza": 1.0,               # 1 = pesos nuevos; 0,5 = mitad nuevos, mitad los que tenía
   "eje": "y",                  # opcional: eje de "alturas" (x para repartir hacia el brazo)
   "fundido": [[-0.2, 0.0], [-0.26, 1.0]]}   # opcional: fuerza por posición en "eje", para
]}                                          # pasar sin costura de los pesos viejos a los nuevos
"""
import json
import sys

import numpy as np
import pygltflib

sys.path.insert(0, __import__('os').path.dirname(__file__))
from tela_huesos import Glb  # noqa: E402


def main():
    cfg = json.load(open(sys.argv[1]))
    glb = Glb(sys.argv[2]); g = glb.g
    nodo = {n.name: n for n in g.nodes if n.mesh is not None}
    for regla in cfg['reglas']:
        n = nodo[regla['malla']]
        prim = g.meshes[n.mesh].primitives[0]
        juntas = [g.nodes[j].name for j in g.skins[n.skin].joints]
        P = glb.leer(prim.attributes.POSITION).astype(float)
        J, W = glb.leer_pesos(prim)
        caja = regla['caja']
        def dentro(Q):
            ok = np.ones(len(Q), bool)
            for k, eje in enumerate('xyz'):
                if eje in caja:
                    ok &= (Q[:, k] >= caja[eje][0]) & (Q[:, k] <= caja[eje][1])
            return ok
        sel = dentro(P)
        if regla.get('piezas'):
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            F = glb.leer(prim.indices).reshape(-1, 3).astype(int)
            e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
            nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(P), len(P))), directed=False)
            cen = np.stack([np.bincount(lab, P[:, k], nc) / np.maximum(np.bincount(lab, None, nc), 1) for k in range(3)], 1)
            sel = dentro(cen)[lab]
        alt = sorted(regla['alturas'], key=lambda a: a[0])
        ys = np.array([a[0] for a in alt])
        huesos = sorted({h for _, d in alt for h in d})
        for h in huesos:
            if h not in juntas:
                raise SystemExit(f'{h} no está en la piel de {regla["malla"]}')
        eje = 'xyz'.index(regla.get('eje', 'y'))
        nuevo = np.zeros((len(P), len(huesos)))
        for k, h in enumerate(huesos):
            nuevo[:, k] = np.interp(P[:, eje], ys, [d.get(h, 0.0) for _, d in alt])
        nuevo /= np.maximum(nuevo.sum(1, keepdims=True), 1e-9)
        f = np.full(len(P), float(regla.get('fuerza', 1.0)))
        if 'fundido' in regla:
            fu = sorted(regla['fundido'])
            f *= np.interp(P[:, eje], [a for a, _ in fu], [b for _, b in fu])
        f = f[:, None]
        tot = np.zeros((len(P), len(juntas)))
        tot[np.arange(len(P))[:, None], J] += W
        idx = np.where(sel)[0]
        tot[idx] *= (1 - f[idx])
        for k, h in enumerate(huesos):
            tot[idx, juntas.index(h)] += f[idx, 0] * nuevo[idx, k]
        orden = np.argsort(-tot, 1)[:, :4]
        Wn = np.take_along_axis(tot, orden, 1); Wn /= np.maximum(Wn.sum(1, keepdims=True), 1e-9)
        Jn = np.where(Wn > 0, orden, 0)
        glb.escribir_pesos(prim, Jn, Wn)
        print(f"{regla['malla']}: {len(idx)} vértices -> {', '.join(huesos)}")
    glb.guardar(sys.argv[3])


if __name__ == '__main__':
    main()
