"""Corteza desenrollada del tronco: una sola imagen alrededor, sin franjas a 45 grados.

1. Cada columna de la imagen es un ángulo alrededor del tronco (el mismo ángulo t de los anillos
   de generar.py) y cada fila una altura de la hoja. Cada foto aporta el color de su lado: el
   punto del anillo (rx cos t, ry sin t) se busca en la foto con su propio borde y centro de
   esa fila, así el borde aplastado de la foto se estira a su anchura real.
2. Tono igualado: media y contraste de cada foto (en el centro del tronco) llevados a la media
   de las cuatro.
3. Costura por las grietas: entre dos fotos vecinas, en cada fila se elige el ángulo (entre 25 y
   65 grados de la primera) que menos se nota: donde las dos fotos se parecen y la corteza es
   oscura (una grieta). La línea es continua de arriba abajo (programación dinámica) y se
   funde solo en 3 píxeles.
Escribe public/tronco/corteza.jpg (ANCHO x filas de la hoja).
"""
import math
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ANCHO = 512


def muestrear(I, filas, cols):
    """Bilineal en la hoja."""
    r0 = np.floor(filas).astype(int); c0 = np.floor(cols).astype(int)
    fr = (filas - r0)[..., None]; fc = (cols - c0)[..., None]
    r0 = np.clip(r0, 0, I.shape[0] - 2); c0 = np.clip(c0, 0, I.shape[1] - 2)
    return (I[r0, c0] * (1 - fr) * (1 - fc) + I[r0 + 1, c0] * fr * (1 - fc) +
            I[r0, c0 + 1] * (1 - fr) * fc + I[r0 + 1, c0 + 1] * fr * fc)


def hacer(I, R0, R1, bordes, ruta):
    """bordes: {'A': (Lm, Rm), ...} medianas de los bordes de cada vista (columnas de la hoja)."""
    H = R1 - R0
    t = (np.arange(ANCHO) + 0.5) / ANCHO * 2 * math.pi
    filas = np.arange(R0, R1)[:, None] + 0.0 * t[None, :]
    LA, RA = bordes['A']; LB, RB = bordes['B']; LC, RC = bordes['C']; LD, RD = bordes['D']
    fr = np.arange(R0, R1)
    def cen(L, R): return ((L + R) / 2)[fr][:, None]
    def rad(L, R): return ((R - L) / 2)[fr][:, None]
    c, s = np.cos(t)[None, :], np.sin(t)[None, :]
    # A: cámara en -Y, derecha de la foto = +X (ve t = 270)
    # B: cámara en +X, derecha = +Y (t = 0); C: cámara en -X, derecha = -Y (t = 180)
    # D: cámara en +Y, derecha = -X (t = 90)
    vistas = {
        'A': (3 * math.pi / 2, cen(LA, RA) + rad(LA, RA) * c),
        'B': (0.0, cen(LB, RB) + rad(LB, RB) * s),
        'C': (math.pi, cen(LC, RC) - rad(LC, RC) * s),
        'D': (math.pi / 2, cen(LD, RD) - rad(LD, RD) * c),
    }
    img = {k: muestrear(I, filas, cols) for k, (_, cols) in vistas.items()}
    # tono: el centro de cada foto (a menos de 30 grados de su cámara)
    medias = {}; desv = {}
    for k, (tc, _) in vistas.items():
        d = np.abs((t - tc + math.pi) % (2 * math.pi) - math.pi) < math.radians(30)
        px = img[k][:, d].reshape(-1, 3)
        medias[k] = px.mean(0); desv[k] = px.std(0)
    m0 = np.mean(list(medias.values()), 0); s0 = np.mean(list(desv.values()), 0)
    for k in img:
        img[k] = (img[k] - medias[k]) / desv[k] * s0 + m0
    # costuras entre vecinas, en el orden del ángulo: B(0) D(90) C(180) A(270)
    orden = [('B', 0.0), ('D', math.pi / 2), ('C', math.pi), ('A', 3 * math.pi / 2)]
    col_de = lambda ang: ang / (2 * math.pi) * ANCHO
    costuras = []
    for i in range(4):
        ka, ta = orden[i]; kb, _ = orden[(i + 1) % 4]
        c0 = int(round(col_de(ta + math.radians(25)))); c1 = int(round(col_de(ta + math.radians(65))))
        cols = np.arange(c0, c1) % ANCHO
        a = img[ka][:, cols]; b = img[kb][:, cols]
        dif = np.abs(a - b).sum(2)
        lum = ((a + b) / 2).mean(2)
        coste = dif + 0.4 * lum
        coste = nd.uniform_filter(coste, size=(5, 3))
        # programación dinámica: de arriba abajo, la línea se mueve como mucho 1 columna por fila
        acum = coste.copy(); paso = np.zeros(coste.shape, int)
        for r in range(1, H):
            prev = acum[r - 1]
            opc = np.stack([np.r_[np.inf, prev[:-1]], prev, np.r_[prev[1:], np.inf]])
            j = opc.argmin(0); acum[r] += opc[j, np.arange(len(prev))]; paso[r] = j - 1
        linea = np.zeros(H, int); linea[-1] = acum[-1].argmin()
        for r in range(H - 1, 0, -1):
            linea[r - 1] = linea[r] + paso[r, linea[r]]
        costuras.append((ka, kb, c0, linea + c0))
    # componer: cada columna toma la foto de su sector, fundido de 3 px en cada costura
    out = np.zeros((H, ANCHO, 3)); peso = np.zeros((H, ANCHO))
    colidx = np.arange(ANCHO)[None, :]
    for i in range(4):
        ka, ta = orden[i]
        izq = costuras[(i - 1) % 4][3][:, None]   # costura con la anterior
        der = costuras[i][3][:, None]              # costura con la siguiente
        # distancia (en columnas, con vuelta) desde la costura de la izquierda hacia la derecha
        ancho_sector = (der - izq) % ANCHO
        pos = (colidx - izq) % ANCHO
        w = np.clip((pos + 3) / 6.0, 0, 1) * np.clip((ancho_sector - pos + 3) / 6.0, 0, 1)
        w = np.where(pos <= ancho_sector + 3, w, 0) + np.where(pos >= ANCHO - 3, np.clip((pos - ANCHO + 3) / 6.0, 0, 1), 0)
        out += img[ka] * w[..., None]; peso += w
    out = out / np.maximum(peso, 1e-6)[..., None]
    import os
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(ruta, quality=92)
    return out, costuras
