/**
 * Sistema de dispersión procedural con muestreo Poisson-disk ponderado por área
 * para colocar rocas, cristales, vegetación, remaches o detalles sobre superficies 3D.
 */
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export interface ScatterOptions {
  count?: number;
  minDist?: number;
  maxSlopeDeg?: number;
  minHeight?: number;
  maxHeight?: number;
  alignNormal?: number; // 0 = vertical (+Y), 1 = normal de superficie
  scaleMin?: number;
  scaleMax?: number;
  randomYaw?: boolean;
  seed?: number;
  name?: string;
  batchMerge?: boolean;
}

export interface ScatterResult {
  group: THREE.Group;
  placedCount: number;
  drawCalls: number;
  totalTriangles: number;
}

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface WorldTri {
  ax: number;
  ay: number;
  az: number;
  bx: number;
  by: number;
  bz: number;
  cx: number;
  cy: number;
  cz: number;
  nx: number;
  ny: number;
  nz: number;
}

function extractWorldTriangles(surface: THREE.Object3D): {
  tris: WorldTri[];
  cdf: Float64Array;
  totalArea: number;
} {
  surface.updateMatrixWorld(true);
  const tris: WorldTri[] = [];
  const areas: number[] = [];
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const ab = new THREE.Vector3();
  const ac = new THREE.Vector3();
  const norm = new THREE.Vector3();

  surface.traverse((obj) => {
    const m = obj as THREE.Mesh;
    if (!m.isMesh || !m.geometry?.attributes?.position) return;
    const pos = m.geometry.attributes.position as THREE.BufferAttribute;
    const idx = m.geometry.index;
    const triCount = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
    for (let t = 0; t < triCount; t++) {
      const ia = idx ? idx.getX(t * 3) : t * 3;
      const ib = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
      const ic = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
      a.fromBufferAttribute(pos, ia).applyMatrix4(m.matrixWorld);
      b.fromBufferAttribute(pos, ib).applyMatrix4(m.matrixWorld);
      c.fromBufferAttribute(pos, ic).applyMatrix4(m.matrixWorld);
      ab.subVectors(b, a);
      ac.subVectors(c, a);
      norm.crossVectors(ab, ac);
      const area = norm.length() * 0.5;
      if (!Number.isFinite(area) || area < 1e-8) continue;
      norm.normalize();
      tris.push({
        ax: a.x,
        ay: a.y,
        az: a.z,
        bx: b.x,
        by: b.y,
        bz: b.z,
        cx: c.x,
        cy: c.y,
        cz: c.z,
        nx: norm.x,
        ny: norm.y,
        nz: norm.z,
      });
      areas.push(area);
    }
  });

  const cdf = new Float64Array(areas.length);
  let totalArea = 0;
  for (let i = 0; i < areas.length; i++) {
    totalArea += areas[i];
    cdf[i] = totalArea;
  }
  return { tris, cdf, totalArea };
}

function sampleTriIndex(cdf: Float64Array, totalArea: number, u: number): number {
  const target = u * totalArea;
  let lo = 0;
  let hi = cdf.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (cdf[mid] < target) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

function prepareNormalizedGeometry(
  rawGeo: THREE.BufferGeometry,
  worldTransform: THREE.Matrix4
): THREE.BufferGeometry {
  const geo = rawGeo.index ? rawGeo.toNonIndexed() : rawGeo.clone();
  const keep = new Set(['position', 'normal', 'uv']);
  for (const attr of Object.keys(geo.attributes)) {
    if (!keep.has(attr)) geo.deleteAttribute(attr);
  }
  if (!geo.attributes.normal) geo.computeVertexNormals();
  if (!geo.attributes.uv) {
    const cnt = geo.attributes.position.count;
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(cnt * 2), 2));
  }
  geo.applyMatrix4(worldTransform);
  return geo;
}

/**
 * Dispersa múltiples copias de `instanceSource` sobre la superficie de `surfaceTarget`
 * usando muestreo por área, filtrado de pendiente/altura y distancia mínima Poisson-disk.
 */
export function scatterOnSurface(
  surfaceTarget: THREE.Object3D,
  instanceSource: THREE.Object3D,
  options: ScatterOptions = {}
): ScatterResult {
  const targetCount = Math.max(1, Math.min(2500, Math.round(options.count ?? 30)));
  const minDist = Math.max(0.001, options.minDist ?? 0.12);
  const maxSlopeDeg = Math.max(0, Math.min(180, options.maxSlopeDeg ?? 45));
  const minNormalY = Math.cos((maxSlopeDeg * Math.PI) / 180);
  const minHeight = options.minHeight ?? -1e9;
  const maxHeight = options.maxHeight ?? 1e9;
  const alignNormal = Math.max(0, Math.min(1, options.alignNormal ?? 0.8));
  const scaleMin = Math.max(0.02, options.scaleMin ?? 0.75);
  const scaleMax = Math.max(scaleMin, options.scaleMax ?? 1.25);
  const randomYaw = options.randomYaw !== false;
  const rng = mulberry32(options.seed ?? 42);
  const batchMerge = options.batchMerge !== false;

  const { tris, cdf, totalArea } = extractWorldTriangles(surfaceTarget);
  const group = new THREE.Group();
  group.name = (options.name || 'Scatter_Group').replace(/\s+/g, '_');

  if (tris.length === 0 || totalArea <= 0) {
    return { group, placedCount: 0, drawCalls: 0, totalTriangles: 0 };
  }

  // Calcular pivote inferior local del objeto instancia para apoyarlo limpio sobre la superficie
  instanceSource.updateMatrixWorld(true);
  const instInvRoot = instanceSource.matrixWorld.clone().invert();
  const instBox = new THREE.Box3().setFromObject(instanceSource);
  const baseOffsetY = Number.isFinite(instBox.min.y)
    ? -(instBox.min.y - (instanceSource.getWorldPosition(new THREE.Vector3()).y || 0))
    : 0;

  // Hash espacial 3D para Poisson-disk O(1)
  const cellSize = minDist;
  const minDistSq = minDist * minDist;
  const grid = new Map<string, Array<[number, number, number]>>();
  const cellKey = (x: number, y: number, z: number) =>
    `${Math.floor(x / cellSize)},${Math.floor(y / cellSize)},${Math.floor(z / cellSize)}`;

  const isFarEnough = (x: number, y: number, z: number): boolean => {
    const cx = Math.floor(x / cellSize);
    const cy = Math.floor(y / cellSize);
    const cz = Math.floor(z / cellSize);
    for (let dx = -1; dx <= 1; dx++) {
      for (let dy = -1; dy <= 1; dy++) {
        for (let dz = -1; dz <= 1; dz++) {
          const pts = grid.get(`${cx + dx},${cy + dy},${cz + dz}`);
          if (!pts) continue;
          for (const p of pts) {
            const ddx = p[0] - x;
            const ddy = p[1] - y;
            const ddz = p[2] - z;
            if (ddx * ddx + ddy * ddy + ddz * ddz < minDistSq) return false;
          }
        }
      }
    }
    return true;
  };

  const placements: THREE.Matrix4[] = [];
  const maxAttempts = Math.min(80000, Math.max(targetCount * 28, 800));
  const up = new THREE.Vector3(0, 1, 0);
  const nVec = new THREE.Vector3();
  const qAlign = new THREE.Quaternion();
  const qYaw = new THREE.Quaternion();
  const qIdentity = new THREE.Quaternion();
  const posVec = new THREE.Vector3();
  const scaleVec = new THREE.Vector3();
  const mat4 = new THREE.Matrix4();

  for (let attempt = 0; attempt < maxAttempts && placements.length < targetCount; attempt++) {
    const tri = tris[sampleTriIndex(cdf, totalArea, rng())];
    if (tri.ny < minNormalY) continue;

    const r1 = rng();
    const r2 = rng();
    const sr1 = Math.sqrt(r1);
    const u = 1 - sr1;
    const v = sr1 * (1 - r2);
    const w = sr1 * r2;

    const px = tri.ax * u + tri.bx * v + tri.cx * w;
    const py = tri.ay * u + tri.by * v + tri.cy * w;
    const pz = tri.az * u + tri.bz * v + tri.cz * w;
    if (py < minHeight || py > maxHeight) continue;
    if (!isFarEnough(px, py, pz)) continue;

    const k = cellKey(px, py, pz);
    let bucket = grid.get(k);
    if (!bucket) {
      bucket = [];
      grid.set(k, bucket);
    }
    bucket.push([px, py, pz]);

    nVec.set(tri.nx, tri.ny, tri.nz).normalize();
    qAlign.setFromUnitVectors(up, nVec);
    qIdentity.identity().slerp(qAlign, alignNormal);
    if (randomYaw) {
      qYaw.setFromAxisAngle(up, rng() * Math.PI * 2);
      qIdentity.multiply(qYaw);
    }
    const sc = scaleMin + (scaleMax - scaleMin) * rng();
    scaleVec.set(sc, sc, sc);
    posVec.set(px, py, pz).addScaledVector(nVec, baseOffsetY * sc * 0.85);
    mat4.compose(posVec, qIdentity, scaleVec);
    placements.push(mat4.clone());
  }

  if (placements.length === 0) {
    return { group, placedCount: 0, drawCalls: 0, totalTriangles: 0 };
  }

  const sourceParts: Array<{ mesh: THREE.Mesh; localMatrix: THREE.Matrix4; mat: THREE.Material }> =
    [];
  instanceSource.traverse((obj) => {
    const m = obj as THREE.Mesh;
    if (!m.isMesh || !m.geometry?.attributes?.position) return;
    const localM = new THREE.Matrix4().multiplyMatrices(instInvRoot, m.matrixWorld);
    const rawMat = (m.userData.originalMaterial as THREE.Material | undefined) || m.material;
    const mat = Array.isArray(rawMat) ? rawMat[0] : rawMat;
    sourceParts.push({
      mesh: m,
      localMatrix: localM,
      mat: mat || new THREE.MeshStandardMaterial({ color: 0x88aa66, roughness: 0.8 }),
    });
  });

  let totalTriangles = 0;
  let drawCalls = 0;

  if (batchMerge) {
    const byMat = new Map<THREE.Material, THREE.BufferGeometry[]>();
    const combinedMat = new THREE.Matrix4();
    for (const part of sourceParts) {
      let arr = byMat.get(part.mat);
      if (!arr) {
        arr = [];
        byMat.set(part.mat, arr);
      }
      for (const pMat of placements) {
        combinedMat.multiplyMatrices(pMat, part.localMatrix);
        arr.push(prepareNormalizedGeometry(part.mesh.geometry, combinedMat));
      }
    }

    let idxMat = 0;
    for (const [mat, geos] of byMat) {
      const merged = mergeGeometries(geos, false);
      for (const g of geos) g.dispose();
      if (!merged) continue;
      const batched = new THREE.Mesh(merged, mat);
      batched.name = `${group.name}_Batch_${idxMat++}`;
      batched.castShadow = true;
      batched.receiveShadow = true;
      batched.userData.originalMaterial = mat;
      group.add(batched);
      drawCalls++;
      totalTriangles += Math.floor(merged.attributes.position.count / 3);
    }
  } else {
    for (let i = 0; i < placements.length; i++) {
      const pMat = placements[i];
      for (const part of sourceParts) {
        const cloneGeo = part.mesh.geometry.clone();
        const combined = new THREE.Matrix4().multiplyMatrices(pMat, part.localMatrix);
        const cloneMesh = new THREE.Mesh(cloneGeo, part.mat);
        cloneMesh.name = `${group.name}_${i}`;
        cloneMesh.applyMatrix4(combined);
        cloneMesh.castShadow = true;
        cloneMesh.receiveShadow = true;
        cloneMesh.userData.originalMaterial = part.mat;
        group.add(cloneMesh);
        drawCalls++;
        const tri = cloneGeo.index
          ? Math.floor(cloneGeo.index.count / 3)
          : Math.floor(cloneGeo.attributes.position.count / 3);
        totalTriangles += tri;
      }
    }
  }

  return {
    group,
    placedCount: placements.length,
    drawCalls,
    totalTriangles,
  };
}
