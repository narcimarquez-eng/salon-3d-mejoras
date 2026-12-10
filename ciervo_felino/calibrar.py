"""Calibra el gris de cada mapa de profundidad contra las otras vistas (imprime a, b de x = a*gris + b).
Uso: python3 calibrar.py ciervo_felino/fotos"""
import sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
D=np.asarray(Image.open(sys.argv[1]+'/profundidad.jpg').convert('L')).astype(float)
H=np.asarray(Image.open(sys.argv[1]+'/hoja.jpg').convert('RGB')).astype(float)
MET=np.asarray(Image.open(sys.argv[1]+'/metalico.jpg').convert('L')).astype(float)
M=D>20
CX=214.5; S_PERF=2143; S_FB=2146; CT=2357.5
# voxel grid in px units (profile scale); step V
V=2
Ys=np.arange(425,1066,V); Zs=np.arange(84,554,V); Xs=np.arange(-165,166,V)
def samp(mask, rows, cols):
    r=np.clip(np.round(rows).astype(int),0,mask.shape[0]-1); c=np.clip(np.round(cols).astype(int),0,mask.shape[1]-1)
    return mask[r,c]
K=0.77; R0=50.0
B=M&(MET<100)
er=nd.binary_erosion(B,iterations=3)
def fit(pairs,name):
    p=np.array(pairs); a,b=np.polyfit(p[:,0],p[:,1],1)
    r=np.corrcoef(p[:,0],p[:,1])[0,1]; print(name,'a=%.3f b=%.1f r=%.2f n=%d'%(a,b,r,len(p))); return a,b
# --- profile p1: columns of torso
pairs=[]
for y in range(560,950,4):
    col=er[:,y]; rows=np.where(col[200:420])[0]+200
    if len(rows)<20: continue
    r_top=rows.min()
    trow=int(round(R0+(y-435)*K)); cs=np.where(B[trow,2222:2494])[0]
    if len(cs)==0: continue
    W=(cs.max()-cs.min())/2/K
    gmax=np.percentile(D[rows,y],95)
    pairs.append((D[r_top,y],0.0)); pairs.append((gmax,W))
a1=fit(pairs,'p1')
pairs=[]
for y in range(560,950,4):
    c=S_PERF-y
    col=er[:,c]; rows=np.where(col[200:420])[0]+200
    if len(rows)<20: continue
    trow=int(round(R0+(y-435)*K)); cs=np.where(B[trow,2222:2494])[0]
    W=(cs.max()-cs.min())/2/K
    pairs.append((D[rows.min(),c],0.0)); pairs.append((np.percentile(D[rows,c],95),W))
a2=fit(pairs,'p2')
# --- front: per row max gray <-> min y in profile row
pairs=[]
for r in range(240,540,3):
    cs=np.where(B[r,50:380])[0]+50
    ys=np.where(B[r,425:1070])[0]+425
    if len(cs)==0 or len(ys)==0: continue
    pairs.append((np.percentile(D[r,cs],98), -ys.min()))
af=fit(pairs,'fr')
pairs=[]
for r in range(240,540,3):
    cs=np.where(B[r,1770:2090])[0]+1770
    ys=np.where(B[r,425:960])[0]+425   # sin cola
    if len(cs)==0 or len(ys)==0: continue
    pairs.append((np.percentile(D[r,cs],98), ys.max()))
ab=fit(pairs,'bk')
pairs=[]
for y in range(440,950,4):
    trow=int(round(R0+(y-435)*K)); cs=np.where(B[trow,2222:2494])[0]+2222
    rows=np.where(B[:,y])[0]
    if len(cs)==0 or len(rows)==0: continue
    pairs.append((np.percentile(D[trow,cs],98), -rows.min()))
at=fit(pairs,'tp')
import pickle; 
