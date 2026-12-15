// node render_zoom.cjs in.glb out.png "az,alt,zoom;az,alt,zoom;..."
// alt: altura del punto mirado en fracción de la altura del modelo (0 pies, 1 cabeza)
// zoom: 1 = modelo entero; 3 = un tercio. Varias vistas en una fila.
// Un 4.º valor opcional desplaza el punto mirado en X (metros del GLB), p. ej. para ver una mano,
// y un 5.º fija su Z (metros del GLB; si no, el centro de la caja, que se va hacia una espada larga).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , glb, out, spec = '0,0.5,1'] = process.argv;
(async () => {
  const vistas = spec.split(';').map(v => v.split(',').map(Number));
  const S = 600;
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: S * vistas.length, height: S}});
  await p.goto('http://127.0.0.1:5173/');
  const data = fs.readFileSync(glb).toString('base64');
  await p.evaluate(async ([data, vistas, S]) => {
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
    const box = new THREE.Box3().setFromObject(g.scene); const c = box.getCenter(new THREE.Vector3());
    const h = box.max.y - box.min.y;
    vistas.forEach(([az, alt, zoom, dx = 0, z = null], i) => {
      const cam = new THREE.PerspectiveCamera(30, 1, 0.01, 100); const a = az * Math.PI / 180;
      const tgt = new THREE.Vector3(c.x + dx, box.min.y + alt * h, z === null ? c.z : z);
      const dist = h * 2.1 / zoom;
      cam.position.set(tgt.x + Math.sin(a) * dist, tgt.y + h * 0.08 / zoom, tgt.z + Math.cos(a) * dist); cam.lookAt(tgt);
      r.setViewport(i * S, 0, S, S); r.setScissor(i * S, 0, S, S); r.render(s, cam);
    });
  }, [data, vistas, S]);
  await p.waitForTimeout(400); await p.screenshot({path: out}); await b.close();
})();
