"""Mezcla las vistas de la hoja en UNA textura propia del modelo (quita los cortes en sierra).

La app pinta cada triángulo con una sola vista de la hoja (`color_map_views`): donde la
superficie gira, triángulos vecinos cogen vistas distintas y la frontera sale en escalera, con
islas sueltas y franjas en los costados. Este programa rehace la piel de un GLB ya exportado:

1. Despliega la malla (xatlas) en un atlas propio de TAM x TAM.
2. Para cada texel saca su punto 3D y su normal y lo proyecta en cada vista de la hoja.
3. Mezcla las vistas con peso  peso_vista * max(0, n·d)^P * visible * lejos_del_borde:
   - visible: la vista ve ese punto (z-buffer de la propia malla en esa vista, con un margen
     hacia el ocultador); así el costado tapado por el brazo no coge el brazo del perfil.
   - lejos_del_borde: cerca del contorno de la figura en la hoja (tinta) pesa menos.
4. Hace lo mismo con rugosidad y metálico, y escribe el GLB con las UV, la textura y el mapa
   _mr nuevos (conserva esqueleto, pesos y animaciones).

Uso (necesita `pip install xatlas pygltflib`):
    python3 mezclar_vistas.py config.json entrada.glb salida.glb [color_alternativo.png]
    DEPURAR=1 ...   pinta de magenta lo que ninguna vista ve (antes de rellenarlo) e imprime por qué
    DESFASE=dx,dy,dz ...  para el animado: lo que la app lo ha movido respecto al quieto (m del GLB;
                          compara las cajas de los dos, p. ej. con inspeccionar_glb.py)
    COLOR_VISTA=1 ...  pinta cada texel del color de la vista que más pesa en él (gris: ninguna);
                    sirve para ver qué foto pinta cada zona (p. ej. el costado del torso)
    ZONA=z_min,z_max ...  imprime, vista a vista, qué pasa en el costado derecho del cuerpo a esa
                    altura (dentro, visible, peso)

NORMALES=fotos/normales.png ...  además hace un MAPA DE NORMALES con la hoja de normales (misma
                    disposición que la de color; R derecha, G arriba, B hacia quien mira): de cada vista
                    toma solo el detalle fino (la normal menos su versión borrosa, SIGMA_NORMALES px de la
                    hoja, 6 por defecto) y lo suma a la normal de la malla con FUERZA (1,5 por defecto),
                    así no se pelea con la forma del modelo. Las vistas de lado 0 (bastón) no aportan.
NORMALES_SIN=x0,x1,y0,y1,z0,z1 ...  (o "normales_sin" en el json; varias cajas con ';') quita el detalle
                    de normales dentro de esas cajas (m del script). Úsalo en la cara (guerrero león).
MANTENER_UV=1 ...  no despliega de nuevo: usa las UV del GLB (ya mezclado) y deja su color y su
                    rugosidad; sirve para añadir solo el mapa de normales a un GLB terminado (con tela).

Sirve igual para el GLB quieto y para el animado (conserva huesos, pesos y animaciones). El color
alternativo (por ejemplo la imagen realista a otra resolución) se escala solo al tamaño de la
máscara. Lo que ninguna vista ve (cantos del relieve, interior de brazos y piernas) toma el color
de la superficie vista más cercana en 3D. Ejemplo completo: soldado2/vistas_mezcla.json.

config.json (coordenadas de la hoja, igual que `vista()` de los scripts):
{
  "color": "fotos/hoja.png", "rugosidad": "fotos/rugosidad.png", "metalico": "fotos/metalico.png",
  "mascara": "fotos/hoja.png",            # alfa > 128 = figura (o fondo blanco si no hay alfa)
  "tam": 2048, "P": 4, "tolerancia": 0.015, "calidad": 85,
  "brazos": {"x_min": 0.225},             # piezas con el centro a más de 0,225 m del eje = brazos
                                          # (con 0,2 las placas de la cadera del soldado 2, a 0,20-0,21,
                                          # contaban como brazo y el perfil les pintaba la mano)
  "rug_min": 90, "rug_k": 0.65,           # rugosidad = rug_min + rug_k * gris
  "deshacer": {"M": [[..]], "C0": [..], "C1": [..]},   # espada girada en el script (opcional):
                                          # v = C1 + M (v0 - C0); su foto se toma en v0
  "vistas": [ {"nombre": "frente", "eje": "y", "lado": -1, "h0": .., "h1": .., "w0": .., "w1": ..,
               "c0": .., "c1": .., "r0": .., "r1": .., "peso": 1.3, "fila_min": 0, "espada": false,
               "sin_brazos": false, "cuerpo_fuera": [[285, 660, -0.14, 0.26, 8]], "fuera": [[0.15, 9, 180, 240]],
               "fuera_y": [[-0.08, 104, 180, 0.04, 12]]}, ...]
}
h = X (eje "y") o Y (eje "x"); w = Z. La columna de la hoja es c0 + (h-h0)/(h1-h0)*(c1-c0) y la
fila r0 + (w-w0)/(w1-w0)*(r1-r0). Las vistas con "espada": true solo pintan los triángulos que la
app pintó con esa vista (se reconocen por sus UV viejas dentro de "u_espada") y esos triángulos
solo usan esas vistas; la espada no tapa nada en las demás vistas (no está dibujada en la mano).
Ejes del GLB: x = X, y = Z (arriba), z = -Y.
"""
import json
import os
import struct
import sys
from io import BytesIO

import numpy as np
import pygltflib
import xatlas
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

TIPOS = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NCOMP = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}


def leer(g, blob, i):
    a = g.accessors[i]
    bv = g.bufferViews[a.bufferView]
    dt = np.dtype(TIPOS[a.componentType]); n = NCOMP[a.type]
    off = (bv.byteOffset or 0) + (a.byteOffset or 0)
    stride = bv.byteStride or dt.itemsize * n
    if stride == dt.itemsize * n:
        arr = np.frombuffer(blob, dt, a.count * n, off).reshape(a.count, n)
    else:
        raw = np.frombuffer(blob, np.uint8, stride * (a.count - 1) + dt.itemsize * n, off)
        arr = np.stack([np.frombuffer(raw[k * stride:k * stride + dt.itemsize * n].tobytes(), dt)
                        for k in range(a.count)])
    arr = arr.copy()
    if a.normalized and dt.kind in 'ui':
        arr = arr.astype(np.float32) / np.iinfo(dt).max
    return arr


def cargar_imagen(ruta, tam=None):
    im = Image.open(ruta)
    if tam is not None and im.size != tam:
        im = im.convert('RGBA' if 'A' in im.mode else 'RGB').resize(tam, Image.LANCZOS)
    return im


def main():
    cfg = json.load(open(sys.argv[1]))
    ent, sal = sys.argv[2], sys.argv[3]
    color_alt = sys.argv[4] if len(sys.argv) > 4 else None
    import os
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    ruta = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    TAM = cfg.get('tam', 2048); P = cfg.get('P', 4); TOL = cfg.get('tolerancia', 0.015)

    # ---------- hoja: máscara, color limpio de tinta en el contorno, rugosidad y metálico ----------
    mim = cargar_imagen(ruta(cfg['mascara']))
    W, H = mim.size
    ma = np.asarray(mim)
    if ma.ndim == 3 and ma.shape[2] == 4:
        mask = ma[..., 3] > 128
    else:
        rgb = np.asarray(mim.convert('RGB')).astype(int)
        mask = (rgb.min(2) < 230) | ((rgb.max(2) - rgb.min(2)) > 18)
    mask = ndi.binary_fill_holes(ndi.binary_opening(mask, iterations=1))
    dist_borde = ndi.distance_transform_edt(mask)
    dentro = ndi.binary_erosion(mask, iterations=3)
    _, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)

    def hoja(rutai, gris=False):
        im = cargar_imagen(rutai, (W, H)).convert('RGB')
        a = np.asarray(im).astype(np.float32)[iy, ix]
        return a[..., :1] if gris else a

    col = hoja(color_alt if color_alt else ruta(cfg['color']))
    rug = hoja(ruta(cfg['rugosidad']), True)
    met = hoja(ruta(cfg['metalico']), True)
    fuente = np.concatenate([col, rug, met], 2)          # 5 canales
    NORMALES = os.environ.get('NORMALES') or cfg.get('normales')
    if NORMALES:
        # detalle fino de la hoja de normales: normal menos su versión borrosa (solo dentro de la figura)
        nim = np.asarray(cargar_imagen(ruta(NORMALES), (W, H)).convert('RGB')).astype(np.float32) / 127.5 - 1
        nim /= np.maximum(np.linalg.norm(nim, axis=2, keepdims=True), 1e-6)
        sg = float(os.environ.get('SIGMA_NORMALES', 6)); mf = mask.astype(np.float32)
        den_ = ndi.gaussian_filter(mf, sg)
        nb = np.stack([ndi.gaussian_filter(nim[..., k] * mf, sg) for k in range(3)], 2) / np.maximum(den_, 1e-6)[..., None]
        nb /= np.maximum(np.linalg.norm(nb, axis=2, keepdims=True), 1e-6)
        det = (nim - nb)[iy, ix]
        fuente = np.concatenate([fuente, det], 2)        # 8 canales
        print('normales:', NORMALES, 'sigma', sg)
    NC = fuente.shape[2]

    def muestrear(cs, rs):
        x0 = np.clip(np.floor(cs).astype(int), 0, W - 2); y0 = np.clip(np.floor(rs).astype(int), 0, H - 2)
        fx = np.clip(cs - x0, 0, 1)[:, None]; fy = np.clip(rs - y0, 0, 1)[:, None]
        return (fuente[y0, x0] * (1 - fx) * (1 - fy) + fuente[y0, x0 + 1] * fx * (1 - fy)
                + fuente[y0 + 1, x0] * (1 - fx) * fy + fuente[y0 + 1, x0 + 1] * fx * fy)

    # ---------- GLB ----------
    g = pygltflib.GLTF2().load(ent)
    blob = g.binary_blob()
    prims = [(mi, pi, p) for mi, m in enumerate(g.meshes) for pi, p in enumerate(m.primitives)]
    datos = []
    for mi, pi, p in prims:
        d = {'pos': leer(g, blob, p.attributes.POSITION).astype(np.float64),
             'nor': leer(g, blob, p.attributes.NORMAL).astype(np.float64),
             'uv': leer(g, blob, p.attributes.TEXCOORD_0).astype(np.float64),
             'idx': leer(g, blob, p.indices).reshape(-1, 3).astype(np.int64)}
        if p.attributes.JOINTS_0 is not None:
            d['jo'] = leer(g, blob, p.attributes.JOINTS_0)
            d['jo_tipo'] = g.accessors[p.attributes.JOINTS_0].componentType
            d['we'] = leer(g, blob, p.attributes.WEIGHTS_0).astype(np.float32)
        datos.append(d)
    off = 0; pos_all = []; caras = []; rango = []
    for d in datos:
        pos_all.append(d['pos']); caras.append(d['idx'] + off)
        rango.append((sum(len(c) for c in caras[:-1]), sum(len(c) for c in caras)))
        off += len(d['pos'])
    pos_all = np.concatenate(pos_all); caras = np.concatenate(caras)
    nor_all = np.concatenate([d['nor'] for d in datos]); uv_old = np.concatenate([d['uv'] for d in datos])
    print('vértices', len(pos_all), 'triángulos', len(caras))
    # DESFASE=dx,dy,dz (m del GLB): cuánto ha movido el "Animar" de la app el modelo respecto al
    # quieto (recentra en X/Z con la caja, que se va hacia un arma larga). Solo para proyectar
    pos_proy = pos_all
    if os.environ.get('DESFASE'):
        pos_proy = pos_all - np.array([float(t) for t in os.environ['DESFASE'].split(',')])
        print('desfase', os.environ['DESFASE'])

    # triángulos de la espada: los que la app pintó con la vista de la espada
    ue = cfg.get('u_espada')
    espada_tri = np.zeros(len(caras), bool)
    if ue:
        uc = uv_old[caras].mean(1)[:, 0]
        espada_tri = (uc >= ue[0]) & (uc <= ue[1])
    if cfg.get('deshacer'):
        # espada girada: la app la pinta con la vista equivocada (proyecta por la posición) y sus UV
        # viejas ya no la delatan. Es espada cada pieza suelta que, devuelta a su sitio de la hoja,
        # cae casi entera dentro de la silueta de la vista de la espada y en su plano
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        dz = cfg['deshacer']
        Mx = np.array(dz['M']); C0 = np.array(dz['C0']); C1 = np.array(dz['C1'])
        cg = pos_proy[caras].mean(1)                         # glTF -> coordenadas del script
        U = C0 + (np.stack([cg[:, 0], -cg[:, 2], cg[:, 1]], 1) - C1) @ Mx
        ve = [v for v in cfg['vistas'] if v.get('espada')][0]
        ex_ = 1 if ve['eje'] == 'x' else 0
        cs = ve['c0'] + (U[:, ex_] - ve['h0']) / (ve['h1'] - ve['h0']) * (ve['c1'] - ve['c0'])
        rs = ve['r0'] + (U[:, 2] - ve['w0']) / (ve['w1'] - ve['w0']) * (ve['r1'] - ve['r0'])
        ok = (cs >= ve['c0']) & (cs < ve['c1']) & (rs >= ve['r0']) & (rs < ve['r1'])
        ci = np.clip(np.round(cs).astype(int), 0, W - 1); ri = np.clip(np.round(rs).astype(int), 0, H - 1)
        ok &= mask[ri, ci] & (np.abs(U[:, 1 - ex_] - C0[1 - ex_]) < dz.get('grosor', 0.03))
        nv = len(pos_all)
        e = np.concatenate([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
        nc, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv)),
                                       directed=False)
        lt = lab[caras[:, 0]]
        frac = np.bincount(lt, ok.astype(float), nc) / np.maximum(np.bincount(lt, None, nc), 1)
        espada_tri = frac[lt] >= 0.9
    print('triángulos de espada', int(espada_tri.sum()))
    # brazos: piezas sueltas (componentes conexas) con el centro lejos del eje (|x| > x_min). Las
    # vistas con "sin_brazos" (perfiles con el brazo levantado) no los pintan ni los usan para tapar
    brazo_tri = np.zeros(len(caras), bool)
    if cfg.get('brazos'):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        nv = len(pos_all)
        e = np.concatenate([caras[:, [0, 1]], caras[:, [1, 2]], caras[:, [2, 0]]])
        adj = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(nv, nv))
        nc, lab = connected_components(adj, directed=False)
        lt = lab[caras[:, 0]]
        cx = np.bincount(lt, pos_proy[caras].mean(1)[:, 0], nc) / np.maximum(np.bincount(lt, None, nc), 1)
        brazo_tri = (np.abs(cx[lt]) > cfg['brazos']['x_min']) & ~espada_tri
        print('piezas', nc, 'triángulos de brazos', int(brazo_tri.sum()))

    # ---------- despliegue ----------
    if os.environ.get('MANTENER_UV'):
        class _A: pass
        atlas = _A(); atlas.width = atlas.height = TAM; atlas.chart_count = 0
        vmap = np.arange(len(pos_all)); idx_n = caras.copy(); uv_n = uv_old.copy()
    else:
      atlas = xatlas.Atlas()
      atlas.add_mesh(pos_all.astype(np.float32), caras.astype(np.uint32))
      po = xatlas.PackOptions(); po.resolution = TAM; po.padding = 4; po.bilinear = True
      co = xatlas.ChartOptions()
      atlas.generate(co, po)
      vmap, idx_n, uv_n = atlas[0]
    print('atlas', atlas.width, 'x', atlas.height, 'cartas', atlas.chart_count, 'vértices nuevos', len(vmap))
    assert len(idx_n) == len(caras)

    # ---------- texel -> triángulo ----------
    uvp = uv_n * np.array([atlas.width, atlas.height])
    idim = Image.new('I', (atlas.width, atlas.height), 0)
    dr = ImageDraw.Draw(idim)
    for t, tri in enumerate(idx_n):
        pts = [tuple(uvp[v]) for v in tri]
        dr.polygon(pts, fill=t + 1, outline=t + 1)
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
    b0 = 1 - b1 - b2
    bc = np.clip(np.stack([b0, b1, b2], 1), 0, 1); bc /= bc.sum(1, keepdims=True)
    vo = vmap[idx_n[tt]]                       # vértices originales del triángulo
    Pg = (pos_proy[vo] * bc[..., None]).sum(1)
    Ng = (nor_all[vo] * bc[..., None]).sum(1)
    Ng /= np.maximum(np.linalg.norm(Ng, axis=1, keepdims=True), 1e-9)
    # a ejes del script: X = x, Y = -z, Z = y
    P3 = np.stack([Pg[:, 0], -Pg[:, 2], Pg[:, 1]], 1)
    N3 = np.stack([Ng[:, 0], -Ng[:, 2], Ng[:, 1]], 1)
    es_esp = espada_tri[tt]
    es_brazo = brazo_tri[tt]
    print('texels', len(tt))

    # ---------- mezcla ----------
    acum = np.zeros((len(tt), NC), np.float64); wsum = np.zeros(len(tt))
    mejor_w = np.full(len(tt), -1.0); mejor_s = np.zeros((len(tt), NC))
    dom_w = np.zeros(len(tt)); dom_v = np.full(len(tt), -1)      # vista que más pesa (COLOR_VISTA=1)
    dbg = []; difs = {}
    for v in cfg['vistas']:
        eje, lado = v['eje'], v['lado']
        Pv, Nv = P3, N3
        if v.get('espada') and cfg.get('deshacer'):
            # la espada se giró en el script alrededor de su empuñadura (C0 -> C1, matriz M):
            # su foto se toma en la postura sin girar
            dz = cfg['deshacer']
            Mx = np.array(dz['M']); C0 = np.array(dz['C0']); C1 = np.array(dz['C1'])
            Pv = np.where(es_esp[:, None], C0 + (P3 - C1) @ Mx, P3)
            Nv = np.where(es_esp[:, None], N3 @ Mx, N3)
        h = Pv[:, 0] if eje == 'y' else Pv[:, 1]
        cs = v['c0'] + (h - v['h0']) / (v['h1'] - v['h0']) * (v['c1'] - v['c0'])
        rs = v['r0'] + (Pv[:, 2] - v['w0']) / (v['w1'] - v['w0']) * (v['r1'] - v['r0'])
        dvec = np.zeros(3); dvec[1 if eje == 'y' else 0] = lado if lado else 1
        nd = Nv @ dvec
        nd = np.abs(nd) if lado == 0 else np.maximum(nd, 0)
        ci = np.clip(np.round(cs).astype(int), 0, W - 1); ri = np.clip(np.round(rs).astype(int), 0, H - 1)
        dentro_v = (cs >= v['c0']) & (cs < v['c1']) & (rs >= max(v['r0'], v.get('fila_min', 0))) & (rs < v['r1'])
        dentro_v &= mask[ri, ci]
        # "fuera": zonas que esta vista no pinta, [|X| mín, |X| máx, fila mín, fila máx] (filas de
        # esta vista); p. ej. picos de hombrera junto al cuello que en el perfil caen sobre la cara
        for xa, xb, fa, fb in v.get('fuera', []):
            dentro_v &= ~((np.abs(P3[:, 0]) >= xa) & (np.abs(P3[:, 0]) <= xb) & (rs >= fa) & (rs <= fb))
        # "fuera_y": [Y máx, fila mín, fila máx]: no pinta lo que está por delante de Y (Y < Y máx;
        # el personaje mira a -Y). En los perfiles, la cara: su ojo, ceja y boca caen en la mejilla,
        # detrás de los del frente, y salían dos ojos y dos cejas en cada lado
        # Un 4.º valor (banda, m) hace la entrada gradual: de nada en Y máx a todo en Y máx + banda;
        # un 5.º (filas) la difumina también arriba y abajo, para que no quede un escalón
        suave = np.ones(len(tt))
        for fy in v.get('fuera_y', []):
            ya, fa, fb = fy[:3]; banda = fy[3] if len(fy) > 3 else 0; bf = fy[4] if len(fy) > 4 else 0
            if banda <= 0 and bf <= 0:
                dentro_v &= ~((P3[:, 1] < ya) & (rs >= fa) & (rs <= fb))
                continue
            fuera_h = np.clip((P3[:, 1] - ya) / banda, 0, 1) if banda > 0 else (P3[:, 1] >= ya).astype(float)
            dentro_f = np.minimum(rs - fa, fb - rs)
            dentro_f = np.clip(dentro_f / bf, 0, 1) if bf > 0 else (dentro_f >= 0).astype(float)
            suave = np.minimum(suave, 1 - (1 - fuera_h) * dentro_f)
        # "cuerpo_fuera": [[fila mín, fila máx, Y mín, Y máx, filas de fundido]]. En un perfil con el
        # brazo colgando, el brazo y la mano dibujados tapan el costado del torso y el brazo 3D no
        # cubre lo mismo: el costado cogía otro brazo y otra mano (dos brazos en cada lado). En esa
        # franja esta vista solo pinta los brazos; el costado lo pintan los perfiles de brazos
        # alzados (pose T) y, de refilón, frente y espalda
        for cf in v.get('cuerpo_fuera', []):
            fa, fb, ya, yb = cf[:4]; bf = cf[4] if len(cf) > 4 else 0
            df = np.minimum(rs - fa, fb - rs)
            df = np.clip(df / bf, 0, 1) if bf > 0 else (df >= 0).astype(float)
            df = df * ((P3[:, 1] >= ya) & (P3[:, 1] <= yb)) * (~es_brazo & ~es_esp)
            suave = np.minimum(suave, 1 - df)
        propio = es_esp if v.get('espada') else ~es_esp
        if v.get('sin_brazos'):
            propio = propio & ~es_brazo
        # visibilidad: z-buffer de la malla (sin la espada) en esta vista
        if lado != 0:
            prof = -(P3 @ dvec)                 # menor = más cerca de quien mira
            zb = np.full((H, W), np.inf)
            occ = ~es_esp & dentro_v
            if v.get('sin_brazos'):
                occ &= ~es_brazo
            np.minimum.at(zb, (ri[occ], ci[occ]), prof[occ])
            zb = ndi.minimum_filter(zb, size=5)
            vis = prof <= zb[ri, ci] + TOL
            if os.environ.get('DEPURAR'):
                zraw = np.full((H, W), np.inf); np.minimum.at(zraw, (ri[occ], ci[occ]), prof[occ])
                dif = prof - zb[ri, ci]; dif2 = prof - zraw[ri, ci]
                difs[v['nombre']] = (dif, dif2)
        else:
            vis = np.ones(len(tt), bool)
        borde = np.clip((dist_borde[ri, ci] - 2.0) / 6.0, 0.05, 1.0)
        w = v.get('peso', 1.0) * nd ** P * borde * suave * (dentro_v & propio & vis)
        s = muestrear(cs, rs)
        if NC > 5:
            # detalle de la normal: de los ejes de esta vista (derecha, arriba, hacia quien mira) a los del script
            if lado == 0:
                s[:, 5:] = 0
            else:
                eh = np.zeros(3); eh[0 if eje == 'y' else 1] = 1
                der = np.sign((v['c1'] - v['c0']) / (v['h1'] - v['h0'])) * eh
                arr = np.array([0, 0, np.sign((v['r0'] - v['r1']) / (v['w1'] - v['w0']))])
                dd = s[:, 5:8].copy()
                s[:, 5:8] = dd[:, :1] * der + dd[:, 1:2] * arr + dd[:, 2:3] * dvec
        if os.environ.get('DEPURAR'):
            dbg.append((v['nombre'], dentro_v, propio, vis, nd))
        acum += s * w[:, None]; wsum += w
        mas = w > dom_w; dom_w[mas] = w[mas]; dom_v[mas] = cfg['vistas'].index(v)
        if os.environ.get('ZONA'):      # ZONA="z_min,z_max": costado derecho del cuerpo a esa altura
            za, zb_ = [float(x) for x in os.environ['ZONA'].split(',')]
            q = ~es_brazo & ~es_esp & (N3[:, 0] < -0.3) & (P3[:, 0] < -0.1) & (P3[:, 2] > za) & (P3[:, 2] < zb_)
            vv = vis if lado != 0 else np.ones(len(tt), bool)
            print(f"    zona {v['nombre']}: n={int(q.sum())} dentro {dentro_v[q].mean():.2f} propio {propio[q].mean():.2f} "
                  f"visible {vv[q].mean():.2f} nd {nd[q].mean():.2f} filas {np.percentile(rs[q], [5, 50, 95]).round(0)} "
                  f"cols {np.percentile(cs[q], [5, 50, 95]).round(0)} peso {w[q].mean():.3f}")
            qq = q & (w > 1e-4)
            if qq.any():
                print(f"      con peso {qq.sum() / q.sum():.2f}: Y {np.percentile(P3[qq, 1], [5, 50, 95]).round(3)} filas {np.percentile(rs[qq], [5, 50, 95]).round(0)} suave {np.percentile(suave[qq], [5, 50, 95]).round(2)}")
        # reserva sin visibilidad (para texels que ninguna vista ve)
        w2 = nd * (dentro_v & propio)
        mej = w2 > mejor_w
        mejor_w[mej] = w2[mej]; mejor_s[mej] = s[mej]
        print(f"  {v['nombre']}: texels con peso {int((w > 1e-4).sum())}")
    sin = wsum < 1e-9
    print('texels sin vista visible', int(sin.sum()), 'de', len(tt))
    for n_, dv, pr, vi, nd_ in dbg:
        q = sin
        print(f'    {n_}: dentro {dv[q].mean():.2f} propio {pr[q].mean():.2f} visible {vi[q & dv].mean() if (q & dv).any() else 0:.2f} nd>0.05 {(nd_[q] > 0.05).mean():.2f}')
    if os.environ.get('DEPURAR'):
        q = sin & ~es_esp
        for n_, (d1, d2) in difs.items():
            print('   ', n_, 'dif (con filtro / sin) percentiles 10,50,90:', np.percentile(d1[q], [10, 50, 90]).round(3), np.percentile(d2[q], [10, 50, 90]).round(3))
        print('    Z de los sin vista:', np.percentile(P3[q, 2], [10, 50, 90]).round(2))
    res = np.where(sin[:, None], mejor_s, acum / np.maximum(wsum, 1e-12)[:, None])
    # los que ninguna vista ve: color de la superficie vista más cercana en 3D (de su misma clase:
    # espada con espada, cuerpo con cuerpo), no lo que haya delante en la foto
    from scipy.spatial import cKDTree
    for clase in (es_esp, ~es_esp):
        vistos = clase & ~sin; faltan = clase & sin
        if vistos.sum() and faltan.sum():
            kd = cKDTree(P3[vistos])
            dd, ii = kd.query(P3[faltan], k=6)
            ww = 1.0 / np.maximum(dd, 1e-4)
            res[faltan] = (res[vistos][ii] * ww[..., None]).sum(1) / ww.sum(1, keepdims=True)
    if os.environ.get('COLOR_VISTA'):  # cada texel del color de la vista que más pesa en él
        pal = np.array([[230, 60, 60], [60, 200, 60], [60, 90, 230], [230, 200, 40], [40, 220, 220],
                        [220, 60, 220], [250, 250, 250], [120, 120, 120]], float)
        res[:, :3] = pal[np.where(dom_v >= 0, dom_v, 7) % 8]
        print('colores:', {v['nombre']: pal[i % 8].astype(int).tolist() for i, v in enumerate(cfg['vistas'])},
              'sin vista: gris')
    if os.environ.get('DEPURAR'):      # texels sin vista visible en magenta
        res[sin, :3] = [255, 0, 255]

    # ---------- imágenes (con relleno fuera de las cartas) ----------
    if NC > 5:
        # normal final = normal de la malla + FUERZA * detalle, en el espacio tangente que usa three.js
        # sin tangentes (derecha = hacia donde crece u; arriba = hacia donde DECRECE v, convenio glTF)
        k = float(os.environ.get('FUERZA', 1.5))
        dG = np.stack([res[:, 5], res[:, 7], -res[:, 6]], 1)          # script -> GLB
        kk = np.full(len(dG), k)
        # NORMALES_SIN=x0,x1,y0,y1,z0,z1 (m del script, varias cajas separadas por ';'): sin detalle
        # dentro de la caja (fundido de 1,5 cm). Para la cara: en una cara pequeña de la hoja el
        # "detalle" incluye la curva de la mejilla, que la malla ya tiene, y sale con manchas oscuras.
        for caja in filter(None, os.environ.get('NORMALES_SIN', cfg.get('normales_sin', '')).split(';')):
            x0, x1, y0, y1, z0, z1 = map(float, caja.split(','))
            dent = np.ones(len(P3))
            for c, a0, a1 in ((0, x0, x1), (1, y0, y1), (2, z0, z1)):
                dent = np.minimum(dent, np.clip(np.minimum(P3[:, c] - a0, a1 - P3[:, c]) / 0.015, 0, 1))
            kk *= 1 - dent
        Nn = Ng + kk[:, None] * dG; Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
        Pa = pos_all[vmap[idx_n]]; Ua = uv_n[idx_n]                     # por triángulo nuevo
        e1 = Pa[:, 1] - Pa[:, 0]; e2 = Pa[:, 2] - Pa[:, 0]
        d1 = Ua[:, 1] - Ua[:, 0]; d2 = Ua[:, 2] - Ua[:, 0]
        r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; r = np.where(np.abs(r) < 1e-14, 1e-14, r)
        Tt = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / r[:, None]           # dP/du
        Bt = (e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / r[:, None]           # dP/dv
        T = Tt[tt]; B = -Bt[tt]
        T -= Ng * (T * Ng).sum(1, keepdims=True); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
        B -= Ng * (B * Ng).sum(1, keepdims=True); B /= np.maximum(np.linalg.norm(B, axis=1, keepdims=True), 1e-9)
        ts = np.stack([(Nn * T).sum(1), (Nn * B).sum(1), (Nn * Ng).sum(1)], 1)
        ts[:, 2] = np.maximum(ts[:, 2], 0.05); ts /= np.linalg.norm(ts, axis=1, keepdims=True)
        res[:, 5:8] = (ts * 0.5 + 0.5) * 255
        print('mapa de normales: fuerza', k, 'inclinación media', round(float(np.degrees(np.arccos(np.clip(ts[:, 2], -1, 1))).mean()), 1), 'grados')
    img = np.zeros((atlas.height, atlas.width, NC), np.float32)
    lleno = np.zeros((atlas.height, atlas.width), bool)
    img[ys, xs] = res; lleno[ys, xs] = True
    _, (jy, jx) = ndi.distance_transform_edt(~lleno, return_indices=True)
    img = img[jy, jx]
    rgb = np.clip(img[..., :3], 0, 255).astype(np.uint8)
    rugo = np.clip(cfg.get('rug_min', 90) + cfg.get('rug_k', 0.65) * img[..., 3], 0, 255).astype(np.uint8)
    meta = np.clip(img[..., 4], 0, 255).astype(np.uint8)
    mr = np.stack([np.full_like(rugo, 255), rugo, meta], -1)

    def jpg(a):
        im = Image.fromarray(a)
        if im.size != (TAM, TAM):      # las UV van de 0 a 1: se puede escalar la imagen
            im = im.resize((TAM, TAM), Image.LANCZOS)
        b = BytesIO(); im.save(b, 'JPEG', quality=cfg.get('calidad', 85)); return b.getvalue()
    jpg_col, jpg_mr = jpg(rgb), jpg(mr)
    jpg_nor = None
    if NC > 5:
        nor_img = np.clip(img[..., 5:8], 0, 255).astype(np.uint8)
        # fuera de las cartas: normal plana (si no, el relleno lleva el borde al otro lado de la costura)
        nor_img[~lleno] = [128, 128, 255]
        im_n = Image.fromarray(nor_img)
        if im_n.size != (TAM, TAM): im_n = im_n.resize((TAM, TAM), Image.LANCZOS)
        b_ = BytesIO(); im_n.save(b_, 'JPEG', quality=92); jpg_nor = b_.getvalue()
        im_n.save(sal.replace('.glb', '_normales.jpg'), quality=90)
    if not os.environ.get('MANTENER_UV'):
        Image.fromarray(rgb).save(sal.replace('.glb', '_textura.jpg'), quality=90)

    # ---------- reescribir el GLB ----------
    usados = set()
    for _, _, p in prims:
        for k, val in p.attributes.__dict__.items():
            if val is not None:
                usados.add(val)
        usados.add(p.indices)
    bv_prim = {g.accessors[i].bufferView for i in usados}
    bv_img = {im.bufferView for im in g.images if im.bufferView is not None}
    nuevo = bytearray(); bvs = []; accs = []; mapa_acc = {}

    def alinear():
        while len(nuevo) % 4:
            nuevo.append(0)

    def poner_bv(datos_b, target=None):
        alinear()
        bvs.append(pygltflib.BufferView(buffer=0, byteOffset=len(nuevo), byteLength=len(datos_b), target=target))
        nuevo.extend(datos_b)
        return len(bvs) - 1
    mapa_bv = {}
    for i, a in enumerate(g.accessors):
        if i in usados:
            continue
        if a.bufferView not in mapa_bv:
            bv = g.bufferViews[a.bufferView]
            alinear()
            nb = pygltflib.BufferView(buffer=0, byteOffset=len(nuevo), byteLength=bv.byteLength,
                                      byteStride=bv.byteStride, target=bv.target)
            o = bv.byteOffset or 0
            nuevo.extend(blob[o:o + bv.byteLength]); bvs.append(nb); mapa_bv[a.bufferView] = len(bvs) - 1
        na = pygltflib.Accessor(**{k: getattr(a, k) for k in ['byteOffset', 'componentType', 'normalized', 'count', 'type', 'max', 'min']})
        na.bufferView = mapa_bv[a.bufferView]
        accs.append(na); mapa_acc[i] = len(accs) - 1

    def poner_acc(arr, ctype, tipo, target, minmax=False):
        dt = TIPOS[ctype]
        arr = np.ascontiguousarray(arr.astype(dt))
        b = poner_bv(arr.tobytes(), target)
        a = pygltflib.Accessor(bufferView=b, byteOffset=0, componentType=ctype, count=len(arr), type=tipo)
        if minmax:
            a.min = arr.min(0).tolist(); a.max = arr.max(0).tolist()
        accs.append(a); return len(accs) - 1

    base_v = np.cumsum([0] + [len(d['pos']) for d in datos])
    for k, (mi, pi, p) in enumerate(prims):
        f0, f1 = rango[k]
        tri = idx_n[f0:f1]
        uniq, inv = np.unique(tri.ravel(), return_inverse=True)
        orig = vmap[uniq] - base_v[k]
        d = datos[k]
        at = pygltflib.Attributes()
        at.POSITION = poner_acc(d['pos'][orig], 5126, 'VEC3', 34962, True)
        at.NORMAL = poner_acc(d['nor'][orig], 5126, 'VEC3', 34962)
        at.TEXCOORD_0 = poner_acc(uv_n[uniq], 5126, 'VEC2', 34962)
        if 'jo' in d:
            at.JOINTS_0 = poner_acc(d['jo'][orig], d['jo_tipo'], 'VEC4', 34962)
            at.WEIGHTS_0 = poner_acc(d['we'][orig], 5126, 'VEC4', 34962)
        ind = inv.reshape(-1, 3)
        ct = 5125 if len(uniq) > 65535 else 5123
        p.indices = poner_acc(ind.reshape(-1, 1), ct, 'SCALAR', 34963)
        p.attributes = at
    for sk in g.skins:
        if sk.inverseBindMatrices is not None:
            sk.inverseBindMatrices = mapa_acc[sk.inverseBindMatrices]
    for an in g.animations:
        for sm in an.samplers:
            sm.input = mapa_acc[sm.input]; sm.output = mapa_acc[sm.output]
    # imágenes: la de color y la de rugosidad/metálico de los materiales
    mat0 = g.materials[0].pbrMetallicRoughness
    i_col = g.textures[mat0.baseColorTexture.index].source
    i_mr = g.textures[mat0.metallicRoughnessTexture.index].source if mat0.metallicRoughnessTexture else None
    for ii, im in enumerate(g.images):
        datos_b = None if os.environ.get('MANTENER_UV') else (jpg_col if ii == i_col else (jpg_mr if ii == i_mr else None))
        if datos_b is None:
            o = g.bufferViews[im.bufferView]; ob = o.byteOffset or 0
            datos_b = blob[ob:ob + o.byteLength]
        im.bufferView = poner_bv(datos_b); im.mimeType = 'image/jpeg'
    for m in g.materials:
        m.pbrMetallicRoughness.baseColorTexture.texCoord = 0
    if jpg_nor is not None:
        g.images.append(pygltflib.Image(bufferView=poner_bv(jpg_nor), mimeType='image/jpeg'))
        g.textures.append(pygltflib.Texture(source=len(g.images) - 1,
                                            sampler=g.textures[mat0.baseColorTexture.index].sampler))
        for m in g.materials:
            m.normalTexture = pygltflib.NormalMaterialTexture(index=len(g.textures) - 1, texCoord=0, scale=1.0)
    g.accessors = accs; g.bufferViews = bvs
    alinear()
    g.buffers = [pygltflib.Buffer(byteLength=len(nuevo))]
    g.set_binary_blob(bytes(nuevo))
    g.save_binary(sal)
    print('guardado', sal, round(len(nuevo) / 1e6, 2), 'MB')


if __name__ == '__main__':
    main()
