"""Busca puntos del relieve que se salen de la silueta del perfil (picos, astillas, capas cruzadas).

Uso:
    python3 revisar_relieve.py datos.py profundidad.jpg P0 P1 CY [E=0.0035] [margen=0.02]

datos.py: el que escribe generar_relieve.py (listas REL_* con [fila, col0, n, n delante (mm),
n detrás (mm)]). P0, P1: columnas de la hoja del perfil derecho (mira a la derecha); CY: su
columna del eje del cuerpo. Para cada pieza imprime cuántos nodos quedan por delante o por
detrás de la silueta del perfil en su fila (más de `margen` metros) y los primeros casos.
Un buen relieve da 0 en todas las piezas del cuerpo (los accesorios planos no se miran).
"""
import sys

import numpy as np
from PIL import Image


def main():
    datos, prof = sys.argv[1], sys.argv[2]
    P0, P1, CY = int(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5])
    E = float(sys.argv[6]) if len(sys.argv) > 6 else 0.0035
    margen = float(sys.argv[7]) if len(sys.argv) > 7 else 0.02
    ns = {}
    exec(open(datos).read(), ns)
    dep = np.asarray(Image.open(prof).convert('L')).astype(float)
    if np.median(dep) > 128:
        dep = 255 - dep
    m = dep > 30
    total = 0
    for nombre in sorted(k for k in ns if k.startswith('REL_')):
        if any(x in nombre for x in ('ARCO', 'ESPADA', 'HACHA', 'VARA')):
            continue
        malos = []
        for f in ns[nombre]:
            r, c0, n = f[0], f[1], f[2]
            xs = np.where(m[r, P0:P1])[0]
            if len(xs) < 4:
                continue
            frente, detras = -(xs.max() + P0 - CY) * E, -(xs.min() + P0 - CY) * E
            for k in range(n):
                a, b = f[3 + k] / 1000, f[3 + n + k] / 1000
                if a < frente - margen or b > detras + margen or b < frente - margen or a > detras + margen:
                    malos.append((r, c0 + k, round(a, 3), round(b, 3), round(frente, 3), round(detras, 3)))
        total += len(malos)
        print(f'{nombre:14s} fuera del perfil: {len(malos)}', malos[:4] if malos else '')
    print('TOTAL', total)


if __name__ == '__main__':
    main()
