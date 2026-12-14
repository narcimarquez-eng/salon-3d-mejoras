import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import { fileURLToPath } from 'url';
import { defineConfig } from 'vite';

const currentDir =
  typeof import.meta.dirname !== 'undefined'
    ? import.meta.dirname
    : path.dirname(fileURLToPath(import.meta.url));

function serveLocalPyodidePlugin() {
  const pyodideDir = path.resolve(currentDir, 'node_modules/pyodide');
  const mimeMap: Record<string, string> = {
    '.mjs': 'application/javascript; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.wasm': 'application/wasm',
    '.json': 'application/json; charset=utf-8',
    '.zip': 'application/zip',
    '.whl': 'application/octet-stream',
  };
  return {
    name: 'serve-local-pyodide',
    async configureServer(server: import('vite').ViteDevServer) {
      const fs = await import('node:fs');
      server.middlewares.use((req, res, next) => {
        const cleanUrl = (req.url || '').split('?')[0];
        const marker = '/pyodide/';
        const markerIdx = cleanUrl.indexOf(marker);
        if (markerIdx === -1) {
          next();
          return;
        }
        const rel = decodeURIComponent(cleanUrl.slice(markerIdx + marker.length)).replace(/^\/+/, '');
        if (!rel || rel.includes('..')) {
          next();
          return;
        }
        const target = path.resolve(pyodideDir, rel);
        if (!target.startsWith(pyodideDir) || !fs.existsSync(target) || fs.statSync(target).isDirectory()) {
          next();
          return;
        }
        const ext = path.extname(target).toLowerCase();
        res.setHeader('Content-Type', mimeMap[ext] || 'application/octet-stream');
        res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
        fs.createReadStream(target).pipe(res);
      });
    },
  };
}

export default defineConfig({
  // En GitHub Pages la web está en https://<usuario>.github.io/salon-3d-mejoras/
  base: process.env.GITHUB_ACTIONS === 'true' ? '/salon-3d-mejoras/' : '/',
  plugins: [react(), tailwindcss(), serveLocalPyodidePlugin()],
  optimizeDeps: {
    exclude: ['manifold-3d', 'xatlas-wasm', 'pyodide'],
  },
  resolve: {
    alias: {
      '@': path.resolve(currentDir, '.'),
    },
  },
  server: {
    hmr: process.env.DISABLE_HMR !== 'true',
  },
});
