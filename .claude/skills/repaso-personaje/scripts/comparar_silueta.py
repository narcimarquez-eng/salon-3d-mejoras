"""Compara la silueta del modelo (siluetas.cjs) con la de la hoja de fotos, vista a vista.

Uso:
    python3 comparar_silueta.py profundidad.jpg prefijo_siluetas salida.png \
        frente=x0,x1 perfil_der=x0,x1 espalda=x0,x1 [quitar=x0,y0,x1,y1 ...]

profundidad.jpg: el mapa de profundidad de la hoja (fondo negro); si no hay, la hoja con fondo
blanco (se invierte sola). frente=x0,x1: columnas de la hoja donde está esa vista.
quitar=...: rectángulos de la hoja que no cuentan (por ejemplo, el arco suelto junto al frente).

Las dos siluetas se igualan por la altura y se alinean por abajo y por el centro de su caja.
Imprime, por vista, el acierto (IoU, 1 = idénticas), lo que sobra y lo que falta en % del área
de la foto, y guarda una imagen: blanco = coinciden, rojo = sobra en el modelo, azul = falta.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def caja(m):
    ys, xs = np.where(m)
    return ys.min(), ys.max(), xs.min(), xs.max()


def normalizar(m, alto=600, ancho=600):
    y0, y1, x0, x1 = caja(m)
    rec = m[y0:y1 + 1, x0:x1 + 1].astype(np.uint8) * 255
    k = alto / rec.shape[0]
    w = max(1, int(round(rec.shape[1] * k)))
    im = np.asarray(Image.fromarray(rec).resize((w, alto), Image.NEAREST)) > 127
    lienzo = np.zeros((alto, ancho), bool)
    cx = (x0 + x1) / 2 - x0
    ox = int(round(ancho / 2 - cx * k))
    a, b = max(0, ox), min(ancho, ox + w)
    lienzo[:, a:b] = im[:, a - ox:b - ox]
    return lienzo


def main():
    dep = np.asarray(Image.open(sys.argv[1]).convert('L')).astype(float)
    if np.median(dep) > 128:
        dep = 255 - dep
    hoja = ndi.binary_opening(dep > 30)
    pre, salida = sys.argv[2], sys.argv[3]
    vistas, quitar = [], []
    for a in sys.argv[4:]:
        k, v = a.split('=')
        nums = [int(x) for x in v.split(',')]
        if k == 'quitar':
            quitar.append(nums)
        else:
            vistas.append((k, nums))
    for x0, y0, x1, y1 in quitar:
        hoja[y0:y1, x0:x1] = False
    paneles = []
    for nombre, (x0, x1) in vistas:
        foto = np.zeros_like(hoja)
        foto[:, x0:x1] = hoja[:, x0:x1]
        lab, n = ndi.label(foto)
        if n > 1:   # solo la figura principal y lo que la toca
            tam = ndi.sum(np.ones_like(lab), lab, range(1, n + 1))
            foto = np.isin(lab, 1 + np.where(tam > 0.02 * tam.max())[0])
        mod = np.asarray(Image.open(f'{pre}_{nombre}.png').convert('L')) > 127
        f, m = normalizar(foto), normalizar(mod)
        # el arco, el carcaj o un brazo pueden descentrar la caja: se busca el mejor encaje en X
        mejor = max(range(-40, 41), key=lambda dx: (f & np.roll(m, dx, 1)).sum() / (f | np.roll(m, dx, 1)).sum())
        m = np.roll(m, mejor, 1)
        inter, union = (f & m).sum(), (f | m).sum()
        sobra, falta = (m & ~f).sum() / f.sum() * 100, (f & ~m).sum() / f.sum() * 100
        print(f'{nombre:12s} acierto {inter / union:.3f}   sobra {sobra:5.1f} %   falta {falta:5.1f} %')
        rgb = np.zeros(f.shape + (3,), np.uint8)
        rgb[f & m] = 255
        rgb[m & ~f] = (230, 40, 40)
        rgb[f & ~m] = (40, 90, 255)
        paneles.append(rgb)
    Image.fromarray(np.concatenate(paneles, 1)).save(salida)


if __name__ == '__main__':
    main()
