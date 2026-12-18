"""Las hombreras del guerrero león (parte del tronco, GL_Cuerpo) siguen al brazo al alzarlo.

Uso: python3 hombreras_pesos.py entrada.glb salida.glb

Las hombreras son muy grandes y van en la misma malla que el peto: la app las pegaba a medias al
brazo y al alzarlo se estiraban como un ala. Aquí, en cada lado (|x| > X0 y por encima de Y0):
- lado: de nada junto al cuello (|x| = X0) a todo a partir de X0 + ANCHO;
- alto: la parte baja de la hombrera va entera con el brazo; la de arriba (cuernos) solo un 35 %,
  el resto con la clavícula, para que al girar el brazo no se meta en la cabeza.
peso brazo = lado * alto; peso clavícula = lado * (1 - alto); el resto, los pesos que tenía.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.claude', 'skills', 'salon3d-glb', 'scripts'))
from tela_huesos import Glb

X0, ANCHO, Y0 = 0.17, 0.09, 1.20
glb = Glb(sys.argv[1]); g = glb.g
n = [n for n in g.nodes if n.name == 'GL_Cuerpo'][0]
prim = g.meshes[n.mesh].primitives[0]
juntas = [g.nodes[j].name for j in g.skins[n.skin].joints]
P = glb.leer(prim.attributes.POSITION).astype(float)
J, W = glb.leer_pesos(prim)
tot = np.zeros((len(P), len(juntas))); tot[np.arange(len(P))[:, None], J] += W
for lado, s in (('Right', -1), ('Left', 1)):
    ax = s * P[:, 0]
    lad = np.clip((ax - X0) / ANCHO, 0, 1) * np.clip((P[:, 1] - Y0) / 0.06, 0, 1)
    alto = np.clip(0.35 + 0.65 * (1.66 - P[:, 1]) / 0.24, 0.35, 1.0)
    sel = lad > 0
    tot[sel] *= (1 - lad[sel])[:, None]
    tot[sel, juntas.index(lado + 'Arm')] += lad[sel] * alto[sel]
    tot[sel, juntas.index(lado + 'Shoulder')] += lad[sel] * (1 - alto[sel])
    print(lado, int(sel.sum()), 'vértices')
orden = np.argsort(-tot, 1)[:, :4]
Wn = np.take_along_axis(tot, orden, 1); Wn /= np.maximum(Wn.sum(1, keepdims=True), 1e-9)
glb.escribir_pesos(prim, np.where(Wn > 0, orden, 0), Wn)
glb.guardar(sys.argv[2])
