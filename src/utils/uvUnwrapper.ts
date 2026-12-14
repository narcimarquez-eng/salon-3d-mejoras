import * as THREE from 'three';
import createXAtlas from 'xatlas-wasm';
import type { ChartOptions, PackOptions, XAtlasModule } from 'xatlas-wasm';

export interface UnwrapUvOptions {
  chartOptions?: ChartOptions;
  packOptions?: PackOptions;
  normalize?: boolean;
  creaseWeldNormals?: boolean;
}

export interface UnwrapResultStats {
  meshCount: number;
  chartCount: number;
  skippedCount: number;
  width: number;
  height: number;
}

let xatlasPromise: Promise<XAtlasModule> | null = null;

export async function getXAtlas(): Promise<XAtlasModule> {
  if (!xatlasPromise) {
    xatlasPromise = createXAtlas();
  }
  return xatlasPromise;
}

function buildCompactIndexedSource(
  geo: THREE.BufferGeometry,
  weldSamePosNormal: boolean
): {
  positions: Float32Array;
  normals: Float32Array | undefined;
  indices: Uint32Array;
  sourceVertForInput: Uint32Array;
} {
  const posAttr = geo.getAttribute('position');
  const normAttr = geo.getAttribute('normal');
  const idxAttr = geo.getIndex();
  const rawCount = posAttr.count;
  const triCount = idxAttr ? Math.floor(idxAttr.count / 3) : Math.floor(rawCount / 3);

  // Si ya está indexado y no requiere soldado extra, usarlo directo
  if (idxAttr && !weldSamePosNormal) {
    const positions = new Float32Array(rawCount * 3);
    for (let i = 0; i < rawCount; i++) {
      positions[i * 3] = posAttr.getX(i);
      positions[i * 3 + 1] = posAttr.getY(i);
      positions[i * 3 + 2] = posAttr.getZ(i);
    }
    let normals: Float32Array | undefined;
    if (normAttr) {
      normals = new Float32Array(rawCount * 3);
      for (let i = 0; i < rawCount; i++) {
        normals[i * 3] = normAttr.getX(i);
        normals[i * 3 + 1] = normAttr.getY(i);
        normals[i * 3 + 2] = normAttr.getZ(i);
      }
    }
    const indices = new Uint32Array(triCount * 3);
    for (let i = 0; i < triCount * 3; i++) {
      indices[i] = idxAttr.getX(i);
    }
    const sourceVertForInput = new Uint32Array(rawCount);
    for (let i = 0; i < rawCount; i++) sourceVertForInput[i] = i;
    return { positions, normals, indices, sourceVertForInput };
  }

  // Soldar vértices que comparten posición y normal (conserva aristas vivas/creased, une zonas suaves)
  const keyToCompact = new Map<string, number>();
  const rawToCompact = new Uint32Array(rawCount);
  const compactToOrig: number[] = [];
  const compactPos: number[] = [];
  const compactNorm: number[] = [];

  for (let i = 0; i < rawCount; i++) {
    const x = posAttr.getX(i);
    const y = posAttr.getY(i);
    const z = posAttr.getZ(i);
    const qx = Math.round(x * 1e5);
    const qy = Math.round(y * 1e5);
    const qz = Math.round(z * 1e5);
    let key = `${qx},${qy},${qz}`;
    if (normAttr) {
      const nx = Math.round(normAttr.getX(i) * 500);
      const ny = Math.round(normAttr.getY(i) * 500);
      const nz = Math.round(normAttr.getZ(i) * 500);
      key += `|${nx},${ny},${nz}`;
    }
    let ci = keyToCompact.get(key);
    if (ci === undefined) {
      ci = compactToOrig.length;
      keyToCompact.set(key, ci);
      compactToOrig.push(i);
      compactPos.push(x, y, z);
      if (normAttr) {
        compactNorm.push(normAttr.getX(i), normAttr.getY(i), normAttr.getZ(i));
      }
    }
    rawToCompact[i] = ci;
  }

  const triIndices: number[] = [];
  for (let t = 0; t < triCount; t++) {
    const r0 = idxAttr ? idxAttr.getX(t * 3) : t * 3;
    const r1 = idxAttr ? idxAttr.getX(t * 3 + 1) : t * 3 + 1;
    const r2 = idxAttr ? idxAttr.getX(t * 3 + 2) : t * 3 + 2;
    const a = rawToCompact[r0];
    const b = rawToCompact[r1];
    const c = rawToCompact[r2];
    if (a === b || b === c || c === a) continue;
    triIndices.push(a, b, c);
  }

  return {
    positions: new Float32Array(compactPos),
    normals: normAttr ? new Float32Array(compactNorm) : undefined,
    indices: new Uint32Array(triIndices),
    sourceVertForInput: new Uint32Array(compactToOrig),
  };
}

function remapBufferAttribute(
  attr: THREE.BufferAttribute,
  xrefs: Uint32Array
): THREE.BufferAttribute {
  const itemSize = attr.itemSize;
  const srcArr = attr.array as ArrayLike<number>;
  const Ctor = attr.array.constructor as new (len: number) => THREE.TypedArray;
  const outArr = new Ctor(xrefs.length * itemSize);
  for (let i = 0; i < xrefs.length; i++) {
    const srcIdx = xrefs[i] * itemSize;
    const dstIdx = i * itemSize;
    for (let k = 0; k < itemSize; k++) {
      (outArr as unknown as number[])[dstIdx + k] = srcArr[srcIdx + k];
    }
  }
  return new THREE.BufferAttribute(outArr, itemSize, attr.normalized);
}

/**
 * Desempaqueta automáticamente UVs sin solapamiento usando xatlas WASM y remapea todos los atributos de vértice.
 */
export async function unwrapGeometryUVs(
  geo: THREE.BufferGeometry,
  options: UnwrapUvOptions = {}
): Promise<{ geometry: THREE.BufferGeometry; chartCount: number; width: number; height: number }> {
  const posAttr = geo.getAttribute('position');
  if (!posAttr || posAttr.count < 3) {
    return { geometry: geo.clone(), chartCount: 0, width: 0, height: 0 };
  }

  const isNonIndexed = !geo.getIndex();
  const { positions, normals, indices, sourceVertForInput } = buildCompactIndexedSource(
    geo,
    isNonIndexed || (options.creaseWeldNormals ?? false)
  );

  if (indices.length < 3) {
    return { geometry: geo.clone(), chartCount: 0, width: 0, height: 0 };
  }

  const xatlas = await getXAtlas();
  const atlas = xatlas.createAtlas();
  try {
    const err = atlas.addMesh({ positions, normals, indices });
    if (err !== xatlas.AddMeshError.Success) {
      throw new Error(`xatlas addMesh error: ${xatlas.addMeshErrorString(err)}`);
    }

    atlas.generate(
      {
        maxIterations: options.chartOptions?.maxIterations ?? 1,
        ...options.chartOptions,
      },
      {
        padding: options.packOptions?.padding ?? 2,
        bilinear: options.packOptions?.bilinear ?? true,
        ...options.packOptions,
      }
    );

    const outMesh = atlas.getMesh(0);
    const outCount = outMesh.vertexCount;
    if (outCount === 0 || outMesh.indices.length === 0) {
      return { geometry: geo.clone(), chartCount: 0, width: 0, height: 0 };
    }

    const normalize = options.normalize ?? true;
    const w = atlas.width > 0 ? atlas.width : 1;
    const h = atlas.height > 0 ? atlas.height : 1;

    const uvs = new Float32Array(outCount * 2);
    const remappedOrigVerts = new Uint32Array(outCount);

    for (let i = 0; i < outCount; i++) {
      const v = outMesh.vertices[i];
      remappedOrigVerts[i] = sourceVertForInput[v.xref] ?? 0;
      uvs[i * 2] = normalize ? v.uv[0] / w : v.uv[0];
      uvs[i * 2 + 1] = normalize ? v.uv[1] / h : v.uv[1];
    }

    const outGeo = new THREE.BufferGeometry();
    for (const [name, attr] of Object.entries(geo.attributes)) {
      if (name === 'uv' || name === 'uv2' || !(attr instanceof THREE.BufferAttribute)) continue;
      outGeo.setAttribute(name, remapBufferAttribute(attr, remappedOrigVerts));
    }
    outGeo.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    outGeo.setIndex(new THREE.BufferAttribute(new Uint32Array(outMesh.indices), 1));

    if (!outGeo.getAttribute('normal')) {
      outGeo.computeVertexNormals();
    }
    outGeo.computeBoundingBox();
    outGeo.computeBoundingSphere();

    return {
      geometry: outGeo,
      chartCount: outMesh.chartCount,
      width: atlas.width,
      height: atlas.height,
    };
  } finally {
    atlas.destroy();
  }
}

/**
 * Desempaqueta UVs para todas las mallas de un Object3D en la escena sin perder atributos ni skins.
 */
export async function unwrapObjectUVs(
  obj: THREE.Object3D,
  options: UnwrapUvOptions & { maxVerticesPerMesh?: number } = {}
): Promise<UnwrapResultStats> {
  const maxVerts = options.maxVerticesPerMesh ?? 60_000;
  let meshCount = 0;
  let chartCount = 0;
  let skippedCount = 0;
  let lastW = 0;
  let lastH = 0;

  const meshes: THREE.Mesh[] = [];
  obj.traverse((child) => {
    const m = child as THREE.Mesh;
    if (m.isMesh && m.geometry) meshes.push(m);
  });

  for (const m of meshes) {
    const pos = m.geometry.getAttribute('position');
    if (!pos || pos.count < 3 || pos.count > maxVerts) {
      skippedCount++;
      continue;
    }
    const res = await unwrapGeometryUVs(m.geometry, options);
    if (res.chartCount > 0) {
      m.geometry.dispose();
      m.geometry = res.geometry;
      meshCount++;
      chartCount += res.chartCount;
      lastW = res.width;
      lastH = res.height;
    } else {
      res.geometry.dispose();
      skippedCount++;
    }
  }

  return { meshCount, chartCount, skippedCount, width: lastW, height: lastH };
}
