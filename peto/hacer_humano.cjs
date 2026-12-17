// node hacer_humano.cjs salida.glb '{"gender":0.96,...,"rigType":"mixamo"}'
// Genera un humano MakeHuman (MPFB2) con la app salon-3d (window.salon3d.createHuman) y lo exporta
// en GLB modo completo (con esqueleto y animaciones). Necesita vite en marcha.
const { chromium } = require('playwright'); const fs = require('fs');
const [, , salida, params = '{}'] = process.argv;
(async () => {
  const b = await chromium.launch({args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']});
  const p = await b.newPage({viewport: {width: 1280, height: 900}});
  p.on('pageerror', e => console.log('pageerror', String(e)));
  await p.goto('http://127.0.0.1:5173/', {waitUntil: 'domcontentloaded'});
  await p.waitForFunction(() => Boolean(window.salon3d && window.salon3d.createHuman), null, {timeout: 120000});
  const r = await p.evaluate(async prm => {
    const h = await window.salon3d.createHuman(prm);
    const e = await window.salon3d.exportGLB({preset: 'completo'});
    return {h: JSON.stringify(h).slice(0, 600), b64: e.base64, rep: e.report};
  }, JSON.parse(params));
  fs.writeFileSync(salida, Buffer.from(r.b64, 'base64'));
  console.log(r.h); console.log(JSON.stringify(r.rep).slice(0, 800));
  await b.close();
})();
