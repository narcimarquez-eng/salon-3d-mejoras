import * as THREE from 'three';
import Module from 'manifold-3d';
import type { Box, Manifold, ManifoldToplevel, Vec3 } from 'manifold-3d';
import manifoldWasmUrl from 'manifold-3d/manifold.wasm?url';
import { toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export type BooleanOp = 'UNION' | 'DIFFERENCE' | 'INTERSECT';

export interface BoundingBox3 {
  min: [number, number, number];
  max: [number, number, number];
}

export type SdfNode =
  | { type: 'sphere'; center?: [number, number, number]; radius: number }
  | { type: 'box'; center?: [number, number, number]; size: [number, number, number]; roundRadius?: number }
  | { type: 'capsule'; a: [number, number, number]; b: [number, number, number]; radius: number }
  | {
      type: 'torus';
      center?: [number, number, number];
      majorRadius: number;
      minorRadius: number;
      axis?: 'x' | 'y' | 'z';
    }
  | {
      type: 'cylinder';
      center?: [number, number, number];
      radius: number;
      height: number;
      axis?: 'x' | 'y' | 'z';
      roundRadius?: number;
    }
  | { type: 'ellipsoid'; center?: [number, number, number]; radii: [number, number, number] }
  | { type: 'cone'; a: [number, number, number]; b: [number, number, number]; r1: number; r2: number }
  | { type: 'plane'; normal: [number, number, number]; offset?: number }
  | { type: 'union'; children: SdfNode[] }
  | { type: 'subtract'; a: SdfNode; b: SdfNode | SdfNode[] }
  | { type: 'intersect'; children: SdfNode[] }
  | { type: 'smooth_union' | 'smoothUnion'; children: SdfNode[]; k?: number }
  | { type: 'smooth_subtract' | 'smoothSubtract'; a: SdfNode; b: SdfNode; k?: number }
  | { type: 'smooth_intersect' | 'smoothIntersect'; children: SdfNode[]; k?: number }
  | { type: 'round'; child: SdfNode; radius: number }
  | { type: 'shell' | 'onion'; child: SdfNode; thickness: number }
  | { type: 'translate'; child: SdfNode; offset: [number, number, number] }
  | { type: 'scale'; child: SdfNode; factor: number | [number, number, number] }
  | { type: 'rotate'; child: SdfNode; eulerDeg: [number, number, number] }
  | { type: 'twist'; child: SdfNode; rate: number; axis?: 'x' | 'y' | 'z' }
  | { type: 'bend'; child: SdfNode; rate: number }
  | { type: 'displace'; child: SdfNode; amplitude?: number; frequency?: number }
  | { type: 'mirror'; child: SdfNode; axis: 'x' | 'y' | 'z' };

let manifoldPromise: Promise<ManifoldToplevel> | null = null;

export async function getManifoldModule(): Promise<ManifoldToplevel> {
  if (!manifoldPromise) {
    manifoldPromise = (async () => {
      const wasm =
        typeof window !== 'undefined'
          ? await Module({ locateFile: () => manifoldWasmUrl })
          : await Module();
      wasm.setup();
      return wasm;
    })();
  }
  return manifoldPromise;
}

function safeDelete(m: Manifold | null | undefined): void {
  if (!m) return;
  try {
    m.delete();
  } catch {
    /* already deleted */
  }
}

function quantizePosKey(x: number, y: number, z: number, invTol: number): string {
  const qx = Math.round(x * invTol);
  const qy = Math.round(y * invTol);
  const qz = Math.round(z * invTol);
  return `${qx},${qy},${qz}`;
}

/**
 * Convierte una BufferGeometry de Three.js a un sólido Manifold 3D,
 * soldando vértices duplicados (costuras UV/normales) y limpiando triángulos degenerados.
 */
export function threeToManifold(
  wasm: ManifoldToplevel,
  geometry: THREE.BufferGeometry,
  options: { matrix?: THREE.Matrix4; mergeTolerance?: number } = {}
): Manifold {
  const posAttr = geometry.getAttribute('position');
  if (!posAttr || posAttr.count < 3) {
    throw new Error('Geometría vacía o sin atributo position válido para Manifold');
  }

  const tol = options.mergeTolerance ?? 1e-5;
  const invTol = tol > 0 ? 1 / tol : 1e5;
  const mat = options.matrix;
  const flipWinding = mat ? mat.determinant() < 0 : false;
  const vTmp = new THREE.Vector3();

  const index = geometry.getIndex();
  const srcCount = posAttr.count;
  const weldedPositions: number[] = [];
  const vertMap = new Uint32Array(srcCount);
  const keyToWelded = new Map<string, number>();

  for (let i = 0; i < srcCount; i++) {
    vTmp.fromBufferAttribute(posAttr, i);
    if (mat) vTmp.applyMatrix4(mat);
    const key = quantizePosKey(vTmp.x, vTmp.y, vTmp.z, invTol);
    let wIdx = keyToWelded.get(key);
    if (wIdx === undefined) {
      wIdx = weldedPositions.length / 3;
      weldedPositions.push(vTmp.x, vTmp.y, vTmp.z);
      keyToWelded.set(key, wIdx);
    }
    vertMap[i] = wIdx;
  }

  const triCount = index ? Math.floor(index.count / 3) : Math.floor(srcCount / 3);
  const triList: number[] = [];

  for (let t = 0; t < triCount; t++) {
    const i0 = index ? index.getX(t * 3) : t * 3;
    const i1 = index ? index.getX(t * 3 + 1) : t * 3 + 1;
    const i2 = index ? index.getX(t * 3 + 2) : t * 3 + 2;
    const w0 = vertMap[i0];
    const w1 = vertMap[i1];
    const w2 = vertMap[i2];
    if (w0 === w1 || w1 === w2 || w2 === w0) continue;
    if (flipWinding) {
      triList.push(w0, w2, w1);
    } else {
      triList.push(w0, w1, w2);
    }
  }

  const mesh = new wasm.Mesh({
    numProp: 3,
    vertProperties: new Float32Array(weldedPositions),
    triVerts: new Uint32Array(triList),
  });
  return new wasm.Manifold(mesh);
}

/**
 * Convierte un Manifold WASM a Three.js BufferGeometry con normales suaves o auto-smooth (creased).
 */
export function manifoldToThree(
  manifold: Manifold,
  options: { smoothNormals?: boolean; creaseAngleDeg?: number } = {}
): THREE.BufferGeometry {
  const mesh = manifold.getMesh();
  const numVert = mesh.numVert;
  const numProp = mesh.numProp;
  const positions = new Float32Array(numVert * 3);

  if (numProp === 3) {
    positions.set(mesh.vertProperties);
  } else {
    for (let i = 0; i < numVert; i++) {
      const base = i * numProp;
      positions[i * 3] = mesh.vertProperties[base];
      positions[i * 3 + 1] = mesh.vertProperties[base + 1];
      positions[i * 3 + 2] = mesh.vertProperties[base + 2];
    }
  }

  let geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geo.setIndex(new THREE.BufferAttribute(new Uint32Array(mesh.triVerts), 1));

  if (options.smoothNormals === false) {
    const flat = geo.toNonIndexed();
    geo.dispose();
    flat.computeVertexNormals();
    geo = flat;
  } else if (options.creaseAngleDeg !== undefined && options.creaseAngleDeg > 0 && options.creaseAngleDeg < 179) {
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
 * Ejecuta operaciones booleanas exactas (CSG watertight) sobre geometrías Three.js usando Manifold WASM.
 */
export async function booleanGeometries(
  op: BooleanOp,
  baseGeo: THREE.BufferGeometry,
  toolGeos: THREE.BufferGeometry[],
  options: {
    baseMatrix?: THREE.Matrix4;
    toolMatrices?: THREE.Matrix4[];
    smoothNormals?: boolean;
    creaseAngleDeg?: number;
  } = {}
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const handles: Manifold[] = [];
  try {
    let current = threeToManifold(wasm, baseGeo, { matrix: options.baseMatrix });
    handles.push(current);

    for (let i = 0; i < toolGeos.length; i++) {
      const toolMat = options.toolMatrices?.[i];
      const toolM = threeToManifold(wasm, toolGeos[i], { matrix: toolMat });
      handles.push(toolM);

      let next: Manifold;
      if (op === 'UNION') {
        next = current.add(toolM);
      } else if (op === 'DIFFERENCE') {
        next = current.subtract(toolM);
      } else {
        next = current.intersect(toolM);
      }
      handles.push(next);
      current = next;
    }

    return manifoldToThree(current, {
      smoothNormals: options.smoothNormals,
      creaseAngleDeg: options.creaseAngleDeg ?? 35,
    });
  } finally {
    for (const h of handles) {
      safeDelete(h);
    }
  }
}

/**
 * Calcula la envolvente convexa (Convex Hull) 3D exacta de una o más geometrías.
 */
export async function hullGeometries(
  geos: THREE.BufferGeometry[],
  matrices?: THREE.Matrix4[],
  options: { smoothNormals?: boolean; creaseAngleDeg?: number } = {}
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const points: Vec3[] = [];
  const v = new THREE.Vector3();

  for (let gi = 0; gi < geos.length; gi++) {
    const g = geos[gi];
    const pos = g.getAttribute('position');
    if (!pos) continue;
    const mat = matrices?.[gi];
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i);
      if (mat) v.applyMatrix4(mat);
      points.push([v.x, v.y, v.z]);
    }
  }

  if (points.length < 4) {
    throw new Error('hullGeometries requiere al menos 4 puntos no coplanares');
  }

  const hullM = wasm.Manifold.hull(points);
  try {
    return manifoldToThree(hullM, {
      smoothNormals: options.smoothNormals,
      creaseAngleDeg: options.creaseAngleDeg ?? 35,
    });
  } finally {
    safeDelete(hullM);
  }
}

/**
 * Revolución sólida manifold alrededor del eje Y (Three.js) o eje Z (Blender).
 */
export async function revolveManifold(
  profile2D: [number, number][],
  segments = 32,
  degrees = 360,
  options: { axis?: 'y' | 'z'; smoothNormals?: boolean; creaseAngleDeg?: number } = {}
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const sanitized: [number, number][] = profile2D.map(([r, h]) => [Math.max(0, r), h]);
  const revolved = wasm.Manifold.revolve(sanitized, Math.max(3, Math.round(segments)), degrees);
  try {
    const geo = manifoldToThree(revolved, {
      smoothNormals: options.smoothNormals,
      creaseAngleDeg: options.creaseAngleDeg ?? 40,
    });
    if ((options.axis ?? 'y') === 'y') {
      // Manifold.revolve coloca el eje de revolución en +Z; rotamos -90° en X para que sea +Y
      geo.rotateX(-Math.PI / 2);
      geo.computeBoundingBox();
      geo.computeBoundingSphere();
    }
    return geo;
  } finally {
    safeDelete(revolved);
  }
}

/**
 * Extrusión sólida manifold de polígonos 2D (con twist y escala superior opcionales).
 */
export async function extrudeManifold(
  profile2D: [number, number][],
  height: number,
  options: {
    divisions?: number;
    twistDegrees?: number;
    scaleTop?: number | [number, number];
    center?: boolean;
    axis?: 'y' | 'z';
    smoothNormals?: boolean;
    creaseAngleDeg?: number;
  } = {}
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const extruded = wasm.Manifold.extrude(
    [profile2D],
    height,
    options.divisions ?? 0,
    options.twistDegrees ?? 0,
    options.scaleTop ?? [1, 1],
    options.center ?? false
  );
  try {
    const geo = manifoldToThree(extruded, {
      smoothNormals: options.smoothNormals,
      creaseAngleDeg: options.creaseAngleDeg ?? 35,
    });
    if ((options.axis ?? 'y') === 'y') {
      geo.rotateX(-Math.PI / 2);
      geo.computeBoundingBox();
      geo.computeBoundingSphere();
    }
    return geo;
  } finally {
    safeDelete(extruded);
  }
}

/**
 * Subdivisión y suavizado manteniendo topología watertight mediante tangentes de Manifold.
 */
export async function smoothManifoldGeometry(
  geo: THREE.BufferGeometry,
  subdivisions = 2,
  minSharpAngle = 45
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const base = threeToManifold(wasm, geo);
  let calc: Manifold | null = null;
  let smoothed: Manifold | null = null;
  let refined: Manifold | null = null;
  try {
    calc = base.calculateNormals(minSharpAngle);
    smoothed = calc.smoothByNormals();
    const n = Math.max(1, Math.min(5, Math.round(subdivisions)));
    refined = smoothed.refine(n);
    return manifoldToThree(refined, { smoothNormals: true });
  } finally {
    safeDelete(refined);
    safeDelete(smoothed);
    safeDelete(calc);
    safeDelete(base);
  }
}

function smin(a: number, b: number, k: number): number {
  if (k <= 1e-6) return Math.min(a, b);
  const h = Math.max(k - Math.abs(a - b), 0) / k;
  return Math.min(a, b) - h * h * k * 0.25;
}

function smax(a: number, b: number, k: number): number {
  return -smin(-a, -b, k);
}

/**
 * Evaluador matemático de Signed Distance Functions (convención estándar: negativo dentro, positivo fuera).
 */
export function evalSdf(node: SdfNode, x: number, y: number, z: number): number {
  switch (node.type) {
    case 'sphere': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      return Math.hypot(x - cx, y - cy, z - cz) - node.radius;
    }
    case 'box': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const r = node.roundRadius ?? 0;
      const hx = Math.max(1e-5, node.size[0] * 0.5 - r);
      const hy = Math.max(1e-5, node.size[1] * 0.5 - r);
      const hz = Math.max(1e-5, node.size[2] * 0.5 - r);
      const qx = Math.abs(x - cx) - hx;
      const qy = Math.abs(y - cy) - hy;
      const qz = Math.abs(z - cz) - hz;
      const out = Math.hypot(Math.max(qx, 0), Math.max(qy, 0), Math.max(qz, 0));
      const inn = Math.min(Math.max(qx, qy, qz), 0);
      return out + inn - r;
    }
    case 'capsule': {
      const [ax, ay, az] = node.a;
      const [bx, by, bz] = node.b;
      const pax = x - ax, pay = y - ay, paz = z - az;
      const bax = bx - ax, bay = by - ay, baz = bz - az;
      const denom = bax * bax + bay * bay + baz * baz;
      const h = denom > 1e-12 ? Math.max(0, Math.min(1, (pax * bax + pay * bay + paz * baz) / denom)) : 0;
      return Math.hypot(pax - bax * h, pay - bay * h, paz - baz * h) - node.radius;
    }
    case 'torus': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const px = x - cx, py = y - cy, pz = z - cz;
      const axis = node.axis ?? 'y';
      let qx: number;
      let qy: number;
      if (axis === 'z') {
        qx = Math.hypot(px, py) - node.majorRadius;
        qy = pz;
      } else if (axis === 'x') {
        qx = Math.hypot(py, pz) - node.majorRadius;
        qy = px;
      } else {
        qx = Math.hypot(px, pz) - node.majorRadius;
        qy = py;
      }
      return Math.hypot(qx, qy) - node.minorRadius;
    }
    case 'cylinder': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const r = node.roundRadius ?? 0;
      const rad = Math.max(1e-5, node.radius - r);
      const halfH = Math.max(1e-5, node.height * 0.5 - r);
      const px = x - cx, py = y - cy, pz = z - cz;
      const axis = node.axis ?? 'y';
      let radial: number;
      let axial: number;
      if (axis === 'z') {
        radial = Math.hypot(px, py);
        axial = Math.abs(pz);
      } else if (axis === 'x') {
        radial = Math.hypot(py, pz);
        axial = Math.abs(px);
      } else {
        radial = Math.hypot(px, pz);
        axial = Math.abs(py);
      }
      const dx = radial - rad;
      const dy = axial - halfH;
      return Math.min(Math.max(dx, dy), 0) + Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) - r;
    }
    case 'ellipsoid': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const rx = Math.max(1e-5, node.radii[0]);
      const ry = Math.max(1e-5, node.radii[1]);
      const rz = Math.max(1e-5, node.radii[2]);
      const px = x - cx, py = y - cy, pz = z - cz;
      const k0 = Math.hypot(px / rx, py / ry, pz / rz);
      if (k0 < 1e-8) return -Math.min(rx, ry, rz);
      const k1 = Math.hypot(px / (rx * rx), py / (ry * ry), pz / (rz * rz));
      return (k0 * (k0 - 1)) / Math.max(k1, 1e-8);
    }
    case 'cone': {
      const [ax, ay, az] = node.a;
      const [bx, by, bz] = node.b;
      const bax = bx - ax, bay = by - ay, baz = bz - az;
      const l2 = bax * bax + bay * bay + baz * baz;
      if (l2 < 1e-12) return Math.hypot(x - ax, y - ay, z - az) - Math.max(node.r1, node.r2);
      const len = Math.sqrt(l2);
      const pax = x - ax, pay = y - ay, paz = z - az;
      const t = Math.max(0, Math.min(1, (pax * bax + pay * bay + paz * baz) / l2));
      const rAtT = node.r1 + (node.r2 - node.r1) * t;
      const projDist = Math.hypot(pax - bax * t, pay - bay * t, paz - baz * t);
      const axialOut = Math.max(-((pax * bax + pay * bay + paz * baz) / len), ((pax * bax + pay * bay + paz * baz) / len) - len);
      const dRad = projDist - rAtT;
      if (axialOut <= 0 && dRad <= 0) return Math.max(axialOut, dRad);
      return Math.hypot(Math.max(dRad, 0), Math.max(axialOut, 0));
    }
    case 'plane': {
      const [nx, ny, nz] = node.normal;
      const invLen = 1 / Math.max(1e-8, Math.hypot(nx, ny, nz));
      return (x * nx + y * ny + z * nz) * invLen - (node.offset ?? 0);
    }
    case 'union': {
      let d = Infinity;
      for (const c of node.children) d = Math.min(d, evalSdf(c, x, y, z));
      return d;
    }
    case 'subtract': {
      let d = evalSdf(node.a, x, y, z);
      const bs = Array.isArray(node.b) ? node.b : [node.b];
      for (const b of bs) d = Math.max(d, -evalSdf(b, x, y, z));
      return d;
    }
    case 'intersect': {
      let d = -Infinity;
      for (const c of node.children) d = Math.max(d, evalSdf(c, x, y, z));
      return d;
    }
    case 'smooth_union':
    case 'smoothUnion': {
      const k = node.k ?? 0.15;
      if (node.children.length === 0) return Infinity;
      let d = evalSdf(node.children[0], x, y, z);
      for (let i = 1; i < node.children.length; i++) {
        d = smin(d, evalSdf(node.children[i], x, y, z), k);
      }
      return d;
    }
    case 'smooth_subtract':
    case 'smoothSubtract': {
      const k = node.k ?? 0.15;
      const d1 = evalSdf(node.a, x, y, z);
      const d2 = evalSdf(node.b, x, y, z);
      return smax(d1, -d2, k);
    }
    case 'smooth_intersect':
    case 'smoothIntersect': {
      const k = node.k ?? 0.15;
      if (node.children.length === 0) return Infinity;
      let d = evalSdf(node.children[0], x, y, z);
      for (let i = 1; i < node.children.length; i++) {
        d = smax(d, evalSdf(node.children[i], x, y, z), k);
      }
      return d;
    }
    case 'round':
      return evalSdf(node.child, x, y, z) - node.radius;
    case 'shell':
    case 'onion':
      return Math.abs(evalSdf(node.child, x, y, z)) - node.thickness * 0.5;
    case 'translate': {
      const [ox, oy, oz] = node.offset;
      return evalSdf(node.child, x - ox, y - oy, z - oz);
    }
    case 'scale': {
      const f = node.factor;
      if (typeof f === 'number') {
        const s = Math.max(1e-5, f);
        return evalSdf(node.child, x / s, y / s, z / s) * s;
      }
      const sx = Math.max(1e-5, f[0]);
      const sy = Math.max(1e-5, f[1]);
      const sz = Math.max(1e-5, f[2]);
      return evalSdf(node.child, x / sx, y / sy, z / sz) * Math.min(sx, sy, sz);
    }
    case 'rotate': {
      const rx = THREE.MathUtils.degToRad(-node.eulerDeg[0]);
      const ry = THREE.MathUtils.degToRad(-node.eulerDeg[1]);
      const rz = THREE.MathUtils.degToRad(-node.eulerDeg[2]);
      const e = new THREE.Euler(rx, ry, rz, 'ZYX');
      const v = new THREE.Vector3(x, y, z).applyEuler(e);
      return evalSdf(node.child, v.x, v.y, v.z);
    }
    case 'twist': {
      const axis = node.axis ?? 'y';
      const coord = axis === 'x' ? x : axis === 'z' ? z : y;
      const a = node.rate * coord;
      const c = Math.cos(a);
      const s = Math.sin(a);
      if (axis === 'x') {
        return evalSdf(node.child, x, c * y - s * z, s * y + c * z);
      }
      if (axis === 'z') {
        return evalSdf(node.child, c * x - s * y, s * x + c * y, z);
      }
      return evalSdf(node.child, c * x - s * z, y, s * x + c * z);
    }
    case 'bend': {
      const k = node.rate;
      const c = Math.cos(k * x);
      const s = Math.sin(k * x);
      return evalSdf(node.child, c * x - s * y, s * x + c * y, z);
    }
    case 'displace': {
      const amp = node.amplitude ?? 0.05;
      const freq = node.frequency ?? 8;
      const d = evalSdf(node.child, x, y, z);
      const disp = Math.sin(freq * x) * Math.sin(freq * y) * Math.sin(freq * z) * amp;
      return d + disp;
    }
    case 'mirror': {
      const mx = node.axis === 'x' ? Math.abs(x) : x;
      const my = node.axis === 'y' ? Math.abs(y) : y;
      const mz = node.axis === 'z' ? Math.abs(z) : z;
      return evalSdf(node.child, mx, my, mz);
    }
  }
}

export function estimateSdfBounds(node: SdfNode): BoundingBox3 {
  const merge = (a: BoundingBox3, b: BoundingBox3): BoundingBox3 => ({
    min: [Math.min(a.min[0], b.min[0]), Math.min(a.min[1], b.min[1]), Math.min(a.min[2], b.min[2])],
    max: [Math.max(a.max[0], b.max[0]), Math.max(a.max[1], b.max[1]), Math.max(a.max[2], b.max[2])],
  });
  const pad = (b: BoundingBox3, p: number): BoundingBox3 => ({
    min: [b.min[0] - p, b.min[1] - p, b.min[2] - p],
    max: [b.max[0] + p, b.max[1] + p, b.max[2] + p],
  });

  switch (node.type) {
    case 'sphere': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const r = node.radius;
      return { min: [cx - r, cy - r, cz - r], max: [cx + r, cy + r, cz + r] };
    }
    case 'box': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      return {
        min: [cx - node.size[0] * 0.5, cy - node.size[1] * 0.5, cz - node.size[2] * 0.5],
        max: [cx + node.size[0] * 0.5, cy + node.size[1] * 0.5, cz + node.size[2] * 0.5],
      };
    }
    case 'capsule': {
      const r = node.radius;
      return {
        min: [Math.min(node.a[0], node.b[0]) - r, Math.min(node.a[1], node.b[1]) - r, Math.min(node.a[2], node.b[2]) - r],
        max: [Math.max(node.a[0], node.b[0]) + r, Math.max(node.a[1], node.b[1]) + r, Math.max(node.a[2], node.b[2]) + r],
      };
    }
    case 'torus': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const r = node.majorRadius + node.minorRadius;
      return { min: [cx - r, cy - r, cz - r], max: [cx + r, cy + r, cz + r] };
    }
    case 'cylinder': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      const m = Math.max(node.radius, node.height * 0.5);
      return { min: [cx - m, cy - m, cz - m], max: [cx + m, cy + m, cz + m] };
    }
    case 'ellipsoid': {
      const [cx, cy, cz] = node.center ?? [0, 0, 0];
      return {
        min: [cx - node.radii[0], cy - node.radii[1], cz - node.radii[2]],
        max: [cx + node.radii[0], cy + node.radii[1], cz + node.radii[2]],
      };
    }
    case 'cone': {
      const r = Math.max(node.r1, node.r2);
      return {
        min: [Math.min(node.a[0], node.b[0]) - r, Math.min(node.a[1], node.b[1]) - r, Math.min(node.a[2], node.b[2]) - r],
        max: [Math.max(node.a[0], node.b[0]) + r, Math.max(node.a[1], node.b[1]) + r, Math.max(node.a[2], node.b[2]) + r],
      };
    }
    case 'plane':
      return { min: [-2, -2, -2], max: [2, 2, 2] };
    case 'union':
    case 'intersect':
      return node.children.reduce((acc, c, i) => (i === 0 ? estimateSdfBounds(c) : merge(acc, estimateSdfBounds(c))), {
        min: [0, 0, 0],
        max: [0, 0, 0],
      } as BoundingBox3);
    case 'smooth_union':
    case 'smoothUnion':
    case 'smooth_intersect':
    case 'smoothIntersect': {
      const b = node.children.reduce((acc, c, i) => (i === 0 ? estimateSdfBounds(c) : merge(acc, estimateSdfBounds(c))), {
        min: [0, 0, 0],
        max: [0, 0, 0],
      } as BoundingBox3);
      return pad(b, node.k ?? 0.2);
    }
    case 'subtract':
    case 'smooth_subtract':
    case 'smoothSubtract':
      return estimateSdfBounds(node.a);
    case 'round':
      return pad(estimateSdfBounds(node.child), Math.max(0, node.radius));
    case 'shell':
    case 'onion':
      return pad(estimateSdfBounds(node.child), node.thickness * 0.5);
    case 'translate': {
      const b = estimateSdfBounds(node.child);
      return {
        min: [b.min[0] + node.offset[0], b.min[1] + node.offset[1], b.min[2] + node.offset[2]],
        max: [b.max[0] + node.offset[0], b.max[1] + node.offset[1], b.max[2] + node.offset[2]],
      };
    }
    case 'scale': {
      const b = estimateSdfBounds(node.child);
      const [sx, sy, sz] = typeof node.factor === 'number' ? [node.factor, node.factor, node.factor] : node.factor;
      return {
        min: [b.min[0] * sx, b.min[1] * sy, b.min[2] * sz],
        max: [b.max[0] * sx, b.max[1] * sy, b.max[2] * sz],
      };
    }
    case 'rotate':
    case 'twist':
    case 'bend': {
      const b = estimateSdfBounds(node.child);
      const r = Math.max(
        Math.hypot(b.min[0], b.min[1], b.min[2]),
        Math.hypot(b.max[0], b.max[1], b.max[2])
      );
      return { min: [-r, -r, -r], max: [r, r, r] };
    }
    case 'displace':
      return pad(estimateSdfBounds(node.child), Math.abs(node.amplitude ?? 0.05));
    case 'mirror': {
      const b = estimateSdfBounds(node.child);
      const mx = Math.max(Math.abs(b.min[0]), Math.abs(b.max[0]));
      const my = Math.max(Math.abs(b.min[1]), Math.abs(b.max[1]));
      const mz = Math.max(Math.abs(b.min[2]), Math.abs(b.max[2]));
      return {
        min: [node.axis === 'x' ? -mx : b.min[0], node.axis === 'y' ? -my : b.min[1], node.axis === 'z' ? -mz : b.min[2]],
        max: [node.axis === 'x' ? mx : b.max[0], node.axis === 'y' ? my : b.max[1], node.axis === 'z' ? mz : b.max[2]],
      };
    }
  }
}

/**
 * Extrae una malla Manifold watertight de una función SDF arbitraria usando Marching Tetrahedra nativo (WASM).
 */
export async function sdfFunctionToGeometry(
  fn: (x: number, y: number, z: number) => number,
  bounds: BoundingBox3,
  edgeLength?: number,
  options: {
    level?: number;
    tolerance?: number;
    smoothNormals?: boolean;
    creaseAngleDeg?: number;
    positiveInside?: boolean;
  } = {}
): Promise<THREE.BufferGeometry> {
  const wasm = await getManifoldModule();
  const dx = Math.max(1e-4, bounds.max[0] - bounds.min[0]);
  const dy = Math.max(1e-4, bounds.max[1] - bounds.min[1]);
  const dz = Math.max(1e-4, bounds.max[2] - bounds.min[2]);
  const maxSpan = Math.max(dx, dy, dz);
  const el = edgeLength && edgeLength > 0 ? edgeLength : maxSpan / 44;
  const pad = el * 2;
  const box: Box = {
    min: [bounds.min[0] - pad, bounds.min[1] - pad, bounds.min[2] - pad],
    max: [bounds.max[0] + pad, bounds.max[1] + pad, bounds.max[2] + pad],
  };
  const sign = options.positiveInside ? 1 : -1;
  const m = wasm.Manifold.levelSet(
    (p: Vec3) => sign * fn(p[0], p[1], p[2]),
    box,
    el,
    options.level ?? 0,
    options.tolerance ?? -1
  );
  try {
    return manifoldToThree(m, {
      smoothNormals: options.smoothNormals,
      creaseAngleDeg: options.creaseAngleDeg,
    });
  } finally {
    safeDelete(m);
  }
}

/**
 * Construye una malla sólida suave a partir de un árbol JSON/DSL de primitivos SDF y smooth booleans.
 */
export async function buildSdfGeometry(
  root: SdfNode,
  bounds?: BoundingBox3,
  edgeLength?: number,
  options: {
    level?: number;
    tolerance?: number;
    smoothNormals?: boolean;
    creaseAngleDeg?: number;
  } = {}
): Promise<THREE.BufferGeometry> {
  const est = bounds ?? estimateSdfBounds(root);
  const maxSpan = Math.max(
    est.max[0] - est.min[0],
    est.max[1] - est.min[1],
    est.max[2] - est.min[2],
    1e-3
  );
  const el = edgeLength && edgeLength > 0 ? edgeLength : maxSpan / 44;
  return sdfFunctionToGeometry((x, y, z) => evalSdf(root, x, y, z), est, el, {
    ...options,
    positiveInside: false,
  });
}

/**
 * Extrae una malla Manifold suave desde una rejilla 3D escalar (por ejemplo calculada con NumPy en Pyodide).
 */
export async function scalarFieldToGeometry(
  field: Float32Array,
  dims: [number, number, number],
  bounds: BoundingBox3,
  options: {
    isoLevel?: number;
    positiveInside?: boolean;
    smoothNormals?: boolean;
    creaseAngleDeg?: number;
    edgeLength?: number;
    order?: 'xyz_c' | 'zyx_f';
  } = {}
): Promise<THREE.BufferGeometry> {
  const [nx, ny, nz] = dims;
  if (nx < 2 || ny < 2 || nz < 2 || field.length < nx * ny * nz) {
    throw new Error(`Dimensiones o tamaño de campo escalar inválidos: ${dims.join('x')} (len=${field.length})`);
  }

  const iso = options.isoLevel ?? 0;
  const order = options.order ?? 'xyz_c';
  const [minX, minY, minZ] = bounds.min;
  const [maxX, maxY, maxZ] = bounds.max;
  const spanX = Math.max(1e-6, maxX - minX);
  const spanY = Math.max(1e-6, maxY - minY);
  const spanZ = Math.max(1e-6, maxZ - minZ);

  const sampleAt = (ix: number, iy: number, iz: number): number => {
    const cx = ix < 0 ? 0 : ix >= nx ? nx - 1 : ix;
    const cy = iy < 0 ? 0 : iy >= ny ? ny - 1 : iy;
    const cz = iz < 0 ? 0 : iz >= nz ? nz - 1 : iz;
    const idx = order === 'xyz_c' ? (cx * ny + cy) * nz + cz : (cz * ny + cy) * nx + cx;
    return field[idx];
  };

  const outsideVal = options.positiveInside ? -1 : 1;

  const evalField = (x: number, y: number, z: number): number => {
    const u = ((x - minX) / spanX) * (nx - 1);
    const v = ((y - minY) / spanY) * (ny - 1);
    const w = ((z - minZ) / spanZ) * (nz - 1);
    if (u < 0 || u > nx - 1 || v < 0 || v > ny - 1 || w < 0 || w > nz - 1) {
      return outsideVal;
    }
    const ix0 = Math.min(nx - 2, Math.max(0, Math.floor(u)));
    const iy0 = Math.min(ny - 2, Math.max(0, Math.floor(v)));
    const iz0 = Math.min(nz - 2, Math.max(0, Math.floor(w)));
    const tx = u - ix0;
    const ty = v - iy0;
    const tz = w - iz0;

    const c000 = sampleAt(ix0, iy0, iz0);
    const c100 = sampleAt(ix0 + 1, iy0, iz0);
    const c010 = sampleAt(ix0, iy0 + 1, iz0);
    const c110 = sampleAt(ix0 + 1, iy0 + 1, iz0);
    const c001 = sampleAt(ix0, iy0, iz0 + 1);
    const c101 = sampleAt(ix0 + 1, iy0, iz0 + 1);
    const c011 = sampleAt(ix0, iy0 + 1, iz0 + 1);
    const c111 = sampleAt(ix0 + 1, iy0 + 1, iz0 + 1);

    const c00 = c000 + (c100 - c000) * tx;
    const c10 = c010 + (c110 - c010) * tx;
    const c01 = c001 + (c101 - c001) * tx;
    const c11 = c011 + (c111 - c011) * tx;

    const c0 = c00 + (c10 - c00) * ty;
    const c1 = c01 + (c11 - c01) * ty;
    return c0 + (c1 - c0) * tz - iso;
  };

  const defaultEdge = Math.max(spanX / (nx - 1), spanY / (ny - 1), spanZ / (nz - 1));
  return sdfFunctionToGeometry(evalField, bounds, options.edgeLength ?? defaultEdge, {
    smoothNormals: options.smoothNormals,
    creaseAngleDeg: options.creaseAngleDeg,
    positiveInside: options.positiveInside ?? false,
  });
}
