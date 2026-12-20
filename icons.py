import math
import struct
import zlib

# Colours
BG = (11, 18, 32)        # dark navy, matches the dashboard
GEAR = (14, 165, 233)    # electric blue
ARROW = (249, 115, 22)   # safety orange

TEETH = 8
R_OUTER = 0.37           # tooth tip radius (fraction of icon size)
R_ROOT = 0.30            # tooth base radius
HOLE = 0.12              # centre hole radius


def _gear_radius(theta):
    """Radius of the gear outline at angle theta (trapezoid teeth)."""
    period = 2 * math.pi / TEETH
    t = (theta % period) / period
    if 0.12 <= t <= 0.38:
        return R_OUTER
    if 0.04 < t < 0.12:
        return R_ROOT + (R_OUTER - R_ROOT) * (t - 0.04) / 0.08
    if 0.38 < t < 0.46:
        return R_OUTER - (R_OUTER - R_ROOT) * (t - 0.38) / 0.08
    return R_ROOT


def _in_arrow(x, y):
    """Upward arrow centred in the gear."""
    # Shaft
    if 0.455 <= y <= 0.68 and abs(x - 0.5) <= 0.055:
        return True
    # Triangular head: tip at y=0.26, base at y=0.46
    if 0.26 <= y <= 0.46:
        half = 0.16 * (y - 0.26) / 0.20
        if abs(x - 0.5) <= half:
            return True
    return False


def _color_at(x, y):
    """Colour of the icon at a point (x, y), each between 0 and 1."""
    if _in_arrow(x, y):
        return ARROW
    dx = x - 0.5
    dy = y - 0.5
    d = math.hypot(dx, dy)
    if d <= _gear_radius(math.atan2(dy, dx)):
        if d <= HOLE:
            return BG
        return GEAR
    return BG


def _render(size, ss=3):
    """Render rows of RGB bytes with ss x ss supersampling for smooth edges."""
    n = ss * ss
    rows = []
    for py in range(size):
        row = bytearray()
        for px in range(size):
            r = g = b = 0
            for sy in range(ss):
                y = (py + (sy + 0.5) / ss) / size
                for sx in range(ss):
                    x = (px + (sx + 0.5) / ss) / size
                    cr, cg, cb = _color_at(x, y)
                    r += cr
                    g += cg
                    b += cb
            row.extend((r // n, g // n, b // n))
        rows.append(bytes(row))
    return rows


def _png(size, rows):
    """Encode RGB rows as a PNG file (standard library only)."""
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def make_icons():
    """Return a dict of filename -> PNG bytes for the site."""
    return {
        "icon-192.png": _png(192, _render(192)),
        "icon-512.png": _png(512, _render(512)),
        "apple-touch-icon.png": _png(180, _render(180)),
    }


if __name__ == "__main__":
    # Optional: run "python icons.py" locally to create the PNG files for preview.
    import os
    os.makedirs("docs", exist_ok=True)
    for name, data in make_icons().items():
        with open(os.path.join("docs", name), "wb") as f:
            f.write(data)
        print("Wrote", name)
