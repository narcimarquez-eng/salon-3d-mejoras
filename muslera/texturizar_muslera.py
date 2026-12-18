"""Textura de la muslera del león (copia de peto/texturizar_peto.py) mezclando sus vistas, con mapa de normales, y GLB (copia adaptada de
hombrera/texturizar_hombrera.py).

Uso: python3 texturizar_muslera.py salida.glb   (COLOR_VISTA=1: cada zona del color de su vista;
SIN_NORMALES=1: sin mapa de normales, para comparar)
Lee malla_muslera.npz (de construir_muslera.py) y fotos/.
- Color: las vistas que ven cada texel de frente (coseno^P) y sin nada delante (z-buffer).
- Normales: las de cada vista pasadas al mundo (R = derecha, G = arriba, B = hacia quien mira),
  mezcladas igual que el color y pasadas al espacio tangente de la malla (convención glTF).
- Rugosidad y metálico por clases de color (oro, acero, cota de malla, gemas, cuero), con algo de
  variación del mapa gris. Las gemas y los ojos del león brillan (emisivo).
"""
import sys, os
import numpy as np
from io import BytesIO
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import trimesh, xatlas, pygltflib

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(os.environ.get('FOTOS', os.path.join(AQUI, 'fotos')), n)   # FOTOS: otra hoja
E = float(os.environ.get('E', 0.0006))    # metros por píxel (el traje la ajusta luego al muslo)
TAM = 2048
P = 6                         # mezcla más tajante: menos dibujos dobles entre vistas
PESO = {'arriba': 0.5, 'abajo': 0.6}
for _v in ['arriba', 'abajo', 'espalda']:   # PESO_ARRIBA=0 etc.: sin esa vista
    if os.environ.get('PESO_' + _v.upper()): PESO[_v] = float(os.environ['PESO_' + _v.upper()])
LEON_Z = [float(x) for x in os.environ.get('LEON_Z', '460,690').split(',')] if os.environ.get('LEON_Z') != 'no' else None
sal = sys.argv[1]

# ---------------- hoja ----------------
col_im = np.asarray(Image.open(F('color.png')))
mask = ndi.binary_opening(col_im[..., 3] > 128, iterations=2)
H, W = mask.shape
dentro = ndi.binary_erosion(mask, iterations=3)
_, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)
c = col_im[..., :3].astype(np.float32)
R_, G_, B_ = c[..., 0], c[..., 1], c[..., 2]
gris = np.asarray(Image.open(F('gris.png')).convert('L')).astype(np.float32)
nor_im = np.asarray(Image.open(F('normales.png')).convert('RGB')).astype(np.float32) / 127.5 - 1
nor_im = ndi.gaussian_filter(nor_im, (0.7, 0.7, 0))
oro = mask & (R_ > 150) & (R_ - B_ > 60) & (G_ > 115)
gema = mask & (B_ > R_ + 50) & (B_ > 150)
cols = np.arange(W)[None, :]
cuero = mask & (R_ > G_ + 20) & (G_ > B_ + 10) & (G_ < 115) & (R_ > 70) & ~oro
malla_c = np.zeros_like(mask)
# cota de malla: gris claro sin color, con mucho contraste fino (eslabones)
lum = c.mean(2); sat = c.max(2) - c.min(2)
var = ndi.uniform_filter(lum ** 2, 7) - ndi.uniform_filter(lum, 7) ** 2
malla_c = mask & (sat < 25) & (var > 900) & ~oro
rug = np.full((H, W), 0.36, np.float32)          # acero pavonado
rug[oro] = 0.3; rug[malla_c] = 0.45; rug[gema] = 0.08; rug[cuero] = 0.72
rug = np.clip(rug + (gris - ndi.median_filter(gris, 15)) / 255 * 0.4, 0.05, 1)
met = np.ones((H, W), np.float32); met[gema] = 0; met[cuero] = 0
emi = ndi.gaussian_filter(gema.astype(np.float32), 0.8)
fuente = np.dstack([c, rug * 255, met * 255, emi * 255, nor_im])[iy, ix]     # 9 canales
dist_borde = ndi.distance_transform_edt(mask)


def muestrear(cs, rs):
    x0 = np.clip(np.floor(cs).astype(int), 0, W - 2); y0 = np.clip(np.floor(rs).astype(int), 0, H - 2)
    fx = np.clip(cs - x0, 0, 1)[:, None]; fy = np.clip(rs - y0, 0, 1)[:, None]
    return (fuente[y0, x0] * (1 - fx) * (1 - fy) + fuente[y0, x0 + 1] * fx * (1 - fy)
            + fuente[y0 + 1, x0] * (1 - fx) * fy + fuente[y0 + 1, x0 + 1] * fx * fy)


RB = 924
V = dict(frente=(105, 660, 77, 924), lado=(802, 1262, 76, 922), espalda=(2103, 2661, 78, 924),
         arriba=(2763, 3318, 297, 765), abajo=(3486, 4029, 278, 752))
cen = {k: ((v[0] + v[1]) / 2, (v[2] + v[3]) / 2) for k, v in V.items()}
SY_A = (V['lado'][1] - V['lado'][0]) / (V['arriba'][3] - V['arriba'][2])
SY_B = (V['lado'][1] - V['lado'][0]) / (V['abajo'][3] - V['abajo'][2])
SX_A = (V['arriba'][1] - V['arriba'][0]) / (V['frente'][1] - V['frente'][0])
SX_B = (V['abajo'][1] - V['abajo'][0]) / (V['frente'][1] - V['frente'][0])
ex, ey, ez = np.eye(3)
# nombre, hacia quien mira, proyección, (derecha, arriba, hacia quien mira) de la imagen en el mundo
VISTAS = [
    ('frente', -ey, lambda p: (cen['frente'][0] + p[:, 0], RB - p[:, 2]), (ex, ez, -ey)),
    ('espalda', ey, lambda p: (cen['espalda'][0] - p[:, 0], RB - p[:, 2]), (-ex, ez, ey)),
    # el lateral de la hoja mira a la izquierda (delante = izquierda de la imagen)
    ('lado', ex, lambda p: (cen['lado'][0] + p[:, 1], RB - p[:, 2]), (ey, ez, ex)),
    ('lado_espejo', -ex, lambda p: (cen['lado'][0] + p[:, 1], RB - p[:, 2]), (ey, ez, -ex)),
    ('arriba', ez, lambda p: (cen['arriba'][0] + p[:, 0] * SX_A, cen['arriba'][1] - p[:, 1] / SY_A), (ex, ey, ez)),
    ('abajo', -ez, lambda p: (cen['abajo'][0] - p[:, 0] * SX_B, cen['abajo'][1] - p[:, 1] / SY_B), (-ex, ey, -ez)),
]

# ---------------- malla ----------------
d = np.load(os.environ.get('MALLA', os.path.join(AQUI, 'malla_muslera.npz')))
m = trimesh.Trimesh(d['v'].astype(np.float64), d['f'], process=True)
partes = m.split(only_watertight=False)
m = trimesh.util.concatenate([q for q in partes if len(q.faces) > int(os.environ.get('MIN_CARAS', 80))])   # MIN_CARAS: quita trozos sueltos
print('triángulos', len(m.faces), 'piezas', len(partes))
ms = trimesh.graph.smooth_shade(m, angle=np.radians(60))
V3 = ms.vertices; Fc = ms.faces; Nv = ms.vertex_normals
# orientación general (para elegir la foto): normales de una copia muy alisada. Con las de la malla
# tal cual, cada bulto elegía una foto distinta y salían parches y dos leones a tres cuartos
liso = m.copy()
trimesh.smoothing.filter_taubin(liso, lamb=0.6, nu=-0.62, iterations=60)
_, cerca = cKDTree(m.vertices).query(V3)
Nlis = liso.vertex_normals[cerca]
pts, _ = trimesh.sample.sample_surface(m, int(m.area * 4))
pts = np.concatenate([pts, m.vertices, m.triangles_center])

atlas = xatlas.Atlas()
atlas.add_mesh(V3.astype(np.float32), Fc.astype(np.uint32), Nv.astype(np.float32))
po = xatlas.PackOptions(); po.resolution = TAM; po.padding = 4; po.bilinear = True
atlas.generate(xatlas.ChartOptions(), po)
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
P3 = (V3[vo] * bc[..., None]).sum(1)
N3 = (Nv[vo] * bc[..., None]).sum(1)
N3 /= np.maximum(np.linalg.norm(N3, axis=1, keepdims=True), 1e-9)
NL = (Nlis[vo] * bc[..., None]).sum(1)
NL /= np.maximum(np.linalg.norm(NL, axis=1, keepdims=True), 1e-9)
print('texels', len(tt))

acum = np.zeros((len(tt), 6)); nacum = np.zeros((len(tt), 3)); wsum = np.zeros(len(tt))
mejor_w = np.full(len(tt), -1.0); mejor_s = np.zeros((len(tt), 6))
dom_w = np.zeros(len(tt)); dom_v = np.full(len(tt), -1)
for k, (nombre, dv, proy, ejes) in enumerate(VISTAS):
    cs, rs = proy(P3)
    ci = np.clip(np.round(cs).astype(int), 0, W - 1); ri = np.clip(np.round(rs).astype(int), 0, H - 1)
    dentro_v = mask[ri, ci]
    nd = np.maximum(NL @ dv, 0)
    pc, pr = proy(pts)
    pci = np.clip(np.round(pc).astype(int), 0, W - 1); pri = np.clip(np.round(pr).astype(int), 0, H - 1)
    zb = np.full((H, W), np.inf)
    np.minimum.at(zb, (pri, pci), -(pts @ dv))
    zb = ndi.minimum_filter(zb, size=3)
    vis = -(P3 @ dv) <= zb[ri, ci] + 6
    borde = np.clip((dist_borde[ri, ci] - 1.0) / 5.0, 0.05, 1.0)
    w = PESO.get(nombre, 1.0) * nd ** P * borde * (dentro_v & vis)
    if nombre.startswith('lado') and LEON_Z:
        # el perfil del león no se pinta en los costados (saldrían dos leones)
        w = w * ~((np.abs(P3[:, 0] + 20) < 110) & (P3[:, 1] < -20) & (P3[:, 2] > LEON_Z[0]) & (P3[:, 2] < LEON_Z[1]))
    s = muestrear(cs, rs)
    nw = s[:, 6:7] * ejes[0] + s[:, 7:8] * ejes[1] + s[:, 8:9] * ejes[2]      # normal de la foto, en el mundo
    acum += s[:, :6] * w[:, None]; nacum += nw * w[:, None]; wsum += w
    mas = w > dom_w; dom_w[mas] = w[mas]; dom_v[mas] = k
    w2 = nd * dentro_v
    mej = w2 > mejor_w; mejor_w[mej] = w2[mej]; mejor_s[mej] = s[mej, :6]
    print(f'  {nombre}: texels con peso {int((w > 1e-4).sum())}')
sin = wsum < 1e-6
print('texels sin vista visible', int(sin.sum()), 'de', len(tt))
res = np.where(sin[:, None], mejor_s, acum / np.maximum(wsum, 1e-12)[:, None])
nmun = np.where(sin[:, None], N3, nacum)
nmun /= np.maximum(np.linalg.norm(nmun, axis=1, keepdims=True), 1e-9)
# tapas de arriba y abajo, dentro del hueco del muslo de las vistas de arriba y abajo: oscuras, como el forro
RX, RY, CX, CY = d['hueco']
fila = np.clip(np.round(RB - P3[:, 2]).astype(int), 0, H - 1)
ryv = d['ry'][fila]; rxv = ryv * RX / RY
qq = np.sqrt(((P3[:, 0] - CX) / rxv) ** 2 + ((P3[:, 1] - d['ymid'][fila] - CY) / ryv) ** 2)
en_hueco = (qq < 1.0) & (np.abs(N3[:, 2]) > 0.5)        # tapas de arriba y abajo
if os.environ.get('SIN_HUECO'): en_hueco[:] = False   # placa (rodillera): no tiene tapas
res[en_hueco] = [34, 36, 42, 0.6 * 255, 0.3 * 255, 0]
nmun[en_hueco] = N3[en_hueco]
print('texels del hueco', int(en_hueco.sum()))
if os.environ.get('COLOR_VISTA'):
    pal = np.array([[230, 60, 60], [60, 200, 60], [60, 90, 230], [230, 200, 40], [40, 220, 220], [220, 60, 220]], float)
    res[:, :3] = np.where(sin[:, None], 128, pal[np.maximum(dom_v, 0)])


# ---------------- espacio tangente (convención glTF: +X = +u, +Y = arriba en la imagen = -v) ----------------
def a_gltf(p):
    return np.stack([p[:, 0] * E, p[:, 2] * E, -p[:, 1] * E], 1)


def a_gltf_n(n):
    return np.stack([n[:, 0], n[:, 2], -n[:, 1]], 1)


tri_p = a_gltf(V3[vmap[idx_n].reshape(-1)]).reshape(-1, 3, 3)
tri_uv = uv_n[idx_n]
e1 = tri_p[:, 1] - tri_p[:, 0]; e2 = tri_p[:, 2] - tri_p[:, 0]
du1 = tri_uv[:, 1, 0] - tri_uv[:, 0, 0]; dv1 = tri_uv[:, 1, 1] - tri_uv[:, 0, 1]
du2 = tri_uv[:, 2, 0] - tri_uv[:, 0, 0]; dv2 = tri_uv[:, 2, 1] - tri_uv[:, 0, 1]
r = du1 * dv2 - du2 * dv1
r = np.where(np.abs(r) < 1e-12, 1e-12, r)
Tt = (e1 * dv2[:, None] - e2 * dv1[:, None]) / r[:, None]       # dP/du
Bt = (e2 * du1[:, None] - e1 * du2[:, None]) / r[:, None]       # dP/dv
Ng = a_gltf_n(N3); nm = a_gltf_n(nmun)
T = Tt[tt]; T -= Ng * (T * Ng).sum(1, keepdims=True); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-12)
Bu = -Bt[tt]; Bu -= Ng * (Bu * Ng).sum(1, keepdims=True); Bu -= T * (Bu * T).sum(1, keepdims=True)
Bu /= np.maximum(np.linalg.norm(Bu, axis=1, keepdims=True), 1e-12)
nts = np.stack([(nm * T).sum(1), (nm * Bu).sum(1), (nm * Ng).sum(1)], 1)
nts[:, 2] = np.maximum(nts[:, 2], 0.15)
nts /= np.linalg.norm(nts, axis=1, keepdims=True)
if os.environ.get('SIN_NORMALES'):
    nts[:] = [0, 0, 1]

img = np.zeros((atlas.height, atlas.width, 9), np.float32)
lleno = np.zeros((atlas.height, atlas.width), bool)
img[ys, xs] = np.concatenate([res, nts], 1); lleno[ys, xs] = True
_, (jy, jx) = ndi.distance_transform_edt(~lleno, return_indices=True)
img = img[jy, jx]
rgb = np.clip(img[..., :3], 0, 255).astype(np.uint8)
mr = np.stack([np.full(img.shape[:2], 255.0), img[..., 3], img[..., 4]], -1).clip(0, 255).astype(np.uint8)
em = np.clip(img[..., :3] * np.clip(img[..., 5:6] / 255 * 1.5, 0, 1), 0, 255).astype(np.uint8)
nrm = np.clip((img[..., 6:9] + 1) * 127.5, 0, 255).astype(np.uint8)
Image.fromarray(rgb).save(sal.replace('.glb', '_textura.jpg'), quality=90)

# ---------------- GLB ----------------
blob = bytearray(); bvs = []; accs = []


def poner(arr, ctype, tipo, target=None, minmax=False):
    while len(blob) % 4: blob.append(0)
    arr = np.ascontiguousarray(arr)
    bvs.append(pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=arr.nbytes, target=target))
    blob.extend(arr.tobytes())
    a = pygltflib.Accessor(bufferView=len(bvs) - 1, componentType=ctype, count=len(arr), type=tipo)
    if minmax: a.min = arr.min(0).tolist(); a.max = arr.max(0).tolist()
    accs.append(a); return len(accs) - 1


def imagen(a, q=90, fmt='JPEG'):
    b = BytesIO(); Image.fromarray(a).resize((TAM, TAM), Image.LANCZOS).save(b, fmt, quality=q)
    while len(blob) % 4: blob.append(0)
    bvs.append(pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=len(b.getvalue())))
    blob.extend(b.getvalue())
    return pygltflib.Image(bufferView=len(bvs) - 1, mimeType='image/jpeg' if fmt == 'JPEG' else 'image/png')


uniq, inv = np.unique(idx_n.ravel(), return_inverse=True)
pos = a_gltf(V3[vmap[uniq]]).astype(np.float32); nor = a_gltf_n(Nv[vmap[uniq]]).astype(np.float32)
at = pygltflib.Attributes(POSITION=poner(pos, 5126, 'VEC3', 34962, True), NORMAL=poner(nor, 5126, 'VEC3', 34962),
                          TEXCOORD_0=poner(uv_n[uniq].astype(np.float32), 5126, 'VEC2', 34962))
prim = pygltflib.Primitive(attributes=at, indices=poner(inv.astype(np.uint32), 5125, 'SCALAR', 34963), material=0)
imgs = [imagen(rgb, 90), imagen(mr, 90), imagen(nrm, 95), imagen(em, 85)]
g = pygltflib.GLTF2(
    asset=pygltflib.Asset(generator='salon-3d muslera', version='2.0'),
    scene=0, scenes=[pygltflib.Scene(nodes=[0])],
    nodes=[pygltflib.Node(mesh=0, name=os.environ.get('NOMBRE', 'Muslera_leon'))],
    meshes=[pygltflib.Mesh(primitives=[prim], name=os.environ.get('NOMBRE', 'Muslera_leon'))],
    samplers=[pygltflib.Sampler(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)],
    images=imgs, textures=[pygltflib.Texture(sampler=0, source=i) for i in range(4)],
    materials=[pygltflib.Material(name='Oro_y_acero', pbrMetallicRoughness=pygltflib.PbrMetallicRoughness(
        baseColorTexture=pygltflib.TextureInfo(index=0), metallicRoughnessTexture=pygltflib.TextureInfo(index=1),
        metallicFactor=1.0, roughnessFactor=1.0),
        normalTexture=pygltflib.NormalMaterialTexture(index=2, scale=1.0),
        emissiveTexture=pygltflib.TextureInfo(index=3), emissiveFactor=[1.0, 1.0, 1.0], doubleSided=True)],
    accessors=accs, bufferViews=bvs)
while len(blob) % 4: blob.append(0)
g.buffers = [pygltflib.Buffer(byteLength=len(blob))]
g.set_binary_blob(bytes(blob))
g.save_binary(sal)
print('guardado', sal, round(os.path.getsize(sal) / 1e6, 2), 'MB', 'triángulos', len(Fc))
