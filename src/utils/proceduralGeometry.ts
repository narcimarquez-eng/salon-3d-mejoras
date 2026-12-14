import * as THREE from 'three';
import { toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export type OriginSetMode =
  | 'ORIGIN_GEOMETRY'
  | 'GEOMETRY_ORIGIN'
  | 'ORIGIN_CENTER_OF_MASS'
  | 'ORIGIN_CENTER_OF_VOLUME'
  | 'ORIGIN_CURSOR';

export interface LoftOptions {
  closed?: boolean;
  capStart?: boolean;
  capEnd?: boolean;
  resampleCount?: number;
  creaseAngleDeg?: number;
}

export interface SweepOptions {
  closedPath?: boolean;
  closedProfile?: boolean;
  catmullRomSamples?: number;
  twistStartRad?: number;
  twistEndRad?: number;
  scaleStart?: number;
  scaleEnd?: number;
  scaleCurve?: number[];
  capEnds?: boolean;
  upHint?: [number, number, number];
  creaseAngleDeg?: number;
}

export interface RevolveLatheOptions {
  segments?: number;
  phiStart?: number;
  phiLength?: number;
  creaseAngleDeg?: number;
}

function resampleSection(
  pts: THREE.Vector3[],
  targetCount: number,
  closed: boolean
): THREE.Vector3[] {
  if (pts.length === 0) return [];
  if (pts.length === 1) return Array.from({ length: targetCount }, () => pts[0].clone());
  if (pts.length === targetCount) return pts.map((p) => p.clone());

  const src = closed ? [...pts, pts[0]] : pts;
  const cumLen = new Float64Array(src.length);
  for (let i = 1; i < src.length; i++) {
    cumLen[i] = cumLen[i - 1] + src[i].distanceTo(src[i - 1]);
  }
  const totalLen = cumLen[src.length - 1];
  if (totalLen <= 1e-9) {
    return Array.from({ length: targetCount }, () => pts[0].clone());
  }

  const out: THREE.Vector3[] = [];
  const denom = closed ? targetCount : Math.max(1, targetCount - 1);
  let seg = 0;
  for (let k = 0; k < targetCount; k++) {
    const d = (k / denom) * totalLen;
    while (seg < src.length - 2 && cumLen[seg + 1] < d) seg++;
    const segLen = Math.max(1e-12, cumLen[seg + 1] - cumLen[seg]);
    const t = Math.max(0, Math.min(1, (d - cumLen[seg]) / segLen));
    out.push(new THREE.Vector3().lerpVectors(src[seg], src[seg + 1], t));
  }
  return out;
}

function alignClosedRing(prev: THREE.Vector3[], next: THREE.Vector3[]): THREE.Vector3[] {
  const n = next.length;
  if (n <= 1 || prev.length !== n) return next;
  let bestShift = 0;
  let bestCost = Infinity;
  for (let shift = 0; shift < n; shift++) {
    let cost = 0;
    for (let i = 0; i < n; i++) {
      cost += prev[i].distanceToSquared(next[(i + shift) % n]);
    }
    if (cost < bestCost) {
      bestCost = cost;
      bestShift = shift;
    }
  }
  if (bestShift === 0) return next;
  return next.map((_, i) => next[(i + bestShift) % n]);
}

function computePolygonNormalNewell(ring: THREE.Vector3[]): THREE.Vector3 {
  const n = new THREE.Vector3();
  const len = ring.length;
  for (let i = 0; i < len; i++) {
    const curr = ring[i];
    const next = ring[(i + 1) % len];
    n.x += (curr.y - next.y) * (curr.z + next.z);
    n.y += (curr.z - next.z) * (curr.x + next.x);
    n.z += (curr.x - next.x) * (curr.y + next.y);
  }
  if (n.lengthSq() < 1e-12) return new THREE.Vector3(0, 1, 0);
  return n.normalize();
}

function triangulateCap(
  ring: THREE.Vector3[],
  outwardNormal: THREE.Vector3,
  positions: number[],
  uvs: number[],
  indices: number[]
): void {
  if (ring.length < 3) return;

  const centroid = new THREE.Vector3();
  for (const p of ring) centroid.add(p);
  centroid.divideScalar(ring.length);

  const n = outwardNormal.clone().normalize();
  const ref = Math.abs(n.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0);
  const tangentU = new THREE.Vector3().crossVectors(ref, n).normalize();
  const tangentV = new THREE.Vector3().crossVectors(n, tangentU).normalize();

  const pts2D: THREE.Vector2[] = [];
  let minU = Infinity, maxU = -Infinity, minV = Infinity, maxV = -Infinity;
  for (const p of ring) {
    const rel = p.clone().sub(centroid);
    const u = rel.dot(tangentU);
    const v = rel.dot(tangentV);
    pts2D.push(new THREE.Vector2(u, v));
    minU = Math.min(minU, u);
    maxU = Math.max(maxU, u);
    minV = Math.min(minV, v);
    maxV = Math.max(maxV, v);
  }

  const tris = THREE.ShapeUtils.triangulateShape(pts2D, []);
  if (tris.length === 0) return;

  const spanU = Math.max(1e-6, maxU - minU);
  const spanV = Math.max(1e-6, maxV - minV);
  const baseVert = positions.length / 3;

  for (let i = 0; i < ring.length; i++) {
    positions.push(ring[i].x, ring[i].y, ring[i].z);
    uvs.push((pts2D[i].x - minU) / spanU, (pts2D[i].y - minV) / spanV);
  }

  const e1 = new THREE.Vector3();
  const e2 = new THREE.Vector3();
  const triNormal = new THREE.Vector3();

  for (const [a, b, c] of tris) {
    e1.subVectors(ring[b], ring[a]);
    e2.subVectors(ring[c], ring[a]);
    triNormal.crossVectors(e1, e2);
    if (triNormal.dot(n) >= 0) {
      indices.push(baseVert + a, baseVert + b, baseVert + c);
    } else {
      indices.push(baseVert + a, baseVert + c, baseVert + b);
    }
  }
}

/**
 * Crea una malla continua interpolando (loft) entre una secuencia de secciones/anillos 3D.
 */
export function loftSections(
  sections: [number, number, number][][],
  options: LoftOptions = {}
): THREE.BufferGeometry {
  if (sections.length < 2) {
    throw new Error('loftSections requiere al menos 2 secciones');
  }

  const closedProfile = options.closed ?? true;
  const maxPts = options.resampleCount
    ? Math.max(3, Math.round(options.resampleCount))
    : Math.max(...sections.map((s) => s.length));

  const rings: THREE.Vector3[][] = [];
  for (let s = 0; s < sections.length; s++) {
    const raw = sections[s].map((p) => new THREE.Vector3(p[0], p[1], p[2]));
    let resampled = resampleSection(raw, maxPts, closedProfile);
    if (closedProfile && s > 0) {
      resampled = alignClosedRing(rings[s - 1], resampled);
    }
    rings.push(resampled);
  }

  // Asegurar que la orientación de los anillos apunta coherente con la tangente de avance (para winding CCW exterior)
  if (closedProfile && rings.length >= 2) {
    const c0 = new THREE.Vector3();
    const c1 = new THREE.Vector3();
    for (const p of rings[0]) c0.add(p);
    for (const p of rings[rings.length - 1]) c1.add(p);
    c0.divideScalar(rings[0].length);
    c1.divideScalar(rings[rings.length - 1].length);
    const axis = c1.sub(c0);
    if (axis.lengthSq() > 1e-10) {
      const polyN = computePolygonNormalNewell(rings[0]);
      if (polyN.dot(axis) < 0) {
        for (let r = 0; r < rings.length; r++) {
          rings[r] = [rings[r][0], ...rings[r].slice(1).reverse()];
          if (r > 0) rings[r] = alignClosedRing(rings[r - 1], rings[r]);
        }
      }
    }
  }

  const S = rings.length;
  const P = maxPts;
  const cols = closedProfile ? P + 1 : P;

  const arcAlong = new Float64Array(S);
  const centroids = rings.map((ring) => {
    const c = new THREE.Vector3();
    for (const p of ring) c.add(p);
    return c.divideScalar(ring.length);
  });
  for (let s = 1; s < S; s++) {
    arcAlong[s] = arcAlong[s - 1] + centroids[s].distanceTo(centroids[s - 1]);
  }
  const totalAlong = Math.max(1e-6, arcAlong[S - 1]);

  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  for (let s = 0; s < S; s++) {
    const vCoord = arcAlong[s] / totalAlong;
    for (let j = 0; j < cols; j++) {
      const p = rings[s][j % P];
      positions.push(p.x, p.y, p.z);
      uvs.push(j / Math.max(1, cols - 1), vCoord);
    }
  }

  for (let s = 0; s < S - 1; s++) {
    for (let j = 0; j < cols - 1; j++) {
      const a = s * cols + j;
      const b = s * cols + (j + 1);
      const c = (s + 1) * cols + (j + 1);
      const d = (s + 1) * cols + j;
      indices.push(a, b, c, a, c, d);
    }
  }

  if (closedProfile && options.capStart) {
    const nStart = centroids[1].clone().sub(centroids[0]);
    const capN = nStart.lengthSq() > 1e-10 ? nStart.negate().normalize() : computePolygonNormalNewell(rings[0]).negate();
    triangulateCap(rings[0], capN, positions, uvs, indices);
  }
  if (closedProfile && options.capEnd) {
    const nEnd = centroids[S - 1].clone().sub(centroids[S - 2]);
    const capN =
      nEnd.lengthSq() > 1e-10
        ? nEnd.normalize()
        : computePolygonNormalNewell(rings[S - 1]);
    triangulateCap(rings[S - 1], capN, positions, uvs, indices);
  }

  let geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(indices);

  if (options.creaseAngleDeg !== undefined && options.creaseAngleDeg > 0 && options.creaseAngleDeg < 179) {
    const creased = toCreasedNormals(geo, THREE.MathUtils.degToRad(options.creaseAngleDeg));
    geo.dispose();
    geo = creased;
  } else {
    geo.computeVertexNormals();
  }

  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}

/**
 * Barre (Sweep) un perfil 2D a lo largo de una curva 3D usando marcos Bishop (transporte paralelo sin torsión abrupta).
 */
export function sweepCurve(
  profile2D: [number, number][],
  pathPoints: [number, number, number][],
  options: SweepOptions = {}
): THREE.BufferGeometry {
  if (profile2D.length < 2) {
    throw new Error('sweepCurve requiere un perfil 2D con al menos 2 puntos');
  }
  if (pathPoints.length < 2) {
    throw new Error('sweepCurve requiere una trayectoria con al menos 2 puntos');
  }

  const closedPath = options.closedPath ?? false;
  const closedProfile = options.closedProfile ?? true;

  let spine: THREE.Vector3[];
  const rawPath = pathPoints.map((p) => new THREE.Vector3(p[0], p[1], p[2]));
  const sampleCount = options.catmullRomSamples ?? (rawPath.length >= 3 ? Math.max(16, rawPath.length * 4) : 0);

  if (sampleCount > 0 && rawPath.length >= 3) {
    const curve = new THREE.CatmullRomCurve3(rawPath, closedPath, 'centripetal');
    spine = [];
    const n = Math.max(2, sampleCount);
    for (let i = 0; i < n; i++) {
      const t = closedPath ? i / n : i / (n - 1);
      spine.push(curve.getPoint(t));
    }
    if (closedPath) {
      spine.push(spine[0].clone());
    }
  } else {
    spine = closedPath ? [...rawPath, rawPath[0].clone()] : rawPath;
  }

  const M = spine.length;
  const tangents: THREE.Vector3[] = new Array(M);
  for (let i = 0; i < M; i++) {
    const prev = i > 0 ? spine[i - 1] : closedPath ? spine[M - 2] : spine[0];
    const next = i < M - 1 ? spine[i + 1] : closedPath ? spine[1] : spine[M - 1];
    const t = new THREE.Vector3().subVectors(next, prev);
    if (t.lengthSq() < 1e-12) {
      t.set(0, 1, 0);
    } else {
      t.normalize();
    }
    tangents[i] = t;
  }

  // Marcos Bishop (Rotation Minimizing Frames)
  const normals: THREE.Vector3[] = new Array(M);
  const binormals: THREE.Vector3[] = new Array(M);
  const up = options.upHint
    ? new THREE.Vector3(options.upHint[0], options.upHint[1], options.upHint[2]).normalize()
    : Math.abs(tangents[0].y) < 0.9
      ? new THREE.Vector3(0, 1, 0)
      : new THREE.Vector3(1, 0, 0);

  let n0 = new THREE.Vector3().crossVectors(up, tangents[0]);
  if (n0.lengthSq() < 1e-8) {
    n0 = new THREE.Vector3(1, 0, 0).cross(tangents[0]);
  }
  n0.normalize();
  normals[0] = n0;
  binormals[0] = new THREE.Vector3().crossVectors(tangents[0], n0).normalize();

  const qRot = new THREE.Quaternion();
  for (let i = 1; i < M; i++) {
    qRot.setFromUnitVectors(tangents[i - 1], tangents[i]);
    const ni = normals[i - 1].clone().applyQuaternion(qRot);
    // Re-ortogonalizar contra tangents[i]
    ni.addScaledVector(tangents[i], -ni.dot(tangents[i]));
    if (ni.lengthSq() < 1e-10) {
      ni.copy(normals[i - 1]);
    } else {
      ni.normalize();
    }
    normals[i] = ni;
    binormals[i] = new THREE.Vector3().crossVectors(tangents[i], ni).normalize();
  }

  // Si el camino es cerrado, repartir la torsión residual para que cierre sin salto angular
  if (closedPath && M > 2) {
    const lastN = normals[M - 1];
    const dot = Math.max(-1, Math.min(1, normals[0].dot(lastN)));
    let angleErr = Math.acos(dot);
    const crossTest = new THREE.Vector3().crossVectors(lastN, normals[0]);
    if (crossTest.dot(tangents[0]) < 0) angleErr = -angleErr;
    for (let i = 1; i < M; i++) {
      const corr = angleErr * (i / (M - 1));
      normals[i].applyAxisAngle(tangents[i], corr).normalize();
      binormals[i].crossVectors(tangents[i], normals[i]).normalize();
    }
  }

  const twist0 = options.twistStartRad ?? 0;
  const twist1 = options.twistEndRad ?? 0;
  const s0 = options.scaleStart ?? 1;
  const s1 = options.scaleEnd ?? 1;
  const scaleCurve = options.scaleCurve;

  const sampleScale = (t: number): number => {
    if (scaleCurve && scaleCurve.length > 0) {
      if (scaleCurve.length === 1) return scaleCurve[0];
      const f = t * (scaleCurve.length - 1);
      const i0 = Math.min(scaleCurve.length - 2, Math.max(0, Math.floor(f)));
      const alpha = f - i0;
      return scaleCurve[i0] * (1 - alpha) + scaleCurve[i0 + 1] * alpha;
    }
    return s0 * (1 - t) + s1 * t;
  };

  // Para que la orientación del perfil sea CCW vista desde +T
  const sections: [number, number, number][][] = [];
  for (let i = 0; i < M; i++) {
    const t = M > 1 ? i / (M - 1) : 0;
    const sc = sampleScale(t);
    const tw = twist0 * (1 - t) + twist1 * t;
    const cosTw = Math.cos(tw);
    const sinTw = Math.sin(tw);
    const N = normals[i];
    const B = binormals[i];
    const pos = spine[i];
    const ring: [number, number, number][] = [];
    for (const [px, py] of profile2D) {
      const rx = (px * cosTw - py * sinTw) * sc;
      const ry = (px * sinTw + py * cosTw) * sc;
      ring.push([
        pos.x + N.x * rx + B.x * ry,
        pos.y + N.y * rx + B.y * ry,
        pos.z + N.z * rx + B.z * ry,
      ]);
    }
    sections.push(ring);
  }

  const capEnds = closedPath ? false : options.capEnds ?? true;
  return loftSections(sections, {
    closed: closedProfile,
    capStart: capEnds && closedProfile,
    capEnd: capEnds && closedProfile,
    creaseAngleDeg: options.creaseAngleDeg,
  });
}

/**
 * Revolución (Lathe) de un perfil 2D [(radio, altura)] alrededor del eje Y de Three.js.
 */
export function revolveProfileLathe(
  profile2D: [number, number][],
  options: RevolveLatheOptions = {}
): THREE.BufferGeometry {
  if (profile2D.length < 2) {
    throw new Error('revolveProfileLathe requiere al menos 2 puntos');
  }
  const pts = profile2D.map(([r, y]) => new THREE.Vector2(Math.max(0, r), y));
  let geo: THREE.BufferGeometry = new THREE.LatheGeometry(
    pts,
    Math.max(3, Math.round(options.segments ?? 32)),
    options.phiStart ?? 0,
    options.phiLength ?? Math.PI * 2
  );
  if (options.creaseAngleDeg !== undefined && options.creaseAngleDeg > 0 && options.creaseAngleDeg < 179) {
    const creased = toCreasedNormals(geo, THREE.MathUtils.degToRad(options.creaseAngleDeg));
    geo.dispose();
    geo = creased;
  } else {
    geo.computeVertexNormals();
  }
  geo.computeBoundingBox();
  geo.computeBoundingSphere();
  return geo;
}

function computeVolumeCentroid(geo: THREE.BufferGeometry): THREE.Vector3 | null {
  const pos = geo.getAttribute('position');
  if (!pos || pos.count < 3) return null;
  const idx = geo.getIndex();
  const triCount = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
  let signedVolSum = 0;
  let cx = 0;
  let cy = 0;
  let cz = 0;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const bxc = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3;
    const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(pos, i0);
    b.fromBufferAttribute(pos, i1);
    c.fromBufferAttribute(pos, i2);
    bxc.crossVectors(b, c);
    const v6 = a.dot(bxc);
    signedVolSum += v6;
    cx += v6 * (a.x + b.x + c.x);
    cy += v6 * (a.y + b.y + c.y);
    cz += v6 * (a.z + b.z + c.z);
  }

  if (Math.abs(signedVolSum) < 1e-9) return null;
  const inv = 1 / (4 * signedVolSum);
  return new THREE.Vector3(cx * inv, cy * inv, cz * inv);
}

function computeAreaCentroid(geo: THREE.BufferGeometry): THREE.Vector3 | null {
  const pos = geo.getAttribute('position');
  if (!pos || pos.count < 3) return null;
  const idx = geo.getIndex();
  const triCount = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
  let areaSum = 0;
  let cx = 0;
  let cy = 0;
  let cz = 0;
  const a = new THREE.Vector3();
  const b = new THREE.Vector3();
  const c = new THREE.Vector3();
  const ab = new THREE.Vector3();
  const ac = new THREE.Vector3();
  const cross = new THREE.Vector3();

  for (let t = 0; t < triCount; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3;
    const i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(pos, i0);
    b.fromBufferAttribute(pos, i1);
    c.fromBufferAttribute(pos, i2);
    ab.subVectors(b, a);
    ac.subVectors(c, a);
    cross.crossVectors(ab, ac);
    const area = cross.length() * 0.5;
    areaSum += area;
    cx += area * ((a.x + b.x + c.x) / 3);
    cy += area * ((a.y + b.y + c.y) / 3);
    cz += area * ((a.z + b.z + c.z) / 3);
  }

  if (areaSum < 1e-9) return null;
  return new THREE.Vector3(cx / areaSum, cy / areaSum, cz / areaSum);
}

/**
 * Reubica el origen (pivote) de un Object3D o su geometría equivalente a `bpy.ops.object.origin_set`.
 */
export function applyOriginSet(
  obj: THREE.Object3D,
  mode: OriginSetMode = 'ORIGIN_GEOMETRY',
  cursor?: THREE.Vector3,
  anchor: 'center' | 'bottom' = 'center'
): void {
  obj.updateMatrixWorld(true);
  const invObjMatrix = new THREE.Matrix4().copy(obj.matrixWorld).invert();

  const localBox = new THREE.Box3();
  let hasMeshes = false;
  const v = new THREE.Vector3();

  obj.traverse((child) => {
    const mesh = child as THREE.Mesh;
    if (!mesh.isMesh || !mesh.geometry) return;
    const pos = mesh.geometry.getAttribute('position');
    if (!pos || pos.count === 0) return;
    hasMeshes = true;
    const relMat = new THREE.Matrix4().multiplyMatrices(invObjMatrix, mesh.matrixWorld);
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(relMat);
      localBox.expandByPoint(v);
    }
  });

  if (!hasMeshes && obj.children.length === 0) return;

  let localOriginTarget = new THREE.Vector3();
  if (mode === 'ORIGIN_CURSOR' && cursor) {
    localOriginTarget.copy(cursor).applyMatrix4(invObjMatrix);
  } else {
    localBox.getCenter(localOriginTarget);
    if (anchor === 'bottom') {
      localOriginTarget.y = localBox.min.y;
    } else if (mode === 'ORIGIN_CENTER_OF_MASS') {
      const m = (obj as THREE.Mesh).isMesh ? (obj as THREE.Mesh) : null;
      const areaC = m ? computeAreaCentroid(m.geometry) : null;
      if (areaC) localOriginTarget.copy(areaC);
    } else if (mode === 'ORIGIN_CENTER_OF_VOLUME') {
      const m = (obj as THREE.Mesh).isMesh ? (obj as THREE.Mesh) : null;
      const volC = m ? computeVolumeCentroid(m.geometry) : null;
      if (volC) localOriginTarget.copy(volC);
    }
  }

  if (localOriginTarget.lengthSq() < 1e-12) return;

  // Desplazar geometrías / hijos en -localOriginTarget
  if ((obj as THREE.Mesh).isMesh && (obj as THREE.Mesh).geometry) {
    const geo = (obj as THREE.Mesh).geometry;
    geo.translate(-localOriginTarget.x, -localOriginTarget.y, -localOriginTarget.z);
    geo.computeBoundingBox();
    geo.computeBoundingSphere();
  }
  for (const child of obj.children) {
    child.position.sub(localOriginTarget);
  }

  if (mode !== 'GEOMETRY_ORIGIN') {
    // Mover obj.position para que la apariencia en el espacio padre no salte
    const deltaParent = localOriginTarget
      .clone()
      .multiply(obj.scale)
      .applyQuaternion(obj.quaternion);
    obj.position.add(deltaParent);
  }
  obj.updateMatrixWorld(true);
}

/**
 * Subdivisión Loop real sobre mallas de triángulos (con soporte opcional de bordes abiertos y UVs).
 */
export function loopSubdivideGeometry(
  geo: THREE.BufferGeometry,
  levels = 1
): THREE.BufferGeometry {
  const passes = Math.max(0, Math.min(4, Math.round(levels)));
  if (passes === 0) return geo.clone();

  let current = geo.clone();

  for (let pass = 0; pass < passes; pass++) {
    const posAttr = current.getAttribute('position');
    if (!posAttr || posAttr.count < 3) break;
    const uvAttr = current.getAttribute('uv');
    const idxAttr = current.getIndex();
    const rawCount = posAttr.count;
    const triCount = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(rawCount / 3);
    if (triCount * 4 > 250_000) break;

    // 1. Soldar vértices por posición espacial para obtener topología compartida
    const invTol = 1e5;
    const keyToVert = new Map<string, number>();
    const rawToWelded = new Int32Array(rawCount);
    const verts: [number, number, number][] = [];
    const vertUvs: [number, number][] = [];

    for (let i = 0; i < rawCount; i++) {
      const x = posAttr.getX(i);
      const y = posAttr.getY(i);
      const z = posAttr.getZ(i);
      const key = `${Math.round(x * invTol)},${Math.round(y * invTol)},${Math.round(z * invTol)}`;
      let vi = keyToVert.get(key);
      if (vi === undefined) {
        vi = verts.length;
        verts.push([x, y, z]);
        vertUvs.push(uvAttr ? [uvAttr.getX(i), uvAttr.getY(i)] : [0, 0]);
        keyToVert.set(key, vi);
      }
      rawToWelded[i] = vi;
    }

    const tris: [number, number, number][] = [];
    const edgeMap = new Map<
      string,
      { a: number; b: number; opp: number[]; midIdx: number }
    >();
    const vertNeighbors: Set<number>[] = Array.from({ length: verts.length }, () => new Set<number>());
    const boundaryNeighbors: Set<number>[] = Array.from({ length: verts.length }, () => new Set<number>());

    const edgeKey = (u: number, v: number) => (u < v ? `${u}:${v}` : `${v}:${u}`);

    const registerEdge = (u: number, v: number, opp: number) => {
      const k = edgeKey(u, v);
      let entry = edgeMap.get(k);
      if (!entry) {
        entry = { a: Math.min(u, v), b: Math.max(u, v), opp: [opp], midIdx: -1 };
        edgeMap.set(k, entry);
      } else {
        entry.opp.push(opp);
      }
      vertNeighbors[u].add(v);
      vertNeighbors[v].add(u);
    };

    for (let t = 0; t < triCount; t++) {
      const r0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
      const r1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
      const r2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
      const a = rawToWelded[r0];
      const b = rawToWelded[r1];
      const c = rawToWelded[r2];
      if (a === b || b === c || c === a) continue;
      tris.push([a, b, c]);
      registerEdge(a, b, c);
      registerEdge(b, c, a);
      registerEdge(c, a, b);
    }

    for (const entry of edgeMap.values()) {
      if (entry.opp.length === 1) {
        boundaryNeighbors[entry.a].add(entry.b);
        boundaryNeighbors[entry.b].add(entry.a);
      }
    }

    // 2. Actualizar vértices pares (Even) con pesos de Warren / Loop
    const newPositions: number[] = [];
    const newUvs: number[] = [];
    const V = verts.length;

    for (let i = 0; i < V; i++) {
      const [vx, vy, vz] = verts[i];
      const bNbs = Array.from(boundaryNeighbors[i]);
      if (bNbs.length >= 2) {
        // Vértice de borde: 3/4 * v + 1/8 * (b0 + b1)
        const b0 = verts[bNbs[0]];
        const b1 = verts[bNbs[1]];
        newPositions.push(
          0.75 * vx + 0.125 * (b0[0] + b1[0]),
          0.75 * vy + 0.125 * (b0[1] + b1[1]),
          0.75 * vz + 0.125 * (b0[2] + b1[2])
        );
      } else {
        const nbs = Array.from(vertNeighbors[i]);
        const n = nbs.length;
        if (n < 3) {
          newPositions.push(vx, vy, vz);
        } else {
          const beta = n === 3 ? 3 / 16 : 3 / (8 * n);
          const selfW = 1 - n * beta;
          let sx = 0;
          let sy = 0;
          let sz = 0;
          for (const nb of nbs) {
            sx += verts[nb][0];
            sy += verts[nb][1];
            sz += verts[nb][2];
          }
          newPositions.push(
            selfW * vx + beta * sx,
            selfW * vy + beta * sy,
            selfW * vz + beta * sz
          );
        }
      }
      newUvs.push(vertUvs[i][0], vertUvs[i][1]);
    }

    // 3. Crear vértices impares (Odd) en los puntos medios de aristas
    for (const entry of edgeMap.values()) {
      entry.midIdx = newPositions.length / 3;
      const va = verts[entry.a];
      const vb = verts[entry.b];
      if (entry.opp.length >= 2) {
        const o0 = verts[entry.opp[0]];
        const o1 = verts[entry.opp[1]];
        newPositions.push(
          0.375 * (va[0] + vb[0]) + 0.125 * (o0[0] + o1[0]),
          0.375 * (va[1] + vb[1]) + 0.125 * (o0[1] + o1[1]),
          0.375 * (va[2] + vb[2]) + 0.125 * (o0[2] + o1[2])
        );
      } else {
        newPositions.push(
          0.5 * (va[0] + vb[0]),
          0.5 * (va[1] + vb[1]),
          0.5 * (va[2] + vb[2])
        );
      }
      const uva = vertUvs[entry.a];
      const uvb = vertUvs[entry.b];
      newUvs.push(0.5 * (uva[0] + uvb[0]), 0.5 * (uva[1] + uvb[1]));
    }

    // 4. Dividir cada triángulo en 4
    const newIndices: number[] = [];
    for (const [a, b, c] of tris) {
      const mAB = edgeMap.get(edgeKey(a, b))!.midIdx;
      const mBC = edgeMap.get(edgeKey(b, c))!.midIdx;
      const mCA = edgeMap.get(edgeKey(c, a))!.midIdx;
      newIndices.push(a, mAB, mCA);
      newIndices.push(mAB, b, mBC);
      newIndices.push(mCA, mBC, c);
      newIndices.push(mAB, mBC, mCA);
    }

    const nextGeo = new THREE.BufferGeometry();
    nextGeo.setAttribute('position', new THREE.Float32BufferAttribute(newPositions, 3));
    if (uvAttr) {
      nextGeo.setAttribute('uv', new THREE.Float32BufferAttribute(newUvs, 2));
    }
    nextGeo.setIndex(newIndices);
    nextGeo.computeVertexNormals();
    nextGeo.computeBoundingBox();
    nextGeo.computeBoundingSphere();

    current.dispose();
    current = nextGeo;
  }

  return current;
}
