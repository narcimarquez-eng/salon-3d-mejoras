"""Atlas de color y de rugosidad/metálico del soldado 2 (hoja de 4096 x 1024, fondo transparente).

Se ejecuta desde soldado2/fotos:
    python3 ../preparar_texturas.py ../../public/textures/soldado2_atlas.jpg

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

# nombre, columna inicial, columna final (en la hoja de 4096 px)
VISTAS = [
    ('frente', 180, 640),
    ('perfil_izq', 905, 1125),     # mira a la izquierda: lado izquierdo del personaje
    ('perfil_der', 1313, 1535),    # mira a la derecha: lado derecho
    ('espalda', 1785, 2250),
    ('t_izq', 3000, 3380),         # mira a la izquierda, brazo izquierdo levantado hacia delante
    ('t_der', 3570, 3960),         # mira a la derecha, brazo derecho levantado hacia delante
    ('espada', 650, 800),
]
F0, F1 = 60, 1000


def main():
    salida = sys.argv[1]
    mask = np.asarray(Image.open('hoja.png'))[..., 3] > 128
    mask = ndi.binary_fill_holes(ndi.binary_opening(mask))
    dentro = ndi.binary_erosion(mask, iterations=2)
    _, (iy, ix) = ndi.distance_transform_edt(~dentro, return_indices=True)

    def preparar(nombre):
        a = np.asarray(Image.open(nombre).convert('RGB'))
        return a[iy, ix]

    alb = preparar('hoja.png')   # esta hoja no trae albedo: color de la imagen real
    # rugosidad: mínimo 0,35 (acero satinado como el de la imagen, no un espejo)
    rug = (90 + 0.65 * preparar('rugosidad.png')[..., 0].astype(float)).astype(np.uint8)
    met = preparar('metalico.png')[..., 0]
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
