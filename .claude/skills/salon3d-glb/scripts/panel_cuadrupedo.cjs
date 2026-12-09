// Mete una hoja de vistas en el panel "Humano desde imágenes" con Cuadrúpedo, saca 5 vistas encuadradas
// (lado, tres4, frente, atras, arriba) y, con un tercer argumento, baja el .glb del panel.
// Uso: node panel_cuadrupedo.cjs hoja.png prefijo [salida.glb]
//   FILAS=160 (filas de malla), CABEZA="Al principio", UNPERFIL=1, TIER=high|medium|low|minimum
//   (sin TIER, Completo; los niveles bajan también la textura: mejor Completo + aligerar_animado.mjs)
const { chromium } = require('playwright');
const [,, hoja, pre, glb] = process.argv;
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: 1600, height: 1000 }, acceptDownloads: true });
  await p.goto('http://127.0.0.1:5173/?visor-api=1', { waitUntil: 'load' });
  await p.waitForSelector('canvas', { timeout: 60000 }); await p.waitForTimeout(2500);
  await p.getByText('Humano (Fotos)').first().click().catch(()=>{});
  await p.waitForTimeout(800);
  const panel = p.getByTestId('human-panel'); await panel.waitFor({ timeout: 30000 });
  const esperar = async () => { await p.waitForTimeout(4000); await p.waitForFunction(() => { const b=[...document.querySelectorAll('button')].find(x=>x.innerText.includes('Crear personaje 3D')); const e=document.querySelector('button[title^="Exporta el personaje al 100"]'); return b && !b.disabled && (!e || !e.disabled); }, null, { timeout: 900000, polling: 1000 }); await p.waitForTimeout(3000); };
  await p.getByTestId('all-in-one-file-input').setInputFiles(hoja);
  await esperar();
  await panel.getByRole('button', { name: 'Cuadrúpedo', exact: true }).click();
  await esperar();
  const botas = panel.locator('label', { hasText: 'Botas' }).locator('input'); if (await botas.isChecked().catch(()=>false)) { await botas.uncheck(); await esperar(); }
  if (process.env.CABEZA) { await panel.getByRole('button', { name: process.env.CABEZA }).first().click(); await esperar(); }
  if (process.env.UNPERFIL) { await panel.locator('label', { hasText: 'Usar solo un perfil' }).locator('input').check(); await esperar(); }
  if (process.env.FILAS) { await panel.getByRole('button', { name: process.env.FILAS, exact: true }).first().click(); await esperar(); }
  const txt = await panel.innerText();
  console.log((txt.match(/[^\n]*(triáng|hueso|Patas en)[^\n]*/gi) || []).slice(0, 6).join('\n'));
  await p.locator('button', { hasText: 'Pedestal: ON' }).first().click().catch(()=>{});
  for (const [n, d] of [['lado',[1,0.2,0]],['tres4',[0.8,0.5,0.8]],['frente',[0,0.15,1]],['atras',[-0.6,0.5,-1]],['arriba',[0.01,1,0]]]) {
    await p.evaluate(([d]) => window.celshadeViewer.frameModel(1.1, d), [d]);
    await p.waitForTimeout(1200);
    await p.screenshot({ path: `${pre}_${n}.png`, clip: { x: 0, y: 50, width: 1160, height: 940 } });
  }
  if (glb) {
    await p.evaluate(() => { const o = URL.createObjectURL; URL.createObjectURL = (b) => { if (b && b.type === 'model/gltf-binary') window.__glb = b; return o(b); }; });
    const sel = process.env.TIER ? `button[title^="Descargar personaje en nivel ${process.env.TIER.toUpperCase()}"]` : 'button[title^="Exporta el personaje al 100"]';
    const btn = p.locator(sel).first();
    await btn.scrollIntoViewIfNeeded(); await btn.click({ timeout: 600000 });
    await p.waitForFunction(() => !!window.__glb, null, { timeout: 600000 }).catch(e => console.log('sin glb', e.message.slice(0,80)));
    const b64 = await p.evaluate(async () => { if (!window.__glb) return ''; const a = new Uint8Array(await window.__glb.arrayBuffer()); let s=''; for (let i=0;i<a.length;i+=32768) s+=String.fromCharCode.apply(null,a.subarray(i,i+32768)); return btoa(s); });
    if (b64) { require('fs').writeFileSync(glb, Buffer.from(b64, 'base64')); console.log('GLB', glb); }
  }
  await b.close();
})().catch(e => { console.error('FALLO', e.message.slice(0, 300)); process.exit(1); });
