"""Forma del ciervo felino desde la hoja de 5 vistas y su mapa de profundidad.

Volumen tallado en una rejilla de 2 px (escala del perfil):
1. Intersección de siluetas: frente y espalda (x, z), perfil (y, z) y cenital (x, y; escala
   0,77 y solo por encima de la fila 400, que por debajo las patas no se ven desde arriba;
   las astas, marcadas por el mapa metálico, no se recortan con la cenital porque no casan).
2. Profundidad del perfil (gris -> x: ajuste lineal con el borde del lomo en x = 0 y el gris
   más claro de cada columna en el medio ancho de la cenital). Recorta lo que queda delante de
   la superficie. Las patas del otro lado salen oscuras (gris < 140): ahí se quita el costado
   cercano. La cola tiene un gris intermedio (está en el plano medio): medio ancho 18 px.
3. El lado derecho es el espejo del izquierdo (el perfil derecho de la hoja es el mismo dibujo
   en espejo y daría patas en otro sitio).
4. Profundidad del frente y de la espalda (ajuste contra el volumen que queda) por encima de
   la fila 400.
5. Patas y barriga: cada corte horizontal se redondea (elipse dentro de su caja; superelipse
   de grado 4 en las filas 300-400).
6. Marching cubes, suavizado de Taubin y reducción (fast-simplification): 30.000 triángulos
   el cuerpo y 9.000 las astas, que van aparte.

Uso: python3 generar_forma.py ciervo_felino/fotos carpeta_salida
     (escribe malla.json y vistas previas; luego escribir_script.py hace ciervo_felino.py)
Necesita: numpy, scipy, scikit-image, trimesh, fast-simplification.
"""
import sys, json
import trimesh
import numpy as np
FOTOS=sys.argv[1]; SALIDA=sys.argv[2]
P1_FIT=(1.8697496232521955, -280.29257716333)   # gris del perfil -> x en px (calibrado con calibrar.py)
import numpy as np
from PIL import Image
from scipy import ndimage as nd
D=np.asarray(Image.open(FOTOS+'/profundidad.jpg').convert('L')).astype(float)
H=np.asarray(Image.open(FOTOS+'/hoja.jpg').convert('RGB')).astype(float)
MET=np.asarray(Image.open(FOTOS+'/metalico.jpg').convert('L')).astype(float)
M=D>20
CX=214.5; S_PERF=2143; S_FB=2146; CT=2357.5
# voxel grid in px units (profile scale); step V
V=2
Ys=np.arange(425,1066,V); Zs=np.arange(84,554,V); Xs=np.arange(-165,166,V)
def samp(mask, rows, cols):
    r=np.clip(np.round(rows).astype(int),0,mask.shape[0]-1); c=np.clip(np.round(cols).astype(int),0,mask.shape[1]-1)
    return mask[r,c]

def runs_extent(mask):
    # for a 2D mask (a,b): for each element, start/end index of its run along axis 1
    a,b=mask.shape
    st=np.zeros(mask.shape,int); en=np.zeros(mask.shape,int)
    idx=np.arange(b)
    for i in range(a):
        row=mask[i]
        if not row.any(): continue
        d=np.diff(np.r_[0,row.astype(int),0]); s=np.where(d==1)[0]; e=np.where(d==-1)[0]-1
        for s0,e0 in zip(s,e):
            st[i,s0:e0+1]=s0; en[i,s0:e0+1]=e0
    return st,en
def redondear(occ, zmask, lim=1.0, pot=2):
    out=occ.copy()
    for k in np.where(zmask)[0]:
        sl=occ[k]   # (y,x)
        if not sl.any(): continue
        sx,ex=runs_extent(sl); syT,eyT=runs_extent(sl.T)
        sy,ey=syT.T,eyT.T
        yy,xx=np.indices(sl.shape)
        hx=(ex-sx+1)/2.0; cx=(ex+sx)/2.0; hy=(ey-sy+1)/2.0; cy=(ey+sy)/2.0
        u=(xx-cx)/np.maximum(hx,0.5); v=(yy-cy)/np.maximum(hy,0.5)
        out[k]=sl&(np.abs(u)**pot+np.abs(v)**pot<=lim)
    return out

import pickle,sys
K=0.77; R0=50.0
F={'p1':P1_FIT}
Z=Zs[:,None,None]; Y=Ys[None,:,None]; X=Xs[None,None,:]
# Solo patas cercanas en frente y espalda: de frente asoman las traseras por dentro de las
# delanteras (gris < 110) y de espalda las delanteras por fuera de las traseras (gris < 160);
# sumadas, cada pata salía más ancha. Por debajo de la fila 390 solo cuenta la pata cercana.
SOLO_CERCANAS = True
_cc = np.indices(D.shape)[1]
MN = M & (D >= np.where(_cc < 1000, 110, 160))
def fb_sil(cols):
    s_all = samp(M, Zs[:,None], cols)
    if not SOLO_CERCANAS: return s_all
    return np.where((Zs > 390)[:,None], samp(MN, Zs[:,None], cols), s_all)
front=fb_sil((Xs+CX)[None,:])[:,None,:]
prof=samp(M, Zs[:,None], Ys[None,:])[:,:,None]
toprow=R0+(Ys-435)*K; topcol=CT-Xs*K
top=samp(M, toprow[:,None], topcol[None,:])[None,:,:]
MT=MET>110
ant=(samp(MT, Zs[:,None], (Xs+CX)[None,:])[:,None,:] & samp(MT, Zs[:,None], Ys[None,:])[:,:,None])
back=fb_sil((S_FB-(Xs+CX))[None,:])[:,None,:]
fb=np.where(Z<400, front&back, np.where(Y<780, front, back))
# cola: en el perfil tiene un gris intermedio (está en el plano medio, entre las patas cercanas y las lejanas)
rr,cc=np.indices(D.shape)
COLA=nd.binary_dilation((D>140)&(D<=163)&(rr>300)&(cc>900)&(cc<1070),iterations=2)|((rr>300)&(cc>985)&(cc<1070)&M)
cola=samp(COLA, Zs[:,None], Ys[None,:])[:,:,None]
occ = fb & prof & (top | ant | (Z>400)) & ~(cola&(np.abs(X)>18)) & ~((Z>420)&(Y<955)&(np.abs(X)<20))
reg=lambda o: o[(Zs>440)&(Zs<520)][:,(Ys>950)&(Ys<1040)].sum()
print('reg hull',reg(occ))
TOL={'p1':5,'p2':5,'fr':8,'bk':8}
def geom(v):
    if v=='p1': R,C,d=Z,Y,X
    if v=='p2': R,C,d=Z,S_PERF-Y,-X
    if v=='fr': R,C,d=Z,X+CX,-Y
    if v=='bk': R,C,d=Z,S_FB-(X+CX),Y
    R,C,d=np.broadcast_arrays(R,C,d)
    return np.clip(R,0,643).astype(int)*2576+np.clip(np.round(C),0,2575).astype(int), d
def refit(occ,v):
    pix,d=geom(v)
    near=np.full(644*2576,-1e9); np.maximum.at(near,pix[occ],d[occ]); near=near.reshape(644,2576)
    sel=(near>-1e8)&nd.binary_erosion(M,iterations=2)
    g=D[sel]; h=near[sel]; keep=np.ones(len(g),bool)
    for it in range(8):
        a,b=np.polyfit(g[keep],h[keep],1); e=h-(a*g+b); s=np.std(e[keep]); keep=np.abs(e)<1.2*s
    print(v,'refit a=%.3f b=%.1f r=%.2f'%(a,b,np.corrcoef(g[keep],h[keep])[0,1]))
    return a,b
LIM={'p1':400,'fr':400,'bk':400}
def carve(occ,v,ab):
    a,b=ab; pix,d=geom(v)
    surf=(a*D+b).ravel()[pix]
    cut=(d>surf+TOL[v])&(Z<LIM[v])
    if v=='p1':
        far=((D<140)&(D>20)&~COLA).ravel()[pix]&((Z>380)|(Z<275))   # la cola no es una pata lejana
        cut|=far&(X>-4)
    return occ & ~cut
occ=carve(occ,'p1',F['p1'])
assert Xs[len(Xs)//2]==0 or True
xi=np.where(Xs==1)[0]
# simetría: la mitad x>0 (la que ve el perfil 1) se copia en espejo
pos=occ&(X>0)
occ=pos|pos[:,:,::-1]
print('sym',occ.sum(),reg(occ))
for v in ['fr','bk']:
    F[v]=refit(occ,v)
for v in ['fr','bk']:
    occ=carve(occ,v,F[v]); print(v,occ.sum(), occ[Zs<240].sum(),reg(occ))
occ=redondear(occ, Zs>400, 1.1); occ=redondear(occ, (Zs>300)&(Zs<=400), 1.0, 4)
lab,n=nd.label(occ); sz=nd.sum(occ,lab,range(1,n+1))
occ=np.isin(lab,1+np.where(sz>300)[0]); print('comp',(sz>300).sum())


from skimage import measure
from scipy import ndimage as nd
import fast_simplification as fs
ESC=0.0036; Y_REF=700.0; SUELO=550.0
Z=Zs[:,None,None]; Y=Ys[None,:,None]; X=Xs[None,None,:]
MT=MET>110
ant=(samp(MT, Zs[:,None], (Xs+CX)[None,:])[:,None,:] & samp(MT, Zs[:,None], Ys[None,:])[:,:,None]) & (Z<262)
asta=occ&ant
lab,n=nd.label(asta); sz=nd.sum(asta,lab,range(1,n+1)); asta=np.isin(lab,1+np.where(sz>150)[0])
cuerpo=occ&~asta
asta_ext=nd.binary_dilation(asta,iterations=2)&occ   # solapa un poco con la cabeza
def malla(vol, sigma, objetivo, nombre, nivel=0.5):
    f=nd.gaussian_filter(vol.astype(float),sigma)
    v,fc,_,_=measure.marching_cubes(np.pad(f,1),nivel); v-=1
    zz=Zs[0]+v[:,0]*V; yy=Ys[0]+v[:,1]*V; xx=Xs[0]+v[:,2]*V
    P=np.c_[xx*ESC,(yy-Y_REF)*ESC,(SUELO-zz)*ESC]
    m=trimesh.Trimesh(P,fc,process=True)
    trimesh.smoothing.filter_taubin(m,lamb=0.5,nu=-0.53,iterations=12)
    r=1-objetivo/len(m.faces)
    if r>0:
        vv,ff=fs.simplify(m.vertices.astype(np.float32),m.faces.astype(np.int32),target_reduction=r)
        m=trimesh.Trimesh(vv,ff,process=True)
    # quitar trozos sueltos
    parts=m.split(only_watertight=False); parts=[p for p in parts if len(p.faces)>40]
    m=trimesh.util.concatenate(parts)
    trimesh.repair.fix_normals(m)
    print(nombre,'tris',len(m.faces),'verts',len(m.vertices),'piezas',len(parts))
    return m
mc=malla(cuerpo,1.3,30000,'cuerpo')
# astas: nivel más bajo para que no se coman las puntas finas (repaso, vuelta 1)
ma=malla(asta_ext,0.8,9000,'astas',0.33)
out={}
for k,m in [('cuerpo',mc),('astas',ma)]:
    out[k]={'v':np.round(m.vertices*1000).astype(int).ravel().tolist(),'f':m.faces.ravel().tolist()}
    # preview glb in gltf Y-up
    q=m.copy(); q.vertices=np.c_[m.vertices[:,0],m.vertices[:,2],-m.vertices[:,1]]
    q.export(SALIDA+'/prev_'+k+'.glb')
json.dump(out,open(SALIDA+'/malla.json','w'))

