import * as THREE from 'three';

/**
 * En la web publicada (GitHub Pages) la app vive en /salon-3d-mejoras/ y no en la raíz.
 * Las rutas que empiezan por "/" (p. ej. "/assets/naranjo/naranjo_atlas.png") se pasan
 * a esa carpeta. En local BASE_URL es "/" y no cambia nada.
 */
export function withBase(url: string): string {
  const base = (import.meta as { env?: { BASE_URL?: string } }).env?.BASE_URL ?? '/';
  if (base === '/' || typeof url !== 'string') return url;
  if (!url.startsWith('/') || url.startsWith('//') || url.startsWith(base) || url.startsWith('/api/')) return url;
  return base + url.slice(1);
}

/** Todos los cargadores de three.js (texturas, imágenes, GLB) usan esta corrección */
export function installBaseUrlModifier(): void {
  THREE.DefaultLoadingManager.setURLModifier((url) => withBase(url));
}
