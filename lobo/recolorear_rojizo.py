"""Pasa el atlas del lobo gris a un pelaje rojizo conservando luces y sombras.

Uso: python3 lobo/recolorear_rojizo.py
Lee public/textures/lobo_gris_atlas.jpg y escribe public/textures/lobo_rojizo_atlas.jpg.
Cada píxel toma un color de una rampa (marrón oscuro → rojo óxido → crema) según su
luminosidad; los oscuros (ojos, nariz) se quedan casi negros y el fondo blanco no se toca.
"""
import numpy as np
from PIL import Image

src = np.asarray(Image.open('public/textures/lobo_gris_atlas.jpg').convert('RGB')).astype(float) / 255
L = src @ np.array([0.299, 0.587, 0.114])
# rampa: luminosidad → color
puntos = np.array([0.0, 0.12, 0.30, 0.48, 0.64, 0.80, 1.0])
colores = np.array([
    [0.04, 0.03, 0.03],   # casi negro (ojos, nariz)
    [0.16, 0.08, 0.05],   # marrón muy oscuro
    [0.40, 0.17, 0.09],   # rojo óxido oscuro
    [0.62, 0.30, 0.16],   # rojizo
    [0.78, 0.52, 0.34],   # canela
    [0.90, 0.80, 0.68],   # crema
    [0.98, 0.96, 0.92],   # blanco roto
])
rojo = np.stack([np.interp(L, puntos, colores[:, k]) for k in range(3)], -1)
# conserva algo de la variación de color de la foto para que no quede plano
out = 0.75 * rojo + 0.25 * (src - L[..., None] + rojo)
# fondo blanco casi puro sin tocar
fondo = (src.min(-1) > 0.94)[..., None]
out = np.where(fondo, src, out)
Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save('public/textures/lobo_rojizo_atlas.jpg', quality=90)
print('ok')
