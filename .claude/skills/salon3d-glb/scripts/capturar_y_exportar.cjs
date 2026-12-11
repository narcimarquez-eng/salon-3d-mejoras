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

const [, , scriptPath, prefijo, glbOut] = process.argv;
if (!scriptPath || !prefijo) {
  console.error('Uso: node capturar_y_exportar.cjs <script.py> <prefijo_salida> [<salida.glb>]');
  process.exit(2);
}
const URL = process.env.URL || 'http://127.0.0.1:5173/?visor-api=1';

(async () => {
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 }, acceptDownloads: true });
  const pageErrors = [];
  page.on('pageerror', (e) => pageErrors.push(e.message));
  await page.goto(URL, { waitUntil: 'networkidle' });
  await page.waitForTimeout(2500);

  // Pegar y ejecutar el script en el estudio Python
  // La app actual: pestaña "Blender Python" y botón "Estudio Completo" (el texto antiguo ya no existe)
  await page.getByText('Blender Python', { exact: true }).first().click().catch(() => {});
  await page.waitForTimeout(400);
  await page.getByText('Estudio Completo', { exact: true }).first().click();
  await page.waitForTimeout(900);
  await page.locator('textarea[placeholder^="# Pega aquí"]').fill(fs.readFileSync(scriptPath, 'utf8'), { timeout: Number(process.env.TIEMPO_PEGAR || 240000) });
  const t0 = Date.now();
  await page.getByRole('button', { name: /Ejecutar y Ver en 3D/ }).first().click({ timeout: Number(process.env.TIEMPO_PEGAR || 240000) });
  await page.waitForFunction(() => /Tris|triángulos/.test(document.body.innerText), null, { timeout: 300000 }).catch(() => {});
  await page.waitForTimeout(8000);
  const body = await page.locator('body').innerText();
  const fallo = (body.match(/Fallo en Línea \d+[^\n]*|SyntaxError[^\n]{0,160}|Por qué falla:[^\n]{0,200}/g) || []).slice(0, 2).join(' || ');
  // Cerrar siempre el estudio Python: la app ya no muestra el texto "Consola Python de Blender"
  // y, si el editor queda abierto, tapa la vista del modelo en todas las capturas.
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

  // Vista limpia para revisar el modelo: sombreado PBR y sin pedestal (el contorno ya viene apagado
  // por defecto en la app). El GLB exportado no lleva nada de esto. LIMPIA=0 no toca nada.
  if (process.env.LIMPIA !== '0') {
    await page.locator('button[title="PBR Físico estándar"]').first().click().catch(() => {});
    await page.waitForTimeout(300);
    const pedestal = page.locator('button', { hasText: 'Pedestal: ON' }).first();
    if (await pedestal.count()) await pedestal.click().catch(() => {});
    await page.waitForTimeout(600);
  }

  // Encuadrar el modelo: "Restablecer Cámara" mira al modelo que hay en escena (no a un punto fijo).
  // Después se aleja la cámara un poco para que quepa entero con margen.
  // ZOOM = número de pasos de rueda para alejar tras el Restablecer (por defecto 3; 0 para no alejar).
  await page.locator('button[title="Restablecer Cámara"]').first().click().catch(() => {});
  await page.waitForTimeout(600);
  const zoom = Number(process.env.ZOOM ?? 3);
  await page.mouse.move(500, 500);
  for (let i = 0; i < zoom; i++) {
    await page.mouse.wheel(0, 400);
    await page.waitForTimeout(120);
  }
  await page.waitForTimeout(800);
  // Vistas de la app: los botones Frente / Perfil / Espalda (title "Vista ...") de la barra superior.
  // Cada una encuadra el modelo de nuevo; la vista general (3/4) es la del Restablecer + zoom.
  const vistaBoton = async (archivo, titulo) => {
    await page.mouse.move(1300, 120);
    if (titulo) {
      await page.locator(`button[title="${titulo}"]`).first().dispatchEvent("click", undefined, { timeout: 5000 }).catch(() => console.log(`Aviso: no se pudo pulsar ${titulo}`));
    }
    // Los botones de vista ponen la cámara a distancia fija (3,8 u): alejar DESPUÉS de elegirla
    // (VISTA_ZOOM pasos de rueda; útil para modelos en metros reales de más de 2–3 m).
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
    // Encuadre automático al modelo entero, sea cual sea su tamaño (la app no reescala modelos de 0,08–35 m)
    // Direcciones en la escena de la app (Y arriba): frente = -Y del script = +Z de la escena.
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
  // Vistas relativas a la caja del modelo (sirven aunque la app reescale el modelo): cada número es la
  // fracción de la caja en ese eje de la escena (x, y arriba, z hacia la cámara de frente; 0 = mínimo, 1 = máximo).
  // RELATIVAS='[{"nombre":"abajo","pos":[1.3,0.04,1.4],"target":[0.5,0.45,0.5]}]'
  for (const v of JSON.parse(process.env.RELATIVAS || '[]')) {
    const caja = await page.evaluate(() => window.celshadeViewer.worldBox());
    const enCaja = (f) => f.map((k, i) => caja.min[i] + k * (caja.max[i] - caja.min[i]));
    await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [enCaja(v.pos), enCaja(v.target)]);
    await page.mouse.move(1300, 120);
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
  }
  // Vistas libres en coordenadas de la escena de la app: CAMARAS='[{"nombre":"abajo","pos":[x,y,z],"target":[x,y,z]}]'
  for (const v of JSON.parse(process.env.CAMARAS || '[]')) {
    await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [v.pos, v.target]);
    await page.mouse.move(1300, 120);
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
  }

  // Vistas propias en metros del script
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
    const k = (c[0] - a[0]) / (C[0] - A[0]); // la escena de la app: x = x, y = z del script, z = -y
    const conv = (q) => [a[0] + k * (q[0] - A[0]), a[1] + k * (q[2] - A[2]), a[2] - k * (q[1] - A[1])];
    for (const v of vistas) {
      await page.evaluate(([p, t]) => window.celshadeViewer.setCameraPose(p, t), [conv(v.pos), conv(v.target)]);
      await page.mouse.move(1300, 120);
      await page.waitForTimeout(3500);
      await page.screenshot({ path: `${prefijo}_${v.nombre}.png` });
    }
  }

  // ANIMAR=cuadrupedo|humanoide: pulsa "Animar" (esqueleto y animaciones automáticos) antes de exportar
  if (process.env.ANIMAR) {
    const id = process.env.ANIMAR === 'humanoide' ? 'animar-humanoide-py' : 'animar-cuadrupedo-py';
    await page.getByTestId(id).first().dispatchEvent('click');
    await page.waitForTimeout(3000);
    await page.waitForFunction((t) => { const b = document.querySelector(`[data-testid="${t}"]`); return b && !b.disabled && !/\.\.\./.test(b.textContent || ''); }, id, { timeout: 300000 }).catch(() => {});
    await page.waitForTimeout(1500);
    const info = ((await page.locator('body').innerText()).match(/Animado: [^\n]*/) || [''])[0];
    console.log('Animar:', info.slice(0, 220));
  }

  // Exportar el GLB en modo Completo
  if (glbOut) {
    // Botón "Completo" del panel de exportación (bajar escena actual en .GLB)
    const descarga = page.waitForEvent('download', { timeout: 300000 });
    if (process.env.ANIMAR) {
      // Tras animar, la app pasa a otra pestaña: se baja con el botón "Bajar GLB" de la barra superior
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
