#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Toyota Auris 2007 (E150, hatchback 5 puertas) -- RUTA B: Python puro.

Genera un .glb sin usar la app salon-3d y sin librerias 3D: solo numpy (malla) y
los modulos estandar struct/json (contenedor GLB escrito a mano).

Medidas reales (fuentes: Parkers, autocade, fichas de catalogo japonesas):
  largo 4220 mm, ancho 1760 mm, alto 1515 mm, batalla 2600 mm,
  vias 1535/1530 mm, neumatico 195/65 R15 -> diametro 635 mm.
Aproximado (no hay planos publicos): la curva exacta de capo, luneta y
parachoques, el reparto de voladizos y los faros.

Ejes internos: X = largo (+X = morro), Y = ancho, Z = altura. Se convierte a
Y-up de glTF al escribir. Colores en lineal (glTF usa baseColorFactor lineal).
"""
import json
import math
import struct
import sys

import numpy as np

# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------

def srgb_a_lineal(c):
    """(r,g,b) 0-1 en sRGB -> lineal, que es lo que pide glTF."""
    out = []
    for v in c:
        if v <= 0.04045:
            out.append(v / 12.92)
        else:
            out.append(((v + 0.055) / 1.055) ** 2.4)
    return out


class Malla:
    """Acumulador de triangulos por material."""

    def __init__(self):
        self.por_material = {}

    def add(self, material, verts, normales, tris):
        acc = self.por_material.setdefault(material, {"v": [], "n": [], "i": []})
        base = len(acc["v"])
        acc["v"].extend([tuple(p) for p in verts])
        acc["n"].extend([tuple(p) for p in normales])
        for t in tris:
            acc["i"].extend([t[0] + base, t[1] + base, t[2] + base])

    def quad_plano(self, material, p0, p1, p2, p3):
        """Cuadrilatero con normal plana (sombreado facetado)."""
        p0, p1, p2, p3 = (np.array(p, dtype=float) for p in (p0, p1, p2, p3))
        n = np.cross(p1 - p0, p3 - p0)
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            return
        n = n / ln
        self.add(material, [p0, p1, p2, p3], [n] * 4, [(0, 1, 2), (0, 2, 3)])

    def caja(self, material, centro, tamano, rot_y=0.0):
        """Caja recta, opcionalmente inclinada alrededor del eje Y (cabeceo)."""
        cx, cy, cz = centro
        sx, sy, sz = (t / 2.0 for t in tamano)
        esquinas = []
        for ex in (-1, 1):
            for ey in (-1, 1):
                for ez in (-1, 1):
                    x, z = ex * sx, ez * sz
                    if rot_y:
                        ca, sa = math.cos(rot_y), math.sin(rot_y)
                        x, z = x * ca + z * sa, -x * sa + z * ca
                    esquinas.append((cx + x, cy + ey * sy, cz + z))
        # indices: [ex][ey][ez] -> ex*4 + ey*2 + ez
        def v(ex, ey, ez):
            return esquinas[ex * 4 + ey * 2 + ez]
        caras = [
            (v(1, 0, 0), v(1, 1, 0), v(1, 1, 1), v(1, 0, 1)),  # +X
            (v(0, 0, 0), v(0, 0, 1), v(0, 1, 1), v(0, 1, 0)),  # -X
            (v(0, 1, 0), v(0, 1, 1), v(1, 1, 1), v(1, 1, 0)),  # +Y
            (v(0, 0, 0), v(1, 0, 0), v(1, 0, 1), v(0, 0, 1)),  # -Y
            (v(0, 0, 1), v(1, 0, 1), v(1, 1, 1), v(0, 1, 1)),  # +Z
            (v(0, 0, 0), v(0, 1, 0), v(1, 1, 0), v(1, 0, 0)),  # -Z
        ]
        for c in caras:
            self.quad_plano(material, *c)

    def cilindro(self, material, centro, radio, largo, eje="y", lados=20,
                 radio_int=0.0, tapas=True):
        """Cilindro (o anillo si radio_int > 0) con normales suaves en el lateral."""
        cx, cy, cz = centro
        h = largo / 2.0

        def punto(ang, r, desp):
            s, c = math.sin(ang), math.cos(ang)
            if eje == "y":
                return (cx + r * c, cy + desp, cz + r * s)
            if eje == "x":
                return (cx + desp, cy + r * c, cz + r * s)
            return (cx + r * c, cy + r * s, cz + desp)

        def normal(ang):
            s, c = math.sin(ang), math.cos(ang)
            if eje == "y":
                return (c, 0.0, s)
            if eje == "x":
                return (0.0, c, s)
            return (c, s, 0.0)

        for radio_act, hacia_fuera in ((radio, 1.0), (radio_int, -1.0)):
            if radio_act <= 0:
                continue
            for k in range(lados):
                a0 = 2 * math.pi * k / lados
                a1 = 2 * math.pi * (k + 1) / lados
                p = [punto(a0, radio_act, -h), punto(a1, radio_act, -h),
                     punto(a1, radio_act, h), punto(a0, radio_act, h)]
                n0 = tuple(c * hacia_fuera for c in normal(a0))
                n1 = tuple(c * hacia_fuera for c in normal(a1))
                if hacia_fuera > 0:
                    self.add(material, p, [n0, n1, n1, n0],
                             [(0, 1, 2), (0, 2, 3)])
                else:
                    self.add(material, p, [n0, n1, n1, n0],
                             [(0, 2, 1), (0, 3, 2)])
        if not tapas:
            return
        eje_n = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}[eje]
        for lado in (-1, 1):
            n = tuple(c * lado for c in eje_n)
            for k in range(lados):
                a0 = 2 * math.pi * k / lados
                a1 = 2 * math.pi * (k + 1) / lados
                if radio_int > 0:
                    p = [punto(a0, radio_int, lado * h), punto(a1, radio_int, lado * h),
                         punto(a1, radio, lado * h), punto(a0, radio, lado * h)]
                else:
                    p = [punto(a0, 0.0, lado * h), punto(a1, 0.0, lado * h),
                         punto(a1, radio, lado * h), punto(a0, radio, lado * h)]
                if lado > 0:
                    self.add(material, p, [n] * 4, [(0, 1, 2), (0, 2, 3)])
                else:
                    self.add(material, p, [n] * 4, [(0, 2, 1), (0, 3, 2)])


# ----------------------------------------------------------------------------
# Materiales
# ----------------------------------------------------------------------------
MATERIALES = {
    "pintura":   {"color": (0.72, 0.74, 0.76), "metal": 0.55, "rug": 0.28},
    "cristal":   {"color": (0.10, 0.13, 0.15), "metal": 0.0,  "rug": 0.06, "alfa": 0.40},
    "goma":      {"color": (0.05, 0.05, 0.055), "metal": 0.0, "rug": 0.85},
    "llanta":    {"color": (0.78, 0.79, 0.80), "metal": 0.95, "rug": 0.22},
    "rejilla":   {"color": (0.06, 0.06, 0.07), "metal": 0.3,  "rug": 0.55},
    "faro":      {"color": (0.86, 0.88, 0.92), "metal": 0.0,  "rug": 0.08, "alfa": 0.65},
    "piloto":    {"color": (0.55, 0.03, 0.03), "metal": 0.0,  "rug": 0.20, "alfa": 0.80},
    "intermit":  {"color": (0.70, 0.30, 0.02), "metal": 0.0,  "rug": 0.20, "alfa": 0.80},
    "matricula": {"color": (0.92, 0.92, 0.90), "metal": 0.0,  "rug": 0.45},
}

# ----------------------------------------------------------------------------
# Carroceria: loft de secciones transversales a lo largo de X
# ----------------------------------------------------------------------------
# (x, semiancho_bajo, semiancho_max, semiancho_techo, z_bajo, z_cintura, z_techo)
ESTACIONES = [
    (-2.020, 0.56, 0.70, 0.60, 0.44, 0.78, 0.90),   # parachoques trasero
    (-1.940, 0.64, 0.80, 0.64, 0.33, 0.92, 1.08),
    (-1.800, 0.70, 0.855, 0.68, 0.295, 0.99, 1.24),  # luneta
    (-1.620, 0.745, 0.875, 0.705, 0.285, 1.005, 1.38),
    (-1.420, 0.765, 0.880, 0.715, 0.280, 1.005, 1.455),  # pilar C
    (-1.150, 0.785, 0.880, 0.720, 0.280, 1.000, 1.500),
    (-0.700, 0.795, 0.880, 0.720, 0.280, 0.995, 1.515),  # techo
    (-0.230, 0.795, 0.880, 0.720, 0.280, 0.995, 1.515),  # pilar B
    ( 0.150, 0.795, 0.880, 0.715, 0.280, 0.995, 1.505),
    ( 0.480, 0.790, 0.880, 0.705, 0.285, 1.000, 1.430),  # pilar A
    ( 0.860, 0.785, 0.880, 0.690, 0.290, 1.015, 1.215),  # parabrisas / base
    ( 1.300, 0.780, 0.880, 0.730, 0.295, 1.045, 1.120),  # eje delantero, capo
    ( 1.720, 0.760, 0.860, 0.735, 0.315, 1.020, 1.075),
    ( 2.010, 0.700, 0.800, 0.700, 0.390, 0.950, 1.000),
    ( 2.200, 0.580, 0.690, 0.590, 0.470, 0.860, 0.915),  # morro
]

# Zonas de cristal en X (el resto de la parte alta es pintura: pilares y techo)
VENTANAS_LATERAL = [(-1.355, -0.300), (-0.160, 0.405)]   # puerta trasera / delantera
PARABRISAS = (0.480, 0.860)
LUNETA = (-1.940, -1.620)


def seccion(est):
    """16 puntos (y, z) cerrados en sentido antihorario visto desde +X."""
    _, hb, hm, ht, zb, zc, zt = est
    zm = (zc + zt) / 2.0
    hh = ht + (hm - ht) * 0.45
    return [
        ( hb,          zb),                       # 0
        ( hm,          zb + 0.25 * (zc - zb)),    # 1
        ( hm,          zc - 0.10),                # 2
        ( hm * 0.975,  zc + 0.02),                # 3  linea de cintura
        ( hh,          zm),                       # 4
        ( ht,          zt - 0.06),                # 5
        ( ht * 0.80,   zt),                       # 6
        ( ht * 0.28,   zt),                       # 7
        (-ht * 0.28,   zt),                       # 8
        (-ht * 0.80,   zt),                       # 9
        (-ht,          zt - 0.06),                # 10
        (-hh,          zm),                       # 11
        (-hm * 0.975,  zc + 0.02),                # 12
        (-hm,          zc - 0.10),                # 13
        (-hm,          zb + 0.25 * (zc - zb)),    # 14
        (-hb,          zb),                       # 15
    ]


def en_rango(x, rangos):
    for a, b in rangos:
        if a <= x <= b:
            return True
    return False


def material_de_arista(j, x_medio):
    """Que material lleva el cuadrilatero del anillo j a la altura x_medio."""
    if j == 15:
        return "goma"                     # bajo del coche
    if j in (3, 4, 11, 12):               # costado por encima de la cintura
        if j in (4, 11) and en_rango(x_medio, VENTANAS_LATERAL):
            return "cristal"
        return "pintura"
    if j in (6, 7, 8):                    # techo / parabrisas / luneta
        if PARABRISAS[0] <= x_medio <= PARABRISAS[1]:
            return "cristal"
        if LUNETA[0] <= x_medio <= LUNETA[1]:
            return "cristal"
        return "pintura"
    return "pintura"


def construir_carroceria(m):
    rejilla = []
    for est in ESTACIONES:
        x = est[0]
        rejilla.append([(x, y, z) for (y, z) in seccion(est)])
    rejilla = np.array(rejilla, dtype=float)   # (n_est, 16, 3)
    n_est, n_anillo = rejilla.shape[0], rejilla.shape[1]

    # Normales suaves: media de las normales de los cuadrilateros vecinos
    normales = np.zeros_like(rejilla)
    for i in range(n_est - 1):
        for j in range(n_anillo):
            j1 = (j + 1) % n_anillo
            p0, p1 = rejilla[i, j], rejilla[i, j1]
            p2, p3 = rejilla[i + 1, j1], rejilla[i + 1, j]
            n = np.cross(p1 - p0, p3 - p0)
            for (a, b) in ((i, j), (i, j1), (i + 1, j1), (i + 1, j)):
                normales[a, b] += n
    for i in range(n_est):
        for j in range(n_anillo):
            ln = np.linalg.norm(normales[i, j])
            if ln > 1e-12:
                normales[i, j] /= ln

    for i in range(n_est - 1):
        x_medio = (rejilla[i, 0, 0] + rejilla[i + 1, 0, 0]) / 2.0
        for j in range(n_anillo):
            j1 = (j + 1) % n_anillo
            mat = material_de_arista(j, x_medio)
            verts = [rejilla[i, j], rejilla[i, j1], rejilla[i + 1, j1], rejilla[i + 1, j]]
            norms = [normales[i, j], normales[i, j1], normales[i + 1, j1], normales[i + 1, j]]
            m.add(mat, verts, norms, [(0, 1, 2), (0, 2, 3)])

    # Tapas de los dos extremos (abanico desde el centro de la seccion)
    for idx, signo in ((0, -1.0), (n_est - 1, 1.0)):
        anillo = rejilla[idx]
        centro = anillo.mean(axis=0)
        n = np.array([signo, 0.0, 0.0])
        for j in range(n_anillo):
            j1 = (j + 1) % n_anillo
            if signo > 0:
                tri = [centro, anillo[j], anillo[j1]]
            else:
                tri = [centro, anillo[j1], anillo[j]]
            m.add("pintura", tri, [n] * 3, [(0, 1, 2)])


# ----------------------------------------------------------------------------
# Ruedas, luces y detalles
# ----------------------------------------------------------------------------
EJE_DEL = 1.300
EJE_TRA = -1.300
R_NEUM = 0.3175          # 195/65 R15 -> 635 mm de diametro
ANCHO_NEUM = 0.195
VIA = 1.5325 / 2.0


def construir_ruedas(m):
    for x in (EJE_DEL, EJE_TRA):
        for lado in (-1, 1):
            y = lado * VIA
            z = R_NEUM
            m.cilindro("goma", (x, y, z), R_NEUM, ANCHO_NEUM, eje="y", lados=24,
                       radio_int=0.196, tapas=True)
            m.cilindro("llanta", (x, y, z), 0.196, ANCHO_NEUM * 0.82, eje="y", lados=24,
                       tapas=True)
            # radios
            for k in range(5):
                a = 2 * math.pi * k / 5 + 0.3
                m.caja("llanta",
                       (x + 0.10 * math.cos(a), y + lado * 0.082, z + 0.10 * math.sin(a)),
                       (0.165, 0.022, 0.030), rot_y=-a)
            m.cilindro("llanta", (x, y + lado * 0.085, z), 0.055, 0.020, eje="y", lados=16)
            # pasos de rueda (arco de pintura sobre el neumatico)
            for k in range(9):
                a0 = math.pi * k / 9
                a1 = math.pi * (k + 1) / 9
                r = R_NEUM + 0.035
                p0 = (x + r * math.cos(a0), lado * 0.885, z + r * math.sin(a0))
                p1 = (x + r * math.cos(a1), lado * 0.885, z + r * math.sin(a1))
                p2 = (x + r * math.cos(a1), lado * 0.805, z + r * math.sin(a1))
                p3 = (x + r * math.cos(a0), lado * 0.805, z + r * math.sin(a0))
                if lado > 0:
                    m.quad_plano("goma", p0, p1, p2, p3)
                else:
                    m.quad_plano("goma", p3, p2, p1, p0)


def construir_detalles(m):
    # Parrilla superior e inferior + paragolpes delantero
    m.caja("rejilla", (2.185, 0.0, 0.86), (0.07, 0.86, 0.085))
    m.caja("rejilla", (2.145, 0.0, 0.615), (0.10, 1.02, 0.20))
    m.caja("matricula", (2.175, 0.0, 0.60), (0.05, 0.52, 0.12))
    # Faros: dos cuñas alargadas hacia el guardabarros
    for lado in (-1, 1):
        m.caja("faro", (2.085, lado * 0.60, 0.955), (0.26, 0.36, 0.17), rot_y=0.22)
        m.caja("intermit", (2.125, lado * 0.745, 0.915), (0.14, 0.14, 0.12))
    # Pilotos traseros: verticales, suben por el pilar C (rasgo del E150)
    for lado in (-1, 1):
        m.caja("piloto", (-1.975, lado * 0.655, 0.96), (0.14, 0.20, 0.34))
        m.caja("piloto", (-1.915, lado * 0.70, 1.19), (0.13, 0.14, 0.26), rot_y=-0.35)
    m.caja("rejilla", (-2.035, 0.0, 0.60), (0.08, 1.30, 0.26))
    m.caja("matricula", (-2.045, 0.0, 0.80), (0.04, 0.52, 0.12))
    # Espejos retrovisores
    for lado in (-1, 1):
        m.caja("pintura", (0.62, lado * 0.95, 1.075), (0.19, 0.14, 0.11), rot_y=0.12)
        m.caja("pintura", (0.56, lado * 0.885, 1.045), (0.10, 0.06, 0.07))
    # Manillas y molduras de los bajos
    for x in (0.28, -0.88):
        for lado in (-1, 1):
            m.caja("pintura", (x, lado * 0.882, 0.955), (0.16, 0.035, 0.045))
    for lado in (-1, 1):
        m.caja("goma", (0.0, lado * 0.862, 0.335), (2.35, 0.06, 0.11))
    # Escobilla y limpiaparabrisas
    m.caja("goma", (0.80, -0.28, 1.115), (0.07, 0.56, 0.035), rot_y=0.25)
    m.caja("goma", (0.80, 0.34, 1.115), (0.07, 0.48, 0.035), rot_y=0.25)
    # Antena de aleta en el techo trasero
    m.caja("goma", (-1.33, 0.0, 1.527), (0.16, 0.05, 0.035))


# ----------------------------------------------------------------------------
# Escritura del GLB (contenedor a mano: header + chunk JSON + chunk BIN)
# ----------------------------------------------------------------------------

def escribir_glb(malla, ruta):
    buffer = bytearray()
    vistas, accesores, primitivas, materiales = [], [], [], []
    indice_material = {}

    def alinear():
        while len(buffer) % 4:
            buffer.append(0)

    for nombre, acc in malla.por_material.items():
        if nombre not in indice_material:
            m = MATERIALES[nombre]
            pbr = {
                "baseColorFactor": srgb_a_lineal(m["color"]) + [m.get("alfa", 1.0)],
                "metallicFactor": m["metal"],
                "roughnessFactor": m["rug"],
            }
            mat = {"name": nombre, "pbrMetallicRoughness": pbr, "doubleSided": True}
            if m.get("alfa", 1.0) < 1.0:
                mat["alphaMode"] = "BLEND"
            indice_material[nombre] = len(materiales)
            materiales.append(mat)

        pos = np.array(acc["v"], dtype=np.float32)
        nor = np.array(acc["n"], dtype=np.float32)
        idx = np.array(acc["i"], dtype=np.uint32)

        # Z-up (interno) -> Y-up (glTF): (x, y, z) -> (x, z, -y)
        pos = np.stack([pos[:, 0], pos[:, 2], -pos[:, 1]], axis=1)
        nor = np.stack([nor[:, 0], nor[:, 2], -nor[:, 1]], axis=1)

        ids = []
        for datos, tipo, comp in ((pos, "VEC3", 5126), (nor, "VEC3", 5126),
                                  (idx, "SCALAR", 5125)):
            alinear()
            off = len(buffer)
            buffer.extend(datos.tobytes())
            vistas.append({"buffer": 0, "byteOffset": off,
                           "byteLength": len(buffer) - off})
            a = {"bufferView": len(vistas) - 1, "componentType": comp,
                 "count": int(datos.shape[0]), "type": tipo}
            if tipo == "VEC3":
                a["min"] = [float(v) for v in datos.min(axis=0)]
                a["max"] = [float(v) for v in datos.max(axis=0)]
            else:
                a["min"] = [int(datos.min())]
                a["max"] = [int(datos.max())]
            accesores.append(a)
            ids.append(len(accesores) - 1)

        primitivas.append({
            "attributes": {"POSITION": ids[0], "NORMAL": ids[1]},
            "indices": ids[2],
            "material": indice_material[nombre],
        })

    alinear()
    gltf = {
        "asset": {"version": "2.0", "generator": "auris_python_puro.py (numpy + struct)"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "Toyota_Auris_2007"}],
        "meshes": [{"name": "Auris_E150", "primitives": primitivas}],
        "materials": materiales,
        "accessors": accesores,
        "bufferViews": vistas,
        "buffers": [{"byteLength": len(buffer)}],
    }

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_bytes += b" " * ((4 - len(json_bytes) % 4) % 4)
    total = 12 + 8 + len(json_bytes) + 8 + len(buffer)
    with open(ruta, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        f.write(json_bytes)
        f.write(struct.pack("<II", len(buffer), 0x004E4942))
        f.write(buffer)
    return total, gltf


def main():
    ruta = sys.argv[1] if len(sys.argv) > 1 else "auris_python_puro.glb"
    m = Malla()
    construir_carroceria(m)
    construir_ruedas(m)
    construir_detalles(m)
    total, gltf = escribir_glb(m, ruta)

    tris = sum(a["count"] for i, a in enumerate(gltf["accessors"])
               if a["type"] == "SCALAR") // 3
    verts = sum(len(v["v"]) for v in m.por_material.values())
    print("GLB:         " + ruta)
    print("Materiales:  %d (%s)" % (len(gltf["materials"]),
                                    ", ".join(m.por_material.keys())))
    print("Piezas:      %d primitivas" % len(gltf["meshes"][0]["primitives"]))
    print("Vertices:    %d" % verts)
    print("Triangulos:  %d" % tris)
    print("Tamano:      %.2f MB (%d bytes)" % (total / 1048576.0, total))


if __name__ == "__main__":
    main()
