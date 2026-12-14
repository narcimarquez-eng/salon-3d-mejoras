import * as THREE from 'three';
import bpyShimSource from './pyodideBpyShim.py?raw';
import {
  buildSceneFromPyodidePayload,
  type MaterialSetupCallback,
  type PyodideSceneMeta,
} from './sceneBuilder';
import type { BlenderExecutionCallbacks, ScriptExecutionResult } from './blenderPythonEngine';

export type BpyRuntimeMode = 'auto' | 'transpiler' | 'pyodide';

const PYODIDE_CDN_BASE = 'https://cdn.jsdelivr.net/pyodide/v0.29.5/full/';

interface LoadedPyodideRuntime {
  pyodide: any;
  indexURL: string;
  salonMod: any;
}

let runtimePromise: Promise<LoadedPyodideRuntime> | null = null;

/**
 * Determina si un script Python requiere o se beneficia del runtime CPython real (Pyodide + NumPy)
 * frente al transpilador rápido en JavaScript.
 */
export function shouldPreferPyodide(code: string): boolean {
  if (!code) return false;
  if (/^\s*#\s*RUNTIME\s*:\s*TRANSPILER\b/im.test(code)) return false;
  if (/^\s*#\s*RUNTIME\s*:\s*PYODIDE\b/im.test(code)) return true;

  const patterns: RegExp[] = [
    /(?:^|\n)\s*(?:import|from)\s+numpy\b/,
    /(?:^|\n)\s*(?:import|from)\s+scipy\b/,
    /(?:^|\n)\s*(?:import|from)\s+salon\b/,
    /\bsalon\.[a-zA-Z_]/,
    /(?:^|\n)\s*class\s+[A-Za-z_]\w*\s*[:(]/,
    /\blambda\b/,
    /\byield\b/,
    /(?:^|\n)\s*try\s*:/,
    /(?:^|\n)\s*@[A-Za-z_]/,
    /\bedit_bones\b/,
    /\bvertex_groups\b/,
    /\barmatures\.new\b/,
    /type\s*=\s*['"]BOOLEAN['"]/i,
  ];

  return patterns.some((re) => re.test(code));
}

async function resolvePyodideBaseUrl(): Promise<string> {
  if (typeof window === 'undefined') return PYODIDE_CDN_BASE;
  const baseEnv = import.meta.env?.BASE_URL || '/';
  const normalizedBase = baseEnv.endsWith('/') ? baseEnv : `${baseEnv}/`;
  const localBase = `${window.location.origin}${normalizedBase}pyodide/`;
  try {
    const resp = await fetch(`${localBase}pyodide-lock.json`, { method: 'GET' });
    const ct = resp.headers.get('content-type') || '';
    if (resp.ok && ct.toLowerCase().includes('json')) {
      return localBase;
    }
  } catch {
    /* Fallback to jsDelivr CDN (e.g. GitHub Pages) */
  }
  return PYODIDE_CDN_BASE;
}

async function getPyodideRuntime(): Promise<LoadedPyodideRuntime> {
  if (!runtimePromise) {
    runtimePromise = (async () => {
      const indexURL = await resolvePyodideBaseUrl();
      const moduleUrl = `${indexURL}pyodide.mjs`;
      const mod = await import(/* @vite-ignore */ moduleUrl);
      const loadFn = mod.loadPyodide || (globalThis as any).loadPyodide;
      if (typeof loadFn !== 'function') {
        throw new Error(`loadPyodide no disponible desde ${moduleUrl}`);
      }
      const pyodide = await loadFn({
        indexURL,
        packageBaseUrl: PYODIDE_CDN_BASE,
      });
      await pyodide.runPythonAsync(bpyShimSource);
      const salonMod = pyodide.pyimport('salon');
      return { pyodide, indexURL, salonMod };
    })().catch((err) => {
      runtimePromise = null;
      throw err;
    });
  }
  return runtimePromise;
}

function parsePythonTraceback(err: unknown, sourceCode: string): {
  shortSummary: string;
  errorLine?: number;
  errorSourceCode?: string;
  errorReason: string;
} {
  const msg = err instanceof Error ? err.message : String(err);
  const lines = msg.split(/\r?\n/);
  const srcLines = sourceCode.split(/\r?\n/);

  let errorLine: number | undefined;
  const lineMatches = [...msg.matchAll(/File\s+["'](?:salon_script\.py|<exec>|<string>)["'],\s*line\s+(\d+)/g)];
  if (lineMatches.length > 0) {
    const last = lineMatches[lineMatches.length - 1];
    errorLine = Number(last[1]);
  }

  let errorReason = lines.filter((l) => l.trim().length > 0).slice(-1)[0] || msg;
  if (errorReason.startsWith('PythonError:')) {
    errorReason = errorReason.replace(/^PythonError:\s*/, '');
  }

  const errorSourceCode =
    errorLine && errorLine >= 1 && errorLine <= srcLines.length
      ? srcLines[errorLine - 1]
      : undefined;

  const shortSummary = errorLine
    ? `Error Python en línea ${errorLine}: ${errorReason}`
    : `Error Python (Pyodide): ${errorReason}`;

  return { shortSummary, errorLine, errorSourceCode, errorReason };
}

function isZUpScriptHeuristic(code: string): boolean {
  if (/#\s*COORD_MODE\s*:\s*Z_UP/i.test(code)) return true;
  if (/#\s*COORD_MODE\s*:\s*Y_UP/i.test(code)) return false;
  return true;
}

export async function executeWithPyodide(
  code: string,
  modelWrapper: THREE.Group,
  options: {
    coordinateMode?: 'auto' | 'blender_z_up' | 'studio_y_up';
    callbacks?: BlenderExecutionCallbacks;
    applyMaterial?: MaterialSetupCallback;
    clearAnimations?: () => void;
    finalizeBlenderRun?: (autoScaleFactor: number) => void;
    prepareNormals?: (mesh: THREE.Mesh) => void;
  } = {}
): Promise<ScriptExecutionResult> {
  const startTime = performance.now();
  const logs: string[] = [];

  const isZUp =
    options.coordinateMode === 'blender_z_up'
      ? true
      : options.coordinateMode === 'studio_y_up'
      ? false
      : isZUpScriptHeuristic(code);

  logs.push(
    `CPython Pyodide Runtime [${
      isZUp ? 'Blender Z-Up → Three Y-Up' : 'Estudio Nativo Y-Up'
    }]`
  );

  let pyodide: any = null;
  let userGlobals: any = null;
  let exportProxy: any = null;
  let buffersDictProxy: any = null;

  try {
    const rt = await getPyodideRuntime();
    pyodide = rt.pyodide;
    logs.push(`Pyodide inicializado (${rt.indexURL.startsWith('http') ? 'CDN jsDelivr' : 'servidor local /pyodide'}).`);

    // Cargar NumPy / paquetes necesarios bajo demanda
    const needsNumpy =
      /\bnumpy\b|\bsalon\.scalar_field|\bsalon\.sdf/i.test(code);
    if (needsNumpy) {
      await pyodide.loadPackage(['numpy']);
    }
    try {
      await pyodide.loadPackagesFromImports(code);
    } catch (pkgErr) {
      logs.push(`[Aviso paquetes]: ${pkgErr instanceof Error ? pkgErr.message : String(pkgErr)}`);
    }

    pyodide.setStdout({
      batched: (text: string) => {
        if (text.trim()) logs.push(text);
      },
    });
    pyodide.setStderr({
      batched: (text: string) => {
        if (text.trim()) logs.push(`[stderr] ${text}`);
      },
    });

    rt.salonMod._reset_scene();
    userGlobals = pyodide.toPy({});
    await pyodide.runPythonAsync(code, {
      globals: userGlobals,
      filename: 'salon_script.py',
    });

    exportProxy = rt.salonMod._export_scene();
    const metaJson = exportProxy.get(0) as string;
    buffersDictProxy = exportProxy.get(1);
    const meta = JSON.parse(metaJson) as PyodideSceneMeta;

    const buffers = new Map<string, Uint8Array>();
    if (buffersDictProxy) {
      const keysProxy = buffersDictProxy.keys();
      for (const k of keysProxy) {
        const valProxy = buffersDictProxy.get(k);
        if (valProxy && typeof valProxy.toJs === 'function') {
          const u8 = valProxy.toJs({ create_proxies: false }) as Uint8Array;
          buffers.set(String(k), u8);
          if (typeof valProxy.destroy === 'function') valProxy.destroy();
        } else if (valProxy instanceof Uint8Array) {
          buffers.set(String(k), valProxy);
        }
      }
      if (typeof keysProxy.destroy === 'function') keysProxy.destroy();
    }

    // Preparar rootGroup idéntico al transpilador clásico (`position.set(0, -1.35, 0)`)
    let rootGroup = modelWrapper.children.find(
      (c) => (c as THREE.Group).isGroup && !(c as THREE.Mesh).isMesh
    ) as THREE.Group | undefined;
    if (!rootGroup) {
      rootGroup = new THREE.Group();
      rootGroup.name = 'Blender_Scene_Root';
      rootGroup.position.set(0, -1.35, 0);
      while (modelWrapper.children.length > 0) {
        const child = modelWrapper.children[0];
        modelWrapper.remove(child);
        rootGroup.add(child);
      }
      modelWrapper.add(rootGroup);
    }

    const isExplicitAppend =
      /#\s*MODE\s*:\s*APPEND/i.test(code) ||
      code.includes('AÑADIR NUEVOS OBJETOS AL MODELO ACTUAL');

    if (!isExplicitAppend) {
      const prev = [...rootGroup.children];
      for (const child of prev) {
        child.traverse((c) => {
          if ((c as THREE.Mesh).isMesh) {
            (c as THREE.Mesh).geometry?.dispose();
          }
        });
        rootGroup.remove(child);
      }
      rootGroup.name = 'Blender_Scene_Root';
      rootGroup.scale.setScalar(1);
      rootGroup.position.set(0, -1.35, 0);
      rootGroup.rotation.set(0, 0, 0);
      options.clearAnimations?.();
    }

    const built = await buildSceneFromPyodidePayload(meta, buffers, rootGroup, {
      isZUp,
      applyMaterial: options.applyMaterial,
      onRenderEngine: (eng) => options.callbacks?.onRenderEngineChange?.(eng),
      onEnvSettings: (env) => {
        if (!options.callbacks?.onRenderSettingsChange) return;
        const patch: any = {};
        if (env.preset) patch.envPreset = env.preset;
        if (env.envIntensity !== null && env.envIntensity !== undefined) {
          patch.eeveeEnvIntensity = env.envIntensity;
        }
        if (env.lightIntensity !== null && env.lightIntensity !== undefined) {
          patch.lightIntensity = env.lightIntensity;
        }
        if (env.lightAngle !== null && env.lightAngle !== undefined) {
          patch.lightAngle = env.lightAngle;
        }
        if (Object.keys(patch).length > 0) {
          options.callbacks.onRenderSettingsChange(patch);
        }
        if (env.shading === 'cel' || env.shading === 'eevee' || env.shading === 'matcap' || env.shading === 'normals' || env.shading === 'pbr') {
          options.callbacks.onRenderEngineChange?.(env.shading === 'pbr' ? 'eevee' : env.shading);
        }
      },
    });

    logs.push(...built.logs);

    if (options.prepareNormals) {
      rootGroup.traverse((c) => {
        if ((c as THREE.Mesh).isMesh && !c.userData?.isOutlineMesh) {
          options.prepareNormals!(c as THREE.Mesh);
        }
      });
    }

    options.finalizeBlenderRun?.(1);

    const execMs = Math.round(performance.now() - startTime);
    logs.push(
      `>>> Ejecución CPython (Pyodide) completada en ${execMs} ms (${built.objectsCreated} objetos, ${built.verticesTotal} vértices).`
    );

    return {
      success: true,
      logs,
      executionTimeMs: execMs,
      verticesModified: built.verticesTotal,
      objectsCreated: built.objectsCreated,
      coordinateModeUsed: isZUp ? 'blender_z_up' : 'studio_y_up',
      clips: built.clips,
      runtimeUsed: 'pyodide',
    };
  } catch (err) {
    const diag = parsePythonTraceback(err, code);
    logs.push(`[Error Pyodide]: ${diag.shortSummary}`);
    if (diag.errorSourceCode) logs.push(`Línea ${diag.errorLine}: ${diag.errorSourceCode}`);
    return {
      success: false,
      logs,
      executionTimeMs: Math.round(performance.now() - startTime),
      verticesModified: 0,
      coordinateModeUsed: isZUp ? 'blender_z_up' : 'studio_y_up',
      error: diag.shortSummary,
      errorLine: diag.errorLine,
      errorSourceCode: diag.errorSourceCode,
      errorReason: diag.errorReason,
      runtimeUsed: 'pyodide',
    };
  } finally {
    if (pyodide) {
      try {
        pyodide.setStdout({});
        pyodide.setStderr({});
      } catch {
        /* ignore */
      }
    }
    try {
      buffersDictProxy?.destroy?.();
      exportProxy?.destroy?.();
      userGlobals?.destroy?.();
    } catch {
      /* ignore */
    }
  }
}
