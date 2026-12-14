#!/usr/bin/env python3
"""
Compila los assets CC0 1.0 de MakeHuman Plugin for Blender 2 (mpfb2)
a un paquete compacto y listo para navegador + CLI en public/mpfb/:
  - public/mpfb/LICENSE.CC0.txt
  - public/mpfb/manifest.json
  - public/mpfb/base.bin.gz
  - public/mpfb/targets.bin.gz

Solo consume archivos bajo src/mpfb/data/ y LICENSE.ASSETS.md (CC0 1.0),
nunca código fuente Python GPLv3 de mpfb2.
"""

from __future__ import annotations

import concurrent.futures
import gzip
import json
import math
import os
import pathlib
import struct
import sys
import urllib.error
import urllib.request
from collections import deque
from typing import Any

MPFB2_RAW = "https://raw.githubusercontent.com/makehumancommunity/mpfb2/master"
REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "public" / "mpfb"
CACHE_DIR = pathlib.Path(
    os.environ.get("MPFB_CACHE_DIR", "/tmp/mpfb2_cc0_cache")
)

SCALE_TO_METERS = 0.1  # base.obj de MakeHuman (HM08) viene en decímetros, Y-Up

SUBMESH_ORDER = ["body", "eye_l", "eye_r", "teeth", "top", "shorts"]


def fetch_cached(rel_path: str) -> bytes:
    cache_file = CACHE_DIR / rel_path
    if cache_file.exists():
        return cache_file.read_bytes()
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    url = f"{MPFB2_RAW}/{rel_path}"
    req = urllib.request.Request(
        url, headers={"User-Agent": "salon3d-mpfb-builder/1.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    cache_file.write_bytes(data)
    return data


def pad4(buf: bytearray) -> None:
    rem = len(buf) & 3
    if rem:
        buf.extend(b"\x00" * (4 - rem))


def parse_base_obj(obj_text: str) -> tuple[list[list[float]], dict[str, Any]]:
    verts: list[list[float]] = []
    uvs: list[list[float]] = []
    raw_groups: dict[str, list[list[tuple[int, int]]]] = {}
    cur_group = "default"

    for line in obj_text.splitlines():
        if line.startswith("v "):
            parts = line.split()
            verts.append(
                [
                    float(parts[1]) * SCALE_TO_METERS,
                    float(parts[2]) * SCALE_TO_METERS,
                    float(parts[3]) * SCALE_TO_METERS,
                ]
            )
        elif line.startswith("vt "):
            parts = line.split()
            uvs.append([float(parts[1]), float(parts[2])])
        elif line.startswith("g "):
            cur_group = line[2:].strip()
        elif line.startswith("f "):
            face: list[tuple[int, int]] = []
            for tok in line[2:].split():
                bits = tok.split("/")
                vi = int(bits[0]) - 1
                ti = (int(bits[1]) - 1) if len(bits) > 1 and bits[1] else 0
                face.append((vi, ti))
            raw_groups.setdefault(cur_group, []).append(face)

    def dm(vi: int) -> tuple[float, float, float]:
        return (
            verts[vi][0] / SCALE_TO_METERS,
            verts[vi][1] / SCALE_TO_METERS,
            verts[vi][2] / SCALE_TO_METERS,
        )

    def face_center_dm(face: list[tuple[int, int]]) -> tuple[float, float, float]:
        n = len(face)
        sx = sum(dm(vi)[0] for vi, _ in face) / n
        sy = sum(dm(vi)[1] for vi, _ in face) / n
        sz = sum(dm(vi)[2] for vi, _ in face) / n
        return sx, sy, sz

    tights_raw = raw_groups.get("helper-tights", [])
    tights_vi = [[vi for vi, _ in f] for f in tights_raw]

    vadj: dict[int, set[int]] = {}
    edge_faces: dict[tuple[int, int], list[int]] = {}
    vfaces: dict[int, set[int]] = {}
    for fi, f in enumerate(tights_vi):
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            vadj.setdefault(a, set()).add(b)
            vadj.setdefault(b, set()).add(a)
            vfaces.setdefault(a, set()).add(fi)
            e = (a, b) if a < b else (b, a)
            edge_faces.setdefault(e, []).append(fi)

    badj: dict[int, list[int]] = {}
    for (a, b), fl in edge_faces.items():
        if len(fl) == 1:
            badj.setdefault(a, []).append(b)
            badj.setdefault(b, []).append(a)

    seen_open: set[int] = set()
    open_loops: list[list[int]] = []
    for v in badj:
        if v in seen_open:
            continue
        lp: list[int] = []
        q = deque([v])
        seen_open.add(v)
        while q:
            u = q.popleft()
            lp.append(u)
            for w in badj[u]:
                if w not in seen_open:
                    seen_open.add(w)
                    q.append(w)
        open_loops.append(lp)

    if len(open_loops) < 3:
        raise RuntimeError(f"Se esperaban >= 3 bucles abiertos en helper-tights, encontrados {len(open_loops)}")

    neck_lp = max(open_loops, key=lambda lp: sum(dm(v)[1] for v in lp) / len(lp))
    wrist_seeds = [v for lp in open_loops if lp is not neck_lp for v in lp]

    def bfs_vert_dist(seeds: list[int]) -> dict[int, int]:
        dist = {v: 0 for v in seeds}
        q = deque(seeds)
        while q:
            u = q.popleft()
            for w in vadj[u]:
                if w not in dist:
                    dist[w] = dist[u] + 1
                    q.append(w)
        return dist

    dn = bfs_vert_dist(neck_lp)
    dw = bfs_vert_dist(wrist_seeds)

    def find_horiz_loop(seed_v: int) -> list[int]:
        nbs = sorted(vadj[seed_v], key=lambda w: abs(dm(w)[1] - dm(seed_v)[1]))
        for first_nb in nbs:
            prev, cur = seed_v, first_nb
            loop = [prev]
            for _ in range(120):
                if cur == seed_v and len(loop) >= 6:
                    return loop
                loop.append(cur)
                cands = [
                    w
                    for w in vadj[cur]
                    if w != prev and len(vfaces[prev] & vfaces[w]) == 0
                ]
                if not cands:
                    break
                prev, cur = cur, cands[0]
        raise RuntimeError(f"No cerró bucle horizontal desde vértice {seed_v}")

    waist_v = min(
        [v for v in vadj if abs(dm(v)[0]) < 0.05 and 1.0 < dm(v)[1] < 1.6 and dm(v)[2] > 0],
        key=lambda v: abs(dm(v)[1] - 1.25),
    )
    lthigh_v = min(
        [v for v in vadj if dm(v)[0] > 0.5 and -2.6 < dm(v)[1] < -1.5],
        key=lambda v: abs(dm(v)[1] - (-2.0)),
    )
    rthigh_v = min(
        [v for v in vadj if dm(v)[0] < -0.5 and -2.6 < dm(v)[1] < -1.5],
        key=lambda v: abs(dm(v)[1] - (-2.0)),
    )

    waist_lp = find_horiz_loop(waist_v)
    lthigh_lp = find_horiz_loop(lthigh_v)
    rthigh_lp = find_horiz_loop(rthigh_v)

    def loop_edge_set(lp: list[int]) -> set[tuple[int, int]]:
        edges: set[tuple[int, int]] = set()
        n = len(lp)
        for i in range(n):
            a, b = lp[i], lp[(i + 1) % n]
            edges.add((a, b) if a < b else (b, a))
        return edges

    waist_edges = loop_edge_set(waist_lp)
    lthigh_edges = loop_edge_set(lthigh_lp)
    rthigh_edges = loop_edge_set(rthigh_lp)

    def flood_faces(seed_fi: int, barrier_edges: set[tuple[int, int]]) -> set[int]:
        visited = {seed_fi}
        q = deque([seed_fi])
        while q:
            fi = q.popleft()
            f = tights_vi[fi]
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                e = (a, b) if a < b else (b, a)
                if e in barrier_edges:
                    continue
                for nfi in edge_faces.get(e, ()):
                    if nfi not in visited:
                        visited.add(nfi)
                        q.append(nfi)
        return visited

    top_seed = next(
        fi
        for fi, f in enumerate(tights_raw)
        if abs(face_center_dm(f)[0]) < 0.3
        and 3.0 < face_center_dm(f)[1] < 4.0
        and face_center_dm(f)[2] > 0
    )
    top_region = flood_faces(top_seed, waist_edges)
    top_faces = [
        tights_raw[fi]
        for fi in sorted(top_region)
        if not any(dn.get(v, 999) < 5 or dw.get(v, 999) < 12 for v in tights_vi[fi])
    ]

    shorts_seed = next(
        fi
        for fi, f in enumerate(tights_raw)
        if abs(face_center_dm(f)[0]) < 0.3
        and -0.3 < face_center_dm(f)[1] < 0.5
        and face_center_dm(f)[2] > 0
    )
    shorts_region = flood_faces(shorts_seed, waist_edges | lthigh_edges | rthigh_edges)
    shorts_faces = [tights_raw[fi] for fi in sorted(shorts_region)]

    if len(top_faces) <= 400 or len(shorts_faces) <= 200:
        raise RuntimeError(
            f"Partición de ropa inválida: top={len(top_faces)} caras, shorts={len(shorts_faces)} caras"
        )

    part_faces: dict[str, list[list[tuple[int, int]]]] = {
        "body": raw_groups["body"],
        "eye_l": raw_groups["helper-l-eye"],
        "eye_r": raw_groups["helper-r-eye"],
        "teeth": raw_groups["helper-upper-teeth"] + raw_groups["helper-lower-teeth"],
        "top": top_faces,
        "shorts": shorts_faces,
    }

    submeshes: dict[str, Any] = {}
    for name in SUBMESH_ORDER:
        faces = part_faces[name]
        vert_map: dict[tuple[int, int], int] = {}
        vert_to_base: list[int] = []
        sub_uvs: list[float] = []
        tris: list[int] = []
        for face in faces:
            corners: list[int] = []
            for vi, ti in face:
                key = (vi, ti)
                idx = vert_map.get(key)
                if idx is None:
                    idx = len(vert_to_base)
                    vert_map[key] = idx
                    vert_to_base.append(vi)
                    u, v = uvs[ti] if 0 <= ti < len(uvs) else (0.0, 0.0)
                    sub_uvs.extend((u, v))
                corners.append(idx)
            for k in range(1, len(corners) - 1):
                tris.extend((corners[0], corners[k], corners[k + 1]))

        # Comprobación de volumen con signo para confirmar normales salientes
        signed_vol = 0.0
        for i in range(0, len(tris), 3):
            b0 = vert_to_base[tris[i]]
            b1 = vert_to_base[tris[i + 1]]
            b2 = vert_to_base[tris[i + 2]]
            p0, p1, p2 = verts[b0], verts[b1], verts[b2]
            signed_vol += (
                p0[0] * (p1[1] * p2[2] - p1[2] * p2[1])
                - p0[1] * (p1[0] * p2[2] - p1[2] * p2[0])
                + p0[2] * (p1[0] * p2[1] - p1[1] * p2[0])
            ) / 6.0

        submeshes[name] = {
            "vertCount": len(vert_to_base),
            "triCount": len(tris) // 3,
            "vertToBase": vert_to_base,
            "uvs": sub_uvs,
            "indices": tris,
            "signedVol": signed_vol,
        }

    return verts, submeshes


def expand_endpoint(spec: dict[str, Any], vg: dict[str, Any]) -> list[int]:
    strat = spec.get("strategy", "MEAN")
    if strat == "MEAN":
        return [int(i) for i in spec.get("vertex_indices", [])]
    if strat == "CUBE":
        cname = spec["cube_name"]
        ranges = vg.get(cname, [])
        out: list[int] = []
        for rng in ranges:
            if isinstance(rng, list) and len(rng) == 2:
                out.extend(range(int(rng[0]), int(rng[1]) + 1))
            elif isinstance(rng, int):
                out.append(int(rng))
        return out
    return []


def compile_rig(
    rig_json: dict[str, Any],
    weights_json: dict[str, Any],
    vg: dict[str, Any],
    base_vert_count: int,
) -> tuple[list[dict[str, Any]], bytearray]:
    raw_bones = rig_json.get("bones", rig_json)
    bone_items = {
        k: v
        for k, v in raw_bones.items()
        if isinstance(v, dict) and "head" in v and "tail" in v
    }

    # Orden topológico padre-antes-que-hijo
    ordered_names: list[str] = []
    visited: set[str] = set()

    def visit(name: str) -> None:
        if name in visited or name not in bone_items:
            return
        parent = bone_items[name].get("parent") or ""
        if parent and parent in bone_items and parent not in visited:
            visit(parent)
        visited.add(name)
        ordered_names.append(name)

    for bname in sorted(bone_items.keys()):
        visit(bname)

    name_to_idx = {n: i for i, n in enumerate(ordered_names)}
    bone_defs: list[dict[str, Any]] = []
    for n in ordered_names:
        b = bone_items[n]
        parent_name = b.get("parent") or ""
        head_idx = expand_endpoint(b["head"], vg)
        tail_idx = expand_endpoint(b["tail"], vg)
        bone_defs.append(
            {
                "name": n,
                "parent": parent_name if parent_name in name_to_idx else None,
                "parentIndex": name_to_idx.get(parent_name, -1),
                "headIndices": head_idx,
                "tailIndices": tail_idx,
            }
        )

    raw_weights = weights_json.get("weights", weights_json)
    per_vert: list[list[tuple[int, float]]] = [[] for _ in range(base_vert_count)]
    for bname, pairs in raw_weights.items():
        bidx = name_to_idx.get(bname)
        if bidx is None:
            continue
        for vi, wt in pairs:
            if 0 <= vi < base_vert_count and wt > 1e-6:
                per_vert[vi].append((bidx, float(wt)))

    skin_idx = bytearray(base_vert_count * 4)
    skin_wt_u16: list[int] = [0] * (base_vert_count * 4)

    for vi in range(base_vert_count):
        lst = per_vert[vi]
        if not lst:
            skin_idx[vi * 4] = 0
            skin_wt_u16[vi * 4] = 65535
            continue
        lst.sort(key=lambda x: x[1], reverse=True)
        top4 = lst[:4]
        tot = sum(w for _, w in top4)
        if tot <= 0.0:
            skin_idx[vi * 4] = 0
            skin_wt_u16[vi * 4] = 65535
            continue
        q = [int(round((w / tot) * 65535.0)) for _, w in top4]
        diff = 65535 - sum(q)
        q[0] = max(0, q[0] + diff)
        for k in range(len(top4)):
            skin_idx[vi * 4 + k] = top4[k][0]
            skin_wt_u16[vi * 4 + k] = q[k]

    buf = bytearray()
    buf.extend(skin_idx)
    pad4(buf)
    buf.extend(struct.pack(f"<{len(skin_wt_u16)}H", *skin_wt_u16))
    pad4(buf)
    return bone_defs, buf


def build_target_list() -> list[tuple[str, str, str]]:
    """Lista verificada de targets CC0: (id, category, repo_rel_path)."""
    targets: list[tuple[str, str, str]] = []
    genders = ("female", "male")
    ages = ("baby", "child", "young", "old")
    races = ("african", "asian", "caucasian")
    muscles = ("minmuscle", "averagemuscle", "maxmuscle")
    weights = ("minweight", "averageweight", "maxweight")

    # 1) 24 race-gender-age
    for r in races:
        for g in genders:
            for a in ages:
                tid = f"{r}-{g}-{a}"
                targets.append(
                    (tid, "race", f"src/mpfb/data/targets/macrodetails/{tid}.target.gz")
                )

    # 2) 72 universal macrodetails
    for g in genders:
        for a in ages:
            for m in muscles:
                for w in weights:
                    tid = f"universal-{g}-{a}-{m}-{w}"
                    targets.append(
                        (
                            tid,
                            "macro",
                            f"src/mpfb/data/targets/macrodetails/{tid}.target.gz",
                        )
                    )

    # 3) Altura (16) y proporciones (12) canónicas (averagemuscle-averageweight)
    # para interpolación compacta sin inflar el bundle con 252 copias densas
    for g in genders:
        for a in ages:
            for h in ("minheight", "maxheight"):
                tid = f"{g}-{a}-averagemuscle-averageweight-{h}"
                targets.append(
                    (
                        tid,
                        "height",
                        f"src/mpfb/data/targets/macrodetails/height/{tid}.target.gz",
                    )
                )
    for g in genders:
        for a in ("child", "young", "old"):
            for p in ("uncommonproportions", "idealproportions"):
                tid = f"{g}-{a}-averagemuscle-averageweight-{p}"
                targets.append(
                    (
                        tid,
                        "proportions",
                        f"src/mpfb/data/targets/macrodetails/proportions/{tid}.target.gz",
                    )
                )

    # 4) ~47 targets finos faciales, corporales y de expresión verificados
    fine_paths = [
        ("head-oval", "face", "head/head-oval.target.gz"),
        ("head-round", "face", "head/head-round.target.gz"),
        ("head-square", "face", "head/head-square.target.gz"),
        ("head-fat-incr", "face", "head/head-fat-incr.target.gz"),
        ("head-fat-decr", "face", "head/head-fat-decr.target.gz"),
        ("l-cheek-bones-incr", "face", "cheek/l-cheek-bones-incr.target.gz"),
        ("r-cheek-bones-incr", "face", "cheek/r-cheek-bones-incr.target.gz"),
        ("l-cheek-volume-incr", "face", "cheek/l-cheek-volume-incr.target.gz"),
        ("r-cheek-volume-incr", "face", "cheek/r-cheek-volume-incr.target.gz"),
        ("chin-prominent-incr", "face", "chin/chin-prominent-incr.target.gz"),
        ("chin-width-incr", "face", "chin/chin-width-incr.target.gz"),
        ("chin-width-decr", "face", "chin/chin-width-decr.target.gz"),
        ("chin-jaw-drop-incr", "face", "chin/chin-jaw-drop-incr.target.gz"),
        ("forehead-scale-vert-incr", "face", "forehead/forehead-scale-vert-incr.target.gz"),
        ("eyebrows-trans-up", "face", "eyebrows/eyebrows-trans-up.target.gz"),
        ("eyebrows-trans-down", "face", "eyebrows/eyebrows-trans-down.target.gz"),
        ("l-eye-scale-incr", "face", "eyes/l-eye-scale-incr.target.gz"),
        ("r-eye-scale-incr", "face", "eyes/r-eye-scale-incr.target.gz"),
        ("l-eye-scale-decr", "face", "eyes/l-eye-scale-decr.target.gz"),
        ("r-eye-scale-decr", "face", "eyes/r-eye-scale-decr.target.gz"),
        ("nose-scale-vert-incr", "face", "nose/nose-scale-vert-incr.target.gz"),
        ("nose-scale-vert-decr", "face", "nose/nose-scale-vert-decr.target.gz"),
        ("nose-scale-horiz-incr", "face", "nose/nose-scale-horiz-incr.target.gz"),
        ("nose-scale-horiz-decr", "face", "nose/nose-scale-horiz-decr.target.gz"),
        ("nose-point-up", "face", "nose/nose-point-up.target.gz"),
        ("nose-point-down", "face", "nose/nose-point-down.target.gz"),
        ("nose-hump-incr", "face", "nose/nose-hump-incr.target.gz"),
        ("mouth-scale-horiz-incr", "face", "mouth/mouth-scale-horiz-incr.target.gz"),
        ("mouth-scale-horiz-decr", "face", "mouth/mouth-scale-horiz-decr.target.gz"),
        ("mouth-upperlip-volume-incr", "face", "mouth/mouth-upperlip-volume-incr.target.gz"),
        ("mouth-lowerlip-volume-incr", "face", "mouth/mouth-lowerlip-volume-incr.target.gz"),
        ("l-ear-shape-pointed", "face", "ears/l-ear-shape-pointed.target.gz"),
        ("r-ear-shape-pointed", "face", "ears/r-ear-shape-pointed.target.gz"),
        ("l-ear-scale-incr", "face", "ears/l-ear-scale-incr.target.gz"),
        ("r-ear-scale-incr", "face", "ears/r-ear-scale-incr.target.gz"),
        ("torso-vshape-incr", "body", "torso/torso-vshape-incr.target.gz"),
        ("torso-vshape-decr", "body", "torso/torso-vshape-decr.target.gz"),
        ("torso-muscle-pectoral-incr", "body", "torso/torso-muscle-pectoral-incr.target.gz"),
        ("measure-waist-circ-decr", "body", "torso/measure-waist-circ-decr.target.gz"),
        ("measure-waist-circ-incr", "body", "torso/measure-waist-circ-incr.target.gz"),
        ("measure-hips-circ-incr", "body", "torso/measure-hips-circ-incr.target.gz"),
        ("measure-shoulder-dist-incr", "body", "torso/measure-shoulder-dist-incr.target.gz"),
        ("stomach-pregnant-incr", "body", "stomach/stomach-pregnant-incr.target.gz"),
        ("stomach-tone-incr", "body", "stomach/stomach-tone-incr.target.gz"),
        ("expr-mouth-corner-puller", "expression", "expression/units/caucasian/mouth-corner-puller.target.gz"),
        ("expr-mouth-elevation", "expression", "expression/units/caucasian/mouth-elevation.target.gz"),
        ("expr-mouth-depression", "expression", "expression/units/caucasian/mouth-depression.target.gz"),
        ("expr-eye-left-closure", "expression", "expression/units/caucasian/eye-left-closure.target.gz"),
        ("expr-eye-right-closure", "expression", "expression/units/caucasian/eye-right-closure.target.gz"),
        ("expr-eyebrows-left-up", "expression", "expression/units/caucasian/eyebrows-left-up.target.gz"),
        ("expr-eyebrows-right-up", "expression", "expression/units/caucasian/eyebrows-right-up.target.gz"),
        ("expr-mouth-open", "expression", "expression/units/caucasian/mouth-open.target.gz"),
    ]
    for tid, cat, rel in fine_paths:
        targets.append((tid, cat, f"src/mpfb/data/targets/{rel}"))

    return targets


def parse_target_deltas(raw_gz: bytes, base_vert_count: int) -> list[tuple[int, float, float, float]]:
    text = gzip.decompress(raw_gz).decode("utf-8")
    deltas: list[tuple[int, float, float, float]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("\""):
            continue
        parts = line.split()
        if len(parts) < 4:
            continue
        vi = int(parts[0])
        if 0 <= vi < base_vert_count:
            dx = float(parts[1]) * SCALE_TO_METERS
            dy = float(parts[2]) * SCALE_TO_METERS
            dz = float(parts[3]) * SCALE_TO_METERS
            if abs(dx) > 5e-5 or abs(dy) > 5e-5 or abs(dz) > 5e-5:
                deltas.append((vi, dx, dy, dz))
    deltas.sort(key=lambda t: t[0])
    return deltas


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[mpfb-build] Descargando metadatos, base.obj y rigs CC0 de mpfb2...")

    license_txt = fetch_cached("LICENSE.ASSETS.md").decode("utf-8")
    macro_json = json.loads(
        fetch_cached("src/mpfb/data/targets/macrodetails/macro.json").decode("utf-8")
    )
    obj_txt = fetch_cached("src/mpfb/data/3dobjs/base.obj").decode("utf-8")
    vg_json = json.loads(
        fetch_cached("src/mpfb/data/mesh_metadata/basemesh_vertex_groups.json").decode("utf-8")
    )
    rig_mixamo = json.loads(
        fetch_cached("src/mpfb/data/rigs/standard/rig.mixamo.json").decode("utf-8")
    )
    weights_mixamo = json.loads(
        fetch_cached("src/mpfb/data/rigs/standard/weights.mixamo.json").decode("utf-8")
    )
    rig_ge = json.loads(
        fetch_cached("src/mpfb/data/rigs/standard/rig.game_engine.json").decode("utf-8")
    )
    weights_ge = json.loads(
        fetch_cached("src/mpfb/data/rigs/standard/weights.game_engine.json").decode("utf-8")
    )

    verts, submeshes = parse_base_obj(obj_txt)
    base_vert_count = len(verts)
    print(f"[mpfb-build] base.obj -> {base_vert_count} vértices HM08 (escala {SCALE_TO_METERS} -> metros)")
    for sname in SUBMESH_ORDER:
        sm = submeshes[sname]
        print(
            f"  submesh {sname:8s}: {sm['vertCount']:5d} verts, {sm['triCount']:5d} tris, signedVol={sm['signedVol']:.4f}"
        )

    mixamo_bones, mixamo_skin_buf = compile_rig(
        rig_mixamo, weights_mixamo, vg_json, base_vert_count
    )
    ge_bones, ge_skin_buf = compile_rig(rig_ge, weights_ge, vg_json, base_vert_count)
    print(f"[mpfb-build] Rigs compilados: mixamo={len(mixamo_bones)} huesos, game_engine={len(ge_bones)} huesos")

    base_buf = bytearray()
    flat_pos = [c for v in verts for c in v]
    base_buf.extend(struct.pack(f"<{len(flat_pos)}f", *flat_pos))
    pad4(base_buf)

    submesh_meta: list[dict[str, Any]] = []
    for sname in SUBMESH_ORDER:
        sm = submeshes[sname]
        v2b = sm["vertToBase"]
        uvs = sm["uvs"]
        idx = sm["indices"]
        base_buf.extend(struct.pack(f"<{len(v2b)}H", *v2b))
        pad4(base_buf)
        base_buf.extend(struct.pack(f"<{len(uvs)}f", *uvs))
        pad4(base_buf)
        base_buf.extend(struct.pack(f"<{len(idx)}H", *idx))
        pad4(base_buf)
        submesh_meta.append(
            {
                "name": sname,
                "vertCount": sm["vertCount"],
                "triCount": sm["triCount"],
            }
        )

    base_buf.extend(mixamo_skin_buf)
    base_buf.extend(ge_skin_buf)

    # Descargar y empaquetar targets en paralelo
    target_specs = build_target_list()
    print(f"[mpfb-build] Descargando y cuantizando {len(target_specs)} targets CC0...")

    raw_blobs: dict[str, bytes] = {}
    missing: list[str] = []

    def dl_one(item: tuple[str, str, str]) -> tuple[str, bytes | None, str]:
        tid, _cat, rel = item
        try:
            return tid, fetch_cached(rel), ""
        except Exception as exc:  # noqa: BLE001
            return tid, None, f"{rel}: {exc}"

    with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
        for tid, data, err in pool.map(dl_one, target_specs):
            if data is None:
                missing.append(f"{tid} ({err})")
            else:
                raw_blobs[tid] = data

    if missing:
        print(f"[mpfb-build] ERROR: {len(missing)} targets faltantes:", file=sys.stderr)
        for m in missing[:20]:
            print("  -", m, file=sys.stderr)
        return 1

    targets_buf = bytearray()
    targets_meta: list[dict[str, Any]] = []
    for tid, cat, _rel in target_specs:
        deltas = parse_target_deltas(raw_blobs[tid], base_vert_count)
        max_abs = max((max(abs(dx), abs(dy), abs(dz)) for _, dx, dy, dz in deltas), default=0.0)
        # Escala >= 1e-5 m para garantizar que int16 (-32767..32767) nunca desborde
        q_scale = max(1e-5, max_abs / 32767.0)
        vis: list[int] = []
        dxs: list[int] = []
        dys: list[int] = []
        dzs: list[int] = []
        prev_v = 0
        for vi, dx, dy, dz in deltas:
            vis.append(vi - prev_v)
            prev_v = vi
            dxs.append(max(-32767, min(32767, int(round(dx / q_scale)))))
            dys.append(max(-32767, min(32767, int(round(dy / q_scale)))))
            dzs.append(max(-32767, min(32767, int(round(dz / q_scale)))))
        cnt = len(deltas)
        if cnt:
            targets_buf.extend(struct.pack(f"<{cnt}H", *vis))
            targets_buf.extend(struct.pack(f"<{cnt}h", *dxs))
            targets_buf.extend(struct.pack(f"<{cnt}h", *dys))
            targets_buf.extend(struct.pack(f"<{cnt}h", *dzs))
        targets_meta.append(
            {
                "id": tid,
                "category": cat,
                "count": cnt,
                "scale": float(f"{q_scale:.8g}"),
            }
        )

    # Escribir salidas
    license_out = OUT_DIR / "LICENSE.CC0.txt"
    license_out.write_text(
        "Assets compiled from makehumancommunity/mpfb2 (src/mpfb/data/)\n"
        "Source license: Creative Commons CC0 1.0 Universal (LICENSE.ASSETS.md)\n\n"
        + license_txt,
        encoding="utf-8",
    )

    base_gz_path = OUT_DIR / "base.binz"
    base_gz_path.write_bytes(gzip.compress(bytes(base_buf), compresslevel=9))

    targets_gz_path = OUT_DIR / "targets.binz"
    targets_gz_path.write_bytes(gzip.compress(bytes(targets_buf), compresslevel=9))

    manifest = {
        "version": 1,
        "source": "makehumancommunity/mpfb2 (src/mpfb/data/, CC0 1.0 Universal)",
        "scaleToMeters": SCALE_TO_METERS,
        "baseVertCount": base_vert_count,
        "macro": macro_json,
        "submeshes": submesh_meta,
        "rigs": {
            "mixamo": mixamo_bones,
            "game_engine": ge_bones,
        },
        "targets": targets_meta,
    }
    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, separators=(",", ":")), encoding="utf-8"
    )

    total_kb = (
        base_gz_path.stat().st_size
        + targets_gz_path.stat().st_size
        + manifest_path.stat().st_size
        + license_out.stat().st_size
    ) / 1024.0
    print(f"[mpfb-build] Completado en {OUT_DIR}:")
    print(f"  manifest.json : {manifest_path.stat().st_size / 1024:.1f} KB")
    print(f"  base.binz     : {base_gz_path.stat().st_size / 1024:.1f} KB (raw {len(base_buf)/1024:.1f} KB)")
    print(f"  targets.binz  : {targets_gz_path.stat().st_size / 1024:.1f} KB (raw {len(targets_buf)/1024:.1f} KB, {len(targets_meta)} targets)")
    print(f"  TOTAL paquete : {total_kb / 1024:.2f} MB (0 targets faltantes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
