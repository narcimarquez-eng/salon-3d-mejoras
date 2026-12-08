#!/usr/bin/env python3
"""Aligera las imágenes de un .glb sin tocar la geometría.

El exportador de la app guarda cada textura como PNG de 32 bits a tamaño completo. Este script
reescribe cada imagen PNG del GLB como PNG de paleta (256 colores, conserva la transparencia
para follaje con alphaMode MASK) y, si se pide, la reduce a un lado máximo. Las JPEG se
recomprimen a la calidad indicada. Suele bajar una hoja/atlas de 1024 px de ~1,2 MB a ~0,35 MB.

Uso:
  python3 aligerar_glb.py entrada.glb salida.glb [--max 1024] [--colores 256] [--jpeg 85]
"""
import argparse
import io
import json
import struct

from PIL import Image


def leer_glb(ruta):
    data = open(ruta, 'rb').read()
    magia, version, _ = struct.unpack_from('<III', data, 0)
    assert magia == 0x46546C67, 'no es un GLB'
    off = 12
    js = None
    binario = b''
    while off < len(data):
        largo, tipo = struct.unpack_from('<II', data, off)
        trozo = data[off + 8: off + 8 + largo]
        if tipo == 0x4E4F534A:
            js = json.loads(trozo.decode('utf8'))
        elif tipo == 0x004E4942:
            binario = trozo
        off += 8 + largo
    return js, binario


def escribir_glb(ruta, js, binario):
    j = json.dumps(js, separators=(',', ':')).encode('utf8')
    j += b' ' * ((4 - len(j) % 4) % 4)
    binario += b'\0' * ((4 - len(binario) % 4) % 4)
    total = 12 + 8 + len(j) + 8 + len(binario)
    with open(ruta, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, total))
        f.write(struct.pack('<II', len(j), 0x4E4F534A))
        f.write(j)
        f.write(struct.pack('<II', len(binario), 0x004E4942))
        f.write(binario)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('entrada')
    ap.add_argument('salida')
    ap.add_argument('--max', type=int, default=0, help='lado máximo en px (0 = sin cambio)')
    ap.add_argument('--colores', type=int, default=256)
    ap.add_argument('--jpeg', type=int, default=85)
    a = ap.parse_args()

    js, binario = leer_glb(a.entrada)
    vistas = js.get('bufferViews', [])
    nuevos = {}
    for img in js.get('images', []):
        if 'bufferView' not in img:
            continue
        bv = vistas[img['bufferView']]
        o = bv.get('byteOffset', 0)
        crudo = binario[o: o + bv['byteLength']]
        im = Image.open(io.BytesIO(crudo))
        if a.max and max(im.size) > a.max:
            k = a.max / max(im.size)
            im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
        buf = io.BytesIO()
        if img.get('mimeType') == 'image/jpeg':
            im.convert('RGB').save(buf, 'JPEG', quality=a.jpeg, optimize=True)
        else:
            im = im.convert('RGBA')
            q = im.quantize(colors=a.colores, method=Image.FASTOCTREE, dither=Image.NONE)
            q.save(buf, 'PNG', optimize=True)
        b = buf.getvalue()
        if len(b) < len(crudo):
            nuevos[img['bufferView']] = b
            print(f"imagen {img.get('name', '')}: {len(crudo) / 1024:.0f} KB -> {len(b) / 1024:.0f} KB")

    # Reconstruir el binario con los bufferViews realineados
    salida = bytearray()
    for i, bv in enumerate(vistas):
        o = bv.get('byteOffset', 0)
        trozo = nuevos.get(i, binario[o: o + bv['byteLength']])
        while len(salida) % 4:
            salida.append(0)
        bv['byteOffset'] = len(salida)
        bv['byteLength'] = len(trozo)
        salida += trozo
    if js.get('buffers'):
        js['buffers'][0]['byteLength'] = len(salida) + ((4 - len(salida) % 4) % 4)
    escribir_glb(a.salida, js, bytes(salida))
    import os
    print(f"{a.entrada}: {os.path.getsize(a.entrada) / 1024:.0f} KB -> {a.salida}: {os.path.getsize(a.salida) / 1024:.0f} KB")


if __name__ == '__main__':
    main()
