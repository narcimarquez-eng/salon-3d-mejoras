// Aligera un .glb con esqueleto y animaciones (p. ej. el del panel "Humano desde imágenes" en
// Completo) sin bajar la textura: reduce triángulos con meshoptimizer, pasa la imagen a JPEG y,
// con un cuarto argumento "draco", comprime la geometría con Draco.
// Los niveles High/Medium/Low del panel bajan también la textura (a 384/256/128 px) y el modelo
// queda borroso; esto conserva la foto entera.
// Uso (desde la raíz del repo):
//   node .claude/skills/salon3d-glb/scripts/aligerar_animado.mjs entrada.glb salida.glb [proporción=0.25] [draco]
import { NodeIO } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { weld, simplify, prune, dedup, draco } from '@gltf-transform/functions';
import { MeshoptSimplifier } from 'meshoptimizer';
import draco3d from 'draco3d';
import { spawnSync } from 'child_process';
import fs from 'fs';
import os from 'os';
import path from 'path';

const [, , ent, sal, ratioArg, conDraco] = process.argv;
const ratio = Number(ratioArg || 0.25);
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'draco3d.encoder': await draco3d.createEncoderModule(),
  'draco3d.decoder': await draco3d.createDecoderModule(),
});
const d = await io.read(ent);
const contar = () => {
  let t = 0;
  for (const m of d.getRoot().listMeshes())
    for (const p of m.listPrimitives())
      t += (p.getIndices() ? p.getIndices().getCount() : p.getAttribute('POSITION').getCount()) / 3;
  return t;
};
const antes = contar();
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aligerar-'));
for (const t of d.getRoot().listTextures()) {
  if (t.getMimeType() !== 'image/png') continue;
  fs.writeFileSync(path.join(tmp, 't.png'), t.getImage());
  const r = spawnSync('python3', ['-c', `from PIL import Image; im=Image.open('${tmp}/t.png'); ok=im.mode!='RGBA' or im.getchannel('A').getextrema()[0]==255; im.convert('RGB').save('${tmp}/t.jpg', quality=88) if ok else None; print(ok)`]);
  if (r.status) throw new Error(r.stderr.toString());
  if (r.stdout.toString().trim() === 'True') {
    t.setImage(fs.readFileSync(path.join(tmp, 't.jpg')));
    t.setMimeType('image/jpeg');
  }
}
await MeshoptSimplifier.ready;
const tareas = [dedup(), weld(), simplify({ simplifier: MeshoptSimplifier, ratio, error: 0.004 }), prune()];
if (conDraco) tareas.push(draco({ method: 'edgebreaker' }));
await d.transform(...tareas);
await io.write(sal, d);
console.log(`${sal}: ${(fs.statSync(sal).size / 1e6).toFixed(2)} MB, triángulos ${antes} -> ${contar()}, animaciones ${d.getRoot().listAnimations().length}`);
