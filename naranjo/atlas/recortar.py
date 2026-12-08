# Recorta los sprites de las dos hojas del usuario quitando el fondo magenta.
# Uso (desde una carpeta con 1.jpg = atlas_follaje_tronco.jpg y 2.jpg = atlas_follaje.jpg):
#   python3 recortar.py celdas.json   -> spr_*.png
import sys, json
from PIL import Image
import numpy as np
def load(f):
    return np.asarray(Image.open(f).convert('RGB')).astype(np.float32)
def keyed(rgb):
    R,G,B = rgb[...,0],rgb[...,1],rgb[...,2]
    mag = np.minimum(R,B) - G            # magenta: R y B altos, G bajo
    a = 1.0 - np.clip((mag - 40.0)/(110.0-40.0), 0, 1)
    # despill: quitar el exceso magenta de los bordes
    ex = np.clip(mag, 0, None)
    out = rgb.copy()
    out[...,0] = R - ex*0.85; out[...,2] = B - ex*0.85
    out = np.clip(out,0,255)
    return out, a
def bbox(a, thr=0.5):
    ys,xs = np.where(a>thr)
    return xs.min(), ys.min(), xs.max()+1, ys.max()+1
img = {'1': load('1.jpg'), '2': load('2.jpg')}
cells = json.load(open(sys.argv[1]))
res = {}
for name,(src,x0,y0,x1,y1) in cells.items():
    sub = img[src][y0:y1, x0:x1]
    rgb,a = keyed(sub)
    # borrar líneas de rejilla en el borde de la celda
    a[:6,:]=0; a[-6:,:]=0; a[:,:6]=0; a[:,-6:]=0
    bx0,by0,bx1,by1 = bbox(a)
    rgba = np.dstack([rgb, a*255]).astype(np.uint8)[by0:by1, bx0:bx1]
    Image.fromarray(rgba,'RGBA').save(f'spr_{name}.png')
    res[name]=(bx1-bx0, by1-by0)
print(res)
