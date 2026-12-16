"""Lista las piezas sueltas de una malla de un GLB (componentes conexas) con su centro y su caja.

Sirve para medir dónde poner las articulaciones (bola del hombro bajo la hombrera, rodillera,
centro de la bota), qué piezas son hombrera o brazo antes de repartir pesos y qué piezas del
cuerpo caen cerca de los brazos antes de fijar `brazos.x_min` en mezclar_vistas.py.

Uso:
    python3 piezas_malla.py modelo.glb [Malla] [x=a,b] [y=a,b] [z=a,b] [min=N] [pesos=1]

Coordenadas del GLB en reposo: x = izquierda del personaje (+), y = arriba, z = delante.
Sin Malla, todas. Las cajas filtran por el centro de la pieza; min = vértices mínimos (por
defecto 3). Con pesos=1 dice además a qué huesos va pegada cada pieza (media de sus vértices).
Ejemplo (piezas del hombro derecho del soldado 2):
    python3 piezas_malla.py soldado2/soldado2_animado.glb SO_Cuerpo x=-0.5,-0.18 y=1.2,1.7 pesos=1
"""
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.dirname(__file__))
from tela_huesos import Glb  # noqa: E402


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    glb = Glb(sys.argv[1]); g = glb.g
    malla = None; cajas = {}; minimo = 3; ver_pesos = False
    for a in sys.argv[2:]:
        if '=' not in a:
            malla = a
        else:
            k, v = a.split('=', 1)
            if k in 'xyz':
                cajas['xyz'.index(k)] = [float(t) for t in v.split(',')]
            elif k == 'min':
                minimo = int(v)
            elif k == 'pesos':
                ver_pesos = v == '1'
    for n in g.nodes:
        if n.mesh is None or (malla and n.name != malla):
            continue
        for prim in g.meshes[n.mesh].primitives:
            P = glb.leer(prim.attributes.POSITION).astype(float)
            F = glb.leer(prim.indices).reshape(-1, 3).astype(int)
            e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
            nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(P), len(P))), directed=False)
            tot = None
            if ver_pesos and n.skin is not None and prim.attributes.WEIGHTS_0 is not None:
                juntas = [g.nodes[j].name for j in g.skins[n.skin].joints]
                J, W = glb.leer_pesos(prim)
                tot = np.zeros((len(P), len(juntas)))
                tot[np.arange(len(P))[:, None], J] += W
            filas = []
            for c in range(nc):
                q = P[lab == c]
                if len(q) < minimo:
                    continue
                cen = q.mean(0)
                if any(not (r[0] <= cen[k] <= r[1]) for k, r in cajas.items()):
                    continue
                txt = (f'{n.name:14s} pieza {c:4d} {len(q):6d} vért  centro ({cen[0]:+.3f}, {cen[1]:.3f}, {cen[2]:+.3f})'
                       f'  x {q[:, 0].min():+.3f}..{q[:, 0].max():+.3f}  y {q[:, 1].min():.3f}..{q[:, 1].max():.3f}'
                       f'  z {q[:, 2].min():+.3f}..{q[:, 2].max():+.3f}')
                if tot is not None:
                    w = tot[lab == c].mean(0)
                    txt += '  ' + ', '.join(f'{juntas[k]} {w[k]:.2f}' for k in np.argsort(-w)[:3] if w[k] > 0.05)
                filas.append((-len(q), txt))
            for _, t in sorted(filas):
                print(t)


if __name__ == '__main__':
    main()
