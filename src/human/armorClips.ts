import * as THREE from 'three';
import datos from './armorClips.json';
import type { HumanRig } from './humanRig';

/**
 * Las 50 animaciones de Armaduras-glb (idle, walk, run, golpes de espada, daga, lanza, hacha,
 * volteretas, ataques definitivos...) pasadas al esqueleto humanoide de 19 huesos de la app.
 *
 * Los datos (armorClips.json) salen de `scripts/armaduras_a_app.py`: para cada hueso, su giro
 * local (el de la articulación de la armadura en el mundo respecto a su reposo, menos el de su
 * padre). Como los huesos de la app no tienen giro en reposo, valen para cualquier personaje.
 * La subida y bajada de la cadera viene dividida por el largo de pierna de la armadura y aquí
 * se multiplica por el del personaje.
 *
 * Los nombres llevan delante "armadura_" para no confundirse con los 11 clips propios de la app
 * (Idle, Walk, Hit...).
 */
interface ClipArmadura {
  nombre: string;
  t: number[];
  q: Record<string, number[]>;
  cadera?: number[];
}

export const PREFIJO_ARMADURA = 'armadura_';

export const NOMBRES_ARMADURA: string[] = (datos.clips as ClipArmadura[]).map(
  (c) => PREFIJO_ARMADURA + c.nombre
);

export function createArmorAnimationClips(rig: HumanRig): THREE.AnimationClip[] {
  const hueso = new Map(rig.bones.map((b) => [b.name, b]));
  const hips = hueso.get('Hips');
  if (!hips) return [];
  const largo = (a: string, b: string) => {
    const p = hueso.get(a)?.head;
    const q = hueso.get(b)?.head;
    return p && q ? Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]) : 0;
  };
  // largo de pierna: muslo + espinilla (como en pasar_animaciones.py)
  const pierna = largo('LeftUpLeg', 'LeftLeg') + largo('LeftLeg', 'LeftFoot');
  const base = hips.head;

  return (datos.clips as ClipArmadura[]).map((c) => {
    const tiempos = Float32Array.from(c.t);
    const pistas: THREE.KeyframeTrack[] = [];
    for (const [nombreHueso, valores] of Object.entries(c.q)) {
      if (!hueso.has(nombreHueso)) continue;
      pistas.push(new THREE.QuaternionKeyframeTrack(`${nombreHueso}.quaternion`, tiempos, valores));
    }
    if (c.cadera && pierna > 0) {
      const pos = new Float32Array(c.cadera.length);
      for (let i = 0; i < c.cadera.length; i += 3) {
        pos[i] = base[0] + c.cadera[i] * pierna;
        pos[i + 1] = base[1] + c.cadera[i + 1] * pierna;
        pos[i + 2] = base[2] + c.cadera[i + 2] * pierna;
      }
      pistas.push(new THREE.VectorKeyframeTrack('Hips.position', tiempos, pos));
    }
    const dur = c.t.length ? c.t[c.t.length - 1] : 0;
    return new THREE.AnimationClip(PREFIJO_ARMADURA + c.nombre, dur, pistas);
  });
}
