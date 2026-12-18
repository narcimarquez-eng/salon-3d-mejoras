"""Escribe cabeza_malla.npz (P, F) como GLB sencillo (posición, normal suave, UV vacía, un material gris).
Uso: python3 malla_a_glb.py cabeza_malla.npz salida.glb"""
import sys
import numpy as np
import pygltflib

d = np.load(sys.argv[1]); P = d['P'].astype(np.float32); F = d['F'].astype(np.uint32)
N = np.zeros_like(P)
fn = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
for k in range(3):
    np.add.at(N, F[:, k], fn)
N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
UV = np.zeros((len(P), 2), np.float32)
blob = b''
def add(arr):
    global blob
    off = len(blob); b = arr.tobytes(); blob += b + b'\0' * ((-len(b)) % 4); return off, len(b)
views = []
for arr, tgt in ((P, 34962), (N, 34962), (UV, 34962), (F.reshape(-1), 34963)):
    o, n = add(arr); views.append(pygltflib.BufferView(buffer=0, byteOffset=o, byteLength=n, target=tgt))
# imágenes de relleno (color y _mr): mezclar_vistas.py las sustituye
from io import BytesIO
from PIL import Image as _I
for col in ((200, 200, 200), (0, 180, 0)):
    b = BytesIO(); _I.new('RGB', (8, 8), col).save(b, 'JPEG')
    o, n = add(np.frombuffer(b.getvalue(), np.uint8)); views.append(pygltflib.BufferView(buffer=0, byteOffset=o, byteLength=n))
acc = [pygltflib.Accessor(bufferView=0, componentType=5126, count=len(P), type='VEC3', min=P.min(0).tolist(), max=P.max(0).tolist()),
       pygltflib.Accessor(bufferView=1, componentType=5126, count=len(P), type='VEC3'),
       pygltflib.Accessor(bufferView=2, componentType=5126, count=len(P), type='VEC2'),
       pygltflib.Accessor(bufferView=3, componentType=5125, count=F.size, type='SCALAR')]
g = pygltflib.GLTF2(
    asset=pygltflib.Asset(version='2.0'), scene=0, scenes=[pygltflib.Scene(nodes=[0])],
    nodes=[pygltflib.Node(mesh=0, name='GL_Cabeza_Nueva')],
    meshes=[pygltflib.Mesh(name='GL_Cabeza_Nueva', primitives=[pygltflib.Primitive(
        attributes=pygltflib.Attributes(POSITION=0, NORMAL=1, TEXCOORD_0=2), indices=3, material=0)])],
    materials=[pygltflib.Material(name='cabeza', pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
        baseColorFactor=[1, 1, 1, 1], metallicFactor=1, roughnessFactor=1,
        baseColorTexture=pygltflib.TextureInfo(index=0), metallicRoughnessTexture=pygltflib.TextureInfo(index=1)))],
    images=[pygltflib.Image(bufferView=4, mimeType='image/jpeg'), pygltflib.Image(bufferView=5, mimeType='image/jpeg')],
    samplers=[pygltflib.Sampler()], textures=[pygltflib.Texture(sampler=0, source=0), pygltflib.Texture(sampler=0, source=1)],
    accessors=acc, bufferViews=views, buffers=[pygltflib.Buffer(byteLength=len(blob))])
g.set_binary_blob(blob)
g.save(sys.argv[2])
print('guardado', sys.argv[2], len(F), 'triángulos')
