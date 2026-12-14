import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

export type EnvironmentPresetId = 'studio' | 'outdoor' | 'warm' | 'night' | 'none';

export interface EnvironmentPresetSpec {
  id: EnvironmentPresetId;
  label: string;
  description: string;
  envIntensity: number;
  ambientIntensity: number;
  ambientColor: number;
  keyIntensity: number;
  keyColor: number;
  fillIntensity: number;
  fillColor: number;
  rimIntensity: number;
  rimColor: number;
}

export const ENVIRONMENT_PRESETS: EnvironmentPresetSpec[] = [
  {
    id: 'studio',
    label: 'Estudio (IBL)',
    description: 'Iluminación de estudio equilibrada con reflejos suaves para metales y materiales PBR.',
    envIntensity: 0.65,
    ambientIntensity: 0.25,
    ambientColor: 0xdbeafe,
    keyIntensity: 1.65,
    keyColor: 0xfff7ed,
    fillIntensity: 0.65,
    fillColor: 0x93c5fd,
    rimIntensity: 0.95,
    rimColor: 0xfef08a,
  },
  {
    id: 'outdoor',
    label: 'Exterior (Sol)',
    description: 'Cielo abierto luminoso con sol directo cálido y reflejos celestes.',
    envIntensity: 0.85,
    ambientIntensity: 0.22,
    ambientColor: 0xe0f2fe,
    keyIntensity: 2.05,
    keyColor: 0xfffbeb,
    fillIntensity: 0.55,
    fillColor: 0x7dd3fc,
    rimIntensity: 0.65,
    rimColor: 0xe0f2fe,
  },
  {
    id: 'warm',
    label: 'Cálido (Atardecer)',
    description: 'Luz dorada de atardecer con contraste suave y reflejos ámbar.',
    envIntensity: 0.72,
    ambientIntensity: 0.2,
    ambientColor: 0xfde68a,
    keyIntensity: 1.85,
    keyColor: 0xffd8a8,
    fillIntensity: 0.55,
    fillColor: 0xfdba74,
    rimIntensity: 1.05,
    rimColor: 0xfef08a,
  },
  {
    id: 'night',
    label: 'Nocturno (Luna)',
    description: 'Ambiente nocturno frío con contraluz azulada marcada.',
    envIntensity: 0.4,
    ambientIntensity: 0.14,
    ambientColor: 0x1e293b,
    keyIntensity: 0.95,
    keyColor: 0x93c5fd,
    fillIntensity: 0.4,
    fillColor: 0x4f46e5,
    rimIntensity: 1.25,
    rimColor: 0x38bdf8,
  },
  {
    id: 'none',
    label: 'Clásico (Sin IBL)',
    description: 'Iluminación directa de tres puntos heredada, sin mapa de entorno.',
    envIntensity: 0.0,
    ambientIntensity: 0.7,
    ambientColor: 0xdbeafe,
    keyIntensity: 1.85,
    keyColor: 0xfff7ed,
    fillIntensity: 0.95,
    fillColor: 0x93c5fd,
    rimIntensity: 1.35,
    rimColor: 0xfef08a,
  },
];

export interface StudioLightingState {
  preset: EnvironmentPresetId;
  envIntensity: number;
  lightIntensity: number;
  lightAngle: number;
  exposure: number;
}

export interface StudioLightRig {
  ambientLight: THREE.AmbientLight;
  keyLight: THREE.DirectionalLight;
  fillLight: THREE.DirectionalLight;
  rimLight: THREE.DirectionalLight;
}

export function isEnvironmentPresetId(value: string): value is EnvironmentPresetId {
  return value === 'studio' || value === 'outdoor' || value === 'warm' || value === 'night' || value === 'none';
}

export function getEnvironmentPresetSpec(id: EnvironmentPresetId): EnvironmentPresetSpec {
  return ENVIRONMENT_PRESETS.find((p) => p.id === id) ?? ENVIRONMENT_PRESETS[0];
}

function disposeTempScene(scene: THREE.Scene): void {
  scene.traverse((obj) => {
    const mesh = obj as THREE.Mesh;
    if (mesh.isMesh) {
      mesh.geometry?.dispose();
      if (Array.isArray(mesh.material)) {
        mesh.material.forEach((m) => m.dispose());
      } else {
        mesh.material?.dispose();
      }
    }
  });
}

function buildSkyDome(topHex: number, horizonHex: number, groundHex: number): THREE.Mesh {
  const geo = new THREE.SphereGeometry(24, 32, 20);
  const pos = geo.attributes.position;
  const colors = new Float32Array(pos.count * 3);
  const top = new THREE.Color(topHex);
  const horizon = new THREE.Color(horizonHex);
  const ground = new THREE.Color(groundHex);
  const c = new THREE.Color();

  for (let i = 0; i < pos.count; i++) {
    const ny = pos.getY(i) / 24;
    if (ny >= 0) {
      c.copy(horizon).lerp(top, Math.pow(ny, 0.7));
    } else {
      c.copy(horizon).lerp(ground, Math.pow(-ny, 0.55));
    }
    colors[i * 3] = c.r;
    colors[i * 3 + 1] = c.g;
    colors[i * 3 + 2] = c.b;
  }
  geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  const mat = new THREE.MeshBasicMaterial({
    vertexColors: true,
    side: THREE.BackSide,
  });
  return new THREE.Mesh(geo, mat);
}

function addEmissivePanel(
  scene: THREE.Scene,
  pos: [number, number, number],
  scale: [number, number, number],
  colorHex: number,
  intensity: number
): void {
  const geo = new THREE.PlaneGeometry(1, 1);
  const mat = new THREE.MeshStandardMaterial({
    color: 0x000000,
    emissive: colorHex,
    emissiveIntensity: intensity,
    roughness: 1,
    metalness: 0,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geo, mat);
  mesh.position.set(pos[0], pos[1], pos[2]);
  mesh.scale.set(scale[0], scale[1], scale[2]);
  mesh.lookAt(0, 0, 0);
  scene.add(mesh);
}

function buildProceduralEnvScene(preset: Exclude<EnvironmentPresetId, 'studio' | 'none'>): THREE.Scene {
  const envScene = new THREE.Scene();

  if (preset === 'outdoor') {
    envScene.add(buildSkyDome(0x2563eb, 0xdbeafe, 0x3f4d36));
    addEmissivePanel(envScene, [9, 13, 8], [4.5, 4.5, 1], 0xfffbeb, 6.5);
    addEmissivePanel(envScene, [-12, 5, 6], [9, 5, 1], 0x93c5fd, 1.8);
    addEmissivePanel(envScene, [0, -8, 0], [20, 20, 1], 0x6b705c, 0.45);
  } else if (preset === 'warm') {
    envScene.add(buildSkyDome(0x3b2f63, 0xfdba74, 0x3b261d));
    addEmissivePanel(envScene, [10, 7, 9], [5.5, 5.5, 1], 0xffedd5, 5.5);
    addEmissivePanel(envScene, [-10, 6, -6], [10, 6, 1], 0xa78bfa, 1.4);
    addEmissivePanel(envScene, [0, 14, 0], [14, 14, 1], 0xfef3c7, 1.6);
  } else {
    // 'night'
    envScene.add(buildSkyDome(0x060b19, 0x1e293b, 0x090d16));
    addEmissivePanel(envScene, [-6, 12, -9], [4, 4, 1], 0xbfdbfe, 4.5);
    addEmissivePanel(envScene, [10, 4, 8], [9, 5, 1], 0x38bdf8, 1.2);
    addEmissivePanel(envScene, [0, 15, 2], [12, 12, 1], 0x334155, 0.8);
  }

  return envScene;
}

export class StudioEnvironmentManager {
  private renderer: THREE.WebGLRenderer;
  private scene: THREE.Scene;
  private lights: StudioLightRig;
  private pmrem: THREE.PMREMGenerator;
  private cache = new Map<EnvironmentPresetId, THREE.WebGLRenderTarget>();
  private state: StudioLightingState = {
    preset: 'studio',
    envIntensity: 1.0,
    lightIntensity: 1.0,
    lightAngle: 35,
    exposure: 1.12,
  };
  private lastCenter = new THREE.Vector3(0, 1.0, 0);
  private lastRadius = 2.0;
  private disposed = false;

  constructor(renderer: THREE.WebGLRenderer, scene: THREE.Scene, lights: StudioLightRig) {
    this.renderer = renderer;
    this.scene = scene;
    this.lights = lights;
    this.pmrem = new THREE.PMREMGenerator(renderer);
    this.pmrem.compileEquirectangularShader();

    if (!this.lights.keyLight.target.parent) this.scene.add(this.lights.keyLight.target);
    if (!this.lights.fillLight.target.parent) this.scene.add(this.lights.fillLight.target);
    if (!this.lights.rimLight.target.parent) this.scene.add(this.lights.rimLight.target);

    this.apply({});
  }

  private getOrCreateEnvTarget(preset: EnvironmentPresetId): THREE.WebGLRenderTarget | null {
    if (preset === 'none' || this.disposed) return null;
    const cached = this.cache.get(preset);
    if (cached) return cached;

    if (preset === 'studio') {
      const room = new RoomEnvironment();
      const target = this.pmrem.fromScene(room, 0.04);
      room.dispose();
      this.cache.set(preset, target);
      return target;
    }

    const envScene = buildProceduralEnvScene(preset);
    const target = this.pmrem.fromScene(envScene, 0.04);
    disposeTempScene(envScene);
    this.cache.set(preset, target);
    return target;
  }

  private positionLightsAroundTarget(): void {
    const { keyLight, fillLight, rimLight } = this.lights;
    const center = this.lastCenter;
    const radius = Math.max(0.5, this.lastRadius);
    const dist = Math.max(4.0, radius * 3.2);

    const deg = Math.PI / 180;
    const azKey = this.state.lightAngle * deg;
    const elKey = 48 * deg;
    const azFill = (this.state.lightAngle + 125) * deg;
    const elFill = 26 * deg;
    const azRim = (this.state.lightAngle - 145) * deg;
    const elRim = 38 * deg;

    const place = (light: THREE.DirectionalLight, az: number, el: number) => {
      const cosEl = Math.cos(el);
      light.position.set(
        center.x + Math.sin(az) * cosEl * dist,
        center.y + Math.sin(el) * dist,
        center.z + Math.cos(az) * cosEl * dist
      );
      light.target.position.copy(center);
      light.target.updateMatrixWorld();
    };

    place(keyLight, azKey, elKey);
    place(fillLight, azFill, elFill);
    place(rimLight, azRim, elRim);

    const pad = radius * 1.45;
    keyLight.shadow.camera.left = -pad;
    keyLight.shadow.camera.right = pad;
    keyLight.shadow.camera.top = pad;
    keyLight.shadow.camera.bottom = -pad;
    keyLight.shadow.camera.near = Math.max(0.1, dist - pad * 2.5);
    keyLight.shadow.camera.far = dist + pad * 2.5;
    keyLight.shadow.camera.updateProjectionMatrix();
  }

  apply(partial: Partial<StudioLightingState>): StudioLightingState {
    if (this.disposed) return this.getState();

    if (partial.preset !== undefined && isEnvironmentPresetId(partial.preset)) {
      this.state.preset = partial.preset;
    }
    if (partial.envIntensity !== undefined && Number.isFinite(partial.envIntensity)) {
      this.state.envIntensity = Math.max(0, Math.min(3, partial.envIntensity));
    }
    if (partial.lightIntensity !== undefined && Number.isFinite(partial.lightIntensity)) {
      this.state.lightIntensity = Math.max(0.1, Math.min(4, partial.lightIntensity));
    }
    if (partial.lightAngle !== undefined && Number.isFinite(partial.lightAngle)) {
      this.state.lightAngle = ((partial.lightAngle % 360) + 360) % 360;
    }
    if (partial.exposure !== undefined && Number.isFinite(partial.exposure)) {
      this.state.exposure = Math.max(0.2, Math.min(3, partial.exposure));
    }

    const spec = getEnvironmentPresetSpec(this.state.preset);
    const target = this.getOrCreateEnvTarget(this.state.preset);

    this.scene.environment = target ? target.texture : null;
    this.scene.environmentIntensity = target ? spec.envIntensity * this.state.envIntensity : 0;

    const li = this.state.lightIntensity;
    this.lights.ambientLight.color.setHex(spec.ambientColor);
    this.lights.ambientLight.intensity = spec.ambientIntensity * li;
    this.lights.keyLight.color.setHex(spec.keyColor);
    this.lights.keyLight.intensity = spec.keyIntensity * li;
    this.lights.fillLight.color.setHex(spec.fillColor);
    this.lights.fillLight.intensity = spec.fillIntensity * li;
    this.lights.rimLight.color.setHex(spec.rimColor);
    this.lights.rimLight.intensity = spec.rimIntensity * li;

    this.renderer.toneMappingExposure = this.state.exposure;
    this.positionLightsAroundTarget();

    return this.getState();
  }

  fitShadowsToBox(box: THREE.Box3): void {
    if (this.disposed || box.isEmpty()) return;
    const size = new THREE.Vector3();
    box.getCenter(this.lastCenter);
    box.getSize(size);
    this.lastRadius = Math.max(0.5, size.length() * 0.5);
    this.positionLightsAroundTarget();
  }

  getState(): StudioLightingState {
    return { ...this.state };
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.scene.environment = null;
    this.cache.forEach((rt) => rt.dispose());
    this.cache.clear();
    this.pmrem.dispose();
  }
}
