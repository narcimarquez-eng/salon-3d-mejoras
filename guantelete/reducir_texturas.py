"""Reduce las imágenes de un GLB a un lado máximo (por defecto 1024 px), conservando su formato
(JPEG o PNG), y quita los datos que quedan sueltos.
Uso: python3 reducir_texturas.py entrada.glb salida.glb [lado=1024]"""
import sys, os, subprocess, pygltflib
from io import BytesIO
from PIL import Image
ent, sal = sys.argv[1:3]; lado = int(sys.argv[3]) if len(sys.argv) > 3 else 1024
g = pygltflib.GLTF2().load(ent); blob = bytearray(g.binary_blob())
for im in g.images:
    bv = g.bufferViews[im.bufferView]; o = bv.byteOffset or 0
    pic = Image.open(BytesIO(bytes(blob[o:o + bv.byteLength])))
    if max(pic.size) <= lado: continue
    pic = pic.resize((pic.size[0] * lado // max(pic.size), pic.size[1] * lado // max(pic.size)), Image.LANCZOS)
    b = BytesIO()
    if im.mimeType == 'image/png': pic.save(b, 'PNG', optimize=True)
    else: pic.convert('RGB').save(b, 'JPEG', quality=90)
    while len(blob) % 4: blob.append(0)
    bv2 = pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=len(b.getvalue()))
    blob.extend(b.getvalue()); g.bufferViews.append(bv2); im.bufferView = len(g.bufferViews) - 1
while len(blob) % 4: blob.append(0)
g.buffers[0].byteLength = len(blob); g.set_binary_blob(bytes(blob))
tmp = sal + '.tmp.glb'; g.save_binary(tmp)
subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '.claude/skills/salon3d-glb/scripts/compactar_glb.py'), tmp, sal], check=True)
os.remove(tmp)
