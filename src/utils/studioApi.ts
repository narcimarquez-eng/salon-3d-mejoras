import * as THREE from 'three';
import type { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import type {
  BlenderCoordinateMode,
  BpyRuntimeMode,
  ScriptExecutionResult,
} from './blenderPythonEngine';
import type {
  EnvironmentPresetId,
  StudioEnvironmentManager,
  StudioLightingState,
} from './environmentManager';
import {
  exportSceneToGLB,
  type GlbExportReport,
  type UnifiedExportOptions,
} from './glbExporter';
import type { QuadrupedFacing } from '../human/animateQuadruped';
import { clipNameForAnimation, type HumanRig } from '../human/humanRig';
import {
  booleanGeometries,
  buildSdfGeometry,
  type BooleanOp,
  type BoundingBox3,
  type SdfNode,
} from './manifoldEngine';
import { applyOriginSet, type OriginSetMode } from './proceduralGeometry';
import { unwrapGeometryUVs, unwrapObjectUVs } from './uvUnwrapper';
import { computeVoxelHeatSkinWeights, type SkinMethod } from './voxelSkinning';
import {
  buildMpfbHuman,
  MPFB_PRESETS,
  type MpfbBuildResult,
  type MpfbHumanParams,
} from '../human/mpfbEngine';
import { bakePbrForObject, type BakePbrOptions, type BakePbrResult } from './pbrBaker';
import { scatterOnSurface, type ScatterOptions, type ScatterResult } from './surfaceScatter';
import { analyzeSceneQuality, type QualityReport } from './qualityAnalyzer';

export type StudioShadingMode = 'pbr' | 'cel' | 'matcap' | 'normals' | 'wireframe';

export interface StudioRenderOptionsInput {
  shadingMode: StudioShadingMode;
  outline: boolean;
  pedestal: boolean;
  envPreset: EnvironmentPresetId;
  envIntensity: number;
  lightIntensity: number;
  lightAngle: number;
  exposure: number;
  bgColor: string;
  showSkeleton: boolean;
  sidebarCollapsed: boolean;
}

export interface StudioRenderOptionsState extends StudioRenderOptionsInput {
  camera: {
    pos: [number, number, number];
    target: [number, number, number];
    fov: number;
  };
  stats: {
    verts: number;
    tris: number;
  };
}

export interface ViewCaptureSpec {
  name: string;
  dir?: [number, number, number];
  margin?: number;
  pos?: [number, number, number];
  target?: [number, number, number];
  relativePos?: [number, number, number];
  relativeTarget?: [number, number, number];
  orthographic?: boolean;
  silhouette?: boolean;
  width?: number;
  height?: number;
  animation?: {
    name: string;
    time?: number;
    normalizedTime?: number;
  };
}

export interface RenderViewsOptions {
  width?: number;
  height?: number;
  margin?: number;
  orthographic?: boolean;
  silhouette?: boolean;
  mimeType?: 'image/png' | 'image/jpeg' | 'image/webp';
  quality?: number;
}

export interface RenderedViewResult {
  name: string;
  dataUrl: string;
  width: number;
  height: number;
  orthographic: boolean;
  silhouette: boolean;
}

export interface SceneInspectionResult {
  modelName: string;
  worldBox: {
    min: [number, number, number];
    max: [number, number, number];
    size: [number, number, number];
    center: [number, number, number];
  } | null;
  totals: {
    meshes: number;
    vertices: number;
    triangles: number;
    materials: number;
    drawCallsEstimate: number;
    hasSkeleton: boolean;
    boneCount: number;
    animationCount: number;
  };
  meshes: Array<{
    name: string;
    uuid: string;
    objectType: string;
    vertices: number;
    triangles: number;
    hasIndex: boolean;
    hasNormal: boolean;
    hasUv: boolean;
    hasColor: boolean;
    hasSkinIndices: boolean;
    hasSkinWeights: boolean;
    materialIndex: number | null;
    worldBox: { min: [number, number, number]; max: [number, number, number] } | null;
  }>;
  materials: Array<{
    index: number;
    name: string;
    type: string;
    colorHex: string | null;
    roughness: number | null;
    metalness: number | null;
    opacity: number;
    transparent: boolean;
    alphaTest: number;
    side: number;
    emissiveHex: string | null;
    emissiveIntensity: number;
    hasMap: boolean;
    hasNormalMap: boolean;
    hasRoughnessMap: boolean;
    hasMetalnessMap: boolean;
  }>;
  skeleton: Array<{
    name: string;
    parent: string | null;
    worldPos: [number, number, number];
  }>;
  animations: Array<{
    name: string;
    duration: number;
    trackCount: number;
  }>;
  diagnostics: {
    warnings: string[];
  };
}

export interface ObjectModifyPatch {
  position?: [number, number, number];
  rotation?: [number, number, number];
  scale?: [number, number, number];
  visible?: boolean;
  material?: {
    color?: string | [number, number, number];
    roughness?: number;
    metalness?: number;
    opacity?: number;
    transparent?: boolean;
    emissive?: string | [number, number, number];
    emissiveIntensity?: number;
  };
}

export interface SalonStudioBridge {
  scene: THREE.Scene;
  camera: THREE.PerspectiveCamera;
  renderer: THREE.WebGLRenderer;
  controls: OrbitControls;
  modelGroup: THREE.Group;
  envManager: StudioEnvironmentManager | null;
  getModelName: () => string;
  setModelName: (name: string) => void;
  getClips: () => THREE.AnimationClip[];
  getMixer: () => THREE.AnimationMixer | null;
  getActionsMap: () => Map<string, THREE.AnimationAction>;
  getActiveAnimation: () => string;
  setActiveAnimation: (name: string) => void;
  getRenderState: () => {
    shadingMode: StudioShadingMode;
    outlineEnabled: boolean;
    showPedestal: boolean;
    showSkeleton: boolean;
    sidebarCollapsed: boolean;
    verts: number;
    tris: number;
  };
  applyRenderOptionsSync: (opts: Partial<StudioRenderOptionsInput>) => void;
  runScript: (
    code: string,
    opts?: {
      coordMode?: BlenderCoordinateMode;
      runtime?: BpyRuntimeMode;
      label?: string;
      frame?: boolean;
      modelName?: string;
      syncEditor?: boolean;
    }
  ) => Promise<ScriptExecutionResult>;
  loadGlb: (bytes: Uint8Array, filename: string) => Promise<void>;
  clearScene: () => void;
  animateModel: (
    type: 'humanoid' | 'quadruped',
    opts?: { facing?: QuadrupedFacing; skinMethod?: SkinMethod }
  ) => Promise<{ boneCount: number; clipNames: string[] }>;
  recalcPolyStats: () => void;
  disposeOutlineForObject: (obj: THREE.Object3D) => void;
  mountMpfbHuman?: (result: MpfbBuildResult, params: MpfbHumanParams) => void;
}

export interface SalonStudioApi {
  version: string;
  capabilities: string[];
  frameModel: (margin?: number, dir?: number[]) => [number, number, number, number] | null;
  setCameraPose: (pos: number[], target: number[]) => void;
  worldPosOf: (prefix: string) => [number, number, number] | null;
  modelBox: () => [[number, number, number], [number, number, number]] | null;
  worldBox: () => { min: [number, number, number]; max: [number, number, number] } | null;
  materialOf: (prefix: string) => Record<string, unknown> | null;
  captureDataUrl: (mimeType?: string, quality?: number) => string;
  runScript: (
    code: string,
    opts?: {
      coordMode?: BlenderCoordinateMode;
      runtime?: BpyRuntimeMode;
      label?: string;
      frame?: boolean;
      modelName?: string;
      syncEditor?: boolean;
    }
  ) => Promise<ScriptExecutionResult & { scene: SceneInspectionResult }>;
  loadGlb: (data: string | Uint8Array | number[], filename?: string) => Promise<SceneInspectionResult>;
  clearScene: () => SceneInspectionResult;
  setRenderOptions: (opts: Partial<StudioRenderOptionsInput>) => StudioRenderOptionsState;
  getRenderOptions: () => StudioRenderOptionsState;
  inspectScene: () => SceneInspectionResult;
  modifyObject: (
    nameOrPrefix: string,
    patch: ObjectModifyPatch
  ) => { matched: number; names: string[]; scene: SceneInspectionResult };
  removeObject: (nameOrPrefix: string) => { removed: number; names: string[]; scene: SceneInspectionResult };
  setAnimationPose: (
    name: string,
    timeSeconds?: number,
    normalizedTime?: number
  ) => { ok: boolean; clipName?: string; time?: number; duration?: number; error?: string; available?: string[] };
  renderViews: (views: ViewCaptureSpec[], options?: RenderViewsOptions) => RenderedViewResult[];
  animate: (
    type: 'humanoid' | 'quadruped',
    opts?: { facing?: QuadrupedFacing; skinMethod?: SkinMethod }
  ) => Promise<{ boneCount: number; clipNames: string[]; scene: SceneInspectionResult }>;
  booleanOp: (
    op: BooleanOp,
    baseName: string,
    toolNames: string | string[],
    opts?: { hideTools?: boolean; creaseAngleDeg?: number }
  ) => Promise<{ ok: boolean; baseMesh: string; op: BooleanOp; triangles: number; scene: SceneInspectionResult }>;
  createSdf: (
    name: string,
    tree: SdfNode,
    opts?: { bounds?: BoundingBox3; edgeLength?: number; color?: string; roughness?: number; metalness?: number }
  ) => Promise<{ ok: boolean; name: string; vertices: number; triangles: number; scene: SceneInspectionResult }>;
  unwrapUVs: (
    targetName?: string,
    opts?: { padding?: number; maxIterations?: number }
  ) => Promise<{ ok: boolean; meshCount: number; chartCount: number; skippedCount: number; width: number; height: number; scene: SceneInspectionResult }>;
  setOrigin: (
    targetName: string,
    mode?: OriginSetMode,
    anchor?: 'center' | 'bottom'
  ) => { matched: number; names: string[]; scene: SceneInspectionResult };
  applyVoxelSkin: (
    meshName: string,
    opts?: { method?: SkinMethod; gridResolution?: number; iterations?: number }
  ) => { ok: boolean; meshName: string; boneCount: number; scene: SceneInspectionResult };
  createHuman: (
    params?: Partial<MpfbHumanParams> | string
  ) => Promise<{ ok: boolean; stats: MpfbBuildResult['stats']; boneNames: string[]; animations: string[]; scene: SceneInspectionResult }>;
  bakePbr: (
    opts?: BakePbrOptions & { targetName?: string }
  ) => Promise<BakePbrResult & { ok: boolean; scene: SceneInspectionResult }>;
  scatter: (
    surfaceName: string,
    instanceName: string,
    opts?: ScatterOptions
  ) => ScatterResult & { ok: boolean; scene: SceneInspectionResult };
  analyzeQuality: () => QualityReport;
  exportGLB: (
    opts?: UnifiedExportOptions
  ) => Promise<{ base64: string; byteLength: number; filename: string; report: GlbExportReport }>;
}

function bytesToBase64(bytes: Uint8Array): string {
  const chunkSize = 0x8000;
  let binary = '';
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const slice = bytes.subarray(i, i + chunkSize);
    binary += String.fromCharCode(...slice);
  }
  return btoa(binary);
}

function decodeBase64ToBytes(data: string | Uint8Array | number[]): Uint8Array {
  if (data instanceof Uint8Array) return data;
  if (Array.isArray(data)) return Uint8Array.from(data);
  const cleaned = String(data).replace(/^data:[^;]+;base64,/, '').trim();
  const binStr = atob(cleaned);
  const out = new Uint8Array(binStr.length);
  for (let i = 0; i < binStr.length; i++) {
    out[i] = binStr.charCodeAt(i);
  }
  return out;
}

export function computeCleanModelBox(root: THREE.Object3D | null): THREE.Box3 {
  const box = new THREE.Box3();
  if (!root) return box;
  root.updateMatrixWorld(true);
  const tmpBox = new THREE.Box3();
  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh || mesh.userData?.isOutlineMesh || !mesh.visible) return;
    if (!mesh.geometry) return;
    if ((mesh as THREE.SkinnedMesh).isSkinnedMesh) {
      const sk = mesh as THREE.SkinnedMesh;
      sk.computeBoundingBox();
      if (sk.boundingBox && !sk.boundingBox.isEmpty()) {
        tmpBox.copy(sk.boundingBox).applyMatrix4(sk.matrixWorld);
        box.union(tmpBox);
        return;
      }
    }
    if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
    if (mesh.geometry.boundingBox && !mesh.geometry.boundingBox.isEmpty()) {
      tmpBox.copy(mesh.geometry.boundingBox).applyMatrix4(mesh.matrixWorld);
      box.union(tmpBox);
    }
  });
  return box;
}

function parseColorPatch(input: string | [number, number, number]): THREE.Color {
  if (typeof input === 'string') return new THREE.Color(input);
  const [r, g, b] = input;
  if (r > 1.05 || g > 1.05 || b > 1.05) {
    return new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
  }
  return new THREE.Color(r, g, b);
}

function findMatchingObjects(root: THREE.Object3D, nameOrPrefix: string): THREE.Object3D[] {
  const exact: THREE.Object3D[] = [];
  const prefixed: THREE.Object3D[] = [];
  root.traverse((o) => {
    if (o === root || o.userData?.isOutlineMesh) return;
    if (o.name === nameOrPrefix) exact.push(o);
    else if (o.name && o.name.startsWith(nameOrPrefix)) prefixed.push(o);
  });
  return exact.length > 0 ? exact : prefixed;
}

export function createStudioApi(getBridge: () => SalonStudioBridge | null): SalonStudioApi {
  const requireBridge = (): SalonStudioBridge => {
    const b = getBridge();
    if (!b) throw new Error('Visor 3D no inicializado.');
    return b;
  };

  const renderNow = (b: SalonStudioBridge) => {
    b.controls.update();
    b.renderer.render(b.scene, b.camera);
  };

  const frameModel = (margin = 1.2, dir: number[] = [0.6, 0.45, 1.0]): [number, number, number, number] | null => {
    const b = getBridge();
    if (!b) return null;
    const box = computeCleanModelBox(b.modelGroup);
    if (box.isEmpty()) return null;
    const center = box.getCenter(new THREE.Vector3());
    const radius = Math.max(0.05, box.getSize(new THREE.Vector3()).length() * 0.5 * margin);
    const d = new THREE.Vector3(dir[0] ?? 0.6, dir[1] ?? 0.45, dir[2] ?? 1.0);
    if (d.lengthSq() < 1e-8) d.set(0, 0, 1);
    d.normalize();
    const halfFovRad = (b.camera.fov * Math.PI) / 360;
    const dist = radius / Math.max(0.05, Math.sin(halfFovRad));
    b.camera.position.copy(center).addScaledVector(d, dist);
    b.camera.near = Math.max(0.01, Math.min(0.05, dist * 0.01));
    b.camera.far = Math.max(120, dist * 6);
    b.camera.updateProjectionMatrix();
    b.controls.maxDistance = Math.max(60, dist * 4);
    b.controls.target.copy(center);
    b.envManager?.fitShadowsToBox(box);
    renderNow(b);
    return [center.x, center.y, center.z, radius];
  };

  const setCameraPose = (pos: number[], target: number[]) => {
    const b = getBridge();
    if (!b) return;
    b.camera.position.set(pos[0], pos[1], pos[2]);
    b.controls.target.set(target[0], target[1], target[2]);
    const dist = b.camera.position.distanceTo(b.controls.target);
    b.camera.far = Math.max(120, dist * 6);
    b.camera.updateProjectionMatrix();
    b.controls.maxDistance = Math.max(60, dist * 4);
    renderNow(b);
  };

  const worldPosOf = (prefix: string): [number, number, number] | null => {
    const b = getBridge();
    if (!b) return null;
    let found: [number, number, number] | null = null;
    b.modelGroup.traverse((o) => {
      if (!found && (o as THREE.Mesh).isMesh && !o.userData?.isOutlineMesh && o.name.startsWith(prefix)) {
        const box = new THREE.Box3().setFromObject(o);
        const c = box.getCenter(new THREE.Vector3());
        found = [c.x, c.y, c.z];
      }
    });
    return found;
  };

  const modelBox = (): [[number, number, number], [number, number, number]] | null => {
    const b = getBridge();
    if (!b) return null;
    const box = computeCleanModelBox(b.modelGroup);
    return box.isEmpty()
      ? null
      : [
          [box.min.x, box.min.y, box.min.z],
          [box.max.x, box.max.y, box.max.z],
        ];
  };

  const worldBox = (): { min: [number, number, number]; max: [number, number, number] } | null => {
    const b = getBridge();
    if (!b) return null;
    const box = computeCleanModelBox(b.modelGroup);
    return box.isEmpty()
      ? null
      : {
          min: [box.min.x, box.min.y, box.min.z],
          max: [box.max.x, box.max.y, box.max.z],
        };
  };

  const materialOf = (prefix: string): Record<string, unknown> | null => {
    const b = getBridge();
    if (!b) return null;
    let info: Record<string, unknown> | null = null;
    b.modelGroup.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!info && m.isMesh && !o.userData?.isOutlineMesh && o.name.startsWith(prefix)) {
        const rawMat = (m.userData?.originalMaterial ?? m.material) as THREE.Material | THREE.Material[];
        const mat = (Array.isArray(rawMat) ? rawMat[0] : rawMat) as THREE.MeshStandardMaterial | undefined;
        if (!mat) return;
        info = {
          name: mat.name || '',
          type: mat.type,
          color: mat.color ? mat.color.getHexString() : null,
          map: Boolean(mat.map),
          opacity: mat.opacity,
          transparent: mat.transparent,
          roughness: typeof mat.roughness === 'number' ? mat.roughness : null,
          metalness: typeof mat.metalness === 'number' ? mat.metalness : null,
          alphaTest: mat.alphaTest ?? 0,
          side: mat.side,
          vertexColors: Boolean(mat.vertexColors),
          hasNormalMap: Boolean(mat.normalMap),
          hasRoughnessMap: Boolean(mat.roughnessMap),
          hasMetalnessMap: Boolean(mat.metalnessMap),
          emissive: mat.emissive ? mat.emissive.getHexString() : null,
        };
      }
    });
    return info;
  };

  const captureDataUrl = (mimeType = 'image/png', quality = 0.92): string => {
    const b = requireBridge();
    renderNow(b);
    return b.renderer.domElement.toDataURL(mimeType, quality);
  };

  const getRenderOptions = (): StudioRenderOptionsState => {
    const b = requireBridge();
    const rs = b.getRenderState();
    const lightState: StudioLightingState = b.envManager
      ? b.envManager.getState()
      : { preset: 'none', envIntensity: 0, lightIntensity: 1, lightAngle: 35, exposure: b.renderer.toneMappingExposure };
    const bgHex =
      b.scene.background instanceof THREE.Color
        ? `#${b.scene.background.getHexString()}`
        : '#0a0d14';
    return {
      shadingMode: rs.shadingMode,
      outline: rs.outlineEnabled,
      pedestal: rs.showPedestal,
      envPreset: lightState.preset,
      envIntensity: lightState.envIntensity,
      lightIntensity: lightState.lightIntensity,
      lightAngle: lightState.lightAngle,
      exposure: lightState.exposure,
      bgColor: bgHex,
      showSkeleton: rs.showSkeleton,
      sidebarCollapsed: rs.sidebarCollapsed,
      camera: {
        pos: [b.camera.position.x, b.camera.position.y, b.camera.position.z],
        target: [b.controls.target.x, b.controls.target.y, b.controls.target.z],
        fov: b.camera.fov,
      },
      stats: {
        verts: rs.verts,
        tris: rs.tris,
      },
    };
  };

  const setRenderOptions = (opts: Partial<StudioRenderOptionsInput>): StudioRenderOptionsState => {
    const b = requireBridge();
    b.applyRenderOptionsSync(opts);
    renderNow(b);
    return getRenderOptions();
  };

  const inspectScene = (): SceneInspectionResult => {
    const b = requireBridge();
    const box = computeCleanModelBox(b.modelGroup);
    const matMap = new Map<THREE.Material, number>();
    const materials: SceneInspectionResult['materials'] = [];
    const meshes: SceneInspectionResult['meshes'] = [];
    const skeletonBones: SceneInspectionResult['skeleton'] = [];
    const seenBones = new Set<string>();
    const warnings: string[] = [];

    let totalVerts = 0;
    let totalTris = 0;
    let nanPositions = 0;
    let emptyMeshes = 0;
    let missingUvWithMap = 0;
    let pureMetalWithoutEnv = 0;

    const lightState = b.envManager?.getState();
    const hasActiveEnv = Boolean(b.scene.environment && (lightState ? lightState.preset !== 'none' && lightState.envIntensity > 0.01 : true));

    const registerMaterial = (mat: THREE.Material | null | undefined): number | null => {
      if (!mat) return null;
      const existing = matMap.get(mat);
      if (existing !== undefined) return existing;
      const idx = materials.length;
      matMap.set(mat, idx);
      const std = mat as THREE.MeshStandardMaterial;
      const metalness = typeof std.metalness === 'number' ? std.metalness : null;
      const roughness = typeof std.roughness === 'number' ? std.roughness : null;
      if (metalness !== null && metalness >= 0.9 && (roughness ?? 0.5) <= 0.25 && !hasActiveEnv) {
        pureMetalWithoutEnv++;
      }
      materials.push({
        index: idx,
        name: mat.name || `Material_${idx}`,
        type: mat.type,
        colorHex: std.color ? `#${std.color.getHexString()}` : null,
        roughness,
        metalness,
        opacity: mat.opacity,
        transparent: Boolean(mat.transparent),
        alphaTest: mat.alphaTest ?? 0,
        side: mat.side,
        emissiveHex: std.emissive ? `#${std.emissive.getHexString()}` : null,
        emissiveIntensity: typeof std.emissiveIntensity === 'number' ? std.emissiveIntensity : 0,
        hasMap: Boolean(std.map),
        hasNormalMap: Boolean(std.normalMap),
        hasRoughnessMap: Boolean(std.roughnessMap),
        hasMetalnessMap: Boolean(std.metalnessMap),
      });
      return idx;
    };

    const tmpBox = new THREE.Box3();
    const tmpPos = new THREE.Vector3();
    b.modelGroup.updateMatrixWorld(true);

    b.modelGroup.traverse((obj) => {
      const mesh = obj as THREE.Mesh;
      if (!mesh.isMesh || obj.userData?.isOutlineMesh) return;

      const geo = mesh.geometry;
      const posAttr = geo?.getAttribute('position');
      const verts = posAttr ? posAttr.count : 0;
      const idxAttr = geo?.getIndex();
      const tris = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(verts / 3);

      totalVerts += verts;
      totalTris += tris;
      if (verts === 0) emptyMeshes++;

      if (posAttr) {
        const sampleStep = Math.max(1, Math.floor(verts / 2500));
        for (let i = 0; i < verts; i += sampleStep) {
          if (
            !Number.isFinite(posAttr.getX(i)) ||
            !Number.isFinite(posAttr.getY(i)) ||
            !Number.isFinite(posAttr.getZ(i))
          ) {
            nanPositions++;
            break;
          }
        }
      }

      const rawMat = (mesh.userData?.originalMaterial ?? mesh.material) as THREE.Material | THREE.Material[];
      const primaryMat = Array.isArray(rawMat) ? rawMat[0] : rawMat;
      const matIdx = registerMaterial(primaryMat);

      const hasUv = Boolean(geo?.getAttribute('uv'));
      if (!hasUv && (primaryMat as THREE.MeshStandardMaterial | undefined)?.map) {
        missingUvWithMap++;
      }

      let meshBox: { min: [number, number, number]; max: [number, number, number] } | null = null;
      if (geo) {
        if ((mesh as THREE.SkinnedMesh).isSkinnedMesh) {
          (mesh as THREE.SkinnedMesh).computeBoundingBox();
          if ((mesh as THREE.SkinnedMesh).boundingBox && !(mesh as THREE.SkinnedMesh).boundingBox!.isEmpty()) {
            tmpBox.copy((mesh as THREE.SkinnedMesh).boundingBox!).applyMatrix4(mesh.matrixWorld);
            meshBox = {
              min: [tmpBox.min.x, tmpBox.min.y, tmpBox.min.z],
              max: [tmpBox.max.x, tmpBox.max.y, tmpBox.max.z],
            };
          }
        } else {
          if (!geo.boundingBox) geo.computeBoundingBox();
          if (geo.boundingBox && !geo.boundingBox.isEmpty()) {
            tmpBox.copy(geo.boundingBox).applyMatrix4(mesh.matrixWorld);
            meshBox = {
              min: [tmpBox.min.x, tmpBox.min.y, tmpBox.min.z],
              max: [tmpBox.max.x, tmpBox.max.y, tmpBox.max.z],
            };
          }
        }
      }

      if ((mesh as THREE.SkinnedMesh).isSkinnedMesh && (mesh as THREE.SkinnedMesh).skeleton) {
        for (const bone of (mesh as THREE.SkinnedMesh).skeleton.bones) {
          const boneKey = `${bone.name}#${bone.uuid}`;
          if (seenBones.has(boneKey)) continue;
          seenBones.add(boneKey);
          bone.getWorldPosition(tmpPos);
          skeletonBones.push({
            name: bone.name || 'Bone',
            parent: bone.parent && (bone.parent as THREE.Bone).isBone ? bone.parent.name : null,
            worldPos: [tmpPos.x, tmpPos.y, tmpPos.z],
          });
        }
      }

      meshes.push({
        name: mesh.name || `Mesh_${meshes.length}`,
        uuid: mesh.uuid,
        objectType: mesh.type,
        vertices: verts,
        triangles: tris,
        hasIndex: Boolean(idxAttr),
        hasNormal: Boolean(geo?.getAttribute('normal')),
        hasUv,
        hasColor: Boolean(geo?.getAttribute('color')),
        hasSkinIndices: Boolean(geo?.getAttribute('skinIndex')),
        hasSkinWeights: Boolean(geo?.getAttribute('skinWeight')),
        materialIndex: matIdx,
        worldBox: meshBox,
      });
    });

    let formattedBox: SceneInspectionResult['worldBox'] = null;
    if (!box.isEmpty()) {
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());
      formattedBox = {
        min: [box.min.x, box.min.y, box.min.z],
        max: [box.max.x, box.max.y, box.max.z],
        size: [size.x, size.y, size.z],
        center: [center.x, center.y, center.z],
      };
      const maxDim = Math.max(size.x, size.y, size.z);
      if (maxDim > 100 || maxDim < 0.01) {
        warnings.push(`Escala extrema detectada (dimensión máxima: ${maxDim.toFixed(4)} u).`);
      }
    }

    if (nanPositions > 0) warnings.push(`${nanPositions} malla(s) contienen vértices con coordenadas NaN/Infinity.`);
    if (emptyMeshes > 0) warnings.push(`${emptyMeshes} malla(s) vacías (0 vértices).`);
    if (missingUvWithMap > 0) warnings.push(`${missingUvWithMap} malla(s) tienen textura asignada pero carecen de coordenadas UV.`);
    if (pureMetalWithoutEnv > 0) warnings.push(`${pureMetalWithoutEnv} material(es) metálico(s) puros sin mapa de entorno IBL activo.`);

    const clips = b.getClips();

    return {
      modelName: b.getModelName(),
      worldBox: formattedBox,
      totals: {
        meshes: meshes.length,
        vertices: totalVerts,
        triangles: totalTris,
        materials: materials.length,
        drawCallsEstimate: meshes.length,
        hasSkeleton: skeletonBones.length > 0,
        boneCount: skeletonBones.length,
        animationCount: clips.length,
      },
      meshes,
      materials,
      skeleton: skeletonBones,
      animations: clips.map((c) => ({
        name: c.name,
        duration: c.duration,
        trackCount: c.tracks.length,
      })),
      diagnostics: { warnings },
    };
  };

  const setAnimationPose = (
    name: string,
    timeSeconds?: number,
    normalizedTime?: number
  ) => {
    const b = requireBridge();
    const clips = b.getClips();
    const mixer = b.getMixer();
    if (!mixer || clips.length === 0) {
      return { ok: false, error: 'El modelo actual no tiene esqueleto ni animaciones cargadas.', available: [] };
    }
    const lower = name.toLowerCase();
    const aliasName = clipNameForAnimation(name);
    const clip =
      clips.find((c) => c.name === name) ||
      clips.find((c) => c.name.toLowerCase() === lower) ||
      (aliasName ? clips.find((c) => c.name === aliasName) : undefined);

    if (!clip) {
      return {
        ok: false,
        error: `Animación "${name}" no encontrada.`,
        available: clips.map((c) => c.name),
      };
    }

    let t = 0;
    if (typeof normalizedTime === 'number' && Number.isFinite(normalizedTime)) {
      t = Math.max(0, Math.min(1, normalizedTime)) * clip.duration;
    } else if (typeof timeSeconds === 'number' && Number.isFinite(timeSeconds)) {
      t = Math.max(0, Math.min(clip.duration, timeSeconds));
    }

    mixer.stopAllAction();
    const action = mixer.clipAction(clip);
    action.reset();
    action.enabled = true;
    action.setEffectiveWeight(1);
    action.setEffectiveTimeScale(1);
    action.paused = true;
    action.play();
    action.time = t;
    mixer.update(0);

    b.modelGroup.updateMatrixWorld(true);
    b.modelGroup.traverse((o) => {
      if ((o as THREE.SkinnedMesh).isSkinnedMesh) {
        (o as THREE.SkinnedMesh).skeleton?.update();
      }
    });
    b.setActiveAnimation(clip.name);
    renderNow(b);

    return { ok: true, clipName: clip.name, time: t, duration: clip.duration };
  };

  const renderViews = (views: ViewCaptureSpec[], options: RenderViewsOptions = {}): RenderedViewResult[] => {
    const b = requireBridge();
    const prevCamPos = b.camera.position.clone();
    const prevCamTarget = b.controls.target.clone();
    const prevCamFov = b.camera.fov;
    const prevCamNear = b.camera.near;
    const prevCamFar = b.camera.far;
    const prevCamAspect = b.camera.aspect;
    const prevSize = b.renderer.getSize(new THREE.Vector2());
    const prevPixelRatio = b.renderer.getPixelRatio();
    const prevBg = b.scene.background instanceof THREE.Color ? b.scene.background.clone() : b.scene.background;
    const pedestalGroup = b.scene.getObjectByName('pedestal_group');
    const prevPedestalVisible = pedestalGroup ? pedestalGroup.visible : true;

    const savedMeshes = new Map<
      THREE.Mesh,
      { material: THREE.Material | THREE.Material[]; visible: boolean }
    >();
    const savedOutlines = new Map<THREE.Mesh, boolean>();
    b.modelGroup.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      if (m.userData?.isOutlineMesh) {
        savedOutlines.set(m, m.visible);
      } else {
        savedMeshes.set(m, { material: m.material, visible: m.visible });
      }
    });

    const mixer = b.getMixer();
    const activeAnimNameBefore = b.getActiveAnimation();
    const savedActionState: Array<{
      action: THREE.AnimationAction;
      enabled: boolean;
      paused: boolean;
      time: number;
      weight: number;
    }> = [];
    if (mixer) {
      b.getActionsMap().forEach((action) => {
        savedActionState.push({
          action,
          enabled: action.enabled,
          paused: action.paused,
          time: action.time,
          weight: action.getEffectiveWeight(),
        });
      });
    }

    const whiteSilhouetteMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      side: THREE.DoubleSide,
    });
    const orthoCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.01, 500);
    const mimeType = options.mimeType ?? 'image/png';
    const quality = options.quality ?? 0.92;
    const results: RenderedViewResult[] = [];

    try {
      for (const view of views) {
        const w = Math.max(64, Math.round(view.width ?? options.width ?? prevSize.x));
        const h = Math.max(64, Math.round(view.height ?? options.height ?? prevSize.y));
        const useOrtho = Boolean(view.orthographic ?? options.orthographic);
        const useSilhouette = Boolean(view.silhouette ?? options.silhouette);
        const margin = view.margin ?? options.margin ?? 1.1;

        if (view.animation) {
          setAnimationPose(
            view.animation.name,
            view.animation.time,
            view.animation.normalizedTime
          );
        }

        const currentSize = b.renderer.getSize(new THREE.Vector2());
        if (currentSize.x !== w || currentSize.y !== h || b.renderer.getPixelRatio() !== 1) {
          b.renderer.setPixelRatio(1);
          b.renderer.setSize(w, h, false);
        }

        if (useSilhouette) {
          b.scene.background = new THREE.Color(0x000000);
          if (pedestalGroup) pedestalGroup.visible = false;
          savedOutlines.forEach((_, om) => {
            om.visible = false;
          });
          savedMeshes.forEach((_, m) => {
            m.material = whiteSilhouetteMat;
          });
        } else {
          b.scene.background =
            prevBg instanceof THREE.Color ? prevBg.clone() : prevBg;
          if (pedestalGroup) pedestalGroup.visible = prevPedestalVisible;
          savedOutlines.forEach((vis, om) => {
            om.visible = vis;
          });
          savedMeshes.forEach((st, m) => {
            m.material = st.material;
          });
        }

        const box = computeCleanModelBox(b.modelGroup);
        const center = !box.isEmpty() ? box.getCenter(new THREE.Vector3()) : new THREE.Vector3(0, 1, 0);
        const size = !box.isEmpty() ? box.getSize(new THREE.Vector3()) : new THREE.Vector3(1, 1, 1);

        let camPos: THREE.Vector3;
        let camTarget: THREE.Vector3;

        if (view.pos && view.target) {
          camPos = new THREE.Vector3(view.pos[0], view.pos[1], view.pos[2]);
          camTarget = new THREE.Vector3(view.target[0], view.target[1], view.target[2]);
        } else if (view.relativePos && view.relativeTarget && !box.isEmpty()) {
          camPos = new THREE.Vector3(
            box.min.x + view.relativePos[0] * size.x,
            box.min.y + view.relativePos[1] * size.y,
            box.min.z + view.relativePos[2] * size.z
          );
          camTarget = new THREE.Vector3(
            box.min.x + view.relativeTarget[0] * size.x,
            box.min.y + view.relativeTarget[1] * size.y,
            box.min.z + view.relativeTarget[2] * size.z
          );
        } else {
          const dv = view.dir ?? [0.75, 0.4, 1];
          const dirVec = new THREE.Vector3(dv[0], dv[1], dv[2]);
          if (dirVec.lengthSq() < 1e-8) dirVec.set(0, 0, 1);
          dirVec.normalize();
          const radius = Math.max(0.05, size.length() * 0.5 * margin);
          const halfFovRad = (b.camera.fov * Math.PI) / 360;
          const dist = radius / Math.max(0.05, Math.sin(halfFovRad));
          camTarget = center.clone();
          camPos = center.clone().addScaledVector(dirVec, dist);
        }

        if (useOrtho) {
          const aspect = w / h;
          const viewDir = camTarget.clone().sub(camPos).normalize();
          const upHint =
            Math.abs(viewDir.y) > 0.98
              ? new THREE.Vector3(0, 0, -1)
              : new THREE.Vector3(0, 1, 0);
          orthoCam.up.copy(upHint);
          const camDist = Math.max(0.5, size.length() * 2.5);
          orthoCam.position.copy(camTarget).addScaledVector(viewDir.clone().negate(), camDist);
          orthoCam.lookAt(camTarget);
          orthoCam.updateMatrixWorld(true);

          // Proyectar los 8 vértices de la caja al espacio cámara para ajustar frustum exacto
          let minX = Infinity,
            maxX = -Infinity,
            minY = Infinity,
            maxY = -Infinity;
          if (!box.isEmpty()) {
            const invMat = orthoCam.matrixWorldInverse;
            const corner = new THREE.Vector3();
            for (let ix = 0; ix < 2; ix++) {
              for (let iy = 0; iy < 2; iy++) {
                for (let iz = 0; iz < 2; iz++) {
                  corner
                    .set(
                      ix ? box.max.x : box.min.x,
                      iy ? box.max.y : box.min.y,
                      iz ? box.max.z : box.min.z
                    )
                    .applyMatrix4(invMat);
                  minX = Math.min(minX, corner.x);
                  maxX = Math.max(maxX, corner.x);
                  minY = Math.min(minY, corner.y);
                  maxY = Math.max(maxY, corner.y);
                }
              }
            }
          } else {
            minX = -1;
            maxX = 1;
            minY = -1;
            maxY = 1;
          }

          let spanW = Math.max(0.05, (maxX - minX) * margin);
          let spanH = Math.max(0.05, (maxY - minY) * margin);
          if (spanW / spanH < aspect) spanW = spanH * aspect;
          else spanH = spanW / aspect;

          const midX = (minX + maxX) * 0.5;
          const midY = (minY + maxY) * 0.5;
          orthoCam.left = midX - spanW * 0.5;
          orthoCam.right = midX + spanW * 0.5;
          orthoCam.top = midY + spanH * 0.5;
          orthoCam.bottom = midY - spanH * 0.5;
          orthoCam.near = 0.01;
          orthoCam.far = camDist + size.length() * 4;
          orthoCam.updateProjectionMatrix();

          b.renderer.render(b.scene, orthoCam);
        } else {
          b.camera.aspect = w / h;
          b.camera.position.copy(camPos);
          b.camera.lookAt(camTarget);
          const dist = camPos.distanceTo(camTarget);
          b.camera.near = Math.max(0.01, Math.min(0.05, dist * 0.01));
          b.camera.far = Math.max(120, dist * 6);
          b.camera.updateProjectionMatrix();
          b.renderer.render(b.scene, b.camera);
        }

        const dataUrl = b.renderer.domElement.toDataURL(mimeType, quality);
        results.push({
          name: view.name,
          dataUrl,
          width: w,
          height: h,
          orthographic: useOrtho,
          silhouette: useSilhouette,
        });
      }
    } finally {
      whiteSilhouetteMat.dispose();
      savedMeshes.forEach((st, m) => {
        m.material = st.material;
        m.visible = st.visible;
      });
      savedOutlines.forEach((vis, om) => {
        om.visible = vis;
      });
      b.scene.background = prevBg instanceof THREE.Color ? prevBg.clone() : prevBg;
      if (pedestalGroup) pedestalGroup.visible = prevPedestalVisible;

      if (mixer && savedActionState.length > 0) {
        mixer.stopAllAction();
        for (const st of savedActionState) {
          if (st.enabled) {
            st.action.reset();
            st.action.enabled = true;
            st.action.setEffectiveWeight(st.weight);
            st.action.paused = st.paused;
            st.action.play();
            st.action.time = st.time;
          }
        }
        mixer.update(0);
        b.modelGroup.updateMatrixWorld(true);
        b.setActiveAnimation(activeAnimNameBefore);
      }

      b.renderer.setPixelRatio(prevPixelRatio);
      b.renderer.setSize(prevSize.x, prevSize.y, false);
      b.camera.position.copy(prevCamPos);
      b.controls.target.copy(prevCamTarget);
      b.camera.fov = prevCamFov;
      b.camera.near = prevCamNear;
      b.camera.far = prevCamFar;
      b.camera.aspect = prevCamAspect;
      b.camera.updateProjectionMatrix();
      renderNow(b);
    }

    return results;
  };

  return {
    version: '3.0-phase3',
    capabilities: [
      'runScript',
      'loadGlb',
      'clearScene',
      'setRenderOptions',
      'getRenderOptions',
      'inspectScene',
      'modifyObject',
      'removeObject',
      'setAnimationPose',
      'renderViews',
      'animate',
      'booleanOp',
      'createSdf',
      'unwrapUVs',
      'setOrigin',
      'applyVoxelSkin',
      'createHuman',
      'bakePbr',
      'scatter',
      'analyzeQuality',
      'exportGLB',
      'frameModel',
      'setCameraPose',
      'worldPosOf',
      'modelBox',
      'worldBox',
      'materialOf',
      'captureDataUrl',
      'pyodide-cpython',
      'manifold-boolean',
      'sdf-levelset',
      'xatlas-uv',
      'voxel-skinning',
      'mpfb2-human',
      'pbr-baker',
      'poisson-scatter',
      'quality-analyzer',
    ],
    frameModel,
    setCameraPose,
    worldPosOf,
    modelBox,
    worldBox,
    materialOf,
    captureDataUrl,
    runScript: async (code, opts) => {
      const b = requireBridge();
      const res = await b.runScript(code, opts);
      if (opts?.frame === false) {
        renderNow(b);
      }
      return {
        ...res,
        scene: inspectScene(),
      };
    },
    loadGlb: async (data, filename = 'modelo.glb') => {
      const b = requireBridge();
      const bytes = decodeBase64ToBytes(data);
      await b.loadGlb(bytes, filename);
      renderNow(b);
      return inspectScene();
    },
    clearScene: () => {
      const b = requireBridge();
      b.clearScene();
      renderNow(b);
      return inspectScene();
    },
    setRenderOptions,
    getRenderOptions,
    inspectScene,
    modifyObject: (nameOrPrefix, patch) => {
      const b = requireBridge();
      const matches = findMatchingObjects(b.modelGroup, nameOrPrefix);
      const names: string[] = [];

      for (const obj of matches) {
        names.push(obj.name || nameOrPrefix);
        if (patch.position) obj.position.set(patch.position[0], patch.position[1], patch.position[2]);
        if (patch.rotation) obj.rotation.set(patch.rotation[0], patch.rotation[1], patch.rotation[2]);
        if (patch.scale) obj.scale.set(patch.scale[0], patch.scale[1], patch.scale[2]);
        if (patch.visible !== undefined) obj.visible = patch.visible;

        if (patch.material && (obj as THREE.Mesh).isMesh) {
          const mesh = obj as THREE.Mesh;
          const targets = new Set<THREE.Material>();
          const addMats = (m: THREE.Material | THREE.Material[] | undefined) => {
            if (!m) return;
            if (Array.isArray(m)) m.forEach((x) => targets.add(x));
            else targets.add(m);
          };
          addMats(mesh.material);
          addMats(mesh.userData?.originalMaterial as THREE.Material | THREE.Material[] | undefined);

          targets.forEach((mat) => {
            const std = mat as THREE.MeshStandardMaterial;
            if (patch.material?.color !== undefined && std.color) {
              std.color.copy(parseColorPatch(patch.material.color));
            }
            if (patch.material?.roughness !== undefined && 'roughness' in std) {
              std.roughness = Math.max(0, Math.min(1, patch.material.roughness));
            }
            if (patch.material?.metalness !== undefined && 'metalness' in std) {
              std.metalness = Math.max(0, Math.min(1, patch.material.metalness));
            }
            if (patch.material?.opacity !== undefined) {
              std.opacity = Math.max(0, Math.min(1, patch.material.opacity));
            }
            if (patch.material?.transparent !== undefined) {
              std.transparent = patch.material.transparent;
            }
            if (patch.material?.emissive !== undefined && std.emissive) {
              std.emissive.copy(parseColorPatch(patch.material.emissive));
            }
            if (patch.material?.emissiveIntensity !== undefined && 'emissiveIntensity' in std) {
              std.emissiveIntensity = Math.max(0, patch.material.emissiveIntensity);
            }
            std.needsUpdate = true;
          });
        }
      }

      if (matches.length > 0) {
        b.recalcPolyStats();
        b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
        renderNow(b);
      }

      return { matched: matches.length, names, scene: inspectScene() };
    },
    removeObject: (nameOrPrefix) => {
      const b = requireBridge();
      const matches = findMatchingObjects(b.modelGroup, nameOrPrefix);
      const names: string[] = [];
      for (const obj of matches) {
        names.push(obj.name || nameOrPrefix);
        b.disposeOutlineForObject(obj);
        obj.traverse((child) => {
          if ((child as THREE.Mesh).isMesh) {
            (child as THREE.Mesh).geometry?.dispose();
          }
        });
        obj.removeFromParent();
      }
      if (matches.length > 0) {
        b.recalcPolyStats();
        b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
        renderNow(b);
      }
      return { removed: matches.length, names, scene: inspectScene() };
    },
    setAnimationPose,
    renderViews,
    animate: async (type, opts) => {
      const b = requireBridge();
      const res = await b.animateModel(type, opts);
      renderNow(b);
      return {
        ...res,
        scene: inspectScene(),
      };
    },
    booleanOp: async (op, baseName, toolNames, opts) => {
      const b = requireBridge();
      const baseMatch = findMatchingObjects(b.modelGroup, baseName).find(
        (o) => (o as THREE.Mesh).isMesh
      ) as THREE.Mesh | undefined;
      if (!baseMatch) {
        throw new Error(`booleanOp: no se encontró malla base '${baseName}'`);
      }
      const toolList = Array.isArray(toolNames) ? toolNames : [toolNames];
      const toolMeshes: THREE.Mesh[] = [];
      for (const tn of toolList) {
        const tm = findMatchingObjects(b.modelGroup, tn).find(
          (o) => (o as THREE.Mesh).isMesh
        ) as THREE.Mesh | undefined;
        if (tm) toolMeshes.push(tm);
      }
      if (toolMeshes.length === 0) {
        throw new Error(`booleanOp: no se encontraron herramientas '${toolList.join(', ')}'`);
      }
      b.modelGroup.updateMatrixWorld(true);
      const worldGeo = await booleanGeometries(
        op,
        baseMatch.geometry,
        toolMeshes.map((t) => t.geometry),
        {
          baseMatrix: baseMatch.matrixWorld,
          toolMatrices: toolMeshes.map((t) => t.matrixWorld),
          creaseAngleDeg: opts?.creaseAngleDeg ?? 35,
        }
      );
      worldGeo.applyMatrix4(baseMatch.matrixWorld.clone().invert());
      worldGeo.computeBoundingBox();
      worldGeo.computeBoundingSphere();
      baseMatch.geometry.dispose();
      baseMatch.geometry = worldGeo;
      if (baseMatch.userData?.outlineMesh) {
        (baseMatch.userData.outlineMesh as THREE.Mesh).geometry = worldGeo;
      }
      if (opts?.hideTools !== false) {
        for (const tm of toolMeshes) {
          tm.visible = false;
        }
      }
      b.recalcPolyStats();
      b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
      renderNow(b);
      const triCount = worldGeo.index
        ? Math.floor(worldGeo.index.count / 3)
        : Math.floor((worldGeo.getAttribute('position')?.count || 0) / 3);
      return {
        ok: true,
        baseMesh: baseMatch.name,
        op,
        triangles: triCount,
        scene: inspectScene(),
      };
    },
    createSdf: async (name, tree, opts) => {
      const b = requireBridge();
      const geo = await buildSdfGeometry(tree, opts?.bounds, opts?.edgeLength);
      const mat = new THREE.MeshStandardMaterial({
        color: new THREE.Color(opts?.color || '#38bdf8'),
        roughness: opts?.roughness ?? 0.35,
        metalness: opts?.metalness ?? 0.1,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.name = name || 'SDF_Mesh';
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      b.modelGroup.add(mesh);
      b.recalcPolyStats();
      b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
      renderNow(b);
      const verts = geo.getAttribute('position')?.count ?? 0;
      const tris = geo.index ? Math.floor(geo.index.count / 3) : Math.floor(verts / 3);
      return {
        ok: true,
        name: mesh.name,
        vertices: verts,
        triangles: tris,
        scene: inspectScene(),
      };
    },
    unwrapUVs: async (targetName, opts) => {
      const b = requireBridge();
      const unwrapOpts = {
        chartOptions: { maxIterations: opts?.maxIterations ?? 1 },
        packOptions: { padding: opts?.padding ?? 2, bilinear: true },
      };
      let meshCount = 0;
      let chartCount = 0;
      let skippedCount = 0;
      let width = 0;
      let height = 0;
      if (targetName) {
        const matches = findMatchingObjects(b.modelGroup, targetName);
        for (const obj of matches) {
          if ((obj as THREE.Mesh).isMesh && (obj as THREE.Mesh).geometry) {
            const m = obj as THREE.Mesh;
            const res = await unwrapGeometryUVs(m.geometry, unwrapOpts);
            if (res.chartCount > 0) {
              m.geometry.dispose();
              m.geometry = res.geometry;
              meshCount++;
              chartCount += res.chartCount;
              width = res.width;
              height = res.height;
            } else {
              res.geometry.dispose();
              skippedCount++;
            }
          } else {
            const sub = await unwrapObjectUVs(obj, unwrapOpts);
            meshCount += sub.meshCount;
            chartCount += sub.chartCount;
            skippedCount += sub.skippedCount;
            width = sub.width || width;
            height = sub.height || height;
          }
        }
      } else {
        const all = await unwrapObjectUVs(b.modelGroup, unwrapOpts);
        meshCount = all.meshCount;
        chartCount = all.chartCount;
        skippedCount = all.skippedCount;
        width = all.width;
        height = all.height;
      }
      b.recalcPolyStats();
      renderNow(b);
      return {
        ok: true,
        meshCount,
        chartCount,
        skippedCount,
        width,
        height,
        scene: inspectScene(),
      };
    },
    setOrigin: (targetName, mode = 'ORIGIN_GEOMETRY', anchor = 'center') => {
      const b = requireBridge();
      const matches = findMatchingObjects(b.modelGroup, targetName);
      const names: string[] = [];
      for (const obj of matches) {
        names.push(obj.name || targetName);
        applyOriginSet(obj, mode, undefined, anchor);
      }
      if (matches.length > 0) {
        b.recalcPolyStats();
        b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
        renderNow(b);
      }
      return { matched: matches.length, names, scene: inspectScene() };
    },
    applyVoxelSkin: (meshName, opts) => {
      const b = requireBridge();
      const match = findMatchingObjects(b.modelGroup, meshName).find(
        (o) => (o as THREE.SkinnedMesh).isSkinnedMesh
      ) as THREE.SkinnedMesh | undefined;
      if (!match || !match.skeleton) {
        throw new Error(`applyVoxelSkin: no se encontró SkinnedMesh '${meshName}' con esqueleto`);
      }
      match.skeleton.pose();
      match.updateMatrixWorld(true);
      const invMesh = match.matrixWorld.clone().invert();
      const bones = match.skeleton.bones;
      const rig: HumanRig = {
        bones: bones.map((bone) => {
          const p = bone.parent && (bone.parent as THREE.Bone).isBone ? (bone.parent as THREE.Bone) : null;
          const headW = new THREE.Vector3();
          bone.getWorldPosition(headW);
          headW.applyMatrix4(invMesh);
          const childBone = bone.children.find((c) => (c as THREE.Bone).isBone) as THREE.Bone | undefined;
          const tailW = childBone
            ? childBone.getWorldPosition(new THREE.Vector3()).applyMatrix4(invMesh)
            : headW.clone().add(new THREE.Vector3(0, 0.15, 0));
          return {
            name: bone.name,
            parent: p ? p.name : null,
            head: [headW.x, headW.y, headW.z],
            tail: [tailW.x, tailW.y, tailW.z],
          };
        }),
      };
      if ((opts?.method ?? 'voxel_heat') === 'voxel_heat') {
        const skin = computeVoxelHeatSkinWeights(match.geometry, rig, {
          gridResolution: opts?.gridResolution ?? 44,
          iterations: opts?.iterations ?? 40,
        });
        match.geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(skin.index, 4));
        match.geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(skin.weight, 4));
      }
      renderNow(b);
      return {
        ok: true,
        meshName: match.name,
        boneCount: bones.length,
        scene: inspectScene(),
      };
    },
    createHuman: async (params) => {
      const b = requireBridge();
      let resolved: Partial<MpfbHumanParams> = {};
      if (typeof params === 'string') {
        const trimmed = params.trim();
        const preset = MPFB_PRESETS.find((p) => p.id === trimmed);
        if (preset) {
          resolved = preset.params;
        } else if (trimmed.startsWith('{')) {
          resolved = JSON.parse(trimmed) as Partial<MpfbHumanParams>;
        } else {
          resolved = { mhmText: params };
        }
      } else if (params) {
        resolved = params;
      }
      const res = await buildMpfbHuman(resolved);
      if (b.mountMpfbHuman) {
        b.mountMpfbHuman(res, resolved);
      } else {
        b.clearScene();
        b.setModelName(res.group.name || 'MPFB_Human');
        b.modelGroup.add(res.group);
        b.recalcPolyStats();
      }
      frameModel();
      renderNow(b);
      return {
        ok: true,
        stats: res.stats,
        boneNames: res.boneNames,
        animations: res.animations.map((c) => c.name),
        scene: inspectScene(),
      };
    },
    bakePbr: async (opts) => {
      const b = requireBridge();
      const targetName = opts?.targetName;
      const targetObj = targetName
        ? findMatchingObjects(b.modelGroup, targetName)[0] ?? b.modelGroup
        : b.modelGroup;
      const res = await bakePbrForObject(targetObj, {
        skipSkinned: true,
        ...opts,
      });
      b.applyRenderOptionsSync({ shadingMode: 'pbr' });
      b.recalcPolyStats();
      renderNow(b);
      return {
        ok: true,
        ...res,
        scene: inspectScene(),
      };
    },
    scatter: (surfaceName, instanceName, opts) => {
      const b = requireBridge();
      const surf = findMatchingObjects(b.modelGroup, surfaceName).find(
        (o) => (o as THREE.Mesh).isMesh || o.children.length > 0
      );
      const inst = findMatchingObjects(b.modelGroup, instanceName).find(
        (o) => (o as THREE.Mesh).isMesh || o.children.length > 0
      );
      if (!surf) throw new Error(`scatter: superficie '${surfaceName}' no encontrada`);
      if (!inst) throw new Error(`scatter: instancia '${instanceName}' no encontrada`);
      const res = scatterOnSurface(surf, inst, opts);
      b.modelGroup.add(res.group);
      b.recalcPolyStats();
      b.envManager?.fitShadowsToBox(computeCleanModelBox(b.modelGroup));
      renderNow(b);
      return {
        ok: true,
        ...res,
        scene: inspectScene(),
      };
    },
    analyzeQuality: () => {
      const b = requireBridge();
      return analyzeSceneQuality(b.modelGroup);
    },
    exportGLB: async (opts) => {
      const b = requireBridge();
      const res = await exportSceneToGLB(b.modelGroup, b.getClips(), {
        modelName: b.getModelName(),
        ...opts,
      });
      return {
        base64: bytesToBase64(res.bytes),
        byteLength: res.bytes.byteLength,
        filename: res.filename,
        report: res.report,
      };
    },
  };
}
