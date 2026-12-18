"""Quita los escalones de un mapa de profundidad de 8 bits (cada nivel de gris es una meseta).
Dentro de cada meseta, el valor pasa de v-0,5 (junto al nivel de abajo) a v+0,5 (junto al de arriba)
según la distancia a cada uno. Uso: from desescalonar import desescalonar; d = desescalonar(gris, mascara)"""
import numpy as np
from scipy import ndimage as ndi


def desescalonar(q, m, tope=40):
    q = np.where(m, np.round(q), -1).astype(np.int32)
    out = q.astype(np.float32)
    for v in np.unique(q[m]):
        eq = q == v
        sl = ndi.find_objects(eq.astype(np.int8))[0]
        y0 = max(sl[0].start - tope, 0); y1 = min(sl[0].stop + tope, q.shape[0])
        x0 = max(sl[1].start - tope, 0); x1 = min(sl[1].stop + tope, q.shape[1])
        Q = q[y0:y1, x0:x1]; E = Q == v
        hi = Q > v; lo = Q < v
        dh = ndi.distance_transform_edt(~hi) if hi.any() else np.full(Q.shape, tope, float)
        dl = ndi.distance_transform_edt(~lo) if lo.any() else np.full(Q.shape, tope, float)
        dh = np.minimum(dh, tope); dl = np.minimum(dl, tope)
        val = v - 0.5 + dl / np.maximum(dl + dh, 1e-6)
        o = out[y0:y1, x0:x1]; o[E] = val[E]
    return out
