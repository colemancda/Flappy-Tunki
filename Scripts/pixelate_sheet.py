#!/usr/bin/env python3
"""Turn a painted sprite-sheet image into crisp, transparent pixel-art frames.

The source is a large RGBA PNG holding one row of sprites drawn with
oversized "pixels". Each sprite is found by its alpha footprint, the source
pixel grid size is estimated, every grid cell is reduced to one colour,
colours are snapped to a small palette, and the frames are packed into a
fixed-size cell sheet with a 1px dark outline.

Usage:
    python3 Scripts/pixelate_sheet.py SOURCE.png OUT.png --frames 5 --cell 32 \
        [--names a,b,c] [--json frames.json]

Only the Python standard library is used.
"""

import argparse
import json
import math
import os
import struct
import sys
import zlib
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from generate_sprites import Canvas, pack_row  # noqa: E402

# ---------------------------------------------------------------------------
# PNG decoding (8-bit RGB / RGBA, non-interlaced)
# ---------------------------------------------------------------------------


def read_png(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    pos, idat, w = 8, b"", None
    while pos < len(data):
        n, tag = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        if tag == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or interlace:
                raise ValueError("only 8-bit non-interlaced RGB/RGBA PNGs are supported")
            bpp = 4 if ctype == 6 else 3
        elif tag == b"IDAT":
            idat += body
        pos += 12 + n
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        ft = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if ft == 1:
                line[x] = (line[x] + a) & 255
            elif ft == 2:
                line[x] = (line[x] + b) & 255
            elif ft == 3:
                line[x] = (line[x] + (a + b) // 2) & 255
            elif ft == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[x] = (line[x] + pr) & 255
        rows.append(line)
        prev = line
    px = []
    for line in rows:
        if bpp == 4:
            px.append([tuple(line[x:x + 4]) for x in range(0, stride, 4)])
        else:
            px.append([tuple(line[x:x + 3]) + (255,) for x in range(0, stride, 3)])
    return w, h, px


# ---------------------------------------------------------------------------


def knock_out_sky(px, w, h, min_level=215, max_spread=30):
    """Make the plain light background transparent, flood-filling from the
    top edge so light pixels inside the artwork are kept."""
    def is_sky(p):
        return p[3] and min(p[:3]) >= min_level and max(p[:3]) - min(p[:3]) <= max_spread

    stack = [(x, 0) for x in range(w) if is_sky(px[0][x])]
    seen = set(stack)
    while stack:
        x, y = stack.pop()
        px[y][x] = (px[y][x][0], px[y][x][1], px[y][x][2], 0)
        for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= q[0] < w and 0 <= q[1] < h and q not in seen and is_sky(px[q[1]][q[0]]):
                seen.add(q)
                stack.append(q)


def knock_out_magenta(px, w, h, shadows=False):
    """Make a magenta (#FF00FF) chroma-key background transparent, including
    pockets enclosed by the artwork and blended magenta at its edges."""
    for y in range(h):
        row = px[y]
        for x in range(w):
            r, g, b, a = row[x]
            # bright magenta, and with `shadows` darker magenta too
            # (drop shadows painted onto the key)
            if (r > 150 and b > 150 and g < min(r, b) - 80) or (shadows and
                    r > 70 and b > 70 and abs(r - b) < 60 and g < 0.45 * min(r, b)):
                row[x] = (r, g, b, 0)


def _merge_runs(occupied, count):
    """Runs of True in `occupied`, merged across the smallest gaps until
    exactly `count` remain."""
    runs, i, n = [], 0, len(occupied)
    while i < n:
        if occupied[i]:
            start = i
            while i < n and occupied[i]:
                i += 1
            runs.append([start, i])
        i += 1
    if len(runs) < count:
        raise ValueError(f"found {len(runs)} separate items, expected {count}")
    while len(runs) > count:
        gaps = [runs[k + 1][0] - runs[k][1] for k in range(len(runs) - 1)]
        k = gaps.index(min(gaps))
        runs[k:k + 2] = [[runs[k][0], runs[k + 1][1]]]
    return runs


def find_grid_frames(px, w, h, counts, alpha_min=128):
    """Items laid out in rows: `counts` gives how many items each row holds.
    Rows are split first, then each row is split into its items."""
    row_has = [any(px[y][x][3] >= alpha_min for x in range(w)) for y in range(h)]
    boxes = []
    for (y0, y1), count in zip(_merge_runs(row_has, len(counts)), counts):
        col_has = [any(px[y][x][3] >= alpha_min for y in range(y0, y1)) for x in range(w)]
        for x0, x1 in _merge_runs(col_has, count):
            ys = [y for y in range(y0, y1) if any(px[y][x][3] >= alpha_min for x in range(x0, x1))]
            boxes.append((x0, min(ys), x1, max(ys) + 1))
    return boxes


def find_frames(px, w, h, count, alpha_min=128):
    """Split the opaque area into `count` horizontal groups of columns."""
    col_has = [any(px[y][x][3] >= alpha_min for y in range(h)) for x in range(w)]
    runs, x = [], 0
    while x < w:
        if col_has[x]:
            s = x
            while x < w and col_has[x]:
                x += 1
            runs.append([s, x])
        x += 1
    # merge runs separated by the smallest gaps until `count` remain
    while len(runs) > count:
        gaps = [runs[i + 1][0] - runs[i][1] for i in range(len(runs) - 1)]
        i = gaps.index(min(gaps))
        runs[i:i + 2] = [[runs[i][0], runs[i + 1][1]]]
    boxes = []
    for x0, x1 in runs:
        ys = [y for y in range(h) if any(px[y][x][3] >= alpha_min for x in range(x0, x1))]
        boxes.append((x0, min(ys), x1, max(ys) + 1))
    return boxes


def _edges(px, boxes, axis, threshold=60):
    out = []
    for x0, y0, x1, y1 in boxes:
        for y in range(y0 + 1, y1):
            for x in range(x0 + 1, x1):
                a = px[y][x]
                b = px[y][x - 1] if axis == 0 else px[y - 1][x]
                if a[3] > 128 and b[3] > 128 and sum(abs(a[i] - b[i]) for i in range(3)) > threshold:
                    out.append((x if axis == 0 else y) - 0.5)
    return out


def _fit(edges, g):
    s = sum(math.cos(2 * math.pi * e / g) for e in edges)
    t = sum(math.sin(2 * math.pi * e / g) for e in edges)
    return math.hypot(s, t) / max(1, len(edges)), (math.atan2(t, s) / (2 * math.pi) * g) % g


def estimate_grid(px, boxes, lo=3.0, hi=16.0):
    """Fit one grid period (shared by x and y) and the phase on each axis.

    Colour edges in upscaled pixel art fall on cell boundaries, so the period
    whose phase-coherence across all edges is highest is the art-pixel size.
    """
    ex, ey = _edges(px, boxes, 0), _edges(px, boxes, 1)
    best = None
    g = lo
    while g <= hi:
        sx, _ = _fit(ex, g)
        sy, _ = _fit(ey, g)
        # penalise sub-multiples of the true period, which also fit well
        score = sx + sy
        if best is None or score > best[0] + 0.02:
            best = (score, g)
        g = round(g + 0.01, 2)
    g = best[1]
    return g, _fit(ex, g)[1], _fit(ey, g)[1]


def build_palette(colors, threshold):
    """Greedy palette: most frequent colours first, keep any colour farther
    than `threshold` from all chosen ones, so small accents (eyes, beak) survive."""
    palette = []
    for c, _ in Counter(colors).most_common():
        if not palette or _dist(nearest(c, palette), c) > threshold:
            palette.append(c)
    return palette


def _dist(a, b):
    return math.sqrt((a[0] - b[0]) ** 2 * 2 + (a[1] - b[1]) ** 2 * 4 + (a[2] - b[2]) ** 2 * 3)


def nearest(c, palette):
    return min(palette, key=lambda p: _dist(p, c))


HIGHLIGHT = (255, 255, 255)


def sample_frame(px, box, grid, phx, phy, glints=False):
    """Sample one colour per art pixel on the global grid."""
    x0, y0, x1, y1 = box
    gx0 = math.floor((x0 - phx) / grid)
    gy0 = math.floor((y0 - phy) / grid)
    gx1 = math.ceil((x1 - phx) / grid)
    gy1 = math.ceil((y1 - phy) / grid)
    h, w = len(px), len(px[0])
    cells = []
    for gy in range(gy0, gy1):
        line = []
        for gx in range(gx0, gx1):
            hits, samples = [], 0
            for sy in (0.3, 0.5, 0.7):
                for sx in (0.3, 0.5, 0.7):
                    x = int(phx + (gx + sx) * grid)
                    y = int(phy + (gy + sy) * grid)
                    if not (0 <= x < w and 0 <= y < h):
                        continue
                    samples += 1
                    if px[y][x][3] >= 128:
                        hits.append(px[y][x])
            highlights = sum(1 for p in hits if min(p[:3]) > 150 and max(p[:3]) - min(p[:3]) < 70)
            if glints and samples and len(hits) * 2 > samples and highlights >= 3:
                # specular highlight (eye glint): tiny but essential, keep it pure white
                line.append(HIGHLIGHT)
            elif samples and len(hits) * 2 > samples:
                # per-channel median: robust to the few samples that land on
                # a neighbouring cell when the grid is a pixel off
                line.append(tuple(sorted(p[i] for p in hits)[len(hits) // 2] for i in range(3)))
            else:
                line.append(None)
        cells.append(line)
    # trim empty border rows/columns
    while cells and all(c is None for c in cells[0]):
        cells.pop(0)
    while cells and all(c is None for c in cells[-1]):
        cells.pop()
    while cells and all(r[0] is None for r in cells):
        cells = [r[1:] for r in cells]
    while cells and all(r[-1] is None for r in cells):
        cells = [r[:-1] for r in cells]
    return cells


class PixelateError(Exception):
    pass


def add_eye_glint(c, dark=150, light=180):
    """Give every 2x2 eye a white glint in its top-right pixel.

    Source glints are often smaller than one art pixel and get lost (or come
    out in some frames only). An eye is a 2x2 block of dark pixels (one may
    already be the glint) whose ring of neighbours is all bright face colour,
    which tells it apart from outlines and X-eyes.
    """
    def is_dark(p):
        col = c.get(*p)
        return col is not None and (sum(col[:3]) < dark or col[:3] == HIGHLIGHT)

    def is_face(p):
        col = c.get(*p)
        return col is not None and sum(col[:3]) > light and col[:3] != HIGHLIGHT

    for y in range(c.h - 1):
        for x in range(c.w - 1):
            block = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
            if not all(is_dark(p) for p in block):
                continue
            ring = [(x + dx, y + dy) for dx in range(-1, 3) for dy in range(-1, 3)
                    if not (0 <= dx <= 1 and 0 <= dy <= 1)]
            if sum(is_face(p) for p in ring) >= len(ring) - 1:
                for p in block:
                    c.set(*p, c.get(*block[2]) if c.get(*p)[:3] == HIGHLIGHT else c.get(*p))
                c.set(x + 1, y, (*HIGHLIGHT, 255))


def pixelate_frames(source, count, names, cell=None, head_anchor=False, eye_glint=False,
                    grid=None, color_distance=38, sky=False, outline=True, log=sys.stderr):
    """Return [(name, Canvas)] for the `count` sprites found in `source`.

    With `cell`, every frame is placed in a cell x cell canvas; with
    `head_anchor` they also share the position of the head (top-most and
    front-most warm pixels) so a character's face stays still between
    frames. Without `cell`, each frame is cropped tight with a 1px margin.
    """
    w, h, px = read_png(source)
    if sky in ("magenta", "magenta_shadows"):  # chroma-key background to knock out first
        knock_out_magenta(px, w, h, shadows=sky == "magenta_shadows")
    elif sky:  # plain light background to knock out first
        knock_out_sky(px, w, h)
    # `count` is an item count for one row, or a list of per-row counts
    boxes = (find_grid_frames(px, w, h, count) if isinstance(count, (list, tuple))
             else find_frames(px, w, h, count))
    fitted, phx, phy = estimate_grid(px, boxes)
    if grid:
        phx, phy = _fit(_edges(px, boxes, 0), grid)[1], _fit(_edges(px, boxes, 1), grid)[1]
    else:
        grid = fitted
    print(f"{os.path.basename(source)}: {w}x{h}, grid {grid:.2f}px, "
          f"phase ({phx:.2f}, {phy:.2f})", file=log)

    frames = [sample_frame(px, b, grid, phx, phy, glints=eye_glint) for b in boxes]
    for i, f in enumerate(frames):
        fw, fh = len(f[0]), len(f)
        print(f"  frame {i}: {fw}x{fh}", file=log)
        if cell and (fw > cell - 2 or fh > cell - 2):
            raise PixelateError(f"frame {i} ({fw}x{fh}) does not fit a {cell}px cell")
    all_colors = [c for f in frames for row in f for c in row if c is not None]
    palette = build_palette(all_colors, color_distance)
    darkest = min(palette, key=sum)
    print(f"  palette: {len(palette)} colours", file=log)

    if cell and head_anchor:
        anchors = []
        for f in frames:
            warm = [(x, y) for y, row in enumerate(f) for x, col in enumerate(row)
                    if col is not None and col[0] > 140 and col[0] - col[2] > 80]
            anchors.append((max(p[0] for p in warm), min(p[1] for p in warm))
                           if warm else (len(f[0]) // 2, len(f) // 2))
        # the shared anchor position that keeps every frame inside its cell
        lo_x = max(ax + 1 for ax, _ in anchors)
        hi_x = min(cell - 1 - len(f[0]) + ax for f, (ax, _) in zip(frames, anchors))
        lo_y = max(ay + 1 for _, ay in anchors)
        hi_y = min(cell - 1 - len(f) + ay for f, (_, ay) in zip(frames, anchors))
        if lo_x > hi_x or lo_y > hi_y:
            raise PixelateError(f"frames cannot share an anchor inside a {cell}px cell")
        tx, ty = (lo_x + hi_x) // 2, (lo_y + hi_y) // 2
        offsets = [(tx - ax, ty - ay) for ax, ay in anchors]
    elif cell:
        offsets = [((cell - len(f[0])) // 2, (cell - len(f)) // 2) for f in frames]
    else:
        offsets = [(1, 1)] * len(frames)

    items = []
    for name, f, (ox, oy) in zip(names, frames, offsets):
        c = Canvas(cell or len(f[0]) + 2, cell or len(f) + 2)
        for y, row in enumerate(f):
            for x, col in enumerate(row):
                if col is not None:
                    c.set(ox + x, oy + y, (*nearest(col, palette), 255))
        # 1px outline wherever the painted outline was lost
        solid = c.opaque() if outline else set()
        for x, y in list(solid):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in solid and c.inside(*q) and sum(c.get(x, y)[:3]) > sum(darkest) + 60:
                    c.set(*q, (*darkest, 255))
        if eye_glint:
            add_eye_glint(c)
        items.append((name, c))
    return items


def pixelate(source, count, cell, names, grid=None, color_distance=38, log=sys.stderr):
    """Character frames: cells sharing a head anchor, eyes with a glint.
    Returns (sheet Canvas, {name: rect})."""
    return pack_row(pixelate_frames(source, count, names, cell, head_anchor=True, eye_glint=True,
                                    grid=grid, color_distance=color_distance, log=log), pad=2)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("source")
    ap.add_argument("out")
    ap.add_argument("--frames", type=int, required=True)
    ap.add_argument("--cell", type=int, default=32, help="output frame size in pixels")
    ap.add_argument("--grid", type=float, help="source pixels per art pixel (estimated if omitted)")
    ap.add_argument("--color-distance", type=float, default=38,
                    help="merge colours closer than this (weighted RGB distance)")
    ap.add_argument("--names", help="comma-separated frame names")
    ap.add_argument("--prefix", default="frame")
    ap.add_argument("--json", help="write frame rects to this file")
    args = ap.parse_args()

    names = (args.names.split(",") if args.names
             else [f"{args.prefix}_{i}" for i in range(args.frames)])
    try:
        sheet, rects = pixelate(args.source, args.frames, args.cell, names,
                                args.grid, args.color_distance)
    except PixelateError as e:
        sys.exit(f"{e}; raise --cell")
    sheet.save(args.out)
    if args.json:
        with open(args.json, "w") as fp:
            json.dump(rects, fp, indent=2)
            fp.write("\n")


if __name__ == "__main__":
    main()
