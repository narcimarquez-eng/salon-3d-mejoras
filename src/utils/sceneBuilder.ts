import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import {
  booleanGeometries,
  buildSdfGeometry,
  hullGeometries,
  revolveManifold,
  scalarFieldToGeometry,
  type BooleanOp,
  type BoundingBox3,
  type SdfNode,
} from './manifoldEngine';
import {
  applyOriginSet,
  loftSections,
  loopSubdivideGeometry,
  sweepCurve,
  type OriginSetMode,
} from './proceduralGeometry';
import { unwrapGeometryUVs } from './uvUnwrapper';
import {
  bindMeshToArmature,
  buildAnimationClipsFromSpec,
  buildThreeSkeletonFromSpec,
  type BuiltArmatureResult,
  type ScriptAnimationClipSpec,
  type ScriptArmatureSpec,
  type ScriptVertexWeightMap,
} from './armatureBuilder';
import type { SkinMethod } from './voxelSkinning';
import { buildMpfbHuman, type MpfbHumanParams } from '../human/mpfbEngine';
import { bakePbrForObject, type WeatheringConfig } from './pbrBaker';
import { scatterOnSurface } from './surfaceScatter';

export interface PyodideMaterialSpec {
  name: string;
  color: [number, number, number];
  alpha: number;
  metallic: number;
  roughness: number;
  emissionColor: [number, number, number];
  emissionStrength: number;
  ior: number;
  transmission: number;
  clearcoat: number;
  texture: string;
  textureRepeat: number;
  bumpStrength: number;
  colorMap: string;
  colorMapScale: number;
}

export interface PyodideModifierSpec {
  name: string;
  type: string;
  operation?: string;
  objectName?: string | null;
  mirrorObjectName?: string | null;
  levels?: number;
  useAxis?: [boolean, boolean, boolean];
  thickness?: number;
  useFlipNormals?: boolean;
  materialOffset?: number;
  count?: number;
  useRelativeOffset?: boolean;
  relativeOffset?: [number, number, number];
  useConstantOffset?: boolean;
  constantOffset?: [number, number, number];
  hideTool?: boolean;
  creaseAngle?: number;
}

export interface PyodideMeshSpec {
  kind: 'buffers' | 'primitive' | 'procedural';
  posKey?: string;
  idxKey?: string;
  vertexCount?: number;
  triCount?: number;
  primitive?: { type: string; params: Record<string, number> };
  procedural?: Record<string, any>;
}

export interface PyodideObjectSpec {
  name: string;
  location: [number, number, number];
  rotationEuler: [number, number, number];
  scale: [number, number, number];
  color: [number, number, number, number];
  parent?: string | null;
  hidden?: boolean;
  shadeSmooth?: boolean;
  autoSmoothAngle?: number | null;
  unwrapUv?: { margin?: number; maxIterations?: number } | null;
  originOps?: Array<{ mode: OriginSetMode; anchor?: 'center' | 'bottom'; cursor?: [number, number, number] | null }>;
  skinBinding?: {
    armature: string;
    method?: SkinMethod;
    gridResolution?: number;
    iterations?: number;
  } | null;
  vertexGroups?: ScriptVertexWeightMap;
  materialNames: string[];
  modifiers: PyodideModifierSpec[];
  mesh: PyodideMeshSpec;
}

export interface PyodideHumanSpec extends MpfbHumanParams {
  location?: [number, number, number];
  rotation?: [number, number, number];
}

export interface PyodideScatterSpec {
  name: string;
  surfaceName: string;
  instanceName: string;
  count?: number;
  minDist?: number;
  maxSlopeDeg?: number;
  minHeight?: number;
  maxHeight?: number;
  alignNormal?: number;
  scaleMin?: number;
  scaleMax?: number;
  randomYaw?: boolean;
  seed?: number;
  batchMerge?: boolean;
}

export interface PyodideWeatheringSpec extends WeatheringConfig {
  targetName?: string | null;
}

export interface PyodideBakePbrSpec {
  targetName?: string | null;
  resolution?: number;
  aoSamples?: number;
  aoRadius?: number | null;
  weathering?: WeatheringConfig | null;
}

export interface PyodideSceneMeta {
  renderEngine?: string;
  materials: PyodideMaterialSpec[];
  armatures: Array<ScriptArmatureSpec & { objectName?: string }>;
  objects: PyodideObjectSpec[];
  animations: ScriptAnimationClipSpec[];
  humans?: PyodideHumanSpec[];
  scatters?: PyodideScatterSpec[];
  weathering?: PyodideWeatheringSpec[];
  bakePbr?: PyodideBakePbrSpec | null;
  autoGround?: boolean;
  env?: {
    preset?: string | null;
    envIntensity?: number | null;
    lightIntensity?: number | null;
    lightAngle?: number | null;
    shading?: string | null;
  } | null;
}

export type MaterialSetupCallback = (
  mesh: THREE.Mesh,
  matSpec: PyodideMaterialSpec | null,
  fallbackColor?: [number, number, number, number]
) => void;

export interface BuildSceneResult {
  objectsCreated: number;
  meshesCreated: number;
  verticesTotal: number;
  clips: THREE.AnimationClip[];
  logs: string[];
}

function toThreeVec(p: [number, number, number], isZUp: boolean): THREE.Vector3 {
  return isZUp ? new THREE.Vector3(p[0], p[2], -p[1]) : new THREE.Vector3(p[0], p[1], p[2]);
}

function toThreeTuple(p: [number, number, number], isZUp: boolean): [number, number, number] {
  return isZUp ? [p[0], p[2], -p[1]] : [p[0], p[1], p[2]];
}

function convertBuffersGeometry(
  posRaw: Float32Array,
  idxRaw: Uint32Array,
  isZUp: boolean
): THREE.BufferGeometry {
  const vCount = Math.floor(posRaw.length / 3);
  const pos = new Float32Array(vCount * 3);
  if (isZUp) {
    for (let i = 0; i < vCount; i++) {
      pos[i * 3] = posRaw[i * 3];
      pos[i * 3 + 1] = posRaw[i * 3 + 2];
      pos[i * 3 + 2] = -posRaw[i * 3 + 1];
    }
  } else {
    pos.set(posRaw);
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  if (idxRaw.length >= 3) {
    geo.setIndex(new THREE.BufferAttribute(new Uint32Array(idxRaw), 1));
  }
  geo.computeVertexNormals();
  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}

function buildPrimitiveGeometry(type: string, params: Record<string, number>, isZUp: boolean): THREE.BufferGeometry {
  let geo: THREE.BufferGeometry;
  switch (type) {
    case 'cube': {
      const s = params.size ?? 2.0;
      geo = new THREE.BoxGeometry(s, s, s);
      break;
    }
    case 'uv_sphere': {
      const r = params.radius ?? 1.0;
      const seg = Math.max(6, Math.round(params.segments ?? 24));
      const rings = Math.max(4, Math.round(params.ring_count ?? 16));
      geo = new THREE.SphereGeometry(r, seg, rings);
      break;
    }
    case 'ico_sphere': {
      const r = params.radius ?? 1.0;
      const detail = Math.max(0, Math.min(5, Math.round(params.subdivisions ?? 2)));
      geo = new THREE.IcosahedronGeometry(r, detail);
      break;
    }
    case 'cylinder': {
      const r = params.radius ?? 1.0;
      const depth = params.depth ?? 2.0;
      const v = Math.max(3, Math.round(params.vertices ?? 24));
      geo = new THREE.CylinderGeometry(r, r, depth, v);
      break;
    }
    case 'cone': {
      const r1 = params.radius1 ?? 1.0;
      const r2 = params.radius2 ?? 0.0;
      const depth = params.depth ?? 2.0;
      const v = Math.max(3, Math.round(params.vertices ?? 24));
      geo = new THREE.CylinderGeometry(r2, r1, depth, v);
      break;
    }
    case 'torus': {
      const major = params.major_radius ?? 1.0;
      const minor = params.minor_radius ?? 0.25;
      const mSeg = Math.max(6, Math.round(params.major_segments ?? 32));
      const tSeg = Math.max(4, Math.round(params.minor_segments ?? 16));
      geo = new THREE.TorusGeometry(major, minor, tSeg, mSeg);
      if (isZUp) geo.rotateX(-Math.PI / 2);
      break;
    }
    case 'plane': {
      const s = params.size ?? 2.0;
      geo = new THREE.PlaneGeometry(s, s);
      if (isZUp) geo.rotateX(-Math.PI / 2);
      break;
    }
    case 'grid': {
      const s = params.size ?? 2.0;
      const sx = Math.max(1, Math.round(params.x_subdivisions ?? 16));
      const sy = Math.max(1, Math.round(params.y_subdivisions ?? 16));
      geo = new THREE.PlaneGeometry(s, s, sx, sy);
      if (isZUp) geo.rotateX(-Math.PI / 2);
      break;
    }
    case 'circle': {
      const r = params.radius ?? 1.0;
      const v = Math.max(3, Math.round(params.vertices ?? 24));
      geo = new THREE.CircleGeometry(r, v);
      if (isZUp) geo.rotateX(-Math.PI / 2);
      break;
    }
    case 'capsule': {
      const r = params.radius ?? 0.25;
      const l = params.length ?? 0.75;
      geo = new THREE.CapsuleGeometry(r, l, 8, 16);
      break;
    }
    default:
      geo = new THREE.BoxGeometry(1, 1, 1);
  }
  geo.computeVertexNormals();
  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}

async function buildProceduralGeometry(
  proc: Record<string, any>,
  buffers: Map<string, Uint8Array>,
  isZUp: boolean
): Promise<THREE.BufferGeometry> {
  const kind = String(proc.kind || '');
  if (kind === 'sdf_tree') {
    const geo = await buildSdfGeometry(
      proc.tree as SdfNode,
      proc.bounds as BoundingBox3 | undefined,
      proc.edgeLength ?? undefined
    );
    if (isZUp) geo.rotateX(-Math.PI / 2);
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
    return geo;
  }

  if (kind === 'scalar_field') {
    const key = String(proc.fieldBufferKey || '');
    const bytes = buffers.get(key);
    if (!bytes) throw new Error(`Buffer de scalar_field no encontrado: ${key}`);
    const field = new Float32Array(
      bytes.buffer,
      bytes.byteOffset,
      Math.floor(bytes.byteLength / 4)
    );
    const geo = await scalarFieldToGeometry(
      field,
      proc.dims as [number, number, number],
      proc.bounds as BoundingBox3,
      {
        isoLevel: proc.isoLevel ?? 0,
        positiveInside: Boolean(proc.positiveInside),
        edgeLength: proc.edgeLength ?? undefined,
      }
    );
    if (isZUp) geo.rotateX(-Math.PI / 2);
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
    return geo;
  }

  if (kind === 'loft') {
    const rawSections = (proc.sections as [number, number, number][][]) || [];
    const converted = rawSections.map((sec) => sec.map((p) => toThreeTuple(p, isZUp)));
    return loftSections(converted, {
      closed: proc.closed ?? true,
      capStart: proc.capStart ?? true,
      capEnd: proc.capEnd ?? true,
      resampleCount: proc.resampleCount ?? undefined,
    });
  }

  if (kind === 'sweep') {
    const prof = (proc.profile2D as [number, number][]) || [];
    const path = ((proc.pathPoints as [number, number, number][]) || []).map((p) =>
      toThreeTuple(p, isZUp)
    );
    return sweepCurve(prof, path, {
      closedPath: proc.closedPath ?? false,
      closedProfile: proc.closedProfile ?? true,
      twistEndRad: proc.twistEndRad ?? 0,
      scaleStart: proc.scaleStart ?? 1,
      scaleEnd: proc.scaleEnd ?? 1,
      scaleCurve: proc.scaleCurve ?? undefined,
      catmullRomSamples: proc.catmullRomSamples ?? undefined,
      capEnds: proc.capEnds ?? true,
    });
  }

  if (kind === 'revolve') {
    const prof = (proc.profile2D as [number, number][]) || [];
    return revolveManifold(prof, proc.segments ?? 32, proc.degrees ?? 360, {
      axis: 'y',
    });
  }

  return new THREE.BoxGeometry(1, 1, 1);
}

function mirrorGeometryAcrossAxes(
  geo: THREE.BufferGeometry,
  axisMask: [boolean, boolean, boolean]
): THREE.BufferGeometry {
  const parts: THREE.BufferGeometry[] = [geo.index ? geo.toNonIndexed() : geo.clone()];
  const scaleSigns: Array<[number, number, number]> = [[1, 1, 1]];

  const axes: Array<[number, number, number]> = [];
  if (axisMask[0]) axes.push([-1, 1, 1]);
  if (axisMask[1]) axes.push([1, -1, 1]);
  if (axisMask[2]) axes.push([1, 1, -1]);

  for (const [ax, ay, az] of axes) {
    const prev = [...scaleSigns];
    for (const [sx, sy, sz] of prev) {
      scaleSigns.push([sx * ax, sy * ay, sz * az]);
    }
  }

  for (let i = 1; i < scaleSigns.length; i++) {
    const [sx, sy, sz] = scaleSigns[i];
    const clone = parts[0].clone();
    clone.scale(sx, sy, sz);
    const det = sx * sy * sz;
    if (det < 0) {
      // Invertir orden de triángulos tras espejo con determinante negativo
      const pos = clone.getAttribute('position');
      const norm = clone.getAttribute('normal');
      const uv = clone.getAttribute('uv');
      const flipAttr = (attr: THREE.BufferAttribute | THREE.InterleavedBufferAttribute | undefined) => {
        if (!attr) return;
        const n = attr.count;
        for (let t = 0; t + 2 < n; t += 3) {
          for (let k = 0; k < attr.itemSize; k++) {
            const arr = attr.array as Float32Array;
            const i1 = (t + 1) * attr.itemSize + k;
            const i2 = (t + 2) * attr.itemSize + k;
            const tmp = arr[i1];
            arr[i1] = arr[i2];
            arr[i2] = tmp;
          }
        }
        attr.needsUpdate = true;
      };
      flipAttr(pos);
      flipAttr(norm);
      flipAttr(uv);
    }
    parts.push(clone);
  }

  const merged = mergeGeometries(parts, false);
  for (const p of parts) p.dispose();
  if (!merged) return geo;
  merged.computeVertexNormals();
  merged.computeBoundingBox();
  merged.computeBoundingSphere();
  return merged;
}

export function applyObjectTransform(
  obj: THREE.Object3D,
  location: [number, number, number],
  rotationEuler: [number, number, number],
  scale: [number, number, number],
  isZUp: boolean
): void {
  if (isZUp) {
    obj.position.set(location[0], location[2], -location[1]);
    obj.rotation.order = 'YZX';
    obj.rotation.set(rotationEuler[0], rotationEuler[2], -rotationEuler[1]);
    obj.scale.set(scale[0], scale[2], scale[1]);
  } else {
    obj.position.set(location[0], location[1], location[2]);
    obj.rotation.order = 'XYZ';
    obj.rotation.set(rotationEuler[0], rotationEuler[1], rotationEuler[2]);
    obj.scale.set(scale[0], scale[1], scale[2]);
  }
}

export async function buildSceneFromPyodidePayload(
  meta: PyodideSceneMeta,
  buffers: Map<string, Uint8Array>,
  targetParent: THREE.Group,
  options: {
    isZUp: boolean;
    applyMaterial?: MaterialSetupCallback;
    onEnvSettings?: (env: NonNullable<PyodideSceneMeta['env']>) => void;
    onRenderEngine?: (engine: 'eevee' | 'cel') => void;
  }
): Promise<BuildSceneResult> {
  const { isZUp } = options;
  const logs: string[] = [];

  if (options.onRenderEngine && meta.renderEngine) {
    const eng = meta.renderEngine.toUpperCase();
    options.onRenderEngine(eng.includes('CEL') || eng.includes('TOON') ? 'cel' : 'eevee');
  }
  if (options.onEnvSettings && meta.env) {
    options.onEnvSettings(meta.env);
  }

  const materialByName = new Map<string, PyodideMaterialSpec>();
  for (const m of meta.materials || []) {
    materialByName.set(m.name, m);
  }

  const builtMeshes = new Map<string, { mesh: THREE.Mesh; spec: PyodideObjectSpec }>();
  const hiddenToolNames = new Set<string>();

  // Paso 1: Construir geometrías base (excepto hull diferido tras primitivas/mallas)
  const deferredHulls: Array<{ mesh: THREE.Mesh; spec: PyodideObjectSpec }> = [];

  for (const objSpec of meta.objects || []) {
    let geo: THREE.BufferGeometry;
    const mSpec = objSpec.mesh;
    if (mSpec.kind === 'buffers' && mSpec.posKey && mSpec.idxKey) {
      const pBytes = buffers.get(mSpec.posKey);
      const iBytes = buffers.get(mSpec.idxKey);
      if (!pBytes || !iBytes) {
        throw new Error(`Buffers faltantes para '${objSpec.name}'`);
      }
      const posArr = new Float32Array(
        pBytes.buffer,
        pBytes.byteOffset,
        Math.floor(pBytes.byteLength / 4)
      );
      const idxArr = new Uint32Array(
        iBytes.buffer,
        iBytes.byteOffset,
        Math.floor(iBytes.byteLength / 4)
      );
      geo = convertBuffersGeometry(posArr, idxArr, isZUp);
    } else if (mSpec.kind === 'primitive' && mSpec.primitive) {
      geo = buildPrimitiveGeometry(mSpec.primitive.type, mSpec.primitive.params || {}, isZUp);
    } else if (mSpec.kind === 'procedural' && mSpec.procedural) {
      if (mSpec.procedural.kind === 'hull') {
        geo = new THREE.BoxGeometry(0.1, 0.1, 0.1);
      } else {
        geo = await buildProceduralGeometry(mSpec.procedural, buffers, isZUp);
      }
    } else {
      geo = new THREE.BoxGeometry(1, 1, 1);
    }

    const firstMatName = objSpec.materialNames?.[0];
    const matSpec = firstMatName ? materialByName.get(firstMatName) ?? null : null;
    const defaultMat = new THREE.MeshStandardMaterial({
      color: new THREE.Color(
        matSpec ? matSpec.color[0] : objSpec.color?.[0] ?? 0.8,
        matSpec ? matSpec.color[1] : objSpec.color?.[1] ?? 0.8,
        matSpec ? matSpec.color[2] : objSpec.color?.[2] ?? 0.8
      ),
      roughness: matSpec?.roughness ?? 0.4,
      metalness: matSpec?.metallic ?? 0.15,
    });
    const mesh = new THREE.Mesh(geo, defaultMat);
    mesh.name = objSpec.name;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    applyObjectTransform(mesh, objSpec.location, objSpec.rotationEuler, objSpec.scale, isZUp);
    mesh.updateMatrixWorld(true);

    if (options.applyMaterial) {
      options.applyMaterial(mesh, matSpec, objSpec.color);
    }

    if (mSpec.kind === 'procedural' && mSpec.procedural?.kind === 'hull') {
      deferredHulls.push({ mesh, spec: objSpec });
    }
    if (objSpec.hidden) {
      hiddenToolNames.add(objSpec.name);
      mesh.visible = false;
    }

    builtMeshes.set(objSpec.name, { mesh, spec: objSpec });
  }

  // Resolver hulls que referencian objetos ya creados o puntos
  for (const { mesh, spec } of deferredHulls) {
    const proc = spec.mesh.procedural!;
    const geos: THREE.BufferGeometry[] = [];
    const mats: THREE.Matrix4[] = [];
    for (const refName of (proc.objectNames as string[]) || []) {
      const target = builtMeshes.get(refName);
      if (target) {
        geos.push(target.mesh.geometry);
        mats.push(target.mesh.matrixWorld);
      }
    }
    const rawPts = (proc.points as [number, number, number][]) || [];
    if (rawPts.length > 0) {
      const ptsGeo = new THREE.BufferGeometry();
      const arr = new Float32Array(rawPts.length * 3);
      rawPts.forEach((p, idx) => {
        const tp = toThreeTuple(p, isZUp);
        arr[idx * 3] = tp[0];
        arr[idx * 3 + 1] = tp[1];
        arr[idx * 3 + 2] = tp[2];
      });
      ptsGeo.setAttribute('position', new THREE.BufferAttribute(arr, 3));
      geos.push(ptsGeo);
      mats.push(new THREE.Matrix4());
    }
    if (geos.length > 0) {
      const hullGeo = await hullGeometries(geos, mats);
      mesh.geometry.dispose();
      mesh.geometry = hullGeo;
    }
  }

  // Paso 2: Evaluar modificadores (BOOLEAN, SUBSURF, MIRROR, SOLIDIFY)
  for (const { mesh, spec } of builtMeshes.values()) {
    for (const mod of spec.modifiers || []) {
      const mType = (mod.type || '').toUpperCase();
      if (mType === 'BOOLEAN' && mod.objectName) {
        const toolEntry = builtMeshes.get(mod.objectName);
        if (!toolEntry) {
          logs.push(`[Pyodide BOOLEAN] Objeto herramienta '${mod.objectName}' no encontrado.`);
          continue;
        }
        const opRaw = (mod.operation || 'DIFFERENCE').toUpperCase();
        const op: BooleanOp =
          opRaw === 'UNION' || opRaw === 'INTERSECT' ? (opRaw as BooleanOp) : 'DIFFERENCE';

        mesh.updateMatrixWorld(true);
        toolEntry.mesh.updateMatrixWorld(true);
        const worldBoolGeo = await booleanGeometries(
          op,
          mesh.geometry,
          [toolEntry.mesh.geometry],
          {
            baseMatrix: mesh.matrixWorld,
            toolMatrices: [toolEntry.mesh.matrixWorld],
            creaseAngleDeg: mod.creaseAngle ?? 35,
          }
        );
        const invBase = mesh.matrixWorld.clone().invert();
        worldBoolGeo.applyMatrix4(invBase);
        worldBoolGeo.computeBoundingBox();
        worldBoolGeo.computeBoundingSphere();
        mesh.geometry.dispose();
        mesh.geometry = worldBoolGeo;
        if (mesh.userData.outlineMesh) {
          (mesh.userData.outlineMesh as THREE.Mesh).geometry = worldBoolGeo;
        }
        if (mod.hideTool !== false) {
          hiddenToolNames.add(toolEntry.mesh.name);
          toolEntry.mesh.visible = false;
        }
        logs.push(`Booleana ${op} aplicada en '${mesh.name}' usando '${toolEntry.mesh.name}'.`);
      } else if (mType === 'SUBSURF') {
        const levels = Math.max(1, Math.min(3, mod.levels ?? 1));
        const sub = loopSubdivideGeometry(mesh.geometry, levels);
        mesh.geometry.dispose();
        mesh.geometry = sub;
        if (mesh.userData.outlineMesh) {
          (mesh.userData.outlineMesh as THREE.Mesh).geometry = sub;
        }
      } else if (mType === 'MIRROR') {
        const ax = mod.useAxis || [true, false, false];
        const threeMask: [boolean, boolean, boolean] = isZUp
          ? [Boolean(ax[0]), Boolean(ax[2]), Boolean(ax[1])]
          : [Boolean(ax[0]), Boolean(ax[1]), Boolean(ax[2])];
        const mirrored = mirrorGeometryAcrossAxes(mesh.geometry, threeMask);
        mesh.geometry.dispose();
        mesh.geometry = mirrored;
        if (mesh.userData.outlineMesh) {
          (mesh.userData.outlineMesh as THREE.Mesh).geometry = mirrored;
        }
      } else if (mType === 'SOLIDIFY' && !mod.useFlipNormals && (mod.thickness ?? 0) > 0) {
        const pos = mesh.geometry.getAttribute('position') as THREE.BufferAttribute;
        const norm = mesh.geometry.getAttribute('normal') as THREE.BufferAttribute;
        const thick = (mod.thickness ?? 0.04) * 0.35;
        if (pos && norm) {
          for (let i = 0; i < pos.count; i++) {
            pos.setXYZ(
              i,
              pos.getX(i) + norm.getX(i) * thick,
              pos.getY(i) + norm.getY(i) * thick,
              pos.getZ(i) + norm.getZ(i) * thick
            );
          }
          pos.needsUpdate = true;
          mesh.geometry.computeVertexNormals();
        }
      }
    }

    // Origin set si fue solicitado
    for (const op of spec.originOps || []) {
      const cursorVec = op.cursor ? toThreeVec(op.cursor, isZUp) : undefined;
      applyOriginSet(mesh, op.mode, cursorVec, op.anchor ?? 'center');
    }

    // UV unwrap automático con xatlas-wasm si fue solicitado
    if (spec.unwrapUv) {
      const unwrapped = await unwrapGeometryUVs(mesh.geometry, {
        chartOptions: { maxIterations: spec.unwrapUv.maxIterations ?? 1 },
        packOptions: { padding: spec.unwrapUv.margin ?? 2, bilinear: true },
      });
      if (unwrapped.chartCount > 0) {
        mesh.geometry.dispose();
        mesh.geometry = unwrapped.geometry;
        if (mesh.userData.outlineMesh) {
          (mesh.userData.outlineMesh as THREE.Mesh).geometry = unwrapped.geometry;
        }
        logs.push(
          `UV xatlas generado en '${mesh.name}': ${unwrapped.chartCount} charts (${unwrapped.width}x${unwrapped.height}).`
        );
      } else {
        unwrapped.geometry.dispose();
      }
    }
  }

  // Paso 3: Construir armatures reales y enlazar SkinnedMesh
  const builtArmatures = new Map<string, BuiltArmatureResult>();
  for (const armSpec of meta.armatures || []) {
    const built = buildThreeSkeletonFromSpec(armSpec, isZUp);
    targetParent.add(built.rootBone);
    builtArmatures.set(armSpec.objectName || armSpec.name, built);
    builtArmatures.set(armSpec.name, built);
  }

  let objectsCreated = 0;
  let meshesCreated = 0;
  let verticesTotal = 0;
  const hiddenMeshesToDispose: THREE.Mesh[] = [];

  for (const { mesh, spec } of builtMeshes.values()) {
    if (hiddenToolNames.has(spec.name)) {
      hiddenMeshesToDispose.push(mesh);
      continue;
    }

    // Buscar binding explícito (salon.voxel_skin) o modificador ARMATURE
    const armMod = (spec.modifiers || []).find(
      (m) => (m.type || '').toUpperCase() === 'ARMATURE' && m.objectName
    );
    const armKey = spec.skinBinding?.armature || armMod?.objectName || null;
    const armBuilt = armKey ? builtArmatures.get(armKey) : null;

    if (armBuilt) {
      const skinned = bindMeshToArmature(mesh, armBuilt.skeleton, armBuilt.rig, {
        method: spec.skinBinding?.method ?? 'voxel_heat',
        vertexGroups: spec.vertexGroups,
        gridResolution: spec.skinBinding?.gridResolution ?? 44,
        iterations: spec.skinBinding?.iterations ?? 40,
      });
      const firstMatName = spec.materialNames?.[0];
      const matSpec = firstMatName ? materialByName.get(firstMatName) ?? null : null;
      if (options.applyMaterial) {
        options.applyMaterial(skinned, matSpec, spec.color);
      }
      targetParent.add(skinned);
      const pos = skinned.geometry.getAttribute('position');
      verticesTotal += pos ? pos.count : 0;
      objectsCreated++;
      meshesCreated++;
      logs.push(
        `SkinnedMesh '${skinned.name}' enlazado a '${armKey}' (${armBuilt.bones.length} huesos, método=${spec.skinBinding?.method ?? 'voxel_heat'}).`
      );
      mesh.geometry.dispose();
    } else {
      targetParent.add(mesh);
      const pos = mesh.geometry.getAttribute('position');
      verticesTotal += pos ? pos.count : 0;
      objectsCreated++;
      meshesCreated++;
    }
  }

  // Paso 3.5: Dispersión Poisson-disk sobre superficies
  for (const sc of meta.scatters || []) {
    const surfEntry = builtMeshes.get(sc.surfaceName);
    const instEntry = builtMeshes.get(sc.instanceName);
    if (!surfEntry || !instEntry) {
      logs.push(`[salon.scatter] Faltan superficie '${sc.surfaceName}' o instancia '${sc.instanceName}'.`);
      continue;
    }
    const scRes = scatterOnSurface(surfEntry.mesh, instEntry.mesh, {
      count: sc.count,
      minDist: sc.minDist,
      maxSlopeDeg: sc.maxSlopeDeg,
      minHeight: sc.minHeight,
      maxHeight: sc.maxHeight,
      alignNormal: sc.alignNormal,
      scaleMin: sc.scaleMin,
      scaleMax: sc.scaleMax,
      randomYaw: sc.randomYaw,
      seed: sc.seed,
      name: sc.name,
      batchMerge: sc.batchMerge,
    });
    targetParent.add(scRes.group);
    objectsCreated += scRes.drawCalls;
    meshesCreated += scRes.drawCalls;
    verticesTotal += scRes.totalTriangles * 3;
    logs.push(
      `Scatter '${sc.name}': ${scRes.placedCount} instancias (${scRes.drawCalls} draw-calls, ${scRes.totalTriangles} tris).`
    );
  }

  // Liberar geometrías ocultas (herramientas booleanas / plantillas de scatter)
  for (const hiddenMesh of hiddenMeshesToDispose) {
    hiddenMesh.geometry.dispose();
  }

  // Paso 4: Construir AnimationClips reales contra los esqueletos generados
  const clips: THREE.AnimationClip[] = [];
  if ((meta.animations?.length ?? 0) > 0 && builtArmatures.size > 0) {
    const firstArm = Array.from(builtArmatures.values())[0];
    const animClips = buildAnimationClipsFromSpec(meta.animations, firstArm.rig, isZUp);
    clips.push(...animClips);
    logs.push(`Animaciones generadas: ${animClips.map((c) => c.name).join(', ')}.`);
  }

  // Paso 4.5: Humanos nativos MakeHuman / MPFB2 (CC0)
  for (const hSpec of meta.humans || []) {
    const hRes = await buildMpfbHuman(hSpec);
    hRes.group.userData.photoHuman = true;
    const loc = hSpec.location ?? [0, 0, 0];
    const rot = hSpec.rotation ?? [0, 0, 0];
    applyObjectTransform(hRes.group, loc, rot, [1, 1, 1], isZUp);
    targetParent.add(hRes.group);
    objectsCreated += hRes.stats.meshNames.length;
    meshesCreated += hRes.stats.meshNames.length;
    verticesTotal += hRes.stats.totalTriangles;
    if (hRes.animations.length > 0) {
      clips.push(...hRes.animations);
    }
    logs.push(
      `Humano MPFB2 '${hRes.group.name}': ${hRes.stats.totalTriangles} tris, alt=${hRes.stats.heightMeters}m, rig=${hRes.rigType} (${hRes.stats.boneCount} huesos), anims=${hRes.animations.length}.`
    );
  }

  if (meta.autoGround && targetParent.children.length > 0) {
    targetParent.updateMatrixWorld(true);
    const sceneBox = new THREE.Box3();
    for (const ch of targetParent.children) {
      if (ch.visible) sceneBox.expandByObject(ch);
    }
    if (!sceneBox.isEmpty() && Number.isFinite(sceneBox.min.y) && Math.abs(sceneBox.min.y) > 1e-4) {
      const shiftY = -sceneBox.min.y;
      for (const ch of targetParent.children) {
        ch.position.y += shiftY;
      }
      targetParent.updateMatrixWorld(true);
    }
  }

  // Paso 5: Weathering 3D y Bake PBR procedural (BVH AO + ORM + Normal)
  const hasWeathering = (meta.weathering?.length ?? 0) > 0;
  if (meta.bakePbr || hasWeathering) {
    const mergedW: WeatheringConfig = {};
    for (const w of meta.weathering || []) {
      Object.assign(mergedW, w);
    }
    if (meta.bakePbr?.weathering) {
      Object.assign(mergedW, meta.bakePbr.weathering);
    }
    const targetName = meta.bakePbr?.targetName || meta.weathering?.[0]?.targetName || null;
    const targetObj = targetName ? targetParent.getObjectByName(targetName) ?? targetParent : targetParent;
    const bakeRes = await bakePbrForObject(targetObj, {
      resolution: meta.bakePbr?.resolution ?? 512,
      aoSamples: meta.bakePbr?.aoSamples,
      aoRadius: meta.bakePbr?.aoRadius ?? undefined,
      weathering: mergedW,
      skipSkinned: true,
    });
    logs.push(
      `Bake PBR (${bakeRes.resolution}px): ${bakeRes.meshesBaked} mallas horneadas en ${bakeRes.elapsedMs} ms.`
    );
  }

  return {
    objectsCreated,
    meshesCreated,
    verticesTotal,
    clips,
    logs,
  };
}
