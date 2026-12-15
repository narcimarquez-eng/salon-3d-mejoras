"""Quita de un GLB los datos que ya nadie usa (accesores y trozos del buffer sueltos).

Tras `pasar_animaciones.py ... conservar=1` con PREFIJO, las animaciones viejas se borran de la
lista pero sus datos siguen en el archivo (un 20-25 % del peso). `gltf-transform prune` también
lo quita, pero pierde la extensión EXT_materials_bump que exporta la app; este no toca nada más.

Uso: python3 compactar_glb.py entrada.glb salida.glb
"""
import sys
import pygltflib


def compactar(ent, sal):
    g = pygltflib.GLTF2().load(ent)
    blob = g.binary_blob()
    usados = set()
    for m in g.meshes:
        for p in m.primitives:
            usados.update(v for v in p.attributes.__dict__.values() if isinstance(v, int))
            if p.indices is not None:
                usados.add(p.indices)
            for t in (p.targets or []):
                usados.update(v for v in (t.values() if isinstance(t, dict) else t.__dict__.values())
                              if isinstance(v, int))
    for s in g.skins:
        if s.inverseBindMatrices is not None:
            usados.add(s.inverseBindMatrices)
    for a in g.animations:
        for sm in a.samplers:
            usados.update([sm.input, sm.output])
    n_antes = len(g.accessors)
    nuevo_acc = {}
    accs = []
    for i, a in enumerate(g.accessors):
        if i in usados:
            nuevo_acc[i] = len(accs)
            accs.append(a)
    vistas = set(a.bufferView for a in accs if a.bufferView is not None)
    vistas.update(im.bufferView for im in g.images if im.bufferView is not None)
    nuevo_bv, bvs, datos = {}, [], bytearray()
    for i, bv in enumerate(g.bufferViews):
        if i not in vistas:
            continue
        while len(datos) % 4:
            datos.append(0)
        ini = bv.byteOffset or 0
        trozo = blob[ini:ini + bv.byteLength]
        bv.byteOffset = len(datos)
        bv.buffer = 0
        datos.extend(trozo)
        nuevo_bv[i] = len(bvs)
        bvs.append(bv)
    for a in accs:
        if a.bufferView is not None:
            a.bufferView = nuevo_bv[a.bufferView]
    for im in g.images:
        if im.bufferView is not None:
            im.bufferView = nuevo_bv[im.bufferView]
    for m in g.meshes:
        for p in m.primitives:
            for k, v in list(p.attributes.__dict__.items()):
                if isinstance(v, int):
                    setattr(p.attributes, k, nuevo_acc[v])
            if p.indices is not None:
                p.indices = nuevo_acc[p.indices]
            for t in (p.targets or []):
                if isinstance(t, dict):
                    for k in t:
                        t[k] = nuevo_acc[t[k]]
    for s in g.skins:
        if s.inverseBindMatrices is not None:
            s.inverseBindMatrices = nuevo_acc[s.inverseBindMatrices]
    for a in g.animations:
        for sm in a.samplers:
            sm.input = nuevo_acc[sm.input]
            sm.output = nuevo_acc[sm.output]
    while len(datos) % 4:
        datos.append(0)
    g.accessors, g.bufferViews = accs, bvs
    g.buffers = [pygltflib.Buffer(byteLength=len(datos))]
    g.set_binary_blob(bytes(datos))
    g.save_binary(sal)
    print('accesores %d -> %d, buffer %.2f -> %.2f MB' % (n_antes, len(accs), len(blob) / 1e6,
                                                          len(datos) / 1e6))


if __name__ == '__main__':
    compactar(sys.argv[1], sys.argv[2])
