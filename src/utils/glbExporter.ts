import * as THREE from 'three';
import { exportHumanToGLBBytes } from '../human/exportHuman';
import { compressGlbWithDraco } from './dracoCompress';
import {
  analyzeGlbZones,
  optimizeGlb,
  parseGlb,
  summarizeGlb,
  type SizeBreakdown,
  type ZonePlan,
} from './glbZoneOptimizer';

export type ExportPresetId = 'completo' | 'high' | 'medium' | 'low' | 'minimum' | 'juego';

export interface ExportPresetSpec {
  id: ExportPresetId;
  label: string;
  shortLabel: string;
  triangleRatio: number;
  maxTextureSize: number;
  jpegQuality: number;
  stripGround: boolean;
}

export const EXPORT_PRESET_SPECS: Record<ExportPresetId, ExportPresetSpec> = {
  completo: {
    id: 'completo',
    label: '💎 Completo (100%)',
    shortLabel: 'Completo',
    triangleRatio: 1.0,
    maxTextureSize: 0,
    jpegQuality: 0.92,
    stripGround: false,
  },
  juego: {
    id: 'juego',
    label: '🎮 Juego (Optimizado)',
    shortLabel: 'Juego',
    triangleRatio: 1.0,
    maxTextureSize: 1024,
    jpegQuality: 0.85,
    stripGround: true,
  },
  high: {
    id: 'high',
    label: '✨ High (Alta · 75%)',
    shortLabel: 'High',
    triangleRatio: 0.75,
    maxTextureSize: 384,
    jpegQuality: 0.88,
    stripGround: false,
  },
  medium: {
    id: 'medium',
    label: '⚖️ Medium (Media · 50%)',
    shortLabel: 'Medium',
    triangleRatio: 0.5,
    maxTextureSize: 256,
    jpegQuality: 0.84,
    stripGround: false,
  },
  low: {
    id: 'low',
    label: '⚡ Low (Ligero · 28%)',
    shortLabel: 'Low',
    triangleRatio: 0.28,
    maxTextureSize: 128,
    jpegQuality: 0.78,
    stripGround: false,
  },
  minimum: {
    id: 'minimum',
    label: '🪶 Minimum (Mínimo · 14%)',
    shortLabel: 'Minimum',
    triangleRatio: 0.14,
    maxTextureSize: 64,
    jpegQuality: 0.72,
    stripGround: false,
  },
};

export interface UnifiedExportOptions {
  preset?: ExportPresetId;
  modelName?: string;
  mergeByMaterial?: boolean;
  stripGround?: boolean;
  recompressOpaqueImages?: boolean;
  maxTextureSize?: number;
  jpegQuality?: number;
  compactSkin?: boolean;
  triangleRatio?: number;
  dedupImages?: boolean;
  draco?: boolean;
}

export interface GlbImageDetail {
  index: number;
  mimeType: string;
  width: number | null;
  height: number | null;
  bytes: number;
}

export interface GlbExportReport {
  preset: ExportPresetId;
  filename: string;
  rootName: string;
  byteLength: number;
  beforeBytes: number;
  triangles: number;
  vertices: number;
  meshes: number;
  materials: number;
  images: number;
  imageDetails: GlbImageDetail[];
  skins: number;
  animations: string[];
  extensionsUsed: string[];
  breakdown: SizeBreakdown;
  dracoApplied: boolean;
  notes: string[];
  warnings: string[];
}

export interface UnifiedExportResult {
  bytes: Uint8Array;
  filename: string;
  report: GlbExportReport;
}

function readImageDimensions(bytes: Uint8Array, mime: string): [number, number] | null {
  if (bytes.byteLength < 24) return null;
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (mime === 'image/png') {
    return [dv.getUint32(16), dv.getUint32(20)];
  }
  if (mime === 'image/jpeg') {
    let o = 2;
    while (o + 9 < bytes.byteLength) {
      if (bytes[o] !== 0xff) {
        o++;
        continue;
      }
      const marker = bytes[o + 1];
      if (marker === 0xd8 || marker === 0xd9) {
        o += 2;
        continue;
      }
      if (o + 4 > bytes.byteLength) break;
      const len = dv.getUint16(o + 2);
      if (marker >= 0xc0 && marker <= 0xc3 && o + 9 < bytes.byteLength) {
        return [dv.getUint16(o + 7), dv.getUint16(o + 5)];
      }
      if (len < 2) break;
      o += 2 + len;
    }
  }
  return null;
}

export function inspectGlbBytes(bytes: Uint8Array): Omit<GlbExportReport, 'preset' | 'filename' | 'beforeBytes' | 'dracoApplied' | 'notes'> {
  const exactBuf = bytes.slice().buffer;
  const { json, bin } = parseGlb(exactBuf);
  const summary = summarizeGlb(json, bytes.byteLength);

  const sceneIdx = typeof json.scene === 'number' ? json.scene : 0;
  const sceneNodeIdx = json.scenes?.[sceneIdx]?.nodes?.[0];
  const rootName =
    (typeof sceneNodeIdx === 'number' && json.nodes?.[sceneNodeIdx]?.name) ||
    json.nodes?.[0]?.name ||
    'Salon3D_Modelo';

  let vertices = 0;
  let totalPrimitives = 0;
  let unindexedCount = 0;
  let missingUvCount = 0;

  for (const m of json.meshes || []) {
    for (const p of m.primitives || []) {
      totalPrimitives++;
      const posIdx = p.attributes?.POSITION;
      if (typeof posIdx === 'number' && json.accessors?.[posIdx]) {
        vertices += json.accessors[posIdx].count || 0;
      }
      if (p.indices === undefined) {
        unindexedCount++;
      }
      if (typeof p.material === 'number' && json.materials?.[p.material]) {
        const mat = json.materials[p.material];
        const pbr = mat.pbrMetallicRoughness || {};
        const usesTex0 =
          (pbr.baseColorTexture && (pbr.baseColorTexture.texCoord ?? 0) === 0) ||
          (pbr.metallicRoughnessTexture && (pbr.metallicRoughnessTexture.texCoord ?? 0) === 0) ||
          (mat.normalTexture && (mat.normalTexture.texCoord ?? 0) === 0) ||
          (mat.emissiveTexture && (mat.emissiveTexture.texCoord ?? 0) === 0) ||
          (mat.occlusionTexture && (mat.occlusionTexture.texCoord ?? 0) === 0);
        if (usesTex0 && p.attributes?.TEXCOORD_0 === undefined) {
          missingUvCount++;
        }
      }
    }
  }

  const imageDetails: GlbImageDetail[] = [];
  let oversizedImages = 0;
  (json.images || []).forEach((im: Record<string, unknown>, idx: number) => {
    const bvIdx = typeof im.bufferView === 'number' ? im.bufferView : -1;
    const bv = bvIdx >= 0 ? json.bufferViews?.[bvIdx] : null;
    const byteLen = bv ? Number(bv.byteLength || 0) : 0;
    const mime = typeof im.mimeType === 'string' ? im.mimeType : 'image/png';
    let width: number | null = null;
    let height: number | null = null;
    if (bv && byteLen > 0) {
      const start = Number(bv.byteOffset || 0);
      const slice = bin.subarray(start, start + byteLen);
      const dims = readImageDimensions(slice, mime);
      if (dims) {
        width = dims[0];
        height = dims[1];
        if (width > 2048 || height > 2048) oversizedImages++;
      }
    }
    imageDetails.push({ index: idx, mimeType: mime, width, height, bytes: byteLen });
  });

  let opaqueWithAlphaCount = 0;
  for (const mat of json.materials || []) {
    const alphaMode = mat?.alphaMode || 'OPAQUE';
    const bcf = mat?.pbrMetallicRoughness?.baseColorFactor;
    if (alphaMode === 'OPAQUE' && Array.isArray(bcf) && typeof bcf[3] === 'number' && bcf[3] < 0.99) {
      opaqueWithAlphaCount++;
    }
  }

  const warnings: string[] = [];
  if (unindexedCount > 0) {
    warnings.push(`${unindexedCount} primitiva(s) sin índice de vértices.`);
  }
  if (totalPrimitives > 40) {
    warnings.push(`Número elevado de draw calls (${totalPrimitives} primitivas).`);
  }
  if (oversizedImages > 0) {
    warnings.push(`${oversizedImages} imagen(es) superan los 2048 px.`);
  }
  if (missingUvCount > 0) {
    warnings.push(`${missingUvCount} primitiva(s) tienen textura sin atributo TEXCOORD_0.`);
  }
  if (opaqueWithAlphaCount > 0) {
    warnings.push(`${opaqueWithAlphaCount} material(es) con alphaMode OPAQUE pero alfa < 1.`);
  }

  return {
    rootName,
    byteLength: bytes.byteLength,
    triangles: summary.triangles,
    vertices,
    meshes: summary.meshes,
    materials: summary.materials,
    images: summary.images,
    imageDetails,
    skins: summary.skins,
    animations: summary.animations,
    extensionsUsed: Array.isArray(json.extensionsUsed) ? [...json.extensionsUsed] : [],
    breakdown: summary.size,
    warnings,
  };
}

function buildExportFilename(modelName: string | undefined, preset: ExportPresetId, draco: boolean): string {
  const base = (modelName || 'salon3d_modelo')
    .trim()
    .replace(/\.glb$/i, '')
    .replace(/[^a-zA-Z0-9_-]+/g, '_')
    .replace(/^_+|_+$/g, '') || 'salon3d_modelo';
  return `${base}_${preset}${draco ? '_draco' : ''}.glb`;
}

export async function exportSceneToGLB(
  root: THREE.Object3D,
  animations: THREE.AnimationClip[] = [],
  options: UnifiedExportOptions = {}
): Promise<UnifiedExportResult> {
  const preset: ExportPresetId = options.preset && EXPORT_PRESET_SPECS[options.preset] ? options.preset : 'completo';
  const spec = EXPORT_PRESET_SPECS[preset];

  const targetObj = root.children.length === 1 ? root.children[0] : root;
  targetObj.traverse((o) => {
    const sk = (o as THREE.SkinnedMesh).skeleton;
    if (sk) sk.pose();
  });

  const rawBytes = await exportHumanToGLBBytes(targetObj, animations, {
    rootName: options.modelName,
    mergeByMaterial: options.mergeByMaterial ?? true,
    stripGround: options.stripGround ?? spec.stripGround,
  });

  let finalBytes = rawBytes;
  const notes: string[] = [];

  const maxTextureSize = options.maxTextureSize ?? spec.maxTextureSize;
  const jpegQuality = options.jpegQuality ?? spec.jpegQuality;
  const compactSkin = options.compactSkin ?? true;
  const triangleRatio = options.triangleRatio ?? spec.triangleRatio;
  const dedupImages = options.dedupImages ?? true;
  const recompressOpaqueImages = options.recompressOpaqueImages ?? true;

  try {
    const copyBuf = rawBytes.slice().buffer;
    const analysis = analyzeGlbZones(copyBuf);
    const plans = new Map<number, ZonePlan>();
    for (const z of analysis.zones) {
      plans.set(z.index, {
        choice: { kind: 'keep' },
        maxSize: maxTextureSize > 0 ? maxTextureSize : 0,
      });
    }
    const opt = await optimizeGlb(copyBuf, plans, {
      jpegQuality,
      compactSkin,
      triangleRatio,
      dedupImages,
      recompressOpaqueImages,
    });
    finalBytes = opt.bytes;
    notes.push(...opt.notes);
  } catch (optErr) {
    console.warn('Optimizador GLB omitido, usando exportación directa:', optErr);
    finalBytes = rawBytes;
    notes.push('Optimizador post-exportación omitido para preservar integridad.');
  }

  let dracoApplied = false;
  if (options.draco) {
    const dr = await compressGlbWithDraco(finalBytes);
    finalBytes = dr.bytes;
    dracoApplied = true;
    notes.push(
      `Draco aplicado: ${(dr.before / 1048576).toFixed(2)} → ${(dr.after / 1048576).toFixed(2)} MB`
    );
  }

  const filename = buildExportFilename(options.modelName, preset, dracoApplied);
  const inspected = inspectGlbBytes(finalBytes);

  return {
    bytes: finalBytes,
    filename,
    report: {
      preset,
      filename,
      beforeBytes: rawBytes.byteLength,
      dracoApplied,
      notes,
      ...inspected,
    },
  };
}
