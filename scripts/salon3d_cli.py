#!/usr/bin/env python3
"""CLI rápido para ejecutar scripts Python, cargar GLBs, renderizar vistas/siluetas,
inspeccionar escenas y exportar GLBs usando la API directa `window.salon3d` de Salón 3D.

Ejemplos:
  python3 scripts/salon3d_cli.py --auto-server --script pina/pina_verde.py --out-prefix /tmp/pina --export-glb /tmp/pina.glb --inspect
  python3 scripts/salon3d_cli.py --auto-server --glb poni/poni_cuadrupedo.glb --anim-frames "Walk:0.25,Attack:0.5" --out-prefix /tmp/poni --export-glb /tmp/poni_juego.glb --preset juego
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent

VIEW_DIRS = {
    "overview": [0.75, 0.4, 1.0],
    "hero": [0.62, 0.22, 1.0],
    "front": [0.0, 0.08, 1.0],
    "side": [1.0, 0.08, 0.0],
    "left": [-1.0, 0.08, 0.0],
    "back": [-0.7, 0.4, -1.0],
    "top": [0.0, 1.0, 0.02],
}

ORTHO_VIEW_DIRS = {
    "overview": [0.75, 0.4, 1.0],
    "hero": [0.62, 0.22, 1.0],
    "front": [0.0, 0.0, 1.0],
    "side": [1.0, 0.0, 0.0],
    "left": [-1.0, 0.0, 0.0],
    "back": [0.0, 0.0, -1.0],
    "top": [0.0, 1.0, 0.001],
}


def url_ready(url: str, timeout: float = 25.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return 200 <= resp.status < 400
    except Exception:
        return False


def start_vite_if_needed(url: str, auto_server: bool) -> subprocess.Popen[bytes] | None:
    if url_ready(url):
        return None
    if not auto_server:
        raise RuntimeError(
            f"El servidor no responde en {url}. Arráncalo antes o pasa --auto-server."
        )
    parsed = urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 5173)
    cmd = ["npx", "vite", "--port", str(port), "--host", host]
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    deadline = time.time() + 45.0
    while time.time() < deadline:
        if proc.poll() is not None:
            out = proc.stdout.read().decode("utf-8", errors="replace") if proc.stdout else ""
            raise RuntimeError(f"Vite terminó inesperadamente:\n{out[:800]}")
        if url_ready(url):
            return proc
        time.sleep(0.4)
    stop_server(proc)
    raise RuntimeError(f"Tiempo agotado esperando a Vite en {url}.")


def stop_server(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def save_data_url(data_url: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header, b64 = data_url.split(",", 1)
    del header
    out_path.write_bytes(base64.b64decode(b64))


def parse_res(res_str: str) -> tuple[int, int]:
    m = re.match(r"^\s*(\d+)\s*[xX,]\s*(\d+)\s*$", res_str)
    if not m:
        raise ValueError(f"Resolución inválida '{res_str}'. Usa ANCHOxALTO, ej: 1024x1024.")
    return max(64, int(m.group(1))), max(64, int(m.group(2)))


def parse_anim_frames(raw: str) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    if not raw.strip():
        return specs
    for idx, token in enumerate(raw.split(",")):
        token = token.strip()
        if not token:
            continue
        if ":" in token:
            name, t_val = token.split(":", 1)
            t_str = t_val.strip()
            if t_str.endswith("s"):
                specs.append(
                    {
                        "name": f"anim_{name.strip()}_{idx}",
                        "animation": {"name": name.strip(), "time": float(t_str[:-1])},
                    }
                )
            else:
                specs.append(
                    {
                        "name": f"anim_{name.strip()}_{idx}",
                        "animation": {"name": name.strip(), "normalizedTime": float(t_str)},
                    }
                )
        else:
            specs.append(
                {
                    "name": f"anim_{token}_{idx}",
                    "animation": {"name": token, "normalizedTime": 0.0},
                }
            )
    return specs


def launch_browser(p: Any) -> Any:
    launch_args = [
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-unsafe-swiftshader",
        "--ignore-gpu-blocklist",
    ]
    try:
        return p.chromium.launch(args=launch_args)
    except Exception:
        chrome = "/usr/bin/google-chrome"
        if os.path.exists(chrome):
            return p.chromium.launch(executable_path=chrome, args=launch_args)
        raise


def compute_silhouette_iou(ref_path: Path, rendered_data_url: str) -> float:
    import io
    from PIL import Image

    header, b64 = rendered_data_url.split(",", 1)
    del header
    cur_img = Image.open(io.BytesIO(base64.b64decode(b64))).convert("L")
    ref_img = Image.open(ref_path).convert("L")
    if ref_img.size != cur_img.size:
        ref_img = ref_img.resize(cur_img.size, Image.Resampling.BILINEAR)

    cur_px = cur_img.getdata()
    ref_px = ref_img.getdata()

    def fg_mask(px_iter: Any) -> list[bool]:
        pts = list(px_iter)
        if not pts:
            return []
        corners = [pts[0], pts[cur_img.width - 1], pts[-cur_img.width], pts[-1]]
        bg = sum(corners) / 4.0
        return [abs(v - bg) > 14 for v in pts]

    m_cur = fg_mask(cur_px)
    m_ref = fg_mask(ref_px)
    inter = 0
    union = 0
    for a, b in zip(m_cur, m_ref):
        if a and b:
            inter += 1
        if a or b:
            union += 1
    return round(inter / union, 4) if union > 0 else 0.0


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CLI rápido para Salón 3D vía window.salon3d"
    )
    parser.add_argument("--script", help="Ruta al script .py de Blender/Salón 3D")
    parser.add_argument("--glb", help="Ruta a un archivo .glb/.gltf para cargar en el visor")
    parser.add_argument("--make-human", help="Generar humano MPFB2 por preset, JSON o ruta a archivo .mhm/.json")
    parser.add_argument("--rig", choices=["salon", "mixamo", "game_engine", "none"], default="salon")
    parser.add_argument("--clothing", choices=["basewear", "none"], default="basewear")
    parser.add_argument("--url", default="http://127.0.0.1:5173", help="URL de la app")
    parser.add_argument("--auto-server", action="store_true", help="Arranca Vite si no está activo")
    parser.add_argument("--coord-mode", choices=["auto", "blender_z_up", "studio_y_up"], default="auto")
    parser.add_argument("--runtime", choices=["auto", "transpiler", "pyodide"], default="auto", help="Motor de ejecución Python")
    parser.add_argument("--skin-method", choices=["voxel_heat", "distance"], default="voxel_heat", help="Algoritmo de skinning automático")
    parser.add_argument("--unwrap-uv", action="store_true", help="Desempaquetar UVs con xatlas-wasm tras construir la escena")
    parser.add_argument("--bake-pbr", action="store_true", help="Hornear Albedo + ORM + Normal con BVH AO y weathering")
    parser.add_argument("--bake-res", type=int, default=512, help="Resolución del horneado PBR (default 512)")
    parser.add_argument("--weathering", help="JSON opcional con moss/snow/dust/rust/dirt/edgeWear/aoStrength")
    parser.add_argument("--validate", action="store_true", help="Analizar calidad geométrica de la escena")
    parser.add_argument("--quality-json", help="Guardar reporte de calidad JSON en disco")
    parser.add_argument("--fail-on-quality", action="store_true", help="Devolver código de salida distinto de 0 si quality.pass es falso")
    parser.add_argument("--compare-ref", help="Imagen PNG de referencia para comparar IoU de silueta")
    parser.add_argument("--compare-view", default="front", help="Vista para comparar silueta (default: front)")
    parser.add_argument("--env", choices=["studio", "outdoor", "warm", "night", "none"], default=None)
    parser.add_argument("--env-intensity", type=float, default=None)
    parser.add_argument("--light-intensity", type=float, default=None)
    parser.add_argument("--light-angle", type=float, default=None)
    parser.add_argument("--exposure", type=float, default=None)
    parser.add_argument("--shading", choices=["pbr", "cel", "matcap", "normals", "wireframe"], default="pbr")
    parser.add_argument("--pedestal", choices=["on", "off"], default="off")
    parser.add_argument("--outline", choices=["on", "off"], default="off")
    parser.add_argument("--bg-color", help="Color hexadecimal del fondo, ej: #0a0d14")
    parser.add_argument("--res", default="1024x1024", help="Resolución de captura WxH")
    parser.add_argument("--out-prefix", help="Prefijo de salida para capturas PNG")
    parser.add_argument("--views", default="overview,front,side,back,top", help="Lista de vistas separadas por coma")
    parser.add_argument("--margin", type=float, default=1.08, help="Margen de encuadre")
    parser.add_argument("--ortho", action="store_true", help="Capturar vistas en cámara ortográfica")
    parser.add_argument("--silhouettes", action="store_true", help="Generar además siluetas ortográficas blancas sobre negro")
    parser.add_argument("--custom-views", help="JSON con lista de vistas personalizadas para renderViews")
    parser.add_argument("--anim-frames", help="Fotogramas de animación, ej: 'Walk:0.25,Attack:0.5'")
    parser.add_argument("--animate", choices=["humanoid", "quadruped"], help="Aplicar rig y animaciones automáticas")
    parser.add_argument("--facing", type=int, choices=[0, 90, 180, 270], default=0)
    parser.add_argument("--inspect", action="store_true", help="Imprimir resumen de inspección de la escena")
    parser.add_argument("--inspect-json", help="Guardar inspección JSON completa en disco")
    parser.add_argument("--export-glb", help="Ruta de salida para exportar .glb")
    parser.add_argument("--preset", choices=["completo", "juego", "high", "medium", "low", "minimum"], default="completo")
    parser.add_argument("--draco", action="store_true", help="Comprimir geometría del GLB con Draco")
    parser.add_argument("--model-name", help="Nombre limpio del nodo raíz y archivo del modelo")

    args = parser.parse_args()
    if not args.script and not args.glb and not args.make_human:
        parser.error("Debes especificar --script <ruta.py>, --glb <ruta.glb> o --make-human <preset|.mhm|json>.")

    width, height = parse_res(args.res)
    t_total_start = time.time()
    server_proc = start_vite_if_needed(args.url, args.auto_server)
    page_errors: list[str] = []

    try:
        with sync_playwright() as p:
            browser = launch_browser(p)
            page = browser.new_page(viewport={"width": min(1600, max(1280, width)), "height": min(1200, max(800, height))})
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_function("() => Boolean(window.salon3d && window.salon3d.runScript)", timeout=60000)

            scene_info: dict[str, Any] | None = None

            if args.script:
                script_path = Path(args.script)
                code = script_path.read_text(encoding="utf-8")
                model_name = args.model_name or script_path.stem
                res = page.evaluate(
                    """async ({ code, coordMode, runtime, label, modelName }) => {
                        return await window.salon3d.runScript(code, {
                            coordMode,
                            runtime,
                            label,
                            modelName,
                            frame: true,
                            syncEditor: false,
                        });
                    }""",
                    {
                        "code": code,
                        "coordMode": args.coord_mode,
                        "runtime": args.runtime,
                        "label": script_path.name,
                        "modelName": model_name,
                    },
                )
                if not res.get("success"):
                    print(
                        f"ERROR SCRIPT (línea {res.get('errorLine', '?')}): {res.get('error')}",
                        file=sys.stderr,
                    )
                    if res.get("errorSourceCode"):
                        print(f"  Código: {res['errorSourceCode']}", file=sys.stderr)
                    return 1
                scene_info = res.get("scene")
                print(
                    f"[script] {script_path.name} (runtime={res.get('runtimeUsed', 'unknown')}) ejecutado en {res.get('executionTimeMs')} ms | "
                    f"{scene_info['totals']['meshes']} mallas, {scene_info['totals']['triangles']} tris, "
                    f"{scene_info['totals']['vertices']} verts"
                )
            elif args.make_human:
                mh_arg = args.make_human.strip()
                human_payload: Any
                if mh_arg.startswith("{"):
                    human_payload = json.loads(mh_arg)
                else:
                    mh_path = Path(mh_arg)
                    is_existing_file = False
                    try:
                        is_existing_file = len(mh_arg) < 1024 and mh_path.exists() and mh_path.is_file()
                    except OSError:
                        is_existing_file = False
                    if is_existing_file:
                        raw_txt = mh_path.read_text(encoding="utf-8")
                        if mh_path.suffix.lower() == ".json":
                            human_payload = json.loads(raw_txt)
                        else:
                            human_payload = {"mhmText": raw_txt, "name": mh_path.stem}
                    else:
                        human_payload = {"presetId": mh_arg}

                if isinstance(human_payload, dict) and "presetId" in human_payload:
                    preset_id = human_payload["presetId"]
                    h_res = page.evaluate(
                        """async ({ presetId, rigType, clothing, modelName }) => {
                            return await window.salon3d.createHuman({
                                ...(presetId === 'athletic_male' ? { gender: 0.96, age: 0.45, muscle: 0.85, weight: 0.42, height: 0.72, proportions: 0.85, fine: { torsoVShape: 0.45, pectoral: 0.35, jawWidth: 0.25 }, shirtColor: '#1f4e79', shortsColor: '#20262e' } :
                                    presetId === 'athletic_female' ? { gender: 0.05, age: 0.44, muscle: 0.7, weight: 0.4, height: 0.55, proportions: 0.88, fine: { waistTrim: 0.35, cheekbones: 0.3 }, shirtColor: '#8d2d56', shortsColor: '#1f232c' } :
                                    presetId === 'senior_mentor' ? { gender: 0.85, age: 0.88, muscle: 0.38, weight: 0.58, height: 0.46 } :
                                    presetId === 'child_young' ? { gender: 0.5, age: 0.18, muscle: 0.35, weight: 0.46, height: 0.45 } :
                                    presetId === 'stylized_elf' ? { gender: 0.2, age: 0.42, muscle: 0.55, weight: 0.34, height: 0.85, fine: { earPointed: 1.0, cheekbones: 0.45 }, expressions: { Smile: 0.2 }, eyeColor: '#2ea89c', shirtColor: '#22543d' } :
                                    {}),
                                rigType,
                                clothing,
                                ...(modelName ? { name: modelName } : {}),
                            });
                        }""",
                        {
                            "presetId": preset_id,
                            "rigType": args.rig,
                            "clothing": args.clothing,
                            "modelName": args.model_name,
                        },
                    )
                else:
                    h_res = page.evaluate(
                        """async ({ req, rigType, clothing, modelName }) => {
                            const merged = { ...(req || {}), rigType, clothing, ...(modelName ? { name: modelName } : {}) };
                            return await window.salon3d.createHuman(merged);
                        }""",
                        {
                            "req": human_payload,
                            "rigType": args.rig,
                            "clothing": args.clothing,
                            "modelName": args.model_name,
                        },
                    )
                scene_info = h_res.get("scene")
                st = h_res.get("stats", {})
                print(
                    f"[make-human] rig={args.rig} clothing={args.clothing} | "
                    f"{st.get('totalTriangles', 0)} tris, {st.get('boneCount', 0)} huesos, "
                    f"altura={st.get('heightMeters', 0)}m, anims={len(h_res.get('animations', []))}"
                )
            elif args.glb:
                glb_path = Path(args.glb)
                b64 = base64.b64encode(glb_path.read_bytes()).decode("ascii")
                load_name = f"{args.model_name}.glb" if args.model_name else glb_path.name
                scene_info = page.evaluate(
                    """async ({ b64, filename }) => {
                        return await window.salon3d.loadGlb(b64, filename);
                    }""",
                    {"b64": b64, "filename": load_name},
                )
                print(
                    f"[glb] {glb_path.name} cargado | {scene_info['totals']['meshes']} mallas, "
                    f"{scene_info['totals']['triangles']} tris, {scene_info['totals']['boneCount']} huesos, "
                    f"{scene_info['totals']['animationCount']} animaciones"
                )

            if args.animate:
                anim_res = page.evaluate(
                    """async ({ tipo, facing, skinMethod }) => {
                        return await window.salon3d.animate(tipo, { facing, skinMethod });
                    }""",
                    {"tipo": args.animate, "facing": args.facing, "skinMethod": args.skin_method},
                )
                scene_info = anim_res.get("scene")
                print(
                    f"[animate] {args.animate} (skin={args.skin_method}): {anim_res.get('boneCount')} huesos, "
                    f"clips={anim_res.get('clipNames')}"
                )

            if args.unwrap_uv:
                uv_res = page.evaluate(
                    "async () => await window.salon3d.unwrapUVs()"
                )
                scene_info = uv_res.get("scene")
                print(
                    f"[unwrap-uv] xatlas: {uv_res.get('meshCount')} mallas, {uv_res.get('chartCount')} charts "
                    f"({uv_res.get('width')}x{uv_res.get('height')})"
                )

            if args.bake_pbr:
                weather_cfg = json.loads(args.weathering) if args.weathering else None
                bake_res = page.evaluate(
                    """async ({ res, weathering }) => {
                        return await window.salon3d.bakePbr({ resolution: res, weathering });
                    }""",
                    {"res": args.bake_res, "weathering": weather_cfg},
                )
                scene_info = bake_res.get("scene")
                print(
                    f"[bake-pbr] {bake_res.get('meshesBaked')} mallas horneadas a {bake_res.get('resolution')}px "
                    f"en {bake_res.get('elapsedMs')} ms"
                )

            render_opts: dict[str, Any] = {
                "shadingMode": args.shading,
                "outline": args.outline == "on",
                "pedestal": args.pedestal == "on",
                "sidebarCollapsed": True,
            }
            if args.env is not None:
                render_opts["envPreset"] = args.env
            if args.env_intensity is not None:
                render_opts["envIntensity"] = args.env_intensity
            if args.light_intensity is not None:
                render_opts["lightIntensity"] = args.light_intensity
            if args.light_angle is not None:
                render_opts["lightAngle"] = args.light_angle
            if args.exposure is not None:
                render_opts["exposure"] = args.exposure
            if args.bg_color:
                render_opts["bgColor"] = args.bg_color

            page.evaluate("(opts) => window.salon3d.setRenderOptions(opts)", render_opts)

            quality_report: dict[str, Any] | None = None
            if args.validate or args.quality_json or args.fail_on_quality:
                quality_report = page.evaluate("() => window.salon3d.analyzeQuality()")
                print(f"[quality] {quality_report.get('summary')}")
                for iss in quality_report.get("issues", []):
                    print(f"  - [{iss['severity'].upper()}] {iss['code']}: {iss['message']}")

            if args.inspect or args.inspect_json:
                scene_info = page.evaluate("() => window.salon3d.inspectScene()")
                if args.inspect_json:
                    out_json = Path(args.inspect_json)
                    out_json.parent.mkdir(parents=True, exist_ok=True)
                    out_json.write_text(json.dumps(scene_info, indent=2, ensure_ascii=False), encoding="utf-8")
                    print(f"[inspect-json] Guardado en {out_json}")
                if args.inspect and scene_info:
                    t = scene_info["totals"]
                    print(
                        f"[inspect] modelo='{scene_info['modelName']}' mallas={t['meshes']} "
                        f"tris={t['triangles']} verts={t['vertices']} materiales={t['materials']} "
                        f"huesos={t['boneCount']} anims={t['animationCount']}"
                    )
                    if scene_info.get("worldBox"):
                        s = scene_info["worldBox"]["size"]
                        print(f"[inspect] caja=({s[0]:.3f}, {s[1]:.3f}, {s[2]:.3f})")
                    warnings = scene_info.get("diagnostics", {}).get("warnings", [])
                    if warnings:
                        print(f"[inspect] avisos: {warnings}")

            saved_view_dataurls: dict[str, str] = {}
            if args.out_prefix:
                prefix_path = Path(args.out_prefix)
                view_specs: list[dict[str, Any]] = []
                selected_views = [v.strip() for v in args.views.split(",") if v.strip()]
                dir_table = ORTHO_VIEW_DIRS if args.ortho else VIEW_DIRS
                for vname in selected_views:
                    if vname in dir_table:
                        view_specs.append(
                            {
                                "name": vname,
                                "dir": dir_table[vname],
                                "margin": args.margin,
                                "orthographic": args.ortho,
                            }
                        )
                if args.custom_views:
                    custom = json.loads(args.custom_views)
                    if isinstance(custom, list):
                        view_specs.extend(custom)
                if args.silhouettes:
                    for vname in selected_views:
                        if vname in ORTHO_VIEW_DIRS:
                            view_specs.append(
                                {
                                    "name": f"sil_{vname}",
                                    "dir": ORTHO_VIEW_DIRS[vname],
                                    "margin": args.margin,
                                    "orthographic": True,
                                    "silhouette": True,
                                }
                            )
                if args.anim_frames:
                    for spec in parse_anim_frames(args.anim_frames):
                        spec["dir"] = [0.65, 0.3, 1.0]
                        spec["margin"] = args.margin
                        view_specs.append(spec)

                if view_specs:
                    rendered = page.evaluate(
                        """({ viewSpecs, width, height }) => {
                            return window.salon3d.renderViews(viewSpecs, { width, height });
                        }""",
                        {"viewSpecs": view_specs, "width": width, "height": height},
                    )
                    saved_paths: list[str] = []
                    for item in rendered:
                        saved_view_dataurls[item["name"]] = item["dataUrl"]
                        out_file = Path(f"{prefix_path}_{item['name']}.png")
                        save_data_url(item["dataUrl"], out_file)
                        saved_paths.append(str(out_file))
                    print(f"[render] {len(saved_paths)} vistas guardadas ({width}x{height}): {', '.join(saved_paths)}")

            if args.compare_ref:
                ref_path = Path(args.compare_ref)
                cview = args.compare_view
                cur_durl = saved_view_dataurls.get(f"sil_{cview}") or saved_view_dataurls.get(cview)
                if not cur_durl:
                    dir_vec = ORTHO_VIEW_DIRS.get(cview, VIEW_DIRS.get(cview, [0.0, 0.08, 1.0]))
                    rendered_cmp = page.evaluate(
                        """({ viewSpec, width, height }) => {
                            return window.salon3d.renderViews([viewSpec], { width, height });
                        }""",
                        {
                            "viewSpec": {
                                "name": f"cmp_{cview}",
                                "dir": dir_vec,
                                "margin": args.margin,
                                "orthographic": bool(args.ortho),
                            },
                            "width": width,
                            "height": height,
                        },
                    )
                    cur_durl = rendered_cmp[0]["dataUrl"]
                iou_val = compute_silhouette_iou(ref_path, cur_durl)
                print(f"[compare-ref] view={cview} iou={iou_val:.4f} (ref={ref_path.name})")
                if quality_report is not None:
                    quality_report["silhouetteIoU"] = {
                        "view": cview,
                        "iou": iou_val,
                        "reference": str(ref_path),
                    }

            if args.quality_json and quality_report is not None:
                q_path = Path(args.quality_json)
                q_path.parent.mkdir(parents=True, exist_ok=True)
                q_path.write_text(json.dumps(quality_report, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"[quality-json] Guardado en {q_path}")

            if args.export_glb:
                out_glb = Path(args.export_glb)
                out_glb.parent.mkdir(parents=True, exist_ok=True)
                exp_opts: dict[str, Any] = {
                    "preset": args.preset,
                    "draco": bool(args.draco),
                }
                if args.model_name:
                    exp_opts["modelName"] = args.model_name
                exp = page.evaluate(
                    "async (opts) => await window.salon3d.exportGLB(opts)",
                    exp_opts,
                )
                glb_bytes = base64.b64decode(exp["base64"])
                out_glb.write_bytes(glb_bytes)
                rep = exp["report"]
                print(
                    f"[export] {out_glb} ({rep['byteLength'] / 1024:.1f} KB) | "
                    f"root='{rep['rootName']}' mallas={rep['meshes']} tris={rep['triangles']} "
                    f"imgs={rep['images']} skins={rep['skins']} anims={len(rep['animations'])} "
                    f"draco={rep['dracoApplied']}"
                )
                if rep.get("warnings"):
                    print(f"[export] avisos glTF: {rep['warnings']}")
                if rep.get("notes"):
                    print(f"[export] notas: {rep['notes']}")

            browser.close()
    finally:
        stop_server(server_proc)

    elapsed = time.time() - t_total_start
    if page_errors:
        print(f"[pageerror] {page_errors[:5]}", file=sys.stderr)
        return 1
    if args.fail_on_quality and quality_report is not None and not quality_report.get("pass", True):
        print("[fail-on-quality] La escena no superó los criterios de calidad.", file=sys.stderr)
        return 2
    print(f"[ok] Completado en {elapsed:.2f} s sin errores de página.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
