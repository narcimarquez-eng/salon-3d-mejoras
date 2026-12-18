"""Hace que las piezas de armadura rodeen del todo su parte del cuerpo: la malla del cuerpo no asoma.
Uso: python3 encerrar_cuerpo.py entrada.glb salida.glb [margen_m=0.015]

1. ENSANCHA cada pieza donde el cuerpo es más gordo que ella (a medida, como una armadura hecha
   para ese cuerpo): en cada franja alrededor del eje, la pieza se abre hasta quedar MARGEN por fuera
   del cuerpo (como mucho ENSANCHE_MAX veces, 1,25 por defecto; solo mira los puntos con
   PESO_ENS, 0,6, de los huesos de la pieza, para que no crezca hacia la ingle o la cadera), con el cambio suavizado.
2. Lo poco que aún asome se mete bajo la pieza acercándolo al eje (abajo).
3. Los triángulos del cuerpo que quedan bajo una pieza (o la atraviesan) se quitan, dejando BORDE (2)
   franjas bajo el borde para que al moverse no se vea el hueco. SIN_QUITAR=1 no lo hace.
4. La cara de dentro de las piezas y sus bordes pegados al cuerpo quedan en sombra (COLOR_0): al meter
   el cuerpo se verían, con la textura clara y estirada. SIN_SOMBRA=1 no lo hace.

Para humanos MakeHuman vestidos con peto/vestir_humano.cjs (cuerpo "Body" con piel y rig "salon").
Por cada pieza (peto, hombreras, guanteletes, musleras y espinilleras):
- toma un eje: el hueso del que cuelga (brazo, antebrazo, muslo) o la vertical del peto;
- mide, alrededor del eje, en franjas de 1 cm de alto y 4 grados, hasta dónde llega por fuera la pieza;
  los huecos pequeños (hasta 2 franjas) se cierran como si hubiera pieza;
- los puntos del cuerpo que van con esos huesos y caen en una franja con pieza se acercan al eje
  hasta quedar MARGEN por dentro de la cara de fuera de la pieza (nunca se alejan, y como mucho
  hasta SUELO, 0,7, de su distancia al eje; solo los que van con PESO_ENC, 0,6, de esos huesos);
- el encogido se reparte un poco a los vecinos para que no queden escalones.
Así el cuerpo queda siempre bajo la pieza, también donde era más gordo que ella.
VER=1 imprime cuántos puntos se mueven en cada pieza."""
import sys, os, struct, numpy as np, pygltflib
from scipy.ndimage import minimum_filter, binary_closing, binary_erosion

ent, sal = sys.argv[1:3]
MARGEN = float(sys.argv[3]) if len(sys.argv) > 3 else 0.015
DH, DT = 0.01, np.radians(4)
ENS_MAX = float(os.environ.get('ENSANCHE_MAX', '1.25'))
PESO_ENS = float(os.environ.get('PESO_ENS', '0.6'))
SUELO = float(os.environ.get('SUELO', '0.7'))
PESO_ENC = float(os.environ.get('PESO_ENC', '0.6'))
from scipy.ndimage import maximum_filter, gaussian_filter
g = pygltflib.GLTF2().load(ent); blob = bytearray(g.binary_blob())


def q2m(q):
    x, y, z, w = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)],
                     [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])


par = {c: i for i, n in enumerate(g.nodes) for c in (n.children or [])}


def loc(i):
    n = g.nodes[i]
    if n.matrix: return np.array(n.matrix).reshape(4, 4).T
    M = np.eye(4); M[:3, :3] = q2m(n.rotation or [0, 0, 0, 1]) * np.array(n.scale or [1, 1, 1]); M[:3, 3] = n.translation or [0, 0, 0]
    return M


def W(i): return W(par[i]) @ loc(i) if i in par else loc(i)


def acc(a, n=3, tipo='f'):
    A = g.accessors[a]; bv = g.bufferViews[A.bufferView]; o = (bv.byteOffset or 0) + (A.byteOffset or 0)
    fmt = {5126: 'f', 5125: 'I', 5123: 'H', 5121: 'B'}[A.componentType]; sz = struct.calcsize(fmt)
    st = bv.byteStride or sz * n
    datos = np.array([struct.unpack_from('<' + fmt * n, blob, o + k * st) for k in range(A.count)])
    if A.normalized and fmt in 'HB': datos = datos / (65535. if fmt == 'H' else 255.)
    return datos, o, st


nodo = {n.name: i for i, n in enumerate(g.nodes)}
huesoW = lambda nm: W(nodo[nm])[:3, 3]
cuerpo_i = nodo['Body']; cm = g.meshes[g.nodes[cuerpo_i].mesh]; prim = cm.primitives[0]
P, po, pst = acc(prim.attributes.POSITION)
Mc = W(cuerpo_i); P = (Mc @ np.c_[P, np.ones(len(P))].T).T[:, :3]
J = acc(prim.attributes.JOINTS_0, 4)[0].astype(int); Wt = acc(prim.attributes.WEIGHTS_0, 4)[0]
juntas = [g.nodes[j].name for j in g.skins[g.nodes[cuerpo_i].skin].joints]


def peso(nombres):
    ids = [juntas.index(n) for n in nombres if n in juntas]
    return sum(np.where(J[:, k:k+1] == np.array(ids)[None, :], Wt[:, k:k+1], 0).sum(1) for k in range(4))


# triángulos del cuerpo (todas sus partes) y vecinos soldando puntos repetidos por las costuras de UV
tri = np.concatenate([acc(p.indices, 1)[0][:, 0].astype(int) for p in cm.primitives]).reshape(-1, 3)
_, sold = np.unique(np.round(P, 5), axis=0, return_inverse=True); sold = sold.ravel()
ts = sold[tri]; aristas = np.concatenate([ts[:, [0, 1]], ts[:, [1, 2]], ts[:, [2, 0]]])
ns = sold.max() + 1


def muestras(nombre):
    """Puntos de la superficie de una pieza en coordenadas del mundo: vértices, centros y mitades de arista."""
    i = nodo[nombre]; m = g.meshes[g.nodes[i].mesh]; pts = []
    for p in m.primitives:
        V = acc(p.attributes.POSITION)[0]; V = (W(i) @ np.c_[V, np.ones(len(V))].T).T[:, :3]
        T = acc(p.indices, 1)[0][:, 0].astype(int).reshape(-1, 3); a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        pts += [V, (a + b + c) / 3, (a + b) / 2, (b + c) / 2, (c + a) / 2]
    return np.concatenate(pts)


def cilindro(X, o, u, e1):
    e2 = np.cross(u, e1); d = X - o; h = d @ u; r = d - np.outer(h, u)
    return h, np.arctan2(r @ e2, r @ e1) % (2 * np.pi), np.linalg.norm(r, axis=1)


def ejes(nombre, h0, h1):
    S = muestras(nombre)
    if h0:
        o = huesoW(h0); u = huesoW(h1) - o; u /= np.linalg.norm(u)
    else:  # peto: vertical por el centro de su caja
        o = (S.min(0) + S.max(0)) / 2; u = np.array([0., 1., 0.])
    e1 = np.array([0., 0., 1.]) - u[2] * u; e1 /= np.linalg.norm(e1)
    return S, o, u, e1


def ensanchar(nombre, h0, h1, huesos):
    """Abre la pieza alrededor de su eje donde el cuerpo sobresale."""
    S, o, u, e1 = ejes(nombre, h0, h1)
    hs, ts_, rs = cilindro(S, o, u, e1)
    hmin = hs.min(); nh = int((hs.max() - hmin) / DH) + 1; nt = int(round(2 * np.pi / DT))
    ih = ((hs - hmin) / DH).astype(int); it = (ts_ / DT).astype(int) % nt
    rp = np.full((nh, nt), -np.inf); np.maximum.at(rp, (ih, it), rs)
    sel = peso(huesos) >= PESO_ENS
    hb, tb, rb = cilindro(P[sel], o, u, e1)
    ib = np.floor((hb - hmin) / DH).astype(int); itb = (tb / DT).astype(int) % nt; ok = (ib >= 0) & (ib < nh)
    rc = np.full((nh, nt), -np.inf); np.maximum.at(rc, (ib[ok], itb[ok]), rb[ok])
    rc = maximum_filter(rc, size=3, mode=['nearest', 'wrap'])
    hay = np.isfinite(rp)
    k = np.where(hay & np.isfinite(rc), (rc + MARGEN * 1.5) / np.maximum(rp, 1e-6), 1.0)
    k = np.clip(k, 1.0, ENS_MAX)
    k = np.maximum(k, gaussian_filter(maximum_filter(k, size=5, mode=['nearest', 'wrap']), 1.5, mode=['nearest', 'wrap']))
    i = nodo[nombre]; m = g.meshes[g.nodes[i].mesh]; Mi = W(i); hechos = set()
    for p in m.primitives:
        if p.attributes.POSITION in hechos: continue
        hechos.add(p.attributes.POSITION)
        V, vo, vst = acc(p.attributes.POSITION); Vw = (Mi @ np.c_[V, np.ones(len(V))].T).T[:, :3]
        hv, tv, rv = cilindro(Vw, o, u, e1)
        iv = np.clip(((hv - hmin) / DH).astype(int), 0, nh - 1); itv = (tv / DT).astype(int) % nt
        f = k[iv, itv]
        d = Vw - o; hh = d @ u; nuevo = o + np.outer(hh, u) + (d - np.outer(hh, u)) * f[:, None]
        Vl = (np.linalg.inv(Mi) @ np.c_[nuevo, np.ones(len(V))].T).T[:, :3].astype(np.float32)
        for q in range(len(Vl)): struct.pack_into('<3f', blob, vo + q * vst, *Vl[q])
        A = g.accessors[p.attributes.POSITION]; A.min = Vl.min(0).tolist(); A.max = Vl.max(0).tolist()
        if os.environ.get('VER'):
            print(f'{nombre}: ensanchada hasta {100 * (f.max() - 1):.0f} %, {int((f > 1.001).sum())} puntos movidos')


escala = np.ones(len(P))  # factor de encogido hacia el eje de cada pieza (el menor gana)
destino = P.copy()
piezas = []
for lado, otro in [('Left', 'Right'), ('Right', 'Left')]:
    pierna_otra = [otro + h for h in ('UpLeg', 'Leg', 'Foot')]
    tronco = ['Spine', 'Chest', 'Neck', 'Head']
    # (pieza, hueso de arriba, hueso de abajo, huesos de la pieza, huesos que NO se tocan, franjas por encima)
    piezas += [(lado + 'UpLeg_Muslera_leon', lado + 'UpLeg', lado + 'Leg', [lado + 'UpLeg'], pierna_otra + tronco, 10),
               (lado + 'Arm_Hombrera_leon', lado + 'Arm', lado + 'ForeArm', [lado + 'Arm', lado + 'Shoulder'],
                tronco + ['Hips', otro + 'Shoulder', otro + 'Arm'], 0),
               (lado + 'Hand_Guantelete_leon', lado + 'ForeArm', lado + 'Hand', [lado + 'ForeArm', lado + 'Hand'],
                tronco + ['Hips', lado + 'Arm', lado + 'Shoulder'], 0),
               (lado + 'Leg_Espinillera_leon', lado + 'Leg', lado + 'Foot', [lado + 'Leg'], pierna_otra + ['Hips'], 2)]
piezas.append(('Peto_leon', None, None, ['Hips', 'Spine', 'Chest', 'RightShoulder', 'LeftShoulder'],
               ['Neck', 'Head'] + [l + h for l in ('Left', 'Right') for h in ('Arm', 'ForeArm', 'Hand', 'UpLeg', 'Leg', 'Foot')], 0))
movidos = np.zeros(len(P), bool)
cubierto = np.zeros(len(P), bool)   # puntos del cuerpo tapados por alguna pieza (sus triángulos se quitan)
BORDE = int(os.environ.get('BORDE', 1))   # franjas de cuerpo que se dejan bajo el borde de cada pieza
ASOMA = float(os.environ.get('ASOMA', 0.08))  # hasta cuánto por fuera de la pieza se mete el cuerpo
if not os.environ.get('SIN_ENSANCHAR'):
    for nombre, h0, h1, huesos, _, _ in piezas:
        if nombre in nodo: ensanchar(nombre, h0, h1, huesos)
for nombre, h0, h1, huesos, fuera, arriba in piezas:
    if nombre not in nodo: continue
    S, o, u, e1 = ejes(nombre, h0, h1)
    hs, ts_, rs = cilindro(S, o, u, e1)
    hmin = hs.min(); nh = int((hs.max() - hmin) / DH) + 1; nt = int(round(2 * np.pi / DT))
    ih = ((hs - hmin) / DH).astype(int); it = (ts_ / DT).astype(int) % nt
    rmax = np.full((nh, nt), -np.inf); np.maximum.at(rmax, (ih, it), rs)
    hay = np.isfinite(rmax)
    pad = 2; hp = np.pad(hay, ((pad, pad), (0, 0)), constant_values=False)
    hp = np.concatenate([hp[:, -pad:], hp, hp[:, :pad]], 1)
    cerr = binary_closing(hp, np.ones((2 * pad + 1, 2 * pad + 1)))[pad:-pad, pad:-pad]
    rr = np.where(hay, rmax, np.inf)
    rr = minimum_filter(rr, size=3, mode=['nearest', 'wrap'])
    rr = np.where(cerr, rr, np.inf)
    # por encima del borde de arriba de cada franja (también donde la pieza empieza más abajo, como la
    # muslera por detrás), lo que cuelga sobre él (nalga, ingle) no puede salir más que el borde: se deja
    # crecer poco a poco hacia arriba, en cono, para que no quede un escalón
    if arriba:
        rr = np.vstack([np.full((arriba, nt), np.inf), rr]); cerr = np.vstack([np.zeros((arriba, nt), bool), cerr])
        hmin -= arriba * DH; nh += arriba
        for t in range(nt):
            fin = np.flatnonzero(np.isfinite(rr[:, t]))
            if not len(fin): continue
            k = fin[0]
            for j in range(1, arriba + 1):
                if k - j >= 0 and not np.isfinite(rr[k - j, t]): rr[k - j, t] = rr[k, t] + MARGEN + 0.6 * j * DH
    # puntos del cuerpo de esta zona: cualquiera salvo los que van con otras partes (la otra pierna, el tronco...)
    sel = peso(fuera) < 0.5
    hb, tb, rb = cilindro(P, o, u, e1)
    ib = np.floor((hb - hmin) / DH).astype(int); itb = (tb / DT).astype(int) % nt
    dentro = sel & (ib >= 0) & (ib < nh)
    lim = np.full(len(P), np.inf); lim[dentro] = rr[ib[dentro], itb[dentro]] - MARGEN
    lim[rb > lim + ASOMA + MARGEN] = np.inf   # lo que queda muy lejos es otra parte del cuerpo
    f = np.where(rb > lim, np.clip(lim / np.maximum(rb, 1e-6), 0.35, 1.0), 1.0)
    # repartir el encogido a los vecinos (solo hace encoger más, nunca menos)
    fs = np.ones(ns); np.minimum.at(fs, sold, f)
    for _ in range(4):
        suma = np.zeros(ns); cnt = np.zeros(ns)
        np.add.at(suma, aristas[:, 0], fs[aristas[:, 1]]); np.add.at(cnt, aristas[:, 0], 1)
        np.add.at(suma, aristas[:, 1], fs[aristas[:, 0]]); np.add.at(cnt, aristas[:, 1], 1)
        media = np.where(cnt > 0, suma / np.maximum(cnt, 1), fs)
        fs = np.minimum(fs, 0.5 * fs + 0.5 * media)
    fv = np.where(sel, fs[sold], 1.0)
    mover = fv < escala
    d = P - o; hh = d @ u; radial = d - np.outer(hh, u)
    nuevo = o + np.outer(hh, u) + radial * fv[:, None]
    destino[mover] = nuevo[mover]; escala[mover] = fv[mover]; movidos |= mover
    # lo que queda bajo la pieza no se dibuja: así la cota no puede pisar la armadura. Se dejan BORDE
    # franjas de cuerpo bajo el borde, para que al moverse no se vea el hueco
    if BORDE >= 0 and not os.environ.get('SIN_QUITAR'):
        cp = np.concatenate([cerr[:, -BORDE - 1:], cerr, cerr[:, :BORDE + 1]], 1) if BORDE else cerr
        cov = binary_erosion(np.pad(cp, ((1, 1), (0, 0)), constant_values=False), np.ones((2 * BORDE + 1, 2 * BORDE + 1)))[1:-1] if BORDE else cp
        if BORDE: cov = cov[:, BORDE + 1:-BORDE - 1]
        rd = cilindro(destino, o, u, e1)[2]
        okq = sel & (ib >= 0) & (ib < nh)
        tap = np.zeros(len(P), bool)
        tap[okq] = cov[ib[okq], itb[okq]] & (rd[okq] <= rr[ib[okq], itb[okq]])
        cubierto |= tap
        if os.environ.get('VER'): print(f'{nombre}: {int(tap.sum())} puntos tapados')
    if os.environ.get('VER'):
        print(f'{nombre}: {int((f < 1).sum())} puntos asomaban, {int(mover.sum())} movidos, '
              f'encogido máximo {100 * (1 - fv.min()):.0f} %')


def oscurecer(nombre, h0, h1, huesos):
    """Pone en sombra (COLOR_0) la cara de dentro de la pieza y sus bordes pegados al cuerpo: al meter el
    cuerpo dentro se ven, y su textura sale clara y estirada."""
    S, o, u, e1 = ejes(nombre, h0, h1)
    hs = cilindro(S, o, u, e1)[0]; hmin = hs.min(); nh = int((hs.max() - hmin) / DH) + 1; nt = int(round(2 * np.pi / DT))
    sel = peso(huesos) >= 0.3
    hb, tb, rb = cilindro(destino[sel], o, u, e1)
    ib = np.floor((hb - hmin) / DH).astype(int); itb = (tb / DT).astype(int) % nt; ok = (ib >= 0) & (ib < nh)
    rc = np.full((nh, nt), -np.inf); np.maximum.at(rc, (ib[ok], itb[ok]), rb[ok])
    rc = maximum_filter(rc, size=3, mode=['nearest', 'wrap'])
    i = nodo[nombre]; Mi = W(i); R = np.linalg.inv(Mi[:3, :3]).T
    for p in g.meshes[g.nodes[i].mesh].primitives:
        V = acc(p.attributes.POSITION)[0]; N = acc(p.attributes.NORMAL)[0]
        Vw = (Mi @ np.c_[V, np.ones(len(V))].T).T[:, :3]; Nw = N @ R.T; Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-9)
        d = Vw - o; hh = d @ u; rad = d - np.outer(hh, u); rho = np.linalg.norm(rad, axis=1); rad /= np.maximum(rho, 1e-9)[:, None]
        dr = (Nw * rad).sum(1); du = Nw @ u
        iv = np.clip(((hh - hmin) / DH).astype(int), 0, nh - 1); itv = ((np.arctan2(d @ np.cross(u, e1), d @ e1) % (2 * np.pi)) / DT).astype(int) % nt
        cerca = np.clip(1 - (rho - rc[iv, itv] - 0.03) / 0.04, 0, 1)  # a menos de 3-7 cm del cuerpo
        t = np.maximum(np.clip((-dr - 0.2) / 0.4, 0, 1), np.clip((np.abs(du) - 0.5) / 0.3, 0, 1) * cerca)
        c = (np.clip(1 - 0.85 * t, 0, 1) * 255).astype(np.uint8)
        col = np.stack([c, c, c, np.full_like(c, 255)], 1).tobytes()
        while len(blob) % 4: blob.append(0)
        g.bufferViews.append(pygltflib.BufferView(buffer=0, byteOffset=len(blob), byteLength=len(col), target=34962))
        blob.extend(col)
        g.accessors.append(pygltflib.Accessor(bufferView=len(g.bufferViews) - 1, componentType=5121, normalized=True,
                                              count=len(V), type='VEC4'))
        p.attributes.COLOR_0 = len(g.accessors) - 1
        if os.environ.get('VER'): print(f'{nombre}: {int((t > 0.5).sum())} puntos en sombra')


if not os.environ.get('SIN_SOMBRA'):
    for nombre, h0, h1, huesos, _, _ in piezas:
        if nombre in nodo: oscurecer(nombre, h0, h1, huesos)

# quitar los triángulos del cuerpo con los tres puntos tapados (en cada parte del cuerpo: piel y cota)
quitados = 0
for p in cm.primitives:
    A = g.accessors[p.indices]; bv = g.bufferViews[A.bufferView]; o0 = (bv.byteOffset or 0) + (A.byteOffset or 0)
    fmt = {5125: 'I', 5123: 'H'}[A.componentType]; sz = struct.calcsize(fmt)
    T = np.frombuffer(bytes(blob[o0:o0 + A.count * sz]), dtype='<u4' if fmt == 'I' else '<u2').reshape(-1, 3)
    queda = ~cubierto[T].all(1); quitados += int((~queda).sum())
    nuevoT = T[queda].astype('<u4' if fmt == 'I' else '<u2').tobytes()
    blob[o0:o0 + len(nuevoT)] = nuevoT; A.count = int(queda.sum()) * 3
print(f'{quitados} triángulos del cuerpo quitados bajo las piezas')

# guardar las posiciones nuevas (de vuelta al espacio de la malla) y la caja del accesor
Pl = (np.linalg.inv(Mc) @ np.c_[destino, np.ones(len(P))].T).T[:, :3].astype(np.float32)
for k in range(len(Pl)): struct.pack_into('<3f', blob, po + k * pst, *Pl[k])
A = g.accessors[prim.attributes.POSITION]; A.min = Pl.min(0).tolist(); A.max = Pl.max(0).tolist()
g.buffers[0].byteLength = len(blob); g.set_binary_blob(bytes(blob)); g.save(sal)
print(f'{int(movidos.sum())} puntos del cuerpo metidos bajo las piezas -> {sal}')
