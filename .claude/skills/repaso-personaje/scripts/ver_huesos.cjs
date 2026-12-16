// node ver_huesos.cjs in.glb out.png ["0,90,45"] [clip:fraccion]
// Dibuja el personaje medio transparente con sus articulaciones (bolas), los huesos (líneas
// padre-hijo) y el nombre de cada una, desde los azimuts dados (0 = de frente, 90 = desde su
// izquierda). Sirve para ver si una articulación cae fuera de su sitio (hombro, codo, rodilla).
// Con un 4.º argumento "clip:fraccion" lo pone en ese momento de una animación.
// ES=1 pone los nombres en castellano (Hombro der., Codo izq., Rodilla der.…) para enseñarlo.
// Necesita el servidor de la app en 127.0.0.1:5173 (usa su three.js).
const { chromium } = require('playwright'); const fs = require('fs');
const [, , glb, out, azs = '0,90', pose = ''] = process.argv; const espanol = !!process.env.ES;
(async () => {
  const AZ = azs.split(',').map(Number); const S = 900;
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: S * AZ.length, height: S}});
  await p.goto('http://127.0.0.1:5173/');
  const data = fs.readFileSync(glb).toString('base64');
  await p.evaluate(async ([data, AZ, S, pose, espanol]) => {
    const THREE = await import('/node_modules/.vite/deps/three.js');
    const {GLTFLoader} = await import('/node_modules/three/examples/jsm/loaders/GLTFLoader.js');
    document.body.innerHTML = ''; document.body.style.margin = '0'; document.body.style.position = 'relative';
    const r = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    r.setSize(S * AZ.length, S); r.outputColorSpace = THREE.SRGBColorSpace; r.setScissorTest(true);
    document.body.appendChild(r.domElement);
    const cv = document.createElement('canvas'); cv.width = S * AZ.length; cv.height = S;
    cv.style.position = 'absolute'; cv.style.left = '0'; cv.style.top = '0'; document.body.appendChild(cv);
    const ctx = cv.getContext('2d');
    const s = new THREE.Scene(); s.background = new THREE.Color(0x3a404c);
    s.add(new THREE.HemisphereLight(0xffffff, 0x666666, 2.8));
    const bin = Uint8Array.from(atob(data), c => c.charCodeAt(0)).buffer;
    const g = await new GLTFLoader().parseAsync(bin, ''); s.add(g.scene);
    if (pose) {
      const [n, f] = pose.split(':'); const cl = g.animations.find(x => x.name === n);
      if (cl) { const m = new THREE.AnimationMixer(g.scene); m.clipAction(cl).play(); m.setTime(cl.duration * Number(f)); }
    }
    g.scene.traverse(o => { if (o.isMesh) { const ms = Array.isArray(o.material) ? o.material : [o.material];
      ms.forEach(m => { m.transparent = true; m.opacity = 0.5; m.depthWrite = false; }); } });
    g.scene.updateMatrixWorld(true);
    const huesos = []; g.scene.traverse(o => { if (o.isBone && !huesos.includes(o)) huesos.push(o); });
    const box = new THREE.Box3().setFromObject(g.scene); const c = box.getCenter(new THREE.Vector3());
    const h = box.max.y - box.min.y;
    AZ.forEach((az, i) => {
      const cam = new THREE.PerspectiveCamera(20, 1, 0.01, 100); const a = az * Math.PI / 180;
      const dist = h * 3.1;
      cam.position.set(c.x + Math.sin(a) * dist, c.y, c.z + Math.cos(a) * dist); cam.lookAt(c);
      cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      r.setViewport(i * S, 0, S, S); r.setScissor(i * S, 0, S, S); r.render(s, cam);
      const scr = v => { const q = v.clone().project(cam); return [i * S + (q.x + 1) / 2 * S, (1 - q.y) / 2 * S]; };
      ctx.lineWidth = 3;
      for (const hb of huesos) {
        const P = hb.getWorldPosition(new THREE.Vector3()); const [x, y] = scr(P);
        if (hb.parent && hb.parent.isBone) {
          const [x0, y0] = scr(hb.parent.getWorldPosition(new THREE.Vector3()));
          ctx.strokeStyle = 'rgba(80,230,255,0.9)'; ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x, y); ctx.stroke();
        }
      }
      ctx.font = 'bold 15px sans-serif';
      const ES = {Hips: 'Cadera', Spine: 'Columna', Chest: 'Pecho', Neck: 'Cuello', Head: 'Cabeza',
        Shoulder: 'Clavícula', Arm: 'Hombro', ForeArm: 'Codo', Hand: 'Muñeca', UpLeg: 'Ingle', Leg: 'Rodilla', Foot: 'Tobillo'};
      const nombre = n => { if (!espanol) return n; const m = n.match(/^(Right|Left)?(.*)$/);
        const b = ES[m[2]]; if (!b) return n; return m[1] ? b + (m[1] === 'Right' ? ' der.' : ' izq.') : b; };
      for (const hb of huesos) {
        const P = hb.getWorldPosition(new THREE.Vector3()); const [x, y] = scr(P);
        const tela = /^Tela/.test(hb.name);
        ctx.fillStyle = tela ? '#ff9b3d' : '#ff3d6e'; ctx.beginPath(); ctx.arc(x, y, 6, 0, 7); ctx.fill();
        ctx.strokeStyle = '#000'; ctx.lineWidth = 3; ctx.strokeText(nombre(hb.name), x + 8, y - 6);
        ctx.fillStyle = '#fff'; ctx.fillText(nombre(hb.name), x + 8, y - 6);
      }
      ctx.fillStyle = '#ffe68f'; ctx.font = 'bold 22px sans-serif';
      ctx.fillText(az === 0 ? 'De frente' : az === 90 || az === -90 ? 'De lado' : az + '°', i * S + 15, 30);
    });
  }, [data, AZ, S, pose, espanol]);
  await p.waitForTimeout(300); await p.screenshot({path: out}); await b.close();
})();
