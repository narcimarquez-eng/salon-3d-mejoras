# Atlas de la hoja: frente, perfil, espalda, cenital y vista de abajo a escala 1, en una fila.
# El color de cada figura se estira hacia fuera (pixel interior más cercano), con la silueta
# sacada de la profundidad (la criatura es blanca sobre blanco).
import numpy as np, json, sys
from PIL import Image
from scipy import ndimage as nd
d=sys.argv[1]
D=np.asarray(Image.open(d+'/profundidad.jpg').convert('L'))
M=nd.binary_erosion(D>20,iterations=2)
_,(ii,jj)=nd.distance_transform_edt(~M,return_indices=True)
def estirar(img):
    a=np.asarray(img).copy()
    return a[ii,jj]
col=estirar(Image.open(d+'/hoja.jpg').convert('RGB'))
rug=np.asarray(Image.open(d+'/rugosidad.jpg').convert('L'))[ii,jj]
met=np.asarray(Image.open(d+'/metalico.jpg').convert('L'))[ii,jj]
mr=np.stack([np.full_like(rug,255),rug,met],-1)
R0,R1=30,626
VISTAS=[('frente',45,355),('perfil',365,900),('espalda',1453,1763),('cenital',1822,2131),('abajo',2195,2512)]
x=0; info={}; tc=[]; tm=[]
for n,a,b in VISTAS:
    tc.append(col[R0:R1,a:b]); tm.append(mr[R0:R1,a:b]); info[n]={'col_hoja':a,'col_atlas':x}; x+=b-a
info['fila0']=R0; info['ancho']=x; info['alto']=R1-R0
Image.fromarray(np.hstack(tc)).save(sys.argv[2],quality=88)
Image.fromarray(np.hstack(tm)).save(sys.argv[3],quality=88)
json.dump(info,open(d+'/vistas_atlas.json','w'),indent=1); print(info)
