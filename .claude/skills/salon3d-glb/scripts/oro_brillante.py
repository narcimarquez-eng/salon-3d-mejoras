"""Pone el oro de un GLB en oro brillante: más dorado en el color, metálico 1 y poco rugoso.

Busca el oro en la textura de color por su tono (amarillo-anaranjado saturado, no la piel, que es
más roja y menos saturada) y, con una máscara suave:
- color: tono hacia el oro puro, más saturado y más claro (sin quemar los brillos);
- mapa _mr: metálico (azul) a 1 y rugosidad (verde) a RUG (0,22 por defecto).
Conserva todo lo demás (UV, esqueleto, animaciones, mapa de normales).

Uso: python3 oro_brillante.py entrada.glb salida.glb [mascara.png]
     RUG=0.22  TONO=43 (grados)  SAT=1.35  LUZ=1.2   (opcionales)
El tercer argumento guarda la máscara del oro para revisarla.
"""
import os
import sys
from io import BytesIO

import numpy as np
import pygltflib
from PIL import Image


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    ent, sal = sys.argv[1], sys.argv[2]
    RUG = float(os.environ.get('RUG', 0.22)); TONO = float(os.environ.get('TONO', 43)) / 360
    SAT = float(os.environ.get('SAT', 1.35)); LUZ = float(os.environ.get('LUZ', 1.2))
    g = pygltflib.GLTF2().load(ent)
    blob = bytearray(g.binary_blob())
    datos = []
    for bv in g.bufferViews:
        o = bv.byteOffset or 0
        datos.append(bytes(blob[o:o + bv.byteLength]))

    def img_de(tex_idx):
        im = g.images[g.textures[tex_idx].source]
        return im, Image.open(BytesIO(datos[im.bufferView]))

    hechos = set()
    for m in g.materials:
        pbr = m.pbrMetallicRoughness
        if not pbr or not pbr.baseColorTexture or not pbr.metallicRoughnessTexture:
            continue
        ic, col = img_de(pbr.baseColorTexture.index)
        imr, mr = img_de(pbr.metallicRoughnessTexture.index)
        if (ic.bufferView, imr.bufferView) in hechos:
            continue
        hechos.add((ic.bufferView, imr.bufferView))
        modo = col.mode
        c = np.asarray(col.convert('RGB')).astype(np.float32) / 255
        hsv = np.asarray(col.convert('RGB').convert('HSV')).astype(np.float32) / 255
        h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
        # oro: tono 32-60 grados, saturado y no muy oscuro (la piel va por 10-28 grados)
        mk = (suave(h, 30 / 360, 36 / 360) * (1 - suave(h, 58 / 360, 66 / 360)) *
              suave(s, 0.22, 0.38) * suave(v, 0.18, 0.32))
        if len(sys.argv) > 3:
            Image.fromarray((mk * 255).astype(np.uint8)).save(sys.argv[3])
        # color de oro: tono fijo, más saturación y más luz
        h2 = h * (1 - mk) + TONO * mk
        s2 = np.clip(s * (1 + (SAT - 1) * mk), 0, 1)
        s2 = np.maximum(s2, 0.62 * mk * suave(v, 0.2, 0.4) + s2 * (1 - mk))
        v2 = np.clip(v * (1 + (LUZ - 1) * mk), 0, 1)
        nuevo = Image.fromarray((np.stack([h2, s2, v2], -1) * 255).astype(np.uint8), 'HSV').convert('RGB')
        nuevo = np.asarray(nuevo).astype(np.float32) / 255
        out = c * (1 - mk[..., None]) + nuevo * mk[..., None]
        bc = Image.fromarray((out * 255).round().astype(np.uint8))
        a = np.asarray(mr.convert('RGB')).astype(np.float32)
        if a.shape[:2] != mk.shape:
            mk2 = np.asarray(Image.fromarray((mk * 255).astype(np.uint8)).resize(mr.size)).astype(np.float32) / 255
        else:
            mk2 = mk
        a[..., 1] = a[..., 1] * (1 - mk2) + RUG * 255 * mk2
        a[..., 2] = np.maximum(a[..., 2], 255 * mk2)
        mr2 = Image.fromarray(a.round().astype(np.uint8))
        for im, pil in ((ic, bc), (imr, mr2)):
            b = BytesIO(); pil.save(b, 'JPEG', quality=90); datos[im.bufferView] = b.getvalue()
            im.mimeType = 'image/jpeg'
        print(m.name, 'oro: %.1f %% de la textura' % (100 * float((mk > 0.5).mean())), modo)
        pbr.metallicFactor = 1.0; pbr.roughnessFactor = 1.0
    # vuelve a juntar el buffer
    nuevo = bytearray()
    for bv, d in zip(g.bufferViews, datos):
        while len(nuevo) % 4:
            nuevo.append(0)
        bv.byteOffset = len(nuevo); bv.byteLength = len(d); nuevo += d
    while len(nuevo) % 4:
        nuevo.append(0)
    g.buffers[0].byteLength = len(nuevo)
    g.set_binary_blob(bytes(nuevo))
    g.save(sal)
    print('guardado', sal, round(os.path.getsize(sal) / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
