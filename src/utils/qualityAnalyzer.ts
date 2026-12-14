/**
 * Analizador geométrico y de calidad para escenas 3D en Salón 3D (Fase 3).
 *
 * Detecta:
 *  - NAN_COORDS: coordenadas o normales no finitas
 *  - DEGENERATE_TRIS: > 1% triángulos con área < 1e-10
 *  - MISSING_UVS: mallas sin atributo UV
 *  - INVERTED_NORMALS: volumen con signo negativo + orientación radial invertida en mallas cerradas
 *  - FLOATING_MESH: componentes desconectados por encima del suelo sin ruta de contacto ni esqueleto compartido
 *  - HIGH_DRAW_CALLS (> 60 mallas) / HIGH_TRIANGLES (> 150k tris)
 */
import * as THREE from 'three';

export type QualityIssueCode =
  | 'NAN_COORDS'
  | 'DEGENERATE_TRIS'
  | 'MISSING_UVS'
  | 'INVERTED_NORMALS'
  | 'FLOATING_MESH'
  | 'HIGH_DRAW_CALLS'
  | 'HIGH_TRIANGLES';

export interface QualityIssue {
  code: QualityIssueCode;
  severity: 'error' | 'warning' | 'info';
  meshName?: string;
  message: string;
  detail?: Record<string, number | string>;
}

export interface QualityReport {
  pass: boolean;
  score: number;
  meshCount: number;
  totalTriangles: number;
  totalVertices: number;
  drawCallsEstimate: number;
  issues: QualityIssue[];
  summary: string;
}

interface MeshInfo {
  mesh: THREE.Mesh;
  name: string;
  box: THREE.Box3;
  skeletonUuid: string | null;
}

export function analyzeSceneQuality(root: THREE.Object3D): QualityReport {
  root.updateMatrixWorld(true);
  const issues: QualityIssue[] = [];
  const infos: MeshInfo[] = [];

  let totalVertices = 0;
  let totalTriangles = 0;
  let sceneMinY = Infinity;
  let sceneMaxY = -Infinity;

  const vA = new THREE.Vector3();
  const vB = new THREE.Vector3();
  const vC = new THREE.Vector3();
  const e1 = new THREE.Vector3();
  const e2 = new THREE.Vector3();
  const faceN = new THREE.Vector3();
  const centroid = new THREE.Vector3();
  const normMat = new THREE.Matrix3();
  const avgNorm = new THREE.Vector3();

  root.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (!mesh.isMesh || !mesh.visible || mesh.userData?.isOutlineMesh) return;
    const geo = mesh.geometry;
    const pos = geo?.attributes?.position as THREE.BufferAttribute | undefined;
    if (!pos || pos.count === 0) return;

    const name = mesh.name || 'Mesh';
    const idx = geo.index;
    const triCount = idx ? Math.floor(idx.count / 3) : Math.floor(pos.count / 3);
    totalVertices += pos.count;
    totalTriangles += triCount;

    // 1) Coordenadas NaN/Inf y bounding box mundo
    let nanCount = 0;
    const box = new THREE.Box3();
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const y = pos.getY(i);
      const z = pos.getZ(i);
      if (!Number.isFinite(x) || !Number.isFinite(y) || !Number.isFinite(z)) {
        nanCount++;
      } else {
        vA.set(x, y, z).applyMatrix4(mesh.matrixWorld);
        box.expandByPoint(vA);
      }
    }

    const normAttr = geo.attributes.normal as THREE.BufferAttribute | undefined;
    if (normAttr) {
      for (let i = 0; i < normAttr.count; i++) {
        if (
          !Number.isFinite(normAttr.getX(i)) ||
          !Number.isFinite(normAttr.getY(i)) ||
          !Number.isFinite(normAttr.getZ(i))
        ) {
          nanCount++;
        }
      }
    }

    if (nanCount > 0) {
      issues.push({
        code: 'NAN_COORDS',
        severity: 'error',
        meshName: name,
        message: `Malla "${name}" contiene ${nanCount} coordenadas o normales NaN/Inf.`,
        detail: { nanCount },
      });
    }

    if (!box.isEmpty()) {
      if (box.min.y < sceneMinY) sceneMinY = box.min.y;
      if (box.max.y > sceneMaxY) sceneMaxY = box.max.y;
    }

    // 2) UVs faltantes
    if (!geo.attributes.uv) {
      issues.push({
        code: 'MISSING_UVS',
        severity: 'warning',
        meshName: name,
        message: `Malla "${name}" no tiene coordenadas UV (requiere UV unwrap para texturas/horneado).`,
      });
    }

    // 3) Triángulos degenerados y comprobación de normales invertidas (sobre mallas cerradas)
    let degenerateCount = 0;
    let signedVol = 0;
    let radialDotSum = 0;
    let validFaces = 0;
    const meshCenter = new THREE.Vector3();
    if (!box.isEmpty()) box.getCenter(meshCenter);
    normMat.getNormalMatrix(mesh.matrixWorld);

    for (let t = 0; t < triCount; t++) {
      const ia = idx ? idx.getX(t * 3) : t * 3;
      const ib = idx ? idx.getX(t * 3 + 1) : t * 3 + 1;
      const ic = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
      vA.fromBufferAttribute(pos, ia).applyMatrix4(mesh.matrixWorld);
      vB.fromBufferAttribute(pos, ib).applyMatrix4(mesh.matrixWorld);
      vC.fromBufferAttribute(pos, ic).applyMatrix4(mesh.matrixWorld);

      e1.subVectors(vB, vA);
      e2.subVectors(vC, vA);
      faceN.crossVectors(e1, e2);
      const area = faceN.length() * 0.5;
      if (!Number.isFinite(area) || area < 1e-10) {
        degenerateCount++;
        continue;
      }

      // Volumen con signo respecto al centro de la malla
      const ax = vA.x - meshCenter.x;
      const ay = vA.y - meshCenter.y;
      const az = vA.z - meshCenter.z;
      const bx = vB.x - meshCenter.x;
      const by = vB.y - meshCenter.y;
      const bz = vB.z - meshCenter.z;
      const cx = vC.x - meshCenter.x;
      const cy = vC.y - meshCenter.y;
      const cz = vC.z - meshCenter.z;
      signedVol +=
        (ax * (by * cz - bz * cy) - ay * (bx * cz - bz * cx) + az * (bx * cy - by * cx)) / 6;

      if (normAttr) {
        avgNorm
          .set(
            (normAttr.getX(ia) + normAttr.getX(ib) + normAttr.getX(ic)) / 3,
            (normAttr.getY(ia) + normAttr.getY(ib) + normAttr.getY(ic)) / 3,
            (normAttr.getZ(ia) + normAttr.getZ(ib) + normAttr.getZ(ic)) / 3
          )
          .applyMatrix3(normMat)
          .normalize();
      } else {
        avgNorm.copy(faceN).normalize();
      }

      centroid
        .set((ax + bx + cx) / 3, (ay + by + cy) / 3, (az + bz + cz) / 3)
        .normalize();
      radialDotSum += centroid.dot(avgNorm);
      validFaces++;
    }

    if (triCount > 0 && degenerateCount / triCount > 0.01) {
      issues.push({
        code: 'DEGENERATE_TRIS',
        severity: 'warning',
        meshName: name,
        message: `Malla "${name}" tiene ${degenerateCount}/${triCount} triángulos degenerados.`,
        detail: { degenerateCount, triCount },
      });
    }

    const avgRadialDot = validFaces > 0 ? radialDotSum / validFaces : 0;
    const matRaw = Array.isArray(mesh.material) ? mesh.material[0] : mesh.material;
    const isDoubleSided = matRaw?.side === THREE.DoubleSide;
    if (!isDoubleSided && validFaces >= 12 && signedVol < -1e-5 && avgRadialDot < -0.25) {
      issues.push({
        code: 'INVERTED_NORMALS',
        severity: 'error',
        meshName: name,
        message: `Malla "${name}" parece tener normales invertidas hacia el interior (vol=${signedVol.toFixed(5)}).`,
        detail: { signedVol: Number(signedVol.toFixed(6)), avgRadialDot: Number(avgRadialDot.toFixed(3)) },
      });
    }

    const skel = (mesh as THREE.SkinnedMesh).skeleton;
    infos.push({
      mesh,
      name,
      box,
      skeletonUuid: skel ? skel.uuid : null,
    });
  });

  // 4) Detección de partes flotantes por grafo de contacto AABB + esqueletos compartidos
  if (infos.length > 1 && Number.isFinite(sceneMinY) && Number.isFinite(sceneMaxY)) {
    const H = Math.max(0.1, sceneMaxY - sceneMinY);
    const pad = Math.max(0.025, H * 0.015);
    const floorTol = Math.max(0.03, H * 0.02);
    const floatMinGap = Math.max(0.06, H * 0.04);

    const adj: number[][] = infos.map(() => []);
    const expanded = infos.map((inf) => inf.box.clone().expandByScalar(pad));
    for (let i = 0; i < infos.length; i++) {
      for (let j = i + 1; j < infos.length; j++) {
        const sameSkeleton =
          infos[i].skeletonUuid !== null && infos[i].skeletonUuid === infos[j].skeletonUuid;
        if (sameSkeleton || expanded[i].intersectsBox(expanded[j])) {
          adj[i].push(j);
          adj[j].push(i);
        }
      }
    }

    const grounded = new Uint8Array(infos.length);
    const queue: number[] = [];
    for (let i = 0; i < infos.length; i++) {
      if (!infos[i].box.isEmpty() && infos[i].box.min.y <= sceneMinY + floorTol) {
        grounded[i] = 1;
        queue.push(i);
      }
    }

    while (queue.length > 0) {
      const cur = queue.shift()!;
      for (const nxt of adj[cur]) {
        if (!grounded[nxt]) {
          grounded[nxt] = 1;
          queue.push(nxt);
        }
      }
    }

    for (let i = 0; i < infos.length; i++) {
      if (!grounded[i] && !infos[i].box.isEmpty() && infos[i].box.min.y > sceneMinY + floatMinGap) {
        const gap = infos[i].box.min.y - sceneMinY;
        issues.push({
          code: 'FLOATING_MESH',
          severity: 'error',
          meshName: infos[i].name,
          message: `Malla "${infos[i].name}" flota sin contacto a +${gap.toFixed(3)} m sobre la base.`,
          detail: { gapMeters: Number(gap.toFixed(3)) },
        });
      }
    }
  }

  // 5) Presupuesto de draw-calls y polígonos
  const drawCallsEstimate = infos.length;
  if (drawCallsEstimate > 60) {
    issues.push({
      code: 'HIGH_DRAW_CALLS',
      severity: 'warning',
      message: `Escena con ${drawCallsEstimate} mallas/draw-calls estimados (> 60 recomendados para web).`,
      detail: { drawCallsEstimate },
    });
  }
  if (totalTriangles > 150000) {
    issues.push({
      code: 'HIGH_TRIANGLES',
      severity: 'warning',
      message: `Escena con ${totalTriangles.toLocaleString()} triángulos (> 150,000 recomendados).`,
      detail: { totalTriangles },
    });
  }

  const errors = issues.filter((i) => i.severity === 'error').length;
  const warnings = issues.filter((i) => i.severity === 'warning').length;
  const infosCount = issues.filter((i) => i.severity === 'info').length;
  const score = Math.max(0, Math.min(100, 100 - errors * 22 - warnings * 8 - infosCount * 2));
  const pass = score >= 70 && errors === 0;

  return {
    pass,
    score,
    meshCount: infos.length,
    totalTriangles,
    totalVertices,
    drawCallsEstimate,
    issues,
    summary: `Calidad ${score}/100 (${pass ? 'PASS' : 'FAIL'}) | ${infos.length} mallas, ${totalTriangles} tris | errores=${errors}, avisos=${warnings}`,
  };
}
