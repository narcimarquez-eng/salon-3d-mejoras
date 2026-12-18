// node vestir_humano.cjs humano.glb salida.glb peto.glb hombrera.glb [guantelete.glb] [muslera.glb] [espinillera.glb]
// COTA_DE=cota.glb (el personaje de Armaduras con la cota del estudio): todo el cuerpo menos la cabeza
// coge su material de anillas (COTA_REP, repeticiones sobre las UV de MakeHuman). PETO_CAJA="ancho,alto,
// fondo,y_abajo,z" ajusta el peto a la caja del tronco (ancho y fondo, veces; y_abajo desde la cadera).
// Musleras rígidas en LeftUpLeg/RightUpLeg: MUSLERA y HUECO como en cota/vestir_armaduras.cjs, pero por defecto
// Espinilleras rígidas en LeftLeg/RightLeg (la parte de abajo de la muslera larga, que tapa la rodilla y
// sigue a la espinilla): ESPINILLA="holgura,largo,arriba,adelante,fuera,holgura_z" como MUSLERA, desde la
// rodilla; SIN_ESPINILLERAS=1.
// MUSLERA por defecto para la muslera larga de rodilla/ (muslera_larga_leon.glb: de la cadera a la rodilla,
// con el león justo encima de la rodilla) y ESPINILLA para espinillera_leon.glb (tapa la rodilla).
// Viste a un humano MakeHuman de salon-3d (rig "salon" de 19 huesos, hecho con hacer_humano.cjs y
// con las animaciones de Armaduras pasadas con pasar_animaciones.py) con el peto y las hombreras:
// - Peto: malla con piel. Cada vértice copia los pesos del vértice del cuerpo más cercano, pero solo
//   de los huesos del tronco (Hips, Spine, Chest, Neck, hombros): se dobla con la cintura y el pecho
//   y no se estira con los brazos.
// - Hombreras: rígidas, colgadas de LeftArm y RightArm (la derecha en espejo), con la cara del
//   león hacia fuera e inclinadas con el brazo.
// Variables: PETO="ancho,alto,fondo,y_abajo,z" (escalas sobre el GLB del peto, altura del borde de abajo y
// desplazamiento adelante, m), HOMBRERA="escala,fuera,arriba,adelante", INCL (0-1), SIN_PETO=1,
// SIN_HOMBRERAS=1, GUANTE="x,y,z,largo,extra" (muñeca del guantelete en su GLB y largo de la muñeca a la
// punta de los dedos, m; extra multiplica el tamaño), GIRO_G (retoque del dorso), SIN_GUANTES=1.
// - Guanteletes: con piel (antebrazo y mano); se orientan midiendo la mano del humano: los dedos
//   desde la muñeca al centro de la mano y el dorso perpendicular a la palma, hacia fuera.
// Necesita vite en marcha.
const { chromium } = require('playwright'); const fs = require('fs');
const [, , humano, salida, peto = '', hombrera = '', guante = '', muslera = '', espinillera = ''] = process.argv;
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage();
  p.on('console', m => { if (!/GL Driver|vite|React|THREE\./.test(m.text())) console.log(m.text()); });
  await p.goto('http://127.0.0.1:5173/');
  const leer = f => f ? fs.readFileSync(f).toString('base64') : '';
  const env = {PETO: (process.env.PETO || '1.2,1.067,1.12,1.09,0.03').split(',').map(Number),
    HOM: (process.env.HOMBRERA || '0.85,0.06,0.03,0').split(',').map(Number),
    INCL: Number(process.env.INCL || '0.45'), SIN_PETO: !!process.env.SIN_PETO, SIN_HOM: !!process.env.SIN_HOMBRERAS,
    GUANTE: (process.env.GUANTE || '-0.01275,0.111,0,0.111,1.1').split(',').map(Number), GIRO_G: (process.env.GIRO_G || '0,0,0').split(',').map(Number), SIN_GUANTES: !!process.env.SIN_GUANTES,
    PETO_CAJA: process.env.PETO_CAJA ? process.env.PETO_CAJA.split(',').map(Number) : null, REP: Number(process.env.COTA_REP || '30'),
    MUS: (process.env.MUSLERA || '1.5,0.83,-0.04,0,0.03,1.5').split(',').map(Number), HUECO: (process.env.HUECO || '0.144,0.114').split(',').map(Number),
    SIN_M: !!process.env.SIN_MUSLERAS, ESP: (process.env.ESPINILLA || '2.0,0.5,0.03,0,0.02,1.9').split(',').map(Number), SIN_E: !!process.env.SIN_ESPINILLERAS};
  const out = await p.evaluate(async ([hB, pB, oB, gB, env, cB, mB, eB]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    const {GLTFExporter} = await import('/node_modules/three/examples/jsm/exporters/GLTFExporter.js');
    const bin = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer;
    const L = new GLTFLoader();
    const g = await L.parseAsync(bin(hB), ''); const esc = g.scene; esc.updateMatrixWorld(true);
    const info = {};
    let cuerpo = null; esc.traverse(o => { if (o.isSkinnedMesh && o.name === 'Body') cuerpo = o; });
    const sk = cuerpo.skeleton;
    const huesoW = n => esc.getObjectByName(n).getWorldPosition(new THREE.Vector3());
    // Malla con piel: cada vértice (ya en el mundo, en reposo) copia los pesos del vértice del
    // cuerpo más cercano, quedándose solo con los huesos permitidos.
    const conPiel = (geo, mat, nombres, nombre) => {
      const permit = new Set(nombres.map(n => sk.bones.findIndex(bn => bn.name === n)));
      const bp = cuerpo.geometry.attributes.position, bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      const mw = cuerpo.matrixWorld; const vv = new THREE.Vector3();
      const C = 0.03, grid = new Map(); const key = (a, b2, c) => a + ',' + b2 + ',' + c;
      for (let i = 0; i < bp.count; i++) {
        let w = 0; for (let k = 0; k < 4; k++) if (permit.has(bi.getComponent(i, k))) w += bw.getComponent(i, k);
        if (w < 0.5) continue;                     // vértices de otras partes del cuerpo fuera
        vv.fromBufferAttribute(bp, i).applyMatrix4(mw);
        const k = key(Math.floor(vv.x / C), Math.floor(vv.y / C), Math.floor(vv.z / C));
        if (!grid.has(k)) grid.set(k, []); grid.get(k).push([vv.x, vv.y, vv.z, i]);
      }
      const pp = geo.attributes.position, n = pp.count;
      const sI = new Uint16Array(n * 4), sW = new Float32Array(n * 4);
      for (let i = 0; i < n; i++) {
        const x = pp.getX(i), y = pp.getY(i), z = pp.getZ(i);
        let best = null, bd = 1e9;
        const gx = Math.floor(x / C), gy = Math.floor(y / C), gz = Math.floor(z / C);
        for (let r = 1; r <= 12 && !best; r++) {
          for (let a = -r; a <= r; a++) for (let b2 = -r; b2 <= r; b2++) for (let c = -r; c <= r; c++) {
            const l = grid.get(key(gx + a, gy + b2, gz + c)); if (!l) continue;
            for (const q of l) { const d = (q[0] - x) ** 2 + (q[1] - y) ** 2 + (q[2] - z) ** 2; if (d < bd) { bd = d; best = q; } }
          }
        }
        const j = best[3]; let tot = 0; const ws = [];
        for (let k = 0; k < 4; k++) { const bix = bi.getComponent(j, k), w = bw.getComponent(j, k); if (permit.has(bix) && w > 0) { ws.push([bix, w]); tot += w; } }
        ws.forEach(([bix, w], k) => { sI[i * 4 + k] = bix; sW[i * 4 + k] = w / tot; });
      }
      geo.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(sI, 4));
      geo.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sW, 4));
      const sm = new THREE.SkinnedMesh(geo, mat); sm.name = nombre;
      cuerpo.parent.add(sm); sm.position.copy(cuerpo.position); sm.quaternion.copy(cuerpo.quaternion); sm.scale.copy(cuerpo.scale);
      sm.updateMatrixWorld(true);
      // la geometría está en el mundo: se deshace la matriz del padre para que quede igual
      geo.applyMatrix4(new THREE.Matrix4().copy(sm.matrixWorld).invert());
      sm.bind(sk, cuerpo.bindMatrix);
      return sm;
    };
    const espejoX = g2 => { const c = g2.clone(); c.scale(-1, 1, 1); const ix = c.index.array;
      for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; }
      c.index.needsUpdate = true; return c; };
    // ---- peto con piel ----
    if (pB && !env.SIN_PETO) {
      const pg = await L.parseAsync(bin(pB), ''); let pm = null; pg.scene.traverse(o => { if (o.isMesh && !pm) pm = o; });
      pg.scene.updateMatrixWorld(true);
      const geo = pm.geometry.clone(); geo.applyMatrix4(pm.matrixWorld);
      if (env.PETO_CAJA) {
        // como en cota/vestir_armaduras.cjs: ancho y fondo, veces los del tronco (vértices del cuerpo
        // de Spine y Chest); alto en m; borde de abajo respecto a la cadera (UpLeg); adelante en m
        const tr = new Set(['Spine', 'Chest'].map(n => sk.bones.findIndex(bn => bn.name === n)));
        const bp = cuerpo.geometry.attributes.position, bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
        const tc = new THREE.Box3(); const vv = new THREE.Vector3();
        for (let i = 0; i < bp.count; i++) { let w = 0; for (let k = 0; k < 4; k++) if (tr.has(bi.getComponent(i, k))) w += bw.getComponent(i, k);
          if (w >= 0.6) tc.expandByPoint(vv.fromBufferAttribute(bp, i).applyMatrix4(cuerpo.matrixWorld)); }
        geo.computeBoundingBox(); const pb = geo.boundingBox; const [kx, alto, kz, yb, dz] = env.PETO_CAJA;
        const cad = (huesoW('LeftUpLeg').y + huesoW('RightUpLeg').y) / 2;
        geo.translate(-(pb.min.x + pb.max.x) / 2, -pb.min.y, -(pb.min.z + pb.max.z) / 2);
        geo.scale(kx * (tc.max.x - tc.min.x) / (pb.max.x - pb.min.x), alto / (pb.max.y - pb.min.y), kz * (tc.max.z - tc.min.z) / (pb.max.z - pb.min.z));
        geo.translate((tc.min.x + tc.max.x) / 2, cad + yb, (tc.min.z + tc.max.z) / 2 + dz);
        info.tronco = [tc.min.toArray(), tc.max.toArray()].map(a => a.map(v => +v.toFixed(3)));
      } else {
        const [sx, sy, sz, yb, dz] = env.PETO;
        geo.scale(sx, sy, sz); geo.translate(0, yb, dz);
      }
      const sm = conPiel(geo, pm.material, ['Hips', 'Spine', 'Chest', 'Neck', 'LeftShoulder', 'RightShoulder'], 'Peto_leon');
      geo.computeBoundingBox(); info.peto = [geo.boundingBox.min.toArray(), geo.boundingBox.max.toArray()].map(a => a.map(v => +v.toFixed(3)));
    }
    // ---- hombreras rígidas en los brazos ----
    if (oB && !env.SIN_HOM) {
      const hg = await L.parseAsync(bin(oB), ''); let malla = null; hg.scene.traverse(o => { if (o.isMesh && !malla) malla = o; });
      hg.scene.updateMatrixWorld(true);
      const geo = malla.geometry.clone(); geo.applyMatrix4(malla.matrixWorld);
      geo.computeBoundingBox(); const bb = geo.boundingBox;
      geo.translate(-(bb.min.x + bb.max.x) / 2, -(bb.min.y + 0.62 * (bb.max.y - bb.min.y)), -(bb.min.z + bb.max.z) / 2);
      const espejo = g2 => { const c = g2.clone(); c.scale(1, 1, -1); const ix = c.index.array;
        for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; }
        c.index.needsUpdate = true; return c; };
      const [s, fuera, arriba, adel] = env.HOM;
      for (const [lado, g2, sg] of [['Left', geo, 1], ['Right', espejo(geo), -1]]) {
        const h = esc.getObjectByName(lado + 'Arm'), pos = huesoW(lado + 'Arm'), codo = huesoW(lado + 'ForeArm');
        const incl = Math.atan2(Math.abs(codo.x - pos.x), pos.y - codo.y) * env.INCL;
        const m = new THREE.Mesh(g2, malla.material); m.name = lado + 'Arm_Hombrera_leon';
        m.quaternion.copy(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), sg * incl)
          .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2)));
        m.scale.setScalar(s); m.position.set(pos.x + sg * fuera, pos.y + arriba, pos.z + adel);
        esc.add(m); m.updateMatrixWorld(true); h.attach(m);
        info['incl_' + lado] = +(incl * 180 / Math.PI).toFixed(1); info['hombro_' + lado] = pos.toArray().map(v => +v.toFixed(3));
      }
    }
    // ---- guanteletes con piel (antebrazo y mano) ----
    if (gB && !env.SIN_GUANTES) {
      const gg = await L.parseAsync(bin(gB), ''); let gm = null; gg.scene.traverse(o => { if (o.isMesh && !gm) gm = o; });
      gg.scene.updateMatrixWorld(true);
      const base = gm.geometry.clone(); base.applyMatrix4(gm.matrixWorld);
      const [ax, ay, az, largo, extra] = env.GUANTE;     // muñeca en el GLB (m) y largo muñeca-punta
      base.translate(-ax, -ay, -az);
      const bp = cuerpo.geometry.attributes.position, bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      for (const [lado, sg] of [['Left', 1], ['Right', -1]]) {
        const ih = sk.bones.findIndex(bn => bn.name === lado + 'Hand');
        const pts = []; const vv = new THREE.Vector3();
        for (let i = 0; i < bp.count; i++) { let w = 0; for (let k = 0; k < 4; k++) if (bi.getComponent(i, k) === ih) w += bw.getComponent(i, k);
          if (w > 0.5) pts.push(vv.fromBufferAttribute(bp, i).applyMatrix4(cuerpo.matrixWorld).clone()); }
        // muñeca en la pose de unión de la piel (la de los vértices), no en la pose actual
        const mu = new THREE.Vector3().setFromMatrixPosition(new THREE.Matrix4().copy(sk.boneInverses[ih]).invert()).applyMatrix4(new THREE.Matrix4().copy(cuerpo.matrixWorld).multiply(new THREE.Matrix4().copy(cuerpo.bindMatrix).invert()));
        info['muñeca_' + lado] = [mu.toArray().map(x => +x.toFixed(3)), huesoW(lado + 'Hand').toArray().map(x => +x.toFixed(3))]; const c = new THREE.Vector3(); pts.forEach(q => c.add(q)); c.divideScalar(pts.length);
        const f = c.clone().sub(mu).normalize();
        let lh = 0; pts.forEach(q => { lh = Math.max(lh, q.clone().sub(mu).dot(f)); });
        // normal de la mano: el eje de menos variación (perpendicular a f), hacia fuera del cuerpo
        const cov = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
        pts.forEach(q => { const d = q.clone().sub(c); d.sub(f.clone().multiplyScalar(d.dot(f))); const a2 = d.toArray();
          for (let r = 0; r < 3; r++) for (let k = 0; k < 3; k++) cov[r][k] += a2[r] * a2[k]; });
        // el eje de más variación (sin f) es el ancho de la palma; la normal es f x ese eje
        let v = new THREE.Vector3(1, 0.3, 0.2);
        for (let it = 0; it < 60; it++) { const a2 = v.toArray(); v = new THREE.Vector3(...[0, 1, 2].map(r => cov[r][0] * a2[0] + cov[r][1] * a2[1] + cov[r][2] * a2[2])).normalize(); }
        let nrm = new THREE.Vector3().crossVectors(f, v).normalize();
        if (nrm.x * sg < 0) nrm.negate();
        nrm.add(new THREE.Vector3(...env.GIRO_G).multiply(new THREE.Vector3(sg, 1, 1))).sub(f.clone().multiplyScalar(0)).normalize();
        nrm.sub(f.clone().multiplyScalar(nrm.dot(f))).normalize();
        const t = sg < 0 ? new THREE.Vector3().crossVectors(nrm, f) : new THREE.Vector3().crossVectors(f, nrm);
        // derecha: +x -> pulgar, -y -> dedos, +z -> dorso. Izquierda: la pieza en espejo, -x -> pulgar
        const ex = sg < 0 ? t.clone() : t.clone().negate();
        const M = new THREE.Matrix4().makeBasis(ex, f.clone().negate(), nrm);
        const s = lh / largo * extra;
        const geo = (sg < 0 ? base.clone() : espejoX(base));
        geo.applyMatrix4(new THREE.Matrix4().makeScale(s, s, s)); geo.applyMatrix4(M); geo.translate(mu.x, mu.y, mu.z);
        conPiel(geo, gm.material, [lado + 'ForeArm', lado + 'Hand'], lado + 'Hand_Guantelete_leon');
        info['mano_' + lado] = {largo: +lh.toFixed(3), escala: +s.toFixed(2), dedos: f.toArray().map(x => +x.toFixed(2)), dorso: nrm.toArray().map(x => +x.toFixed(2)), pulgar: t.toArray().map(x => +x.toFixed(2))};
      }
    }
    // la mano desnuda queda dentro del guantelete y sus dedos asomaban: se quitan sus triángulos
    if (gB && !env.SIN_GUANTES) {
      const manos = new Set(['LeftHand', 'RightHand'].map(n => sk.bones.findIndex(bn => bn.name === n)));
      const bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      const wm = i => { let w = 0; for (let k = 0; k < 4; k++) if (manos.has(bi.getComponent(i, k))) w += bw.getComponent(i, k); return w; };
      const ix = cuerpo.geometry.index.array, quedan = [];
      for (let i = 0; i < ix.length; i += 3) if (Math.max(wm(ix[i]), wm(ix[i + 1]), wm(ix[i + 2])) < 0.5) quedan.push(ix[i], ix[i + 1], ix[i + 2]);
      info.triangulos_mano_quitados = (ix.length - quedan.length) / 3;
      cuerpo.geometry.setIndex(quedan);
    }
    // ---- piezas en tubo rígidas: musleras en UpLeg (de la cadera a la rodilla) y espinilleras en Leg (de la
    // rodilla al tobillo), ajustadas por fuera al miembro medido a "frac" de su largo ----
    const tubo = async (B, [holgura, largo, arriba, adel, fuera, holgZ = holgura], hA, hB, frac, nombre, clave) => {
      const mg = await L.parseAsync(bin(B), ''); let mm = null; mg.scene.traverse(o => { if (o.isMesh && !mm) mm = o; });
      mg.scene.updateMatrixWorld(true); const base = mm.geometry.clone(); base.applyMatrix4(mm.matrixWorld);
      base.computeBoundingBox(); const mb = base.boundingBox;
      const bp = cuerpo.geometry.attributes.position, bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      for (const [lado, sg] of [['Left', 1], ['Right', -1]]) {
        const cad = huesoW(lado + hA), rod = huesoW(lado + hB);
        const eje = cad.clone().sub(rod); const lm = eje.length(); eje.normalize();
        const ih = sk.bones.findIndex(bn => bn.name === lado + hA); const yc = cad.y - lm * frac;
        const xs = [], zs = []; const v = new THREE.Vector3();
        for (let i = 0; i < bp.count; i++) { let w = 0; for (let k = 0; k < 4; k++) if (bi.getComponent(i, k) === ih) w += bw.getComponent(i, k);
          if (w < 0.5) continue; v.fromBufferAttribute(bp, i).applyMatrix4(cuerpo.matrixWorld); if (Math.abs(v.y - yc) < 0.03) { xs.push(v.x); zs.push(v.z); } }
        const rx = (Math.max(...xs) - Math.min(...xs)) / 2, rz = (Math.max(...zs) - Math.min(...zs)) / 2;
        const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cz = (Math.max(...zs) + Math.min(...zs)) / 2;
        const sx = rx * holgura / env.HUECO[0], sz = rz * holgZ / env.HUECO[1], sy = lm * largo / (mb.max.y - mb.min.y);
        const geo = sg > 0 ? base.clone() : espejoX(base);
        geo.translate(0, -mb.max.y, 0); geo.applyMatrix4(new THREE.Matrix4().makeScale(sx, sy, sz));
        const ad = new THREE.Vector3(0, 0, 1); ad.sub(eje.clone().multiplyScalar(ad.dot(eje))).normalize();
        geo.applyMatrix4(new THREE.Matrix4().makeBasis(new THREE.Vector3().crossVectors(eje, ad), eje, ad));
        geo.translate(cx + sg * fuera, cad.y + arriba, cz + adel);
        const m = new THREE.Mesh(geo, mm.material); m.name = lado + hA + '_' + nombre;
        esc.add(m); m.updateMatrixWorld(true); esc.getObjectByName(lado + hA).attach(m);
        info[clave + '_' + lado] = {r: [rx, rz].map(x => +x.toFixed(3)), escala: [sx, sy, sz].map(x => +x.toFixed(2)),
          de: +(cad.y + arriba).toFixed(3), a: +(cad.y + arriba - lm * largo).toFixed(3)};
      }
    };
    if (mB && !env.SIN_M) await tubo(mB, env.MUS, 'UpLeg', 'Leg', 0.35, 'Muslera_leon', 'muslo');
    if (eB && !env.SIN_E) await tubo(eB, env.ESP, 'Leg', 'Foot', 0.25, 'Espinillera_leon', 'espinilla');
    // ---- cota de malla: el cuerpo entero (menos la cabeza) con el material de anillas de COTA_DE ----
    if (cB) {
      const cg = await L.parseAsync(bin(cB), ''); let mc = null;
      cg.scene.traverse(o => { if (o.isMesh && /^Torso_/.test(o.name) && o.material.metalness > 0.5) mc = o.material; });
      mc = mc.clone(); mc.name = 'Cota_de_malla';
      for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap']) if (mc[k]) {
        const t = mc[k].clone(); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.offset.set(0, 0); t.rotation = 0; t.repeat.set(env.REP, env.REP); t.needsUpdate = true; mc[k] = t; }
      const cab = sk.bones.findIndex(bn => bn.name === 'Head');
      const bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      const wc = i => { let w = 0; for (let k = 0; k < 4; k++) if (bi.getComponent(i, k) === cab) w += bw.getComponent(i, k); return w; };
      const ix = cuerpo.geometry.index.array, piel = [], malla = [];
      for (let i = 0; i < ix.length; i += 3) (Math.max(wc(ix[i]), wc(ix[i + 1]), wc(ix[i + 2])) > 0.5 ? piel : malla).push(ix[i], ix[i + 1], ix[i + 2]);
      cuerpo.geometry.setIndex(piel.concat(malla)); cuerpo.geometry.clearGroups();
      cuerpo.geometry.addGroup(0, piel.length, 0); cuerpo.geometry.addGroup(piel.length, malla.length, 1);
      cuerpo.material = [cuerpo.material, mc];
      info.cota = {triangulos_cabeza: piel.length / 3, triangulos_cota: malla.length / 3};
    }
    const res = await new GLTFExporter().parseAsync(esc, {binary: true, animations: g.animations});
    let st = ''; const u = new Uint8Array(res); for (let i = 0; i < u.length; i += 0x8000) st += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return {info, glb: btoa(st)};
  }, [leer(humano), leer(peto), leer(hombrera), leer(guante), env, leer(process.env.COTA_DE || ''), leer(muslera), leer(espinillera)]);
  fs.writeFileSync(salida, Buffer.from(out.glb, 'base64'));
  console.log(JSON.stringify(out.info));
  await b.close();
})();
