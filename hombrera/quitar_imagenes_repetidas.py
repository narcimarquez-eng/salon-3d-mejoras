"""Junta las imágenes repetidas de un GLB (mismos bytes) y quita los datos que quedan sueltos.
Uso: python3 quitar_imagenes_repetidas.py entrada.glb salida.glb"""
import sys, hashlib, subprocess, os, pygltflib
ent, sal = sys.argv[1:3]
g = pygltflib.GLTF2().load(ent); blob = g.binary_blob()
claves, nuevo, imgs = {}, {}, []
for i, im in enumerate(g.images):
    bv = g.bufferViews[im.bufferView]; o = bv.byteOffset or 0
    h = hashlib.md5(blob[o:o + bv.byteLength]).hexdigest()
    if h not in claves: claves[h] = len(imgs); imgs.append(im)
    nuevo[i] = claves[h]
for t in g.textures:
    if t.source is not None: t.source = nuevo[t.source]
print(f'imágenes: {len(g.images)} -> {len(imgs)}')
g.images = imgs; tmp = sal + '.tmp.glb'; g.save_binary(tmp)
subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), '..', '.claude/skills/salon3d-glb/scripts/compactar_glb.py'), tmp, sal], check=True)
os.remove(tmp)
