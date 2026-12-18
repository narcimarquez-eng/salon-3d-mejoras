"""Parte la hoja de 5 mapas de la muslera (muslera/fotos) en dos piezas, para que quede como la imagen del
usuario: una muslera larga del muslo a la rodilla con el león justo encima de la rodilla y, debajo, la
parte que tapa la rodilla y el principio de la espinilla.
- rodilla/muslo/fotos: filas 76-605 (banda de runas, león con su ala y la gema), en el muslo.
- rodilla/espinilla/fotos: filas 605-924 (runas de abajo, placas en punta y malla), en la espinilla.
Solo se tocan las vistas de frente, lado y espalda (arriba y abajo se quedan). Cada trozo queda apoyado
en la fila 924, como en la original.
Uso: python3 rodilla/hojas_rodilla.py"""
import os, numpy as np
from PIL import Image
AQUI = os.path.dirname(os.path.abspath(__file__)); ORIG = os.path.join(AQUI, '..', 'muslera', 'fotos')
VISTAS = dict(frente=(105, 660), lado=(802, 1262), espalda=(2103, 2661))
CORTE = 605
for parte in ['muslo', 'espinilla']: os.makedirs(os.path.join(AQUI, parte, 'fotos'), exist_ok=True)
for nombre in sorted(os.listdir(ORIG)):
    im = Image.open(os.path.join(ORIG, nombre)); a = np.asarray(im)
    for parte, (r0, r1) in [('muslo', (60, CORTE)), ('espinilla', (CORTE, 925))]:
        b = a.copy()
        for vista, (c0, c1) in VISTAS.items():
            c1 += 1; dst = np.zeros_like(a[:, c0:c1]); pila = a[r0:r1, c0:c1]
            dst[925 - len(pila):925] = pila; b[:, c0:c1] = dst
        Image.fromarray(b, im.mode).save(os.path.join(AQUI, parte, 'fotos', nombre))
print('hojas listas')
