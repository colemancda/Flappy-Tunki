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

    def save(self, path, opaque=False):
        """Write a PNG; `opaque` drops the alpha channel (RGB only)."""
        raw = bytearray()
        for row in self.px:
            raw.append(0)
            for c in row:
                c = c if c is not None else (0, 0, 0, 0)
                raw.extend(c[:3] if opaque else c)

        def chunk(tag, data):
            body = tag + data
            return (struct.pack(">I", len(data)) + body
                    + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        png = b"\x89PNG\r\n\x1a\n"
        png += chunk(b"IHDR", struct.pack(">IIBBBBB", self.w, self.h, 8, 2 if opaque else 6, 0, 0, 0))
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


def rim(mask, dx, dy, depth=1):
    """Pixels of mask within `depth` steps of its edge in direction (dx, dy)."""
    return {(x, y) for x, y in mask
            if any((x + dx * k, y + dy * k) not in mask for k in range(1, depth + 1))}


def hash2(x, y, seed=0):
    n = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 1274126177 & 0xFFFFFFFF
    return (n ^ (n >> 16)) & 0xFFFF


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

WHITE = rgb(255, 255, 255)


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


def pixel_mismatch(p, q):
    if (p is None) != (q is None):
        return 1
    return 0 if p is None else int(sum(abs(p[i] - q[i]) for i in range(3)) > 60)


def horizontal_tile(strip, min_width=60, overlap=24, periodic_tolerance=0.05):
    """Cut one seamless horizontal repeat out of a painted strip.

    Strips painted as a repeating pattern are cut at their period. Otherwise
    the tile's last `overlap` columns are re-made with a minimum-error
    boundary cut: each row switches from the tile's own continuation to the
    columns that lead into its first column, at the point where the two
    agree best, so the end of the tile flows into its start.
    """
    def mean_mismatch(period):
        xs = range(0, strip.w - period)
        return sum(column_mismatch(strip, x, x + period) for x in xs) / len(xs)

    period = min(range(min_width, strip.w - 10), key=mean_mismatch)
    if mean_mismatch(period) <= periodic_tolerance * strip.h:
        x0 = min(range(0, strip.w - period), key=lambda x: column_mismatch(strip, x, x + period))
        return crop(strip, {"x": x0, "y": 0, "w": period, "h": strip.h})

    def overlap_error(width):
        return sum(column_mismatch(strip, width + k, k) for k in range(overlap))

    width = min(range(min_width, strip.w - 2 * overlap), key=overlap_error)
    # tile column i is strip column i + overlap; strip columns [0, overlap)
    # are what naturally leads into the tile's first column
    tile = crop(strip, {"x": overlap, "y": 0, "w": width, "h": strip.h})
    err = [[pixel_mismatch(strip.get(width + k, y), strip.get(k, y)) for k in range(overlap)]
           for y in range(strip.h)]
    # dynamic programming over a vertical cut that moves at most 1px per row
    cost = [err[0][:]]
    back = []
    for y in range(1, strip.h):
        row, brow = [], []
        for k in range(overlap):
            j = min((j for j in (k - 1, k, k + 1) if 0 <= j < overlap), key=lambda j: cost[-1][j])
            row.append(err[y][k] + cost[-1][j])
            brow.append(j)
        cost.append(row)
        back.append(brow)
    k = min(range(overlap), key=lambda j: cost[-1][j])
    cuts = [k]
    for brow in reversed(back):
        k = brow[k]
        cuts.append(k)
    cuts.reverse()
    for y, cut in enumerate(cuts):
        for k in range(cut, overlap):
            tile.set(width - overlap + k, y, strip.get(k, y))
    return tile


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
# Backgrounds (all tile horizontally). Shown at 2 points per pixel.
# ---------------------------------------------------------------------------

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


LAYER_SOURCES = {
    # name: painted source strip on a magenta key background
    "clouds": os.path.join("Art", "Source", "clouds_sheet.png"),
    "mountains_far": os.path.join("Art", "Source", "mountains_far_sheet.png"),
    "mountains_near": os.path.join("Art", "Source", "mountains_near_sheet.png"),
    "jungle": os.path.join("Art", "Source", "jungle_sheet.png"),
}


def build_layer(root, name):
    """One seamless parallax tile cut from a painted source strip."""
    from pixelate_sheet import pixelate_frames  # imports this module, so load lazily
    (_, strip), = pixelate_frames(os.path.join(root, LAYER_SOURCES[name]), 1, [name],
                                  sky="magenta", outline=False)
    return single(name, horizontal_tile(crop_opaque(strip)))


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
# UI, built from the painted source sheets in Art/Source. Shown at 1 point
# per pixel. Each sheet lists how many items each of its rows holds.
# ---------------------------------------------------------------------------

UI_SOURCES = [
    ("ui_text_sheet.png", [10, 2, 4],
     [f"digit_{d}" for d in "0123456789"]
     + ["label_get_ready", "label_game_over", "label_score", "label_best", "label_new", "label_tap"]),
    ("ui_icons_sheet.png", [4, 4],
     ["medal_bronze", "medal_silver", "medal_gold", "medal_sun",
      "hand", "button_play", "button_retry", "panel"]),
    ("ui_title_sheet.png", [1], ["title"]),
]
PANEL_INSET = 16  # the panel's carved border; stretch only inside it
BOARD_SIZE = (280, 164)  # the game-over board, the panel lengthened


def build_ui(root):
    from pixelate_sheet import pixelate_frames  # imports this module, so load lazily
    items = []
    for source, counts, names in UI_SOURCES:
        items += pixelate_frames(os.path.join(root, "Art", "Source", source), counts, names,
                                 sky="magenta_shadows")
    panel = dict(items)["panel"]
    items.append(("board", stretch_tiled(panel, *BOARD_SIZE)))
    return pack_shelves(items, max_w=BOARD_SIZE[0], pad=2)


def _column(c, x):
    return [c.px[y][x] or (0, 0, 0, 0) for y in range(c.h)]


def _greenness(col):
    return sum(1 for r, g, b, a in col if a and g > r + 25 and g > b + 25)


def _repeat_block(c, length):
    """Columns 0..a+P, then the block a..a+P again and again, then the rest:
    a carved border pattern of period P keeps its rhythm when lengthened.
    P and a are picked so the block joins itself seamlessly and holds as
    few vine (green) pixels as possible. Returns a list of columns."""
    cols = [_column(c, x) for x in range(c.w)]
    margin = PANEL_INSET
    best = None
    for period in range(4, 16):
        for a in range(margin, c.w - margin - period):
            seam = sum(abs(p - q) for u, v in zip(cols[a], cols[a + period]) for p, q in zip(u, v))
            green = sum(_greenness(cols[x]) for x in range(a, a + period))
            cost = seam + 400 * green
            if best is None or cost < best[0]:
                best = (cost, period, a)
    _, period, a = best
    repeats = max(0, round((length - c.w) / period))
    block = cols[a:a + period]
    return cols[:a + period] + block * repeats + cols[a + period:]


def _transpose(c):
    t = Canvas(c.h, c.w)
    for y in range(c.h):
        for x in range(c.w):
            t.px[x][y] = c.px[y][x]
    return t


def _from_columns(cols):
    c = Canvas(len(cols), len(cols[0]))
    for x, col in enumerate(cols):
        for y, p in enumerate(col):
            c.px[y][x] = p if p[3] else None
    return c


def stretch_tiled(c, width, height):
    """Lengthen a framed panel to about width x height by repeating one
    period of its border pattern, first across, then down (pixel-exact,
    unlike a stretched nine-slice)."""
    wide = _from_columns(_repeat_block(c, width))
    return _transpose(_from_columns(_repeat_block(_transpose(wide), height)))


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


# ---------------------------------------------------------------------------
# App icon: the bird over sky, clouds and grass, from the finished sheets
# ---------------------------------------------------------------------------

ICON_GRID = 64  # icon pixels across; each becomes a 16x16 block at 1024
ICON_SIZE = 1024


def build_icon(sheets):
    get = lambda sheet, name: crop(sheets[sheet][0], sheets[sheet][1][name])
    n = ICON_GRID
    icon = Canvas(n, n)
    sky = sheets["sky.png"][0]
    for y in range(n):  # the sky's whole gradient, squeezed into the icon
        for x in range(n):
            icon.px[y][x] = sky.px[y * sky.h // n][x % sky.w]
    clouds = get("clouds.png", "clouds")
    icon.blit(clouds, -38, 40 - clouds.h // 2)
    ground = get("ground.png", "ground")
    icon.blit(ground, -30, n - 2 - sheets["ground.png"][2]["solidTop"])
    bird = get("tunki.png", "tunki_flap_0")  # wings raised: the bird's best silhouette
    icon.blit(bird, 5, 3)
    for y in range(n):  # an app icon is fully opaque
        for x in range(n):
            r, g, b, a = icon.px[y][x]
            icon.px[y][x] = (r, g, b, 255)
    return icon.scaled(ICON_SIZE // n)


# ---------------------------------------------------------------------------
# Game Center achievements: their text, and a 512x512 image each made from
# the sprites on the sky (Game Center shows them in a circle)
# ---------------------------------------------------------------------------

ACHIEVEMENT_PREFIX = "com.colemancda.FlappyTunki."
ACHIEVEMENTS = [
    # id, title, before earned, after earned, points, (sheet, frame), grid
    # (grid: image pixels across, sized so the sprite fits Game Center's circle)
    ("first_flight", "First Flight", "Fly through your first pair of pillars.",
     "You flew through your first pair of pillars.", 10, ("tunki.png", "tunki_flap_0"), 85),
    ("bronze_medal", "Bronze Medal", "Score 10 in one flight.",
     "You scored 10 in one flight.", 10, ("ui.png", "medal_bronze"), 85),
    ("silver_medal", "Silver Medal", "Score 20 in one flight.",
     "You scored 20 in one flight.", 20, ("ui.png", "medal_silver"), 85),
    ("gold_medal", "Gold Medal", "Score 30 in one flight.",
     "You scored 30 in one flight.", 30, ("ui.png", "medal_gold"), 85),
    ("sun_medal", "Medal of the Sun", "Score 40 in one flight.",
     "You scored 40 in one flight and earned the medal of the sun.", 50, ("ui.png", "medal_sun"), 85),
    ("pillars_500", "Stone Counter", "Fly past 500 pillars in all.",
     "You flew past 500 pillars.", 30, ("pillars.png", "pillar_cap_up"), 128),
    ("rounds_50", "Never Give Up", "Play 50 rounds.",
     "You played 50 rounds.", 20, ("ui.png", "button_retry"), 85),
]
ACHIEVEMENT_IMAGE_SIZE = 512


def achievement_image(sheets, sheet, frame, grid):
    sprite = crop(sheets[sheet][0], sheets[sheet][1][frame])
    sky = sheets["sky.png"][0]
    image = Canvas(grid, grid)
    for y in range(grid):
        for x in range(grid):
            image.px[y][x] = sky.px[y * sky.h // grid][x % sky.w]
    if frame == "pillar_cap_up":  # the capital on its shaft, down to the edge
        body = crop(sheets[sheet][0], sheets[sheet][1]["pillar_body"])
        y = sprite.h
        while y < grid:
            image.blit(body, (grid - body.w) // 2, y)
            y += body.h
        image.blit(sprite, (grid - sprite.w + 1) // 2, 0)
    else:
        image.blit(sprite, (grid - sprite.w) // 2, (grid - sprite.h) // 2)
    for y in range(grid):
        for x in range(grid):
            r, g, b, a = image.px[y][x]
            image.px[y][x] = (r, g, b, 255)
    # whole pixels only: scale up, then pad any leftover with the edge pixels
    scaled = image.scaled(ACHIEVEMENT_IMAGE_SIZE // grid)
    n, off = ACHIEVEMENT_IMAGE_SIZE, (ACHIEVEMENT_IMAGE_SIZE - scaled.w) // 2
    out = Canvas(n, n)
    for y in range(n):
        for x in range(n):
            out.px[y][x] = scaled.px[min(max(y - off, 0), scaled.h - 1)][min(max(x - off, 0), scaled.w - 1)]
    return out


def write_achievements(sheets, out_dir):
    entries = []
    for ident, title, before, after, points, (sheet, frame), grid in ACHIEVEMENTS:
        achievement_image(sheets, sheet, frame, grid).save(
            os.path.join(out_dir, ident + ".png"), opaque=True)
        entries.append({"id": ACHIEVEMENT_PREFIX + ident, "referenceName": title, "title": title,
                        "preEarnedDescription": before, "earnedDescription": after,
                        "points": points, "hidden": False, "repeatable": False,
                        "image": ident + ".png"})
    with open(os.path.join(out_dir, "achievements.json"), "w") as f:
        json.dump(entries, f, indent=2)
        f.write("\n")


# ---------------------------------------------------------------------------
# Game Center leaderboard: a 1024x1024 image of the bird flying into a gap
# between the pillars, over the game's own background layers
# ---------------------------------------------------------------------------

LEADERBOARD = {
    "id": ACHIEVEMENT_PREFIX + "best_score",
    "referenceName": "Best Score",
    "title": "Best Score",
    "description": "Most pillars flown through in one flight.",
    "suffixSingular": " pillar",
    "suffixPlural": " pillars",
    "format": "integer",
    "submission": "best score",
    "sortOrder": "high to low",
    "image": "best_score.png",
}
LEADERBOARD_GRID = 256  # image pixels across, one per game point; each becomes 4x4
LEADERBOARD_IMAGE_SIZE = 1024


def leaderboard_image(sheets):
    get = lambda sheet, name: crop(sheets[sheet][0], sheets[sheet][1][name])
    n = LEADERBOARD_GRID
    image = Canvas(n, n)
    sky = sheets["sky.png"][0]
    for y in range(n):  # the sky's whole gradient, squeezed into the image
        for x in range(n):
            image.px[y][x] = sky.px[y * sky.h // n][x % sky.w]
    ground = get("ground.png", "ground")
    ground_top = n - 30  # the ground's top edge; its solid surface is a little lower
    surface = ground_top + sheets["ground.png"][2]["solidTop"]

    def strip(layer, bottom):  # a background layer, tiled across, bottom at `bottom`
        x = -layer.w // 3
        while x < n:
            image.blit(layer, x, bottom - layer.h)
            x += layer.w

    # background layers at half their size in the game, so they read as far off
    strip(get("clouds.png", "clouds"), 96)
    strip(get("mountains_far.png", "mountains_far"), surface)
    strip(get("jungle.png", "jungle"), surface + 4)

    # the pillar pair: the upper capital at the top edge, the gap narrowed so
    # the lower capital stands clear of the ground
    info = sheets["pillars.png"][2]
    cap_up, cap_down = get("pillars.png", "pillar_cap_up"), get("pillars.png", "pillar_cap_down")
    body = get("pillars.png", "pillar_body")
    center = 176
    down_y = 0
    gap_top = down_y + cap_down.h - info["capDownSolidBottom"]
    gap_bottom = gap_top + 80
    up_y = gap_bottom - info["capUpSolidTop"]
    y = up_y + cap_up.h
    while y < n:
        image.blit(body, center - body.w // 2, y)
        y += body.h
    image.blit(cap_up, center - cap_up.w // 2, up_y)
    y = down_y - body.h
    while y > -body.h:
        image.blit(body, center - body.w // 2, y)
        y -= body.h
    image.blit(cap_down, center - cap_down.w // 2, down_y)

    x = -30
    while x < n:  # the ground in front of the pillars' feet
        image.blit(ground, x, ground_top)
        x += ground.w

    bird = get("tunki.png", "tunki_flap_0")  # wings raised, heading into the gap
    image.blit(bird, center - cap_up.w // 2 - bird.w // 2 - 6, (gap_top + gap_bottom) // 2 - bird.h // 2)

    for y in range(n):  # Game Center images are fully opaque
        for x in range(n):
            r, g, b, a = image.px[y][x]
            image.px[y][x] = (r, g, b, 255)
    return image.scaled(LEADERBOARD_IMAGE_SIZE // n)


def write_leaderboard(sheets, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    leaderboard_image(sheets).save(os.path.join(out_dir, LEADERBOARD["image"]), opaque=True)
    with open(os.path.join(out_dir, "leaderboards.json"), "w") as f:
        json.dump([LEADERBOARD], f, indent=2)
        f.write("\n")


def write_previews(sheets, out_dir):
    get = lambda sheet, name: crop(sheets[sheet][0], sheets[sheet][1][name])
    W, H = 195, 422  # 390x844 points at 2 points per pixel
    s = Canvas(W, H)
    s.blit(sheets["sky.png"][0].scaled(1), 0, 0)
    for x in range(0, W, 64):
        s.blit(sheets["sky.png"][0], x, 0)
    # parallax layers (2 points per pixel), each resting on a baseline
    for name, bottom, shift in [("clouds.png", 150, 30), ("mountains_far.png", 295, 50),
                                ("mountains_near.png", 330, 10), ("jungle.png", 390, 70)]:
        layer = sheets[name][0]
        for x in range(-shift, W, layer.w):
            s.blit(layer, x, bottom - layer.h)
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

    base = crop(out, {"x": 0, "y": 0, "w": out.w, "h": out.h})  # before the HUD
    ui = lambda name: get("ui.png", name)
    score = ui("label_score")
    out.blit(score, (2 * W - score.w) // 2, 70)
    d0, d5 = ui("digit_0"), ui("digit_5")
    out.blit(d0, W - d0.w - 1, 100)
    out.blit(d5, W + 1, 100)
    tap = ui("label_tap")
    out.blit(tap, 200 - tap.w // 2, 226)
    out.blit(ui("hand"), 182, 254)
    out.blit(get("tunki.png", "tunki_flap_0"), 170, 360)
    out.save(os.path.join(out_dir, "preview_gameplay.png"))

    # game-over screen: title, stretched panel with medal and score, buttons
    over = base
    title = ui("title")
    over.blit(title, (over.w - title.w) // 2, 50)
    label = ui("label_game_over")
    over.blit(label, (over.w - label.w) // 2, 188)
    panel = ui("board")
    px0, py0 = (over.w - panel.w) // 2, 232
    over.blit(panel, px0, py0)
    medal = ui("medal_sun")
    over.blit(medal, px0 + 34, py0 + (panel.h - medal.h) // 2)
    for i, (name, digits) in enumerate([("label_score", "42"), ("label_best", "57")]):
        top = py0 + 18 + i * 68
        over.blit(ui(name), px0 + 116, top)
        x = px0 + 116
        for d in digits:
            g = ui("digit_" + d)
            over.blit(g, x, top + 26)
            x += g.w + 1
    over.blit(ui("label_new"), px0 + 116 + ui("label_best").w + 10, py0 + 18 + 68)
    over.blit(get("tunki.png", "tunki_hit"), 250, 2 * H - ground.h - 30)
    play, retry = ui("button_play"), ui("button_retry")
    over.blit(play, over.w // 2 - play.w - 20, py0 + panel.h + 28)
    over.blit(retry, over.w // 2 + 20, py0 + panel.h + 28)
    over.save(os.path.join(out_dir, "preview_game_over.png"))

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
POINTS_PER_PIXEL = {"tunki.png": 1, "pillars.png": 1, "ground.png": 1, "ui.png": 1}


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
        "clouds.png": build_layer(root, "clouds"),
        "mountains_far.png": build_layer(root, "mountains_far"),
        "mountains_near.png": build_layer(root, "mountains_near"),
        "jungle.png": build_layer(root, "jungle"),
        "waterfall.png": build_waterfall(),
        "ui.png": build_ui(root),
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
        "nineSlice": {"panel": {"inset": PANEL_INSET}},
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

    icon_set = os.path.join(root, "FlappyTunki", "Assets.xcassets", "AppIcon.appiconset")
    build_icon(sheets).save(os.path.join(icon_set, "AppIcon.png"), opaque=True)
    write_achievements(sheets, os.path.join(root, "Art", "Achievements"))
    write_leaderboard(sheets, os.path.join(root, "Art", "Leaderboards"))

    if args.preview:
        os.makedirs(args.preview, exist_ok=True)
        write_previews(sheets, args.preview)


if __name__ == "__main__":
    main()
