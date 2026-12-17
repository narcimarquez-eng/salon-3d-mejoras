"""Atlas de color y de rugosidad/metálico del elfo mago (hoja de 4096 x 1024, fondo transparente).

Se ejecuta desde elfo_mago/fotos:
    python3 ../preparar_texturas.py ../../public/textures/elfo_mago_atlas.jpg

Antes quita de las cuatro hojas los bastones dibujados junto a las vistas en pose T (comparten
columnas con la figura): quedan en *_limpia.png, que es lo que usan esta textura y la mezcla.

- Color: el ALBEDO (sin luces ni brillos pintados; la app pone los suyos).
- elfo_mago_atlas_mr.jpg: verde = rugosidad (de hacer_rugosidad), azul = metálico (como glTF).
- El contorno de cada figura (línea de tinta y antialias, 2 px) se cambia por el color de
  dentro y el color se estira por fuera del contorno, para que el fondo negro no manche
  los bordes de la malla.
- Cada vista es la hoja recortada en columnas (filas 20-630): fila del atlas = fila - 20.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

# nombre, columna inicial, columna final (en la hoja de 4096 px)
VISTAS = [
    ('frente', 185, 645),
    ('perfil_izq', 905, 1170),     # mira a la izquierda: lado izquierdo del personaje
    ('perfil_der', 1280, 1532),    # mira a la derecha: lado derecho
    ('espalda', 1785, 2250),
    ('t_izq', 3005, 3430),         # mira a la izquierda, brazo izquierdo levantado hacia delante
    ('t_der', 3525, 3950),         # mira a la derecha, brazo derecho levantado hacia delante
    ('baston', 655, 800),
]
F0, F1 = 60, 1000


def limpiar():
    # bastones junto a las vistas en pose T: piezas sueltas de la hoja en esas columnas
    m = np.asarray(Image.open('hoja.png'))[..., 3] > 128
    lab, n = ndi.label(ndi.binary_closing(m, iterations=3))
    quitar = np.zeros_like(m)
    for c0, c1 in ((3000, 3140), (3810, 3950)):
        for k in np.unique(lab[372:983, c0:c1]):
            if k == 0:
                continue
            ys, xs = np.where(lab == k)
            if xs.min() >= c0 - 10 and xs.max() <= c1 + 10:
                quitar |= lab == k
    quitar = ndi.binary_dilation(quitar, iterations=3)
    for f in ('hoja', 'profundidad', 'gris', 'metalico'):
        a = np.array(Image.open(f + '.png').convert('RGBA'))
        a[quitar, 3] = 0
        Image.fromarray(a).save(f + '_limpia.png')
    print('bastones quitados:', int(quitar.sum()), 'px')


def hacer_rugosidad():
    """rugosidad_limpia.png: la hoja no trae rugosidad (gris.png es el mismo dibujo en blanco y
    negro: con él el oro salía mate, 0,69, y la tela azul más brillante que el oro, 0,58). Se saca
    del mapa metálico y del color: metal pulido 0,22-0,40 (más rugoso en las líneas oscuras),
    gemas y cristales 0,12, piel 0,55, cuero 0,65, tela blanca y pelo 0,75, tela de color 0,85."""
    c = np.asarray(Image.open('hoja_limpia.png').convert('RGBA')).astype(float)
    r, g, b, al = c[..., 0], c[..., 1], c[..., 2], c[..., 3]
    met = np.asarray(Image.open('metalico_limpia.png').convert('L')).astype(float) / 255
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    sat = c[..., :3].max(2) - c[..., :3].min(2)
    base = np.full(r.shape, 0.85)
    base[sat < 30] = 0.75                                                   # tela blanca, pelo
    base[(r > 190) & (r - b > 30) & (r - b < 100) & (g > 150) & (b > 110)] = 0.55   # piel
    base[(r > g) & (g > b) & (lum < 110) & (sat > 25)] = 0.65                # cuero
    metal = 0.22 + 0.18 * np.clip(1 - lum / 220, 0, 1)
    rug = met * metal + (1 - met) * base
    gema = (b > r + 60) & (b > 170) & (g > 110)
    rug[gema] = 0.12
    out = np.dstack([np.repeat((rug * 255).astype(np.uint8)[..., None], 3, 2), al.astype(np.uint8)])
    Image.fromarray(out).save('rugosidad_limpia.png')
    m = al > 128
    print('rugosidad media %.2f; con metal (>0,5) %.2f; gemas %d px' % (rug[m].mean(), rug[m & (met > 0.5)].mean(), int((gema & m).sum())))


def main():
    salida = sys.argv[1]
    limpiar()
    mask = np.asarray(Image.open('hoja_limpia.png'))[..., 3] > 128
    mask = ndi.binary_fill_holes(ndi.binary_opening(mask))
    dentro = ndi.binary_erosion(mask, iterations=2)
    _, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)

    def preparar(nombre):
        a = np.asarray(Image.open(nombre).convert('RGB'))
        return a[iy, ix]

    alb = preparar('hoja_limpia.png')   # esta hoja no trae albedo: color de la imagen
    hacer_rugosidad()
    rug = preparar('rugosidad_limpia.png')[..., 0]
    met = preparar('metalico_limpia.png')[..., 0]
    mr = np.stack([np.full_like(rug, 255), rug, met], -1)

    def atlas(img):
        trozos = [img[F0:F1, a:b] for _, a, b in VISTAS]
        return np.concatenate(trozos, 1)

    Image.fromarray(atlas(alb)).save(salida, quality=90)
    Image.fromarray(atlas(mr)).save(salida.replace('.jpg', '_mr.jpg'), quality=90)
    u = 0
    for n, a, b in VISTAS:
        print(f'{n}: u {u}-{u + b - a}  (hoja {a}-{b})')
        u += b - a
    print('atlas', u, 'x', F1 - F0)


main()
