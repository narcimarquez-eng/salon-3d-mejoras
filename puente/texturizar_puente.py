"""Textura del puente mezclando sus 6 vistas, farolas aparte y GLB.

Uso: python3 texturizar_puente.py salida.glb [COLOR_VISTA=1 para ver qué vista pinta cada zona]
Lee malla_puente.npz (de construir_puente.py, en píxeles del lateral) y la hoja de fotos/.
- Cada texel toma el color de las vistas que lo ven de frente (peso = coseno^P) y sin nada
  delante (z-buffer de la propia malla en cada vista).
- Lo que ninguna vista ve (paredes del paso bajo la torre, cara interior de los pretiles) toma
  la vista que mejor le da aunque esté tapado: piedra del mismo sitio por fuera.
- Rugosidad = gris.png (la piedra clara = mate; cristales y faroles oscuros = brillan).
- Metálico = metalico.png. Cristales azules de la hoja = emisivos.
"""
import sys, os
import numpy as np
from io import BytesIO
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import trimesh, xatlas, pygltflib

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, 'fotos', n)
sys.path.insert(0, AQUI)
E = 0.03                     # metros por píxel del lateral
TAM = 4096
P = 3
sal = sys.argv[1]

# ---------------- hoja ----------------
hoja = np.asarray(Image.open(F('hoja.png')))
mask = ndi.binary_opening(hoja[..., 3] > 128, iterations=1)
H, W = mask.shape
dentro = ndi.binary_erosion(mask, iterations=2)
# los faroles dibujados en los extremos están pegados a la torre: ya hay faroles 3D, así que en esas
# vistas se tapan con la piedra de al lado (si no, salen pintados en la pared)
tapar = np.zeros_like(mask)
for c0 in (1032, 1399):
    for a, b in ((62, 86), (231, 255)):
        tapar[277 + 50:277 + 115, c0 + a:c0 + b] = True
# y los puntos azules de la planta (los faroles vistos desde arriba) caían en el suelo y el pretil
for cc, rr in ((104, 418), (241, 420), (104, 546), (240, 547)):
    tapar[31 + rr - 12:31 + rr + 13, 2878 + cc - 12:2878 + cc + 13] = True
dentro &= ~tapar
_, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)   # color del borde hacia fuera
col = hoja[..., :3].astype(np.float32)[iy, ix]
rug = np.asarray(Image.open(F('gris.png')).convert('L')).astype(np.float32)[iy, ix]
met = np.asarray(Image.open(F('metalico.png')).convert('L')).astype(np.float32)[iy, ix]
c = hoja[..., :3].astype(np.float32)
cristal = (c[..., 2] > c[..., 0] + 45) & (c[..., 2] > 120) & mask
cristal[:, 2750:] = False          # planta y abajo: sus puntos azules son los faroles vistos desde arriba
emi = ndi.gaussian_filter(cristal.astype(np.float32), 1.0)[iy, ix] * 255
fuente = np.dstack([col, rug, met, emi])         # 6 canales
dist_borde = ndi.distance_transform_edt(mask)


def muestrear(cs, rs):
    x0 = np.clip(np.floor(cs).astype(int), 0, W - 2); y0 = np.clip(np.floor(rs).astype(int), 0, H - 2)
    fx = np.clip(cs - x0, 0, 1)[:, None]; fy = np.clip(rs - y0, 0, 1)[:, None]
    return (fuente[y0, x0] * (1 - fx) * (1 - fy) + fuente[y0, x0 + 1] * fx * (1 - fy)
            + fuente[y0 + 1, x0] * (1 - fx) * fy + fuente[y0 + 1, x0 + 1] * fx * fy)


KX = 946 / 963


def u_planta(y):
    a = np.abs(y)
    u = np.where(a <= 110.5, a * 208 / 221, 104 + (a - 110.5) * (173 - 104) / (146 - 110.5))
    return np.sign(y) * u


# vistas: dirección hacia quien mira (en X, Y, Z del lateral) y (columna, fila) de la hoja
VISTAS = [
    ('lado_A', (0, -1, 0), lambda p: (49 + p[:, 0], 746 - p[:, 2])),
    ('lado_B', (0, 1, 0), lambda p: (1759 + 946 - p[:, 0], 746 - p[:, 2])),
    ('extremo_1', (-1, 0, 0), lambda p: (1032 + 157.5 - p[:, 1], 746 - p[:, 2])),
    ('extremo_2', (1, 0, 0), lambda p: (1399 + 157.5 + p[:, 1], 746 - p[:, 2])),
    ('planta', (0, 0, 1), lambda p: (2878 + 172.5 + u_planta(p[:, 1]), 31 + p[:, 0] / KX)),
    ('abajo', (0, 0, -1), lambda p: (3537 + 173 - u_planta(p[:, 1]), 31 + p[:, 0] / KX)),
]

# ---------------- malla ----------------
d = np.load(os.path.join(AQUI, 'malla_puente.npz'))
m = trimesh.Trimesh(d['v'].astype(np.float64), d['f'], process=True)
m.remove_unreferenced_vertices()
# quitar trocitos sueltos (migas del tallado)
partes = m.split(only_watertight=False)
m = trimesh.util.concatenate([q for q in partes if len(q.faces) > 60])
print('triángulos', len(m.faces), 'piezas', len(partes))
ms = trimesh.graph.smooth_shade(m, angle=np.radians(38))     # aristas vivas en la piedra
V = ms.vertices; Fc = ms.faces; Nv = ms.vertex_normals
print('vértices con aristas partidas', len(V))

# puntos densos sobre la malla para el z-buffer de cada vista (~3 por píxel)
area = m.area_faces
n_pts = int(m.area * 3)
pts, fi = trimesh.sample.sample_surface_even(m, n_pts) if False else trimesh.sample.sample_surface(m, n_pts)
pts = np.concatenate([pts, m.vertices, m.triangles_center])
print('puntos z-buffer', len(pts))

# ---------------- atlas ----------------
atlas = xatlas.Atlas()
atlas.add_mesh(V.astype(np.float32), Fc.astype(np.uint32), Nv.astype(np.float32))
po = xatlas.PackOptions(); po.resolution = TAM; po.padding = 6; po.bilinear = True
co = xatlas.ChartOptions(); co.max_iterations = 2
atlas.generate(co, po)
vmap, idx_n, uv_n = atlas[0]
print('atlas', atlas.width, atlas.height, 'cartas', atlas.chart_count)
uvp = uv_n * np.array([atlas.width, atlas.height])
idim = Image.new('I', (atlas.width, atlas.height), 0)
dr = ImageDraw.Draw(idim)
for t, tri in enumerate(idx_n):
    dr.polygon([tuple(uvp[v]) for v in tri], fill=t + 1, outline=t + 1)
tid = np.asarray(idim).astype(np.int64) - 1
ys, xs = np.nonzero(tid >= 0)
tt = tid[ys, xs]
A = uvp[idx_n[tt, 0]]; B = uvp[idx_n[tt, 1]]; C = uvp[idx_n[tt, 2]]
px = np.stack([xs + 0.5, ys + 0.5], 1)
v0 = B - A; v1 = C - A; v2 = px - A
den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
den = np.where(np.abs(den) < 1e-12, 1e-12, den)
b1 = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
b2 = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
bc = np.clip(np.stack([1 - b1 - b2, b1, b2], 1), 0, 1); bc /= bc.sum(1, keepdims=True)
vo = vmap[idx_n[tt]]
P3 = (V[vo] * bc[..., None]).sum(1)
N3 = (Nv[vo] * bc[..., None]).sum(1)
N3 /= np.maximum(np.linalg.norm(N3, axis=1, keepdims=True), 1e-9)
print('texels', len(tt))

# ---------------- mezcla ----------------
acum = np.zeros((len(tt), 6)); wsum = np.zeros(len(tt))
mejor_w = np.full(len(tt), -1.0); mejor_s = np.zeros((len(tt), 6))
dom_w = np.zeros(len(tt)); dom_v = np.full(len(tt), -1)
for k, (nombre, dv, proy) in enumerate(VISTAS):
    dv = np.array(dv, float)
    cs, rs = proy(P3)
    ci = np.clip(np.round(cs).astype(int), 0, W - 1); ri = np.clip(np.round(rs).astype(int), 0, H - 1)
    dentro_v = mask[ri, ci]
    nd = np.maximum(N3 @ dv, 0)
    # z-buffer con los puntos de la malla (menor = más cerca)
    pc, pr = proy(pts)
    pci = np.clip(np.round(pc).astype(int), 0, W - 1); pri = np.clip(np.round(pr).astype(int), 0, H - 1)
    zb = np.full((H, W), np.inf)
    np.minimum.at(zb, (pri, pci), -(pts @ dv))
    zb = ndi.minimum_filter(zb, size=3)
    vis = -(P3 @ dv) <= zb[ri, ci] + 2.5
    borde = np.clip((dist_borde[ri, ci] - 1.0) / 4.0, 0.05, 1.0)
    w = nd ** P * borde * (dentro_v & vis)
    s = muestrear(cs, rs)
    acum += s * w[:, None]; wsum += w
    mas = w > dom_w; dom_w[mas] = w[mas]; dom_v[mas] = k
    w2 = nd * dentro_v
    mej = w2 > mejor_w; mejor_w[mej] = w2[mej]; mejor_s[mej] = s[mej]
    print(f'  {nombre}: texels con peso {int((w > 1e-4).sum())}')
sin = wsum < 1e-6
print('texels sin vista visible', int(sin.sum()), 'de', len(tt))
res = np.where(sin[:, None], mejor_s, acum / np.maximum(wsum, 1e-12)[:, None])
nada = mejor_w <= 0
if nada.any():
    kd = cKDTree(P3[~nada]); _, ii = kd.query(P3[nada], k=1)
    res[nada] = res[~nada][ii]
print('texels que ninguna vista toca', int(nada.sum()))
if os.environ.get('COLOR_VISTA'):
    pal = np.array([[230, 60, 60], [60, 200, 60], [60, 90, 230], [230, 200, 40], [40, 220, 220], [220, 60, 220]], float)
    res[:, :3] = np.where(sin[:, None], 128, pal[np.maximum(dom_v, 0)])

img = np.zeros((atlas.height, atlas.width, 6), np.float32)
lleno = np.zeros((atlas.height, atlas.width), bool)
img[ys, xs] = res; lleno[ys, xs] = True
_, (jy, jx) = ndi.distance_transform_edt(~lleno, return_indices=True)
img = img[jy, jx]
rgb = np.clip(img[..., :3], 0, 255).astype(np.uint8)
rugo = np.clip(40 + 0.85 * img[..., 3], 0, 255).astype(np.uint8)
meta = np.clip(img[..., 4], 0, 255).astype(np.uint8)
mr = np.stack([np.full_like(rugo, 255), rugo, meta], -1)
em = (img[..., :3] * np.clip(img[..., 5:6] / 255 * 1.6, 0, 1))
em = np.clip(em * 1.0, 0, 255).astype(np.uint8)
Image.fromarray(rgb).save(sal.replace('.glb', '_textura.jpg'), quality=90)

# ---------------- farolas (hierro + cristal que brilla) ----------------
def caja(c, s):
    b = trimesh.creation.box(extents=s); b.apply_translation(c); return b


hierro, vidrio = [], []
for X, sx in ((416, -1), (531, 1)):          # sx: hacia dónde sale el brazo desde la torre
    Xt = 437 if sx < 0 else 508              # cara de la torre
    for Y in (-80, 80):
        hierro.append(caja(((Xt + X) / 2, Y, 405), (abs(X - Xt) + 4, 2.5, 2.5)))     # brazo
        hierro.append(caja(((Xt + X) / 2 + 3 * sx, Y, 399), (abs(X - Xt) * 0.6, 1.6, 1.6)))
        hierro.append(caja((X, Y, 400), (1.5, 1.5, 10)))                              # varilla
        tapa = trimesh.creation.cone(radius=8, height=7, sections=4)
        tapa.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4, (0, 0, 1)))
        tapa.apply_translation((X, Y, 392)); hierro.append(tapa)
        hierro.append(caja((X, Y, 391), (12, 12, 2)))
        hierro.append(caja((X, Y, 364), (11, 11, 3)))
        for ex, ey in ((-5, -5), (-5, 5), (5, -5), (5, 5)):
            hierro.append(caja((X + ex, Y + ey, 377.5), (1.4, 1.4, 25)))
        pie = trimesh.creation.cone(radius=5, height=5, sections=4)
        pie.apply_transform(trimesh.transformations.rotation_matrix(np.pi, (1, 0, 0)))
        pie.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 4, (0, 0, 1)))
        pie.apply_translation((X, Y, 362.5)); hierro.append(pie)
        vidrio.append(caja((X, Y, 377.5), (9, 9, 24)))
hierro = trimesh.util.concatenate(hierro); vidrio = trimesh.util.concatenate(vidrio)


# ---------------- GLB ----------------
def a_gltf(p):            # píxeles del lateral -> metros glTF (y arriba, centrado en x y z)
    return np.stack([(p[:, 0] - 473) * E, p[:, 2] * E, -p[:, 1] * E], 1)


def a_gltf_n(n):
    return np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1)


blob = bytearray(); bvs = []; accs = []


def poner(arr, ctype, tipo, target=None, minmax=False):
    while len(blob) % 4: blob.append(0)
    arr = np.ascontiguousarray(arr)
    bvs.append(pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=arr.nbytes, target=target))
    blob.extend(arr.tobytes())
    a = pygltflib.Accessor(bufferView=len(bvs) - 1, componentType=ctype, count=len(arr), type=tipo)
    if minmax: a.min = arr.min(0).tolist(); a.max = arr.max(0).tolist()
    accs.append(a); return len(accs) - 1


def imagen(a, q=88, tam=None):
    im = Image.fromarray(a)
    if tam: im = im.resize((tam, tam), Image.LANCZOS)
    b = BytesIO(); im.save(b, 'JPEG', quality=q)
    while len(blob) % 4: blob.append(0)
    bvs.append(pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=len(b.getvalue())))
    blob.extend(b.getvalue())
    return pygltflib.Image(bufferView=len(bvs) - 1, mimeType='image/jpeg')


uniq, inv = np.unique(idx_n.ravel(), return_inverse=True)
pos = a_gltf(V[vmap[uniq]]).astype(np.float32); nor = a_gltf_n(Nv[vmap[uniq]]).astype(np.float32)
prims = []
at = pygltflib.Attributes(POSITION=poner(pos, 5126, 'VEC3', 34962, True), NORMAL=poner(nor, 5126, 'VEC3', 34962),
                          TEXCOORD_0=poner(uv_n[uniq].astype(np.float32), 5126, 'VEC2', 34962))
prims.append(pygltflib.Primitive(attributes=at, indices=poner(inv.astype(np.uint32), 5125, 'SCALAR', 34963), material=0))
for mesh_, mat in ((hierro, 1), (vidrio, 2)):
    p_ = a_gltf(mesh_.vertices).astype(np.float32); n_ = a_gltf_n(mesh_.vertex_normals).astype(np.float32)
    at = pygltflib.Attributes(POSITION=poner(p_, 5126, 'VEC3', 34962, True), NORMAL=poner(n_, 5126, 'VEC3', 34962))
    prims.append(pygltflib.Primitive(attributes=at, indices=poner(mesh_.faces.ravel().astype(np.uint32), 5125, 'SCALAR', 34963), material=mat))
imgs = [imagen(rgb, 88, TAM), imagen(mr, 85, 2048), imagen(em, 85, 2048)]
g = pygltflib.GLTF2(
    asset=pygltflib.Asset(generator='salon-3d puente', version='2.0'),
    scene=0, scenes=[pygltflib.Scene(nodes=[0])],
    nodes=[pygltflib.Node(mesh=0, name='Puente')],
    meshes=[pygltflib.Mesh(primitives=prims, name='Puente')],
    samplers=[pygltflib.Sampler(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
    images=imgs,
    textures=[pygltflib.Texture(sampler=0, source=i) for i in range(3)],
    materials=[
        pygltflib.Material(name='Piedra', pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
            baseColorTexture=pygltflib.TextureInfo(index=0), metallicRoughnessTexture=pygltflib.TextureInfo(index=1),
            metallicFactor=1.0, roughnessFactor=1.0),
            emissiveTexture=pygltflib.TextureInfo(index=2), emissiveFactor=[1.0, 1.0, 1.0]),
        pygltflib.Material(name='Hierro', pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
            baseColorFactor=[0.09, 0.095, 0.1, 1], metallicFactor=0.85, roughnessFactor=0.45)),
        pygltflib.Material(name='Cristal_farol', pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
            baseColorFactor=[0.1, 0.4, 0.6, 1], metallicFactor=0.0, roughnessFactor=0.15),
            emissiveFactor=[0.05, 0.38, 0.7]),
    ],
    accessors=accs, bufferViews=bvs)
while len(blob) % 4: blob.append(0)
g.buffers = [pygltflib.Buffer(byteLength=len(blob))]
g.set_binary_blob(bytes(blob))
g.save_binary(sal)
print('guardado', sal, round(os.path.getsize(sal) / 1e6, 2), 'MB', 'triángulos', len(Fc) + len(hierro.faces) + len(vidrio.faces))
