"""Pasa a JPEG las imágenes PNG opacas de un GLB (la exportación guarda como PNG las texturas
con UV propias: la corteza del tronco pasó de 1,77 a 0,94 MB). Uso: png_a_jpg_glb.py entrada.glb salida.glb"""
import json,struct,io,sys
from PIL import Image
src,dst=sys.argv[1],sys.argv[2]
b=open(src,'rb').read()
L=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+L])
off=20+L; BL=struct.unpack('<I',b[off:off+4])[0]; bin_=b[off+8:off+8+BL]
nuevos=[]
for i,bv in enumerate(j['bufferViews']):
    data=bin_[bv.get('byteOffset',0):bv.get('byteOffset',0)+bv['byteLength']]
    for im in j.get('images',[]):
        if im.get('bufferView')==i and im.get('mimeType')=='image/png':
            img=Image.open(io.BytesIO(data))
            if img.mode in ('RGBA','LA') and min(img.getchannel('A').getextrema())<250: continue
            o=io.BytesIO(); img.convert('RGB').save(o,'JPEG',quality=90); data=o.getvalue(); im['mimeType']='image/jpeg'
    nuevos.append(data)
out=b''
for bv,data in zip(j['bufferViews'],nuevos):
    while len(out)%4: out+=b'\0'
    bv['byteOffset']=len(out); bv['byteLength']=len(data); out+=data
while len(out)%4: out+=b'\0'
j['buffers'][0]['byteLength']=len(out)
js=json.dumps(j,separators=(',',':')).encode()
while len(js)%4: js+=b' '
glb=struct.pack('<III',0x46546C67,2,12+8+len(js)+8+len(out))+struct.pack('<II',len(js),0x4E4F534A)+js+struct.pack('<II',len(out),0x004E4942)+out
open(dst,'wb').write(glb); print(len(glb))
