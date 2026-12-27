import math
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from pet_models import (
    EXPRESSIONS, GROUND, ROLE_NAMES, SHAPES, STYLE_DEFAULTS,
    build_mesh, _rotate_point, _normalize, _dot, _sub, mono_palette,
    resolve_palette,
)

CAMERA_Z = 5.0
SS = 2

LIGHT_V = _normalize((-0.44, 0.80, 0.72))
FILL_V = _normalize((0.62, 0.16, 0.72))
HALF_V = _normalize((LIGHT_V[0], LIGHT_V[1], LIGHT_V[2] + 1.0))


def _parse_rgb(value, fallback=(255, 255, 255)):
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return fallback
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return fallback


def _palette_rgb(shape, palette=None, mono=None):
    if mono:
        resolved = mono_palette(_clean_hex(mono, "#ffd84d"))
        return tuple(_parse_rgb(resolved[key], (255, 255, 255)) for key in ROLE_NAMES)
    resolved = resolve_palette(shape, palette)
    return tuple(_parse_rgb(color, (255, 255, 255)) for color in resolved)


def _clean_hex(value, fallback="#ffd84d"):
    text = str(value or "").strip()
    if text and not text.startswith("#"):
        text = "#" + text
    if len(text) == 4:
        text = "#" + "".join(ch * 2 for ch in text[1:])
    if len(text) == 7:
        try:
            int(text[1:], 16)
            return text.lower()
        except ValueError:
            pass
    return fallback


def _shade(role, tint, palette_rgb, diffuse, fill, spec):
    if isinstance(role, str):
        base = _parse_rgb(role, (200, 200, 200))
        emissive = False
    else:
        index = int(role)
        base = palette_rgb[index] if 0 <= index < len(palette_rgb) else (255, 255, 255)
        emissive = tint >= 1.15
    tint = float(tint)
    base_r = min(255.0, base[0] * tint)
    base_g = min(255.0, base[1] * tint)
    base_b = min(255.0, base[2] * tint)
    if emissive:
        light = 1.03 + 0.16 * diffuse
    else:
        light = 0.43 + 0.67 * diffuse + 0.16 * fill
    add = 255.0 * spec * (0.62 if emissive else 0.42)
    return (
        max(0, min(255, int(base_r * light + add))),
        max(0, min(255, int(base_g * light + add))),
        max(0, min(255, int(base_b * light + add))),
        255,
    )


@lru_cache(maxsize=192)
def _mesh(shape, look_x4, look_y4, blink, expression, flap, accessory_key):
    return build_mesh(
        shape, (look_x4 / 4.0, look_y4 / 4.0), expression,
        bool(blink), accessory_key or None, flap,
    )


@lru_cache(maxsize=128)
def _render_cached(
    shape, yaw, pitch, roll, look_x4, look_y4, blink, expression,
    flap, accessory_key, palette_tuple, width, height, zoom_x10,
):
    mesh = _mesh(shape, look_x4, look_y4, blink, expression, flap, accessory_key)
    zoom = zoom_x10 / 10.0
    W, H = width * SS, height * SS
    image = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    scale0 = height * 0.47 * zoom * SS
    focal = scale0 * CAMERA_Z
    cx = W * 0.5
    cy = H * 0.633
    ground_y = cy - GROUND.get(shape, -0.67) * scale0
    shadow_w = scale0 * 0.68
    shadow_h = max(2.0 * SS, scale0 * 0.080)
    draw.ellipse(
        (cx - shadow_w, ground_y - shadow_h, cx + shadow_w, ground_y + shadow_h),
        fill=(4, 6, 10, 62),
    )

    angles = (math.radians(yaw), math.radians(pitch), math.radians(roll))
    cyaw, syaw = math.cos(angles[0]), math.sin(angles[0])
    cp, sp = math.cos(angles[1]), math.sin(angles[1])
    cr, sr = math.cos(angles[2]), math.sin(angles[2])
    rotated = [_rotate_point(v, cyaw, syaw, cp, sp, cr, sr) for v in mesh.vertices]

    faces_to_draw = []
    for ia, ib, ic, nx, ny, nz, role, tint in mesh.faces:
        a, b, c = rotated[ia], rotated[ib], rotated[ic]
        normal = _rotate_point((nx, ny, nz), cyaw, syaw, cp, sp, cr, sr)
        centroid = (
            (a[0] + b[0] + c[0]) / 3.0,
            (a[1] + b[1] + c[1]) / 3.0,
            (a[2] + b[2] + c[2]) / 3.0,
        )
        view = _normalize((-centroid[0], -centroid[1], CAMERA_Z - centroid[2]))
        facing = _dot(normal, view)
        if facing <= 0.012:
            continue
        r0 = CAMERA_Z - a[2]
        r1 = CAMERA_Z - b[2]
        r2 = CAMERA_Z - c[2]
        if r0 <= 0.3 or r1 <= 0.3 or r2 <= 0.3:
            continue
        diffuse = max(0.0, _dot(normal, LIGHT_V))
        fill = max(0.0, _dot(normal, FILL_V))
        spec_power = max(0.0, _dot(normal, HALF_V))
        spec = (spec_power ** 14) * 0.8
        s0 = focal / r0
        s1 = focal / r1
        s2 = focal / r2
        points = (
            (cx + a[0] * s0, cy - a[1] * s0),
            (cx + b[0] * s1, cy - b[1] * s1),
            (cx + c[0] * s2, cy - c[1] * s2),
        )
        color = _shade(role, tint, palette_tuple, diffuse, fill, spec)
        depth = (a[2] + b[2] + c[2]) / 3.0
        faces_to_draw.append((depth, points, color))

    faces_to_draw.sort(key=lambda item: item[0])
    for _depth, points, color in faces_to_draw:
        draw.polygon(points, fill=color, outline=color)

    return image.resize((width, height), Image.Resampling.LANCZOS)


def render_pet(
    shape="octocat", yaw=0.0, pitch=6.0, roll=0.0, look=(0.0, 0.0),
    blink=False, expression="neutral", flap=0, accessory=None, palette=None,
    mono=None, size=(190, 165), zoom=1.0,
):
    key = str(shape)
    if key not in STYLE_DEFAULTS:
        key = "octocat"
    expr = str(expression)
    if expr not in EXPRESSIONS:
        expr = "neutral"
    look_x = max(-1.0, min(1.0, float(look[0])))
    look_y = max(-1.0, min(1.0, float(look[1])))
    look_x4 = int(round(look_x * 4.0))
    look_y4 = int(round(look_y * 4.0))
    palette_rgb = _palette_rgb(key, palette, mono)
    accessory_key = str(accessory or "").strip().lower()
    width = max(8, int(size[0]))
    height = max(8, int(size[1]))
    zoom_x10 = int(round(max(0.2, min(2.4, float(zoom))) * 10.0))
    return _render_cached(
        key, int(round(yaw)), int(round(pitch)), int(round(roll)),
        look_x4, look_y4, int(bool(blink)), expr, int(bool(flap)),
        accessory_key, palette_rgb, width, height, zoom_x10,
    )


_OPAQUE_LUT = [255 if value >= 110 else 0 for value in range(256)]
_SEMI_LUT = [255 if 22 <= value < 110 else 0 for value in range(256)]
_DARK_LUT = [255 if value < 70 else 0 for value in range(256)]
_CHECKER_CACHE = {}


def _checker(size):
    cached = _CHECKER_CACHE.get(size)
    if cached is not None:
        return cached
    width, height = size
    even = (b"\xff\x00" * ((width + 1) // 2))[:width]
    odd = (b"\x00\xff" * ((width + 1) // 2))[:width]
    data = b"".join(even if y % 2 == 0 else odd for y in range(height))
    checker = Image.frombytes("L", size, data)
    if len(_CHECKER_CACHE) > 16:
        _CHECKER_CACHE.clear()
    _CHECKER_CACHE[size] = checker
    return checker


def to_tk_image(image, key=(1, 2, 3)):
    width, height = image.size
    out = Image.new("RGB", (width, height), key)
    rgba = image.convert("RGBA")
    rgb = rgba.convert("RGB")
    red, green, blue, alpha = rgba.split()
    opaque_mask = alpha.point(_OPAQUE_LUT)
    if opaque_mask.getbbox():
        out.paste(rgb, (0, 0), opaque_mask)
    semi_mask = alpha.point(_SEMI_LUT)
    if semi_mask.getbbox():
        brightness = ImageChops.lighter(ImageChops.lighter(red, green), blue)
        dark_mask = brightness.point(_DARK_LUT)
        shadow_mask = ImageChops.multiply(ImageChops.multiply(semi_mask, dark_mask), _checker((width, height)))
        if shadow_mask.getbbox():
            out.paste(rgb, (0, 0), shadow_mask)
    return out


def make_icon(shape="octocat", size=64, palette=None, yaw=-12, pitch=7, zoom=1.0):
    return render_pet(
        shape, yaw=yaw, pitch=pitch, size=(size, size), palette=palette,
        zoom=zoom, expression="neutral",
    )


def clear_cache():
    _render_cached.cache_clear()
    _mesh.cache_clear()
