// node componer_caballero.cjs base.glb salida.glb pieza1.glb,pieza2.glb,... hombrera.glb
// Monta un caballero de Armaduras-glb: el cuerpo base (biker.glb, con su esqueleto y sus 50
// animaciones), las piezas de armadura (cada malla se cuelga del hueso del mismo nombre que su
// padre, como hace la app de Armaduras) y la hombrera del león en los dos hombros, colgada de
// UpperArm_L y de UpperArm_R (la derecha es la misma pieza en espejo).
// Variables: ESCALA (tamaño de la hombrera, 1 = el de la hoja), POS="x,y,z" (centro del hueco de
// la hombrera respecto a la bola del hombro, en metros), GIRO="x,y,z" (grados, retoque),
// INCL (0-1, cuánto sigue la inclinación del brazo, por defecto 0,6), QUITAR=regex (mallas que se quitan, p. ej. hombreras propias), SIN_HOMBRERA=1, INFO=1.
// Necesita vite en marcha (usa el three.js del proyecto).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , base, salida, piezasArg = '', hombrera = ''] = process.argv;
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage();
  p.on('console', m => console.log(m.text()));
  await p.goto('http://127.0.0.1:5173/');
  const leer = f => fs.readFileSync(f).toString('base64');
  const piezas = piezasArg ? piezasArg.split(',').map(leer) : [];
  const env = {ESCALA: Number(process.env.ESCALA || '0.6'), POS: (process.env.POS || '0,0,0').split(',').map(Number),
    GIRO: (process.env.GIRO || '0,0,0').split(',').map(Number), QUITAR: process.env.QUITAR || '',
    SIN: !!process.env.SIN_HOMBRERA, INCL: Number(process.env.INCL || '0.6'), INFO: !!process.env.INFO};
  const out = await p.evaluate(async ([baseB, piezas, homB, env]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    const {GLTFExporter} = await import('/node_modules/three/examples/jsm/exporters/GLTFExporter.js');
    const bin = s => Uint8Array.from(atob(s), c => c.charCodeAt(0)).buffer;
    const L = new GLTFLoader();
    const g = await L.parseAsync(bin(baseB), '');
    const esc = g.scene; esc.updateMatrixWorld(true);
    // 1) Piezas de armadura colgadas de los huesos del mismo nombre
    for (const pb of piezas) {
      const pz = await L.parseAsync(bin(pb), '');
      const mallas = []; pz.scene.traverse(o => { if (o.isMesh && o.parent) mallas.push(o); });
      for (const m of mallas) { const h = esc.getObjectByName(m.parent.name); if (h) h.add(m); }
    }
    if (env.QUITAR) { const re = new RegExp(env.QUITAR); const fuera = [];
      esc.traverse(o => { if (o.isMesh && re.test(o.name)) fuera.push(o); }); fuera.forEach(o => o.parent.remove(o)); }
    esc.updateMatrixWorld(true);
    const info = {};
    const hL = esc.getObjectByName('UpperArm_L'), hR = esc.getObjectByName('UpperArm_R');
    const pL = hL.getWorldPosition(new THREE.Vector3()), pR = hR.getWorldPosition(new THREE.Vector3());
    info.hombros = [pL.toArray().map(v => +v.toFixed(3)), pR.toArray().map(v => +v.toFixed(3))];
    const caja = new THREE.Box3().setFromObject(esc); info.caja = [caja.min.toArray(), caja.max.toArray()].map(a => a.map(v => +v.toFixed(3)));
    if (env.INFO) { const n = []; esc.traverse(o => { if (o.isMesh) { const bb = new THREE.Box3().setFromObject(o); n.push(o.parent.name + '/' + o.name + ' ' + bb.min.toArray().map(v => v.toFixed(2)) + ' .. ' + bb.max.toArray().map(v => v.toFixed(2))); } }); info.mallas = n; }
    // 2) Hombrera del león
    if (homB && !env.SIN) {
      const hg = await L.parseAsync(bin(homB), '');
      let malla = null; hg.scene.traverse(o => { if (o.isMesh && !malla) malla = o; });
      hg.scene.updateMatrixWorld(true);
      const geo = malla.geometry.clone(); geo.applyMatrix4(malla.matrixWorld);
      // Centro del hueco: en x y z, el centro de la caja; en y, la parte alta de la cúpula.
      geo.computeBoundingBox(); const bb = geo.boundingBox;
      const cx = (bb.min.x + bb.max.x) / 2, cz = (bb.min.z + bb.max.z) / 2, cy = bb.min.y + 0.62 * (bb.max.y - bb.min.y);
      geo.translate(-cx, -cy, -cz);
      const espejo = g2 => { const c = g2.clone(); c.scale(1, 1, -1); const ix = c.index.array;
        for (let i = 0; i < ix.length; i += 3) { const t = ix[i + 1]; ix[i + 1] = ix[i + 2]; ix[i + 2] = t; }
        c.index.needsUpdate = true; return c; };
      const d2r = Math.PI / 180;
      for (const [lado, hueso, pos, g2] of [['L', hL, pL, geo], ['R', hR, pR, espejo(geo)]]) {
        const s = env.ESCALA, sg = lado === 'L' ? 1 : -1;
        const m = new THREE.Mesh(g2, malla.material); m.name = 'UpperArm_' + lado + '_Hombrera_leon';
        // la cara del león (+z de la pieza) mira hacia fuera (+x el izquierdo, -x el derecho)
        // se inclina con el brazo (de la bola del hombro al codo, en reposo) y luego el retoque GIRO
        const codo = esc.getObjectByName('Elbow_' + lado).getWorldPosition(new THREE.Vector3());
        const incl = Math.atan2(Math.abs(codo.x - pos.x), pos.y - codo.y) * env.INCL;
        const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), sg * (incl + env.GIRO[2] * d2r))
          .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), env.GIRO[0] * d2r))
          .multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), (90 + sg * env.GIRO[1]) * d2r));
        info['incl_' + lado] = +(incl / d2r).toFixed(1);
        m.quaternion.copy(q); m.scale.setScalar(s);
        m.position.set(pos.x + sg * env.POS[0], pos.y + env.POS[1], pos.z + env.POS[2]);
        esc.add(m); m.updateMatrixWorld(true); hueso.attach(m);
      }
      info.hombrera = {cm: [bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z].map(v => +(v * env.ESCALA * 100).toFixed(1))};
    }
    const ex = new GLTFExporter();
    const res = await ex.parseAsync(esc, {binary: true, animations: g.animations, onlyVisible: true});
    let s = ''; const u = new Uint8Array(res); for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return {info, glb: btoa(s)};
  }, [leer(base), piezas, hombrera ? leer(hombrera) : '', env]);
  fs.writeFileSync(salida, Buffer.from(out.glb, 'base64'));
  console.log(JSON.stringify(out.info, null, 1));
  await b.close();
})();
