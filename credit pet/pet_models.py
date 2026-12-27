import math
from functools import lru_cache

BODY, WHITE, DARK, ACCENT, LIGHT, WARM, PINK, DEEP = range(8)
ROLE_NAMES = ("body", "white", "dark", "accent", "light", "warm", "pink", "deep")

STYLE_DEFAULTS = {
    "octocat": {"body": "#f0f6fc", "white": "#ffffff", "dark": "#1f2328", "accent": "#a371f7", "light": "#ffffff", "warm": "#fbbf24", "pink": "#f778ba", "deep": "#6e40c9"},
    "ducky": {"body": "#ffd84d", "white": "#ffffff", "dark": "#332611", "accent": "#ff9f1c", "light": "#fff3b0", "warm": "#ff9f1c", "pink": "#ffadc0", "deep": "#c77700"},
    "codey": {"body": "#2dd4bf", "white": "#ffffff", "dark": "#0f172a", "accent": "#0f766e", "light": "#ccfbf1", "warm": "#fbbf24", "pink": "#fb7185", "deep": "#134e4a"},
    "dewey": {"body": "#60a5fa", "white": "#ffffff", "dark": "#172554", "accent": "#2563eb", "light": "#dbeafe", "warm": "#fbbf24", "pink": "#fda4af", "deep": "#1d4ed8"},
    "fireball": {"body": "#fb923c", "white": "#ffffff", "dark": "#431407", "accent": "#ef4444", "light": "#fde68a", "warm": "#facc15", "pink": "#fda4af", "deep": "#c2410c"},
    "rocky": {"body": "#94a3b8", "white": "#ffffff", "dark": "#1e293b", "accent": "#22c55e", "light": "#cbd5e1", "warm": "#fbbf24", "pink": "#fda4af", "deep": "#475569"},
    "seedy": {"body": "#86efac", "white": "#ffffff", "dark": "#14351f", "accent": "#16a34a", "light": "#dcfce7", "warm": "#fbbf24", "pink": "#f9a8d4", "deep": "#7c4a1e"},
    "stacky": {"body": "#38bdf8", "white": "#ffffff", "dark": "#0f172a", "accent": "#fb923c", "light": "#e0f2fe", "warm": "#fde047", "pink": "#f9a8d4", "deep": "#0369a1"},
    "bsod": {"body": "#3b82f6", "white": "#ffffff", "dark": "#0b1b3a", "accent": "#1d4ed8", "light": "#dbeafe", "warm": "#fbbf24", "pink": "#fda4af", "deep": "#0f2a5f"},
    "null_signal": {"body": "#231f35", "white": "#ffffff", "dark": "#09090f", "accent": "#c084fc", "light": "#e9d5ff", "warm": "#22d3ee", "pink": "#f472b6", "deep": "#4c1d95"},
}

TOP_ANCHOR = {
    "octocat": (0.0, 0.58, 0.0),
    "ducky": (0.0, 0.57, 0.0),
    "codey": (0.0, 0.555, 0.0),
    "dewey": (0.0, 0.57, 0.0),
    "fireball": (0.0, 0.58, -0.02),
    "rocky": (0.0, 0.455, 0.0),
    "seedy": (0.0, 0.44, 0.0),
    "stacky": (0.0, 0.55, 0.0),
    "bsod": (0.0, 0.49, 0.0),
    "null_signal": (0.0, 0.43, 0.0),
}

SHADES_ANCHOR = {
    "octocat": (0.235, 0.14, 0.545, 0.13, 0.095),
    "ducky": (0.195, 0.345, 0.485, 0.105, 0.078),
    "codey": (0.145, 0.195, 0.535, 0.105, 0.078),
    "dewey": (0.195, 0.345, 0.485, 0.105, 0.078),
    "fireball": (0.19, 0.105, 0.495, 0.125, 0.092),
    "rocky": (0.195, 0.10, 0.505, 0.105, 0.085),
    "seedy": (0.18, 0.075, 0.475, 0.11, 0.088),
    "stacky": (0.155, 0.29, 0.395, 0.098, 0.082),
    "bsod": (0.165, 0.155, 0.470, 0.11, 0.088),
    "null_signal": (0.155, 0.155, 0.49, 0.095, 0.085),
}

GROUND = {
    "octocat": -0.69, "ducky": -0.62, "codey": -0.68, "dewey": -0.62,
    "fireball": -0.53, "rocky": -0.57, "seedy": -0.67, "stacky": -0.58,
    "bsod": -0.57, "null_signal": -0.67,
}


def _normalize(v):
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if length < 1e-9:
        return (0.0, 0.0, 1.0)
    return (v[0] / length, v[1] / length, v[2] / length)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _mid(a, b):
    return ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5, (a[2] + b[2]) * 0.5)


def _rotate_point(p, cy, sy, cp, sp, cr, sr):
    x, y, z = p
    x1 = x * cy + z * sy
    z1 = -x * sy + z * cy
    y2 = y * cp - z1 * sp
    z2 = y * sp + z1 * cp
    x3 = x1 * cr - y2 * sr
    y3 = x1 * sr + y2 * cr
    return (x3, y3, z2)


def _rgb(color, fallback=(255, 216, 77)):
    value = str(color or "").lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        return fallback
    try:
        return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)
    except ValueError:
        return fallback


def _shade_hex(color, amount):
    r, g, b = _rgb(color)
    if amount >= 0:
        r = r + (255 - r) * amount
        g = g + (255 - g) * amount
        b = b + (255 - b) * amount
    else:
        r, g, b = r * (1 + amount), g * (1 + amount), b * (1 + amount)
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in (r, g, b))


def mono_palette(mono):
    return {
        "body": mono, "white": "#ffffff", "dark": "#171a21",
        "accent": _shade_hex(mono, -0.28), "light": _shade_hex(mono, 0.4),
        "warm": _shade_hex(mono, -0.06), "pink": _shade_hex(mono, 0.22),
        "deep": _shade_hex(mono, -0.48),
    }


def default_palette(shape):
    return dict(STYLE_DEFAULTS.get(shape, STYLE_DEFAULTS["octocat"]))


def resolve_palette(shape, palette=None):
    base = default_palette(shape)
    if isinstance(palette, dict):
        for key in ROLE_NAMES:
            value = palette.get(key)
            clean = str(value or "").lstrip("#")
            if len(clean) in (3, 6) and all(ch in "0123456789abcdefABCDEF" for ch in clean):
                base[key] = "#" + clean
    return tuple(base[key] for key in ROLE_NAMES)


class Mesh:
    def __init__(self):
        self.vertices = []
        self.faces = []

    def vert(self, point):
        self.vertices.append((float(point[0]), float(point[1]), float(point[2])))
        return len(self.vertices) - 1

    def face(self, ia, ib, ic, center, role, tint):
        a, b, c = self.vertices[ia], self.vertices[ib], self.vertices[ic]
        normal = _cross(_sub(b, a), _sub(c, a))
        length = math.sqrt(_dot(normal, normal))
        if length < 1e-10:
            return
        normal = (normal[0] / length, normal[1] / length, normal[2] / length)
        centroid = ((a[0] + b[0] + c[0]) / 3.0, (a[1] + b[1] + c[1]) / 3.0, (a[2] + b[2] + c[2]) / 3.0)
        if _dot(normal, _sub(centroid, center)) < 0:
            normal = (-normal[0], -normal[1], -normal[2])
        self.faces.append((ia, ib, ic, normal[0], normal[1], normal[2], role, tint))

    def ellipsoid(self, center, radii, role=BODY, tint=1.0, segs=12, rings=6, rot=None):
        cx, cy, cz = center
        rx, ry, rz = radii
        if rot:
            a, b, c = rot
            cyaw, syaw = math.cos(a), math.sin(a)
            cp, sp = math.cos(b), math.sin(b)
            cr, sr = math.cos(c), math.sin(c)
        else:
            cyaw = syaw = cp = sp = cr = sr = 0.0
            cr = 1.0

        def place(u, v, w):
            x, y, z = u * rx, v * ry, w * rz
            if rot:
                x, y, z = _rotate_point((x, y, z), cyaw, syaw, cp, sp, cr, sr)
            return (x + cx, y + cy, z + cz)

        ring_list = []
        for k in range(1, rings + 1):
            theta = math.pi * k / (rings + 1)
            v = math.cos(theta)
            r = math.sin(theta)
            ring = []
            for j in range(segs):
                phi = 2.0 * math.pi * j / segs
                ring.append(self.vert(place(r * math.cos(phi), v, r * math.sin(phi))))
            ring_list.append(ring)
        top = self.vert(place(0.0, 1.0, 0.0))
        bottom = self.vert(place(0.0, -1.0, 0.0))
        for j in range(segs):
            j2 = (j + 1) % segs
            self.face(top, ring_list[0][j], ring_list[0][j2], center, role, tint)
            self.face(bottom, ring_list[-1][j2], ring_list[-1][j], center, role, tint)
        for k in range(len(ring_list) - 1):
            upper, lower = ring_list[k], ring_list[k + 1]
            for j in range(segs):
                j2 = (j + 1) % segs
                self.face(upper[j], lower[j], lower[j2], center, role, tint)
                self.face(upper[j], lower[j2], upper[j2], center, role, tint)

    def cone(self, base, tip, radius, role=BODY, tint=1.0, segs=8, base_cap=False):
        axis = _sub(tip, base)
        length = math.sqrt(_dot(axis, axis))
        if length < 1e-9:
            return
        w = (axis[0] / length, axis[1] / length, axis[2] / length)
        ref = (0.0, 0.0, 1.0) if abs(w[2]) < 0.9 else (1.0, 0.0, 0.0)
        u = _normalize(_cross(w, ref))
        v = _normalize(_cross(w, u))
        center = _mid(base, tip)
        ring = []
        for j in range(segs):
            angle = 2.0 * math.pi * j / segs
            ca, sa = math.cos(angle) * radius, math.sin(angle) * radius
            ring.append(self.vert((
                base[0] + u[0] * ca + v[0] * sa,
                base[1] + u[1] * ca + v[1] * sa,
                base[2] + u[2] * ca + v[2] * sa,
            )))
        tip_i = self.vert(tip)
        for j in range(segs):
            self.face(ring[j], ring[(j + 1) % segs], tip_i, center, role, tint)
        if base_cap:
            base_i = self.vert(base)
            for j in range(segs):
                self.face(base_i, ring[(j + 1) % segs], ring[j], center, role, tint)


EXPRESSIONS = (
    "neutral", "happy", "joy", "wink", "surprised", "love",
    "sad", "angry", "curious", "sleepy",
)

RED = "#dc3b32"
SNOW = "#f8fafc"
GOLD = "#facc15"
LEAF_GREEN = "#3fa34d"
ORANGE = "#f97316"
PURPLE = "#7c3aed"
DEEP_PURPLE = "#3b2166"
INK = "#111827"
STRAW = "#f2d184"
WOOD = "#6b4423"
TEAR = "#7dd3fc"


def _closed_eye(mesh, eye, role, arch=False, tint=1.0):
    x, y, z, rx, ry, rz = eye
    fz = z + rz * 0.62
    if arch:
        mesh.ellipsoid(
            (x, y + ry * 0.14, fz), (rx * 0.82, ry * 0.19, rz * 0.52),
            role=role, tint=tint, segs=8, rings=4,
        )
        for side in (-1, 1):
            mesh.ellipsoid(
                (x + side * rx * 0.60, y - ry * 0.02, fz),
                (rx * 0.44, ry * 0.19, rz * 0.48),
                role=role, tint=tint, segs=8, rings=4,
                rot=(0.0, 0.0, -side * 0.58),
            )
    else:
        mesh.ellipsoid(
            (x, y - ry * 0.05, fz), (rx * 1.02, ry * 0.18, rz * 0.56),
            role=role, tint=tint, segs=9, rings=4,
        )


def _heart(mesh, center, size, role=PINK, tint=1.05, depth=1.0):
    x, y, z = center
    mesh.ellipsoid(
        (x - size * 0.29, y + size * 0.16, z),
        (size * 0.35, size * 0.34, size * 0.27 * depth),
        role=role, tint=tint, segs=8, rings=5,
    )
    mesh.ellipsoid(
        (x + size * 0.29, y + size * 0.16, z),
        (size * 0.35, size * 0.34, size * 0.27 * depth),
        role=role, tint=tint, segs=8, rings=5,
    )
    mesh.ellipsoid(
        (x - size * 0.17, y - size * 0.13, z),
        (size * 0.32, size * 0.14, size * 0.23 * depth),
        role=role, tint=tint, segs=8, rings=4,
        rot=(0.0, 0.0, -0.72),
    )
    mesh.ellipsoid(
        (x + size * 0.17, y - size * 0.13, z),
        (size * 0.32, size * 0.14, size * 0.23 * depth),
        role=role, tint=tint, segs=8, rings=4,
        rot=(0.0, 0.0, 0.72),
    )


def _floating_hearts(mesh, anchor, count=3, tint=1.08, spread=1.0):
    ax, ay, az = anchor
    placements = (
        (-0.36, 0.20, 0.16, 0.115, PINK, 1.00),
        (0.38, 0.36, 0.08, 0.088, PINK, 0.90),
        (0.63, 0.12, 0.05, 0.068, ACCENT, 0.85),
        (-0.62, 0.44, 0.02, 0.060, PINK, 0.80),
    )
    for dx, dy, dz, size, role, factor in placements[:count]:
        _heart(
            mesh, (ax + dx * spread, ay + dy * spread, az + dz),
            size * spread, role=role, tint=tint * factor,
        )


def _eye_open(mesh, eye, style, look, role_override=None, scale=1.0):
    x, y, z, rx, ry, rz = eye
    rx, ry, rz = rx * scale, ry * scale, rz * scale
    lx, ly = look
    if style == "standard":
        mesh.ellipsoid((x, y, z), (rx, ry, rz), role=WHITE, tint=1.0, segs=12, rings=6)
        px = x + lx * rx * 0.26
        py = y + ly * ry * 0.25
        pz = z + rz * 0.72
        prx, pry, prz = rx * 0.52, ry * 0.56, rz * 0.55
        mesh.ellipsoid((px, py, pz), (prx, pry, prz), role=DARK, tint=1.0, segs=10, rings=5)
        mesh.ellipsoid(
            (px - prx * 0.32, py + pry * 0.35, pz + prz * 0.68),
            (prx * 0.32, pry * 0.32, prz * 0.32),
            role=WHITE, tint=1.0, segs=6, rings=4,
        )
    elif style == "dark":
        color = role_override if role_override is not None else DARK
        mesh.ellipsoid((x, y, z), (rx, ry, rz), role=color, tint=1.0, segs=11, rings=6)
        mesh.ellipsoid(
            (x - rx * 0.30 + lx * rx * 0.16, y + ry * 0.36 + ly * ry * 0.10, z + rz * 0.72),
            (rx * 0.27, ry * 0.25, rz * 0.27),
            role=SNOW, tint=1.0, segs=6, rings=4,
        )
    else:
        socket = DARK if role_override is None else DARK
        mesh.ellipsoid(
            (x, y, z - rz * 0.08), (rx * 1.08, ry * 1.08, rz * 0.8),
            role=socket, tint=0.6, segs=10, rings=5,
        )
        color = role_override if role_override is not None else LIGHT
        mesh.ellipsoid(
            (x + lx * rx * 0.14, y + ly * ry * 0.12, z + rz * 0.45),
            (rx * 0.82, ry * 0.86, rz * 0.62),
            role=color, tint=1.28, segs=10, rings=5,
        )
        mesh.ellipsoid(
            (x - rx * 0.24 + lx * rx * 0.12, y + ry * 0.30, z + rz * 0.88),
            (rx * 0.22, ry * 0.22, rz * 0.28),
            role=SNOW, tint=1.25, segs=6, rings=3,
        )


def _brows(mesh, eyes, mode, role, tint=1.0, flat=False):
    for index, eye in enumerate(eyes[:2]):
        x, y, z, rx, ry, rz = eye
        side = -1 if index == 0 else 1
        bx = x
        by = y + ry * 1.52
        rot = 0.0
        if mode == "sad":
            rot = -side * 0.40
        elif mode == "angry":
            rot = side * 0.44
        elif mode == "curious":
            if index == 1:
                by += ry * 0.42
                rot = side * 0.22
            else:
                rot = -side * 0.06
        else:
            continue
        bz = z + (rz * 0.55 if flat else rz * 0.36)
        mesh.ellipsoid(
            (bx, by, bz), (rx * 1.16, ry * 0.22, rz * 0.55),
            role=role, tint=tint, segs=8, rings=4, rot=(0.0, 0.0, rot),
        )


def _mouth(mesh, mouth, expression, role, look):
    x, y, z, rx, ry, rz = mouth
    x += look[0] * rx * 0.22
    y += look[1] * ry * 0.12
    fz = z + rz * 0.6
    if expression in ("happy", "joy", "love"):
        s = 1.42 if expression == "joy" else 1.0
        mesh.ellipsoid(
            (x, y - ry * 0.10, fz), (rx * 1.04 * s, ry * 1.34 * s, rz),
            role=role, tint=1.0, segs=10, rings=5,
        )
        mesh.ellipsoid(
            (x, y - ry * 0.62 * s, fz + rz * 0.48),
            (rx * 0.58 * s, ry * 0.48 * s, rz * 0.72),
            role=PINK, tint=1.05, segs=8, rings=4,
        )
    elif expression == "surprised":
        mesh.ellipsoid(
            (x, y - ry * 0.20, fz), (rx * 0.58, ry * 1.18, rz * 0.95),
            role=role, tint=1.0, segs=9, rings=5,
        )
    elif expression in ("sad", "angry"):
        mesh.ellipsoid(
            (x, y + ry * 0.02, fz), (rx * 0.62, ry * 0.38, rz),
            role=role, tint=1.0, segs=8, rings=4,
        )
        for side in (-1, 1):
            mesh.ellipsoid(
                (x + side * rx * 0.62, y - ry * 0.45, fz),
                (rx * 0.38, ry * 0.38, rz),
                role=role, tint=1.0, segs=8, rings=4,
            )
    elif expression == "wink":
        mesh.ellipsoid(
            (x + rx * 0.12, y - ry * 0.15, fz), (rx * 0.78, ry * 0.40, rz),
            role=role, tint=1.0, segs=9, rings=4,
        )
        mesh.ellipsoid(
            (x + rx * 0.80, y + ry * 0.10, fz), (rx * 0.34, ry * 0.40, rz),
            role=role, tint=1.0, segs=8, rings=4,
        )
    elif expression in ("curious", "sleepy"):
        mesh.ellipsoid(
            (x + look[0] * rx * 0.25, y - ry * 0.25, fz),
            (rx * 0.50, ry * 0.86, rz),
            role=role, tint=1.0, segs=9, rings=4,
        )
    else:
        mesh.ellipsoid(
            (x, y - ry * 0.18, fz), (rx * 0.72, ry * 0.38, rz),
            role=role, tint=1.0, segs=9, rings=4,
        )
        for side in (-1, 1):
            mesh.ellipsoid(
                (x + side * rx * 0.72, y + ry * 0.08, fz),
                (rx * 0.35, ry * 0.36, rz),
                role=role, tint=1.0, segs=8, rings=4,
            )


def add_face(
    mesh, eyes, mouth, expression="neutral", look=(0.0, 0.0),
    blink=False, style="standard", roles=None, mouth_role=DARK,
    brow_role=None, flat_panel=False, heart_anchor=None,
    blush=True, tint=1.0,
):
    expr = expression if expression in EXPRESSIONS else "neutral"
    lx = max(-1.0, min(1.0, float(look[0])))
    ly = max(-1.0, min(1.0, float(look[1])))
    look_clean = (lx, ly)
    if brow_role is None:
        brow_role = mouth_role if style == "glow" else DARK
    if roles is None:
        roles = [None, None]

    if expr == "joy":
        for index, eye in enumerate(eyes[:2]):
            color = roles[index] if roles[index] is not None else (
                mouth_role if style == "glow" else DARK
            )
            _closed_eye(mesh, eye, color, arch=True, tint=tint)
    elif expr == "love":
        for eye in eyes[:2]:
            _heart(
                mesh, (eye[0], eye[1] + eye[4] * 0.05, eye[2] + eye[5] * 0.70),
                min(eye[3] * 1.25, eye[4] * 1.10), role=PINK, tint=1.10,
                depth=0.85,
            )
    elif blink or expr == "sleepy":
        for index, eye in enumerate(eyes[:2]):
            color = roles[index] if roles[index] is not None else (
                mouth_role if style == "glow" else DARK
            )
            _closed_eye(mesh, eye, color, arch=False, tint=tint)
    else:
        for index, eye in enumerate(eyes[:2]):
            if expr == "wink" and index == 1:
                color = roles[index] if roles[index] is not None else (
                    mouth_role if style == "glow" else DARK
                )
                _closed_eye(mesh, eye, color, arch=True, tint=tint)
                continue
            scale = 1.0
            if expr == "surprised":
                scale = 1.13
            elif expr == "curious":
                scale = 1.04
            elif expr == "angry":
                scale = 0.97
            _eye_open(
                mesh, eye, style, look_clean,
                role_override=roles[index], scale=scale,
            )

    brow_mode = {
        "sad": "sad", "angry": "angry", "curious": "curious",
    }.get(expr)
    if brow_mode and not (blink or expr == "sleepy"):
        _brows(mesh, eyes, brow_mode, brow_role, tint=tint, flat=flat_panel)

    _mouth(mesh, mouth, expr, mouth_role, look_clean)

    if blush and expr in ("happy", "joy", "love", "curious"):
        eye0 = eyes[0]
        separation = abs(eyes[1][0] - eye0[0])
        cx = (eyes[0][0] + eyes[1][0]) * 0.5
        cy = eye0[1] - eye0[4] * 1.42
        for side in (-1, 1):
            px = cx + side * (separation * 0.72 + eye0[3] * 0.45)
            pz = eye0[2] + (eye0[5] * 0.28 if flat_panel else -eye0[5] * 0.35)
            mesh.ellipsoid(
                (px, cy, pz), (eye0[3] * 0.60, eye0[4] * 0.23, eye0[5] * 0.38),
                role=PINK, tint=1.04, segs=8, rings=4,
            )

    if expr == "sad":
        eye = eyes[0]
        mesh.ellipsoid(
            (eye[0] - eye[3] * 0.55, eye[1] - eye[4] * 1.22, eye[2] + eye[5] * 0.72),
            (eye[3] * 0.30, eye[4] * 0.52, eye[5] * 0.48),
            role=TEAR, tint=1.0, segs=7, rings=4,
        )

    if expr == "love":
        if heart_anchor is None:
            top = max(eye[1] + eye[4] * 2.1 for eye in eyes[:2])
            anchor = ((eyes[0][0] + eyes[1][0]) * 0.5, top, eyes[0][2] * 0.45)
        else:
            anchor = heart_anchor
        _floating_hearts(mesh, anchor, count=3, tint=tint * 1.06)


def add_accessory(mesh, shape, accessory):
    if not accessory:
        return
    kind = str(accessory).strip().lower()
    if kind in ("", "none"):
        return
    ax, ay, az = TOP_ANCHOR.get(shape, (0.0, 0.5, 0.0))

    if kind == "santa":
        mesh.ellipsoid((ax, ay + 0.01, az), (0.325, 0.085, 0.30), role=SNOW, segs=14, rings=5)
        mesh.cone((ax, ay + 0.025, az), (ax + 0.13, ay + 0.54, az - 0.06), 0.275, role=RED, segs=14)
        mesh.ellipsoid((ax + 0.13, ay + 0.56, az - 0.06), (0.10, 0.10, 0.10), role=SNOW, segs=10, rings=5)
        mesh.ellipsoid((ax - 0.245, ay + 0.055, az + 0.14), (0.078, 0.078, 0.072), role=SNOW, segs=9, rings=4)
    elif kind == "party":
        mesh.cone((ax, ay + 0.02, az), (ax + 0.035, ay + 0.56, az - 0.015), 0.25, role=PURPLE, segs=14, base_cap=True)
        mesh.ellipsoid((ax + 0.035, ay + 0.585, az - 0.015), (0.088, 0.088, 0.088), role=GOLD, segs=10, rings=5)
        mesh.ellipsoid((ax - 0.055, ay + 0.22, az + 0.165), (0.05, 0.05, 0.026), role=GOLD, segs=8, rings=4)
        mesh.ellipsoid((ax + 0.07, ay + 0.34, az + 0.105), (0.04, 0.04, 0.024), role=SNOW, segs=8, rings=4)
        mesh.ellipsoid((ax - 0.09, ay + 0.12, az + 0.21), (0.034, 0.034, 0.022), role=SNOW, segs=8, rings=4)
    elif kind == "hearts":
        _floating_hearts(mesh, (ax, ay - 0.03, az), count=4, tint=1.08, spread=1.0)
    elif kind == "witch":
        mesh.ellipsoid((ax, ay + 0.01, az), (0.43, 0.065, 0.37), role=DEEP_PURPLE, segs=16, rings=5)
        mesh.cone((ax, ay + 0.045, az), (ax + 0.10, ay + 0.63, az - 0.10), 0.245, role=DEEP_PURPLE, segs=16)
        mesh.ellipsoid((ax, ay + 0.11, az), (0.225, 0.05, 0.218), role=GOLD, segs=14, rings=4)
        mesh.ellipsoid((ax, ay + 0.11, az + 0.215), (0.065, 0.056, 0.03), role=GOLD, tint=1.15, segs=8, rings=4)
    elif kind == "flower":
        fx, fy, fz = ax + 0.15, ay + 0.14, az + 0.16
        mesh.cone((ax + 0.11, ay + 0.015, az + 0.07), (fx, fy - 0.02, fz), 0.028, role=LEAF_GREEN, segs=6)
        for k in range(5):
            angle = 2.0 * math.pi * k / 5.0
            px = fx + math.cos(angle) * 0.09
            py = fy + math.sin(angle) * 0.09
            mesh.ellipsoid(
                (px, py, fz), (0.080, 0.052, 0.030), role=PINK, tint=1.04,
                segs=8, rings=4, rot=(0.0, 0.0, angle),
            )
        mesh.ellipsoid((fx, fy, fz + 0.025), (0.062, 0.062, 0.045), role=GOLD, segs=9, rings=4)
        sx, sy, sz = ax - 0.22, ay + 0.055, az + 0.10
        for k in range(5):
            angle = 2.0 * math.pi * k / 5.0 + 0.3
            mesh.ellipsoid(
                (sx + math.cos(angle) * 0.062, sy + math.sin(angle) * 0.062, sz),
                (0.058, 0.040, 0.025), role=SNOW, tint=1.0,
                segs=7, rings=4, rot=(0.0, 0.0, angle),
            )
        mesh.ellipsoid((sx, sy, sz + 0.02), (0.042, 0.042, 0.035), role=GOLD, segs=8, rings=4)
    elif kind == "sunhat":
        mesh.ellipsoid((ax, ay + 0.02, az), (0.53, 0.062, 0.47), role=STRAW, segs=18, rings=5)
        mesh.ellipsoid((ax, ay + 0.155, az), (0.265, 0.19, 0.25), role=STRAW, tint=1.04, segs=16, rings=7)
        mesh.ellipsoid((ax, ay + 0.075, az), (0.288, 0.056, 0.268), role="#e85d75", segs=16, rings=4)
        mesh.ellipsoid((ax - 0.27, ay + 0.10, az + 0.17), (0.085, 0.07, 0.05), role=SNOW, segs=8, rings=4)
        mesh.ellipsoid((ax - 0.23, ay + 0.13, az + 0.19), (0.07, 0.06, 0.045), role=SNOW, segs=8, rings=4)
    elif kind == "leaf":
        mesh.ellipsoid(
            (ax + 0.12, ay + 0.12, az + 0.05), (0.205, 0.088, 0.04),
            role=ORANGE, segs=10, rings=4, rot=(0.0, 0.0, 0.52),
        )
        mesh.ellipsoid(
            (ax - 0.20, ay + 0.08, az + 0.06), (0.165, 0.075, 0.035),
            role=RED, segs=10, rings=4, rot=(0.0, 0.0, -0.52),
        )
        mesh.ellipsoid(
            (ax - 0.01, ay + 0.22, az), (0.17, 0.078, 0.038),
            role=GOLD, segs=10, rings=4, rot=(0.0, 0.0, 0.10),
        )
        mesh.cone((ax, ay - 0.01, az), (ax + 0.05, ay + 0.07, az + 0.02), 0.035, role=WOOD, segs=6)
    elif kind == "beanie":
        mesh.ellipsoid((ax, ay + 0.015, az), (0.325, 0.085, 0.302), role=SNOW, segs=16, rings=4)
        mesh.ellipsoid((ax, ay + 0.175, az), (0.30, 0.255, 0.28), role="#2f6fed", segs=18, rings=7)
        mesh.ellipsoid((ax, ay + 0.445, az), (0.098, 0.098, 0.098), role=SNOW, segs=10, rings=5)
        for dx in (-0.17, 0.0, 0.17):
            mesh.ellipsoid((ax + dx, ay + 0.19, az + 0.255), (0.025, 0.12, 0.025), role=SNOW, tint=0.95, segs=6, rings=4)
    elif kind == "nightcap":
        mesh.ellipsoid((ax, ay + 0.015, az), (0.305, 0.078, 0.285), role=SNOW, segs=14, rings=4)
        mesh.cone((ax, ay + 0.04, az), (ax + 0.34, ay + 0.36, az - 0.06), 0.255, role="#2d3a8c", segs=14)
        mesh.ellipsoid((ax + 0.36, ay + 0.38, az - 0.06), (0.088, 0.088, 0.088), role=SNOW, segs=10, rings=5)
        mesh.ellipsoid((ax - 0.06, ay + 0.11, az + 0.185), (0.044, 0.044, 0.028), role=GOLD, segs=7, rings=4)
        mesh.ellipsoid((ax + 0.05, ay + 0.19, az + 0.135), (0.036, 0.036, 0.024), role=GOLD, segs=7, rings=4)
        mesh.ellipsoid((ax + 0.17, ay + 0.255, az + 0.065), (0.032, 0.032, 0.022), role=GOLD, segs=7, rings=4)
    elif kind == "shades":
        sep, ey, ez, lrx, lry = SHADES_ANCHOR.get(shape, (0.20, 0.13, 0.47, 0.15, 0.105))
        for side in (-1, 1):
            mesh.ellipsoid(
                (side * sep, ey, ez + 0.025), (lrx, lry, 0.048),
                role=INK, tint=1.0, segs=14, rings=5,
            )
            mesh.ellipsoid(
                (side * sep - lrx * 0.34, ey + lry * 0.33, ez + 0.070),
                (lrx * 0.29, lry * 0.13, 0.020), role=SNOW, tint=1.05, segs=7, rings=3,
                rot=(0.0, 0.0, 0.35),
            )
            mesh.cone(
                (side * (sep + lrx * 0.82), ey + lry * 0.10, ez + 0.015),
                (side * (sep + lrx + 0.22), ey + lry * 0.18, ez - 0.32),
                0.028, role=INK, segs=6,
            )
        mesh.ellipsoid(
            (0.0, ey + lry * 12 if False else ey + lry * 0.12, ez + 0.03),
            (max(0.035, sep * 0.62), lry * 0.17, 0.042),
            role=INK, segs=8, rings=4,
        )


def _build_octocat(mesh, look, expression, blink, flap):
    lift = 0.12 if flap else 0.0
    mesh.ellipsoid((0.0, 0.02, 0.0), (0.58, 0.53, 0.52), role=BODY, tint=1.03, segs=24, rings=12)
    mesh.ellipsoid((0.0, -0.05, 0.32), (0.39, 0.37, 0.24), role=WHITE, tint=1.02, segs=16, rings=8)
    for side in (-1, 1):
        mesh.cone(
            (side * 0.34, 0.31, -0.01), (side * 0.56, 0.90, -0.04),
            0.225, role=BODY, tint=1.03, segs=12,
        )
        mesh.cone(
            (side * 0.36, 0.385, 0.09), (side * 0.525, 0.805, 0.035),
            0.112, role=PINK, tint=1.05, segs=10,
        )
    for side in (-1, 1):
        for x, y, z, radius, factor in (
            (0.40, -0.30, 0.07, 0.165, 0.98),
            (0.54, -0.42, 0.11, 0.138, 0.95),
            (0.65, -0.41 + lift * 0.5, 0.14, 0.112, 0.92),
            (0.70, -0.31 + lift, 0.17, 0.086, 1.04),
        ):
            mesh.ellipsoid(
                (side * x, y, z), (radius, radius * 0.94, radius * 0.90),
                role=BODY, tint=factor, segs=11, rings=5,
            )
        for x, y, z, radius, factor in (
            (0.17, -0.40, 0.26, 0.155, 1.0),
            (0.20, -0.53 + lift * 0.3, 0.30, 0.122, 0.97),
            (0.27, -0.60 + lift * 0.7, 0.33, 0.092, 1.05),
        ):
            mesh.ellipsoid(
                (side * x, y, z), (radius, radius * 0.93, radius * 0.90),
                role=BODY, tint=factor, segs=10, rings=5,
            )
    eyes = [(-0.235, 0.14, 0.455, 0.122, 0.155, 0.085), (0.235, 0.14, 0.455, 0.122, 0.155, 0.085)]
    mouth = (0.0, -0.18, 0.485, 0.060, 0.028, 0.035)
    mesh.ellipsoid((0.0, -0.035, 0.528), (0.066, 0.046, 0.045), role=PINK, tint=0.95, segs=9, rings=5)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="dark",
        roles=[DARK, DARK], mouth_role=DARK, brow_role=DARK,
        heart_anchor=(0.0, 0.62, 0.03), tint=1.0,
    )


def _build_duck(mesh, look, expression, blink, flap, variant="ducky"):
    blue = variant == "dewey"
    mesh.ellipsoid((0.0, -0.23, 0.0), (0.49, 0.37, 0.43), role=BODY, tint=0.97, segs=22, rings=11)
    mesh.ellipsoid((0.0, -0.24, 0.255), (0.32, 0.245, 0.235), role=LIGHT, tint=1.0, segs=16, rings=8)
    mesh.ellipsoid((0.0, 0.265, 0.025), (0.435, 0.375, 0.405), role=BODY, tint=1.035, segs=24, rings=12)
    mesh.cone((0.0, -0.08, -0.37), (0.0, 0.20, -0.69), 0.175, role=BODY, tint=1.02, segs=10, base_cap=True)
    for side in (-1, 1):
        if flap:
            mesh.ellipsoid(
                (side * 0.52, 0.03, 0.05), (0.145, 0.29, 0.25),
                role=BODY, tint=0.91, segs=12, rings=6, rot=(0.0, 0.0, side * 0.55),
            )
        else:
            mesh.ellipsoid(
                (side * 0.42, -0.19, 0.06), (0.16, 0.265, 0.27),
                role=BODY, tint=0.89, segs=12, rings=6, rot=(0.0, 0.0, side * 0.18),
            )
        mesh.ellipsoid(
            (side * 0.19, -0.55, 0.13), (0.17, 0.062, 0.23),
            role=WARM, tint=0.98, segs=11, rings=5,
        )
    tuft_count = 3 if blue else 2
    for index in range(tuft_count):
        offset = (index - (tuft_count - 1) / 2.0) * 0.075
        mesh.cone(
            (offset * 0.7, 0.58, 0.0), (offset * 1.25, 0.75 - abs(offset) * 0.35, -0.035),
            0.052, role=BODY, tint=1.10, segs=7, base_cap=True,
        )
    bill_w = 0.235 if blue else 0.22
    mesh.ellipsoid((0.0, 0.10, 0.395), (bill_w, 0.105, 0.16), role=WARM, tint=1.06, segs=16, rings=7)
    mesh.ellipsoid((0.0, 0.048, 0.385), (bill_w * 0.83, 0.055, 0.14), role=WARM, tint=0.88, segs=14, rings=5)
    eyes = [
        (-0.195, 0.345, 0.392, 0.092, 0.115, 0.072),
        (0.195, 0.345, 0.392, 0.092, 0.115, 0.072),
    ]
    mouth = (0.0, 0.105, 0.548, 0.115, 0.027, 0.030)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="standard",
        mouth_role=DARK, brow_role=DARK, heart_anchor=(0.0, 0.63, 0.03),
    )


def _build_ducky(mesh, look, expression, blink, flap):
    _build_duck(mesh, look, expression, blink, flap, variant="ducky")


def _build_dewey(mesh, look, expression, blink, flap):
    _build_duck(mesh, look, expression, blink, flap, variant="dewey")


def _build_codey(mesh, look, expression, blink, flap):
    mesh.ellipsoid((0.0, 0.115, -0.02), (0.50, 0.47, 0.43), role=BODY, tint=1.02, segs=24, rings=12)
    for side in (-1, 1):
        mesh.ellipsoid((side * 0.495, 0.125, 0.0), (0.12, 0.225, 0.245), role=DARK, tint=1.0, segs=16, rings=8)
        mesh.ellipsoid((side * 0.585, 0.14, 0.055), (0.055, 0.070, 0.070), role=WARM, tint=1.08, segs=9, rings=5)
    mesh.ellipsoid((0.0, 0.13, 0.42), (0.335, 0.27, 0.088), role=LIGHT, tint=0.98, segs=22, rings=8)
    mesh.cone((0.0, 0.535, -0.02), (0.0, 0.79, -0.03), 0.036, role=DARK, segs=8, base_cap=True)
    mesh.ellipsoid((0.0, 0.845, -0.03), (0.095, 0.095, 0.095), role=WARM, tint=1.10, segs=12, rings=6)
    arm_y = 0.08 if flap else -0.10
    for side in (-1, 1):
        mesh.ellipsoid(
            (side * 0.49, arm_y, 0.075), (0.145, 0.245, 0.155),
            role=BODY, tint=0.94, segs=12, rings=6, rot=(0.0, 0.0, -side * 0.36),
        )
        mesh.ellipsoid(
            (side * (0.69 if flap else 0.64), arm_y - (0.02 if flap else 0.18), 0.12),
            (0.115, 0.118, 0.115), role=DARK, segs=11, rings=5,
        )
        mesh.ellipsoid(
            (side * 0.205, -0.47, 0.095), (0.145, 0.155, 0.215),
            role=DARK, tint=1.08, segs=12, rings=6,
        )
        mesh.ellipsoid(
            (side * 0.21, -0.60, 0.145), (0.17, 0.072, 0.245),
            role=DARK, tint=0.86, segs=12, rings=5,
        )
    eyes = [
        (-0.145, 0.195, 0.495, 0.084, 0.108, 0.044),
        (0.145, 0.195, 0.495, 0.084, 0.108, 0.044),
    ]
    mouth = (0.0, 0.045, 0.499, 0.078, 0.027, 0.030)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="dark",
        roles=[DARK, DARK], mouth_role=DARK, brow_role=DARK,
        flat_panel=True, heart_anchor=(0.0, 0.68, 0.03),
    )


def _build_fireball(mesh, look, expression, blink, flap):
    mesh.cone((0.0, 0.25, -0.09), (0.0, 0.87, -0.19), 0.275, role=ACCENT, tint=1.04, segs=12, base_cap=True)
    mesh.cone((0.0, -0.10, -0.34), (0.0, 0.23, -0.88), 0.20, role=ACCENT, tint=0.91, segs=11, base_cap=True)
    for side in (-1, 1):
        mesh.cone((side * 0.17, 0.22, -0.10), (side * 0.36, 0.68, -0.16), 0.14, role=WARM, tint=1.08, segs=10, base_cap=True)
    mesh.ellipsoid((0.0, 0.0, 0.0), (0.48, 0.48, 0.45), role=BODY, tint=1.02, segs=24, rings=12)
    mesh.ellipsoid((0.0, -0.13, 0.245), (0.32, 0.285, 0.245), role=LIGHT, tint=0.99, segs=16, rings=8)
    mesh.cone((0.0, 0.36, -0.03), (0.07, 0.76, -0.13), 0.125, role=WARM, tint=1.13, segs=9, base_cap=True)
    for side in (-1, 1):
        mesh.ellipsoid(
            (side * (0.56 if flap else 0.47), 0.19 if flap else 0.01, 0.075),
            (0.13, 0.17, 0.14), role=ACCENT, tint=1.03, segs=11, rings=5,
            rot=(0.0, 0.0, -side * 0.42),
        )
        mesh.ellipsoid(
            (side * 0.205, -0.425, 0.14), (0.17, 0.088, 0.23),
            role=ACCENT, tint=0.93, segs=11, rings=5,
        )
    eyes = [(-0.19, 0.105, 0.40, 0.122, 0.15, 0.082), (0.19, 0.105, 0.40, 0.122, 0.15, 0.082)]
    mouth = (0.0, -0.105, 0.455, 0.070, 0.029, 0.032)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="standard",
        mouth_role=DARK, brow_role=DARK, heart_anchor=(0.0, 0.60, 0.03),
    )


def _build_rocky(mesh, look, expression, blink, flap):
    lift = 0.13 if flap else 0.0
    mesh.ellipsoid((0.0, 0.05, 0.0), (0.50, 0.46, 0.46), role=BODY, tint=1.02, segs=8, rings=6)
    mesh.ellipsoid((0.0, 0.40, 0.015), (0.32, 0.125, 0.29), role=ACCENT, tint=0.98, segs=10, rings=4)
    for side in (-1, 1):
        mesh.ellipsoid(
            (side * (0.39 + (0.07 if flap else 0.0)), -0.25 + lift, 0.0),
            (0.26, 0.24, 0.27), role=BODY, tint=0.88, segs=7, rings=5,
            rot=(0.0, 0.0, side * 0.25),
        )
        mesh.ellipsoid(
            (side * 0.22, -0.47, 0.14), (0.185, 0.095, 0.225),
            role=DEEP, tint=0.90, segs=7, rings=4,
        )
        mesh.ellipsoid(
            (side * 0.50, 0.015 + lift * 0.5, 0.07), (0.075, 0.06, 0.07),
            role=ACCENT, tint=1.04, segs=6, rings=4,
        )
    mesh.cone((0.05, 0.48, 0.0), (0.09, 0.65, 0.0), 0.028, role=DEEP, segs=6, base_cap=True)
    mesh.ellipsoid(
        (0.155, 0.655, 0.0), (0.105, 0.046, 0.04), role=ACCENT, tint=1.12,
        segs=7, rings=4, rot=(0.0, 0.0, 0.55),
    )
    mesh.ellipsoid(
        (-0.105, 0.64, -0.02), (0.088, 0.042, 0.037), role=ACCENT, tint=0.94,
        segs=7, rings=4, rot=(0.0, 0.0, -0.58),
    )
    eyes = [(-0.195, 0.10, 0.415, 0.10, 0.128, 0.075), (0.195, 0.10, 0.415, 0.10, 0.128, 0.075)]
    mouth = (0.0, -0.135, 0.432, 0.074, 0.030, 0.033)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="standard",
        mouth_role=DARK, brow_role=DARK, heart_anchor=(0.0, 0.57, 0.035),
    )


def _build_seedy(mesh, look, expression, blink, flap):
    mesh.ellipsoid((0.0, -0.45, -0.02), (0.34, 0.145, 0.30), role=DEEP, tint=0.95, segs=12, rings=5)
    mesh.ellipsoid((0.0, -0.03, 0.0), (0.47, 0.56, 0.43), role=BODY, tint=1.02, segs=24, rings=12)
    mesh.ellipsoid((0.0, -0.14, 0.26), (0.29, 0.31, 0.215), role=LIGHT, tint=1.0, segs=16, rings=8)
    mesh.cone((0.0, 0.46, 0.0), (0.025, 0.67, -0.01), 0.048, role=DEEP, tint=0.92, segs=7, base_cap=True)
    mesh.ellipsoid(
        (0.19, 0.70, -0.01), (0.245, 0.092, 0.055), role=ACCENT, tint=1.12,
        segs=10, rings=4, rot=(0.0, 0.0, 0.50),
    )
    mesh.ellipsoid(
        (-0.195, 0.66, -0.02), (0.205, 0.080, 0.050), role=ACCENT, tint=0.95,
        segs=10, rings=4, rot=(0.0, 0.0, -0.60),
    )
    for side in (-1, 1):
        mesh.ellipsoid(
            (side * (0.44 if not flap else 0.53), -0.045 if not flap else 0.13, 0.08),
            (0.115, 0.155, 0.125), role=BODY, tint=0.92, segs=11, rings=5,
            rot=(0.0, 0.0, -side * 0.42),
        )
        mesh.ellipsoid(
            (side * 0.20, -0.585, 0.14), (0.165, 0.075, 0.22),
            role=DEEP, tint=1.0, segs=11, rings=5,
        )
    eyes = [(-0.18, 0.075, 0.385, 0.108, 0.138, 0.083), (0.18, 0.075, 0.385, 0.108, 0.138, 0.083)]
    mouth = (0.0, -0.125, 0.425, 0.060, 0.028, 0.034)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="standard",
        mouth_role=DARK, brow_role=DARK, heart_anchor=(0.0, 0.58, 0.03),
    )


def _build_stacky(mesh, look, expression, blink, flap):
    mesh.ellipsoid((0.0, -0.35, 0.0), (0.46, 0.19, 0.39), role=DEEP, tint=1.0, segs=20, rings=8)
    mesh.ellipsoid((0.0, -0.10, 0.0), (0.40, 0.18, 0.35), role=ACCENT, tint=1.0, segs=20, rings=8)
    mesh.ellipsoid((0.0, 0.24, 0.0), (0.36, 0.31, 0.34), role=BODY, tint=1.02, segs=24, rings=12)
    mesh.ellipsoid((0.0, 0.565, 0.0), (0.095, 0.07, 0.095), role=LIGHT, tint=1.03, segs=10, rings=5)
    for side in (-1, 1):
        mesh.ellipsoid(
            (side * 0.40, -0.34, 0.10), (0.064, 0.064, 0.036),
            role=LIGHT, tint=0.95, segs=7, rings=4,
        )
        mesh.ellipsoid(
            (side * (0.43 if not flap else 0.52), 0.015 if not flap else 0.15, 0.07),
            (0.115, 0.16, 0.12), role=BODY, tint=0.94, segs=11, rings=5,
            rot=(0.0, 0.0, -side * 0.55),
        )
        mesh.ellipsoid(
            (side * 0.21, -0.50, 0.15), (0.16, 0.072, 0.215),
            role=DEEP, tint=0.85, segs=11, rings=5,
        )
    eyes = [(-0.155, 0.29, 0.305, 0.092, 0.118, 0.073), (0.155, 0.29, 0.305, 0.092, 0.118, 0.073)]
    mouth = (0.0, 0.135, 0.318, 0.060, 0.027, 0.032)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="standard",
        mouth_role=DARK, brow_role=DARK, heart_anchor=(0.0, 0.61, 0.03),
    )


def _build_bsod(mesh, look, expression, blink, flap):
    mesh.ellipsoid((0.0, 0.08, -0.06), (0.53, 0.45, 0.39), role=DARK, tint=1.02, segs=24, rings=12)
    mesh.ellipsoid((0.0, 0.085, 0.315), (0.435, 0.33, 0.058), role=DEEP, tint=0.80, segs=22, rings=8)
    mesh.ellipsoid((0.0, 0.085, 0.392), (0.405, 0.30, 0.062), role=BODY, tint=0.92, segs=22, rings=8)
    for cell in range(-2, 3):
        mesh.ellipsoid(
            (cell * 0.11, -0.398, 0.20 + (0.025 if abs(cell) < 2 else 0.0)),
            (0.040, 0.030, 0.040), role=LIGHT if cell % 2 else WARM, tint=1.0,
            segs=7, rings=3,
        )
    mesh.ellipsoid((0.0, -0.355, -0.04), (0.20, 0.105, 0.18), role=DARK, tint=0.88, segs=12, rings=5)
    mesh.ellipsoid((0.0, -0.47, 0.10), (0.36, 0.09, 0.25), role=DARK, tint=1.06, segs=18, rings=7)
    for y_pos in (-0.065, 0.065, 0.195):
        mesh.ellipsoid((0.512, y_pos, 0.20), (0.034, 0.034, 0.034), role=WARM, tint=0.95, segs=6, rings=4)
    eyes = [(-0.165, 0.155, 0.447, 0.10, 0.125, 0.040), (0.165, 0.155, 0.447, 0.10, 0.125, 0.040)]
    mouth = (0.0, 0.005, 0.450, 0.085, 0.030, 0.028)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="glow",
        roles=[LIGHT, LIGHT], mouth_role=LIGHT, brow_role=LIGHT,
        flat_panel=True, heart_anchor=(0.0, 0.57, 0.035),
    )


def _build_null_signal(mesh, look, expression, blink, flap):
    mesh.ellipsoid((0.0, 0.10, -0.01), (0.47, 0.40, 0.40), role=BODY, tint=1.02, segs=24, rings=12)
    mesh.ellipsoid((0.0, 0.09, 0.405), (0.35, 0.262, 0.090), role=DARK, tint=0.72, segs=22, rings=8)
    mesh.cone((0.0, -0.22, 0.0), (0.0, -0.66, 0.03), 0.20, role=BODY, tint=0.90, segs=12, base_cap=True)
    for side in (-1, 1):
        mesh.cone(
            (side * 0.20, -0.18, 0.0), (side * 0.35, -0.56, 0.04),
            0.135, role=DEEP, tint=0.92, segs=10, base_cap=True,
        )
        mesh.ellipsoid(
            (side * (0.50 if not flap else 0.57), -0.02 if not flap else 0.18, 0.06),
            (0.10, 0.115, 0.11), role=BODY, tint=0.92, segs=10, rings=5,
        )
    mesh.cone((0.0, 0.47, -0.01), (0.0, 0.73, -0.02), 0.036, role=DEEP, tint=0.92, segs=7, base_cap=True)
    mesh.ellipsoid((0.0, 0.79, -0.02), (0.085, 0.085, 0.085), role=PINK, tint=1.06, segs=11, rings=5)
    for position, radii, role, tint in (
        ((0.62, 0.30, 0.06), (0.075, 0.032, 0.050), WARM, 1.12),
        ((-0.61, 0.24, 0.05), (0.062, 0.028, 0.045), PINK, 1.10),
        ((0.60, -0.04, 0.08), (0.045, 0.030, 0.040), ACCENT, 1.10),
        ((-0.66, -0.10, 0.05), (0.055, 0.028, 0.035), LIGHT, 1.05),
    ):
        mesh.ellipsoid(position, radii, role=role, tint=tint, segs=7, rings=4)
    eyes = [(-0.155, 0.155, 0.497, 0.085, 0.120, 0.042), (0.155, 0.155, 0.497, 0.085, 0.120, 0.042)]
    mouth = (0.0, 0.005, 0.502, 0.080, 0.028, 0.030)
    add_face(
        mesh, eyes, mouth, expression, look, blink, style="glow",
        roles=[WARM, PINK], mouth_role=ACCENT, brow_role=LIGHT,
        flat_panel=True, heart_anchor=(0.0, 0.60, 0.03),
    )


BUILDERS = {
    "octocat": _build_octocat,
    "ducky": _build_ducky,
    "codey": _build_codey,
    "dewey": _build_dewey,
    "fireball": _build_fireball,
    "rocky": _build_rocky,
    "seedy": _build_seedy,
    "stacky": _build_stacky,
    "bsod": _build_bsod,
    "null_signal": _build_null_signal,
}

SHAPES = tuple(BUILDERS)


def build_mesh(shape, look=(0.0, 0.0), expression="neutral", blink=False, accessory=None, flap=0):
    key = str(shape)
    builder = BUILDERS.get(key, BUILDERS["octocat"])
    mesh = Mesh()
    builder(mesh, look, expression, bool(blink), bool(flap))
    add_accessory(mesh, key if key in BUILDERS else "octocat", accessory)
    return mesh




