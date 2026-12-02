#!/usr/bin/env python3
"""Generate the Flappy Tunki pixel-art sprite sheets.

Everything is drawn procedurally at 1 pixel = 1 art pixel, using only the
Python standard library. In game, textures are shown at 2 points per pixel
with nearest-neighbour filtering.

Usage:
    python3 Scripts/generate_sprites.py [--out Art/Sprites] [--preview DIR]
"""

import argparse
import json
import math
import os
import random
import struct
import zlib

# ---------------------------------------------------------------------------
# Canvas & PNG output
# ---------------------------------------------------------------------------


def rgb(r, g, b, a=255):
    return (r, g, b, a)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = [[None] * w for _ in range(h)]

    def inside(self, x, y):
        return 0 <= x < self.w and 0 <= y < self.h

    def get(self, x, y):
        return self.px[y][x] if self.inside(x, y) else None

    def set(self, x, y, c):
        if self.inside(x, y):
            self.px[y][x] = c

    def fill(self, mask, c):
        for x, y in mask:
            self.set(x, y, c)

    def opaque(self):
        return {(x, y) for y in range(self.h) for x in range(self.w)
                if self.px[y][x] is not None}

    def blit(self, src, ox, oy):
        for y in range(src.h):
            for x in range(src.w):
                c = src.px[y][x]
                if c is not None:
                    self.set(ox + x, oy + y, blend(self.get(ox + x, oy + y), c))

    def scaled(self, n):
        out = Canvas(self.w * n, self.h * n)
        for y in range(out.h):
            for x in range(out.w):
                out.px[y][x] = self.px[y // n][x // n]
        return out

    def save(self, path):
        raw = bytearray()
        for row in self.px:
            raw.append(0)
            for c in row:
                raw.extend(c if c is not None else (0, 0, 0, 0))

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 6, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        png += chunk(b"IEND", b"")
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)


def blend(dst, src):
    if src is None:
        return dst
    if dst is None or src[3] == 255:
        return src
    a = src[3] / 255
    da = dst[3] / 255
    oa = a + da * (1 - a)
    if oa == 0:
        return None
    mix = [round((src[i] * a + dst[i] * da * (1 - a)) / oa) for i in range(3)]
    return (*mix, round(oa * 255))


def lerp_color(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(4))


# ---------------------------------------------------------------------------
# Masks (sets of (x, y) pixel coordinates)
# ---------------------------------------------------------------------------


def ellipse(cx, cy, rx, ry):
    m = set()
    for y in range(math.floor(cy - ry) - 1, math.ceil(cy + ry) + 2):
        for x in range(math.floor(cx - rx) - 1, math.ceil(cx + rx) + 2):
            if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                m.add((x, y))
    return m


def circle(cx, cy, r):
    return ellipse(cx, cy, r, r)


def rect(x, y, w, h):
    return {(i, j) for j in range(y, y + h) for i in range(x, x + w)}


def polygon(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    m = set()
    for y in range(math.floor(min(ys)), math.ceil(max(ys)) + 1):
        for x in range(math.floor(min(xs)), math.ceil(max(xs)) + 1):
            px, py = x + 0.5, y + 0.5
            inside = False
            j = len(pts) - 1
            for i in range(len(pts)):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            if inside:
                m.add((x, y))
    return m


def rim(mask, dx, dy, depth=1):
    """Pixels of mask within `depth` steps of its edge in direction (dx, dy)."""
    return {(x, y) for x, y in mask
            if any((x + dx * k, y + dy * k) not in mask for k in range(1, depth + 1))}


def outline(canvas, color, diagonal=False):
    solid = canvas.opaque()
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        dirs += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    edge = set()
    for x, y in solid:
        for dx, dy in dirs:
            p = (x + dx, y + dy)
            if p not in solid and canvas.inside(*p):
                edge.add(p)
    canvas.fill(edge, color)


def drop_shadow(canvas, color):
    solid = canvas.opaque()
    canvas.fill({(x, y + 1) for x, y in solid if (x, y + 1) not in solid}, color)


def hash2(x, y, seed=0):
    n = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFFFF


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

INK = rgb(34, 20, 28)            # universal dark outline
ORANGE_HI = rgb(255, 176, 64)
ORANGE = rgb(250, 112, 22)
ORANGE_SH = rgb(206, 66, 18)
WHITE = rgb(255, 255, 255)

STONE_HI = rgb(170, 176, 160)
STONE = rgb(128, 136, 124)
STONE_SH = rgb(92, 100, 94)
STONE_INK = rgb(34, 40, 40)
MOSS_HI = rgb(140, 190, 70)
MOSS = rgb(86, 146, 58)

# ---------------------------------------------------------------------------
# Tunki (Andean cock-of-the-rock) frames, 52x52, facing right
#
# Built from the painted source sheet in Art/Source by snapping it to its
# pixel grid (see pixelate_sheet.py). Shown at 1 point per pixel.
# ---------------------------------------------------------------------------

TUNKI_SOURCE = os.path.join("Art", "Source", "tunki_sheet.png")
TUNKI_CELL = 52
TUNKI_FRAMES = ["tunki_flap_0", "tunki_flap_1", "tunki_flap_2", "tunki_glide", "tunki_hit"]


def build_tunki(root):
    from pixelate_sheet import pixelate  # imports this module, so load lazily
    return pixelate(os.path.join(root, TUNKI_SOURCE), len(TUNKI_FRAMES), TUNKI_CELL, TUNKI_FRAMES)


# ---------------------------------------------------------------------------
# Inca stone pillars, built from the painted source sheet in Art/Source.
# Shown at 1 point per pixel. All pieces are centred on the pillar's x.
# ---------------------------------------------------------------------------

PILLAR_SOURCE = os.path.join("Art", "Source", "pillars_sheet.png")


def crop_opaque(c):
    solid = c.opaque()
    xs = [p[0] for p in solid]
    ys = [p[1] for p in solid]
    return crop(c, {"x": min(xs), "y": min(ys), "w": max(xs) - min(xs) + 1, "h": max(ys) - min(ys) + 1})


def is_dark(col):
    return col is not None and sum(col[:3]) < 200


def vertical_tile(shaft):
    """Cut the shaft between two mortar lines two courses apart (running
    bond repeats every two courses), choosing the pair whose joints match."""
    inner = range(4, shaft.w - 4)
    mortar = [y for y in range(shaft.h)
              if sum(is_dark(shaft.get(x, y)) for x in inner) >= 0.8 * len(inner)]

    def joints(y):
        return [is_dark(shaft.get(x, y)) for x in inner]

    best = None
    for top, bottom in zip(mortar, mortar[2:]):
        if bottom + 3 >= shaft.h:
            break
        score = sum(a == b for k in (1, 2, 3) for a, b in zip(joints(top + k), joints(bottom + k)))
        if best is None or score > best[0]:
            best = (score, top, bottom)
    _, top, bottom = best
    return crop(shaft, {"x": 0, "y": top, "w": shaft.w, "h": bottom - top})


def widen(c, width):
    """Repeat the column inside a stone face that crosses no vertical joint."""
    while c.w < width:
        candidates = [x for x in range(c.w // 4, 3 * c.w // 4)
                      if not any(is_dark(c.get(x, y)) or is_dark(c.get(x + 1, y))
                                 for y in range(c.h)
                                 if not all(is_dark(c.get(i, y)) for i in range(4, c.w - 4)))]
        x = min(candidates, key=lambda i: abs(i - c.w / 2)) if candidates else c.w // 2
        out = Canvas(c.w + 1, c.h)
        for y in range(c.h):
            out.px[y] = c.px[y][:x + 1] + c.px[y][x:]
        c = out
    return c


def solid_rows(c, fraction=0.6):
    """Rows that are mostly stone, as opposed to plants and vines."""
    return [y for y in range(c.h) if sum(1 for x in range(c.w) if c.get(x, y)) >= fraction * c.w]


def build_pillars(root):
    from pixelate_sheet import pixelate_frames  # imports this module, so load lazily
    pieces = dict(pixelate_frames(os.path.join(root, PILLAR_SOURCE), 3,
                                  ["pillar_cap_up", "shaft", "pillar_cap_down"]))
    cap_up = crop_opaque(pieces["pillar_cap_up"])
    cap_down = crop_opaque(pieces["pillar_cap_down"])
    # the cap's own shaft section (its bottom row) sets the shaft width
    bottom = [x for x in range(cap_up.w) if cap_up.get(x, cap_up.h - 1)]
    body = widen(vertical_tile(crop_opaque(pieces["shaft"])), max(bottom) - min(bottom) + 1)
    sheet, frames = pack_row([("pillar_body", body), ("pillar_cap_up", cap_up),
                              ("pillar_cap_down", cap_down)], pad=2)
    info = {
        "shaftWidth": body.w,
        # first stone row of the up cap / last stone row of the down cap;
        # plants above and vines below are decoration, not collision
        "capUpSolidTop": solid_rows(cap_up)[0],
        "capDownSolidBottom": solid_rows(cap_down)[-1],
    }
    return sheet, frames, info


# ---------------------------------------------------------------------------
# Ground, built from the painted source strip in Art/Source. Shown at
# 1 point per pixel; tiles horizontally.
# ---------------------------------------------------------------------------

GROUND_SOURCE = os.path.join("Art", "Source", "ground_sheet.png")


def column_mismatch(c, x0, x1):
    """Pixels that differ noticeably between columns x0 and x1."""
    n = 0
    for y in range(c.h):
        p, q = c.get(x0, y), c.get(x1, y)
        if (p is None) != (q is None):
            n += 1
        elif p is not None and sum(abs(p[i] - q[i]) for i in range(3)) > 60:
            n += 1
    return n


def horizontal_tile(strip, min_width=60):
    """Cut one seamless repeat out of a strip painted as a repeating pattern."""
    def mean_mismatch(period):
        xs = range(0, strip.w - period)
        return sum(column_mismatch(strip, x, x + period) for x in xs) / len(xs)

    period = min(range(min_width, strip.w - 10), key=mean_mismatch)
    x0 = min(range(0, strip.w - period), key=lambda x: column_mismatch(strip, x, x + period))
    return crop(strip, {"x": x0, "y": 0, "w": period, "h": strip.h})


def build_ground(root):
    from pixelate_sheet import pixelate_frames  # imports this module, so load lazily
    (_, strip), = pixelate_frames(os.path.join(root, GROUND_SOURCE), 1, ["ground"],
                                  sky=True, outline=False)
    tile = horizontal_tile(crop_opaque(strip))
    sheet, frames = single("ground", tile)
    # grass blades poke above the first fully solid row, where the bird lands
    info = {"solidTop": solid_rows(tile, 1.0)[0]}
    return sheet, frames, info


# ---------------------------------------------------------------------------
# Backgrounds (all tile horizontally)
# ---------------------------------------------------------------------------

BG_W = 256
BAYER4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

SKY_TOP = rgb(58, 128, 206)
SKY_BOTTOM = rgb(196, 230, 242)


def draw_sky(h=422, w=64, steps=9):
    c = Canvas(w, h)
    palette = [lerp_color(SKY_TOP, SKY_BOTTOM, i / (steps - 1)) for i in range(steps)]
    for y in range(h):
        f = (y / (h - 1)) ** 1.2 * (steps - 1)
        base = min(int(f), steps - 2)
        frac = f - base
        for x in range(w):
            threshold = (BAYER4[y % 4][x % 4] + 0.5) / 16
            c.set(x, y, palette[base + 1] if frac > threshold else palette[base])
    return c


def periodic(x, terms):
    return sum(a * math.sin(2 * math.pi * k * x / BG_W + p) for a, k, p in terms)


def wrap_mask(mask):
    return {(x % BG_W, y) for x, y in mask}


def draw_clouds(h=80):
    c = Canvas(BG_W, h)
    rng = random.Random(3)
    hi = rgb(255, 255, 255)
    mid = rgb(236, 244, 250)
    sh = rgb(196, 218, 236)
    for cx in (20, 100, 175, 230):
        cy = rng.randint(30, 55)
        puff = set()
        for _ in range(6):
            puff |= circle(cx + rng.randint(-22, 22), cy + rng.randint(-6, 4), rng.randint(7, 13))
        puff |= rect(cx - 26, cy + 2, 52, 8)
        puff = {(x, y) for x, y in wrap_mask(puff) if y < cy + 10}
        c.fill(puff, mid)
        c.fill(rim(puff, 0, -1, 2), hi)
        c.fill(rim(puff, 0, 1, 3), sh)
    return c


def ridge_fill(c, heights, base_col, hi_col, texture=None):
    m = set()
    for x in range(BG_W):
        top = c.h - heights[x]
        for y in range(max(0, top), c.h):
            m.add((x, y))
    c.fill(m, base_col)
    # light comes from the upper left: up-slopes facing left get a lit rim
    for x in range(BG_W):
        top = c.h - heights[x]
        left = c.h - heights[(x - 1) % BG_W]
        if top < left:  # rising towards the right: lit face
            for y in range(top, min(left + 1, c.h)):
                c.set(x, y, hi_col)
        c.set(x, top, hi_col)
    if texture:
        texture(m)
    return m


def mist(c, start, col):
    for y in range(start, c.h):
        t = (y - start) / max(1, c.h - start - 1)
        for x in range(c.w):
            if t * 16 > BAYER4[y % 4][x % 4]:
                c.set(x, y, col)


def draw_mountains_far(h=150):
    c = Canvas(BG_W, h)
    back = [round(96 + periodic(x, [(18, 2, 0.4), (10, 5, 1.7), (5, 11, 0.2)])
                  + 24 * (1 - abs(math.sin(math.pi * x / BG_W * 3 + 0.6))) ** 3)
            for x in range(BG_W)]
    front = [round(62 + periodic(x, [(16, 3, 2.1), (8, 7, 0.9), (4, 13, 2.5)])
                   + 22 * (1 - abs(math.sin(math.pi * x / BG_W * 2 + 1.9))) ** 4)
             for x in range(BG_W)]
    ridge_fill(c, back, rgb(150, 186, 214), rgb(178, 208, 228))
    ridge_fill(c, front, rgb(118, 158, 196), rgb(146, 182, 212))
    mist(c, h - 30, rgb(190, 222, 238))
    return c


def draw_mountains_near(h=130):
    c = Canvas(BG_W, h)
    heights = [round(70 + periodic(x, [(20, 2, 2.8), (12, 5, 0.3), (6, 9, 1.2)])
                     + 26 * (1 - abs(math.sin(math.pi * x / BG_W * 2 + 0.3))) ** 4)
               for x in range(BG_W)]
    base = rgb(62, 120, 118)
    lit = rgb(86, 148, 132)
    dark = rgb(46, 96, 100)

    def forest(m):
        for x, y in m:
            top = c.h - heights[x]
            if y > top + 2 and hash2(x, y, 31) % 9 == 0:
                c.set(x, y, dark)
            if y == top - 1 + 0 and hash2(x, 0, 32) % 3 == 0:
                c.set(x, y - 1, base)  # tree bumps on the skyline

    ridge_fill(c, heights, base, lit, forest)
    mist(c, h - 40, rgb(168, 212, 222))
    return c


def draw_jungle(h=110):
    c = Canvas(BG_W, h)
    rng = random.Random(42)
    back_col, back_hi = rgb(34, 92, 62), rgb(52, 120, 72)
    trunk_col, trunk_sh = rgb(92, 64, 44), rgb(64, 44, 34)
    front_col, front_hi, front_sh = rgb(52, 128, 66), rgb(96, 170, 78), rgb(30, 86, 52)

    # back canopy
    for i in range(10):
        cx = i * BG_W / 10 + rng.randint(-6, 6)
        r = rng.randint(16, 24)
        blob = wrap_mask(circle(cx, 30 + rng.randint(-6, 8), r))
        blob = {p for p in blob if 0 <= p[1] < h}
        c.fill(blob, back_col)
        c.fill(rim(blob, -1, -1, 2), back_hi)
    c.fill(rect(0, 40, BG_W, h - 40), back_col)
    # trunks
    for i in range(7):
        tx = int(i * BG_W / 7 + 14)
        trunk = rect(tx, 36, 4, h - 36)
        c.fill(trunk, trunk_col)
        c.fill(rect(tx + 3, 36, 1, h - 36), trunk_sh)
    # hanging vines
    for i in range(12):
        vx = int(i * BG_W / 12 + 5)
        for y in range(34, 34 + rng.randint(8, 22)):
            c.set(vx + (1 if (y // 5) % 2 else 0), y, back_hi)
    # front canopy row
    for i in range(8):
        cx = i * BG_W / 8 + rng.randint(-4, 4)
        r = rng.randint(14, 20)
        blob = wrap_mask(circle(cx, 72 + rng.randint(-5, 5), r))
        blob = {p for p in blob if 0 <= p[1] < h}
        c.fill(blob, front_col)
        c.fill(rim(blob, -1, -1, 2), front_hi)
        c.fill({p for p in rim(blob, 1, 1, 2) if p[1] > 70}, front_sh)
    c.fill(rect(0, 84, BG_W, h - 84), front_col)
    # leaf texture
    for y in range(h):
        for x in range(BG_W):
            col = c.get(x, y)
            if col in (front_col, back_col) and hash2(x, y, 44) % 11 == 0:
                c.set(x, y, front_hi if col == front_col else back_hi)
            elif col == front_col and y > 90 and hash2(x, y, 45) % 5 == 0:
                c.set(x, y, front_sh)
    return c


def draw_waterfall_frame(frame, w=18, h=100):
    c = Canvas(w, h)
    deep, base, light = rgb(86, 160, 206), rgb(128, 198, 232), rgb(206, 238, 250)
    for y in range(h - 8):
        for x in range(4, w - 4):
            col = base
            if x in (4, w - 5):
                col = deep
            phase = (y - frame * 3 + hash2(x, 0, 51) % 9) % 9
            if 4 < x < w - 5:
                if phase == 0:
                    col = WHITE
                elif phase == 1:
                    col = light
            c.set(x, y, col)
    for x in range(4, w - 4):
        c.set(x, 0, deep)
    # churning foam at the base
    foam = set()
    for i, ox in enumerate((-6, 0, 6)):
        r = 4 + ((frame + i) % 3)
        foam |= circle(w / 2 + ox, h - 6, r)
    foam = {p for p in foam if 0 <= p[0] < w and p[1] < h}
    c.fill(foam, light)
    c.fill(rim(foam, 0, -1, 2), WHITE)
    return c


def build_waterfall():
    return pack_row([(f"waterfall_{i}", draw_waterfall_frame(i)) for i in range(3)], pad=2)


# ---------------------------------------------------------------------------
# UI: 5x7 pixel font, digits, labels, medals, buttons, panel
# ---------------------------------------------------------------------------

FONT = {
    "0": ".###.|#...#|#..##|#.#.#|##..#|#...#|.###.",
    "1": "..#..|.##..|#.#..|..#..|..#..|..#..|#####",
    "2": ".###.|#...#|....#|..##.|.#...|#....|#####",
    "3": ".###.|#...#|....#|..##.|....#|#...#|.###.",
    "4": "...#.|..##.|.#.#.|#..#.|#####|...#.|...#.",
    "5": "#####|#....|####.|....#|....#|#...#|.###.",
    "6": "..##.|.#...|#....|####.|#...#|#...#|.###.",
    "7": "#####|....#|...#.|..#..|.#...|.#...|.#...",
    "8": ".###.|#...#|#...#|.###.|#...#|#...#|.###.",
    "9": ".###.|#...#|#...#|.####|....#|...#.|.##..",
    "A": ".###.|#...#|#...#|#####|#...#|#...#|#...#",
    "B": "####.|#...#|#...#|####.|#...#|#...#|####.",
    "C": ".###.|#...#|#....|#....|#....|#...#|.###.",
    "D": "###..|#..#.|#...#|#...#|#...#|#..#.|###..",
    "E": "#####|#....|#....|####.|#....|#....|#####",
    "F": "#####|#....|#....|####.|#....|#....|#....",
    "G": ".###.|#...#|#....|#.###|#...#|#...#|.####",
    "H": "#...#|#...#|#...#|#####|#...#|#...#|#...#",
    "I": "#####|..#..|..#..|..#..|..#..|..#..|#####",
    "K": "#...#|#..#.|#.#..|##...|#.#..|#..#.|#...#",
    "L": "#....|#....|#....|#....|#....|#....|#####",
    "M": "#...#|##.##|#.#.#|#.#.#|#...#|#...#|#...#",
    "N": "#...#|##..#|#.#.#|#..##|#...#|#...#|#...#",
    "O": ".###.|#...#|#...#|#...#|#...#|#...#|.###.",
    "P": "####.|#...#|#...#|####.|#....|#....|#....",
    "R": "####.|#...#|#...#|####.|#.#..|#..#.|#...#",
    "S": ".####|#....|#....|.###.|....#|....#|####.",
    "T": "#####|..#..|..#..|..#..|..#..|..#..|..#..",
    "U": "#...#|#...#|#...#|#...#|#...#|#...#|.###.",
    "V": "#...#|#...#|#...#|#...#|#...#|.#.#.|..#..",
    "W": "#...#|#...#|#...#|#.#.#|#.#.#|##.##|#...#",
    "Y": "#...#|#...#|.#.#.|..#..|..#..|..#..|..#..",
    "!": "..#..|..#..|..#..|..#..|..#..|.....|..#..",
}


def text(s, scale, top, bottom, ink=INK, shadow=True):
    gw, gh = 5 * scale, 7 * scale
    advance = gw + scale
    width = sum(3 * scale if ch == " " else advance for ch in s) - scale
    c = Canvas(width + 2, gh + 2 + (1 if shadow else 0))
    x = 1
    for ch in s:
        if ch == " ":
            x += 3 * scale
            continue
        rows = FONT[ch].split("|")
        for gy, row in enumerate(rows):
            for gx, bit in enumerate(row):
                if bit != "#":
                    continue
                for sy in range(scale):
                    for sx in range(scale):
                        py = gy * scale + sy
                        col = top if py < gh // 2 else bottom
                        c.set(x + gx * scale + sx, 1 + py, col)
        x += advance
    outline(c, ink, diagonal=True)
    if shadow:
        drop_shadow(c, ink)
    return c


HAND = [
    ".....##......",
    "....#hs#.....",
    "....#hs#.....",
    "....#hs#.....",
    "....#hs####..",
    "....#hs#ss###",
    ".##.#hs#ss#s#",
    "#hs##hssssss#",
    "#hss#sssssss#",
    ".#hsssssssss#",
    "..#ssssssssd#",
    "..#sssssssdd#",
    "...#sssssdd#.",
    "...#ssssddd#.",
    "....#######..",
]


def draw_hand():
    cols = {"#": INK, "s": rgb(250, 206, 170), "h": rgb(255, 236, 214), "d": rgb(214, 158, 128)}
    c = Canvas(len(HAND[0]), len(HAND))
    for y, row in enumerate(HAND):
        for x, ch in enumerate(row):
            if ch in cols:
                c.set(x, y, cols[ch])
    return c


def star(cx, cy, r_out, r_in):
    pts = []
    for i in range(10):
        r = r_out if i % 2 == 0 else r_in
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return polygon(pts)


def draw_medal(hi, base, sh, ribbon):
    c = Canvas(24, 32)
    left = polygon([(5, 0), (10, 0), (13, 12), (9, 12)])
    right = polygon([(14, 0), (19, 0), (15, 12), (11, 12)])
    c.fill(right, lerp_color(ribbon, INK, 0.3))
    c.fill(left, ribbon)
    disc = circle(12, 21, 9.5)
    inner = circle(12, 21, 7.5)
    c.fill(disc, sh)
    c.fill(rim(disc, -1, -1, 1), base)
    c.fill(inner, base)
    c.fill(rim(inner, -1, -1, 1), hi)
    c.fill(rim(inner, 1, 1, 1), sh)
    s = star(12, 21.5, 5, 2.2)
    c.fill(s, hi)
    c.fill(rim(s, 1, 1), sh)
    c.set(8, 16, WHITE)
    outline(c, INK)
    return c


def draw_button(label, base, hi, sh, w=48, h=20):
    c = Canvas(w, h + 1)
    body = rect(1, 0, w - 2, h) | rect(0, 1, w, h - 2)
    c.fill(body, base)
    c.fill({p for p in body if p[1] < h // 2 - 1}, hi)
    c.fill(rim(body, 0, 1, 2), sh)
    outline(c, INK)
    for x in range(1, w - 1):
        c.set(x, h, INK)  # bottom lip
    t = text(label, 1, WHITE, rgb(230, 230, 236), shadow=False)
    c.blit(t, (w - t.w) // 2, (h - t.h) // 2 - 1)
    return c


def draw_panel(size=24):
    """Mossy stone tablet; use as a 9-slice with an 8px inset."""
    c = Canvas(size, size)
    body = rect(1, 0, size - 2, size) | rect(0, 1, size, size - 2)
    c.fill(body, STONE)
    c.fill(rim(body, -1, -1, 2), STONE_HI)
    c.fill(rim(body, 1, 1, 2), STONE_SH)
    inner = rect(4, 4, size - 8, size - 8)
    c.fill(inner, rgb(146, 152, 138))
    c.fill(rim(inner, -1, -1, 1), STONE_SH)
    c.fill(rim(inner, 1, 1, 1), STONE_HI)
    for x, y in [(1, 1), (2, 1), (1, 2), (size - 3, size - 2), (size - 2, size - 2), (size - 2, size - 3)]:
        c.set(x, y, MOSS)
    c.set(2, 2, MOSS_HI)
    outline_mask = {(x, y) for x in range(size) for y in range(size)} - body
    c.fill(outline_mask, None)
    # crisp border
    for x in range(size):
        for y in range(size):
            if (x, y) in body and ((x in (0, size - 1)) or (y in (0, size - 1))):
                c.set(x, y, STONE_INK)
    return c


def build_ui():
    yellow_hi, yellow = rgb(255, 236, 110), rgb(250, 192, 40)
    items = []
    for d in "0123456789":
        items.append((f"digit_big_{d}", text(d, 2, WHITE, rgb(226, 228, 236))))
    for d in "0123456789":
        items.append((f"digit_small_{d}", text(d, 1, WHITE, rgb(226, 228, 236))))
    items += [
        ("title", text("FLAPPY TUNKI", 2, ORANGE_HI, ORANGE)),
        ("label_get_ready", text("GET READY", 2, yellow_hi, yellow)),
        ("label_game_over", text("GAME OVER", 2, ORANGE_HI, rgb(232, 72, 40))),
        ("label_tap", text("TAP!", 1, yellow_hi, yellow)),
        ("label_score", text("SCORE", 1, yellow_hi, yellow)),
        ("label_best", text("BEST", 1, yellow_hi, yellow)),
        ("label_new", text("NEW", 1, WHITE, WHITE, ink=rgb(200, 40, 40))),
        ("hand", draw_hand()),
        ("medal_bronze", draw_medal(rgb(240, 176, 116), rgb(206, 128, 66), rgb(140, 78, 40), rgb(60, 110, 200))),
        ("medal_silver", draw_medal(rgb(250, 252, 255), rgb(206, 212, 224), rgb(140, 146, 164), rgb(60, 110, 200))),
        ("medal_gold", draw_medal(rgb(255, 244, 150), rgb(250, 200, 50), rgb(196, 132, 24), rgb(210, 50, 50))),
        ("medal_sun", draw_medal(rgb(255, 214, 130), rgb(250, 140, 30), rgb(190, 70, 20), rgb(210, 50, 50))),
        ("button_play", draw_button("PLAY", rgb(86, 170, 70), rgb(130, 210, 90), rgb(48, 112, 52))),
        ("button_retry", draw_button("RETRY", ORANGE, ORANGE_HI, ORANGE_SH)),
        ("panel", draw_panel()),
    ]
    return pack_shelves(items, max_w=256, pad=2)


# ---------------------------------------------------------------------------
# Packing
# ---------------------------------------------------------------------------


def pack_row(items, pad=2):
    w = sum(c.w for _, c in items) + pad * (len(items) - 1)
    h = max(c.h for _, c in items)
    sheet = Canvas(w, h)
    frames = {}
    x = 0
    for name, c in items:
        sheet.blit(c, x, 0)
        frames[name] = {"x": x, "y": 0, "w": c.w, "h": c.h}
        x += c.w + pad
    return sheet, frames


def pack_shelves(items, max_w, pad=2):
    placed, x, y, shelf_h, width = [], 0, 0, 0, 0
    for name, c in items:
        if x and x + c.w > max_w:
            x, y, shelf_h = 0, y + shelf_h + pad, 0
        placed.append((name, c, x, y))
        width = max(width, x + c.w)
        shelf_h = max(shelf_h, c.h)
        x += c.w + pad
    sheet = Canvas(width, y + shelf_h)
    frames = {}
    for name, c, px, py in placed:
        sheet.blit(c, px, py)
        frames[name] = {"x": px, "y": py, "w": c.w, "h": c.h}
    return sheet, frames


def single(name, c):
    return c, {name: {"x": 0, "y": 0, "w": c.w, "h": c.h}}


# ---------------------------------------------------------------------------
# Preview: a mock gameplay frame plus an enlarged contact sheet
# ---------------------------------------------------------------------------


def crop(sheet, f):
    c = Canvas(f["w"], f["h"])
    for y in range(f["h"]):
        for x in range(f["w"]):
            c.px[y][x] = sheet.px[f["y"] + y][f["x"] + x]
    return c


def write_previews(sheets, out_dir):
    get = lambda sheet, name: crop(sheets[sheet][0], sheets[sheet][1][name])
    W, H = 195, 422  # 390x844 points at 2 points per pixel
    s = Canvas(W, H)
    s.blit(sheets["sky.png"][0].scaled(1), 0, 0)
    for x in range(0, W, 64):
        s.blit(sheets["sky.png"][0], x, 0)
    s.blit(sheets["clouds.png"][0], -30, 40)
    s.blit(sheets["mountains_far.png"][0], -40, 300 - 150)
    s.blit(get("waterfall.png", "waterfall_0"), 120, 300 - 120)
    s.blit(sheets["mountains_near.png"][0], -10, 320 - 130)
    s.blit(get("waterfall.png", "waterfall_1"), 30, 320 - 95)
    s.blit(sheets["jungle.png"][0], -60, 380 - 110)

    out = s.scaled(2)  # background in points; sprites below are 1 point per pixel

    body = get("pillars.png", "pillar_body")
    cap_up = get("pillars.png", "pillar_cap_up")
    cap_down = get("pillars.png", "pillar_cap_down")
    info = sheets["pillars.png"][2]
    ground = sheets["ground.png"][0]
    ground_top, gap = 2 * H - ground.h + sheets["ground.png"][2]["solidTop"], 165
    for cx, gap_y in [(100, 330), (320, 460)]:
        # top pillar: down cap's last stone row ends the pillar above the gap
        y = gap_y - gap // 2 - info["capDownSolidBottom"] - 1
        out.blit(cap_down, cx - cap_down.w // 2, y)
        while y > 0:
            y -= body.h
            out.blit(body, cx - body.w // 2, y)
        # bottom pillar: up cap's first stone row starts the pillar below the gap
        y = gap_y + gap // 2 - info["capUpSolidTop"]
        out.blit(cap_up, cx - cap_up.w // 2, y)
        y += cap_up.h
        while y < ground_top:
            out.blit(body, cx - body.w // 2, y)
            y += body.h

    for x in range(0, 2 * W, ground.w):
        out.blit(ground, x, 2 * H - ground.h)

    fg = Canvas(W, H)
    fg.blit(get("ui.png", "label_score"), (W - get("ui.png", "label_score").w) // 2, 34)
    d0, d5 = get("ui.png", "digit_big_0"), get("ui.png", "digit_big_5")
    fg.blit(d0, W // 2 - d0.w, 46)
    fg.blit(d5, W // 2 + 1, 46)
    tap = get("ui.png", "label_tap")
    fg.blit(tap, 100 - tap.w // 2, 110)
    fg.blit(get("ui.png", "hand"), 94, 122)
    out.blit(fg.scaled(2), 0, 0)
    out.blit(get("tunki.png", "tunki_flap_0"), 170, 360)
    out.save(os.path.join(out_dir, "preview_gameplay.png"))

    # contact sheet of the packed sprite sheets on a checkerboard
    order = ["tunki.png", "pillars.png", "waterfall.png", "ground.png", "ui.png"]
    pad = 6
    cw = max(sheets[n][0].w for n in order) + pad * 2
    ch = sum(sheets[n][0].h + pad for n in order) + pad
    cs = Canvas(cw, ch)
    for y in range(ch):
        for x in range(cw):
            cs.set(x, y, rgb(204, 204, 214) if ((x // 4) + (y // 4)) % 2 else rgb(236, 236, 242))
    y = pad
    for n in order:
        cs.blit(sheets[n][0], pad, y)
        y += sheets[n][0].h + pad
    cs.scaled(3).save(os.path.join(out_dir, "preview_sheets.png"))


# ---------------------------------------------------------------------------


# Sheets drawn at a finer pixel scale than the default 2 points per pixel.
POINTS_PER_PIXEL = {"tunki.png": 1, "pillars.png": 1, "ground.png": 1}


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.path.join(root, "Art", "Sprites"))
    ap.add_argument("--preview", help="also write enlarged preview images to this directory")
    args = ap.parse_args()

    sheets = {
        "tunki.png": build_tunki(root),
        "pillars.png": build_pillars(root),
        "ground.png": build_ground(root),
        "sky.png": single("sky", draw_sky()),
        "clouds.png": single("clouds", draw_clouds()),
        "mountains_far.png": single("mountains_far", draw_mountains_far()),
        "mountains_near.png": single("mountains_near", draw_mountains_near()),
        "jungle.png": single("jungle", draw_jungle()),
        "waterfall.png": build_waterfall(),
        "ui.png": build_ui(),
    }

    manifest = {
        "pointsPerPixel": 2,  # default; a sheet's own value overrides it
        "filtering": "nearest",
        "origin": "top-left; SpriteKit texture rects are bottom-left, flip y",
        "animations": {
            "tunki_flap": {"frames": ["tunki_flap_0", "tunki_flap_1", "tunki_flap_2", "tunki_flap_1"],
                           "timePerFrame": 0.08},
            "waterfall": {"frames": ["waterfall_0", "waterfall_1", "waterfall_2"], "timePerFrame": 0.12},
        },
        "nineSlice": {"panel": {"inset": 8}},
        "tiling": {
            "horizontal": ["ground", "clouds", "mountains_far", "mountains_near", "jungle", "sky"],
            "vertical": ["pillar_body"],
        },
        "sheets": {},
    }
    manifest["pillar"] = sheets["pillars.png"][2]
    manifest["ground"] = sheets["ground.png"][2]
    for name, (canvas, frames, *_) in sheets.items():
        canvas.save(os.path.join(args.out, name))
        entry = {"size": [canvas.w, canvas.h], "frames": frames}
        if name in POINTS_PER_PIXEL:
            entry["pointsPerPixel"] = POINTS_PER_PIXEL[name]
        manifest["sheets"][name] = entry
    with open(os.path.join(args.out, "sprites.json"), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")

    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        write_previews(sheets, args.preview)


if __name__ == "__main__":
    main()
