// Exporta desde el Wardrobe Studio de Armaduras-glb un personaje sin armadura con solo la capa interna elegida.
// Uso: [CUERPO=hombre] [PELO=corto_guerrero] node cota/exportar_cota.cjs <carpeta aistudio> salida.glb [indice_capa=2] [captura.png]
const http = require('http'), fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const RAIZ = path.resolve(process.argv[2]);
const PAGINA = 'Parametric_Character_Outfitter___Wardrobe_Studio__10__fc55dc6c.html';
const SALIDA = path.resolve(process.argv[3]);
const CAPA = +(process.argv[4] || 2);
const TIPOS = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp' };
const servidor = http.createServer((req, res) => {
  const f = path.join(RAIZ, decodeURIComponent(req.url.split('?')[0]));
  if (!f.startsWith(RAIZ) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { res.writeHead(404); return res.end(); }
  res.writeHead(200, { 'Content-Type': TIPOS[path.extname(f)] || 'application/octet-stream' });
  fs.createReadStream(f).pipe(res);
});
(async () => {
  await new Promise(ok => servidor.listen(0, ok));
  const nav = await chromium.launch();
  const p = await nav.newPage({ viewport: { width: 1400, height: 900 }, acceptDownloads: true });
  const errores = []; p.on('pageerror', e => errores.push(e.message));
  await p.goto(`http://127.0.0.1:${servidor.address().port}/${PAGINA}`, { waitUntil: 'load', timeout: 120000 });
  await p.waitForFunction(() => document.querySelectorAll('#slot-underlayer button').length > 0, null, { timeout: 120000 });
  await p.waitForTimeout(3000);
  // Hombre atlético con el pelo corto (CUERPO y PELO cambian el tipo y el corte)
  await p.evaluate(([tipo, pelo]) => {
    const sel = document.getElementById('human-archetype-select'); sel.value = tipo; sel.dispatchEvent(new Event('change'));
  }, [process.env.CUERPO || 'hombre']);
  await p.waitForTimeout(4000);
  await p.evaluate(pelo => { const b = document.querySelector(`#hair-cut-buttons button[data-cut="${pelo}"]`); if (b) b.click(); }, process.env.PELO || 'corto_guerrero');
  await p.waitForTimeout(3000);
  // Todas las ranuras a «Sin …» (botón 0) y la capa interna a la cota elegida
  const hechas = await p.evaluate((capa) => {
    const r = [];
    document.querySelectorAll('[id^="slot-"]').forEach(c => {
      if (c.tagName === 'SELECT' || c.id === 'slot-weapon') return;
      const bs = c.querySelectorAll('button'); if (!bs.length) return;
      const i = c.id === 'slot-underlayer' ? capa : 0;
      if (bs[i]) { bs[i].click(); r.push(c.id + ':' + i + ' ' + (bs[i].textContent || '').trim().slice(0, 30)); }
    });
    const sin = document.getElementById('btn-unequip-weapon'); if (sin) { sin.click(); r.push('weapon: Sin Arma'); }
    return r;
  }, CAPA);
  console.log(hechas.join('\n'));
  await p.waitForTimeout(3000);
  if (process.argv[5]) await p.screenshot({ path: process.argv[5], clip: { x: 350, y: 60, width: 700, height: 820 } });
  const espera = p.waitForEvent('download', { timeout: 240000 });
  await p.evaluate(() => document.getElementById('btn-export-light-char-glb').click());
  const d = await espera; await d.saveAs(SALIDA);
  console.log('✔', SALIDA, Math.round(fs.statSync(SALIDA).size / 1024) + ' KB');
  if (errores.length) console.log('Errores:\n' + errores.slice(0, 8).join('\n'));
  await nav.close(); servidor.close();
})().catch(e => { console.error(e); process.exit(1); });
