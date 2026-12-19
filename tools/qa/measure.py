#!/usr/bin/env python3
"""Measure the lit patch of a bar item from two screenshots: one at rest, one with the pointer on the item.
docs/qa.md says when to run it, docs/acceptance.md what the numbers must be.

    measure.py items REST.png A0 A1 [h|v]
        what is drawn on the bar whose rows (h, a bar along the top or bottom) or columns (v, a bar down the left)
        are A0..A1-1: one line per thing, "start end middle" along the bar.
    measure.py patch REST.png HOVER.png X Y A0 A1 [h|v]
        the lit patch around the point X,Y as JSON: its box, size, distance to the bar's two long sides (inset),
        corner radius, colour, and the box of what it holds (icon, words) with the padding on each side.

Everything is measured on the pictures only, in screen pixels, so Cinnamon and Xfce give comparable numbers. For a
vertical bar the pictures are turned (x and y swapped) and the result turned back: "left" and "right" paddings are
then along the bar, "top" and "bottom" across it, as for a horizontal bar.
"""
import json
import sys

from PIL import Image

CHANGED = 6       # a pixel lit by the hover: some channel moved more than this (0-255); the CaramOS look's pills darken by 10
CONTENT = 48      # a pixel of the icon or the words: this far from the patch's own colour
GAP = 6           # columns with nothing drawn that split two things on the bar
REACH = 200       # how far from the point a patch may reach, in pixels


def load(path, axis="h"):
    im = Image.open(path).convert("RGB")
    return im.transpose(Image.Transpose.TRANSPOSE) if axis == "v" else im


def dist(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2]))


def items(rest, a0, a1):
    """The ranges along the bar of what is drawn on it, in order: columns where some pixel stands out from the
    column's own middle colour (the bar, or the wallpaper through a see-through bar)."""
    px = rest.load()
    marks = []
    for x in range(rest.width):
        col = sorted(px[x, y] for y in range(a0, a1))
        mid = col[len(col) // 2]
        marks.append(any(dist(px[x, y], mid) > CONTENT for y in range(a0 + 2, a1 - 2)))
    out, start, last = [], None, None
    for x, on in enumerate(marks):
        if on:
            if start is None:
                start = x
            elif x - last > GAP:
                out.append((start, last + 1))
                start = x
            last = x
    if start is not None:
        out.append((start, last + 1))
    return out


def regions(lit):
    """The lit pixels in 4-connected regions."""
    out, done = [], set()
    for p, on in lit.items():
        if not on or p in done:
            continue
        reg, todo = {p}, [p]
        done.add(p)
        while todo:
            cx, cy = todo.pop()
            for q in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if q not in done and lit.get(q):
                    done.add(q)
                    reg.add(q)
                    todo.append(q)
        out.append(reg)
    return out


def box(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def patch(rest, hover, x, y, a0, a1):
    """The lit patch around (x, y) within the bar (rows a0..a1-1), and what it holds."""
    a, b = rest.load(), hover.load()
    lit = {(xx, yy): dist(a[xx, yy], b[xx, yy]) > CHANGED
           for yy in range(a0, a1) for xx in range(max(0, x - REACH), min(rest.width, x + REACH))}
    # the patch: the biggest lit region whose box holds the point. An icon drawn as a ring (the help's "?") holds lit
    # pixels of its own, a smaller region inside the patch's box.
    holding = [r for r in regions(lit) if box(r)[0] <= x < box(r)[2] and box(r)[1] <= y < box(r)[3]]
    if not holding:
        return None
    seen = max(holding, key=len)
    px0, py0, px1, py1 = box(seen)
    counts = {}
    for p in seen:
        counts[b[p]] = counts.get(b[p], 0) + 1
    fill = max(counts, key=counts.get)
    # what it holds: pixels one in from the patch's edge, far from its colour. Not those round its corners, outside its
    # rounded shape (in dark mode the bar there is far from a light patch's colour: a 1 px padding at the bottom): the
    # unlit pixels reached from the edge of its box.
    outside = set()
    todo = [(xx, yy) for yy in range(py0, py1) for xx in (px0, px1 - 1)]
    todo += [(xx, yy) for xx in range(px0, px1) for yy in (py0, py1 - 1)]
    while todo:
        q = todo.pop()
        if q in outside or q in seen or not (px0 <= q[0] < px1 and py0 <= q[1] < py1):
            continue
        outside.add(q)
        todo += [(q[0] + 1, q[1]), (q[0] - 1, q[1]), (q[0], q[1] + 1), (q[0], q[1] - 1)]
    # Nor the patch's own anti-aliased rim, next to those pixels: on a dark bar a half-lit rim pixel is as far from a
    # light patch's colour as an icon's pixel (a round tray pill read 12 px left, 1 right).
    def rim(q):
        return any((q[0] + dx, q[1] + dy) in outside or not (px0 < q[0] + dx < px1 - 1 and py0 < q[1] + dy < py1 - 1)
                   for dx in (-1, 0, 1) for dy in (-1, 0, 1))
    inside = [(xx, yy) for yy in range(py0 + 1, py1 - 1) for xx in range(px0 + 1, px1 - 1)
              if (xx, yy) not in outside and dist(b[xx, yy], fill) > CONTENT and not rim((xx, yy))]
    out = {"patch": [px0, py0, px1, py1], "w": px1 - px0, "h": py1 - py0,
           "inset_top": py0 - a0, "inset_bottom": a1 - py1,
           "radius": corner_radius(seen, px0, py0, px1, py1), "fill": "#%02x%02x%02x" % fill}
    if inside:
        cx0, cy0, cx1, cy1 = box(inside)
        out.update(content=[cx0, cy0, cx1, cy1], pad_left=cx0 - px0, pad_right=px1 - cx1,
                   pad_top=cy0 - py0, pad_bottom=py1 - cy1)
    return out


def corner_radius(seen, x0, y0, x1, y1):
    """The corners' radius from what a rounded rectangle leaves out of its box, r^2 (1 - pi/4) at a corner: each row
    from the corner counts its unlit run from the box's edge. The mean of the four corners, to 0.5 px; the
    anti-aliased edge makes it about 1 px more than the CSS radius."""
    side = max(1, min((x1 - x0) // 2, (y1 - y0) // 2))
    rs = []
    for cx, cy, dx, dy in ((x0, y0, 1, 1), (x1 - 1, y0, -1, 1), (x0, y1 - 1, 1, -1), (x1 - 1, y1 - 1, -1, -1)):
        area = 0
        for j in range(side):
            run = 0
            while run < side and (cx + dx * run, cy + dy * j) not in seen:
                run += 1
            if run == 0:
                break
            area += run
        rs.append((area / 0.2146) ** 0.5)
    return round(sum(rs) / 4 * 2) / 2


def turned(m):
    """A patch measured on turned pictures, back in screen x and y (the paddings stay along and across the bar)."""
    if not m:
        return m
    swap = lambda r: [r[1], r[0], r[3], r[2]]
    m = dict(m, patch=swap(m["patch"]), w=m["h"], h=m["w"])
    if "content" in m:
        m["content"] = swap(m["content"])
    return m


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    if argv[1] == "items":
        axis = argv[5] if len(argv) > 5 else "h"
        rest, a0, a1 = load(argv[2], axis), int(argv[3]), int(argv[4])
        for s, e in items(rest, a0, a1):
            print(s, e, (s + e) // 2)
    elif argv[1] == "patch":
        axis = argv[8] if len(argv) > 8 else "h"
        rest, hover = load(argv[2], axis), load(argv[3], axis)
        x, y, a0, a1 = map(int, argv[4:8])
        if axis == "v":
            x, y = y, x
        m = patch(rest, hover, x, y, a0, a1)
        print(json.dumps(turned(m) if axis == "v" else m))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
