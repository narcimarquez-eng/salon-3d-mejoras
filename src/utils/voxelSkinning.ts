import * as THREE from 'three';
import type { HumanRig, RigBone } from '../human/humanRig';

export type SkinMethod = 'voxel_heat' | 'distance';

export interface VoxelSkinOptions {
  /** Resolución aproximada del eje mayor del grid de vóxeles (clamped 24..72, defecto 48). */
  gridResolution?: number;
  /** Iteraciones de difusión Gauss-Seidel/SOR (defecto 42). */
  iterations?: number;
  /** Factor de sobre-relajación SOR 1.0..1.45 (defecto 1.25). */
  omega?: number;
  /** Exponente para el fallback por distancia en islas desconectadas (defecto 3.5). */
  falloffPower?: number;
  /** Multiplicador del radio de siembra de huesos dentro del volumen sólido (defecto 1.35). */
  seedRadiusScale?: number;
}

export interface VoxelHeatSolver {
  samplePositions(positions: Float32Array): { index: Uint16Array; weight: Float32Array };
  gridDims: [number, number, number];
  solidVoxelCount: number;
  elapsedMs: number;
}

function pointSegDistSq(
  px: number,
  py: number,
  pz: number,
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number
): number {
  const vx = bx - ax;
  const vy = by - ay;
  const vz = bz - az;
  const wx = px - ax;
  const wy = py - ay;
  const wz = pz - az;
  const lenSq = vx * vx + vy * vy + vz * vz;
  if (lenSq < 1e-12) return wx * wx + wy * wy + wz * wz;
  let t = (wx * vx + wy * vy + wz * vz) / lenSq;
  if (t < 0) t = 0;
  else if (t > 1) t = 1;
  const dx = ax + vx * t - px;
  const dy = ay + vy * t - py;
  const dz = az + vz * t - pz;
  return dx * dx + dy * dy + dz * dz;
}

/**
 * Distancia mínima al cuadrado de un punto al triángulo (a, b, c) en 3D (Ericson).
 */
function pointTriDistSq(
  px: number,
  py: number,
  pz: number,
  ax: number,
  ay: number,
  az: number,
  bx: number,
  by: number,
  bz: number,
  cx: number,
  cy: number,
  cz: number
): number {
  const abx = bx - ax, aby = by - ay, abz = bz - az;
  const acx = cx - ax, acy = cy - ay, acz = cz - az;
  const apx = px - ax, apy = py - ay, apz = pz - az;

  const d1 = abx * apx + aby * apy + abz * apz;
  const d2 = acx * apx + acy * apy + acz * apz;
  if (d1 <= 0 && d2 <= 0) return apx * apx + apy * apy + apz * apz;

  const bpx = px - bx, bpy = py - by, bpz = pz - bz;
  const d3 = abx * bpx + aby * bpy + abz * bpz;
  const d4 = acx * bpx + acy * bpy + acz * bpz;
  if (d3 >= 0 && d4 <= d3) return bpx * bpx + bpy * bpy + bpz * bpz;

  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) {
    const v = d1 / (d1 - d3);
    const dx = ax + v * abx - px;
    const dy = ay + v * aby - py;
    const dz = az + v * abz - pz;
    return dx * dx + dy * dy + dz * dz;
  }

  const cpx = px - cx, cpy = py - cy, cpz = pz - cz;
  const d5 = abx * cpx + aby * cpy + abz * cpz;
  const d6 = acx * cpx + acy * cpy + acz * cpz;
  if (d6 >= 0 && d5 <= d6) return cpx * cpx + cpy * cpy + cpz * cpz;

  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) {
    const w = d2 / (d2 - d6);
    const dx = ax + w * acx - px;
    const dy = ay + w * acy - py;
    const dz = az + w * acz - pz;
    return dx * dx + dy * dy + dz * dz;
  }

  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
    const w = (d4 - d3) / (d4 - d3 + (d5 - d6));
    const dx = bx + w * (cx - bx) - px;
    const dy = by + w * (cy - by) - py;
    const dz = bz + w * (cz - bz) - pz;
    return dx * dx + dy * dy + dz * dz;
  }

  const denom = 1 / Math.max(1e-18, va + vb + vc);
  const v = vb * denom;
  const w = vc * denom;
  const dx = ax + abx * v + acx * w - px;
  const dy = ay + aby * v + acy * w - py;
  const dz = az + abz * v + acz * w - pz;
  return dx * dx + dy * dy + dz * dz;
}

function assignFallbackDistanceWeights(
  px: number,
  py: number,
  pz: number,
  bones: RigBone[],
  falloffPower: number,
  outIdx: Uint16Array,
  outW: Float32Array,
  vertIndex: number
): void {
  const B = bones.length;
  const bestI = [-1, -1, -1, -1];
  const bestD = [Infinity, Infinity, Infinity, Infinity];

  for (let b = 0; b < B; b++) {
    const bone = bones[b];
    const d2 = pointSegDistSq(
      px,
      py,
      pz,
      bone.head[0],
      bone.head[1],
      bone.head[2],
      bone.tail[0],
      bone.tail[1],
      bone.tail[2]
    );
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

  let wSum = 0;
  const rawW = [0, 0, 0, 0];
  const exp = falloffPower * 0.5;
  for (let k = 0; k < 4; k++) {
    if (bestI[k] < 0) continue;
    const w = 1 / Math.pow(Math.max(bestD[k], 1e-8), exp);
    rawW[k] = w;
    wSum += w;
  }

  const off = vertIndex * 4;
  if (wSum <= 0) {
    outIdx[off] = 0;
    outW[off] = 1;
    return;
  }
  for (let k = 0; k < 4; k++) {
    outIdx[off + k] = bestI[k] >= 0 ? bestI[k] : 0;
    outW[off + k] = rawW[k] / wSum;
  }
}

/**
 * Construye el volumen de vóxeles de un modelo (una o varias geometrías en espacio del esqueleto)
 * y resuelve la difusión de calor geodésica dentro del volumen sólido para evitar sangrado por aire.
 */
export function createVoxelHeatSolver(
  geometries: THREE.BufferGeometry | THREE.BufferGeometry[],
  rig: HumanRig,
  options: VoxelSkinOptions = {}
): VoxelHeatSolver {
  const t0 = typeof performance !== 'undefined' ? performance.now() : Date.now();
  const geoList = Array.isArray(geometries) ? geometries : [geometries];
  const bones = rig.bones;
  const B = bones.length;

  if (B === 0 || geoList.length === 0) {
    return {
      gridDims: [1, 1, 1],
      solidVoxelCount: 0,
      elapsedMs: 0,
      samplePositions(positions: Float32Array) {
        const count = Math.floor(positions.length / 3);
        const index = new Uint16Array(count * 4);
        const weight = new Float32Array(count * 4);
        for (let i = 0; i < count; i++) weight[i * 4] = 1;
        return { index, weight };
      },
    };
  }

  // 1. Caja envolvente conjunta de mallas y huesos
  const box = new THREE.Box3();
  for (const g of geoList) {
    const pos = g.getAttribute('position');
    if (!pos) continue;
    for (let i = 0; i < pos.count; i++) {
      box.expandByPoint(new THREE.Vector3(pos.getX(i), pos.getY(i), pos.getZ(i)));
    }
  }
  for (const b of bones) {
    box.expandByPoint(new THREE.Vector3(b.head[0], b.head[1], b.head[2]));
    box.expandByPoint(new THREE.Vector3(b.tail[0], b.tail[1], b.tail[2]));
  }

  const size = new THREE.Vector3();
  box.getSize(size);
  const maxSpan = Math.max(size.x, size.y, size.z, 1e-3);
  const targetRes = Math.max(24, Math.min(72, Math.round(options.gridResolution ?? 48)));
  const pitch = maxSpan / targetRes;

  // Margen exterior de 2 vóxeles para garantizar BFS flood-fill completo por los 6 lados
  const pad = pitch * 2;
  const minX = box.min.x - pad;
  const minY = box.min.y - pad;
  const minZ = box.min.z - pad;
  const nx = Math.max(8, Math.min(80, Math.ceil((size.x + pad * 2) / pitch) + 1));
  const ny = Math.max(8, Math.min(80, Math.ceil((size.y + pad * 2) / pitch) + 1));
  const nz = Math.max(8, Math.min(80, Math.ceil((size.z + pad * 2) / pitch) + 1));
  const totalVoxels = nx * ny * nz;
  const strideY = nx;
  const strideZ = nx * ny;

  // state: 0 = no visitado, 1 = superficie malla, 2 = aire exterior, 3 = sólido interior
  const voxelState = new Uint8Array(totalVoxels);
  const surfRadiusSq = (pitch * 0.85) ** 2;

  // 2. Rasterización conservadora de todos los triángulos
  for (const g of geoList) {
    const posAttr = g.getAttribute('position');
    if (!posAttr || posAttr.count < 3) continue;
    const idxAttr = g.getIndex();
    const triCount = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(posAttr.count / 3);
    const invPitch = 1 / pitch;

    for (let t = 0; t < triCount; t++) {
      const i0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
      const i1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
      const i2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;

      const ax = posAttr.getX(i0), ay = posAttr.getY(i0), az = posAttr.getZ(i0);
      const bx = posAttr.getX(i1), by = posAttr.getY(i1), bz = posAttr.getZ(i1);
      const cx = posAttr.getX(i2), cy = posAttr.getY(i2), cz = posAttr.getZ(i2);

      const tMinX = Math.min(ax, bx, cx) - pitch * 0.75;
      const tMaxX = Math.max(ax, bx, cx) + pitch * 0.75;
      const tMinY = Math.min(ay, by, cy) - pitch * 0.75;
      const tMaxY = Math.max(ay, by, cy) + pitch * 0.75;
      const tMinZ = Math.min(az, bz, cz) - pitch * 0.75;
      const tMaxZ = Math.max(az, bz, cz) + pitch * 0.75;

      const ix0 = Math.max(1, Math.floor((tMinX - minX) * invPitch));
      const ix1 = Math.min(nx - 2, Math.ceil((tMaxX - minX) * invPitch));
      const iy0 = Math.max(1, Math.floor((tMinY - minY) * invPitch));
      const iy1 = Math.min(ny - 2, Math.ceil((tMaxY - minY) * invPitch));
      const iz0 = Math.max(1, Math.floor((tMinZ - minZ) * invPitch));
      const iz1 = Math.min(nz - 2, Math.ceil((tMaxZ - minZ) * invPitch));

      for (let iz = iz0; iz <= iz1; iz++) {
        const vz = minZ + (iz + 0.5) * pitch;
        const zOff = iz * strideZ;
        for (let iy = iy0; iy <= iy1; iy++) {
          const vy = minY + (iy + 0.5) * pitch;
          const yOff = zOff + iy * strideY;
          for (let ix = ix0; ix <= ix1; ix++) {
            const cell = yOff + ix;
            if (voxelState[cell] === 1) continue;
            const vx = minX + (ix + 0.5) * pitch;
            if (pointTriDistSq(vx, vy, vz, ax, ay, az, bx, by, bz, cx, cy, cz) <= surfRadiusSq) {
              voxelState[cell] = 1;
            }
          }
        }
      }
    }
  }

  // 3. BFS Flood-fill desde las esquinas exteriores para separar aire exterior (2) de sólido interior (3)
  const queue = new Int32Array(totalVoxels);
  let qHead = 0;
  let qTail = 0;

  if (voxelState[0] === 0) {
    voxelState[0] = 2;
    queue[qTail++] = 0;
  }

  while (qHead < qTail) {
    const cur = queue[qHead++];
    const iz = Math.floor(cur / strideZ);
    const rem = cur - iz * strideZ;
    const iy = Math.floor(rem / strideY);
    const ix = rem - iy * strideY;

    if (ix > 0) {
      const nb = cur - 1;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
    if (ix + 1 < nx) {
      const nb = cur + 1;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
    if (iy > 0) {
      const nb = cur - strideY;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
    if (iy + 1 < ny) {
      const nb = cur + strideY;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
    if (iz > 0) {
      const nb = cur - strideZ;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
    if (iz + 1 < nz) {
      const nb = cur + strideZ;
      if (voxelState[nb] === 0) { voxelState[nb] = 2; queue[qTail++] = nb; }
    }
  }

  // Indexar solo vóxeles sólidos (superficie=1 o interior=0->3)
  const gridToSolid = new Int32Array(totalVoxels).fill(-1);
  const solidToGrid: number[] = [];
  for (let i = 0; i < totalVoxels; i++) {
    if (voxelState[i] === 0) voxelState[i] = 3;
    if (voxelState[i] === 1 || voxelState[i] === 3) {
      gridToSolid[i] = solidToGrid.length;
      solidToGrid.push(i);
    }
  }

  const S = solidToGrid.length;
  const seedBone = new Int16Array(S).fill(-1);
  const seedRadiusSq = (pitch * (options.seedRadiusScale ?? 1.35)) ** 2;

  // 4. Sembrar Dirichlet en vóxeles sólidos tocados por cada segmento óseo
  // Asignamos cada vóxel al hueso más cercano si está dentro de su radio de siembra
  const boneBestSolid = new Int32Array(B).fill(-1);
  const boneBestDistSq = new Float64Array(B).fill(Infinity);

  const solidDistSq = new Float32Array(S).fill(Infinity);

  for (let si = 0; si < S; si++) {
    const g = solidToGrid[si];
    const iz = Math.floor(g / strideZ);
    const rem = g - iz * strideZ;
    const iy = Math.floor(rem / strideY);
    const ix = rem - iy * strideY;
    const vx = minX + (ix + 0.5) * pitch;
    const vy = minY + (iy + 0.5) * pitch;
    const vz = minZ + (iz + 0.5) * pitch;

    let bestB = -1;
    let bestD2 = Infinity;
    for (let b = 0; b < B; b++) {
      const bone = bones[b];
      const d2 = pointSegDistSq(
        vx,
        vy,
        vz,
        bone.head[0],
        bone.head[1],
        bone.head[2],
        bone.tail[0],
        bone.tail[1],
        bone.tail[2]
      );
      if (d2 < boneBestDistSq[b]) {
        boneBestDistSq[b] = d2;
        boneBestSolid[b] = si;
      }
      if (d2 < bestD2) {
        bestD2 = d2;
        bestB = b;
      }
    }

    if (bestB >= 0 && bestD2 <= seedRadiusSq) {
      seedBone[si] = bestB;
      solidDistSq[si] = bestD2;
    }
  }

  // Asegurar que cada hueso tiene al menos un vóxel sólido anclado si está razonablemente cerca de la malla
  const maxAnchorDistSq = (maxSpan * 0.25) ** 2;
  for (let b = 0; b < B; b++) {
    const si = boneBestSolid[b];
    if (si >= 0 && boneBestDistSq[b] <= maxAnchorDistSq) {
      if (seedBone[si] < 0 || boneBestDistSq[b] < solidDistSq[si]) {
        seedBone[si] = b;
        solidDistSq[si] = boneBestDistSq[b];
      }
    }
  }

  // 5. Preparar grafo compacto de 6 vecinos sólidos para difusión sin saltos por el aire
  const activeIndices: number[] = [];
  const heat = new Float32Array(S * B);
  for (let si = 0; si < S; si++) {
    const sb = seedBone[si];
    if (sb >= 0) {
      heat[si * B + sb] = 1.0;
    } else {
      activeIndices.push(si);
    }
  }

  const A = activeIndices.length;
  const activeNbrs = new Int32Array(A * 6).fill(-1);
  const activeInvDeg = new Float32Array(A);

  for (let ai = 0; ai < A; ai++) {
    const si = activeIndices[ai];
    const g = solidToGrid[si];
    const iz = Math.floor(g / strideZ);
    const rem = g - iz * strideZ;
    const iy = Math.floor(rem / strideY);
    const ix = rem - iy * strideY;

    let deg = 0;
    const nBase = ai * 6;
    if (ix > 0) {
      const sNb = gridToSolid[g - 1];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    if (ix + 1 < nx) {
      const sNb = gridToSolid[g + 1];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    if (iy > 0) {
      const sNb = gridToSolid[g - strideY];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    if (iy + 1 < ny) {
      const sNb = gridToSolid[g + strideY];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    if (iz > 0) {
      const sNb = gridToSolid[g - strideZ];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    if (iz + 1 < nz) {
      const sNb = gridToSolid[g + strideZ];
      if (sNb >= 0) activeNbrs[nBase + deg++] = sNb;
    }
    activeInvDeg[ai] = deg > 0 ? 1 / deg : 0;
  }

  // 6. Relajación Gauss-Seidel / SOR (condición Neumann en borde sólido-aire -> sum(pesos) ≈ 1)
  const iterations = Math.max(10, Math.min(120, Math.round(options.iterations ?? 42)));
  const omega = Math.max(1.0, Math.min(1.45, options.omega ?? 1.25));
  const oneMinusOmega = 1 - omega;

  for (let iter = 0; iter < iterations; iter++) {
    for (let ai = 0; ai < A; ai++) {
      const invDeg = activeInvDeg[ai];
      if (invDeg === 0) continue;
      const si = activeIndices[ai];
      const selfBase = si * B;
      const nBase = ai * 6;

      const n0 = activeNbrs[nBase];
      const n1 = activeNbrs[nBase + 1];
      const n2 = activeNbrs[nBase + 2];
      const n3 = activeNbrs[nBase + 3];
      const n4 = activeNbrs[nBase + 4];
      const n5 = activeNbrs[nBase + 5];

      const o0 = n0 >= 0 ? n0 * B : -1;
      const o1 = n1 >= 0 ? n1 * B : -1;
      const o2 = n2 >= 0 ? n2 * B : -1;
      const o3 = n3 >= 0 ? n3 * B : -1;
      const o4 = n4 >= 0 ? n4 * B : -1;
      const o5 = n5 >= 0 ? n5 * B : -1;

      for (let b = 0; b < B; b++) {
        let sum = 0;
        if (o0 >= 0) sum += heat[o0 + b];
        if (o1 >= 0) sum += heat[o1 + b];
        if (o2 >= 0) sum += heat[o2 + b];
        if (o3 >= 0) sum += heat[o3 + b];
        if (o4 >= 0) sum += heat[o4 + b];
        if (o5 >= 0) sum += heat[o5 + b];
        const avg = sum * invDeg;
        const val = oneMinusOmega * heat[selfBase + b] + omega * avg;
        heat[selfBase + b] = val < 0 ? 0 : val > 1 ? 1 : val;
      }
    }
  }

  const falloffPower = options.falloffPower ?? 3.5;
  const elapsedMs = (typeof performance !== 'undefined' ? performance.now() : Date.now()) - t0;

  return {
    gridDims: [nx, ny, nz],
    solidVoxelCount: S,
    elapsedMs,
    samplePositions(positions: Float32Array): { index: Uint16Array; weight: Float32Array } {
      const vCount = Math.floor(positions.length / 3);
      const outIdx = new Uint16Array(vCount * 4);
      const outW = new Float32Array(vCount * 4);
      const invPitch = 1 / pitch;
      const boneBuf = new Float32Array(B);

      for (let v = 0; v < vCount; v++) {
        const px = positions[v * 3];
        const py = positions[v * 3 + 1];
        const pz = positions[v * 3 + 2];

        const fx = (px - minX) * invPitch - 0.5;
        const fy = (py - minY) * invPitch - 0.5;
        const fz = (pz - minZ) * invPitch - 0.5;

        const ix0 = Math.max(0, Math.min(nx - 2, Math.floor(fx)));
        const iy0 = Math.max(0, Math.min(ny - 2, Math.floor(fy)));
        const iz0 = Math.max(0, Math.min(nz - 2, Math.floor(fz)));
        const tx = Math.max(0, Math.min(1, fx - ix0));
        const ty = Math.max(0, Math.min(1, fy - iy0));
        const tz = Math.max(0, Math.min(1, fz - iz0));

        boneBuf.fill(0);
        let solidW = 0;

        for (let dz = 0; dz <= 1; dz++) {
          const wz = dz === 0 ? 1 - tz : tz;
          const zBase = (iz0 + dz) * strideZ;
          for (let dy = 0; dy <= 1; dy++) {
            const wy = wz * (dy === 0 ? 1 - ty : ty);
            const yBase = zBase + (iy0 + dy) * strideY;
            for (let dx = 0; dx <= 1; dx++) {
              const sIdx = gridToSolid[yBase + ix0 + dx];
              if (sIdx < 0) continue;
              const w = wy * (dx === 0 ? 1 - tx : tx) + 1e-4;
              const sBase = sIdx * B;
              let cellSum = 0;
              for (let b = 0; b < B; b++) cellSum += heat[sBase + b];
              if (cellSum <= 1e-6) continue;
              solidW += w;
              for (let b = 0; b < B; b++) {
                boneBuf[b] += heat[sBase + b] * w;
              }
            }
          }
        }

        // Si cayó en un borde sin vecino sólido trilineal, buscar vóxel sólido más cercano en 3x3x3
        if (solidW <= 1e-7) {
          const cx = Math.max(0, Math.min(nx - 1, Math.round(fx)));
          const cy = Math.max(0, Math.min(ny - 1, Math.round(fy)));
          const cz = Math.max(0, Math.min(nz - 1, Math.round(fz)));
          let bestS = -1;
          let bestD2 = Infinity;
          for (let dz = -1; dz <= 1; dz++) {
            const gz = cz + dz;
            if (gz < 0 || gz >= nz) continue;
            for (let dy = -1; dy <= 1; dy++) {
              const gy = cy + dy;
              if (gy < 0 || gy >= ny) continue;
              for (let dx = -1; dx <= 1; dx++) {
                const gx = cx + dx;
                if (gx < 0 || gx >= nx) continue;
                const sIdx = gridToSolid[gz * strideZ + gy * strideY + gx];
                if (sIdx < 0) continue;
                const vx = minX + (gx + 0.5) * pitch;
                const vy = minY + (gy + 0.5) * pitch;
                const vz = minZ + (gz + 0.5) * pitch;
                const d2 = (vx - px) ** 2 + (vy - py) ** 2 + (vz - pz) ** 2;
                if (d2 < bestD2) {
                  let cellSum = 0;
                  const sBase = sIdx * B;
                  for (let b = 0; b < B; b++) cellSum += heat[sBase + b];
                  if (cellSum > 1e-6) {
                    bestD2 = d2;
                    bestS = sIdx;
                  }
                }
              }
            }
          }
          if (bestS >= 0) {
            const sBase = bestS * B;
            for (let b = 0; b < B; b++) boneBuf[b] = heat[sBase + b];
            solidW = 1;
          }
        }

        if (solidW <= 1e-7) {
          // Isla flotante sin calor alcanzado: fallback suave por distancia
          assignFallbackDistanceWeights(px, py, pz, bones, falloffPower, outIdx, outW, v);
          continue;
        }

        // Tomar top-4 huesos más influyentes y normalizar a suma 1.0
        const topI = [-1, -1, -1, -1];
        const topV = [0, 0, 0, 0];
        for (let b = 0; b < B; b++) {
          const val = boneBuf[b];
          if (val <= 1e-6) continue;
          for (let k = 0; k < 4; k++) {
            if (val > topV[k]) {
              for (let m = 3; m > k; m--) {
                topV[m] = topV[m - 1];
                topI[m] = topI[m - 1];
              }
              topV[k] = val;
              topI[k] = b;
              break;
            }
          }
        }

        let norm = 0;
        for (let k = 0; k < 4; k++) {
          if (topI[k] >= 0 && topV[k] > 1e-5) norm += topV[k];
        }
        const off = v * 4;
        if (norm <= 1e-7) {
          assignFallbackDistanceWeights(px, py, pz, bones, falloffPower, outIdx, outW, v);
          continue;
        }
        for (let k = 0; k < 4; k++) {
          if (topI[k] >= 0 && topV[k] > 1e-5) {
            outIdx[off + k] = topI[k];
            outW[off + k] = topV[k] / norm;
          } else {
            outIdx[off + k] = 0;
            outW[off + k] = 0;
          }
        }
      }

      return { index: outIdx, weight: outW };
    },
  };
}

/**
 * Calcula los pesos de skinning top-4 mediante difusión de calor voxelizada sobre una geometría.
 */
export function computeVoxelHeatSkinWeights(
  geo: THREE.BufferGeometry,
  rig: HumanRig,
  options: VoxelSkinOptions = {}
): { index: Uint16Array; weight: Float32Array } {
  const posAttr = geo.getAttribute('position');
  if (!posAttr) {
    return { index: new Uint16Array(0), weight: new Float32Array(0) };
  }
  const solver = createVoxelHeatSolver(geo, rig, options);
  const posArr =
    posAttr.array instanceof Float32Array
      ? posAttr.array
      : Float32Array.from(posAttr.array as ArrayLike<number>);
  return solver.samplePositions(posArr);
}
