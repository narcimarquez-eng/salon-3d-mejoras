# Texturas de la pina verde (Pinus pinea) sacadas de la foto del usuario (pina/fotos/pina_vistas.jpg,
# 3168x1344, cinco vistas: cuatro de lado y una desde arriba).
#   public/pina/pina.png  1024x1024, 4x4 celdas de 256:
#     0-5 escamas (apofisis con su ombligo pardo) recortadas de la parte media de las pinas,
#         centradas: las esquinas del rombo de la escama caen en el centro de cada lado de la celda
#     6   corteza del rabillo (pedunculo), repetible a lo ancho
#     7   corte del rabillo (madera clara) en un circulo
#     8   punta: el centro de la vista de arriba (roseta de escamas pequenas), para la punta
#         y la base de la pina
# Uso: python3 pina/generar_texturas_pina.py  (desde la raiz del repo)
from PIL import Image
import numpy as np

im = Image.open('pina/fotos/pina_vistas.jpg').convert('RGB')

# centro del rombo de cada escama (px reales de la foto) y su ancho y alto
ESCAMAS = [
    (1612, 732, 160, 128),
    (1537, 667, 160, 128),
    (1507, 787, 160, 128),
    (1620, 603, 160, 128),
    (1615, 835, 160, 128),
    (996, 749, 160, 128),
]
C = 256
atlas = Image.new('RGB', (1024, 1024))
for i, (cx, cy, w, h) in enumerate(ESCAMAS):
    pieza = im.crop((cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2)).resize((C, C), Image.LANCZOS)
    atlas.paste(pieza, ((i % 4) * C, (i // 4) * C))

# rabillo: corteza parda con vetas verticales; se hace repetible a lo ancho mezclando los bordes
f = np.asarray(im.crop((324, 1062, 392, 1110)).resize((C + 40, C), Image.LANCZOS)).astype(float)
w = np.linspace(0, 1, 40)[None, :, None]
f[:, -40:] = f[:, -40:] * (1 - w) + f[:, :40] * w
f = f[:, :-40]
atlas.paste(Image.fromarray(np.clip(f, 0, 255).astype(np.uint8)), (2 * C, C))

# corte del rabillo: la elipse clara de abajo, estirada a circulo, sobre el color de la corteza
corte = im.crop((318, 1120, 382, 1142)).resize((C - 30, C - 30), Image.LANCZOS)
celda = Image.new('RGB', (C, C), (96, 72, 48))
celda.paste(corte, (15, 15))
atlas.paste(celda, (3 * C, C))
# punta: circulo de radio 142 px alrededor del centro de la vista de arriba (unos 11,5 mm en la pina)
punta = im.crop((2800 - 142, 690 - 142, 2800 + 142, 690 + 142)).resize((C, C), Image.LANCZOS)
atlas.paste(punta, (0, 2 * C))
atlas.save('public/pina/pina.png', optimize=True)
print('texturas de la pina listas')
