"""
Shim CPython completo de Blender (bpy, bmesh, mathutils, salon, srgb, hex_color)
para ejecución real en Pyodide + NumPy dentro de CelShade Studio 3D.
Genera metadatos JSON compactos y buffers binarios tipados (float32 / uint32)
para transferencia directa a Three.js y Manifold/xatlas WASM.
"""

import builtins
import json
import math
import sys
import types

try:
    import numpy as np
    _HAS_NUMPY = True
except Exception:
    np = None
    _HAS_NUMPY = False


def _srgb_channel_to_linear(c):
    c = max(0.0, min(1.0, float(c)))
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def hex_color(hex_val="#ffffff", a=1.0):
    if isinstance(hex_val, (int, float)):
        val = int(hex_val) & 0xFFFFFF
        r = ((val >> 16) & 0xFF) / 255.0
        g = ((val >> 8) & 0xFF) / 255.0
        b = (val & 0xFF) / 255.0
        return (
            _srgb_channel_to_linear(r),
            _srgb_channel_to_linear(g),
            _srgb_channel_to_linear(b),
            max(0.0, min(1.0, float(a))),
        )
    s = str(hex_val or "#ffffff").strip()
    if s.startswith("#"):
        s = s[1:]
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    alpha = max(0.0, min(1.0, float(a)))
    if len(s) == 8:
        alpha = int(s[6:8], 16) / 255.0
        s = s[:6]
    if len(s) != 6:
        return (1.0, 1.0, 1.0, alpha)
    r = int(s[0:2], 16) / 255.0
    g = int(s[2:4], 16) / 255.0
    b = int(s[4:6], 16) / 255.0
    return (
        _srgb_channel_to_linear(r),
        _srgb_channel_to_linear(g),
        _srgb_channel_to_linear(b),
        alpha,
    )


def srgb(*args):
    if not args:
        return (1.0, 1.0, 1.0, 1.0)
    if isinstance(args[0], str):
        a = args[1] if len(args) > 1 else 1.0
        return hex_color(args[0], a)
    if isinstance(args[0], (tuple, list)):
        seq = list(args[0])
        r = float(seq[0]) if len(seq) > 0 else 0.0
        g = float(seq[1]) if len(seq) > 1 else 0.0
        b = float(seq[2]) if len(seq) > 2 else 0.0
        a = float(seq[3]) if len(seq) > 3 else (float(args[1]) if len(args) > 1 else 1.0)
    else:
        r = float(args[0]) if len(args) > 0 else 0.0
        g = float(args[1]) if len(args) > 1 else 0.0
        b = float(args[2]) if len(args) > 2 else 0.0
        a = float(args[3]) if len(args) > 3 else 1.0
    if max(r, g, b) > 1.05:
        r, g, b = r / 255.0, g / 255.0, b / 255.0
    return (
        _srgb_channel_to_linear(r),
        _srgb_channel_to_linear(g),
        _srgb_channel_to_linear(b),
        max(0.0, min(1.0, a)),
    )


builtins.srgb = srgb
builtins.hex_color = hex_color


def _to_float_list(v, length=3, default=0.0):
    if v is None:
        return [default] * length
    if isinstance(v, (int, float)):
        return [float(v)] * length
    if hasattr(v, "tolist"):
        v = v.tolist()
    vals = [float(x) for x in v]
    while len(vals) < length:
        vals.append(default)
    return vals[:length]


# ==============================================================================
# mathutils
# ==============================================================================


class Vector:
    __slots__ = ("_data",)

    def __init__(self, coords=(0.0, 0.0, 0.0)):
        if isinstance(coords, Vector):
            self._data = list(coords._data)
        elif isinstance(coords, (int, float)):
            self._data = [float(coords), float(coords), float(coords)]
        else:
            if hasattr(coords, "tolist"):
                coords = coords.tolist()
            self._data = [float(x) for x in coords]
            if len(self._data) < 3:
                self._data.extend([0.0] * (3 - len(self._data)))

    @property
    def x(self):
        return self._data[0]

    @x.setter
    def x(self, val):
        self._data[0] = float(val)

    @property
    def y(self):
        return self._data[1]

    @y.setter
    def y(self, val):
        self._data[1] = float(val)

    @property
    def z(self):
        return self._data[2] if len(self._data) > 2 else 0.0

    @z.setter
    def z(self, val):
        if len(self._data) < 3:
            self._data.extend([0.0] * (3 - len(self._data)))
        self._data[2] = float(val)

    @property
    def w(self):
        return self._data[3] if len(self._data) > 3 else 1.0

    @w.setter
    def w(self, val):
        while len(self._data) < 4:
            self._data.append(1.0)
        self._data[3] = float(val)

    @property
    def length(self):
        return math.sqrt(sum(c * c for c in self._data))

    @property
    def length_squared(self):
        return sum(c * c for c in self._data)

    def copy(self):
        return Vector(self._data)

    def normalize(self):
        l = self.length
        if l > 1e-12:
            self._data = [c / l for c in self._data]

    def normalized(self):
        out = self.copy()
        out.normalize()
        return out

    def dot(self, other):
        o = Vector(other)
        return sum(a * b for a, b in zip(self._data, o._data))

    def cross(self, other):
        o = Vector(other)
        ax, ay, az = self.x, self.y, self.z
        bx, by, bz = o.x, o.y, o.z
        return Vector((ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx))

    def lerp(self, other, factor):
        o = Vector(other)
        t = float(factor)
        return Vector([a * (1.0 - t) + b * t for a, b in zip(self._data, o._data)])

    def __len__(self):
        return len(self._data)

    def __getitem__(self, idx):
        return self._data[idx]

    def __setitem__(self, idx, val):
        self._data[idx] = float(val)

    def __iter__(self):
        return iter(self._data)

    def __add__(self, other):
        o = Vector(other)
        return Vector([a + b for a, b in zip(self._data, o._data)])

    def __radd__(self, other):
        return Vector(other).__add__(self)

    def __sub__(self, other):
        o = Vector(other)
        return Vector([a - b for a, b in zip(self._data, o._data)])

    def __rsub__(self, other):
        return Vector(other).__sub__(self)

    def __neg__(self):
        return Vector([-c for c in self._data])

    def __mul__(self, other):
        if isinstance(other, (int, float)):
            s = float(other)
            return Vector([c * s for c in self._data])
        o = Vector(other)
        return Vector([a * b for a, b in zip(self._data, o._data)])

    def __rmul__(self, other):
        return self.__mul__(other)

    def __truediv__(self, other):
        s = float(other)
        return Vector([c / s for c in self._data])

    def to_tuple(self):
        return tuple(self._data)

    def __repr__(self):
        return f"Vector({tuple(round(c, 4) for c in self._data)})"


class Euler:
    def __init__(self, rot=(0.0, 0.0, 0.0), order="XYZ"):
        vals = _to_float_list(rot, 3, 0.0)
        self.x, self.y, self.z = vals[0], vals[1], vals[2]
        self.order = str(order or "XYZ")

    def __iter__(self):
        return iter((self.x, self.y, self.z))

    def __len__(self):
        return 3

    def __getitem__(self, idx):
        return (self.x, self.y, self.z)[idx]

    def __setitem__(self, idx, val):
        arr = [self.x, self.y, self.z]
        arr[idx] = float(val)
        self.x, self.y, self.z = arr

    def copy(self):
        return Euler((self.x, self.y, self.z), self.order)

    def to_quaternion(self):
        cx, sx = math.cos(self.x * 0.5), math.sin(self.x * 0.5)
        cy, sy = math.cos(self.y * 0.5), math.sin(self.y * 0.5)
        cz, sz = math.cos(self.z * 0.5), math.sin(self.z * 0.5)
        w = cx * cy * cz + sx * sy * sz
        x = sx * cy * cz - cx * sy * sz
        y = cx * sy * cz + sx * cy * sz
        z = cx * cy * sz - sx * sy * cz
        return Quaternion((w, x, y, z))


class Quaternion:
    def __init__(self, vals=(1.0, 0.0, 0.0, 0.0)):
        if hasattr(vals, "tolist"):
            vals = vals.tolist()
        v = [float(c) for c in vals]
        if len(v) == 3:
            self.w, self.x, self.y, self.z = 1.0, v[0], v[1], v[2]
        else:
            self.w, self.x, self.y, self.z = v[0], v[1], v[2], v[3]

    def __iter__(self):
        return iter((self.w, self.x, self.y, self.z))

    def __len__(self):
        return 4

    def normalized(self):
        n = math.sqrt(self.w * self.w + self.x * self.x + self.y * self.y + self.z * self.z)
        if n < 1e-12:
            return Quaternion((1.0, 0.0, 0.0, 0.0))
        return Quaternion((self.w / n, self.x / n, self.y / n, self.z / n))


class Matrix:
    def __init__(self, rows=None):
        if rows is None:
            self.rows = [
                [1.0, 0.0, 0.0, 0.0],
                [0.0, 1.0, 0.0, 0.0],
                [0.0, 0.0, 1.0, 0.0],
                [0.0, 0.0, 0.0, 1.0],
            ]
        else:
            self.rows = [[float(c) for c in r] for r in rows]

    @classmethod
    def Identity(cls, size=4):
        return cls([[1.0 if i == j else 0.0 for j in range(size)] for i in range(size)])

    @classmethod
    def Translation(cls, vec):
        v = Vector(vec)
        return cls([
            [1.0, 0.0, 0.0, v.x],
            [0.0, 1.0, 0.0, v.y],
            [0.0, 0.0, 1.0, v.z],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @classmethod
    def Scale(cls, factor, size=4, axis=None):
        f = float(factor)
        if axis is None:
            m = cls.Identity(size)
            for i in range(min(3, size)):
                m.rows[i][i] = f
            return m
        ax = Vector(axis).normalized()
        s = f - 1.0
        ux, uy, uz = ax.x, ax.y, ax.z
        return cls([
            [1 + s * ux * ux, s * ux * uy, s * ux * uz, 0.0],
            [s * uy * ux, 1 + s * uy * uy, s * uy * uz, 0.0],
            [s * uz * ux, s * uz * uy, 1 + s * uz * uz, 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    @classmethod
    def Rotation(cls, angle, size=4, axis="Z"):
        c = math.cos(float(angle))
        s = math.sin(float(angle))
        if isinstance(axis, str):
            ax = axis.upper()
            if ax == "X":
                r = [[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]]
            elif ax == "Y":
                r = [[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]]
            else:
                r = [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]
        else:
            u = Vector(axis).normalized()
            ux, uy, uz = u.x, u.y, u.z
            t = 1.0 - c
            r = [
                [t * ux * ux + c, t * ux * uy - s * uz, t * ux * uz + s * uy],
                [t * ux * uy + s * uz, t * uy * uy + c, t * uy * uz - s * ux],
                [t * ux * uz - s * uy, t * uy * uz + s * ux, t * uz * uz + c],
            ]
        if size == 3:
            return cls(r)
        return cls([
            [r[0][0], r[0][1], r[0][2], 0.0],
            [r[1][0], r[1][1], r[1][2], 0.0],
            [r[2][0], r[2][1], r[2][2], 0.0],
            [0.0, 0.0, 0.0, 1.0],
        ])

    def _to_4x4(self):
        n = len(self.rows)
        if n == 4:
            return self.rows
        m = [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]
        for i in range(n):
            for j in range(len(self.rows[i])):
                m[i][j] = self.rows[i][j]
        return m

    def __matmul__(self, other):
        if isinstance(other, Vector):
            m = self._to_4x4()
            x, y, z = other.x, other.y, other.z
            return Vector((
                m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
                m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
                m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
            ))
        if isinstance(other, Matrix):
            a = self._to_4x4()
            b = other._to_4x4()
            out = [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
            return Matrix(out)
        raise TypeError("Multiplicación Matrix no soportada")

    def __mul__(self, other):
        return self.__matmul__(other)

    def copy(self):
        return Matrix([list(r) for r in self.rows])


mathutils_mod = types.ModuleType("mathutils")
mathutils_mod.Vector = Vector
mathutils_mod.Euler = Euler
mathutils_mod.Quaternion = Quaternion
mathutils_mod.Matrix = Matrix
sys.modules["mathutils"] = mathutils_mod


# ==============================================================================
# Estado global de escena en Pyodide
# ==============================================================================


class _NamedCollection(list):
    def __init__(self, factory=None):
        super().__init__()
        self._factory = factory

    def _unique_name(self, base):
        existing = {item.name for item in self}
        if base not in existing:
            return base
        i = 1
        while f"{base}.{i:03d}" in existing:
            i += 1
        return f"{base}.{i:03d}"

    def new(self, name="Item", *args, **kwargs):
        if self._factory is None:
            raise NotImplementedError("Collection has no factory")
        unique = self._unique_name(str(name or "Item"))
        obj = self._factory(unique, *args, **kwargs)
        self.append(obj)
        return obj

    def get(self, key, default=None):
        for item in self:
            if getattr(item, "name", None) == key:
                return item
        return default

    def find(self, key):
        for idx, item in enumerate(self):
            if getattr(item, "name", None) == key:
                return idx
        return -1

    def remove(self, item, do_unlink=True):
        if item in self:
            super().remove(item)

    def keys(self):
        return [getattr(item, "name", str(i)) for i, item in enumerate(self)]

    def values(self):
        return list(self)

    def items(self):
        return [(getattr(item, "name", str(i)), item) for i, item in enumerate(self)]

    def __getitem__(self, key):
        if isinstance(key, str):
            found = self.get(key)
            if found is None:
                raise KeyError(key)
            return found
        return super().__getitem__(key)

    def __contains__(self, key):
        if isinstance(key, str):
            return self.get(key) is not None
        return super().__contains__(key)


class _ShaderInput:
    def __init__(self, name, default_value):
        self.name = name
        self.default_value = default_value


class _ShaderNode:
    def __init__(self, node_type, name):
        self.type = node_type
        self.name = name
        self.bl_idname = node_type
        self.image = None
        self.color_ramp = _ColorRamp()
        self.inputs = _NodeInputsDict({
            "Base Color": _ShaderInput("Base Color", (0.8, 0.8, 0.8, 1.0)),
            "Color": _ShaderInput("Color", (0.8, 0.8, 0.8, 1.0)),
            "Metallic": _ShaderInput("Metallic", 0.15),
            "Roughness": _ShaderInput("Roughness", 0.4),
            "Emission Color": _ShaderInput("Emission Color", (0.0, 0.0, 0.0, 1.0)),
            "Emission": _ShaderInput("Emission", (0.0, 0.0, 0.0, 1.0)),
            "Emission Strength": _ShaderInput("Emission Strength", 0.0),
            "Alpha": _ShaderInput("Alpha", 1.0),
            "IOR": _ShaderInput("IOR", 1.45),
            "Transmission Weight": _ShaderInput("Transmission Weight", 0.0),
            "Transmission": _ShaderInput("Transmission", 0.0),
            "Coat Weight": _ShaderInput("Coat Weight", 0.0),
            "Clearcoat": _ShaderInput("Clearcoat", 0.0),
            "Strength": _ShaderInput("Strength", 1.0),
            "Scale": _ShaderInput("Scale", 1.0),
            "Texture": _ShaderInput("Texture", ""),
        })
        self.outputs = _NodeInputsDict({
            "BSDF": _ShaderInput("BSDF", None),
            "Color": _ShaderInput("Color", (1.0, 1.0, 1.0, 1.0)),
            "Surface": _ShaderInput("Surface", None),
        })


class _ColorRampElement:
    def __init__(self, pos=0.0, color=(1.0, 1.0, 1.0, 1.0)):
        self.position = float(pos)
        self.color = tuple(color)


class _ColorRampElements(list):
    def new(self, position=0.5):
        el = _ColorRampElement(position, (1.0, 1.0, 1.0, 1.0))
        self.append(el)
        return el


class _ColorRamp:
    def __init__(self):
        self.elements = _ColorRampElements([
            _ColorRampElement(0.0, (0.0, 0.0, 0.0, 1.0)),
            _ColorRampElement(1.0, (1.0, 1.0, 1.0, 1.0)),
        ])


class _NodeInputsDict(dict):
    def __getitem__(self, key):
        if key not in self:
            self[key] = _ShaderInput(str(key), 0.0)
        return super().__getitem__(key)


class _NodesCollection(_NamedCollection):
    def new(self, type="ShaderNodeBsdfPrincipled"):
        n = _ShaderNode(type, type)
        self.append(n)
        return n


class _LinksCollection(list):
    def new(self, from_socket, to_socket):
        link = (from_socket, to_socket)
        self.append(link)
        return link


class _NodeTree:
    def __init__(self):
        self.nodes = _NodesCollection()
        bsdf = _ShaderNode("ShaderNodeBsdfPrincipled", "Principled BSDF")
        out = _ShaderNode("ShaderNodeOutputMaterial", "Material Output")
        self.nodes.append(bsdf)
        self.nodes.append(out)
        self.links = _LinksCollection()


class _Material:
    def __init__(self, name):
        self.name = name
        self.use_nodes = True
        self.node_tree = _NodeTree()
        self._diffuse_color = (0.8, 0.8, 0.8, 1.0)
        self._metallic = 0.15
        self._roughness = 0.4
        self.texture = ""
        self.texture_repeat = 2.0
        self.bump_strength = 0.8
        self.color_map = ""
        self.color_map_scale = 3.0
        self.blend_method = "OPAQUE"

    @property
    def diffuse_color(self):
        return self._diffuse_color

    @diffuse_color.setter
    def diffuse_color(self, val):
        col = tuple(_to_float_list(val, 4, 1.0))
        self._diffuse_color = col
        bsdf = self.node_tree.nodes.get("Principled BSDF") if self.node_tree else None
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = col

    @property
    def metallic(self):
        return self._metallic

    @metallic.setter
    def metallic(self, val):
        self._metallic = float(val)
        bsdf = self.node_tree.nodes.get("Principled BSDF") if self.node_tree else None
        if bsdf is not None:
            bsdf.inputs["Metallic"].default_value = self._metallic

    @property
    def roughness(self):
        return self._roughness

    @roughness.setter
    def roughness(self, val):
        self._roughness = float(val)
        bsdf = self.node_tree.nodes.get("Principled BSDF") if self.node_tree else None
        if bsdf is not None:
            bsdf.inputs["Roughness"].default_value = self._roughness

    def to_spec(self):
        bsdf = self.node_tree.nodes.get("Principled BSDF") if self.use_nodes else None
        base_col = list(self.diffuse_color)
        metallic = float(self.metallic)
        roughness = float(self.roughness)
        em_col = [0.0, 0.0, 0.0, 1.0]
        em_str = 0.0
        alpha = base_col[3] if len(base_col) >= 4 else 1.0
        ior = 1.45
        transmission = 0.0
        clearcoat = 0.0
        tex_pattern = self.texture or ""
        color_map = self.color_map or ""

        if bsdf is not None:
            inp = bsdf.inputs
            bc = inp["Base Color"].default_value
            if isinstance(bc, (tuple, list)) and len(bc) >= 3:
                base_col = [float(x) for x in bc[:4]]
                if len(base_col) == 3:
                    base_col.append(1.0)
            metallic = float(inp["Metallic"].default_value)
            roughness = float(inp["Roughness"].default_value)
            ec = inp["Emission Color"].default_value
            if not isinstance(ec, (tuple, list)) or sum(float(x) for x in ec[:3]) == 0.0:
                ec = inp["Emission"].default_value
            if isinstance(ec, (tuple, list)) and len(ec) >= 3:
                em_col = [float(x) for x in ec[:4]]
            em_str = float(inp["Emission Strength"].default_value)
            alpha = float(inp["Alpha"].default_value)
            ior = float(inp["IOR"].default_value)
            tr = float(inp["Transmission Weight"].default_value) or float(inp["Transmission"].default_value)
            transmission = float(tr)
            cc = float(inp["Coat Weight"].default_value) or float(inp["Clearcoat"].default_value)
            clearcoat = float(cc)
            tval = inp["Texture"].default_value
            if tval and not tex_pattern:
                tex_pattern = str(tval)

        if not color_map and self.node_tree is not None:
            for node in self.node_tree.nodes:
                if "TexImage" in str(node.type) and node.image is not None:
                    color_map = getattr(node.image, "filepath", "") or getattr(node.image, "name", "")
                    if color_map:
                        break

        return {
            "name": self.name,
            "color": base_col[:3],
            "alpha": alpha,
            "metallic": metallic,
            "roughness": roughness,
            "emissionColor": em_col[:3],
            "emissionStrength": em_str,
            "ior": ior,
            "transmission": transmission,
            "clearcoat": clearcoat,
            "texture": tex_pattern,
            "textureRepeat": float(self.texture_repeat),
            "bumpStrength": float(self.bump_strength),
            "colorMap": color_map,
            "colorMapScale": float(self.color_map_scale),
        }


class _Image:
    def __init__(self, name, width=256, height=256, filepath=""):
        self.name = name
        self.size = [int(width), int(height)]
        self.filepath = filepath or name


class _ImagesCollection(_NamedCollection):
    def new(self, name="Image", width=256, height=256, alpha=True):
        img = _Image(self._unique_name(name), width, height, name)
        self.append(img)
        return img

    def load(self, filepath, check_existing=False):
        if check_existing:
            for item in self:
                if item.filepath == filepath:
                    return item
        name = str(filepath).split("/")[-1] or str(filepath)
        img = _Image(self._unique_name(name), 512, 512, str(filepath))
        self.append(img)
        return img


class _MeshMaterials(list):
    pass


class _MeshPoly:
    def __init__(self, idx, vert_indices):
        self.index = idx
        self.vertices = tuple(vert_indices)
        self.use_smooth = True


class _MeshVert:
    def __init__(self, mesh, idx):
        self._mesh = mesh
        self.index = idx

    @property
    def co(self):
        return Vector(self._mesh._verts[self.index])

    @co.setter
    def co(self, val):
        self._mesh._verts[self.index] = _to_float_list(val, 3)


class _MeshVertsProxy:
    def __init__(self, mesh):
        self._mesh = mesh

    def __len__(self):
        if self._mesh._np_verts is not None:
            return int(self._mesh._np_verts.shape[0])
        return len(self._mesh._verts)

    def __iter__(self):
        self._mesh._materialize_lists()
        for i in range(len(self._mesh._verts)):
            yield _MeshVert(self._mesh, i)

    def __getitem__(self, idx):
        self._mesh._materialize_lists()
        return _MeshVert(self._mesh, idx)


class _MeshPolysProxy:
    def __init__(self, mesh):
        self._mesh = mesh

    def __len__(self):
        if self._mesh._np_tris is not None:
            return int(self._mesh._np_tris.shape[0])
        return len(self._mesh._faces)

    def __iter__(self):
        self._mesh._materialize_lists()
        for i, f in enumerate(self._mesh._faces):
            yield _MeshPoly(i, f)


class _Mesh:
    def __init__(self, name):
        self.name = name
        self.materials = _MeshMaterials()
        self._verts = []
        self._edges = []
        self._faces = []
        self._np_verts = None  # numpy float32 (N, 3)
        self._np_tris = None   # numpy uint32 (T, 3)
        self._primitive = None
        self._procedural = None
        self.use_auto_smooth = False
        self.auto_smooth_angle = math.radians(35.0)
        self.vertices = _MeshVertsProxy(self)
        self.polygons = _MeshPolysProxy(self)

    def _materialize_lists(self):
        if self._np_verts is not None and not self._verts:
            self._verts = self._np_verts.tolist()
            self._np_verts = None
        if self._np_tris is not None and not self._faces:
            self._faces = self._np_tris.tolist()
            self._np_tris = None

    def from_pydata(self, vertices, edges, faces):
        self._primitive = None
        self._procedural = None
        if _HAS_NUMPY and isinstance(vertices, np.ndarray):
            arr = np.asarray(vertices, dtype=np.float32)
            if arr.ndim == 2 and arr.shape[1] >= 3:
                self._np_verts = np.ascontiguousarray(arr[:, :3], dtype="<f4")
                self._verts = []
            else:
                self._np_verts = None
                self._verts = [_to_float_list(v, 3) for v in vertices]
        else:
            self._np_verts = None
            self._verts = [_to_float_list(v, 3) for v in (vertices or [])]

        self._edges = list(edges or [])

        if _HAS_NUMPY and isinstance(faces, np.ndarray) and faces.ndim == 2:
            farr = np.asarray(faces, dtype=np.uint32)
            if farr.shape[1] == 3:
                self._np_tris = np.ascontiguousarray(farr, dtype="<u4")
                self._faces = []
            elif farr.shape[1] == 4:
                t1 = farr[:, [0, 1, 2]]
                t2 = farr[:, [0, 2, 3]]
                stacked = np.empty((farr.shape[0] * 2, 3), dtype="<u4")
                stacked[0::2] = t1
                stacked[1::2] = t2
                self._np_tris = stacked
                self._faces = []
            else:
                self._np_tris = None
                self._faces = [list(map(int, row)) for row in farr]
        else:
            self._np_tris = None
            self._faces = [list(map(int, f)) for f in (faces or [])]

    def update(self, calc_edges=False, calc_edges_loose=False):
        pass

    def calc_normals(self):
        pass

    def export_geometry(self, buf_id, buffers):
        if self._procedural is not None:
            proc = dict(self._procedural)
            if "_field_arr" in proc:
                arr = proc.pop("_field_arr")
                fkey = f"{buf_id}_field"
                buffers[fkey] = arr.tobytes()
                proc["fieldBufferKey"] = fkey
            return {"kind": "procedural", "procedural": proc}

        if self._primitive is not None:
            return {"kind": "primitive", "primitive": dict(self._primitive)}

        # Malla explícita (from_pydata / bmesh)
        if _HAS_NUMPY:
            if self._np_verts is not None:
                v_arr = self._np_verts
            else:
                v_arr = (
                    np.asarray(self._verts, dtype="<f4")
                    if self._verts
                    else np.zeros((0, 3), dtype="<f4")
                )

            if self._np_tris is not None:
                t_arr = self._np_tris
            else:
                tris = []
                for f in self._faces:
                    if len(f) < 3:
                        continue
                    for k in range(1, len(f) - 1):
                        tris.append((f[0], f[k], f[k + 1]))
                t_arr = (
                    np.asarray(tris, dtype="<u4")
                    if tris
                    else np.zeros((0, 3), dtype="<u4")
                )
            v_key = f"{buf_id}_pos"
            i_key = f"{buf_id}_idx"
            buffers[v_key] = np.ascontiguousarray(v_arr, dtype="<f4").tobytes()
            buffers[i_key] = np.ascontiguousarray(t_arr, dtype="<u4").tobytes()
            return {
                "kind": "buffers",
                "posKey": v_key,
                "idxKey": i_key,
                "vertexCount": int(v_arr.shape[0]),
                "triCount": int(t_arr.shape[0]),
            }

        # Fallback sin NumPy (array.array)
        import array
        flat_v = array.array("f")
        for v in self._verts:
            flat_v.extend((float(v[0]), float(v[1]), float(v[2])))
        flat_i = array.array("I")
        for f in self._faces:
            if len(f) >= 3:
                for k in range(1, len(f) - 1):
                    flat_i.extend((int(f[0]), int(f[k]), int(f[k + 1])))
        v_key = f"{buf_id}_pos"
        i_key = f"{buf_id}_idx"
        buffers[v_key] = flat_v.tobytes()
        buffers[i_key] = flat_i.tobytes()
        return {
            "kind": "buffers",
            "posKey": v_key,
            "idxKey": i_key,
            "vertexCount": len(self._verts),
            "triCount": len(flat_i) // 3,
        }


class _EditBone:
    def __init__(self, name):
        self.name = name
        self.head = Vector((0.0, 0.0, 0.0))
        self.tail = Vector((0.0, 0.0, 0.25))
        self.parent = None
        self.roll = 0.0
        self.use_connect = False


class _EditBonesCollection(_NamedCollection):
    def new(self, name="Bone"):
        unique = self._unique_name(str(name or "Bone"))
        eb = _EditBone(unique)
        self.append(eb)
        return eb


class _Armature:
    def __init__(self, name="Armature"):
        self.name = name
        self.edit_bones = _EditBonesCollection()
        self.bones = self.edit_bones
        self.show_names = False
        self.display_type = "OCTAHEDRAL"

    def to_spec(self, location=(0.0, 0.0, 0.0)):
        bones_spec = []
        for b in self.edit_bones:
            parent_name = b.parent.name if isinstance(b.parent, _EditBone) else (str(b.parent) if b.parent else None)
            bones_spec.append({
                "name": b.name,
                "parent": parent_name,
                "head": _to_float_list(b.head, 3),
                "tail": _to_float_list(b.tail, 3),
                "roll": float(getattr(b, "roll", 0.0)),
            })
        return {
            "name": self.name,
            "location": _to_float_list(location, 3),
            "bones": bones_spec,
        }


class _Modifier:
    def __init__(self, name, mod_type):
        self.name = name
        self.type = str(mod_type).upper()
        self.operation = "DIFFERENCE"
        self.object = None
        self.levels = 1
        self.render_levels = 1
        self.use_axis = (True, False, False)
        self.use_clip = True
        self.mirror_object = None
        self.thickness = 0.04
        self.offset = -1.0
        self.use_flip_normals = False
        self.material_offset = 0
        self.count = 2
        self.use_relative_offset = True
        self.relative_offset_displace = (1.0, 0.0, 0.0)
        self.use_constant_offset = False
        self.constant_offset_displace = (0.0, 0.0, 0.0)
        self.width = 0.03
        self.segments = 2
        self.show_viewport = True
        self.hide_tool = True
        self.crease_angle = 35.0


class _ModifiersCollection(_NamedCollection):
    def new(self, name="Modifier", type="SUBSURF"):
        mod = _Modifier(self._unique_name(name), type)
        self.append(mod)
        return mod


class _VertexGroup:
    def __init__(self, name, index):
        self.name = name
        self.index = index
        self._weights = {}

    def add(self, indices, weight, type="REPLACE"):
        w = float(weight)
        for idx in indices:
            vi = int(idx)
            if type == "ADD":
                self._weights[vi] = self._weights.get(vi, 0.0) + w
            elif type == "SUBTRACT":
                self._weights[vi] = max(0.0, self._weights.get(vi, 0.0) - w)
            else:
                self._weights[vi] = w


class _VertexGroupsCollection(_NamedCollection):
    def new(self, name="Group"):
        vg = _VertexGroup(self._unique_name(name), len(self))
        self.append(vg)
        return vg


class _Object:
    def __init__(self, name, data=None):
        self.name = name
        self.data = data
        self.type = "ARMATURE" if isinstance(data, _Armature) else ("MESH" if isinstance(data, _Mesh) else "EMPTY")
        self._location = Vector((0.0, 0.0, 0.0))
        self._rotation_euler = Euler((0.0, 0.0, 0.0), "XYZ")
        self.rotation_mode = "XYZ"
        self._scale = Vector((1.0, 1.0, 1.0))
        self.color = (0.8, 0.8, 0.8, 1.0)
        self.parent = None
        self.modifiers = _ModifiersCollection()
        self.vertex_groups = _VertexGroupsCollection()
        self.hide_viewport = False
        self.hide_render = False
        self.show_in_front = False
        self._select = False
        self._shade_smooth = True
        self._auto_smooth_angle = None
        self._unwrap_uv = None
        self._origin_ops = []
        self._skin_binding = None
        self._materials_override = []

    @property
    def location(self):
        return self._location

    @location.setter
    def location(self, val):
        self._location = val if isinstance(val, Vector) else Vector(_to_float_list(val, 3))

    @property
    def rotation_euler(self):
        return self._rotation_euler

    @rotation_euler.setter
    def rotation_euler(self, val):
        self._rotation_euler = val if isinstance(val, Euler) else Euler(_to_float_list(val, 3), self.rotation_mode)

    @property
    def scale(self):
        return self._scale

    @scale.setter
    def scale(self, val):
        self._scale = val if isinstance(val, Vector) else Vector(_to_float_list(val, 3))

    def select_set(self, state):
        self._select = bool(state)
        if state:
            _STATE["context"].active_object = self

    def select_get(self):
        return self._select

    @property
    def active_material(self):
        if isinstance(self.data, _Mesh) and self.data.materials:
            return self.data.materials[0]
        if self._materials_override:
            return self._materials_override[0]
        return None

    @active_material.setter
    def active_material(self, mat):
        if isinstance(self.data, _Mesh):
            if self.data.materials:
                self.data.materials[0] = mat
            else:
                self.data.materials.append(mat)
        else:
            self._materials_override = [mat]


class _CollectionObjects(list):
    def link(self, obj):
        if obj not in _STATE["data"].objects:
            _STATE["data"].objects.append(obj)
        if obj not in self:
            self.append(obj)
        _STATE["context"].active_object = obj
        return obj

    def unlink(self, obj):
        if obj in self:
            self.remove(obj)


class _Collection:
    def __init__(self, name="Collection"):
        self.name = name
        self.objects = _CollectionObjects()


class _ViewLayer:
    def __init__(self):
        self.objects = types.SimpleNamespace(
            active=None,
        )

    def update(self):
        pass


class _SceneObj:
    def __init__(self):
        self.name = "Scene"
        self.collection = _Collection("Master Collection")
        self.render = types.SimpleNamespace(engine="BLENDER_EEVEE")
        self.frame_start = 1
        self.frame_end = 60
        self.frame_current = 1

    def frame_set(self, f):
        self.frame_current = int(f)


class _Context:
    def __init__(self):
        self.scene = _SceneObj()
        self.collection = self.scene.collection
        self.view_layer = _ViewLayer()
        self.mode = "OBJECT"
        self._active_object = None

    @property
    def active_object(self):
        return self._active_object

    @active_object.setter
    def active_object(self, obj):
        self._active_object = obj
        self.view_layer.objects.active = obj

    @property
    def object(self):
        return self._active_object

    @object.setter
    def object(self, obj):
        self.active_object = obj

    @property
    def selected_objects(self):
        return [o for o in _STATE["data"].objects if o.select_get()]


class _Data:
    def __init__(self):
        self.objects = _NamedCollection(lambda name, data=None: _Object(name, data))
        self.meshes = _NamedCollection(lambda name: _Mesh(name))
        self.materials = _NamedCollection(lambda name: _Material(name))
        self.armatures = _NamedCollection(lambda name: _Armature(name))
        self.images = _ImagesCollection()
        self.collections = _NamedCollection(lambda name: _Collection(name))
        self.worlds = _NamedCollection()


_STATE = {}


def _salon_reset_scene():
    global np, _HAS_NUMPY
    if not _HAS_NUMPY:
        try:
            import numpy as _np
            np = _np
            _HAS_NUMPY = True
        except Exception:
            pass
    data = _Data()
    ctx = _Context()
    data.collections.append(ctx.collection)
    _STATE.clear()
    _STATE.update({
        "data": data,
        "context": ctx,
        "animations": [],
        "humans": [],
        "scatters": [],
        "weathering": [],
        "bake_pbr": None,
        "auto_ground": False,
        "env": None,
        "prints": [],
        "cleared": False,
    })
    bpy_mod.data = data
    bpy_mod.context = ctx


# ==============================================================================
# Operadores bpy.ops
# ==============================================================================


def _spawn_primitive(kind, params, name=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None):
    data = _STATE["data"]
    ctx = _STATE["context"]
    for o in data.objects:
        o._select = False
    mesh = data.meshes.new(name or kind.capitalize())
    mesh._primitive = {"type": kind, "params": params}
    obj = data.objects.new(name or kind.capitalize(), mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation)
    obj.scale = Vector(scale)
    obj._select = True
    if color is not None:
        mat = data.materials.new(f"Mat_{obj.name}")
        rgba = list(srgb(color)) if isinstance(color, str) else list(_to_float_list(color, 4, 1.0))
        mat.diffuse_color = tuple(rgba)
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = tuple(rgba)
        mesh.materials.append(mat)
    ctx.collection.objects.link(obj)
    ctx.active_object = obj
    return obj


class _OpsMesh:
    def primitive_cube_add(self, size=2.0, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Cube", **kw):
        return _spawn_primitive("cube", {"size": float(size)}, name, location, rotation, scale, color)

    def primitive_uv_sphere_add(self, radius=1.0, segments=24, ring_count=16, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Sphere", **kw):
        return _spawn_primitive("uv_sphere", {"radius": float(radius), "segments": int(segments), "ring_count": int(ring_count)}, name, location, rotation, scale, color)

    def primitive_ico_sphere_add(self, radius=1.0, subdivisions=2, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Icosphere", **kw):
        return _spawn_primitive("ico_sphere", {"radius": float(radius), "subdivisions": int(subdivisions)}, name, location, rotation, scale, color)

    def primitive_cylinder_add(self, radius=1.0, depth=2.0, vertices=24, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Cylinder", **kw):
        return _spawn_primitive("cylinder", {"radius": float(radius), "depth": float(depth), "vertices": int(vertices)}, name, location, rotation, scale, color)

    def primitive_cone_add(self, radius1=1.0, radius2=0.0, depth=2.0, vertices=24, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Cone", **kw):
        return _spawn_primitive("cone", {"radius1": float(radius1), "radius2": float(radius2), "depth": float(depth), "vertices": int(vertices)}, name, location, rotation, scale, color)

    def primitive_torus_add(self, major_radius=1.0, minor_radius=0.25, major_segments=32, minor_segments=16, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Torus", **kw):
        return _spawn_primitive("torus", {"major_radius": float(major_radius), "minor_radius": float(minor_radius), "major_segments": int(major_segments), "minor_segments": int(minor_segments)}, name, location, rotation, scale, color)

    def primitive_plane_add(self, size=2.0, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Plane", **kw):
        return _spawn_primitive("plane", {"size": float(size)}, name, location, rotation, scale, color)

    def primitive_grid_add(self, size=2.0, x_subdivisions=16, y_subdivisions=16, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Grid", **kw):
        return _spawn_primitive("grid", {"size": float(size), "x_subdivisions": int(x_subdivisions), "y_subdivisions": int(y_subdivisions)}, name, location, rotation, scale, color)

    def primitive_circle_add(self, radius=1.0, vertices=24, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Circle", **kw):
        return _spawn_primitive("circle", {"radius": float(radius), "vertices": int(vertices)}, name, location, rotation, scale, color)

    def primitive_capsule_add(self, radius=0.25, length=0.75, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), color=None, name="Capsule", **kw):
        return _spawn_primitive("capsule", {"radius": float(radius), "length": float(length)}, name, location, rotation, scale, color)

    def auto_ground(self, **kw):
        _STATE["auto_ground"] = True

    def subdivide_triangles(self, segments=2, object=None, **kw):
        target = _resolve_obj(object) if object is not None else _STATE["context"].active_object
        if target is not None:
            target.modifiers.new("Subsurf", "SUBSURF").levels = max(1, min(3, int(segments) - 1))

    def paint_triangles(self, color=(0.8, 0.8, 0.8), object=None, **kw):
        target = _resolve_obj(object) if object is not None else _STATE["context"].active_object
        if target is not None and isinstance(target.data, _Mesh):
            c = _to_float_list(color, 4, 1.0)
            target.color = tuple(c)

    def mirror_x(self, object=None, **kw):
        target = _resolve_obj(object) if object is not None else _STATE["context"].active_object
        if target is not None:
            m = target.modifiers.new("MirrorX", "MIRROR")
            m.use_axis = (True, False, False)

    def taper(self, factor=0.2, axis="Y", object=None, **kw):
        pass

    def smooth(self, iterations=1, factor=0.5, **kw):
        for o in _target_objects():
            o._shade_smooth = True

    def normals_make_consistent(self, inside=False, **kw):
        pass


class _OpsObject:
    def select_all(self, action="SELECT"):
        act = str(action).upper()
        for o in _STATE["data"].objects:
            if act == "SELECT":
                o._select = True
            elif act == "DESELECT":
                o._select = False
            elif act == "INVERT":
                o._select = not o._select

    def delete(self, use_global=False):
        data = _STATE["data"]
        to_del = [o for o in data.objects if o._select]
        for o in to_del:
            if o in data.objects:
                data.objects.remove(o)
            if o in _STATE["context"].collection.objects:
                _STATE["context"].collection.objects.remove(o)
        if to_del:
            _STATE["cleared"] = True
        if _STATE["context"].active_object in to_del:
            _STATE["context"].active_object = data.objects[0] if data.objects else None

    def mode_set(self, mode="OBJECT"):
        _STATE["context"].mode = str(mode)

    def shade_smooth(self, **kw):
        for o in _target_objects():
            o._shade_smooth = True

    def shade_flat(self, **kw):
        for o in _target_objects():
            o._shade_smooth = False

    def shade_auto_smooth(self, use_auto_smooth=True, angle=0.610865, **kw):
        for o in _target_objects():
            o._shade_smooth = True
            o._auto_smooth_angle = math.degrees(float(angle)) if use_auto_smooth else None

    def transform_apply(self, location=False, rotation=True, scale=True):
        for o in _target_objects():
            if not isinstance(o.data, _Mesh):
                continue
            sx, sy, sz = o.scale.x, o.scale.y, o.scale.z
            lx, ly, lz = o.location.x, o.location.y, o.location.z
            rx, ry, rz = o.rotation_euler.x, o.rotation_euler.y, o.rotation_euler.z
            if o.data._np_verts is not None and _HAS_NUMPY:
                v = o.data._np_verts.copy()
                if scale:
                    v *= np.array([sx, sy, sz], dtype="<f4")
                if rotation and (abs(rx) > 1e-8 or abs(ry) > 1e-8 or abs(rz) > 1e-8):
                    m = (
                        Matrix.Rotation(rz, 4, "Z")
                        @ Matrix.Rotation(ry, 4, "Y")
                        @ Matrix.Rotation(rx, 4, "X")
                    )
                    r3 = np.array([m.rows[0][:3], m.rows[1][:3], m.rows[2][:3]], dtype="<f4")
                    v = v @ r3.T
                if location:
                    v += np.array([lx, ly, lz], dtype="<f4")
                o.data._np_verts = np.ascontiguousarray(v, dtype="<f4")
            elif o.data._verts:
                mat_rot = (
                    Matrix.Rotation(rz, 4, "Z")
                    @ Matrix.Rotation(ry, 4, "Y")
                    @ Matrix.Rotation(rx, 4, "X")
                ) if rotation else Matrix.Identity(4)
                new_verts = []
                for p in o.data._verts:
                    vx, vy, vz = p[0], p[1], p[2]
                    if scale:
                        vx, vy, vz = vx * sx, vy * sy, vz * sz
                    if rotation:
                        pv = mat_rot @ Vector((vx, vy, vz))
                        vx, vy, vz = pv.x, pv.y, pv.z
                    if location:
                        vx, vy, vz = vx + lx, vy + ly, vz + lz
                    new_verts.append([vx, vy, vz])
                o.data._verts = new_verts
            else:
                continue
            if scale:
                o.scale = Vector((1.0, 1.0, 1.0))
            if rotation:
                o.rotation_euler = Euler((0.0, 0.0, 0.0))
            if location:
                o.location = Vector((0.0, 0.0, 0.0))

    def origin_set(self, type="ORIGIN_GEOMETRY", center="MEDIAN"):
        for o in _target_objects():
            o._origin_ops.append({"mode": str(type), "anchor": "center"})

    def modifier_add(self, type="SUBSURF"):
        obj = _STATE["context"].active_object
        if obj is not None:
            return obj.modifiers.new(str(type), str(type))
        return None

    def modifier_apply(self, modifier=""):
        pass

    def armature_add(self, location=(0, 0, 0), rotation=(0, 0, 0), enter_editmode=False, name="Armature"):
        data = _STATE["data"]
        arm = data.armatures.new(name)
        obj = data.objects.new(name, arm)
        obj.location = Vector(location)
        obj.rotation_euler = Euler(rotation)
        _STATE["context"].collection.objects.link(obj)
        _STATE["context"].active_object = obj
        if enter_editmode:
            _STATE["context"].mode = "EDIT"
        return obj

    def parent_set(self, type="OBJECT", keep_transform=False):
        active = _STATE["context"].active_object
        if active is None:
            return
        for o in _STATE["context"].selected_objects:
            if o is not active:
                o.parent = active.name


class _OpsUv:
    def smart_project(self, angle_limit=66.0, island_margin=0.02, **kw):
        for o in _target_objects():
            o._unwrap_uv = {"margin": max(1, int(round(island_margin * 100))), "maxIterations": 1}

    def unwrap(self, method="ANGLE_BASED", margin=0.02, **kw):
        for o in _target_objects():
            o._unwrap_uv = {"margin": max(1, int(round(margin * 100))), "maxIterations": 1}


class _OpsMaterial:
    def paint_zone(self, **kw):
        pass

    def set_texture(self, name="stone_ashlar", object=None, repeat=2.0, bump=1.0, **kw):
        tgt = object if isinstance(object, _Object) else _STATE["context"].active_object
        if tgt is None:
            return
        mat = tgt.active_material or _STATE["data"].materials.new(f"Mat_{tgt.name}")
        mat.texture = str(name)
        mat.texture_repeat = float(repeat)
        mat.bump_strength = float(bump)
        if tgt.active_material is None:
            tgt.active_material = mat


def _target_objects():
    sel = _STATE["context"].selected_objects
    if sel:
        return sel
    act = _STATE["context"].active_object
    return [act] if act is not None else []


bpy_mod = types.ModuleType("bpy")
bpy_mod.app = types.SimpleNamespace(version=(5, 2, 0), version_string="5.2.0 (Pyodide Studio)")
bpy_mod.ops = types.SimpleNamespace(
    mesh=_OpsMesh(),
    object=_OpsObject(),
    uv=_OpsUv(),
    material=_OpsMaterial(),
    wm=types.SimpleNamespace(read_factory_settings=lambda **kw: _salon_reset_scene()),
)
bpy_mod.utils = types.SimpleNamespace(register_class=lambda cls: None, unregister_class=lambda cls: None)
bpy_mod.types = types.SimpleNamespace(Object=_Object, Mesh=_Mesh, Material=_Material, Armature=_Armature)
sys.modules["bpy"] = bpy_mod


# ==============================================================================
# Módulo bmesh (básico y compatible con scripts reales)
# ==============================================================================


class _BMVert:
    def __init__(self, bm, idx, co):
        self._bm = bm
        self.index = idx
        self.co = Vector(co)
        self.select = False


class _BMFace:
    def __init__(self, idx, verts):
        self.index = idx
        self.verts = list(verts)
        self.smooth = True
        self.select = False


class _BMElemSeq(list):
    def ensure_lookup_table(self):
        for i, item in enumerate(self):
            item.index = i

    def new(self, arg):
        raise NotImplementedError()


class _BMVertSeq(_BMElemSeq):
    def __init__(self, bm):
        super().__init__()
        self._bm = bm

    def new(self, co=(0.0, 0.0, 0.0)):
        v = _BMVert(self._bm, len(self), co)
        self.append(v)
        return v


class _BMFaceSeq(_BMElemSeq):
    def __init__(self, bm):
        super().__init__()
        self._bm = bm

    def new(self, verts):
        f = _BMFace(len(self), verts)
        self.append(f)
        return f


class _BEdge:
    def __init__(self, v0, v1):
        self.verts = [v0, v1]


class _BMEdgeSeq(_BMElemSeq):
    def new(self, verts):
        e = _BEdge(verts[0], verts[1])
        self.append(e)
        return e


class BMesh:
    def __init__(self):
        self.verts = _BMVertSeq(self)
        self.edges = _BMEdgeSeq()
        self.faces = _BMFaceSeq(self)

    def from_mesh(self, mesh):
        mesh._materialize_lists()
        self.verts.clear()
        self.faces.clear()
        self.edges.clear()
        for co in mesh._verts:
            self.verts.new(co)
        for f in mesh._faces:
            try:
                self.faces.new([self.verts[i] for i in f])
            except Exception:
                pass

    def to_mesh(self, mesh):
        mesh._primitive = None
        mesh._procedural = None
        mesh._np_verts = None
        mesh._np_tris = None
        self.verts.ensure_lookup_table()
        mesh._verts = [[v.co.x, v.co.y, v.co.z] for v in self.verts]
        mesh._faces = [[v.index for v in f.verts] for f in self.faces]
        mesh._edges = []

    def free(self):
        self.verts.clear()
        self.faces.clear()
        self.edges.clear()


class _BMeshOps:
    def create_grid(self, bm, x_segments=10, y_segments=10, size=1.0):
        nx = max(1, int(x_segments))
        ny = max(1, int(y_segments))
        half = float(size)
        grid = []
        for iy in range(ny + 1):
            y = -half + (2.0 * half * iy) / ny
            row = []
            for ix in range(nx + 1):
                x = -half + (2.0 * half * ix) / nx
                row.append(bm.verts.new((x, y, 0.0)))
            grid.append(row)
        for iy in range(ny):
            for ix in range(nx):
                bm.faces.new([grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]])
        return {"verts": list(bm.verts)}

    def create_cube(self, bm, size=1.0):
        h = float(size) * 0.5
        coords = [
            (-h, -h, -h), (h, -h, -h), (h, h, -h), (-h, h, -h),
            (-h, -h, h), (h, -h, h), (h, h, h), (-h, h, h),
        ]
        vs = [bm.verts.new(c) for c in coords]
        faces = [
            (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
            (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        ]
        for f in faces:
            bm.faces.new([vs[i] for i in f])
        return {"verts": vs}

    def create_uvsphere(self, bm, u_segments=24, v_segments=16, radius=1.0):
        u_seg = max(3, int(u_segments))
        v_seg = max(3, int(v_segments))
        r = float(radius)
        rings = []
        south = bm.verts.new((0.0, 0.0, -r))
        north = bm.verts.new((0.0, 0.0, r))
        for iv in range(1, v_seg):
            phi = -math.pi * 0.5 + math.pi * iv / v_seg
            cz = r * math.sin(phi)
            cr = r * math.cos(phi)
            ring = []
            for iu in range(u_seg):
                th = 2.0 * math.pi * iu / u_seg
                ring.append(bm.verts.new((cr * math.cos(th), cr * math.sin(th), cz)))
            rings.append(ring)
        for iu in range(u_seg):
            nxt = (iu + 1) % u_seg
            bm.faces.new([south, rings[0][nxt], rings[0][iu]])
            bm.faces.new([rings[-1][iu], rings[-1][nxt], north])
        for iv in range(len(rings) - 1):
            for iu in range(u_seg):
                nxt = (iu + 1) % u_seg
                bm.faces.new([rings[iv][iu], rings[iv][nxt], rings[iv + 1][nxt], rings[iv + 1][iu]])
        return {"verts": list(bm.verts)}

    def create_cone(self, bm, cap_ends=True, cap_tris=False, segments=24, radius1=1.0, radius2=0.0, depth=2.0):
        seg = max(3, int(segments))
        r1 = float(radius1)
        r2 = float(radius2)
        h = float(depth) * 0.5
        bot = [bm.verts.new((r1 * math.cos(2 * math.pi * i / seg), r1 * math.sin(2 * math.pi * i / seg), -h)) for i in range(seg)]
        if r2 <= 1e-6:
            apex = bm.verts.new((0.0, 0.0, h))
            for i in range(seg):
                bm.faces.new([bot[i], bot[(i + 1) % seg], apex])
        else:
            top = [bm.verts.new((r2 * math.cos(2 * math.pi * i / seg), r2 * math.sin(2 * math.pi * i / seg), h)) for i in range(seg)]
            for i in range(seg):
                nxt = (i + 1) % seg
                bm.faces.new([bot[i], bot[nxt], top[nxt], top[i]])
            if cap_ends:
                bm.faces.new(top)
        if cap_ends and r1 > 1e-6:
            bm.faces.new(list(reversed(bot)))
        return {"verts": list(bm.verts)}

    def translate(self, bm, vec=(0, 0, 0), verts=None):
        v_off = Vector(vec)
        targets = verts if verts is not None else bm.verts
        for v in targets:
            v.co = v.co + v_off

    def scale(self, bm, vec=(1, 1, 1), verts=None):
        sv = Vector(vec)
        targets = verts if verts is not None else bm.verts
        for v in targets:
            v.co = Vector((v.co.x * sv.x, v.co.y * sv.y, v.co.z * sv.z))

    def rotate(self, bm, cent=(0, 0, 0), matrix=None, verts=None):
        if matrix is None:
            return
        c = Vector(cent)
        targets = verts if verts is not None else bm.verts
        for v in targets:
            v.co = (matrix @ (v.co - c)) + c

    def recalc_face_normals(self, bm, faces=None):
        pass


bmesh_mod = types.ModuleType("bmesh")
bmesh_mod.new = lambda use_operators=True: BMesh()
bmesh_mod.ops = _BMeshOps()
sys.modules["bmesh"] = bmesh_mod


# ==============================================================================
# Módulo salon.* (geometría avanzada, SDF, sweep, loft, xatlas UV, armatures, anim)
# ==============================================================================


def _resolve_obj(obj_or_name):
    if isinstance(obj_or_name, _Object):
        return obj_or_name
    return _STATE["data"].objects.get(str(obj_or_name))


def _attach_procedural(name, proc_spec, color=None, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), material=None):
    data = _STATE["data"]
    ctx = _STATE["context"]
    mesh = data.meshes.new(name)
    mesh._procedural = proc_spec
    obj = data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = Euler(rotation)
    obj.scale = Vector(scale)
    if material is not None:
        mesh.materials.append(material)
    elif color is not None:
        mat = data.materials.new(f"Mat_{obj.name}")
        rgba = list(srgb(color)) if isinstance(color, str) else list(_to_float_list(color, 4, 1.0))
        mat.diffuse_color = tuple(rgba)
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = tuple(rgba)
        mesh.materials.append(mat)
    ctx.collection.objects.link(obj)
    ctx.active_object = obj
    return obj


def _convert_points_list(pts):
    if hasattr(pts, "tolist"):
        pts = pts.tolist()
    return [[float(c) for c in p] for p in pts]


def _normalize_sdf_tree(node):
    if not isinstance(node, dict):
        return node
    out = {}
    for k, v in node.items():
        if k == "children" and isinstance(v, (list, tuple)):
            out[k] = [_normalize_sdf_tree(c) for c in v]
        elif k in ("a", "b", "child") and isinstance(v, dict):
            out[k] = _normalize_sdf_tree(v)
        elif hasattr(v, "tolist"):
            out[k] = v.tolist()
        elif isinstance(v, Vector):
            out[k] = [v.x, v.y, v.z]
        else:
            out[k] = v
    return out


class _SalonModule(types.ModuleType):
    def boolean(self, target, tool, operation="DIFFERENCE", hide_tool=True, auto_smooth=35.0):
        t_obj = _resolve_obj(target)
        tool_obj = _resolve_obj(tool)
        if t_obj is None or tool_obj is None:
            raise ValueError("salon.boolean: objeto objetivo o herramienta no encontrado")
        mod = t_obj.modifiers.new(f"Bool_{tool_obj.name}", "BOOLEAN")
        mod.operation = str(operation).upper()
        mod.object = tool_obj
        mod.hide_tool = bool(hide_tool)
        mod.crease_angle = float(auto_smooth)
        if hide_tool:
            tool_obj.hide_viewport = True
            tool_obj.hide_render = True
        return t_obj

    def sdf(self, spec_or_fn, bounds=None, edge_length=None, resolution=None, name="SDF_Mesh", color=None, positive_inside=False, iso=0.0, material=None):
        if callable(spec_or_fn):
            if bounds is None:
                bmin, bmax = [-1.5, -1.5, -1.5], [1.5, 1.5, 1.5]
            elif isinstance(bounds, dict):
                bmin = _to_float_list(bounds.get("min", [-1.5, -1.5, -1.5]), 3)
                bmax = _to_float_list(bounds.get("max", [1.5, 1.5, 1.5]), 3)
            else:
                bmin = _to_float_list(bounds[0], 3)
                bmax = _to_float_list(bounds[1], 3)
            res = int(resolution or 36)
            res = max(12, min(80, res))
            if _HAS_NUMPY:
                xs = np.linspace(bmin[0], bmax[0], res, dtype=np.float32)[:, None, None]
                ys = np.linspace(bmin[1], bmax[1], res, dtype=np.float32)[None, :, None]
                zs = np.linspace(bmin[2], bmax[2], res, dtype=np.float32)[None, None, :]
                try:
                    field = np.asarray(spec_or_fn(xs, ys, zs), dtype="<f4")
                except Exception:
                    field = np.empty((res, res, res), dtype="<f4")
                    x_arr = np.linspace(bmin[0], bmax[0], res)
                    y_arr = np.linspace(bmin[1], bmax[1], res)
                    z_arr = np.linspace(bmin[2], bmax[2], res)
                    for ix, x in enumerate(x_arr):
                        for iy, y in enumerate(y_arr):
                            for iz, z in enumerate(z_arr):
                                field[ix, iy, iz] = float(spec_or_fn(float(x), float(y), float(z)))
                return self.scalar_field(
                    field,
                    {"min": bmin, "max": bmax},
                    iso=iso,
                    positive_inside=positive_inside,
                    name=name,
                    color=color,
                    edge_length=edge_length,
                    material=material,
                )
            raise RuntimeError("Se requiere NumPy para evaluar funciones SDF en Python")

        tree = _normalize_sdf_tree(spec_or_fn)
        bdict = None
        if bounds is not None:
            if isinstance(bounds, dict):
                bdict = {"min": _to_float_list(bounds["min"], 3), "max": _to_float_list(bounds["max"], 3)}
            else:
                bdict = {"min": _to_float_list(bounds[0], 3), "max": _to_float_list(bounds[1], 3)}
        return _attach_procedural(
            name,
            {
                "kind": "sdf_tree",
                "tree": tree,
                "bounds": bdict,
                "edgeLength": float(edge_length) if edge_length is not None else None,
                "resolution": int(resolution) if resolution is not None else None,
            },
            color=color,
            material=material,
        )

    def scalar_field(self, field, bounds, iso=0.0, positive_inside=False, name="ScalarField", color=None, edge_length=None, material=None):
        if not _HAS_NUMPY:
            raise RuntimeError("NumPy requerido para scalar_field")
        arr = np.ascontiguousarray(np.asarray(field, dtype="<f4"))
        if arr.ndim != 3:
            raise ValueError(f"scalar_field requiere un array 3D, recibido shape={arr.shape}")
        if isinstance(bounds, dict):
            bdict = {"min": _to_float_list(bounds["min"], 3), "max": _to_float_list(bounds["max"], 3)}
        else:
            bdict = {"min": _to_float_list(bounds[0], 3), "max": _to_float_list(bounds[1], 3)}
        return _attach_procedural(
            name,
            {
                "kind": "scalar_field",
                "_field_arr": arr,
                "dims": [int(arr.shape[0]), int(arr.shape[1]), int(arr.shape[2])],
                "bounds": bdict,
                "isoLevel": float(iso),
                "positiveInside": bool(positive_inside),
                "edgeLength": float(edge_length) if edge_length is not None else None,
            },
            color=color,
            material=material,
        )

    def loft(self, sections, closed=True, cap_start=True, cap_end=True, resample_count=None, name="Loft", color=None, material=None):
        secs = [_convert_points_list(sec) for sec in sections]
        return _attach_procedural(
            name,
            {
                "kind": "loft",
                "sections": secs,
                "closed": bool(closed),
                "capStart": bool(cap_start),
                "capEnd": bool(cap_end),
                "resampleCount": int(resample_count) if resample_count else None,
            },
            color=color,
            material=material,
        )

    def sweep(
        self,
        profile2d,
        path,
        closed_path=False,
        closed_profile=True,
        twist=0.0,
        scale_start=1.0,
        scale_end=1.0,
        scale_curve=None,
        samples=None,
        cap_ends=True,
        name="Sweep",
        color=None,
        material=None,
    ):
        prof = _convert_points_list(profile2d)
        pts = _convert_points_list(path)
        return _attach_procedural(
            name,
            {
                "kind": "sweep",
                "profile2D": [p[:2] for p in prof],
                "pathPoints": [p[:3] for p in pts],
                "closedPath": bool(closed_path),
                "closedProfile": bool(closed_profile),
                "twistEndRad": float(twist),
                "scaleStart": float(scale_start),
                "scaleEnd": float(scale_end),
                "scaleCurve": [float(s) for s in scale_curve] if scale_curve is not None else None,
                "catmullRomSamples": int(samples) if samples is not None else None,
                "capEnds": bool(cap_ends),
            },
            color=color,
            material=material,
        )

    def revolve(self, profile2d, segments=32, degrees=360.0, name="Revolve", color=None, material=None):
        prof = _convert_points_list(profile2d)
        return _attach_procedural(
            name,
            {
                "kind": "revolve",
                "profile2D": [p[:2] for p in prof],
                "segments": int(segments),
                "degrees": float(degrees),
            },
            color=color,
            material=material,
        )

    def hull(self, objects_or_points, name="Hull", color=None, material=None):
        object_names = []
        points = []
        for item in objects_or_points:
            if isinstance(item, _Object):
                object_names.append(item.name)
            elif isinstance(item, str):
                object_names.append(item)
            else:
                points.append(_to_float_list(item, 3))
        return _attach_procedural(
            name,
            {"kind": "hull", "objectNames": object_names, "points": points},
            color=color,
            material=material,
        )

    def unwrap_uv(self, obj=None, margin=2, max_iterations=1):
        targets = [_resolve_obj(obj)] if obj is not None else list(_STATE["data"].objects)
        for t in targets:
            if t is not None and isinstance(t.data, _Mesh):
                t._unwrap_uv = {"margin": int(margin), "maxIterations": int(max_iterations)}

    def origin_set(self, obj, mode="ORIGIN_GEOMETRY", anchor="center", cursor=None):
        t = _resolve_obj(obj)
        if t is not None:
            t._origin_ops.append({
                "mode": str(mode),
                "anchor": str(anchor),
                "cursor": _to_float_list(cursor, 3) if cursor is not None else None,
            })

    def voxel_skin(self, mesh_or_list, armature, method="voxel_heat", grid_resolution=44, iterations=40):
        arm_obj = _resolve_obj(armature)
        if arm_obj is None:
            raise ValueError("salon.voxel_skin: armature no encontrado")
        items = mesh_or_list if isinstance(mesh_or_list, (list, tuple)) else [mesh_or_list]
        for item in items:
            m_obj = _resolve_obj(item)
            if m_obj is not None:
                m_obj._skin_binding = {
                    "armature": arm_obj.name,
                    "method": str(method),
                    "gridResolution": int(grid_resolution),
                    "iterations": int(iterations),
                }

    def add_animation(self, name_or_armature, tracks_or_name, tracks_or_duration=None, duration=None, fps=30):
        if isinstance(name_or_armature, _Object) or (isinstance(tracks_or_name, str) and not isinstance(name_or_armature, str)):
            name = tracks_or_name
            tracks = tracks_or_duration
        else:
            name = name_or_armature
            tracks = tracks_or_name
            if isinstance(tracks_or_duration, (int, float)) and duration is None:
                duration = tracks_or_duration

        norm_tracks = []
        if isinstance(tracks, dict):
            for bone_name, spec in tracks.items():
                entry = {"bone": str(bone_name)}
                entry["times"] = [float(t) for t in spec.get("times", [])]
                if "rotations_euler" in spec or "rotationsEuler" in spec:
                    rots = spec.get("rotations_euler", spec.get("rotationsEuler"))
                    entry["rotationsEuler"] = [_to_float_list(r, 3) for r in rots]
                if "rotations_quat" in spec or "rotationsQuat" in spec:
                    qs = spec.get("rotations_quat", spec.get("rotationsQuat"))
                    entry["rotationsQuat"] = [_to_float_list(q, 4) for q in qs]
                if "positions" in spec:
                    entry["positions"] = [_to_float_list(p, 3) for p in spec["positions"]]
                if "positions_relative" in spec or "positionsRelative" in spec:
                    entry["positionsRelative"] = bool(spec.get("positions_relative", spec.get("positionsRelative", True)))
                norm_tracks.append(entry)
        else:
            for spec in tracks:
                entry = {"bone": str(spec["bone"])}
                entry["times"] = [float(t) for t in spec.get("times", [])]
                if "rotations_euler" in spec or "rotationsEuler" in spec:
                    rots = spec.get("rotations_euler", spec.get("rotationsEuler"))
                    entry["rotationsEuler"] = [_to_float_list(r, 3) for r in rots]
                if "rotations_quat" in spec or "rotationsQuat" in spec:
                    qs = spec.get("rotations_quat", spec.get("rotationsQuat"))
                    entry["rotationsQuat"] = [_to_float_list(q, 4) for q in qs]
                if "positions" in spec:
                    entry["positions"] = [_to_float_list(p, 3) for p in spec["positions"]]
                if "positions_relative" in spec or "positionsRelative" in spec:
                    entry["positionsRelative"] = bool(spec.get("positions_relative", spec.get("positionsRelative", True)))
                norm_tracks.append(entry)

        _STATE["animations"].append({
            "name": str(name),
            "duration": float(duration) if duration is not None else None,
            "fps": int(fps),
            "tracks": norm_tracks,
        })

    def set_env(self, preset=None, env_intensity=None, light_intensity=None, light_angle=None, shading=None):
        _STATE["env"] = {
            "preset": preset,
            "envIntensity": env_intensity,
            "lightIntensity": light_intensity,
            "lightAngle": light_angle,
            "shading": shading,
        }

    def make_human(
        self,
        name="Human",
        gender=0.5,
        age=0.45,
        muscle=0.5,
        weight=0.5,
        height=0.52,
        proportions=0.7,
        race=None,
        fine=None,
        expressions=None,
        rig="salon",
        clothing="basewear",
        skin_tone="auto",
        eye_color="#3c6e8f",
        shirt_color="#2b4c7e",
        shorts_color="#262b34",
        location=(0, 0, 0),
        rotation=(0, 0, 0),
        mhm_text=None,
    ):
        race_dict = dict(race) if isinstance(race, dict) else {"african": 0.2, "asian": 0.2, "caucasian": 0.6}
        fine_dict = {str(k): float(v) for k, v in fine.items()} if isinstance(fine, dict) else {}
        expr_dict = {str(k): float(v) for k, v in expressions.items()} if isinstance(expressions, dict) else {}
        spec = {
            "name": str(name),
            "gender": float(gender),
            "age": float(age),
            "muscle": float(muscle),
            "weight": float(weight),
            "height": float(height),
            "proportions": float(proportions),
            "race": {str(k): float(v) for k, v in race_dict.items()},
            "fine": fine_dict,
            "expressions": expr_dict,
            "rigType": str(rig),
            "clothing": str(clothing),
            "skinTone": str(skin_tone),
            "eyeColor": str(eye_color),
            "shirtColor": str(shirt_color),
            "shortsColor": str(shorts_color),
            "location": _to_float_list(location, 3),
            "rotation": _to_float_list(rotation, 3),
            "mhmText": str(mhm_text) if mhm_text is not None else None,
        }
        _STATE["humans"].append(spec)
        return types.SimpleNamespace(name=spec["name"], rig=spec["rigType"])

    def scatter(
        self,
        surface,
        instance,
        count=30,
        min_dist=0.12,
        max_slope_deg=45.0,
        min_height=-1e9,
        max_height=1e9,
        align_normal=0.8,
        scale_min=0.75,
        scale_max=1.25,
        random_yaw=True,
        seed=42,
        name="Scatter",
        hide_instance=True,
        batch_merge=True,
    ):
        surf_obj = _resolve_obj(surface)
        inst_obj = _resolve_obj(instance)
        if surf_obj is None:
            raise ValueError(f"salon.scatter: superficie '{surface}' no encontrada")
        if inst_obj is None:
            raise ValueError(f"salon.scatter: instancia '{instance}' no encontrada")
        if hide_instance:
            inst_obj.hide_viewport = True
            inst_obj.hide_render = True
        spec = {
            "name": str(name),
            "surfaceName": surf_obj.name,
            "instanceName": inst_obj.name,
            "count": int(count),
            "minDist": float(min_dist),
            "maxSlopeDeg": float(max_slope_deg),
            "minHeight": float(min_height),
            "maxHeight": float(max_height),
            "alignNormal": float(align_normal),
            "scaleMin": float(scale_min),
            "scaleMax": float(scale_max),
            "randomYaw": bool(random_yaw),
            "seed": int(seed),
            "batchMerge": bool(batch_merge),
        }
        _STATE["scatters"].append(spec)
        return types.SimpleNamespace(name=spec["name"])

    def weathering(
        self,
        target=None,
        moss=0.0,
        snow=0.0,
        dust=0.0,
        rust=0.0,
        dirt=0.12,
        edge_wear=0.15,
        ao_strength=0.68,
        noise_scale=3.4,
        seed=1337,
    ):
        t_obj = _resolve_obj(target) if target is not None else None
        t_name = t_obj.name if t_obj is not None else (str(target) if target is not None else None)
        spec = {
            "targetName": t_name,
            "moss": float(moss),
            "snow": float(snow),
            "dust": float(dust),
            "rust": float(rust),
            "dirt": float(dirt),
            "edgeWear": float(edge_wear),
            "aoStrength": float(ao_strength),
            "noiseScale": float(noise_scale),
            "seed": int(seed),
        }
        _STATE["weathering"].append(spec)
        return spec

    def bake_pbr(
        self,
        target=None,
        resolution=512,
        ao_samples=12,
        ao_radius=None,
        weathering=None,
    ):
        t_obj = _resolve_obj(target) if target is not None else None
        t_name = t_obj.name if t_obj is not None else (str(target) if target is not None else None)
        w_dict = dict(weathering) if isinstance(weathering, dict) else None
        spec = {
            "targetName": t_name,
            "resolution": int(resolution),
            "aoSamples": int(ao_samples),
            "aoRadius": float(ao_radius) if ao_radius is not None else None,
            "weathering": w_dict,
        }
        _STATE["bake_pbr"] = spec
        return spec


salon_mod = _SalonModule("salon")
sys.modules["salon"] = salon_mod
bpy_mod.salon = salon_mod


def _serialize_modifier(mod):
    obj_ref = mod.object.name if isinstance(mod.object, _Object) else (str(mod.object) if mod.object else None)
    mirror_ref = mod.mirror_object.name if isinstance(mod.mirror_object, _Object) else (str(mod.mirror_object) if mod.mirror_object else None)
    return {
        "name": mod.name,
        "type": mod.type,
        "operation": mod.operation,
        "objectName": obj_ref,
        "mirrorObjectName": mirror_ref,
        "levels": int(mod.levels),
        "useAxis": [bool(x) for x in mod.use_axis],
        "thickness": float(mod.thickness),
        "useFlipNormals": bool(mod.use_flip_normals),
        "materialOffset": int(mod.material_offset),
        "count": int(mod.count),
        "useRelativeOffset": bool(mod.use_relative_offset),
        "relativeOffset": _to_float_list(mod.relative_offset_displace, 3),
        "useConstantOffset": bool(mod.use_constant_offset),
        "constantOffset": _to_float_list(mod.constant_offset_displace, 3),
        "hideTool": bool(getattr(mod, "hide_tool", True)),
        "creaseAngle": float(getattr(mod, "crease_angle", 35.0)),
    }


def _salon_export_scene():
    data = _STATE["data"]
    buffers = {}
    materials = [m.to_spec() for m in data.materials]
    armatures = []
    objects_out = []

    for idx, obj in enumerate(data.objects):
        mat_names = []
        if isinstance(obj.data, _Mesh) and obj.data.materials:
            mat_names = [m.name for m in obj.data.materials if m is not None]
        elif obj._materials_override:
            mat_names = [m.name for m in obj._materials_override if m is not None]

        if isinstance(obj.data, _Armature):
            armatures.append({
                "objectName": obj.name,
                **obj.data.to_spec(obj.location),
            })
            continue

        if not isinstance(obj.data, _Mesh):
            continue

        mesh_spec = obj.data.export_geometry(f"m{idx}", buffers)
        vgroups = {}
        for vg in obj.vertex_groups:
            if vg._weights:
                vgroups[vg.name] = [[int(vi), float(w)] for vi, w in vg._weights.items()]

        objects_out.append({
            "name": obj.name,
            "location": [obj.location.x, obj.location.y, obj.location.z],
            "rotationEuler": [obj.rotation_euler.x, obj.rotation_euler.y, obj.rotation_euler.z],
            "scale": [obj.scale.x, obj.scale.y, obj.scale.z],
            "color": list(obj.color),
            "parent": obj.parent.name if isinstance(obj.parent, _Object) else obj.parent,
            "hidden": bool(obj.hide_viewport or obj.hide_render),
            "shadeSmooth": bool(obj._shade_smooth),
            "autoSmoothAngle": obj._auto_smooth_angle,
            "unwrapUv": obj._unwrap_uv,
            "originOps": obj._origin_ops,
            "skinBinding": obj._skin_binding,
            "vertexGroups": vgroups,
            "materialNames": mat_names,
            "modifiers": [_serialize_modifier(m) for m in obj.modifiers],
            "mesh": mesh_spec,
        })

    meta = {
        "renderEngine": getattr(_STATE["context"].scene.render, "engine", "BLENDER_EEVEE"),
        "materials": materials,
        "armatures": armatures,
        "objects": objects_out,
        "animations": _STATE["animations"],
        "humans": _STATE["humans"],
        "scatters": _STATE["scatters"],
        "weathering": _STATE["weathering"],
        "bakePbr": _STATE["bake_pbr"],
        "autoGround": bool(_STATE.get("auto_ground", False)),
        "env": _STATE["env"],
    }
    return json.dumps(meta), buffers


salon_mod._reset_scene = _salon_reset_scene
salon_mod._export_scene = _salon_export_scene
_salon_reset_scene()

