// node ver_puente.cjs in.glb out.png "az:el;az:el;..." [S=500]
// Fotografía un GLB quieto desde varios ángulos (azimut y elevación en grados), una fila.
// Con vite en marcha (usa three de la app). DIST multiplica la distancia de la cámara.
const { chromium } = require('playwright'); const fs = require('fs');
const [, , glb, out, spec = '30:20', SS = '500'] = process.argv;
(async () => {
  const vistas = spec.split(';').map(v => v.split(':').map(Number)); const S = Number(SS);
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: S * vistas.length, height: S}});
  await p.goto('http://127.0.0.1:5173/');
  const data = fs.readFileSync(glb).toString('base64');
  await p.evaluate(async ([data, vistas, S, DIST]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    const {RoomEnvironment} = await import('/node_modules/three/examples/jsm/environments/RoomEnvironment.js');
    document.body.innerHTML = ''; document.body.style.margin = '0';
    const r = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    r.setSize(S * vistas.length, S); r.outputColorSpace = THREE.SRGBColorSpace; r.toneMapping = THREE.ACESFilmicToneMapping;
    r.setScissorTest(true); document.body.appendChild(r.domElement);
    const s = new THREE.Scene(); s.background = new THREE.Color(0x1a1d24);
    s.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
    s.add(new THREE.HemisphereLight(0xdfefff, 0x4a3a28, 0.8));
    const d = new THREE.DirectionalLight(0xfff2dd, 2.0); d.position.set(4, 8, 5); s.add(d);
    const bin = Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer;
    const g = await new GLTFLoader().parseAsync(bin, ''); s.add(g.scene);
    const box = new THREE.Box3().setFromObject(g.scene); const c = box.getCenter(new THREE.Vector3());
    const rad = box.getSize(new THREE.Vector3()).length() / 2;
    const cam = new THREE.PerspectiveCamera(35, 1, rad / 100, rad * 20);
    vistas.forEach(([az, el, zm], i) => {
      const a = az * Math.PI / 180, e = el * Math.PI / 180, dist = rad / Math.sin(17.5 * Math.PI / 180) * DIST / (zm || 1);
      cam.position.set(c.x + dist * Math.sin(a) * Math.cos(e), c.y + dist * Math.sin(e), c.z + dist * Math.cos(a) * Math.cos(e));
      cam.lookAt(c); cam.updateMatrixWorld();
      r.setViewport(i * S, 0, S, S); r.setScissor(i * S, 0, S, S); r.render(s, cam);
    });
  }, [data, vistas, S, Number(process.env.DIST || 0.9)]);
  const url = await p.evaluate(() => document.querySelector('canvas').toDataURL('image/png'));
  fs.writeFileSync(out, Buffer.from(url.split(',')[1], 'base64')); await b.close();
})();
