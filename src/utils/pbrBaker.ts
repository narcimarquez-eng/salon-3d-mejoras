/**
 * Baker PBR y generador de weathering procedural para Salón 3D (Fase 3).
 *
 * Calcula en CPU:
 *  - BVH de triángulos + trazado hemisférico de Oclusión Ambiental (AO)
 *  - Curvatura / cavidad por vértice y máscaras espaciales (normal.y, altura)
 *  - Weathering procedural 3D sin costuras UV (moss, snow, dust, rust, dirt, edgeWear)
 *  - Rasterizado en espacio UV con dilatación morfológica de 4 px
 *  - Texturas CanvasTexture: Albedo (sRGB), ORM compartido (R=AO, G=Rough, B=Metal, channel=0) y Normal Map tangente
 */
import * as THREE from 'three';
import { unwrapGeometryUVs } from './uvUnwrapper';

export interface WeatheringConfig {
  moss?: number;
  snow?: number;
  dust?: number;
  rust?: number;
  dirt?: number;
  edgeWear?: number;
  aoStrength?: number;
  noiseScale?: number;
  seed?: number;
}

export interface BakePbrOptions {
  resolution?: number; // 256 | 512 | 1024 | 2048
  aoSamples?: number;
  aoRadius?: number;
  weathering?: WeatheringConfig;
  autoUnwrapMissingUvs?: boolean;
  skipSkinned?: boolean;
}

export interface BakePbrResult {
  meshesBaked: number;
  resolution: number;
  elapsedMs: number;
  meshNames: string[];
}

interface TriData {
  ax: number;
  ay: number;
  az: number;
  bx: number;
  by: number;
  bz: number;
  cx: number;
  cy: number;
  cz: number;
  minX: number;
  minY: number;
  minZ: number;
  maxX: number;
  maxY: number;
  maxZ: number;
  centX: number;
  centY: number;
  centZ: number;
}

interface BvhNode {
  minX: number;
  minY: number;
  minZ: number;
  maxX: number;
  maxY: number;
  maxZ: number;
  left?: BvhNode;
  right?: BvhNode;
  triIndices?: number[];
}

export class TriangleBVH {
  private tris: TriData[];
  private root: BvhNode | null;

  constructor(tris: TriData[]) {
    this.tris = tris;
    const all = new Array<number>(tris.length);
    for (let i = 0; i < tris.length; i++) all[i] = i;
    this.root = all.length > 0 ? this.buildNode(all, 0) : null;
  }

  private buildNode(indices: number[], depth: number): BvhNode {
    let minX = Infinity;
    let minY = Infinity;
    let minZ = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    let maxZ = -Infinity;
    for (const idx of indices) {
      const t = this.tris[idx];
      if (t.minX < minX) minX = t.minX;
      if (t.minY < minY) minY = t.minY;
      if (t.minZ < minZ) minZ = t.minZ;
      if (t.maxX > maxX) maxX = t.maxX;
      if (t.maxY > maxY) maxY = t.maxY;
      if (t.maxZ > maxZ) maxZ = t.maxZ;
    }

    if (indices.length <= 6 || depth >= 22) {
      return { minX, minY, minZ, maxX, maxY, maxZ, triIndices: indices };
    }

    const sx = maxX - minX;
    const sy = maxY - minY;
    const sz = maxZ - minZ;
    const axis = sx >= sy && sx >= sz ? 0 : sy >= sz ? 1 : 2;
    const mid =
      axis === 0 ? (minX + maxX) * 0.5 : axis === 1 ? (minY + maxY) * 0.5 : (minZ + maxZ) * 0.5;

    const leftIdx: number[] = [];
    const rightIdx: number[] = [];
    for (const idx of indices) {
      const t = this.tris[idx];
      const c = axis === 0 ? t.centX : axis === 1 ? t.centY : t.centZ;
      if (c <= mid) leftIdx.push(idx);
      else rightIdx.push(idx);
    }

    if (leftIdx.length === 0 || rightIdx.length === 0) {
      const half = Math.floor(indices.length / 2);
      return {
        minX,
        minY,
        minZ,
        maxX,
        maxY,
        maxZ,
        left: this.buildNode(indices.slice(0, half), depth + 1),
        right: this.buildNode(indices.slice(half), depth + 1),
      };
    }

    return {
      minX,
      minY,
      minZ,
      maxX,
      maxY,
      maxZ,
      left: this.buildNode(leftIdx, depth + 1),
      right: this.buildNode(rightIdx, depth + 1),
    };
  }

  occludesRay(
    ox: number,
    oy: number,
    oz: number,
    dx: number,
    dy: number,
    dz: number,
    maxDist: number
  ): boolean {
    if (!this.root) return false;
    const invX = Math.abs(dx) > 1e-8 ? 1 / dx : 1e8;
    const invY = Math.abs(dy) > 1e-8 ? 1 / dy : 1e8;
    const invZ = Math.abs(dz) > 1e-8 ? 1 / dz : 1e8;

    const stack: BvhNode[] = [this.root];
    while (stack.length > 0) {
      const node = stack.pop()!;
      // Test ray-AABB
      let tmin = 0;
      let tmax = maxDist;

      const tx1 = (node.minX - ox) * invX;
      const tx2 = (node.maxX - ox) * invX;
      tmin = Math.max(tmin, Math.min(tx1, tx2));
      tmax = Math.min(tmax, Math.max(tx1, tx2));
      if (tmax < tmin) continue;

      const ty1 = (node.minY - oy) * invY;
      const ty2 = (node.maxY - oy) * invY;
      tmin = Math.max(tmin, Math.min(ty1, ty2));
      tmax = Math.min(tmax, Math.max(ty1, ty2));
      if (tmax < tmin) continue;

      const tz1 = (node.minZ - oz) * invZ;
      const tz2 = (node.maxZ - oz) * invZ;
      tmin = Math.max(tmin, Math.min(tz1, tz2));
      tmax = Math.min(tmax, Math.max(tz1, tz2));
      if (tmax < tmin) continue;

      if (node.triIndices) {
        for (const ti of node.triIndices) {
          const t = this.tris[ti];
          // Möller-Trumbore
          const e1x = t.bx - t.ax;
          const e1y = t.by - t.ay;
          const e1z = t.bz - t.az;
          const e2x = t.cx - t.ax;
          const e2y = t.cy - t.ay;
          const e2z = t.cz - t.az;

          const hx = dy * e2z - dz * e2y;
          const hy = dz * e2x - dx * e2z;
          const hz = dx * e2y - dy * e2x;
          const a = e1x * hx + e1y * hy + e1z * hz;
          if (a > -1e-7 && a < 1e-7) continue;

          const f = 1 / a;
          const sx = ox - t.ax;
          const sy = oy - t.ay;
          const sz = oz - t.az;
          const u = f * (sx * hx + sy * hy + sz * hz);
          if (u < 0 || u > 1) continue;

          const qx = sy * e1z - sz * e1y;
          const qy = sz * e1x - sx * e1z;
          const qz = sx * e1y - sy * e1x;
          const v = f * (dx * qx + dy * qy + dz * qz);
          if (v < 0 || u + v > 1) continue;

          const dist = f * (e2x * qx + e2y * qy + e2z * qz);
          if (dist > 1e-4 && dist < maxDist) return true;
        }
      } else {
        if (node.left) stack.push(node.left);
        if (node.right) stack.push(node.right);
      }
    }
    return false;
  }
}

// Ruido determinista 3D value-noise + FBM (evita cortes en costuras UV)
function hash3(ix: number, iy: number, iz: number, seed: number): number {
  let n = ix * 374761393 + iy * 668265263 + iz * 1274126177 + seed * 393555901;
  n = (n ^ (n >> 13)) * 1274126177;
  return ((n ^ (n >> 16)) >>> 0) / 4294967295;
}

function noise3(x: number, y: number, z: number, seed: number): number {
  const ix = Math.floor(x);
  const iy = Math.floor(y);
  const iz = Math.floor(z);
  const fx = x - ix;
  const fy = y - iy;
  const fz = z - iz;
  const ux = fx * fx * (3 - 2 * fx);
  const uy = fy * fy * (3 - 2 * fy);
  const uz = fz * fz * (3 - 2 * fz);

  const c000 = hash3(ix, iy, iz, seed);
  const c100 = hash3(ix + 1, iy, iz, seed);
  const c010 = hash3(ix, iy + 1, iz, seed);
  const c110 = hash3(ix + 1, iy + 1, iz, seed);
  const c001 = hash3(ix, iy, iz + 1, seed);
  const c101 = hash3(ix + 1, iy, iz + 1, seed);
  const c011 = hash3(ix, iy + 1, iz + 1, seed);
  const c111 = hash3(ix + 1, iy + 1, iz + 1, seed);

  const x00 = c000 + (c100 - c000) * ux;
  const x10 = c010 + (c110 - c010) * ux;
  const x01 = c001 + (c101 - c001) * ux;
  const x11 = c011 + (c111 - c011) * ux;
  const y0 = x00 + (x10 - x00) * uy;
  const y1 = x01 + (x11 - x01) * uy;
  return y0 + (y1 - y0) * uz;
}

function fbm3(x: number, y: number, z: number, seed: number): number {
  let sum = 0;
  let amp = 0.52;
  let freq = 1.0;
  for (let o = 0; o < 4; o++) {
    sum += noise3(x * freq, y * freq, z * freq, seed + o * 17) * amp;
    freq *= 2.03;
    amp *= 0.48;
  }
  return Math.max(0, Math.min(1, sum));
}

function clamp01(v: number): number {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

function mixNum(a: number, b: number, t: number): number {
  return a + (b - a) * t;
}

function buildHemisphereDirs(count: number): Float32Array {
  const dirs = new Float32Array(count * 3);
  const golden = Math.PI * (3 - Math.sqrt(5));
  for (let i = 0; i < count; i++) {
    const y = (i + 0.5) / count; // [0..1] en semiesfera (+Y local)
    const r = Math.sqrt(Math.max(0, 1 - y * y));
    const theta = golden * i;
    dirs[i * 3] = Math.cos(theta) * r;
    dirs[i * 3 + 1] = y;
    dirs[i * 3 + 2] = Math.sin(theta) * r;
  }
  return dirs;
}

function readTextureImage(tex: THREE.Texture | null | undefined): ImageData | null {
  if (!tex || !tex.image) return null;
  const img = tex.image as { width?: number; height?: number; data?: Uint8Array | Uint8ClampedArray };
  const w = Number(img.width || 0);
  const h = Number(img.height || 0);
  if (w <= 0 || h <= 0) return null;
  if (img instanceof HTMLCanvasElement) {
    const ctx = img.getContext('2d');
    return ctx ? ctx.getImageData(0, 0, w, h) : null;
  }
  if (img instanceof HTMLImageElement || img instanceof ImageBitmap) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d');
    if (!ctx) return null;
    ctx.drawImage(img as CanvasImageSource, 0, 0, w, h);
    return ctx.getImageData(0, 0, w, h);
  }
  if (img.data && img.data.length >= w * h * 4) {
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    const ctx = c.getContext('2d');
    if (!ctx) return null;
    const out = ctx.createImageData(w, h);
    out.data.set(img.data.subarray(0, w * h * 4));
    return out;
  }
  return null;
}

function sampleImageBilinear(
  img: ImageData,
  u: number,
  v: number,
  flipY: boolean
): [number, number, number] {
  const fu = u - Math.floor(u);
  const fvRaw = v - Math.floor(v);
  const fv = flipY ? 1 - fvRaw : fvRaw;
  const px = Math.max(0, Math.min(img.width - 1, Math.round(fu * (img.width - 1))));
  const py = Math.max(0, Math.min(img.height - 1, Math.round(fv * (img.height - 1))));
  const idx = (py * img.width + px) * 4;
  return [img.data[idx] / 255, img.data[idx + 1] / 255, img.data[idx + 2] / 255];
}

function computeVertexCurvature(
  worldPos: Float32Array,
  worldNorm: Float32Array,
  indices: ArrayLike<number> | null,
  vCount: number
): Float32Array {
  const curv = new Float32Array(vCount);
  const counts = new Uint16Array(vCount);
  const triTotal = indices ? Math.floor(indices.length / 3) : Math.floor(vCount / 3);

  const accumEdge = (i0: number, i1: number) => {
    const dx = worldPos[i1 * 3] - worldPos[i0 * 3];
    const dy = worldPos[i1 * 3 + 1] - worldPos[i0 * 3 + 1];
    const dz = worldPos[i1 * 3 + 2] - worldPos[i0 * 3 + 2];
    const len = Math.hypot(dx, dy, dz);
    if (len < 1e-6) return;
    const nx = worldNorm[i0 * 3];
    const ny = worldNorm[i0 * 3 + 1];
    const nz = worldNorm[i0 * 3 + 2];
    const dnx = worldNorm[i1 * 3] - nx;
    const dny = worldNorm[i1 * 3 + 1] - ny;
    const dnz = worldNorm[i1 * 3 + 2] - nz;
    // Proyección de diferencia de normales sobre arista: positivo en aristas convexas, negativo en cavidades
    const val = (dnx * dx + dny * dy + dnz * dz) / len;
    curv[i0] += val;
    counts[i0]++;
    curv[i1] += val;
    counts[i1]++;
  };

  for (let t = 0; t < triTotal; t++) {
    const a = indices ? indices[t * 3] : t * 3;
    const b = indices ? indices[t * 3 + 1] : t * 3 + 1;
    const c = indices ? indices[t * 3 + 2] : t * 3 + 2;
    accumEdge(a, b);
    accumEdge(b, c);
    accumEdge(c, a);
  }

  for (let i = 0; i < vCount; i++) {
    if (counts[i] > 0) {
      curv[i] = Math.max(-1, Math.min(1, (curv[i] / counts[i]) * 2.5));
    }
  }
  return curv;
}

function dilateRgbaAndHeight(
  albedo: Uint8ClampedArray,
  orm: Uint8ClampedArray,
  heightBuf: Float32Array,
  mask: Uint8Array,
  size: number,
  passes = 4
): void {
  const dirs = [
    [-1, 0],
    [1, 0],
    [0, -1],
    [0, 1],
    [-1, -1],
    [1, -1],
    [-1, 1],
    [1, 1],
  ];
  let curMask = new Uint8Array(mask);
  for (let p = 0; p < passes; p++) {
    const nextMask = new Uint8Array(curMask);
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        const idx = y * size + x;
        if (curMask[idx]) continue;
        let rA = 0;
        let gA = 0;
        let bA = 0;
        let rO = 0;
        let gO = 0;
        let bO = 0;
        let hSum = 0;
        let cnt = 0;
        for (const [ox, oy] of dirs) {
          const nx = x + ox;
          const ny = y + oy;
          if (nx < 0 || nx >= size || ny < 0 || ny >= size) continue;
          const nIdx = ny * size + nx;
          if (!curMask[nIdx]) continue;
          const p4 = nIdx * 4;
          rA += albedo[p4];
          gA += albedo[p4 + 1];
          bA += albedo[p4 + 2];
          rO += orm[p4];
          gO += orm[p4 + 1];
          bO += orm[p4 + 2];
          hSum += heightBuf[nIdx];
          cnt++;
        }
        if (cnt > 0) {
          const p4 = idx * 4;
          albedo[p4] = Math.round(rA / cnt);
          albedo[p4 + 1] = Math.round(gA / cnt);
          albedo[p4 + 2] = Math.round(bA / cnt);
          albedo[p4 + 3] = 255;
          orm[p4] = Math.round(rO / cnt);
          orm[p4 + 1] = Math.round(gO / cnt);
          orm[p4 + 2] = Math.round(bO / cnt);
          orm[p4 + 3] = 255;
          heightBuf[idx] = hSum / cnt;
          nextMask[idx] = 1;
        }
      }
    }
    curMask = nextMask;
  }
}

function buildNormalFromHeight(
  heightBuf: Float32Array,
  mask: Uint8Array,
  size: number,
  strength = 2.2
): Uint8ClampedArray {
  const out = new Uint8ClampedArray(size * size * 4);
  const sampleH = (x: number, y: number, fallback: number): number => {
    const cx = Math.max(0, Math.min(size - 1, x));
    const cy = Math.max(0, Math.min(size - 1, y));
    const idx = cy * size + cx;
    return mask[idx] ? heightBuf[idx] : fallback;
  };
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const idx = y * size + x;
      const p4 = idx * 4;
      if (!mask[idx]) {
        out[p4] = 128;
        out[p4 + 1] = 128;
        out[p4 + 2] = 255;
        out[p4 + 3] = 255;
        continue;
      }
      const c = heightBuf[idx];
      const hL = sampleH(x - 1, y, c);
      const hR = sampleH(x + 1, y, c);
      const hD = sampleH(x, y + 1, c);
      const hU = sampleH(x, y - 1, c);
      const dx = (hL - hR) * strength;
      const dy = (hU - hD) * strength;
      const len = Math.hypot(dx, dy, 1);
      out[p4] = Math.round(((dx / len) * 0.5 + 0.5) * 255);
      out[p4 + 1] = Math.round(((dy / len) * 0.5 + 0.5) * 255);
      out[p4 + 2] = Math.round(((1 / len) * 0.5 + 0.5) * 255);
      out[p4 + 3] = 255;
    }
  }
  return out;
}

/**
 * Hornea mapas PBR (Albedo + ORM compartido con channel=0 + Normal Map)
 * con AO hemisférico por BVH, curvatura y weathering 3D para cada malla del objeto.
 */
export async function bakePbrForObject(
  root: THREE.Object3D,
  options: BakePbrOptions = {}
): Promise<BakePbrResult> {
  const start = performance.now();
  const res = Math.max(128, Math.min(2048, options.resolution ?? 512));
  const weathering: WeatheringConfig = {
    moss: 0,
    snow: 0,
    dust: 0,
    rust: 0,
    dirt: 0.12,
    edgeWear: 0.15,
    aoStrength: 0.68,
    noiseScale: 3.4,
    seed: 1337,
    ...(options.weathering ?? {}),
  };

  root.updateMatrixWorld(true);
  const meshes: THREE.Mesh[] = [];
  root.traverse((obj) => {
    const m = obj as THREE.Mesh;
    if (!m.isMesh || !m.geometry?.attributes?.position) return;
    if (options.skipSkinned && (m as THREE.SkinnedMesh).isSkinnedMesh) return;
    meshes.push(m);
  });

  if (meshes.length === 0) {
    return { meshesBaked: 0, resolution: res, elapsedMs: 0, meshNames: [] };
  }

  // Asegurar UVs en mallas que no tengan coordenadas UV
  if (options.autoUnwrapMissingUvs !== false) {
    for (const m of meshes) {
      if (!m.geometry.attributes.uv) {
        const resUv = await unwrapGeometryUVs(m.geometry);
        if (resUv.chartCount > 0) {
          m.geometry.dispose();
          m.geometry = resUv.geometry;
        } else {
          resUv.geometry.dispose();
        }
      }
    }
  }

  // Construir BVH global con todos los triángulos de la escena para AO inter-objetos
  const globalTris: TriData[] = [];
  const sceneBox = new THREE.Box3();
  const vA = new THREE.Vector3();
  const vB = new THREE.Vector3();
  const vC = new THREE.Vector3();

  for (const m of meshes) {
    const pos = m.geometry.attributes.position as THREE.BufferAttribute;
    const idx = m.geometry.index;
    const triTotal = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
    for (let t = 0; t < triTotal; t++) {
      const ia = idx ? idx.getX(t * 3) : t * 3;
      const ib = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
      const ic = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
      vA.fromBufferAttribute(pos, ia).applyMatrix4(m.matrixWorld);
      vB.fromBufferAttribute(pos, ib).applyMatrix4(m.matrixWorld);
      vC.fromBufferAttribute(pos, ic).applyMatrix4(m.matrixWorld);
      sceneBox.expandByPoint(vA);
      sceneBox.expandByPoint(vB);
      sceneBox.expandByPoint(vC);
      globalTris.push({
        ax: vA.x,
        ay: vA.y,
        az: vA.z,
        bx: vB.x,
        by: vB.y,
        bz: vB.z,
        cx: vC.x,
        cy: vC.y,
        cz: vC.z,
        minX: Math.min(vA.x, vB.x, vC.x),
        minY: Math.min(vA.y, vB.y, vC.y),
        minZ: Math.min(vA.z, vB.z, vC.z),
        maxX: Math.max(vA.x, vB.x, vC.x),
        maxY: Math.max(vA.y, vB.y, vC.y),
        maxZ: Math.max(vA.z, vB.z, vC.z),
        centX: (vA.x + vB.x + vC.x) / 3,
        centY: (vA.y + vB.y + vC.y) / 3,
        centZ: (vA.z + vB.z + vC.z) / 3,
      });
    }
  }

  const bvh = new TriangleBVH(globalTris);
  const sceneSize = new THREE.Vector3();
  sceneBox.getSize(sceneSize);
  const sceneSpanY = Math.max(1e-4, sceneBox.max.y - sceneBox.min.y);
  const defaultAoRadius = Math.max(0.18, Math.min(1.5, sceneSize.length() * 0.22));
  const aoRadius = options.aoRadius ?? defaultAoRadius;

  const bakedNames: string[] = [];
  const normalMat3 = new THREE.Matrix3();
  const upVec = new THREE.Vector3(0, 1, 0);
  const altVec = new THREE.Vector3(1, 0, 0);
  const tmpN = new THREE.Vector3();
  const tmpT = new THREE.Vector3();
  const tmpB = new THREE.Vector3();

  for (const mesh of meshes) {
    const geo = mesh.geometry;
    if (!geo.attributes.normal) geo.computeVertexNormals();
    if (!geo.attributes.uv) continue;
    // Copiar uv -> uv1 para compatibilidad glTF aoMap + Three.js r151+
    if (!geo.attributes.uv1) {
      geo.setAttribute('uv1', geo.attributes.uv.clone());
    }

    const posAttr = geo.attributes.position as THREE.BufferAttribute;
    const normAttr = geo.attributes.normal as THREE.BufferAttribute;
    const uvAttr = geo.attributes.uv as THREE.BufferAttribute;
    const vCount = posAttr.count;
    const idxArr = geo.index ? geo.index.array : null;

    const worldPos = new Float32Array(vCount * 3);
    const worldNorm = new Float32Array(vCount * 3);
    normalMat3.getNormalMatrix(mesh.matrixWorld);

    for (let i = 0; i < vCount; i++) {
      vA.fromBufferAttribute(posAttr, i).applyMatrix4(mesh.matrixWorld);
      worldPos[i * 3] = vA.x;
      worldPos[i * 3 + 1] = vA.y;
      worldPos[i * 3 + 2] = vA.z;

      tmpN.fromBufferAttribute(normAttr, i).applyMatrix3(normalMat3).normalize();
      worldNorm[i * 3] = tmpN.x;
      worldNorm[i * 3 + 1] = tmpN.y;
      worldNorm[i * 3 + 2] = tmpN.z;
    }

    // 1) Señales por vértice: AO + Curvatura
    const raySamples = options.aoSamples ?? (vCount > 8000 ? 10 : 14);
    const hemiDirs = buildHemisphereDirs(raySamples);
    const vertAo = new Float32Array(vCount);
    for (let i = 0; i < vCount; i++) {
      const nx = worldNorm[i * 3];
      const ny = worldNorm[i * 3 + 1];
      const nz = worldNorm[i * 3 + 2];
      tmpN.set(nx, ny, nz);
      const ref = Math.abs(ny) < 0.92 ? upVec : altVec;
      tmpT.crossVectors(ref, tmpN).normalize();
      tmpB.crossVectors(tmpN, tmpT);

      const ox = worldPos[i * 3] + nx * 1.5e-3;
      const oy = worldPos[i * 3 + 1] + ny * 1.5e-3;
      const oz = worldPos[i * 3 + 2] + nz * 1.5e-3;

      let hits = 0;
      for (let s = 0; s < raySamples; s++) {
        const lx = hemiDirs[s * 3];
        const ly = hemiDirs[s * 3 + 1];
        const lz = hemiDirs[s * 3 + 2];
        const rdx = tmpT.x * lx + tmpN.x * ly + tmpB.x * lz;
        const rdy = tmpT.y * lx + tmpN.y * ly + tmpB.y * lz;
        const rdz = tmpT.z * lx + tmpN.z * ly + tmpB.z * lz;
        if (bvh.occludesRay(ox, oy, oz, rdx, rdy, rdz, aoRadius)) {
          hits++;
        }
      }
      vertAo[i] = 1 - hits / raySamples;
    }

    const vertCurv = computeVertexCurvature(worldPos, worldNorm, idxArr, vCount);

    // 2) Material base origen
    const origMatRaw =
      (mesh.userData.originalMaterial as THREE.Material | undefined) || mesh.material;
    const origMat = Array.isArray(origMatRaw) ? origMatRaw[0] : origMatRaw;
    const stdMat = origMat as THREE.MeshStandardMaterial | undefined;
    const baseColor = stdMat?.color ? stdMat.color.clone() : new THREE.Color('#c8cdd4');
    const baseSrgb = baseColor.clone().convertLinearToSRGB();
    const baseRough = typeof stdMat?.roughness === 'number' ? stdMat.roughness : 0.55;
    const baseMetal = typeof stdMat?.metalness === 'number' ? stdMat.metalness : 0.06;
    const origMapData = readTextureImage(stdMat?.map);
    const origMapFlipY = stdMat?.map?.flipY !== false;

    // 3) Buffers de horneado
    const albedoBuf = new Uint8ClampedArray(res * res * 4);
    const ormBuf = new Uint8ClampedArray(res * res * 4);
    const heightBuf = new Float32Array(res * res);
    const mask = new Uint8Array(res * res);

    // Inicializar fondo neutro por si quedan zonas sin UV
    for (let i = 0; i < res * res; i++) {
      const p4 = i * 4;
      albedoBuf[p4] = Math.round(baseSrgb.r * 255);
      albedoBuf[p4 + 1] = Math.round(baseSrgb.g * 255);
      albedoBuf[p4 + 2] = Math.round(baseSrgb.b * 255);
      albedoBuf[p4 + 3] = 255;
      ormBuf[p4] = 255;
      ormBuf[p4 + 1] = Math.round(clamp01(baseRough) * 255);
      ormBuf[p4 + 2] = Math.round(clamp01(baseMetal) * 255);
      ormBuf[p4 + 3] = 255;
    }

    const triTotal = idxArr ? Math.floor(idxArr.length / 3) : Math.floor(vCount / 3);
    const seed = weathering.seed ?? 1337;
    const nScale = weathering.noiseScale ?? 3.4;
    const aoStrength = clamp01(weathering.aoStrength ?? 0.68);
    const wMoss = clamp01(weathering.moss ?? 0);
    const wSnow = clamp01(weathering.snow ?? 0);
    const wDust = clamp01(weathering.dust ?? 0);
    const wRust = clamp01(weathering.rust ?? 0);
    const wDirt = clamp01(weathering.dirt ?? 0);
    const wEdge = clamp01(weathering.edgeWear ?? 0);

    for (let t = 0; t < triTotal; t++) {
      const ia = idxArr ? idxArr[t * 3] : t * 3;
      const ib = idxArr ? idxArr[t * 3 + 1] : t * 3 + 1;
      const ic = idxArr ? idxArr[t * 3 + 2] : t * 3 + 2;

      const u0Raw = uvAttr.getX(ia);
      const v0Raw = uvAttr.getY(ia);
      const u1Raw = uvAttr.getX(ib);
      const v1Raw = uvAttr.getY(ib);
      const u2Raw = uvAttr.getX(ic);
      const v2Raw = uvAttr.getY(ic);

      const uShift = Math.floor((u0Raw + u1Raw + u2Raw) / 3);
      const vShift = Math.floor((v0Raw + v1Raw + v2Raw) / 3);
      const u0 = clamp01(u0Raw - uShift);
      const v0 = clamp01(v0Raw - vShift);
      const u1 = clamp01(u1Raw - uShift);
      const v1 = clamp01(v1Raw - vShift);
      const u2 = clamp01(u2Raw - uShift);
      const v2 = clamp01(v2Raw - vShift);

      // En CanvasTexture (flipY=true), v=0 corresponde al borde inferior (py = res-1)
      const x0 = u0 * (res - 1);
      const y0 = (1 - v0) * (res - 1);
      const x1 = u1 * (res - 1);
      const y1 = (1 - v1) * (res - 1);
      const x2 = u2 * (res - 1);
      const y2 = (1 - v2) * (res - 1);

      const area2 = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0);
      if (Math.abs(area2) < 1e-4) continue;
      const invArea = 1 / area2;

      const minPx = Math.max(0, Math.floor(Math.min(x0, x1, x2)));
      const maxPx = Math.min(res - 1, Math.ceil(Math.max(x0, x1, x2)));
      const minPy = Math.max(0, Math.floor(Math.min(y0, y1, y2)));
      const maxPy = Math.min(res - 1, Math.ceil(Math.max(y0, y1, y2)));

      for (let py = minPy; py <= maxPy; py++) {
        const cy = py + 0.5;
        for (let px = minPx; px <= maxPx; px++) {
          const cx = px + 0.5;
          const b0 = ((x1 - cx) * (y2 - cy) - (x2 - cx) * (y1 - cy)) * invArea;
          const b1 = ((x2 - cx) * (y0 - cy) - (x0 - cx) * (y2 - cy)) * invArea;
          const b2 = 1 - b0 - b1;
          if (b0 < -0.02 || b1 < -0.02 || b2 < -0.02) continue;

          const wx = worldPos[ia * 3] * b0 + worldPos[ib * 3] * b1 + worldPos[ic * 3] * b2;
          const wy =
            worldPos[ia * 3 + 1] * b0 + worldPos[ib * 3 + 1] * b1 + worldPos[ic * 3 + 1] * b2;
          const wz =
            worldPos[ia * 3 + 2] * b0 + worldPos[ib * 3 + 2] * b1 + worldPos[ic * 3 + 2] * b2;

          const ny = clamp01(
            worldNorm[ia * 3 + 1] * b0 + worldNorm[ib * 3 + 1] * b1 + worldNorm[ic * 3 + 1] * b2
          );
          const ao = clamp01(vertAo[ia] * b0 + vertAo[ib] * b1 + vertAo[ic] * b2);
          const curv = vertCurv[ia] * b0 + vertCurv[ib] * b1 + vertCurv[ic] * b2;
          const hNorm = clamp01((wy - sceneBox.min.y) / sceneSpanY);

          const nMain = fbm3(wx * nScale, wy * nScale, wz * nScale, seed);
          const nFine = fbm3(wx * nScale * 3.7, wy * nScale * 3.7, wz * nScale * 3.7, seed + 91);

          let r = baseSrgb.r;
          let g = baseSrgb.g;
          let b = baseSrgb.b;
          if (origMapData) {
            const su = u0Raw * b0 + u1Raw * b1 + u2Raw * b2;
            const sv = v0Raw * b0 + v1Raw * b1 + v2Raw * b2;
            const [tr, tg, tb] = sampleImageBilinear(origMapData, su, sv, origMapFlipY);
            r *= tr;
            g *= tg;
            b *= tb;
          }

          // Microvariación orgánica sobre el material base
          const grain = (nFine - 0.5) * 0.08;
          r = clamp01(r + grain);
          g = clamp01(g + grain);
          b = clamp01(b + grain);
          let rough = clamp01(baseRough + (nFine - 0.5) * 0.14);
          let metal = baseMetal;
          let relief = nFine * 0.35 + nMain * 0.25;

          // Desgaste de aristas convexas (edgeWear)
          if (wEdge > 0 && curv > 0.08) {
            const ew = clamp01((curv - 0.08) * 2.4 * (0.55 + nMain * 0.7) * wEdge);
            r = mixNum(r, Math.min(1, r * 1.35 + 0.18), ew);
            g = mixNum(g, Math.min(1, g * 1.35 + 0.18), ew);
            b = mixNum(b, Math.min(1, b * 1.32 + 0.16), ew);
            rough = mixNum(rough, Math.max(0.18, baseRough * 0.55), ew);
            relief += ew * 0.12;
          }

          // Suciedad en parte inferior y cavidades (dirt)
          if (wDirt > 0) {
            const groundBand = clamp01(1 - hNorm * 3.2);
            const cavityBand = clamp01(-curv * 1.6 + (1 - ao) * 0.9);
            const dirtMask = clamp01((groundBand * 0.7 + cavityBand * 0.55) * (0.5 + nMain * 0.8) * wDirt);
            r = mixNum(r, 0.17 + nFine * 0.06, dirtMask);
            g = mixNum(g, 0.13 + nFine * 0.05, dirtMask);
            b = mixNum(b, 0.09 + nFine * 0.04, dirtMask);
            rough = mixNum(rough, 0.94, dirtMask);
            metal = mixNum(metal, 0.0, dirtMask);
            relief += dirtMask * 0.15;
          }

          // Óxido procedural (rust)
          if (wRust > 0) {
            const rPat = clamp01((nMain * 0.85 + Math.abs(curv) * 0.5 + (1 - ao) * 0.3 - 0.25) * 1.7 * wRust);
            r = mixNum(r, 0.44 + nFine * 0.18, rPat);
            g = mixNum(g, 0.17 + nFine * 0.08, rPat);
            b = mixNum(b, 0.07 + nFine * 0.04, rPat);
            rough = mixNum(rough, 0.86, rPat);
            metal = mixNum(metal, 0.04, rPat);
            relief += rPat * 0.22;
          }

          // Musgo en caras superiores y ocluidas (moss)
          if (wMoss > 0) {
            const mossMask = clamp01(
              ((ny - 0.28) * 1.4 + (1 - ao) * 0.45) * (nMain * 0.85 + nFine * 0.35 - 0.12) * 1.6 * wMoss
            );
            r = mixNum(r, 0.15 + nFine * 0.12, mossMask);
            g = mixNum(g, 0.31 + nFine * 0.18, mossMask);
            b = mixNum(b, 0.10 + nFine * 0.07, mossMask);
            rough = mixNum(rough, 0.95, mossMask);
            metal = mixNum(metal, 0.0, mossMask);
            relief += mossMask * 0.28;
          }

          // Polvo superior (dust)
          if (wDust > 0) {
            const dustMask = clamp01((ny - 0.35) * 1.5 * (0.45 + nMain * 0.75) * wDust);
            r = mixNum(r, 0.64 + nFine * 0.08, dustMask);
            g = mixNum(g, 0.60 + nFine * 0.08, dustMask);
            b = mixNum(b, 0.54 + nFine * 0.07, dustMask);
            rough = mixNum(rough, 0.96, dustMask);
            metal = mixNum(metal, 0.0, dustMask);
          }

          // Nieve superior (snow)
          if (wSnow > 0) {
            const snowMask = clamp01((ny - 0.45) * 2.1 * (0.55 + nMain * 0.6) * wSnow);
            r = mixNum(r, 0.91, snowMask);
            g = mixNum(g, 0.94, snowMask);
            b = mixNum(b, 0.98, snowMask);
            rough = mixNum(rough, 0.56, snowMask);
            metal = mixNum(metal, 0.0, snowMask);
            relief += snowMask * 0.2;
          }

          const aoFactor = clamp01(1 - aoStrength * (1 - ao));
          const albedoAo = clamp01(0.62 + 0.38 * aoFactor);

          const pIdx = py * res + px;
          const p4 = pIdx * 4;
          albedoBuf[p4] = Math.round(r * albedoAo * 255);
          albedoBuf[p4 + 1] = Math.round(g * albedoAo * 255);
          albedoBuf[p4 + 2] = Math.round(b * albedoAo * 255);
          albedoBuf[p4 + 3] = 255;

          ormBuf[p4] = Math.round(aoFactor * 255);
          ormBuf[p4 + 1] = Math.round(clamp01(rough) * 255);
          ormBuf[p4 + 2] = Math.round(clamp01(metal) * 255);
          ormBuf[p4 + 3] = 255;

          heightBuf[pIdx] = relief;
          mask[pIdx] = 1;
        }
      }
    }

    // 4) Dilatación morfológica de 4 px para evitar costuras negras al mipmapear
    dilateRgbaAndHeight(albedoBuf, ormBuf, heightBuf, mask, res, 4);
    const normalBuf = buildNormalFromHeight(heightBuf, mask, res, 1.8);

    const makeCanvasTex = (
      data: Uint8ClampedArray,
      colorSpace: THREE.ColorSpace
    ): THREE.CanvasTexture => {
      const c = document.createElement('canvas');
      c.width = res;
      c.height = res;
      const ctx = c.getContext('2d')!;
      const imgData = ctx.createImageData(res, res);
      imgData.data.set(data);
      ctx.putImageData(imgData, 0, 0);
      const tex = new THREE.CanvasTexture(c);
      tex.colorSpace = colorSpace;
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.needsUpdate = true;
      return tex;
    };

    const albedoTex = makeCanvasTex(albedoBuf, THREE.SRGBColorSpace);
    const ormTex = makeCanvasTex(ormBuf, THREE.NoColorSpace);
    ormTex.channel = 0;
    const normalTex = makeCanvasTex(normalBuf, THREE.NoColorSpace);

    const bakedMat = new THREE.MeshStandardMaterial({
      name: `${stdMat?.name || mesh.name || 'Mat'}_BakedPBR`,
      color: new THREE.Color(0xffffff),
      map: albedoTex,
      aoMap: ormTex,
      aoMapIntensity: 1.0,
      roughnessMap: ormTex,
      roughness: 1.0,
      metalnessMap: ormTex,
      metalness: 1.0,
      normalMap: normalTex,
      normalScale: new THREE.Vector2(0.75, 0.75),
      side: stdMat?.side ?? THREE.FrontSide,
    });

    mesh.material = bakedMat;
    mesh.userData.originalMaterial = bakedMat;
    mesh.userData.pbrBaked = true;
    bakedNames.push(mesh.name || 'Mesh');
  }

  return {
    meshesBaked: bakedNames.length,
    resolution: res,
    elapsedMs: Math.round(performance.now() - start),
    meshNames: bakedNames,
  };
}
