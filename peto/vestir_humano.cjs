// node vestir_humano.cjs humano.glb salida.glb peto.glb hombrera.glb
// Viste a un humano MakeHuman de salon-3d (rig "salon" de 19 huesos, hecho con hacer_humano.cjs y
// con las animaciones de Armaduras pasadas con pasar_animaciones.py) con el peto y las hombreras:
// - Peto: malla con piel. Cada vértice copia los pesos del vértice del cuerpo más cercano, pero solo
//   de los huesos del tronco (Hips, Spine, Chest, Neck, hombros): se dobla con la cintura y el pecho
//   y no se estira con los brazos.
// - Hombreras: rígidas, colgadas de LeftArm y RightArm (la derecha en espejo), con la cara del
//   león hacia fuera e inclinadas con el brazo.
// Variables: PETO="ancho,alto,fondo,y_abajo,z" (escalas sobre el GLB del peto, altura del borde de abajo y
// desplazamiento adelante, m), HOMBRERA="escala,fuera,arriba,adelante", INCL (0-1), SIN_PETO=1,
// SIN_HOMBRERAS=1. Necesita vite en marcha.
const { chromium } = require('playwright'); const fs = require('fs');
const [, , humano, salida, peto = '', hombrera = ''] = process.argv;
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage();
  p.on('console', m => { if (!/GL Driver|vite|React|THREE\./.test(m.text())) console.log(m.text()); });
  await p.goto('http://127.0.0.1:5173/');
  const leer = f => f ? fs.readFileSync(f).toString('base64') : '';
  const env = {PETO: (process.env.PETO || '1.2,1.067,1.12,1.09,0.03').split(',').map(Number),
    HOM: (process.env.HOMBRERA || '0.85,0.06,0.03,0').split(',').map(Number),
    INCL: Number(process.env.INCL || '0.45'), SIN_PETO: !!process.env.SIN_PETO, SIN_HOM: !!process.env.SIN_HOMBRERAS};
  const out = await p.evaluate(async ([hB, pB, oB, env]) => {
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
    // ---- peto con piel ----
    if (pB && !env.SIN_PETO) {
      const pg = await L.parseAsync(bin(pB), ''); let pm = null; pg.scene.traverse(o => { if (o.isMesh && !pm) pm = o; });
      pg.scene.updateMatrixWorld(true);
      const geo = pm.geometry.clone(); geo.applyMatrix4(pm.matrixWorld);
      const [sx, sy, sz, yb, dz] = env.PETO;
      geo.scale(sx, sy, sz); geo.translate(0, yb, dz);
      // pesos: del vértice del cuerpo (en reposo) más cercano, solo huesos del tronco
      const permit = new Set(['Hips', 'Spine', 'Chest', 'Neck', 'LeftShoulder', 'RightShoulder'].map(n => sk.bones.findIndex(bn => bn.name === n)));
      const bp = cuerpo.geometry.attributes.position, bi = cuerpo.geometry.attributes.skinIndex, bw = cuerpo.geometry.attributes.skinWeight;
      const mw = cuerpo.matrixWorld; const vv = new THREE.Vector3();
      const cand = [];
      for (let i = 0; i < bp.count; i++) {
        let w = 0; for (let k = 0; k < 4; k++) if (permit.has(bi.getComponent(i, k))) w += bw.getComponent(i, k);
        if (w < 0.5) continue;                     // vértices de brazos, piernas y cabeza fuera
        vv.fromBufferAttribute(bp, i).applyMatrix4(mw); cand.push([vv.x, vv.y, vv.z, i]);
      }
      // rejilla para buscar el más cercano
      const C = 0.05, grid = new Map(); const key = (a, b2, c) => a + ',' + b2 + ',' + c;
      for (const c of cand) { const k = key(Math.floor(c[0] / C), Math.floor(c[1] / C), Math.floor(c[2] / C)); if (!grid.has(k)) grid.set(k, []); grid.get(k).push(c); }
      const pp = geo.attributes.position, n = pp.count;
      const sI = new Uint16Array(n * 4), sW = new Float32Array(n * 4);
      for (let i = 0; i < n; i++) {
        const x = pp.getX(i), y = pp.getY(i), z = pp.getZ(i);
        let best = null, bd = 1e9;
        for (let r = 1; r <= 6 && !best; r++) {
          const gx = Math.floor(x / C), gy = Math.floor(y / C), gz = Math.floor(z / C);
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
      const sm = new THREE.SkinnedMesh(geo, pm.material); sm.name = 'Peto_leon';
      cuerpo.parent.add(sm); sm.position.copy(cuerpo.position); sm.quaternion.copy(cuerpo.quaternion); sm.scale.copy(cuerpo.scale);
      sm.updateMatrixWorld(true);
      // la geometría está en el mundo: se deshace la matriz del padre para que quede igual
      geo.applyMatrix4(new THREE.Matrix4().copy(sm.matrixWorld).invert());
      sm.bind(sk, cuerpo.bindMatrix);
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
    const res = await new GLTFExporter().parseAsync(esc, {binary: true, animations: g.animations});
    let st = ''; const u = new Uint8Array(res); for (let i = 0; i < u.length; i += 0x8000) st += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return {info, glb: btoa(st)};
  }, [leer(humano), leer(peto), leer(hombrera), env]);
  fs.writeFileSync(salida, Buffer.from(out.glb, 'base64'));
  console.log(JSON.stringify(out.info));
  await b.close();
})();
