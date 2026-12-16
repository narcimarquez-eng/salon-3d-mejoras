// node vistas_animacion.cjs in.glb out.png "clip:fraccion;clip:fraccion;..." [azimut=30]
// Pone el GLB animado en ese momento de cada animación (fracción 0-1 de su duración) y lo
// fotografía de cuerpo entero desde el azimut dado. Varias poses en una fila.
// ALT (0-1, por defecto 0,5) y ZOOM (por defecto 0,85) acercan la cámara a una zona.
// SEGUIR=1 mueve la cámara con la cadera (animaciones que se desplazan: correr, patadas, saltos).
// PIEZAS=otro.glb cuelga sus mallas de los huesos del mismo nombre (p. ej. la espada de
// Armaduras-glb, piezas/weapon/1.glb, sobre un personaje de armaduras: así se ve cómo la lleva).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , glb, out, spec = 'idle:0', azs = '30'] = process.argv;
(async () => {
  const vistas = spec.split(';').map(v => { const [n, f] = v.split(':'); return [n, Number(f)]; }); const AZ = Number(azs);
  const S = 600;
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: S * vistas.length, height: S}});
  await p.goto('http://127.0.0.1:5173/');
  const data = fs.readFileSync(glb).toString('base64');
  const piezas = process.env.PIEZAS ? fs.readFileSync(process.env.PIEZAS).toString('base64') : '';
  await p.evaluate(async ([data, vistas, S, AZ, process_env_alt, process_env_zoom, piezas, seguir]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    const {RoomEnvironment} = await import('/node_modules/three/examples/jsm/environments/RoomEnvironment.js');
    document.body.innerHTML = ''; document.body.style.margin = '0';
    const r = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    r.setSize(S * vistas.length, S); r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping;
    r.setScissorTest(true);
    document.body.appendChild(r.domElement);
    const s = new THREE.Scene(); s.background = new THREE.Color(0x1a1d24);
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
    s.add(new THREE.HemisphereLight(0xdfefff, 0x4a3a28, 0.8));
    const d = new THREE.DirectionalLight(0xfff2dd, 2.0); d.position.set(4, 8, 5); s.add(d);
    const bin = Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer;
    const g = await new GLTFLoader().parseAsync(bin, ''); s.add(g.scene);
    if (piezas) {
      const pz = await new GLTFLoader().parseAsync(Uint8Array.from(atob(piezas), c => c.charCodeAt(0)).buffer, '');
      const mallas = []; pz.scene.traverse(o => { if (o.isMesh && o.parent) mallas.push(o); });
      for (const m of mallas) { const h = g.scene.getObjectByName(m.parent.name); if (h) h.add(m); }
    }
    const mixer = new THREE.AnimationMixer(g.scene);
    const box = new THREE.Box3().setFromObject(g.scene); const c = box.getCenter(new THREE.Vector3()); box.min.y -= 0.15; box.max.y += 0.25;
    const h = box.max.y - box.min.y;
    const hb0 = g.scene.getObjectByName('Hips'); const caderaY = hb0 ? hb0.getWorldPosition(new THREE.Vector3()).y : 0;
    vistas.forEach(([clip, fr], i) => { const az = AZ, alt = Number(process_env_alt), zoom = Number(process_env_zoom); mixer.stopAllAction(); const cl = g.animations.find(x => x.name === clip); if (cl) { const ac = mixer.clipAction(cl); ac.play(); mixer.setTime(cl.duration * fr); } g.scene.updateMatrixWorld(true);
      const cam = new THREE.PerspectiveCamera(30, 1, 0.01, 100); const a = az * Math.PI / 180;
      const tgt = new THREE.Vector3(c.x, box.min.y + alt * h, c.z);
      if (seguir) { const hb = g.scene.getObjectByName('Hips'); if (hb) { const hp = hb.getWorldPosition(new THREE.Vector3()); tgt.x = hp.x; tgt.z = hp.z; tgt.y += hp.y - caderaY; } }
      const dist = h * 2.1 / zoom;
      cam.position.set(tgt.x + Math.sin(a) * dist, tgt.y + h * 0.08 / zoom, tgt.z + Math.cos(a) * dist); cam.lookAt(tgt);
      r.setViewport(i * S, 0, S, S); r.setScissor(i * S, 0, S, S); r.render(s, cam);
    });
  }, [data, vistas, S, AZ, process.env.ALT || '0.5', process.env.ZOOM || '0.85', piezas, !!process.env.SEGUIR]);
  await p.waitForTimeout(400); await p.screenshot({path: out}); await b.close();
})();
