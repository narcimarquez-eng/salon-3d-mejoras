/**
 * Motor nativo de generación humana basado en assets CC0 1.0 de MakeHuman / MPFB2.
 * Opera 100% en navegador (sin binario de Blender ni código GPLv3).
 */
import * as THREE from 'three';
import { createHumanAnimationClips, type HumanRig, type RigBone } from './humanRig';

export type MpfbRigType = 'salon' | 'mixamo' | 'game_engine' | 'none';
export type MpfbClothingMode = 'basewear' | 'none';

export interface MpfbRaceWeights {
  african: number;
  asian: number;
  caucasian: number;
}

export interface MpfbExpressions {
  Smile?: number;
  Frown?: number;
  BlinkL?: number;
  BlinkR?: number;
  BrowsUp?: number;
  MouthOpen?: number;
}

export interface MpfbHumanParams {
  name?: string;
  gender?: number; // 0 = femenino, 1 = masculino
  age?: number; // 0 = bebé, 0.1875 = niño, 0.5 = joven, 1 = mayor
  muscle?: number; // 0..1
  weight?: number; // 0..1
  height?: number; // 0..1
  proportions?: number; // 0..1
  race?: Partial<MpfbRaceWeights>;
  fine?: Record<string, number>;
  expressions?: MpfbExpressions;
  rigType?: MpfbRigType;
  clothing?: MpfbClothingMode;
  skinTone?: string; // 'auto' | 'light' | 'medium' | 'tan' | 'dark' | '#RRGGBB'
  eyeColor?: string;
  shirtColor?: string;
  shortsColor?: string;
  mhmText?: string;
  mhcloAssets?: Array<{ mhcloText: string; objText: string; name?: string; color?: string }>;
}

export interface MpfbPreset {
  id: string;
  label: string;
  params: Partial<MpfbHumanParams>;
}

export const MPFB_PRESETS: MpfbPreset[] = [
  {
    id: 'adult_neutral',
    label: 'Adulto Estándar',
    params: {
      gender: 0.5,
      age: 0.48,
      muscle: 0.5,
      weight: 0.5,
      height: 0.52,
      proportions: 0.72,
      race: { african: 0.2, asian: 0.2, caucasian: 0.6 },
      skinTone: 'auto',
    },
  },
  {
    id: 'athletic_male',
    label: 'Atleta Masculino',
    params: {
      gender: 0.96,
      age: 0.45,
      muscle: 0.85,
      weight: 0.42,
      height: 0.72,
      proportions: 0.85,
      race: { african: 0.15, asian: 0.15, caucasian: 0.7 },
      fine: { torsoVShape: 0.45, pectoral: 0.35, jawWidth: 0.25 },
      shirtColor: '#1f4e79',
      shortsColor: '#20262e',
    },
  },
  {
    id: 'athletic_female',
    label: 'Atleta Femenina',
    params: {
      gender: 0.05,
      age: 0.44,
      muscle: 0.7,
      weight: 0.4,
      height: 0.55,
      proportions: 0.88,
      race: { african: 0.2, asian: 0.3, caucasian: 0.5 },
      fine: { waistTrim: 0.35, cheekbones: 0.3 },
      shirtColor: '#8d2d56',
      shortsColor: '#1f232c',
    },
  },
  {
    id: 'senior_mentor',
    label: 'Mayor / Mentor',
    params: {
      gender: 0.85,
      age: 0.88,
      muscle: 0.38,
      weight: 0.58,
      height: 0.46,
      proportions: 0.55,
      race: { african: 0.1, asian: 0.1, caucasian: 0.8 },
      fine: { cheekbones: 0.2, noseLength: 0.2 },
      shirtColor: '#4a5568',
      shortsColor: '#2d3748',
    },
  },
  {
    id: 'child_young',
    label: 'Infantil / Juvenil',
    params: {
      gender: 0.5,
      age: 0.18,
      muscle: 0.35,
      weight: 0.46,
      height: 0.45,
      proportions: 0.6,
      race: { african: 0.2, asian: 0.3, caucasian: 0.5 },
      shirtColor: '#2f855a',
      shortsColor: '#2b394a',
    },
  },
  {
    id: 'stylized_elf',
    label: 'Estilizado / Elfo',
    params: {
      gender: 0.2,
      age: 0.42,
      muscle: 0.55,
      weight: 0.34,
      height: 0.85,
      proportions: 0.95,
      race: { african: 0.05, asian: 0.25, caucasian: 0.7 },
      fine: { earPointed: 1.0, cheekbones: 0.45, eyeSize: 0.25 },
      expressions: { Smile: 0.2 },
      eyeColor: '#2ea89c',
      shirtColor: '#22543d',
      shortsColor: '#2c221e',
    },
  },
];

export interface MpfbFineControlDef {
  key: string;
  label: string;
  category: 'Cara' | 'Cuerpo';
  min: number;
  max: number;
  positiveTargets: string[];
  negativeTargets?: string[];
}

export const MPFB_FINE_CONTROLS: MpfbFineControlDef[] = [
  {
    key: 'headShape',
    label: 'Forma rostro (Redondo / Cuadrado)',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['head-square'],
    negativeTargets: ['head-round'],
  },
  {
    key: 'jawWidth',
    label: 'Ancho mentón / mandíbula',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['chin-width-incr'],
    negativeTargets: ['chin-width-decr'],
  },
  {
    key: 'cheekbones',
    label: 'Pómulos marcados',
    category: 'Cara',
    min: 0,
    max: 1,
    positiveTargets: ['l-cheek-bones-incr', 'r-cheek-bones-incr'],
  },
  {
    key: 'eyeSize',
    label: 'Tamaño de ojos',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['l-eye-scale-incr', 'r-eye-scale-incr'],
    negativeTargets: ['l-eye-scale-decr', 'r-eye-scale-decr'],
  },
  {
    key: 'noseLength',
    label: 'Altura / largo nariz',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['nose-scale-vert-incr'],
    negativeTargets: ['nose-scale-vert-decr'],
  },
  {
    key: 'noseWidth',
    label: 'Ancho nariz',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['nose-scale-horiz-incr'],
    negativeTargets: ['nose-scale-horiz-decr'],
  },
  {
    key: 'mouthWidth',
    label: 'Ancho boca',
    category: 'Cara',
    min: -1,
    max: 1,
    positiveTargets: ['mouth-scale-horiz-incr'],
    negativeTargets: ['mouth-scale-horiz-decr'],
  },
  {
    key: 'lipVolume',
    label: 'Volumen labios',
    category: 'Cara',
    min: 0,
    max: 1,
    positiveTargets: ['mouth-upperlip-volume-incr', 'mouth-lowerlip-volume-incr'],
  },
  {
    key: 'earPointed',
    label: 'Orejas puntiagudas',
    category: 'Cara',
    min: 0,
    max: 1,
    positiveTargets: ['l-ear-shape-pointed', 'r-ear-shape-pointed'],
  },
  {
    key: 'torsoVShape',
    label: 'Torso en V / hombros',
    category: 'Cuerpo',
    min: -1,
    max: 1,
    positiveTargets: ['torso-vshape-incr', 'measure-shoulder-dist-incr'],
    negativeTargets: ['torso-vshape-decr'],
  },
  {
    key: 'pectoral',
    label: 'Pectoral definido',
    category: 'Cuerpo',
    min: 0,
    max: 1,
    positiveTargets: ['torso-muscle-pectoral-incr'],
  },
  {
    key: 'waistTrim',
    label: 'Cintura (Estrecha / Ancha)',
    category: 'Cuerpo',
    min: -1,
    max: 1,
    positiveTargets: ['measure-waist-circ-decr'],
    negativeTargets: ['measure-waist-circ-incr'],
  },
  {
    key: 'hipsSize',
    label: 'Caderas',
    category: 'Cuerpo',
    min: 0,
    max: 1,
    positiveTargets: ['measure-hips-circ-incr'],
  },
  {
    key: 'belly',
    label: 'Abdomen',
    category: 'Cuerpo',
    min: 0,
    max: 1,
    positiveTargets: ['stomach-pregnant-incr'],
  },
];

interface ManifestBoneDef {
  name: string;
  parent: string | null;
  parentIndex: number;
  headIndices: number[];
  tailIndices: number[];
}

interface ManifestSubmeshDef {
  name: 'body' | 'eye_l' | 'eye_r' | 'teeth' | 'top' | 'shorts';
  vertCount: number;
  triCount: number;
}

interface ManifestTargetDef {
  id: string;
  category: string;
  count: number;
  scale: number;
}

interface MpfbManifest {
  version: number;
  source: string;
  scaleToMeters: number;
  baseVertCount: number;
  submeshes: ManifestSubmeshDef[];
  rigs: {
    mixamo: ManifestBoneDef[];
    game_engine: ManifestBoneDef[];
  };
  targets: ManifestTargetDef[];
}

interface ParsedSubmesh {
  name: ManifestSubmeshDef['name'];
  vertCount: number;
  triCount: number;
  vertToBase: Uint16Array;
  uvs: Float32Array;
  indices: Uint16Array;
}

interface ParsedSkin {
  indices: Uint8Array;
  weights: Uint16Array;
}

interface ParsedTarget {
  id: string;
  category: string;
  scale: number;
  vis: Uint16Array;
  dx: Int16Array;
  dy: Int16Array;
  dz: Int16Array;
}

interface LoadedMpfbBundle {
  manifest: MpfbManifest;
  basePositions: Float32Array;
  submeshes: Map<string, ParsedSubmesh>;
  mixamoSkin: ParsedSkin;
  gameEngineSkin: ParsedSkin;
  targets: Map<string, ParsedTarget>;
}

export interface MpfbBuildResult {
  group: THREE.Group;
  skeleton?: THREE.Skeleton;
  humanRig?: HumanRig;
  animations: THREE.AnimationClip[];
  rigType: MpfbRigType;
  boneNames: string[];
  morphedBasePositions: Float32Array;
  stats: {
    heightMeters: number;
    totalTriangles: number;
    boneCount: number;
    activeTargets: number;
    meshNames: string[];
    morphTargetNames: string[];
  };
}

let bundlePromise: Promise<LoadedMpfbBundle> | null = null;

function resolveMpfbBaseUrl(): string {
  const base =
    (typeof import.meta !== 'undefined' &&
      (import.meta as { env?: { BASE_URL?: string } }).env?.BASE_URL) ||
    '/';
  return base.endsWith('/') ? `${base}mpfb/` : `${base}/mpfb/`;
}

async function gunzipBuffer(resp: Response): Promise<ArrayBuffer> {
  if (!resp.ok) {
    throw new Error(`No se pudo descargar recurso MPFB2 (${resp.status} ${resp.url})`);
  }
  const raw = await resp.arrayBuffer();
  const bytes = new Uint8Array(raw);
  const isGzip = bytes.length >= 2 && bytes[0] === 0x1f && bytes[1] === 0x8b;
  if (!isGzip) return raw;

  const Decomp = (
    globalThis as unknown as { DecompressionStream?: new (fmt: string) => TransformStream }
  ).DecompressionStream;
  if (Decomp) {
    const stream = new Blob([raw]).stream().pipeThrough(new Decomp('gzip'));
    return await new Response(stream).arrayBuffer();
  }
  throw new Error('DecompressionStream("gzip") no está disponible en este entorno');
}

function align4(offset: number): number {
  return (offset + 3) & ~3;
}

export async function loadMpfbAssets(): Promise<LoadedMpfbBundle> {
  if (bundlePromise) return bundlePromise;
  bundlePromise = (async () => {
    const baseUrl = resolveMpfbBaseUrl();
    const [manifestResp, baseResp, targetsResp] = await Promise.all([
      fetch(`${baseUrl}manifest.json`),
      fetch(`${baseUrl}base.binz`),
      fetch(`${baseUrl}targets.binz`),
    ]);
    if (!manifestResp.ok) {
      throw new Error(`No se pudo cargar ${baseUrl}manifest.json (${manifestResp.status})`);
    }
    const manifest = (await manifestResp.json()) as MpfbManifest;
    const [baseBuf, targetsBuf] = await Promise.all([
      gunzipBuffer(baseResp),
      gunzipBuffer(targetsResp),
    ]);

    let off = 0;
    const baseVertFloats = manifest.baseVertCount * 3;
    const basePositions = new Float32Array(baseBuf, off, baseVertFloats);
    off = align4(off + baseVertFloats * 4);

    const submeshes = new Map<string, ParsedSubmesh>();
    for (const sm of manifest.submeshes) {
      const vertToBase = new Uint16Array(baseBuf, off, sm.vertCount);
      off = align4(off + sm.vertCount * 2);

      const uvs = new Float32Array(baseBuf, off, sm.vertCount * 2);
      off = align4(off + sm.vertCount * 2 * 4);

      const idxCount = sm.triCount * 3;
      const indices = new Uint16Array(baseBuf, off, idxCount);
      off = align4(off + idxCount * 2);

      submeshes.set(sm.name, {
        name: sm.name,
        vertCount: sm.vertCount,
        triCount: sm.triCount,
        vertToBase,
        uvs,
        indices,
      });
    }

    const skinElemCount = manifest.baseVertCount * 4;
    const mixamoIdx = new Uint8Array(baseBuf, off, skinElemCount);
    off = align4(off + skinElemCount);
    const mixamoWt = new Uint16Array(baseBuf, off, skinElemCount);
    off = align4(off + skinElemCount * 2);

    const geIdx = new Uint8Array(baseBuf, off, skinElemCount);
    off = align4(off + skinElemCount);
    const geWt = new Uint16Array(baseBuf, off, skinElemCount);

    const targets = new Map<string, ParsedTarget>();
    let tOff = 0;
    for (const tm of manifest.targets) {
      const c = tm.count;
      if (c === 0) {
        targets.set(tm.id, {
          id: tm.id,
          category: tm.category,
          scale: tm.scale,
          vis: new Uint16Array(0),
          dx: new Int16Array(0),
          dy: new Int16Array(0),
          dz: new Int16Array(0),
        });
        continue;
      }
      const deltaVis = new Uint16Array(targetsBuf, tOff, c);
      tOff += c * 2;
      const vis = new Uint16Array(c);
      let acc = 0;
      for (let i = 0; i < c; i++) {
        acc += deltaVis[i];
        vis[i] = acc;
      }
      const dx = new Int16Array(targetsBuf, tOff, c);
      tOff += c * 2;
      const dy = new Int16Array(targetsBuf, tOff, c);
      tOff += c * 2;
      const dz = new Int16Array(targetsBuf, tOff, c);
      tOff += c * 2;
      targets.set(tm.id, {
        id: tm.id,
        category: tm.category,
        scale: tm.scale,
        vis,
        dx,
        dy,
        dz,
      });
    }

    return {
      manifest,
      basePositions,
      submeshes,
      mixamoSkin: { indices: mixamoIdx, weights: mixamoWt },
      gameEngineSkin: { indices: geIdx, weights: geWt },
      targets,
    };
  })().catch((err) => {
    bundlePromise = null;
    throw err;
  });
  return bundlePromise;
}

function clamp01(v: number): number {
  return Math.max(0, Math.min(1, Number.isFinite(v) ? v : 0.5));
}

function clampSigned(v: number): number {
  return Math.max(-1, Math.min(1, Number.isFinite(v) ? v : 0));
}

function piecewisePairs(
  value: number,
  segments: Array<{ low: number; high: number; lowLabel: string; highLabel: string }>
): Array<[string, number]> {
  const v = clamp01(value);
  for (let i = 0; i < segments.length; i++) {
    const s = segments[i];
    if (v <= s.high || i === segments.length - 1) {
      const span = Math.max(1e-6, s.high - s.low);
      const t = Math.max(0, Math.min(1, (v - s.low) / span));
      const out: Array<[string, number]> = [];
      if (1 - t > 1e-4 && s.lowLabel) out.push([s.lowLabel, 1 - t]);
      if (t > 1e-4 && s.highLabel) out.push([s.highLabel, t]);
      return out;
    }
  }
  return [];
}

function computeMacroTargetWeights(params: MpfbHumanParams): Map<string, number> {
  const out = new Map<string, number>();
  const add = (id: string, w: number) => {
    if (Math.abs(w) < 1e-4) return;
    out.set(id, (out.get(id) ?? 0) + w);
  };

  const genderPairs = piecewisePairs(params.gender ?? 0.5, [
    { low: 0, high: 1, lowLabel: 'female', highLabel: 'male' },
  ]);
  const agePairs = piecewisePairs(params.age ?? 0.45, [
    { low: 0, high: 0.1875, lowLabel: 'baby', highLabel: 'child' },
    { low: 0.1875, high: 0.5, lowLabel: 'child', highLabel: 'young' },
    { low: 0.5, high: 1.0, lowLabel: 'young', highLabel: 'old' },
  ]);
  const musclePairs = piecewisePairs(params.muscle ?? 0.5, [
    { low: 0, high: 0.5, lowLabel: 'minmuscle', highLabel: 'averagemuscle' },
    { low: 0.5, high: 1.0, lowLabel: 'averagemuscle', highLabel: 'maxmuscle' },
  ]);
  const weightPairs = piecewisePairs(params.weight ?? 0.5, [
    { low: 0, high: 0.5, lowLabel: 'minweight', highLabel: 'averageweight' },
    { low: 0.5, high: 1.0, lowLabel: 'averageweight', highLabel: 'maxweight' },
  ]);

  const rawRace = {
    african: Math.max(0, params.race?.african ?? 0.2),
    asian: Math.max(0, params.race?.asian ?? 0.2),
    caucasian: Math.max(0, params.race?.caucasian ?? 0.6),
  };
  const raceSum = rawRace.african + rawRace.asian + rawRace.caucasian || 1;
  const racePairs: Array<[string, number]> = [
    ['african', rawRace.african / raceSum],
    ['asian', rawRace.asian / raceSum],
    ['caucasian', rawRace.caucasian / raceSum],
  ];

  // 1) Race x Gender x Age
  for (const [r, rw] of racePairs) {
    if (rw < 1e-4) continue;
    for (const [g, gw] of genderPairs) {
      for (const [a, aw] of agePairs) {
        add(`${r}-${g}-${a}`, rw * gw * aw);
      }
    }
  }

  // 2) Universal Gender x Age x Muscle x Weight
  for (const [g, gw] of genderPairs) {
    for (const [a, aw] of agePairs) {
      for (const [m, mw] of musclePairs) {
        for (const [wt, wtw] of weightPairs) {
          add(`universal-${g}-${a}-${m}-${wt}`, gw * aw * mw * wtw);
        }
      }
    }
  }

  // 3) Height (respecto al valor neutro 0.5)
  const h = clamp01(params.height ?? 0.5);
  if (Math.abs(h - 0.5) > 0.005) {
    const hLabel = h < 0.5 ? 'minheight' : 'maxheight';
    const hStrength = Math.abs(h - 0.5) * 2;
    for (const [g, gw] of genderPairs) {
      for (const [a, aw] of agePairs) {
        add(`${g}-${a}-averagemuscle-averageweight-${hLabel}`, gw * aw * hStrength);
      }
    }
  }

  // 4) Proportions (child/young/old)
  const prop = clamp01(params.proportions ?? 0.65);
  if (Math.abs(prop - 0.5) > 0.005) {
    const pLabel = prop < 0.5 ? 'uncommonproportions' : 'idealproportions';
    const pStrength = Math.abs(prop - 0.5) * 2;
    for (const [g, gw] of genderPairs) {
      for (const [a, aw] of agePairs) {
        if (a === 'baby') continue;
        add(`${g}-${a}-averagemuscle-averageweight-${pLabel}`, gw * aw * pStrength);
      }
    }
  }

  // 5) Controles finos semánticos y targets directos de MPFB2
  const fineMap = params.fine ?? {};
  const fineDefByKey = new Map(MPFB_FINE_CONTROLS.map((d) => [d.key, d]));
  for (const [key, rawVal] of Object.entries(fineMap)) {
    const val = clampSigned(Number(rawVal ?? 0));
    if (Math.abs(val) < 1e-4) continue;
    const def = fineDefByKey.get(key);
    if (def) {
      if (val > 0) {
        for (const tid of def.positiveTargets) add(tid, val);
      } else if (def.negativeTargets?.length) {
        for (const tid of def.negativeTargets) add(tid, -val);
      }
    } else {
      // Target ID directo de MPFB2
      add(key, val);
    }
  }

  return out;
}

/**
 * Parsea un archivo .mhm de MakeHuman y devuelve parámetros compatibles con buildMpfbHuman.
 */
export function parseMhmPreset(mhmText: string): Partial<MpfbHumanParams> {
  const out: Partial<MpfbHumanParams> = {
    race: { african: 0, asian: 0, caucasian: 0 },
    fine: {},
  };
  let hasRace = false;

  for (const rawLine of mhmText.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    if (line.startsWith('name ')) {
      out.name = line.slice(5).trim();
      continue;
    }
    if (line.startsWith('skinMaterial ')) {
      const lower = line.toLowerCase();
      if (lower.includes('african') || lower.includes('dark')) out.skinTone = 'dark';
      else if (lower.includes('asian') || lower.includes('tan')) out.skinTone = 'tan';
      else if (lower.includes('pale') || lower.includes('light')) out.skinTone = 'light';
      continue;
    }
    if (!line.startsWith('modifier ')) continue;
    const parts = line.split(/\s+/);
    if (parts.length < 3) continue;
    const mod = parts[1];
    const val = Number(parts[2]);
    if (!Number.isFinite(val)) continue;
    const lower = mod.toLowerCase();

    if (lower === 'macrodetails/gender') out.gender = clamp01(val);
    else if (lower === 'macrodetails/age') out.age = clamp01(val);
    else if (lower === 'macrodetails-universal/muscle') out.muscle = clamp01(val);
    else if (lower === 'macrodetails-universal/weight') out.weight = clamp01(val);
    else if (lower === 'macrodetails-height/height') out.height = clamp01(val);
    else if (lower === 'macrodetails-proportions/bodyproportions') out.proportions = clamp01(val);
    else if (lower === 'macrodetails/african') {
      out.race!.african = clamp01(val);
      hasRace = true;
    } else if (lower === 'macrodetails/asian') {
      out.race!.asian = clamp01(val);
      hasRace = true;
    } else if (lower === 'macrodetails/caucasian') {
      out.race!.caucasian = clamp01(val);
      hasRace = true;
    } else {
      const targetId = mod.split('/').pop() ?? mod;
      out.fine![targetId] = val;
    }
  }

  if (!hasRace) {
    out.race = { african: 0.2, asian: 0.2, caucasian: 0.6 };
  }
  return out;
}

function resolveSkinHex(params: MpfbHumanParams): string {
  const tone = (params.skinTone ?? 'auto').trim().toLowerCase();
  if (tone.startsWith('#')) return tone;
  if (tone === 'light') return '#eabfa5';
  if (tone === 'medium') return '#d49b78';
  if (tone === 'tan') return '#b87b56';
  if (tone === 'dark') return '#6e4733';

  const r = {
    african: Math.max(0, params.race?.african ?? 0.2),
    asian: Math.max(0, params.race?.asian ?? 0.2),
    caucasian: Math.max(0, params.race?.caucasian ?? 0.6),
  };
  const sum = r.african + r.asian + r.caucasian || 1;
  const parseHex = (h: string): [number, number, number] => [
    parseInt(h.slice(1, 3), 16),
    parseInt(h.slice(3, 5), 16),
    parseInt(h.slice(5, 7), 16),
  ];
  const [cr, cg, cb] = parseHex('#ecc2a8');
  const [ar, ag, ab] = parseHex('#dfad88');
  const [dr, dg, db] = parseHex('#6a4431');
  const wc = r.caucasian / sum;
  const wa = r.asian / sum;
  const wd = r.african / sum;
  const toHex = (v: number) =>
    Math.max(0, Math.min(255, Math.round(v)))
      .toString(16)
      .padStart(2, '0');
  return `#${toHex(cr * wc + ar * wa + dr * wd)}${toHex(cg * wc + ag * wa + dg * wd)}${toHex(
    cb * wc + ab * wa + db * wd
  )}`;
}

function createSkinTextures(skinHex: string): {
  map: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
} {
  const size = 256;
  const cAlbedo = document.createElement('canvas');
  cAlbedo.width = size;
  cAlbedo.height = size;
  const ctxA = cAlbedo.getContext('2d')!;

  const cRough = document.createElement('canvas');
  cRough.width = size;
  cRough.height = size;
  const ctxR = cRough.getContext('2d')!;

  const base = new THREE.Color(skinHex);
  const srgb = { r: 0, g: 0, b: 0 };
  base.getRGB(srgb, THREE.SRGBColorSpace);
  const br = Math.round(srgb.r * 255);
  const bg = Math.round(srgb.g * 255);
  const bb = Math.round(srgb.b * 255);

  const imgA = ctxA.createImageData(size, size);
  const imgR = ctxR.createImageData(size, size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4;
      const n =
        Math.sin(x * 0.43 + y * 0.31) * Math.cos(y * 0.57 - x * 0.19) * 0.5 +
        Math.sin(x * 1.13 + y * 0.91) * 0.3;
      const delta = Math.round(n * 5);
      imgA.data[i] = Math.max(0, Math.min(255, br + delta));
      imgA.data[i + 1] = Math.max(0, Math.min(255, bg + Math.round(delta * 0.85)));
      imgA.data[i + 2] = Math.max(0, Math.min(255, bb + Math.round(delta * 0.75)));
      imgA.data[i + 3] = 255;

      const roughByte = Math.max(152, Math.min(188, Math.round(166 + n * 16)));
      imgR.data[i] = roughByte;
      imgR.data[i + 1] = roughByte;
      imgR.data[i + 2] = roughByte;
      imgR.data[i + 3] = 255;
    }
  }
  ctxA.putImageData(imgA, 0, 0);
  ctxR.putImageData(imgR, 0, 0);

  const map = new THREE.CanvasTexture(cAlbedo);
  map.colorSpace = THREE.SRGBColorSpace;
  map.wrapS = map.wrapT = THREE.RepeatWrapping;

  const roughnessMap = new THREE.CanvasTexture(cRough);
  roughnessMap.wrapS = roughnessMap.wrapT = THREE.RepeatWrapping;
  return { map, roughnessMap };
}

function createEyeTexture(irisHex: string): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  ctx.fillStyle = '#f3f1ed';
  ctx.fillRect(0, 0, size, size);

  const cx = size * 0.5;
  const cy = size * 0.5;
  const irisR = size * 0.34;
  const pupilR = size * 0.15;

  // Halo limbal
  const limbal = ctx.createRadialGradient(cx, cy, irisR * 0.65, cx, cy, irisR * 1.06);
  limbal.addColorStop(0, irisHex);
  limbal.addColorStop(0.75, '#19222b');
  limbal.addColorStop(1, 'rgba(243,241,237,0)');
  ctx.fillStyle = limbal;
  ctx.beginPath();
  ctx.arc(cx, cy, irisR * 1.06, 0, Math.PI * 2);
  ctx.fill();

  // Iris con fibras radiales
  const irisCol = new THREE.Color(irisHex);
  ctx.save();
  ctx.beginPath();
  ctx.arc(cx, cy, irisR * 0.94, 0, Math.PI * 2);
  ctx.clip();
  ctx.fillStyle = irisHex;
  ctx.fillRect(0, 0, size, size);
  for (let a = 0; a < 72; a++) {
    const ang = (a / 72) * Math.PI * 2;
    const bright = a % 2 === 0 ? 1.18 : 0.78;
    const c = irisCol.clone().multiplyScalar(bright);
    ctx.strokeStyle = `#${c.getHexString()}`;
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(cx + Math.cos(ang) * pupilR, cy + Math.sin(ang) * pupilR);
    ctx.lineTo(cx + Math.cos(ang) * irisR, cy + Math.sin(ang) * irisR);
    ctx.stroke();
  }
  ctx.restore();

  // Pupila
  ctx.fillStyle = '#0c0d10';
  ctx.beginPath();
  ctx.arc(cx, cy, pupilR, 0, Math.PI * 2);
  ctx.fill();

  // Reflejo sutil
  ctx.fillStyle = 'rgba(255,255,255,0.65)';
  ctx.beginPath();
  ctx.arc(cx - pupilR * 0.65, cy - pupilR * 0.65, pupilR * 0.28, 0, Math.PI * 2);
  ctx.fill();

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
}

function createFabricTexture(baseHex: string): THREE.CanvasTexture {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d')!;

  const base = new THREE.Color(baseHex);
  const srgb = { r: 0, g: 0, b: 0 };
  base.getRGB(srgb, THREE.SRGBColorSpace);
  const br = Math.round(srgb.r * 255);
  const bg = Math.round(srgb.g * 255);
  const bb = Math.round(srgb.b * 255);

  const img = ctx.createImageData(size, size);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4;
      const weave = ((x % 4 < 2 ? 1 : -1) * (y % 4 < 2 ? 1 : -1)) * 6;
      const thread = Math.sin(x * 1.57) * 3 + Math.cos(y * 1.57) * 3;
      const d = Math.round(weave + thread);
      img.data[i] = Math.max(0, Math.min(255, br + d));
      img.data[i + 1] = Math.max(0, Math.min(255, bg + d));
      img.data[i + 2] = Math.max(0, Math.min(255, bb + d));
      img.data[i + 3] = 255;
    }
  }
  ctx.putImageData(img, 0, 0);
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(3, 3);
  return tex;
}

function centroidFromIndices(pos: Float32Array, indices: number[]): [number, number, number] {
  if (!indices.length) return [0, 0, 0];
  let x = 0;
  let y = 0;
  let z = 0;
  for (const vi of indices) {
    const off = vi * 3;
    x += pos[off];
    y += pos[off + 1];
    z += pos[off + 2];
  }
  const n = indices.length;
  return [x / n, y / n, z / n];
}

function remapMixamoBoneToSalon(mixamoName: string): string {
  switch (mixamoName) {
    case 'mixamorig:Hips':
      return 'Hips';
    case 'mixamorig:Spine':
      return 'Spine';
    case 'mixamorig:Spine1':
    case 'mixamorig:Spine2':
      return 'Chest';
    case 'mixamorig:Neck':
      return 'Neck';
    case 'mixamorig:Head':
      return 'Head';
    case 'mixamorig:RightShoulder':
      return 'RightShoulder';
    case 'mixamorig:RightArm':
      return 'RightArm';
    case 'mixamorig:RightForeArm':
      return 'RightForeArm';
    case 'mixamorig:LeftShoulder':
      return 'LeftShoulder';
    case 'mixamorig:LeftArm':
      return 'LeftArm';
    case 'mixamorig:LeftForeArm':
      return 'LeftForeArm';
    case 'mixamorig:RightUpLeg':
      return 'RightUpLeg';
    case 'mixamorig:RightLeg':
      return 'RightLeg';
    case 'mixamorig:RightFoot':
    case 'mixamorig:RightToeBase':
      return 'RightFoot';
    case 'mixamorig:LeftUpLeg':
      return 'LeftUpLeg';
    case 'mixamorig:LeftLeg':
      return 'LeftLeg';
    case 'mixamorig:LeftFoot':
    case 'mixamorig:LeftToeBase':
      return 'LeftFoot';
    default:
      if (mixamoName.startsWith('mixamorig:RightHand')) return 'RightHand';
      if (mixamoName.startsWith('mixamorig:LeftHand')) return 'LeftHand';
      return 'Hips';
  }
}

const SALON_BONE_PARENTS: Array<[string, string | null]> = [
  ['Hips', null],
  ['Spine', 'Hips'],
  ['Chest', 'Spine'],
  ['Neck', 'Chest'],
  ['Head', 'Neck'],
  ['RightShoulder', 'Chest'],
  ['RightArm', 'RightShoulder'],
  ['RightForeArm', 'RightArm'],
  ['RightHand', 'RightForeArm'],
  ['LeftShoulder', 'Chest'],
  ['LeftArm', 'LeftShoulder'],
  ['LeftForeArm', 'LeftArm'],
  ['LeftHand', 'LeftForeArm'],
  ['RightUpLeg', 'Hips'],
  ['RightLeg', 'RightUpLeg'],
  ['RightFoot', 'RightLeg'],
  ['LeftUpLeg', 'Hips'],
  ['LeftLeg', 'LeftUpLeg'],
  ['LeftFoot', 'LeftLeg'],
];

function buildRigAndSkinRemap(
  rigType: MpfbRigType,
  bundle: LoadedMpfbBundle,
  morphedBase: Float32Array
): {
  threeBones: THREE.Bone[];
  rootBone: THREE.Bone | null;
  skeleton?: THREE.Skeleton;
  humanRig?: HumanRig;
  skinIndicesBase: Uint8Array;
  skinWeightsBase: Float32Array;
} {
  const baseV = bundle.manifest.baseVertCount;
  if (rigType === 'none') {
    return {
      threeBones: [],
      rootBone: null,
      skinIndicesBase: new Uint8Array(0),
      skinWeightsBase: new Float32Array(0),
    };
  }

  if (rigType === 'mixamo' || rigType === 'game_engine') {
    const defs = rigType === 'mixamo' ? bundle.manifest.rigs.mixamo : bundle.manifest.rigs.game_engine;
    const rawSkin = rigType === 'mixamo' ? bundle.mixamoSkin : bundle.gameEngineSkin;

    const heads = defs.map((d) => centroidFromIndices(morphedBase, d.headIndices));
    const threeBones: THREE.Bone[] = defs.map((d) => {
      const b = new THREE.Bone();
      b.name = d.name;
      return b;
    });
    let rootBone: THREE.Bone | null = null;
    for (let i = 0; i < defs.length; i++) {
      const pi = defs[i].parentIndex;
      if (pi >= 0 && pi < threeBones.length) {
        threeBones[i].position.set(
          heads[i][0] - heads[pi][0],
          heads[i][1] - heads[pi][1],
          heads[i][2] - heads[pi][2]
        );
        threeBones[pi].add(threeBones[i]);
      } else {
        threeBones[i].position.set(heads[i][0], heads[i][1], heads[i][2]);
        if (!rootBone) rootBone = threeBones[i];
      }
    }

    const skinWeightsBase = new Float32Array(baseV * 4);
    for (let i = 0; i < baseV * 4; i++) {
      skinWeightsBase[i] = rawSkin.weights[i] / 65535;
    }
    const skeleton = new THREE.Skeleton(threeBones);
    return {
      threeBones,
      rootBone,
      skeleton,
      skinIndicesBase: rawSkin.indices,
      skinWeightsBase,
    };
  }

  // rigType === 'salon' (19 huesos compatibles con createHumanAnimationClips)
  const mixamoDefs = bundle.manifest.rigs.mixamo;
  const mixByName = new Map(
    mixamoDefs.map((d) => [
      d.name,
      {
        head: centroidFromIndices(morphedBase, d.headIndices),
        tail: centroidFromIndices(morphedBase, d.tailIndices),
      },
    ])
  );
  const pt = (name: string, kind: 'head' | 'tail' = 'head'): [number, number, number] =>
    mixByName.get(name)?.[kind] ?? [0, 0, 0];

  const rigBones: RigBone[] = [
    { name: 'Hips', parent: null, head: pt('mixamorig:Hips'), tail: pt('mixamorig:Spine') },
    { name: 'Spine', parent: 'Hips', head: pt('mixamorig:Spine'), tail: pt('mixamorig:Spine2') },
    { name: 'Chest', parent: 'Spine', head: pt('mixamorig:Spine2'), tail: pt('mixamorig:Neck') },
    { name: 'Neck', parent: 'Chest', head: pt('mixamorig:Neck'), tail: pt('mixamorig:Head') },
    { name: 'Head', parent: 'Neck', head: pt('mixamorig:Head'), tail: pt('mixamorig:Head', 'tail') },
    {
      name: 'RightShoulder',
      parent: 'Chest',
      head: pt('mixamorig:RightShoulder'),
      tail: pt('mixamorig:RightArm'),
    },
    {
      name: 'RightArm',
      parent: 'RightShoulder',
      head: pt('mixamorig:RightArm'),
      tail: pt('mixamorig:RightForeArm'),
    },
    {
      name: 'RightForeArm',
      parent: 'RightArm',
      head: pt('mixamorig:RightForeArm'),
      tail: pt('mixamorig:RightHand'),
    },
    {
      name: 'RightHand',
      parent: 'RightForeArm',
      head: pt('mixamorig:RightHand'),
      tail: pt('mixamorig:RightHandMiddle3', 'tail'),
    },
    {
      name: 'LeftShoulder',
      parent: 'Chest',
      head: pt('mixamorig:LeftShoulder'),
      tail: pt('mixamorig:LeftArm'),
    },
    {
      name: 'LeftArm',
      parent: 'LeftShoulder',
      head: pt('mixamorig:LeftArm'),
      tail: pt('mixamorig:LeftForeArm'),
    },
    {
      name: 'LeftForeArm',
      parent: 'LeftArm',
      head: pt('mixamorig:LeftForeArm'),
      tail: pt('mixamorig:LeftHand'),
    },
    {
      name: 'LeftHand',
      parent: 'LeftForeArm',
      head: pt('mixamorig:LeftHand'),
      tail: pt('mixamorig:LeftHandMiddle3', 'tail'),
    },
    {
      name: 'RightUpLeg',
      parent: 'Hips',
      head: pt('mixamorig:RightUpLeg'),
      tail: pt('mixamorig:RightLeg'),
    },
    {
      name: 'RightLeg',
      parent: 'RightUpLeg',
      head: pt('mixamorig:RightLeg'),
      tail: pt('mixamorig:RightFoot'),
    },
    {
      name: 'RightFoot',
      parent: 'RightLeg',
      head: pt('mixamorig:RightFoot'),
      tail: pt('mixamorig:RightToeBase', 'tail'),
    },
    {
      name: 'LeftUpLeg',
      parent: 'Hips',
      head: pt('mixamorig:LeftUpLeg'),
      tail: pt('mixamorig:LeftLeg'),
    },
    {
      name: 'LeftLeg',
      parent: 'LeftUpLeg',
      head: pt('mixamorig:LeftLeg'),
      tail: pt('mixamorig:LeftFoot'),
    },
    {
      name: 'LeftFoot',
      parent: 'LeftLeg',
      head: pt('mixamorig:LeftFoot'),
      tail: pt('mixamorig:LeftToeBase', 'tail'),
    },
  ];

  const salonIdxByName = new Map(SALON_BONE_PARENTS.map(([n], i) => [n, i]));
  const mixamoToSalonIdx = mixamoDefs.map(
    (d) => salonIdxByName.get(remapMixamoBoneToSalon(d.name)) ?? 0
  );

  const skinIndicesBase = new Uint8Array(baseV * 4);
  const skinWeightsBase = new Float32Array(baseV * 4);
  const rawIdx = bundle.mixamoSkin.indices;
  const rawWt = bundle.mixamoSkin.weights;

  const accum = new Float32Array(19);
  for (let vi = 0; vi < baseV; vi++) {
    accum.fill(0);
    for (let k = 0; k < 4; k++) {
      const w = rawWt[vi * 4 + k] / 65535;
      if (w > 0) {
        const sIdx = mixamoToSalonIdx[rawIdx[vi * 4 + k]] ?? 0;
        accum[sIdx] += w;
      }
    }
    const entries: Array<[number, number]> = [];
    for (let b = 0; b < 19; b++) {
      if (accum[b] > 1e-5) entries.push([b, accum[b]]);
    }
    entries.sort((a, b) => b[1] - a[1]);
    const top4 = entries.slice(0, 4);
    const sum = top4.reduce((acc, e) => acc + e[1], 0) || 1;
    if (top4.length === 0) {
      skinIndicesBase[vi * 4] = 0;
      skinWeightsBase[vi * 4] = 1;
    } else {
      for (let k = 0; k < top4.length; k++) {
        skinIndicesBase[vi * 4 + k] = top4[k][0];
        skinWeightsBase[vi * 4 + k] = top4[k][1] / sum;
      }
    }
  }

  const threeBones = rigBones.map((rb) => {
    const b = new THREE.Bone();
    b.name = rb.name;
    return b;
  });
  const headMap = new Map(rigBones.map((rb) => [rb.name, rb.head]));
  for (let i = 0; i < rigBones.length; i++) {
    const rb = rigBones[i];
    if (rb.parent) {
      const pIdx = salonIdxByName.get(rb.parent)!;
      const ph = headMap.get(rb.parent)!;
      threeBones[i].position.set(rb.head[0] - ph[0], rb.head[1] - ph[1], rb.head[2] - ph[2]);
      threeBones[pIdx].add(threeBones[i]);
    } else {
      threeBones[i].position.set(rb.head[0], rb.head[1], rb.head[2]);
    }
  }

  const skeleton = new THREE.Skeleton(threeBones);
  const humanRig: HumanRig = {
    bones: rigBones,
  };

  return {
    threeBones,
    rootBone: threeBones[0],
    skeleton,
    humanRig,
    skinIndicesBase,
    skinWeightsBase,
  };
}

function buildSubmeshGeometry(
  sub: ParsedSubmesh,
  morphedBase: Float32Array,
  overrideUvs?: Float32Array,
  skin?: {
    skinIndicesBase: Uint8Array;
    skinWeightsBase: Float32Array;
  }
): THREE.BufferGeometry {
  const geo = new THREE.BufferGeometry();
  const pos = new Float32Array(sub.vertCount * 3);
  for (let i = 0; i < sub.vertCount; i++) {
    const bi = sub.vertToBase[i];
    pos[i * 3] = morphedBase[bi * 3];
    pos[i * 3 + 1] = morphedBase[bi * 3 + 1];
    pos[i * 3 + 2] = morphedBase[bi * 3 + 2];
  }
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(overrideUvs ?? new Float32Array(sub.uvs), 2));
  geo.setIndex(new THREE.BufferAttribute(new Uint16Array(sub.indices), 1));
  geo.computeVertexNormals();

  if (skin && skin.skinIndicesBase.length > 0) {
    const sIdx = new Uint16Array(sub.vertCount * 4);
    const sWt = new Float32Array(sub.vertCount * 4);
    for (let i = 0; i < sub.vertCount; i++) {
      const bi = sub.vertToBase[i];
      for (let k = 0; k < 4; k++) {
        sIdx[i * 4 + k] = skin.skinIndicesBase[bi * 4 + k];
        sWt[i * 4 + k] = skin.skinWeightsBase[bi * 4 + k];
      }
    }
    geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(sIdx, 4));
    geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sWt, 4));
  }
  return geo;
}

function normalizeBoxUvs(uvs: Float32Array): Float32Array {
  let uMin = Infinity;
  let uMax = -Infinity;
  let vMin = Infinity;
  let vMax = -Infinity;
  for (let i = 0; i < uvs.length; i += 2) {
    if (uvs[i] < uMin) uMin = uvs[i];
    if (uvs[i] > uMax) uMax = uvs[i];
    if (uvs[i + 1] < vMin) vMin = uvs[i + 1];
    if (uvs[i + 1] > vMax) vMax = uvs[i + 1];
  }
  const du = Math.max(1e-5, uMax - uMin);
  const dv = Math.max(1e-5, vMax - vMin);
  const out = new Float32Array(uvs.length);
  for (let i = 0; i < uvs.length; i += 2) {
    out[i] = (uvs[i] - uMin) / du;
    out[i + 1] = (uvs[i + 1] - vMin) / dv;
  }
  return out;
}

function computePlanarEyeUvs(sub: ParsedSubmesh, morphedBase: Float32Array): Float32Array {
  let cx = 0;
  let cy = 0;
  let cz = 0;
  for (let i = 0; i < sub.vertCount; i++) {
    const bi = sub.vertToBase[i];
    cx += morphedBase[bi * 3];
    cy += morphedBase[bi * 3 + 1];
    cz += morphedBase[bi * 3 + 2];
  }
  cx /= sub.vertCount;
  cy /= sub.vertCount;
  cz /= sub.vertCount;

  let maxR = 1e-4;
  for (let i = 0; i < sub.vertCount; i++) {
    const bi = sub.vertToBase[i];
    const dx = morphedBase[bi * 3] - cx;
    const dy = morphedBase[bi * 3 + 1] - cy;
    const dz = morphedBase[bi * 3 + 2] - cz;
    const r = Math.hypot(dx, dy, dz);
    if (r > maxR) maxR = r;
  }

  const out = new Float32Array(sub.vertCount * 2);
  for (let i = 0; i < sub.vertCount; i++) {
    const bi = sub.vertToBase[i];
    const dx = morphedBase[bi * 3] - cx;
    const dy = morphedBase[bi * 3 + 1] - cy;
    const dz = morphedBase[bi * 3 + 2] - cz;
    if (dz >= 0) {
      out[i * 2] = 0.5 + dx / (2.0 * maxR);
      out[i * 2 + 1] = 0.5 + dy / (2.0 * maxR);
    } else {
      // Mitad posterior del globo ocular -> esclerótica blanca
      out[i * 2] = 0.04;
      out[i * 2 + 1] = 0.04;
    }
  }
  return out;
}

function addExpressionMorphTargets(
  geo: THREE.BufferGeometry,
  sub: ParsedSubmesh,
  targets: Map<string, ParsedTarget>,
  expressions?: MpfbExpressions
): { names: string[]; initialInfluences: number[] } {
  const baseToRender = new Map<number, number[]>();
  for (let i = 0; i < sub.vertCount; i++) {
    const bi = sub.vertToBase[i];
    let arr = baseToRender.get(bi);
    if (!arr) {
      arr = [];
      baseToRender.set(bi, arr);
    }
    arr.push(i);
  }

  const specs: Array<{
    name: keyof MpfbExpressions;
    parts: Array<{ targetId: string; weight: number }>;
  }> = [
    {
      name: 'Smile',
      parts: [
        { targetId: 'expr-mouth-corner-puller', weight: 1.0 },
        { targetId: 'expr-mouth-elevation', weight: 0.55 },
      ],
    },
    { name: 'Frown', parts: [{ targetId: 'expr-mouth-depression', weight: 1.0 }] },
    { name: 'BlinkL', parts: [{ targetId: 'expr-eye-left-closure', weight: 1.0 }] },
    { name: 'BlinkR', parts: [{ targetId: 'expr-eye-right-closure', weight: 1.0 }] },
    {
      name: 'BrowsUp',
      parts: [
        { targetId: 'expr-eyebrows-left-up', weight: 1.0 },
        { targetId: 'expr-eyebrows-right-up', weight: 1.0 },
      ],
    },
    { name: 'MouthOpen', parts: [{ targetId: 'expr-mouth-open', weight: 1.0 }] },
  ];

  const posAttrs: THREE.BufferAttribute[] = [];
  const names: string[] = [];
  const initialInfluences: number[] = [];

  for (const spec of specs) {
    const delta = new Float32Array(sub.vertCount * 3);
    for (const part of spec.parts) {
      const t = targets.get(part.targetId);
      if (!t) continue;
      const wScale = t.scale * part.weight;
      for (let i = 0; i < t.vis.length; i++) {
        const renderList = baseToRender.get(t.vis[i]);
        if (!renderList) continue;
        const ddx = t.dx[i] * wScale;
        const ddy = t.dy[i] * wScale;
        const ddz = t.dz[i] * wScale;
        for (const rv of renderList) {
          delta[rv * 3] += ddx;
          delta[rv * 3 + 1] += ddy;
          delta[rv * 3 + 2] += ddz;
        }
      }
    }
    const attr = new THREE.BufferAttribute(delta, 3);
    attr.name = spec.name;
    posAttrs.push(attr);
    names.push(spec.name);
    initialInfluences.push(clamp01(expressions?.[spec.name] ?? 0));
  }

  geo.morphTargetsRelative = true;
  geo.morphAttributes.position = posAttrs;
  return { names, initialInfluences };
}

/**
 * Ajusta una prenda MakeHuman (.mhclo + .obj) sobre las posiciones morfadas HM08.
 */
export function fitMhcloClothing(
  mhcloText: string,
  objText: string,
  morphedBasePositions: Float32Array,
  options?: { name?: string; color?: string; offsetMeters?: number }
): THREE.Mesh {
  const rawVerts: Array<[number, number, number]> = [];
  const rawUvs: Array<[number, number]> = [];
  const faces: Array<Array<[number, number]>> = [];

  for (const line of objText.split(/\r?\n/)) {
    if (line.startsWith('v ')) {
      const p = line.trim().split(/\s+/);
      rawVerts.push([Number(p[1]) * 0.1, Number(p[2]) * 0.1, Number(p[3]) * 0.1]);
    } else if (line.startsWith('vt ')) {
      const p = line.trim().split(/\s+/);
      rawUvs.push([Number(p[1]), Number(p[2])]);
    } else if (line.startsWith('f ')) {
      const cornerList: Array<[number, number]> = [];
      for (const tok of line.slice(2).trim().split(/\s+/)) {
        const parts = tok.split('/');
        const vi = Math.max(0, Number(parts[0]) - 1);
        const ti = parts[1] ? Math.max(0, Number(parts[1]) - 1) : 0;
        cornerList.push([vi, ti]);
      }
      if (cornerList.length >= 3) faces.push(cornerList);
    }
  }

  // Parseo de referencias .mhclo (exact vertex o baricéntrico 3-vértices)
  const fittedVerts = rawVerts.map((v) => [...v] as [number, number, number]);
  let inVerts = false;
  let clothVi = 0;
  let xScale = 1;
  let yScale = 1;
  let zScale = 1;
  const lines = mhcloText.split(/\r?\n/);
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line || line.startsWith('#')) continue;
    if (line.startsWith('x_scale ')) {
      const p = line.split(/\s+/);
      xScale = Number(p[3]) || Number(p[1]) || 1;
      continue;
    }
    if (line.startsWith('y_scale ')) {
      const p = line.split(/\s+/);
      yScale = Number(p[3]) || Number(p[1]) || 1;
      continue;
    }
    if (line.startsWith('z_scale ')) {
      const p = line.split(/\s+/);
      zScale = Number(p[3]) || Number(p[1]) || 1;
      continue;
    }
    if (line === 'verts 0') {
      inVerts = true;
      continue;
    }
    if (!inVerts) continue;
    const nums = line.split(/\s+/).map(Number);
    if (clothVi >= fittedVerts.length || nums.some((n) => !Number.isFinite(n))) break;
    if (nums.length === 1) {
      const bi = Math.min(morphedBasePositions.length / 3 - 1, Math.max(0, Math.round(nums[0])));
      fittedVerts[clothVi] = [
        morphedBasePositions[bi * 3],
        morphedBasePositions[bi * 3 + 1],
        morphedBasePositions[bi * 3 + 2],
      ];
    } else if (nums.length >= 9) {
      const [v0, v1, v2, w0, w1, w2, dx, dy, dz] = nums;
      const b0 = Math.min(morphedBasePositions.length / 3 - 1, Math.max(0, Math.round(v0)));
      const b1 = Math.min(morphedBasePositions.length / 3 - 1, Math.max(0, Math.round(v1)));
      const b2 = Math.min(morphedBasePositions.length / 3 - 1, Math.max(0, Math.round(v2)));
      fittedVerts[clothVi] = [
        morphedBasePositions[b0 * 3] * w0 +
          morphedBasePositions[b1 * 3] * w1 +
          morphedBasePositions[b2 * 3] * w2 +
          dx * 0.1 * xScale,
        morphedBasePositions[b0 * 3 + 1] * w0 +
          morphedBasePositions[b1 * 3 + 1] * w1 +
          morphedBasePositions[b2 * 3 + 1] * w2 +
          dy * 0.1 * yScale,
        morphedBasePositions[b0 * 3 + 2] * w0 +
          morphedBasePositions[b1 * 3 + 2] * w1 +
          morphedBasePositions[b2 * 3 + 2] * w2 +
          dz * 0.1 * zScale,
      ];
    }
    clothVi++;
  }

  const outPos: number[] = [];
  const outUv: number[] = [];
  const outIdx: number[] = [];
  const cache = new Map<string, number>();

  for (const face of faces) {
    const corners: number[] = [];
    for (const [vi, ti] of face) {
      const key = `${vi}_${ti}`;
      let idx = cache.get(key);
      if (idx === undefined) {
        idx = outPos.length / 3;
        cache.set(key, idx);
        const vp = fittedVerts[vi] ?? [0, 0, 0];
        outPos.push(vp[0], vp[1], vp[2]);
        const uv = rawUvs[ti] ?? [0, 0];
        outUv.push(uv[0], uv[1]);
      }
      corners.push(idx);
    }
    for (let k = 1; k < corners.length - 1; k++) {
      outIdx.push(corners[0], corners[k], corners[k + 1]);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(outPos, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(outUv, 2));
  geo.setIndex(outIdx);
  geo.computeVertexNormals();

  if (options?.offsetMeters) {
    const posAttr = geo.attributes.position as THREE.BufferAttribute;
    const normAttr = geo.attributes.normal as THREE.BufferAttribute;
    for (let i = 0; i < posAttr.count; i++) {
      posAttr.setXYZ(
        i,
        posAttr.getX(i) + normAttr.getX(i) * options.offsetMeters,
        posAttr.getY(i) + normAttr.getY(i) * options.offsetMeters,
        posAttr.getZ(i) + normAttr.getZ(i) * options.offsetMeters
      );
    }
  }

  const mat = new THREE.MeshStandardMaterial({
    name: `${options?.name ?? 'MhcloGarment'}_Mat`,
    map: createFabricTexture(options?.color ?? '#3b4a5e'),
    roughness: 0.85,
    metalness: 0.02,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.name = options?.name ?? 'Mhclo_Garment';
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

/**
 * Construye un humano anatómico parametrizable usando los assets MakeHuman/MPFB2.
 */
export async function buildMpfbHuman(
  inputParams: Partial<MpfbHumanParams> = {}
): Promise<MpfbBuildResult> {
  const mhmParsed = inputParams.mhmText ? parseMhmPreset(inputParams.mhmText) : {};
  const params: MpfbHumanParams = {
    gender: 0.5,
    age: 0.45,
    muscle: 0.5,
    weight: 0.5,
    height: 0.52,
    proportions: 0.7,
    rigType: 'salon',
    clothing: 'basewear',
    skinTone: 'auto',
    eyeColor: '#3c6e8f',
    shirtColor: '#2b4c7e',
    shortsColor: '#262b34',
    ...mhmParsed,
    ...inputParams,
    race: {
      african: 0.2,
      asian: 0.2,
      caucasian: 0.6,
      ...(mhmParsed.race ?? {}),
      ...(inputParams.race ?? {}),
    },
    fine: {
      ...(mhmParsed.fine ?? {}),
      ...(inputParams.fine ?? {}),
    },
  };

  const bundle = await loadMpfbAssets();
  const baseV = bundle.manifest.baseVertCount;
  const morphed = new Float32Array(bundle.basePositions);
  const weights = computeMacroTargetWeights(params);

  let activeTargets = 0;
  for (const [tid, w] of weights) {
    const t = bundle.targets.get(tid);
    if (!t || t.vis.length === 0) continue;
    activeTargets++;
    const scaleW = t.scale * w;
    for (let i = 0; i < t.vis.length; i++) {
      const off = t.vis[i] * 3;
      morphed[off] += t.dx[i] * scaleW;
      morphed[off + 1] += t.dy[i] * scaleW;
      morphed[off + 2] += t.dz[i] * scaleW;
    }
  }

  // Apoyar los pies exactamente en Y = 0 sobre los vértices visibles del cuerpo
  const bodySub = bundle.submeshes.get('body')!;
  let minY = Infinity;
  let maxY = -Infinity;
  for (let i = 0; i < bodySub.vertCount; i++) {
    const y = morphed[bodySub.vertToBase[i] * 3 + 1];
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  if (Number.isFinite(minY)) {
    for (let i = 0; i < baseV; i++) {
      morphed[i * 3 + 1] -= minY;
    }
  }
  const heightMeters = Number((maxY - minY).toFixed(3));

  const rigType: MpfbRigType = params.rigType ?? 'salon';
  const rigData = buildRigAndSkinRemap(rigType, bundle, morphed);

  const rootGroup = new THREE.Group();
  rootGroup.name = (params.name || 'MPFB_Human').replace(/\s+/g, '_');

  if (rigData.rootBone) {
    rootGroup.add(rigData.rootBone);
  }

  const skinHex = resolveSkinHex(params);
  const skinTex = createSkinTextures(skinHex);
  const skinMat = new THREE.MeshStandardMaterial({
    name: 'MPFB_Skin',
    map: skinTex.map,
    roughnessMap: skinTex.roughnessMap,
    roughness: 1.0,
    metalness: 0.02,
  });

  const eyeTex = createEyeTexture(params.eyeColor || '#3c6e8f');
  const eyeMat = new THREE.MeshPhysicalMaterial({
    name: 'MPFB_Eye',
    map: eyeTex,
    roughness: 0.08,
    metalness: 0.0,
    clearcoat: 0.9,
    clearcoatRoughness: 0.06,
  });

  const teethMat = new THREE.MeshStandardMaterial({
    name: 'MPFB_Teeth',
    color: new THREE.Color('#eae5d8'),
    roughness: 0.3,
    metalness: 0.0,
  });

  const shirtMat = new THREE.MeshStandardMaterial({
    name: 'MPFB_Top',
    map: createFabricTexture(params.shirtColor || '#2b4c7e'),
    roughness: 0.86,
    metalness: 0.02,
    side: THREE.DoubleSide,
  });

  const shortsMat = new THREE.MeshStandardMaterial({
    name: 'MPFB_Shorts',
    map: createFabricTexture(params.shortsColor || '#262b34'),
    roughness: 0.88,
    metalness: 0.02,
    side: THREE.DoubleSide,
  });

  const skinPayload =
    rigType !== 'none'
      ? {
          skinIndicesBase: rigData.skinIndicesBase,
          skinWeightsBase: rigData.skinWeightsBase,
        }
      : undefined;

  const meshSpecs: Array<{
    key: ManifestSubmeshDef['name'];
    meshName: string;
    mat: THREE.Material;
    uvOverride?: Float32Array;
    withExpressions?: boolean;
  }> = [
    { key: 'body', meshName: 'Body', mat: skinMat, withExpressions: true },
    {
      key: 'eye_l',
      meshName: 'Eye_L',
      mat: eyeMat,
      uvOverride: computePlanarEyeUvs(bundle.submeshes.get('eye_l')!, morphed),
    },
    {
      key: 'eye_r',
      meshName: 'Eye_R',
      mat: eyeMat,
      uvOverride: computePlanarEyeUvs(bundle.submeshes.get('eye_r')!, morphed),
    },
    { key: 'teeth', meshName: 'Teeth', mat: teethMat },
  ];

  if (params.clothing !== 'none') {
    const topSub = bundle.submeshes.get('top')!;
    const shortsSub = bundle.submeshes.get('shorts')!;
    meshSpecs.push(
      {
        key: 'top',
        meshName: 'Top',
        mat: shirtMat,
        uvOverride: normalizeBoxUvs(topSub.uvs),
      },
      {
        key: 'shorts',
        meshName: 'Shorts',
        mat: shortsMat,
        uvOverride: normalizeBoxUvs(shortsSub.uvs),
      }
    );
  }

  rootGroup.updateMatrixWorld(true);
  if (rigData.skeleton) {
    rigData.skeleton.calculateInverses();
  }

  let totalTriangles = 0;
  const meshNames: string[] = [];
  let morphTargetNames: string[] = [];

  for (const spec of meshSpecs) {
    const sub = bundle.submeshes.get(spec.key);
    if (!sub || sub.triCount === 0) continue;
    const geo = buildSubmeshGeometry(sub, morphed, spec.uvOverride, skinPayload);

    let initialInf: number[] = [];
    if (spec.withExpressions) {
      const exprData = addExpressionMorphTargets(
        geo,
        sub,
        bundle.targets,
        params.expressions
      );
      morphTargetNames = exprData.names;
      initialInf = exprData.initialInfluences;
    }

    let mesh: THREE.Mesh;
    if (rigData.skeleton) {
      const skinned = new THREE.SkinnedMesh(geo, spec.mat);
      skinned.bind(rigData.skeleton, new THREE.Matrix4());
      mesh = skinned;
    } else {
      mesh = new THREE.Mesh(geo, spec.mat);
    }
    mesh.name = spec.meshName;
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.userData.originalMaterial = spec.mat;

    if (spec.withExpressions) {
      mesh.updateMorphTargets();
      if (mesh.morphTargetInfluences) {
        for (let i = 0; i < initialInf.length && i < mesh.morphTargetInfluences.length; i++) {
          mesh.morphTargetInfluences[i] = initialInf[i];
        }
      }
    }

    rootGroup.add(mesh);
    meshNames.push(mesh.name);
    totalTriangles += sub.triCount;
  }

  if (params.mhcloAssets?.length) {
    for (let i = 0; i < params.mhcloAssets.length; i++) {
      const ca = params.mhcloAssets[i];
      const clothMesh = fitMhcloClothing(ca.mhcloText, ca.objText, morphed, {
        name: ca.name || `Cloth_${i + 1}`,
        color: ca.color,
        offsetMeters: 0.002,
      });
      clothMesh.userData.originalMaterial = clothMesh.material;
      rootGroup.add(clothMesh);
      meshNames.push(clothMesh.name);
      const tri = clothMesh.geometry.index
        ? clothMesh.geometry.index.count / 3
        : clothMesh.geometry.attributes.position.count / 3;
      totalTriangles += Math.round(tri);
    }
  }

  const animations: THREE.AnimationClip[] =
    rigType === 'salon' && rigData.humanRig
      ? createHumanAnimationClips(rigData.humanRig, 'none')
      : [];

  return {
    group: rootGroup,
    skeleton: rigData.skeleton,
    humanRig: rigData.humanRig,
    animations,
    rigType,
    boneNames: rigData.threeBones.map((b) => b.name),
    morphedBasePositions: morphed,
    stats: {
      heightMeters,
      totalTriangles,
      boneCount: rigData.threeBones.length,
      activeTargets,
      meshNames,
      morphTargetNames,
    },
  };
}
