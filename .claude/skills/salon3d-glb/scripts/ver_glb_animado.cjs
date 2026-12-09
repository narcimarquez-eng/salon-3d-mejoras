// Carga un .glb animado en la app y saca 3 fotogramas de cada animación.
// Uso: CLIPS=Walk,Bite node ver_glb_animado.cjs modelo.glb prefijo
const { chromium } = require('playwright');
const [,, glb, pre] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1500, height: 950 } });
  await p.goto('http://127.0.0.1:5173/?visor-api=1', { waitUntil: 'networkidle' });
  await p.waitForTimeout(2500);
  await p.locator('input[type=file][accept=".glb,.gltf,.py"]').first().setInputFiles(glb);
  await p.waitForTimeout(8000);
  await p.locator('button[title="PBR Físico estándar"]').first().click().catch(() => {});
  await p.locator('button', { hasText: 'Pedestal: ON' }).first().click().catch(()=>{});
  for (const c of (process.env.CLIPS || 'Walk').split(',')) {
    await p.getByRole('button', { name: c, exact: true }).first().dispatchEvent('click').catch(() => console.log('sin boton', c));
    await p.waitForTimeout(600);
    await p.evaluate(() => window.celshadeViewer.frameModel(1.15, [0.9, 0.35, 0.6]));
    for (let i = 0; i < 3; i++) { await p.screenshot({ path: `${pre}_${c}_${i}.png`, clip: { x: 0, y: 50, width: 1050, height: 880 } }); await p.waitForTimeout(400); }
  }
  await b.close();
})().catch(e => { console.error('FALLO', e.message.slice(0, 300)); process.exit(1); });
