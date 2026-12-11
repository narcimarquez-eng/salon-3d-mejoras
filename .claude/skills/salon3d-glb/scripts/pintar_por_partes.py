"""Reparte una malla en partes según desde qué fotos se ve DE VERDAD cada triángulo.

La proyección de fotos (mat.color_map_views) no sabe qué está tapado: la foto de frente pinta
las patas delanteras y, atravesándolas, también las traseras (brazaletes, ojos o garras
repetidos). Aquí se hace un z-buffer de la malla en cada vista (en píxeles del atlas, con los
mismos números que las vistas del script) y cada triángulo solo puede usar las vistas en las
que se ve sin nada delante. Los triángulos con el mismo conjunto de vistas forman una parte
(una pieza con su material); los que no se ven desde ninguna foto (cara interna de las patas,
bajo la barriga) toman las vistas donde menos tapados están.

Uso desde Python:
    from pintar_por_partes import partes
    grupos = partes(verts_m, caras, vistas)   # vistas: {nombre: [eje, lado, u0, v0, u1, v1, h0, h1, w0, w1, peso]}
    # -> lista de (conjunto_de_nombres, índices_de_caras)
"""
import numpy as np

EJES = {'x': (1, 2, 0), 'y': (0, 2, 1), 'zr': (0, 1, 2), 'z': (1, 0, 2)}   # (h, w, profundidad)


def _proyectar(V, vista, signo):
    eje, lado, u0, v0, u1, v1, h0, h1, w0, w1 = vista[:10]
    ih, iw, idp = EJES[eje]
    u = u0 + (V[:, ih] - h0) / (h1 - h0) * (u1 - u0)
    v = v0 + (V[:, iw] - w0) / (w1 - w0) * (v1 - v0)
    return u, v, V[:, idp] * signo


def _zbuffer(u, v, d, F, W, H):
    zb = np.full((H, W), -np.inf)
    P = np.c_[u, v]
    for t in F:
        a, b, c = P[t[0]], P[t[1]], P[t[2]]
        x0 = int(max(0, np.floor(min(a[0], b[0], c[0])))); x1 = int(min(W - 1, np.ceil(max(a[0], b[0], c[0]))))
        y0 = int(max(0, np.floor(min(a[1], b[1], c[1])))); y1 = int(min(H - 1, np.ceil(max(a[1], b[1], c[1]))))
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den
        l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den
        l3 = 1 - l1 - l2
        dentro = (l1 >= -0.01) & (l2 >= -0.01) & (l3 >= -0.01)
        if not dentro.any():
            continue
        z = l1 * d[t[0]] + l2 * d[t[1]] + l3 * d[t[2]]
        bloque = zb[y0:y1 + 1, x0:x1 + 1]
        np.maximum(bloque, np.where(dentro, z, -np.inf), out=bloque)
    return zb


def visibilidad(V, F, vista, tol, W=4096, H=1024):
    """Fracción (0-1) de cada triángulo que se ve sin nada delante en esa vista."""
    lado = vista[1]
    signos = [1, -1] if lado == 0 else [lado]
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    idp = EJES[vista[0]][2]
    mejor = np.zeros(len(F))
    for s in signos:
        u, v, d = _proyectar(V, vista, s)
        zb = _zbuffer(u, v, d, F, W, H)
        cara = N[:, idp] * s > 0.08
        vis = np.zeros(len(F))
        for pesos in ([1 / 3, 1 / 3, 1 / 3], [0.6, 0.2, 0.2], [0.2, 0.6, 0.2], [0.2, 0.2, 0.6]):
            w = np.array(pesos)
            pu = (u[F] * w).sum(1); pv = (v[F] * w).sum(1); pd = (d[F] * w).sum(1)
            iu = np.clip(pu.astype(int), 0, W - 1); iv = np.clip(pv.astype(int), 0, H - 1)
            vis += (pd >= zb[iv, iu] - tol) * 0.25
        mejor = np.maximum(mejor, np.where(cara, vis, 0))
    return mejor


def _suavizar(M, F, vueltas):
    """Media de cada triángulo con sus vecinos (comparten arista): quita las motas sueltas."""
    if vueltas <= 0:
        return M
    import trimesh
    adj = trimesh.Trimesh(np.zeros((F.max() + 1, 3)), F, process=False).face_adjacency
    for _ in range(vueltas):
        S = M.copy(); n = np.ones(len(M))
        np.add.at(S, adj[:, 0], M[adj[:, 1]]); np.add.at(S, adj[:, 1], M[adj[:, 0]])
        np.add.at(n, adj[:, 0], 1); np.add.at(n, adj[:, 1], 1)
        M = S / n[:, None]
    return M


def partes(V, F, vistas, tol_m=0.012, minimo=0.5, escala_px=None, vueltas=6, frontal=0.2, relleno=None):
    """frontal: número o {vista: número}; por debajo de ese coseno la vista cuenta menos.
    relleno: vistas para lo que ninguna foto ve (si no, las menos tapadas)."""
    """V en metros, F caras (n, 3), vistas {nombre: vista}. Devuelve [(nombres, índices)]."""
    V = np.asarray(V, float); F = np.asarray(F, int)
    nombres = list(vistas)
    vis = {}
    for n in nombres:
        vt = vistas[n]
        # tolerancia en las unidades de profundidad (metros): unos px de la hoja
        vis[n] = visibilidad(V, F, vt, tol_m)
    M = np.stack([vis[n] for n in nombres], 1)        # (caras, vistas)
    # una vista que ve el triángulo muy de canto lo pinta estirado: cuenta menos
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    for j, n in enumerate(nombres):
        vt = vistas[n]; c = N[:, EJES[vt[0]][2]] * (vt[1] if vt[1] != 0 else 1)
        if vt[1] == 0:
            c = np.abs(c)
        fr = frontal.get(n, 0.2) if isinstance(frontal, dict) else frontal
        M[:, j] *= np.clip(c / fr, 0, 1)
    M = _suavizar(M, F, vueltas)
    ve = M >= minimo
    # sin ninguna vista limpia: las vistas donde mejor se ve (aunque esté algo tapado)
    nada = ~ve.any(1)
    if nada.any() and relleno:
        for j, n in enumerate(nombres):
            ve[nada, j] = n in relleno
    elif nada.any():
        mx = M[nada].max(1, keepdims=True)
        ve[nada] = (M[nada] >= np.maximum(mx * 0.7, 1e-6))
        sigue = ~ve.any(1)
        ve[sigue] = True
    claves = {}
    for i, fila in enumerate(ve):
        claves.setdefault(tuple(fila), []).append(i)
    out = [(set(n for n, k in zip(nombres, c) if k), np.array(ix)) for c, ix in claves.items()]
    out.sort(key=lambda g: -len(g[1]))
    return out
