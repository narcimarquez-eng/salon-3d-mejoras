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
 * Además, cada tramo del brazo (brazo y antebrazo) se gira en su pose de reposo hasta apuntar
 * como el de la armadura (en las armaduras los brazos salen unos 37° del cuerpo): así los brazos,
 * y lo que lleve la mano, se mueven igual que en Armaduras-glb y no se meten en el cuerpo. Es el
 * mismo cálculo que `pasar_animaciones.py` con IGUALAR=1.
 *
 * Los nombres llevan delante "armadura_" para no confundirse con los 11 clips propios de la app
 * (Idle, Walk, Hit...).
 */
type V3 = [number, number, number];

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

// Giro de reposo de cada tramo del brazo: lleva la dirección del personaje a la de la armadura
function correccionesBrazos(hueso: Map<string, { head: V3 }>): Map<string, THREE.Quaternion> {
  const reposo = (datos as unknown as { reposo?: Record<string, V3> }).reposo;
  const out = new Map<string, THREE.Quaternion>();
  if (!reposo) return out;
  const dir = (a?: V3, b?: V3) =>
    a && b ? new THREE.Vector3(b[0] - a[0], b[1] - a[1], b[2] - a[2]).normalize() : null;
  for (const [lado, L] of [['Right', 'R'], ['Left', 'L']] as const) {
    const brazo = dir(hueso.get(lado + 'Arm')?.head, hueso.get(lado + 'ForeArm')?.head);
    const ante = dir(hueso.get(lado + 'ForeArm')?.head, hueso.get(lado + 'Hand')?.head);
    const brazoA = dir(reposo['Shoulder_' + L], reposo['Elbow_' + L]);
    const anteA = dir(reposo['Elbow_' + L], reposo['Wrist_' + L]);
    if (!brazo || !ante || !brazoA || !anteA || brazo.lengthSq() < 0.5 || ante.lengthSq() < 0.5) continue;
    out.set(lado + 'Arm', new THREE.Quaternion().setFromUnitVectors(brazo, brazoA));
    out.set(lado + 'ForeArm', new THREE.Quaternion().setFromUnitVectors(ante, anteA));
  }
  return out;
}

export function createArmorAnimationClips(rig: HumanRig): THREE.AnimationClip[] {
  const hueso = new Map(rig.bones.map((b) => [b.name, b]));
  const hips = hueso.get('Hips');
  if (!hips) return [];
  const corr = correccionesBrazos(hueso);
  const q = new THREE.Quaternion();
  const qa = new THREE.Quaternion();
  // giro local nuevo de cada hueso del brazo: el del padre se corrige con su propio giro de
  // reposo (local' = C_padre⁻¹ · local · C_hueso); la mano sigue al antebrazo
  const corregir = (nombre: string, valores: number[]): number[] => {
    const lado = nombre.startsWith('Left') ? 'Left' : 'Right';
    const parte = nombre.slice(lado.length);
    const cPropio =
      parte === 'Arm' ? corr.get(lado + 'Arm') : parte === 'ForeArm' || parte === 'Hand' ? corr.get(lado + 'ForeArm') : undefined;
    const cPadre =
      parte === 'ForeArm' ? corr.get(lado + 'Arm') : parte === 'Hand' ? corr.get(lado + 'ForeArm') : undefined;
    if (!cPropio && !cPadre) return valores;
    const out = valores.slice();
    for (let i = 0; i < out.length; i += 4) {
      q.set(out[i], out[i + 1], out[i + 2], out[i + 3]);
      if (cPadre) q.premultiply(qa.copy(cPadre).invert());
      if (cPropio) q.multiply(cPropio);
      out[i] = q.x; out[i + 1] = q.y; out[i + 2] = q.z; out[i + 3] = q.w;
    }
    return out;
  };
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
      pistas.push(new THREE.QuaternionKeyframeTrack(`${nombreHueso}.quaternion`, tiempos, corregir(nombreHueso, valores)));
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
