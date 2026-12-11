"""Forma de la tortuga-rinoceronte desde la hoja de 6 vistas y su mapa de profundidad.

Mismo método que ciervo_felino/generar_forma.py (volumen tallado), con la vista de ABAJO:
1. Intersección de siluetas en una rejilla de 2 px: frente y espalda (x, z), perfil (y, z),
   cenital y vista de abajo (x, y). Cenital y abajo: largo a 0,925 del perfil, ancho igual;
   solo detrás de la columna 480 (la cabeza está dibujada en otra perspectiva) y nunca en el
   cuerno ni los cristales (turquesa en la foto).
2. Profundidad del perfil (gris -> x, ajustado con el borde en x = 0 y el gris más claro de
   cada columna en el medio ancho de la cenital). Las patas lejanas salen oscuras (< 120): ahí
   se vacía el costado cercano. La cola (oscura también, pero en el plano medio) se limita a
   un medio ancho de 9 px.
3. Lado derecho = espejo del izquierdo (el perfil derecho de la hoja es el mismo dibujo).
4. Profundidad del frente, la espalda y LA VISTA DE ABAJO, ajustadas contra el volumen que
   queda: la de abajo vacía el hueco entre las patas bajo el caparazón y la barriga.
5. Patas: cada corte horizontal se redondea (elipse dentro de su caja).
6. Marching cubes, Taubin y reducción a 36.000 triángulos.

Uso: python3 generar_forma.py tortuga_rino/fotos carpeta_salida   (escribe malla.json)
"""
import sys, json
import numpy as np, trimesh
from PIL import Image
from scipy import ndimage as nd
from skimage import measure
import fast_simplification as fs
FOTOS=sys.argv[1]; SALIDA=sys.argv[2]
USAR_ABAJO = (sys.argv[3] != '0') if len(sys.argv) > 3 else True
D=np.asarray(Image.open(FOTOS+'/profundidad.jpg').convert('L')).astype(float)
H=np.asarray(Image.open(FOTOS+'/hoja.jpg').convert('RGB')).astype(float)
M=D>20
CX=200.0; S_PERF=1795; S_FB=1808; CT=1976.5; CB=2354.0
KY=0.925; R0=225.0; Y0=510.0           # fila de cenital/abajo = R0 + (y - Y0) * KY
V=2
Ys=np.arange(370,896,V); Zs=np.arange(210,566,V); Xs=np.arange(-151,152,V)
Z=Zs[:,None,None]; Y=Ys[None,:,None]; X=Xs[None,None,:]
def samp(mask, rows, cols):
    r=np.clip(np.round(rows).astype(int),0,mask.shape[0]-1); c=np.clip(np.round(cols).astype(int),0,mask.shape[1]-1)
    return mask[r,c]
def runs_extent(mask):
    st=np.zeros(mask.shape,int); en=np.zeros(mask.shape,int)
    for i in range(mask.shape[0]):
        row=mask[i]
        if not row.any(): continue
        d=np.diff(np.r_[0,row.astype(int),0]); s=np.where(d==1)[0]; e=np.where(d==-1)[0]-1
        for s0,e0 in zip(s,e): st[i,s0:e0+1]=s0; en[i,s0:e0+1]=e0
    return st,en
def redondear(occ, zmask, lim=1.0, pot=2):
    out=occ.copy()
    for k in np.where(zmask)[0]:
        sl=occ[k]
        if not sl.any(): continue
        sx,ex=runs_extent(sl); syT,eyT=runs_extent(sl.T); sy,ey=syT.T,eyT.T
        yy,xx=np.indices(sl.shape)
        u=(xx-(ex+sx)/2.0)/np.maximum((ex-sx+1)/2.0,0.5); v=(yy-(ey+sy)/2.0)/np.maximum((ey-sy+1)/2.0,0.5)
        out[k]=sl&(np.abs(u)**pot+np.abs(v)**pot<=lim)
    return out
rr,cc=np.indices(D.shape)
CIAN=(H[...,1]-H[...,0]>45)&(H[...,2]-H[...,0]>45)&M
# --- calibración del perfil
B=nd.binary_erosion(M,iterations=3)
pares=[]
for y in range(520,850,4):
    rows=np.where(B[230:445,y])[0]+230
    if len(rows)<15: continue
    trow=int(round(R0+(y-Y0)*KY)); cs=np.where(M[trow,1836:2118])[0]
    if len(cs)==0: continue
    W=(cs.max()-cs.min())/2.0
    pares.append((D[rows.min(),y],y,0.0)); pares.append((np.percentile(D[rows,y],95),y,W))
# el gris del perfil se oscurece hacia atrás (la grupa queda más lejos de la cámara que el
# hombro): ajuste x = a*gris + c*y + b
p=np.array(pares); sol=np.linalg.lstsq(np.c_[p[:,0],p[:,1],np.ones(len(p))],p[:,2],rcond=None)[0]
A1=(sol[0],sol[2],sol[1]); print('perfil: x = %.3f*gris %+.4f*y %+.1f'%(sol[0],sol[1],sol[2]))
# --- siluetas
# Solo patas cercanas: de frente asoman las traseras por los lados de las delanteras (y de
# espalda, las delanteras); salen oscuras en la profundidad (< 100) y ensanchaban cada pata.
SOLO_CERCANAS = True
MN = M & (D >= 100)
def fb_sil(cols):
    s_all = samp(M, Zs[:,None], cols)
    if not SOLO_CERCANAS: return s_all
    s_near = samp(MN, Zs[:,None], cols)
    return np.where((Zs > 440)[:,None], s_near, s_all)
front=fb_sil((Xs+CX)[None,:])[:,None,:]
back=fb_sil((S_FB-(Xs+CX))[None,:])[:,None,:]
prof=samp(M, Zs[:,None], Ys[None,:])[:,:,None]
trow=R0+(Ys-Y0)*KY
top=samp(M, trow[:,None], (CT-Xs)[None,:])[None,:,:]
bot=samp(M, trow[:,None], (CB+Xs)[None,:])[None,:,:]
cian=(samp(CIAN, Zs[:,None], (Xs+CX)[None,:])[:,None,:] | samp(CIAN, Zs[:,None], Ys[None,:])[:,:,None])
BARRIGA=476
fb=np.where(Z<BARRIGA, front&back, np.where(Y<700, front, back))
cen=np.where(Z<BARRIGA, top&bot, top) if USAR_ABAJO else top
COLA=(rr>415)&(rr<490)&(cc>836)&(cc<890)&M
cola=samp(COLA, Zs[:,None], Ys[None,:])[:,:,None]
occ = fb & prof & (cen | cian | (Y<480)) & ~(cola&(np.abs(X)>9)) & ~((Z>BARRIGA)&(np.abs(X)<14)&~cola)
print('siluetas',occ.sum())
# --- profundidad
TOL={'p1':5,'fr':8,'bk':8,'ab':8}
def geom(v):
    if v=='p1': R,C,d=Z,Y,X
    if v=='fr': R,C,d=Z,X+CX,-Y
    if v=='bk': R,C,d=Z,S_FB-(X+CX),Y
    if v=='ab': R,C,d=R0+(Y-Y0)*KY,CB+X,Z
    R,C,d=np.broadcast_arrays(R,C,d)
    return np.clip(np.round(R),0,643).astype(int)*2576+np.clip(np.round(C),0,2575).astype(int), d
def refit(occ,v):
    pix,d=geom(v)
    near=np.full(644*2576,-1e9); np.maximum.at(near,pix[occ],d[occ]); near=near.reshape(644,2576)
    sel=(near>-1e8)&nd.binary_erosion(M,iterations=2)
    if v=='ab': sel&=(D<200)   # solo caparazón y barriga: las patas de abajo están en otra postura
    g=D[sel]; h=near[sel]; keep=np.ones(len(g),bool)
    for it in range(8):
        a,b=np.polyfit(g[keep],h[keep],1); e=h-(a*g+b); s=np.std(e[keep]); keep=np.abs(e)<1.2*s
    print(v,'ajuste a=%.3f b=%.1f'%(a,b)); return a,b
def tallar(occ,v,ab,lim=None):
    a,b=ab[0],ab[1]; pix,d=geom(v)
    sup=(a*D+b).ravel()[pix]
    if len(ab)>2: sup=sup+ab[2]*np.broadcast_to(Y,sup.shape)
    cut=d>sup+TOL[v]
    if lim is not None: cut&=lim
    if v=='p1':
        cut&=~COLA.ravel()[pix]   # la cola está en el plano medio aunque salga oscura
        far=((D<120)&(D>20)&~COLA).ravel()[pix]&(Z>(440 if SOLO_CERCANAS else BARRIGA-5))
        cut|=far&(X>-4)
    return occ&~cut
occ=tallar(occ,'p1',A1,Z<440)   # por debajo, los muslos: el gris de las patas traseras no casa
pos=occ&(X>0); occ=pos|pos[:,:,::-1]
print('simetria',occ.sum())
F={}
for v in ['fr','bk']+(['ab'] if USAR_ABAJO else []): F[v]=refit(occ,v)
occ=tallar(occ,'fr',F['fr'],Z<BARRIGA); occ=tallar(occ,'bk',F['bk'],Z<BARRIGA)
if USAR_ABAJO:
    # la vista de abajo: solo la cara inferior del caparazón y la barriga (no las patas, que en
    # esa vista están abiertas hacia fuera) y solo por encima de la barriga
    pix,d=geom('ab')
    cut=(d>(F['ab'][0]*D+F['ab'][1]).ravel()[pix]+TOL['ab'])&(D<200).ravel()[pix]&(Z<435)&(Y>480)
    occ&=~cut
print('profundidad',occ.sum())
occ=redondear(occ, Zs>=BARRIGA-4, 1.1); occ=redondear(occ, (Zs>=436)&(Zs<BARRIGA-4), 1.0, 4)
lab,n=nd.label(occ); sz=nd.sum(occ,lab,range(1,n+1)); occ=np.isin(lab,1+np.where(sz>300)[0])
np.save(SALIDA+'/occ.npy',occ)
# --- malla
ESC=0.0042; Y_REF=640.0; SUELO=560.0
def malla(vol, sigma, objetivo, nivel=0.5):
    f=nd.gaussian_filter(vol.astype(float),sigma)
    v,fc,_,_=measure.marching_cubes(np.pad(f,1),nivel); v-=1
    zz=Zs[0]+v[:,0]*V; yy=Ys[0]+v[:,1]*V; xx=Xs[0]+v[:,2]*V
    m=trimesh.Trimesh(np.c_[xx*ESC,(yy-Y_REF)*ESC,(SUELO-zz)*ESC],fc,process=True)
    trimesh.smoothing.filter_taubin(m,lamb=0.5,nu=-0.53,iterations=12)
    r=1-objetivo/len(m.faces)
    if r>0:
        vv,ff=fs.simplify(m.vertices.astype(np.float32),m.faces.astype(np.int32),target_reduction=r)
        m=trimesh.Trimesh(vv,ff,process=True)
    parts=[p for p in m.split(only_watertight=False) if len(p.faces)>40]
    m=trimesh.util.concatenate(parts); trimesh.repair.fix_normals(m)
    print('tris',len(m.faces),'verts',len(m.vertices),'piezas',len(parts)); return m
m=malla(occ,1.3,36000)
json.dump({'cuerpo':{'v':np.round(m.vertices*1000).astype(int).ravel().tolist(),'f':m.faces.ravel().tolist()}},open(SALIDA+'/malla.json','w'))
q=m.copy(); q.vertices=np.c_[m.vertices[:,0],m.vertices[:,2],-m.vertices[:,1]]; q.export(SALIDA+'/prev.glb')
