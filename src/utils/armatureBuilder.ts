import * as THREE from 'three';
import { createSkeletonBones, type HumanRig, type RigBone } from '../human/humanRig';
import { fillMissingBoneTracks } from '../human/animateQuadruped';
import { computeVoxelHeatSkinWeights, type SkinMethod } from './voxelSkinning';

export interface ScriptBoneSpec {
  name: string;
  parent?: string | null;
  head: [number, number, number];
  tail: [number, number, number];
  roll?: number;
}

export interface ScriptArmatureSpec {
  name: string;
  bones: ScriptBoneSpec[];
  location?: [number, number, number];
}

/** Mapa de grupos de vértices estilo Blender: nombre_hueso -> [[vertIdx, peso], ...] */
export type ScriptVertexWeightMap = Record<string, Array<[number, number]>>;

export interface ScriptAnimationTrackSpec {
  bone: string;
  times: number[];
  rotationsEuler?: Array<[number, number, number]>;
  eulerOrder?: THREE.EulerOrder;
  rotationsQuat?: Array<[number, number, number, number]>;
  positions?: Array<[number, number, number]>;
  /** Si true (defecto), las posiciones son desplazamientos locales sumados a bindPosition. */
  positionsRelative?: boolean;
}

export interface ScriptAnimationClipSpec {
  name: string;
  duration?: number;
  fps?: number;
  tracks: ScriptAnimationTrackSpec[];
}

export interface BuiltArmatureResult {
  rootBone: THREE.Bone;
  bones: THREE.Bone[];
  skeleton: THREE.Skeleton;
  rig: HumanRig;
  boneIndexByName: Map<string, number>;
}

function toThreePoint(p: [number, number, number], isZUp: boolean): [number, number, number] {
  return isZUp ? [p[0], p[2], -p[1]] : [p[0], p[1], p[2]];
}

function topologicallySortBones(bones: RigBone[]): RigBone[] {
  const byName = new Map(bones.map((b) => [b.name, b]));
  const visited = new Set<string>();
  const visiting = new Set<string>();
  const out: RigBone[] = [];

  const visit = (b: RigBone) => {
    if (visited.has(b.name)) return;
    if (visiting.has(b.name)) {
      // Romper posible ciclo si un script malforma jerarquías
      visited.add(b.name);
      out.push({ ...b, parent: null });
      return;
    }
    visiting.add(b.name);
    if (b.parent && byName.has(b.parent)) {
      visit(byName.get(b.parent)!);
    }
    visiting.delete(b.name);
    visited.add(b.name);
    out.push(b);
  };

  for (const b of bones) visit(b);
  return out;
}

/**
 * Construye un Skeleton real de Three.js a partir de una especificación de script Python/Blender.
 */
export function buildThreeSkeletonFromSpec(
  spec: ScriptArmatureSpec,
  isZUp: boolean
): BuiltArmatureResult {
  const loc = spec.location ?? [0, 0, 0];
  let rigBones: RigBone[] = spec.bones.map((b) => ({
    name: b.name,
    parent: b.parent ?? null,
    head: toThreePoint(
      [b.head[0] + loc[0], b.head[1] + loc[1], b.head[2] + loc[2]],
      isZUp
    ),
    tail: toThreePoint(
      [b.tail[0] + loc[0], b.tail[1] + loc[1], b.tail[2] + loc[2]],
      isZUp
    ),
  }));

  if (rigBones.length === 0) {
    const loc3 = toThreePoint(loc, isZUp);
    rigBones = [
      {
        name: `${spec.name || 'Armature'}_Root`,
        parent: null,
        head: loc3,
        tail: [loc3[0], loc3[1] + 0.25, loc3[2]],
      },
    ];
  }

  rigBones = topologicallySortBones(rigBones);

  // Si hay múltiples huesos sin padre, añadir una raíz común para que rootBone contenga a todos
  const rootless = rigBones.filter((b) => !b.parent);
  if (rootless.length > 1) {
    const firstHead = rootless[0].head;
    const rootName = rigBones.some((b) => b.name === 'Root')
      ? `${spec.name || 'Armature'}_Root`
      : 'Root';
    const rootEntry: RigBone = {
      name: rootName,
      parent: null,
      head: [firstHead[0], firstHead[1], firstHead[2]],
      tail: [firstHead[0], firstHead[1] + 0.1, firstHead[2]],
    };
    rigBones = [
      rootEntry,
      ...rigBones.map((b) => (!b.parent ? { ...b, parent: rootName } : b)),
    ];
  }

  const rig: HumanRig = { bones: rigBones };
  const { root: rootBone, bones } = createSkeletonBones(rig);
  rootBone.updateMatrixWorld(true);
  const skeleton = new THREE.Skeleton(bones);
  skeleton.calculateInverses();

  const boneIndexByName = new Map<string, number>();
  rig.bones.forEach((b, idx) => boneIndexByName.set(b.name, idx));

  return { rootBone, bones, skeleton, rig, boneIndexByName };
}

function computeDistanceSkinFallback(
  positions: Float32Array,
  bones: RigBone[]
): { index: Uint16Array; weight: Float32Array } {
  const vCount = Math.floor(positions.length / 3);
  const outIdx = new Uint16Array(vCount * 4);
  const outW = new Float32Array(vCount * 4);
  const B = bones.length;
  if (B === 0) return { index: outIdx, weight: outW };

  for (let v = 0; v < vCount; v++) {
    const px = positions[v * 3];
    const py = positions[v * 3 + 1];
    const pz = positions[v * 3 + 2];

    const bestI = [-1, -1, -1, -1];
    const bestD = [Infinity, Infinity, Infinity, Infinity];
    for (let b = 0; b < B; b++) {
      const bone = bones[b];
      const vx = bone.tail[0] - bone.head[0];
      const vy = bone.tail[1] - bone.head[1];
      const vz = bone.tail[2] - bone.head[2];
      const len2 = vx * vx + vy * vy + vz * vz;
      let t = 0;
      if (len2 > 1e-12) {
        t = ((px - bone.head[0]) * vx + (py - bone.head[1]) * vy + (pz - bone.head[2]) * vz) / len2;
        if (t < 0) t = 0;
        else if (t > 1) t = 1;
      }
      const dx = bone.head[0] + vx * t - px;
      const dy = bone.head[1] + vy * t - py;
      const dz = bone.head[2] + vz * t - pz;
      const d2 = dx * dx + dy * dy + dz * dz;
      for (let k = 0; k < 4; k++) {
        if (d2 < bestD[k]) {
          for (let m = 3; m > k; m--) {
            bestD[m] = bestD[m - 1];
            bestI[m] = bestI[m - 1];
          }
          bestD[k] = d2;
          bestI[k] = b;
          break;
        }
      }
    }

    let sum = 0;
    const wRaw = [0, 0, 0, 0];
    for (let k = 0; k < 4; k++) {
      if (bestI[k] < 0) continue;
      const w = 1 / Math.pow(Math.max(bestD[k], 1e-8), 1.75);
      wRaw[k] = w;
      sum += w;
    }
    const off = v * 4;
    if (sum <= 0) {
      outW[off] = 1;
      continue;
    }
    for (let k = 0; k < 4; k++) {
      outIdx[off + k] = bestI[k] >= 0 ? bestI[k] : 0;
      outW[off + k] = wRaw[k] / sum;
    }
  }

  return { index: outIdx, weight: outW };
}

/**
 * Convierte un Mesh en SkinnedMesh enlazado a un Skeleton real usando Voxel Heat Diffusion,
 * distancia o pesos explícitos de vertex_groups.
 */
export function bindMeshToArmature(
  mesh: THREE.Mesh,
  skeleton: THREE.Skeleton,
  rig: HumanRig,
  options: {
    method?: SkinMethod;
    vertexGroups?: ScriptVertexWeightMap;
    gridResolution?: number;
    iterations?: number;
    bakeMeshMatrix?: boolean;
  } = {}
): THREE.SkinnedMesh {
  const geo = mesh.geometry.clone();
  mesh.updateMatrix();
  if (options.bakeMeshMatrix !== false) {
    const isIdentity = mesh.matrix.equals(new THREE.Matrix4());
    if (!isIdentity) {
      geo.applyMatrix4(mesh.matrix);
    }
  }
  geo.computeBoundingBox();
  geo.computeBoundingSphere();

  const posAttr = geo.getAttribute('position');
  const vCount = posAttr ? posAttr.count : 0;
  const posArr = posAttr
    ? posAttr.array instanceof Float32Array
      ? posAttr.array
      : Float32Array.from(posAttr.array as ArrayLike<number>)
    : new Float32Array(0);

  const method = options.method ?? 'voxel_heat';
  let skin: { index: Uint16Array; weight: Float32Array } | null = null;

  // Combinar vertex_groups explícitos si existen pesos mapeados a huesos del rig
  const boneIndex = new Map<string, number>();
  rig.bones.forEach((b, i) => boneIndex.set(b.name, i));

  let hasMappedGroups = false;
  const perVertexPairs: Array<Array<[number, number]>> = Array.from({ length: vCount }, () => []);
  if (options.vertexGroups) {
    for (const [grpName, entries] of Object.entries(options.vertexGroups)) {
      const bIdx = boneIndex.get(grpName);
      if (bIdx === undefined || !entries) continue;
      for (const [vi, w] of entries) {
        if (vi >= 0 && vi < vCount && w > 1e-5) {
          perVertexPairs[vi].push([bIdx, w]);
          hasMappedGroups = true;
        }
      }
    }
  }

  const autoSkin =
    method === 'distance'
      ? computeDistanceSkinFallback(posArr, rig.bones)
      : computeVoxelHeatSkinWeights(geo, rig, {
          gridResolution: options.gridResolution ?? 44,
          iterations: options.iterations ?? 40,
        });

  if (hasMappedGroups) {
    const idxOut = new Uint16Array(vCount * 4);
    const wOut = new Float32Array(vCount * 4);
    for (let v = 0; v < vCount; v++) {
      const pairs = perVertexPairs[v];
      if (pairs.length === 0) {
        for (let k = 0; k < 4; k++) {
          idxOut[v * 4 + k] = autoSkin.index[v * 4 + k];
          wOut[v * 4 + k] = autoSkin.weight[v * 4 + k];
        }
        continue;
      }
      pairs.sort((a, b) => b[1] - a[1]);
      const top = pairs.slice(0, 4);
      const sum = top.reduce((s, [, w]) => s + w, 0);
      for (let k = 0; k < top.length; k++) {
        idxOut[v * 4 + k] = top[k][0];
        wOut[v * 4 + k] = sum > 0 ? top[k][1] / sum : k === 0 ? 1 : 0;
      }
    }
    skin = { index: idxOut, weight: wOut };
  } else {
    skin = autoSkin;
  }

  geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skin.index, 4));
  geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skin.weight, 4));

  const skinned = new THREE.SkinnedMesh(geo, mesh.material);
  skinned.name = mesh.name;
  skinned.castShadow = mesh.castShadow;
  skinned.receiveShadow = mesh.receiveShadow;
  skinned.visible = mesh.visible;
  skinned.userData = { ...mesh.userData };

  if (options.bakeMeshMatrix === false) {
    skinned.position.copy(mesh.position);
    skinned.quaternion.copy(mesh.quaternion);
    skinned.scale.copy(mesh.scale);
  }
  skinned.updateMatrixWorld(true);
  skinned.bind(skeleton, new THREE.Matrix4());
  return skinned;
}

/**
 * Convierte definiciones de clips de animación desde scripts Python a THREE.AnimationClip
 * rellenando pistas faltantes para exportación GLB estable.
 */
export function buildAnimationClipsFromSpec(
  clips: ScriptAnimationClipSpec[],
  rig: HumanRig,
  isZUp: boolean
): THREE.AnimationClip[] {
  const bindPosByBone = new Map<string, [number, number, number]>();
  const boneByName = new Map(rig.bones.map((b) => [b.name, b]));
  for (const b of rig.bones) {
    if (b.parent && boneByName.has(b.parent)) {
      const p = boneByName.get(b.parent)!;
      bindPosByBone.set(b.name, [
        b.head[0] - p.head[0],
        b.head[1] - p.head[1],
        b.head[2] - p.head[2],
      ]);
    } else {
      bindPosByBone.set(b.name, [b.head[0], b.head[1], b.head[2]]);
    }
  }

  const outClips: THREE.AnimationClip[] = [];
  const euler = new THREE.Euler();
  const q = new THREE.Quaternion();

  for (const cSpec of clips) {
    const kfTracks: THREE.KeyframeTrack[] = [];
    for (const tr of cSpec.tracks) {
      if (!tr.times || tr.times.length === 0) continue;

      if (tr.rotationsQuat && tr.rotationsQuat.length > 0) {
        const vals: number[] = [];
        for (const [qx, qy, qz, qw] of tr.rotationsQuat) {
          if (isZUp) {
            vals.push(qx, qz, -qy, qw);
          } else {
            vals.push(qx, qy, qz, qw);
          }
        }
        kfTracks.push(new THREE.QuaternionKeyframeTrack(`${tr.bone}.quaternion`, tr.times, vals));
      } else if (tr.rotationsEuler && tr.rotationsEuler.length > 0) {
        const vals: number[] = [];
        for (const [rx, ry, rz] of tr.rotationsEuler) {
          if (isZUp) {
            euler.set(rx, rz, -ry, 'YZX');
          } else {
            euler.set(rx, ry, rz, tr.eulerOrder ?? 'XYZ');
          }
          q.setFromEuler(euler);
          vals.push(q.x, q.y, q.z, q.w);
        }
        kfTracks.push(new THREE.QuaternionKeyframeTrack(`${tr.bone}.quaternion`, tr.times, vals));
      }

      if (tr.positions && tr.positions.length > 0) {
        const bind = bindPosByBone.get(tr.bone) ?? [0, 0, 0];
        const rel = tr.positionsRelative !== false;
        const vals: number[] = [];
        for (const p of tr.positions) {
          const p3 = toThreePoint(p, isZUp);
          vals.push(
            rel ? bind[0] + p3[0] : p3[0],
            rel ? bind[1] + p3[1] : p3[1],
            rel ? bind[2] + p3[2] : p3[2]
          );
        }
        kfTracks.push(new THREE.VectorKeyframeTrack(`${tr.bone}.position`, tr.times, vals));
      }
    }

    const duration =
      cSpec.duration && cSpec.duration > 0 ? cSpec.duration : -1;
    outClips.push(new THREE.AnimationClip(cSpec.name || 'Action', duration, kfTracks));
  }

  fillMissingBoneTracks(
    outClips,
    rig.bones.map((b) => b.name)
  );
  return outClips;
}
