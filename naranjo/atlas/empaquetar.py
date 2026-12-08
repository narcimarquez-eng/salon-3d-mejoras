# Empaqueta los spr_*.png en naranjo_atlas.png (1024 px, PNG de paleta con alfa) e imprime los UV
# que van en la tabla UV de naranjo/naranjo.py. Copia el resultado a public/assets/naranjo/.
import json
from PIL import Image, ImageFilter
import numpy as np
S=1024; PAD=6
plan=[('A',400),('C',380),('B',320),('D',400),('Bc',320),('G',290),('E',210),('F',200),('s1',180),('s3',180),('s5',180),('s7',170),('t2',170)]
atlas=Image.new('RGBA',(S,S),(0,0,0,0))
rects={}; items=[]
for name,w in plan:
    im=Image.open(f'spr_{name}.png'); h=round(im.height*w/im.width); items.append((name,im.resize((w,h),Image.LANCZOS)))
items.sort(key=lambda t:-t[1].height)
shelves=[]  # [y, h, xlibre]
UW=S-70
for name,im in items:
    w,h=im.size; sh=None
    for s_ in shelves:
        if s_[2]+w+PAD<=UW and h<=s_[1]: sh=s_; break
    if sh is None:
        ny=PAD if not shelves else shelves[-1][0]+shelves[-1][1]+PAD
        sh=[ny,h,PAD]; shelves.append(sh)
    x,y=sh[2],sh[0]; atlas.alpha_composite(im,(x,y)); rects[name]=[x,y,x+w,y+h,w/h]; sh[2]+=w+PAD
y=shelves[-1][0]; rowh=shelves[-1][1]
print('alto usado', y+rowh)
# corteza: franja central opaca del tronco tr4, en la columna derecha
tr=Image.open('spr_tr4.png'); W,H=tr.size
bark=tr.crop((int(W*0.33),int(H*0.08),int(W*0.62),int(H*0.85))).convert('RGB')
bw=60; bh=S-2*PAD
bark=bark.resize((bw,bh),Image.LANCZOS)
bx=S-bw-PAD; atlas.paste(bark,(bx,PAD)); rects['bark']=[bx+2,PAD+2,bx+bw-2,PAD+bh-2,0]
# rellenar el color de los píxeles transparentes con el de sus vecinos (sin halo en mipmaps)
arr=np.asarray(atlas).astype(np.float32); a=arr[...,3:4]/255.
rgb=arr[...,:3]*a; w=a.copy()
acc=rgb.copy(); wacc=w.copy()
im_rgb=Image.fromarray(np.clip(rgb,0,255).astype(np.uint8)); im_w=Image.fromarray((w[...,0]*255).astype(np.uint8))
for r in [2,4,8,16,32]:
    br=np.asarray(im_rgb.filter(ImageFilter.BoxBlur(r))).astype(np.float32)
    bw_=np.asarray(im_w.filter(ImageFilter.BoxBlur(r))).astype(np.float32)[...,None]/255.
    fill=np.where(bw_>1e-3, br/np.maximum(bw_,1e-3), 0)
    need=(wacc<0.5)
    acc=np.where(need, fill, acc); wacc=np.where(need&(bw_>1e-3),1.0,wacc)
outrgb=np.where(a>0.5, arr[...,:3], acc)
final=np.dstack([np.clip(outrgb,0,255), arr[...,3]]).astype(np.uint8)
img=Image.fromarray(final,'RGBA')
img.save('naranjo_atlas_full.png')
q=img.quantize(colors=256, method=Image.FASTOCTREE, dither=Image.NONE)
q.save('naranjo_atlas.png', optimize=True)
uv={k:[round(v[0]/S,4),round(1-v[3]/S,4),round(v[2]/S,4),round(1-v[1]/S,4),round(v[4],3)] for k,v in rects.items()}
json.dump(uv,open('uv.json','w'))
print(uv)
