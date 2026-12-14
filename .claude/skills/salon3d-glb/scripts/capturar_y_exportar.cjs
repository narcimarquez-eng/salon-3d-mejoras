// Ejecuta un script Python de salon-3d en la app, captura vistas y (opcional) exporta el GLB Completo.
//
// Uso:
//   node capturar_y_exportar.cjs <script.py> <prefijo_salida> [<salida.glb>]
//
// Necesita el servidor de desarrollo en http://127.0.0.1:5173 (o la variable URL).
// ANIMAR=cuadrupedo (o humanoide) pone esqueleto y animaciones antes de exportar.
// Guarda <prefijo>_overview.png (3/4), _front.png (desde -Y del script), _side.png (desde +X) y _top.png.
//
// Vistas propias en metros del script (opcional):
//   REFS='[{"nombre":"MT_G0_F0_Pilar_0","pos":[5.7,-5.49,3.7]},{"nombre":"MT_G10_F0_Pilar_3","pos":[200.9,5.49,3.7]}]'
//   VISTAS='[{"nombre":"lateral","pos":[55,-48,9],"target":[80,0,6]}]'
// REFS son dos piezas del script cuyo centro conoces (nombre exacto o prefijo y su posición
// x, y, z del script, con Z hacia arriba). Deben estar separadas en X. Con ellas se calcula la
// escala que aplica la app y cada vista coloca la cámara en "pos" mirando a "target".
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const [, , scriptPath, prefijo, glbOut] = process.argv;
if (!scriptPath || !prefijo) {
  console.error('Uso: node capturar_y_exportar.cjs <script.py> <prefijo_salida> [<salida.glb>]');
  process.exit(2);
}
const URL = process.env.URL || 'http://127.0.0.1:5173/?visor-api=1';

function mapQualityToPreset(raw) {
  const k = String(raw || 'Completo').trim().toLowerCase();
  if (k === 'juego' || k === 'game') return 'juego';
  if (k === 'high') return 'high';
  if (k === 'medium') return 'medium';
  if (k === 'low') return 'low';
  if (k === 'minimum') return 'minimum';
  return 'completo';
}

function writeDataUrl(dataUrl, outPath) {
  const idx = dataUrl.indexOf(',');
  const b64 = idx >= 0 ? dataUrl.slice(idx + 1) : dataUrl;
  fs.writeFileSync(outPath, Buffer.from(b64, 'base64'));
}

(async () => {
  const launchOpts = {
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  };
  let browser;
  try {
    browser = await chromium.launch(launchOpts);
  } catch (e) {
    if (fs.existsSync('/usr/bin/google-chrome')) {
      browser = await chromium.launch({ ...launchOpts, executablePath: '/usr/bin/google-chrome' });
    } else {
      throw e;
    }
  }
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 }, acceptDownloads: true });
  const pageErrors = [];
  page.on('pageerror', (e) => pageErrors.push(e.message));
  await page.goto(URL, { waitUntil: 'networkidle' });
  await page.waitForTimeout(800);

  const hasSalonApi = await page.evaluate(() => Boolean(window.salon3d && window.salon3d.runScript));
  const scriptCode = fs.readFileSync(scriptPath, 'utf8');
  const t0 = Date.now();

  if (hasSalonApi) {
    const modelName = path.basename(scriptPath, path.extname(scriptPath));
    const runRes = await page.evaluate(
      async ({ code, label, modelName }) => {
        return await window.salon3d.runScript(code, {
          label,
          modelName,
          frame: true,
          syncEditor: false,
        });
      },
      { code: scriptCode, label: path.basename(scriptPath), modelName }
    );

    const fallo = runRes.success ? '' : `${runRes.error || 'Error'} (Línea ${runRes.errorLine || '?'})`;
    const totals = runRes.scene?.totals || { tris: 0, verts: 0, triangles: 0, vertices: 0 };
    const tris = totals.triangles ?? totals.tris ?? 0;
    const verts = totals.vertices ?? totals.verts ?? 0;
    console.log(
      `ERROR: ${fallo || 'ninguno'} | ${tris} Tris | ${verts} Verts | ${Math.round((Date.now() - t0) / 1000)} s | errores de página: ${JSON.stringify(pageErrors.slice(0, 3))}`
    );

    if (process.env.LIMPIA !== '0') {
      await page.evaluate(() => {
        window.salon3d.setRenderOptions({
          shadingMode: 'pbr',
          pedestal: false,
          outline: false,
          sidebarCollapsed: true,
        });
      });
    }

    const margin = Number(process.env.MARGEN || 1.05);
    const dirs = {
      overview: [0.75, 0.4, 1],
      front: [0, 0.08, 1],
      side: [1, 0.08, 0],
      back: [-0.7, 0.4, -1],
      top: [0, 1, 0.02],
    };
    const specs = Object.entries(dirs).map(([name, dir]) => ({ name, dir, margin }));

    for (const v of JSON.parse(process.env.RELATIVAS || '[]')) {
      specs.push({
        name: v.nombre,
        relativePos: v.pos,
        relativeTarget: v.target,
      });
    }
    for (const v of JSON.parse(process.env.CAMARAS || '[]')) {
      specs.push({
        name: v.nombre,
        pos: v.pos,
        target: v.target,
      });
    }

    const refs = JSON.parse(process.env.REFS || '[]');
    const vistas = JSON.parse(process.env.VISTAS || '[]');
    if (vistas.length) {
      if (refs.length < 2) throw new Error('VISTAS necesita REFS con dos piezas de referencia');
      const a = await page.evaluate((n) => window.celshadeViewer.worldPosOf(n), refs[0].nombre);
      const c = await page.evaluate((n) => window.celshadeViewer.worldPosOf(n), refs[1].nombre);
      if (!a || !c) throw new Error(`No encuentro las piezas de referencia: ${refs[0].nombre} / ${refs[1].nombre}`);
      const A = refs[0].pos;
      const C = refs[1].pos;
      const k = (c[0] - a[0]) / (C[0] - A[0]);
      const conv = (q) => [a[0] + k * (q[0] - A[0]), a[1] + k * (q[2] - A[2]), a[2] - k * (q[1] - A[1])];
      for (const v of vistas) {
        specs.push({
          name: v.nombre,
          pos: conv(v.pos),
          target: conv(v.target),
        });
      }
    }

    const rendered = await page.evaluate((viewSpecs) => window.salon3d.renderViews(viewSpecs), specs);
    for (const item of rendered) {
      writeDataUrl(item.dataUrl, `${prefijo}_${item.name}.png`);
    }

    if (process.env.ANIMAR) {
      const animType = process.env.ANIMAR === 'humanoide' ? 'humanoid' : 'quadruped';
      const animRes = await page.evaluate(
        async (t) => await window.salon3d.animate(t),
        animType
      );
      console.log(`Animar: ${animRes.boneCount} huesos, ${(animRes.clipNames || []).join(', ')}`);
    }

    if (glbOut) {
      const preset = mapQualityToPreset(process.env.CALIDAD || 'Completo');
      const exp = await page.evaluate(
        async ({ preset, modelName }) => await window.salon3d.exportGLB({ preset, modelName }),
        { preset, modelName }
      );
      fs.writeFileSync(glbOut, Buffer.from(exp.base64, 'base64'));
      console.log(`GLB guardado en ${glbOut} (${(exp.byteLength / 1024).toFixed(1)} KB)`);
    }

    await browser.close();
    return;
  }

  // Camino heredado de respaldo si la app no expone window.salon3d
  await page.waitForTimeout(1700);
  await page.getByText('Blender Python', { exact: true }).first().click().catch(() => {});
  await page.waitForTimeout(400);
  await page.getByText('Estudio Completo', { exact: true }).first().click();
  await page.waitForTimeout(900);
  await page.locator('textarea[placeholder^="# Pega aquí"]').fill(scriptCode, { timeout: Number(process.env.TIEMPO_PEGAR || 240000) });
  await page.getByRole('button', { name: /Ejecutar y Ver en 3D/ }).first().click({ timeout: Number(process.env.TIEMPO_PEGAR || 240000) });
  await page.waitForFunction(() => /Tris|triángulos/.test(document.body.innerText), null, { timeout: 300000 }).catch(() => {});
  await page.waitForTimeout(8000);
  const body = await page.locator('body').innerText();
  const fallo = (body.match(/Fallo en Línea \d+[^\n]*|SyntaxError[^\n]{0,160}|Por qué falla:[^\n]{0,200}/g) || []).slice(0, 2).join(' || ');
  const verObjeto = page.locator('button', { hasText: 'Ver Objeto en 3D' }).first();
  if (await verObjeto.count()) {
    await verObjeto.click();
  } else {
    await page.keyboard.press('Escape');
  }
  await page.waitForTimeout(800);
  if (await page.locator('button', { hasText: 'Ejes Visibles' }).count()) {
    await page.locator('button', { hasText: 'Ejes Visibles' }).first().click();
    await page.waitForTimeout(400);
  }
  const etiqueta = await page.locator('text=/Tris|triángulos/').first().innerText().catch(() => '');
  console.log(`ERROR: ${fallo || 'ninguno'} | ${etiqueta.slice(0, 80)} | ${Math.round((Date.now() - t0) / 1000)} s | errores de página: ${JSON.stringify(pageErrors.slice(0, 3))}`);

  if (process.env.LIMPIA !== '0') {
    await page.locator('button[title="PBR Físico estándar"]').first().click().catch(() => {});
    await page.waitForTimeout(300);
    const pedestal = page.locator('button', { hasText: 'Pedestal: ON' }).first();
    if (await pedestal.count()) await pedestal.click().catch(() => {});
    await page.waitForTimeout(600);
  }

  await page.locator('button[title="Restablecer Cámara"]').first().click().catch(() => {});
  await page.waitForTimeout(600);
  const zoom = Number(process.env.ZOOM ?? 3);
  await page.mouse.move(500, 500);
  for (let i = 0; i < zoom; i++) {
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(120);
  }
  await page.waitForTimeout(800);
  const vistaBoton = async (archivo, titulo) => {
    await page.mouse.move(1300, 120);
    if (titulo) {
      await page.locator(`button[title="${titulo}"]`).first().dispatchEvent("click", undefined, { timeout: 5000 }).catch(() => console.log(`Aviso: no se pudo pulsar ${titulo}`));
    }
    const vz = Number(process.env.VISTA_ZOOM ?? 0);
    if (vz > 0) {
      await page.mouse.move(500, 500);
      for (let i = 0; i < vz; i++) {
        await page.mouse.wheel(0, 400);
        await page.waitForTimeout(120);
      }
    }
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${prefijo}_${archivo}.png` });
  };
  const hayApi = await page.evaluate(() => Boolean(window.celshadeViewer && window.celshadeViewer.frameModel));
  if (hayApi) {
    const dirs = { overview: [0.75, 0.4, 1], front: [0, 0.08, 1], side: [1, 0.08, 0], back: [-0.7, 0.4, -1], top: [0, 1, 0.02] };
    for (const [archivo, dir] of Object.entries(dirs)) {
      await page.evaluate(([d, m]) => window.celshadeViewer.frameModel(m, d), [dir, Number(process.env.MARGEN || 1.05)]);
      await page.mouse.move(1300, 120);
      await page.waitForTimeout(2500);
      await page.screenshot({ path: `${prefijo}_${archivo}.png` });
    }
  } else {
    await page.locator('button[title="Restablecer Cámara"]').first().click().catch(() => {});
    await vistaBoton('overview', null);
    await vistaBoton('front', 'Vista Frente');
    await vistaBoton('side', 'Vista Perfil');
    await vistaBoton('back', 'Vista Espalda');
  }
  for (const v of JSON.parse(process.env.RELATIVAS || '[]')) {
    const caja = await page.evaluate(() => window.celshadeViewer.worldBox());
    const enCaja = (f) => f.map((k, i) => caja.min[i] + k * (caja.max[i] - caja.min[i]));
    await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [enCaja(v.pos), enCaja(v.target)]);
    await page.mouse.move(1300, 120);
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
  }
  for (const v of JSON.parse(process.env.CAMARAS || '[]')) {
    await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [v.pos, v.target]);
    await page.mouse.move(1300, 120);
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
  }

  const refs = JSON.parse(process.env.REFS || '[]');
  const vistas = JSON.parse(process.env.VISTAS || '[]');
  if (vistas.length && !hayApi) {
    console.log('Aviso: VISTAS necesita window.celshadeViewer (?visor-api=1); se omiten.');
  }
  if (vistas.length && hayApi) {
    if (refs.length < 2) throw new Error('VISTAS necesita REFS con dos piezas de referencia');
    const a = await page.evaluate((n) => window.celshadeViewer.worldPosOf(n), refs[0].nombre);
    const c = await page.evaluate((n) => window.celshadeViewer.worldPosOf(n), refs[1].nombre);
    if (!a || !c) throw new Error(`No encuentro las piezas de referencia: ${refs[0].nombre} / ${refs[1].nombre}`);
    const A = refs[0].pos, C = refs[1].pos;
    const k = (c[0] - a[0]) / (C[0] - A[0]);
    const conv = (q) => [a[0] + k * (q[0] - A[0]), a[1] + k * (q[2] - A[2]), a[2] - k * (q[1] - A[1])];
    for (const v of vistas) {
      await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [conv(v.pos), conv(v.target)]);
      await page.mouse.move(1300, 120);
      await page.waitForTimeout(3500);
      await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
    }
  }

  if (process.env.ANIMAR) {
    const id = process.env.ANIMAR === 'humanoide' ? 'animar-humanoide-py' : 'animar-cuadrupedo-py';
    await page.getByTestId(id).first().dispatchEvent('click');
    await page.waitForTimeout(3000);
    await page.waitForFunction((t) => { const b = document.querySelector(`[data-testid="${t}"]`); return b && !b.disabled && !/\.\.\./.test(b.textContent || ''); }, id, { timeout: 300000 }).catch(() => {});
    await page.waitForTimeout(1500);
    const info = ((await page.locator('body').innerText()).match(/Animado: [^\n]*/) || [''])[0];
    console.log('Animar:', info.slice(0, 220));
  }

  if (glbOut) {
    const descarga = page.waitForEvent('download', { timeout: 300000 });
    if (process.env.ANIMAR) {
      await page.locator('button[title^="Exportar modelo actual a archivo .GLB"]').first().dispatchEvent('click');
    } else {
      await page.getByRole('button', { name: process.env.CALIDAD || 'Completo', exact: true }).first().dispatchEvent('click');
    }
    await (await descarga).saveAs(glbOut);
    console.log(`GLB guardado en ${glbOut}`);
  }
  await browser.close();
})().catch((e) => {
  console.error('FALLÓ', e.message.slice(0, 400));
  process.exit(1);
});
