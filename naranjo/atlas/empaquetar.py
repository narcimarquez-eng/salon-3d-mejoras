# Empaqueta los spr_*.png en naranjo_atlas.png (1024 px, PNG de paleta con alfa) e imprime los UV
# [u0, v0, u1, v1, ancho/alto] que van en la tabla UV de naranjo/naranjo.py.
# Plan: (nombre, alto_en_px). Troncos y ramas primero; matojos grandes, medianos y ramitas.
import json
from PIL import Image, ImageFilter
import numpy as np
S = 1024; PAD = 5
plan = [('tr2', 420), ('rm4', 270), ('rm5', 250), ('rm1', 190),
        ('A', 190), ('C', 195), ('D', 170), ('B', 165), ('Bc', 160), ('G', 165),
        ('E', 160), ('F', 160), ('H', 150), ('I', 150),
        ('s1', 145), ('s2', 145), ('s3', 145), ('s4', 145), ('s5', 145), ('s6', 145), ('s7', 145),
        ('t1', 150), ('t2', 155), ('t3', 150), ('t4', 150)]
items = []
for name, h in plan:
    im = Image.open(f'spr_{name}.png'); w = round(im.width * h / im.height)
    items.append((name, im.resize((w, h), Image.LANCZOS)))
items.sort(key=lambda t: -t[1].height)
atlas = Image.new('RGBA', (S, S), (0, 0, 0, 0)); rects = {}
# huecos libres como rectángulos [x, y, w, h]; se coloca en el primero donde quepa (de arriba a abajo)
libres = [[PAD, PAD, S - PAD, S - PAD]]
for name, im in items:
    w, h = im.size; puesto = None
    libres.sort(key=lambda r: (r[1], r[0]))
    for k, r in enumerate(libres):
        if w + PAD <= r[2] and h + PAD <= r[3]:
            puesto = k; break
    if puesto is None: raise SystemExit('no cabe ' + name)
    x, y, rw, rh = libres.pop(puesto)
    atlas.alpha_composite(im, (x, y)); rects[name] = [x, y, x + w, y + h, w / h]
    # partir el hueco: a la derecha (alto h) y debajo (ancho completo)
    libres.append([x + w + PAD, y, rw - w - PAD, h + PAD])
    libres.append([x, y + h + PAD, rw, rh - h - PAD])
shelves = [[0, max(v[3] for v in rects.values()), 0]]
print('alto usado', shelves[-1][0] + shelves[-1][1])
# color de los píxeles transparentes = el de sus vecinos (sin halo oscuro en los mipmaps)
arr = np.asarray(atlas).astype(np.float32); a = arr[..., 3:4] / 255.
im_rgb = Image.fromarray(np.clip(arr[..., :3] * a, 0, 255).astype(np.uint8)); im_w = Image.fromarray((a[..., 0] * 255).astype(np.uint8))
acc = arr[..., :3].copy(); wacc = a.copy()
for r in [2, 4, 8, 16, 32]:
    br = np.asarray(im_rgb.filter(ImageFilter.BoxBlur(r))).astype(np.float32)
    bw = np.asarray(im_w.filter(ImageFilter.BoxBlur(r))).astype(np.float32)[..., None] / 255.
    fill = np.where(bw > 1e-3, br / np.maximum(bw, 1e-3), 0); need = wacc < 0.5
    acc = np.where(need, fill, acc); wacc = np.where(need & (bw > 1e-3), 1.0, wacc)
out = np.where(a > 0.5, arr[..., :3], acc)
img = Image.fromarray(np.dstack([np.clip(out, 0, 255), arr[..., 3]]).astype(np.uint8), 'RGBA')
img.quantize(colors=256, method=Image.FASTOCTREE, dither=Image.NONE).save('naranjo_atlas.png', optimize=True)
uv = {k: [round(v[0] / S, 4), round(1 - v[3] / S, 4), round(v[2] / S, 4), round(1 - v[1] / S, 4), round(v[4], 3)] for k, v in rects.items()}
json.dump(uv, open('uv.json', 'w')); print(json.dumps(uv))
