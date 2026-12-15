"""Atlas de color (albedo) y de rugosidad/metálico del soldado desde la hoja de 7 vistas.

Se ejecuta desde soldado/fotos:
    python3 ../preparar_texturas.py ../../public/textures/soldado_atlas.jpg

- Color: el ALBEDO (sin luces ni brillos pintados; la app pone los suyos).
- soldado_atlas_mr.jpg: verde = rugosidad, azul = metálico (como glTF), mismo encuadre.
- El contorno de cada figura (línea de tinta y antialias, 2 px) se cambia por el color de
  dentro y el color se estira por fuera del contorno, para que el fondo negro no manche
  los bordes de la malla.
- Cada vista es la hoja recortada en columnas (filas 20-630): fila del atlas = fila - 20.
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

# nombre, columna inicial, columna final (en la hoja de 2576 px)
VISTAS = [
    ('frente', 100, 420),
    ('perfil_izq', 566, 711),      # mira a la izquierda: lado izquierdo del personaje
    ('perfil_der', 823, 968),      # mira a la derecha: lado derecho
    ('espalda', 1119, 1419),
    ('t_atras', 1887, 2132),       # mira a la derecha, brazo hacia atrás
    ('t_delante', 2240, 2395),     # mira a la derecha, brazo hacia delante (sin su espada)
    ('espada', 402, 510),
]
F0, F1 = 20, 630


def main():
    salida = sys.argv[1]
    dep = np.asarray(Image.open('profundidad.jpg').convert('L')).astype(float)
    mask = ndi.binary_fill_holes(ndi.binary_opening(dep > 30))
    dentro = ndi.binary_erosion(mask, iterations=2)
    _, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)

    def preparar(nombre):
        a = np.asarray(Image.open(nombre).convert('RGB'))
        return a[iy, ix]

    alb = preparar('albedo.jpg')
    # rugosidad: mínimo 0,35 (acero satinado como el de la imagen, no un espejo)
    rug = (90 + 0.65 * preparar('rugosidad.jpg')[..., 0].astype(float)).astype(np.uint8)
    met = preparar('metalico.jpg')[..., 0]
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
