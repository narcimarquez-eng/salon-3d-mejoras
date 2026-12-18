"""Cambia la cabeza del guerrero por la cabeza detallada (hecha desde la hoja de cabeza).

- Quita del cuerpo los triángulos de la cabeza vieja: por encima del cuello (Y_CORTE) y dentro de la
  elipse de la cabeza (en planta), así no toca hombreras ni peto.
- Añade la cabeza nueva como otra primitiva de la misma malla, con su propio material (color, _mr y
  mapa de normales de la hoja de cabeza). En el animado lleva pesos: cabeza arriba, cuello abajo.

Uso: python3 poner_cabeza.py cuerpo.glb cabeza.glb salida.glb
     DESFASE=dx,dy,dz para el animado (lo que la app movió el animado respecto al quieto)
"""
import os
import sys

import numpy as np
import pygltflib

TIPOS = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}
Y_CORTE = 1.588          # m del quieto: por encima, la cabeza vieja
ELIPSE = (0.125, 0.06, 0.142)   # semieje x, centro z, semieje z (planta de la cabeza vieja)
Y_CABEZA = (1.572, 1.602)  # pesos de la cabeza nueva: cuello por debajo, cabeza por encima


def leer(g, blob, i):
    a = g.accessors[i]; bv = g.bufferViews[a.bufferView]
    dt = np.dtype(TIPOS[a.componentType]); n = NC[a.type]
    off = (bv.byteOffset or 0) + (a.byteOffset or 0)
    st = bv.byteStride or dt.itemsize * n
    if st == dt.itemsize * n:
        return np.frombuffer(blob, dt, a.count * n, off).reshape(a.count, n).copy()
    raw = np.frombuffer(blob, np.uint8, st * a.count, off).reshape(a.count, st)
    return raw[:, :dt.itemsize * n].copy().view(dt).reshape(a.count, n)


def main():
    cuerpo, cabeza, sal = sys.argv[1:4]
    des = np.array([float(v) for v in os.environ.get('DESFASE', '0,0,0').split(',')])
    g = pygltflib.GLTF2().load(cuerpo); blob = bytearray(g.binary_blob())
    h = pygltflib.GLTF2().load(cabeza); hb = h.binary_blob()

    def nuevo(arr, tipo, comp, target=None, minmax=False):
        while len(blob) % 4:
            blob.append(0)
        off = len(blob); b = arr.tobytes(); blob.extend(b)
        g.bufferViews.append(pygltflib.BufferView(buffer=0, byteOffset=off, byteLength=len(b), target=target))
        acc = pygltflib.Accessor(bufferView=len(g.bufferViews) - 1, componentType=comp,
                                 count=len(arr) if arr.ndim > 1 else arr.size, type=tipo)
        if minmax:
            acc.min = arr.min(0).tolist(); acc.max = arr.max(0).tolist()
        g.accessors.append(acc)
        return len(g.accessors) - 1

    # 1) quita la cabeza vieja
    malla = None
    for mi, m in enumerate(g.meshes):
        for p in m.primitives:
            P = leer(g, blob, p.attributes.POSITION) - des
            I = leer(g, blob, p.indices).reshape(-1, 3)
            c = P[I].mean(1)
            vieja = (c[:, 1] > Y_CORTE) & ((c[:, 0] / ELIPSE[0]) ** 2 + ((c[:, 2] - ELIPSE[1]) / ELIPSE[2]) ** 2 < 1)
            print(m.name, 'quito', int(vieja.sum()), 'de', len(I), 'triángulos')
            I2 = I[~vieja].astype(np.uint32).reshape(-1)
            p.indices = nuevo(I2, 'SCALAR', 5125, 34963)
            malla = malla if malla is not None else mi
            piel = p.attributes.JOINTS_0 is not None
    # 2) la cabeza nueva
    hp = h.meshes[0].primitives[0]
    P = leer(h, hb, hp.attributes.POSITION).astype(np.float32)
    N = leer(h, hb, hp.attributes.NORMAL).astype(np.float32)
    UV = leer(h, hb, hp.attributes.TEXCOORD_0).astype(np.float32)
    I = leer(h, hb, hp.indices).astype(np.uint32).reshape(-1)
    at = pygltflib.Attributes(POSITION=nuevo(P + des.astype(np.float32), 'VEC3', 5126, 34962, True),
                              NORMAL=nuevo(N, 'VEC3', 5126, 34962), TEXCOORD_0=nuevo(UV, 'VEC2', 5126, 34962))
    if piel:
        sk = g.skins[0]; nombres = [g.nodes[j].name for j in sk.joints]
        jh, jn = nombres.index('Head'), nombres.index('Neck')
        w = np.clip((P[:, 1] - Y_CABEZA[0]) / (Y_CABEZA[1] - Y_CABEZA[0]), 0, 1).astype(np.float32)
        J = np.zeros((len(P), 4), np.uint16); J[:, 0] = jh; J[:, 1] = jn
        Wt = np.zeros((len(P), 4), np.float32); Wt[:, 0] = w; Wt[:, 1] = 1 - w
        at.JOINTS_0 = nuevo(J, 'VEC4', 5123, 34962); at.WEIGHTS_0 = nuevo(Wt, 'VEC4', 5126, 34962)
    # material con sus imágenes
    hm = h.materials[hp.material]
    mapa = {}
    for ti in [hm.pbrMetallicRoughness.baseColorTexture, hm.pbrMetallicRoughness.metallicRoughnessTexture, hm.normalTexture]:
        if ti is None:
            continue
        src = h.textures[ti.index].source; im = h.images[src]; bv = h.bufferViews[im.bufferView]
        data = np.frombuffer(hb, np.uint8, bv.byteLength, bv.byteOffset or 0)
        while len(blob) % 4:
            blob.append(0)
        off = len(blob); blob.extend(data.tobytes())
        g.bufferViews.append(pygltflib.BufferView(buffer=0, byteOffset=off, byteLength=bv.byteLength))
        g.images.append(pygltflib.Image(bufferView=len(g.bufferViews) - 1, mimeType=im.mimeType))
        if not g.samplers:
            g.samplers.append(pygltflib.Sampler())
        g.textures.append(pygltflib.Texture(sampler=0, source=len(g.images) - 1))
        mapa[ti.index] = len(g.textures) - 1
    pbr = hm.pbrMetallicRoughness
    mat = pygltflib.Material(
        name='GL_Cabeza_Detalle', extensions=hm.extensions,
        pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
            baseColorTexture=pygltflib.TextureInfo(index=mapa[pbr.baseColorTexture.index]),
            metallicRoughnessTexture=pygltflib.TextureInfo(index=mapa[pbr.metallicRoughnessTexture.index]),
            metallicFactor=pbr.metallicFactor, roughnessFactor=pbr.roughnessFactor),
        normalTexture=pygltflib.NormalMaterialTexture(index=mapa[hm.normalTexture.index]) if hm.normalTexture else None)
    g.materials.append(mat)
    g.meshes[malla].primitives.append(pygltflib.Primitive(attributes=at, indices=nuevo(I, 'SCALAR', 5125, 34963),
                                                          material=len(g.materials) - 1))
    while len(blob) % 4:
        blob.append(0)
    g.buffers[0].byteLength = len(blob)
    g.set_binary_blob(bytes(blob))
    g.save(sal)
    print('cabeza nueva:', len(I) // 3, 'triángulos;', 'con pesos' if piel else 'sin piel', '->', sal)


if __name__ == '__main__':
    main()
