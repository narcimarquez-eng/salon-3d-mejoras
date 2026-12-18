// node cota/vestir_armaduras.cjs base.glb salida.glb peto.glb hombrera.glb guantelete.glb [muslera.glb]
// COTA_DE=cota.glb: el base es el cuerpo desnudo del estudio y la cota de malla se le pone encima con el
// material de anillas de ese otro GLB (el mismo personaje con la cota del estudio, que hincha el pecho
// como un globo): las mallas de piel del tronco, brazos y piernas cogen ese material y el bañador se quita.
// Viste un personaje de Armaduras-glb (mallas rígidas colgadas de huesos, sin piel) con las piezas del
// león: el peto colgado de Torso, las hombreras de UpperArm_L/R y los guanteletes de Wrist_L/R (la
// izquierda es la misma pieza en espejo). Todo rígido, como las piezas de la app de Armaduras.
// Variables: PETO="ancho,alto,fondo,y_abajo,z" (ancho/fondo: veces el del torso; alto: m; y_abajo:
// borde de abajo respecto a la cadera, m; z: adelante, m), HOMBRERA="escala,fuera,arriba,adelante",
// INCL (0-1), GUANTE="x,y,z,largo,extra" (muñeca en el GLB del guantelete y largo muñeca-punta),
// MANOS (regex de mallas de la mano que se esconden dentro del guantelete), SIN_PETO, SIN_HOMBRERAS,
// SIN_GUANTES, SIN_MUSLERAS, MUSLERA="holgura,largo,arriba,adelante,fuera[,holgura_fondo]" (holgura: veces el grosor del
// muslo; largo: parte de cadera-rodilla que cubre; arriba: borde de arriba respecto a la cadera, m),
// HUECO="rx,rz" (medio hueco de la muslera en su GLB, m), INFO=1. Necesita vite en marcha (usa el three.js del proyecto).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , base, salida, peto = '', hombrera = '', guante = '', muslera = ''] = process.argv;
const num = (v, d) => (process.env[v] || d).split(',').map(Number);
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage(); p.on('console', m => console.log(m.text()));
  await p.goto('http://127.0.0.1:5173/');
  const leer = f => f ? fs.readFileSync(f).toString('base64') : '';
  const env = {PETO: num('PETO', '1.18,0.64,1.3,-0.30,0.02'), HOM: num('HOMBRERA', '1.15,0.11,-0.02,0'), INCL: Number(process.env.INCL || '0.6'),
    GUANTE: num('GUANTE', '-0.01395,0.144,0.0024,0.144,1.2'), MANOS: process.env.MANOS || '^Wrist_[LR]_',
    SIN_PETO: !!process.env.SIN_PETO, SIN_HOM: !!process.env.SIN_HOMBRERAS, SIN_G: !!process.env.SIN_GUANTES, SIN_M: !!process.env.SIN_MUSLERAS,
    MUS: num('MUSLERA', '1.5,0.95,-0.03,0,0.05,1.6'), HUECO: num('HUECO', '0.144,0.114'), INFO: !!process.env.INFO};
  const out = await p.evaluate(async ([baseB, pB, oB, gB, env, cB, mB]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    const {GLTFExporter} = await import('/node_modules/three/examples/jsm/exporters/GLTFExporter.js');
    const bin = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer;
    const L = new GLTFLoader();
    const g = await L.parseAsync(bin(baseB), ''); const esc = g.scene; esc.updateMatrixWorld(true);
    const W = n => esc.getObjectByName(n).getWorldPosition(new THREE.Vector3());
    const caja = re => { const bb = new THREE.Box3(); esc.traverse(o => { if (o.isMesh && re.test(o.name)) bb.expandByObject(o); }); return bb; };
    const r3 = a => a.map(v => +v.toFixed(3));
    const info = {};
    if (cB) {
      const cg = await L.parseAsync(bin(cB), ''); let mc = null;
      cg.scene.traverse(o => { if (o.isMesh && /^Torso_/.test(o.name) && o.material.metalness > 0.5) mc = o.material; });
      const piel = /^(Torso|Neck|UpperArm_[LR]|Forearm_[LR]|Thigh_[LR]|Shin_[LR]|Ankle_[LR])_/; const fuera = []; let n = 0;
      esc.traverse(o => { if (!o.isMesh || !piel.test(o.name)) return;
        if (o.material.map) { o.material = mc; o.name = o.name.replace(/Material_\d+$/, 'Cota_de_malla'); n++; } else fuera.push(o); });
      fuera.forEach(o => o.parent.remove(o));
      info.cota = {mallas: n, quitadas: fuera.map(o => o.name)};
      esc.updateMatrixWorld(true);
    }
    if (env.INFO) { info.huesos = {}; ['Pelvis', 'Torso', 'Neck', 'Head', 'UpperArm_L', 'Elbow_L', 'Forearm_L', 'Wrist_L', 'Thigh_L'].forEach(n => info.huesos[n] = r3(W(n).toArray()));
      info.mallas = []; esc.traverse(o => { if (o.isMesh) { const bb = new THREE.Box3().setFromObject(o); info.mallas.push(o.name + ' ' + r3(bb.min.toArray()) + ' .. ' + r3(bb.max.toArray())); } }); }
    const pieza = async s => { const pg = await L.parseAsync(bin(s), ''); let m = null; pg.scene.traverse(o => { if (o.isMesh && !m) m = o; });
      pg.scene.updateMatrixWorld(true); const geo = m.geometry.clone(); geo.applyMatrix4(m.matrixWorld); return [geo, m.material]; };
    const colgar = (geo, mat, nombre, hueso) => { const m = new THREE.Mesh(geo, mat); m.name = nombre; esc.add(m); m.updateMatrixWorld(true); esc.getObjectByName(hueso).attach(m); return m; };
    const espejoX = g2 => { const c = g2.clone(); c.scale(-1, 1, 1); const ix = c.index.array;
      for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; } c.index.needsUpdate = true; return c; };
    const espejoZ = g2 => { const c = g2.clone(); c.scale(1, 1, -1); const ix = c.index.array;
      for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; } c.index.needsUpdate = true; return c; };
    // ---- peto rígido en Torso: se ajusta a la caja de la malla del torso ----
    if (pB && !env.SIN_PETO) {
      const [geo, mat] = await pieza(pB); geo.computeBoundingBox(); const pb = geo.boundingBox;
      const tc = caja(/^Torso_/); const [kx, alto, kz, yb, dz] = env.PETO;
      const sx = kx * (tc.max.x - tc.min.x) / (pb.max.x - pb.min.x), sy = alto / (pb.max.y - pb.min.y), sz = kz * (tc.max.z - tc.min.z) / (pb.max.z - pb.min.z);
      geo.translate(-(pb.min.x + pb.max.x) / 2, -pb.min.y, -(pb.min.z + pb.max.z) / 2);
      geo.scale(sx, sy, sz);
      geo.translate((tc.min.x + tc.max.x) / 2, W('Pelvis').y + yb, (tc.min.z + tc.max.z) / 2 + dz);
      colgar(geo, mat, 'Torso_Peto_leon', 'Torso');
      geo.computeBoundingBox(); info.torso = [r3(tc.min.toArray()), r3(tc.max.toArray())];
      info.peto = {escala: r3([sx, sy, sz]), caja: [r3(geo.boundingBox.min.toArray()), r3(geo.boundingBox.max.toArray())]};
    }
    // ---- hombreras rígidas en UpperArm (como componer_caballero.cjs) ----
    if (oB && !env.SIN_HOM) {
      const [geo, mat] = await pieza(oB); geo.computeBoundingBox(); const bb = geo.boundingBox;
      geo.translate(-(bb.min.x + bb.max.x) / 2, -(bb.min.y + 0.62 * (bb.max.y - bb.min.y)), -(bb.min.z + bb.max.z) / 2);
      const [s, fuera, arriba, adel] = env.HOM;
      for (const [lado, g2, sg] of [['L', geo, 1], ['R', espejoZ(geo), -1]]) {
        const pos = W('UpperArm_' + lado), codo = W('Elbow_' + lado);
        const incl = Math.atan2(Math.abs(codo.x - pos.x), pos.y - codo.y) * env.INCL;
        const m = new THREE.Mesh(g2, mat); m.name = 'UpperArm_' + lado + '_Hombrera_leon';
        m.quaternion.copy(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), sg * incl)
          .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), Math.PI / 2)));
        m.scale.setScalar(s); m.position.set(pos.x + sg * fuera, pos.y + arriba, pos.z + adel);
        esc.add(m); m.updateMatrixWorld(true); esc.getObjectByName('UpperArm_' + lado).attach(m);
      }
    }
    // ---- guanteletes rígidos en Wrist: dedos de la muñeca al centro de la mano, dorso hacia fuera ----
    if (gB && !env.SIN_G) {
      const [base, mat] = await pieza(gB); const [ax, ay, az, largo, extra] = env.GUANTE;
      base.translate(-ax, -ay, -az);
      const reM = new RegExp(env.MANOS);
      for (const [lado, sg] of [['L', 1], ['R', -1]]) {
        const mu = W('Wrist_' + lado); const pts = []; const v = new THREE.Vector3();
        esc.getObjectByName('Wrist_' + lado).children.forEach(o => { if (o.isMesh && reM.test(o.name)) { const pa = o.geometry.attributes.position;
          for (let i = 0; i < pa.count; i++) pts.push(v.fromBufferAttribute(pa, i).applyMatrix4(o.matrixWorld).clone()); } });
        const c = new THREE.Vector3(); pts.forEach(q => c.add(q)); c.divideScalar(pts.length);
        const f = c.clone().sub(mu).normalize(); let lh = 0; pts.forEach(q => { lh = Math.max(lh, q.clone().sub(mu).dot(f)); });
        let nrm = new THREE.Vector3(sg, 0, 0); nrm.sub(f.clone().multiplyScalar(nrm.dot(f))).normalize();
        const t = sg < 0 ? new THREE.Vector3().crossVectors(nrm, f) : new THREE.Vector3().crossVectors(f, nrm);
        const ex = sg < 0 ? t.clone() : t.clone().negate();
        const M = new THREE.Matrix4().makeBasis(ex, f.clone().negate(), nrm);
        const s = lh / largo * extra;
        const geo = sg < 0 ? base.clone() : espejoX(base);
        geo.applyMatrix4(new THREE.Matrix4().makeScale(s, s, s)); geo.applyMatrix4(M); geo.translate(mu.x, mu.y, mu.z);
        colgar(geo, mat, 'Wrist_' + lado + '_Guantelete_leon', 'Wrist_' + lado);
        info['mano_' + lado] = {mallas: esc.getObjectByName('Wrist_' + lado).children.filter(o => o.isMesh && reM.test(o.name)).map(o => o.name), largo: +lh.toFixed(3), escala: +s.toFixed(2), dedos: r3(f.toArray()), pulgar: r3(t.toArray())};
        // la mano de debajo queda dentro del guantelete y asomaría: se quita
        esc.getObjectByName('Wrist_' + lado).children.filter(o => o.isMesh && reM.test(o.name) && !/Guantelete/.test(o.name)).forEach(o => o.parent.remove(o));
      }
    }
    // ---- musleras rígidas en Thigh: eje de la cadera a la rodilla, hueco ajustado al grosor del muslo ----
    if (mB && !env.SIN_M) {
      const [base, mat] = await pieza(mB); base.computeBoundingBox(); const mb = base.boundingBox;
      const [holgura, largo, arriba, adel, fuera, holgZ = holgura] = env.MUS;       // largo: parte del muslo que cubre
      for (const [lado, sg] of [['L', 1], ['R', -1]]) {
        const cad = W('Thigh_' + lado), rod = W('Knee_' + lado);
        const eje = cad.clone().sub(rod); const lm = eje.length(); eje.normalize();
        // grosor del muslo a un tercio de la cadera: media anchura en x de sus vértices
        const yc = cad.y - lm * 0.35; const xs = [], zs = []; const v = new THREE.Vector3();
        esc.getObjectByName('Thigh_' + lado).children.forEach(o => { if (!o.isMesh || /leon/.test(o.name)) return; const pa = o.geometry.attributes.position;
          for (let i = 0; i < pa.count; i++) { v.fromBufferAttribute(pa, i).applyMatrix4(o.matrixWorld); if (Math.abs(v.y - yc) < 0.03) { xs.push(v.x); zs.push(v.z); } } });
        const rx = (Math.max(...xs) - Math.min(...xs)) / 2, rz = (Math.max(...zs) - Math.min(...zs)) / 2;
        const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cz = (Math.max(...zs) + Math.min(...zs)) / 2;
        const sx = rx * holgura / env.HUECO[0], sz = rz * holgZ / env.HUECO[1], sy = lm * largo / (mb.max.y - mb.min.y);
        const geo = sg > 0 ? base.clone() : espejoX(base);
        geo.translate(0, -mb.max.y, 0); geo.applyMatrix4(new THREE.Matrix4().makeScale(sx, sy, sz));
        const ad = new THREE.Vector3(0, 0, 1); ad.sub(eje.clone().multiplyScalar(ad.dot(eje))).normalize();
        const de = new THREE.Vector3().crossVectors(eje, ad);
        geo.applyMatrix4(new THREE.Matrix4().makeBasis(de, eje, ad));
        geo.translate(cx + sg * fuera, cad.y + arriba - (cad.y - yc) * 0 , cz + adel);
        colgar(geo, mat, 'Thigh_' + lado + '_Muslera_leon', 'Thigh_' + lado);
        info['muslo_' + lado] = {cadera: r3(cad.toArray()), rodilla: r3(rod.toArray()), r: r3([rx, rz]), escala: r3([sx, sy, sz])};
      }
    }
    const res = await new GLTFExporter().parseAsync(esc, {binary: true, animations: g.animations, onlyVisible: true});
    let s = ''; const u = new Uint8Array(res); for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return {info, glb: btoa(s)};
  }, [leer(base), leer(peto), leer(hombrera), leer(guante), env, leer(process.env.COTA_DE || ''), leer(muslera)]);
  fs.writeFileSync(salida, Buffer.from(out.glb, 'base64'));
  console.log(JSON.stringify(out.info, null, 1));
  await b.close();
})();
