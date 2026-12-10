// Dibuja la silueta de un GLB (blanco sobre negro, cámara ortográfica) desde delante, el lado
// derecho del personaje y detrás, para compararla con la hoja de fotos (comparar_silueta.py).
//
// Uso: node siluetas.cjs modelo.glb salida_prefijo
// Guarda <prefijo>_frente.png, <prefijo>_perfil_der.png y <prefijo>_espalda.png (800 px de alto).
// Necesita el servidor de la app en http://127.0.0.1:5173 (para importar three).
// Ejes del GLB: Y arriba, el personaje mira a +Z (en el script mira a -Y con Z arriba).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , glb, pre] = process.argv;
(async () => {
  const H = 800;
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: H, height: H}});
  await p.goto(process.env.URL || 'http://127.0.0.1:5173/');
  const data = fs.readFileSync(glb).toString('base64');
  const vistas = [['frente', [0, 0, 1]], ['perfil_der', [-1, 0, 0]], ['espalda', [0, 0, -1]]];
  for (const [nombre, dir] of vistas) {
    const url = await p.evaluate(async ([data, dir, H]) => {
      const THREE = await import('/node_modules/.vite/deps/three.js');
      const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
      if (!window.__esc) {
        document.body.innerHTML = ''; document.body.style.margin = '0';
        const r = new THREE.WebGLRenderer({antialias: false, preserveDrawingBuffer: true}); r.setSize(H, H);
        document.body.appendChild(r.domElement);
        const s = new THREE.Scene(); s.background = new THREE.Color(0x000000);
        const bin = Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer;
        const g = await new GLTFLoader().parseAsync(bin, '');
        const blanco = new THREE.MeshBasicMaterial({color: 0xffffff, side: THREE.DoubleSide});
        g.scene.traverse(o => { if (o.isMesh) o.material = blanco; });
        s.add(g.scene); g.scene.updateMatrixWorld(true);
        window.__esc = {r, s, box: new THREE.Box3().setFromObject(g.scene)};
      }
      const {r, s, box} = window.__esc;
      const c = box.getCenter(new THREE.Vector3()), t = box.getSize(new THREE.Vector3());
      const m = Math.max(t.x, t.y, t.z) * 0.55;
      const cam = new THREE.OrthographicCamera(-m, m, m, -m, 0.01, 100);
      cam.position.set(c.x + dir[0] * 10, c.y, c.z + dir[2] * 10); cam.lookAt(c);
      r.render(s, cam);
      return r.domElement.toDataURL('image/png');
    }, [data, dir, H]);
    fs.writeFileSync(`${pre}_${nombre}.png`, Buffer.from(url.split(',')[1], 'base64'));
  }
  await b.close();
})();
