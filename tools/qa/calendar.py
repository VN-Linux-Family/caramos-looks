#!/usr/bin/env python3
"""Measure the calendar (bấm đồng hồ) on two screenshots, Cinnamon's and Xfce's (docs/qa.md, C5).

    python3 tools/qa/calendar.py CIN.ppm XFCE.ppm X0 X1 [ACCENT]

X0..X1: the screen columns the popup is in (CaramOS 880 1260 at 1280 x 800). ACCENT: today's colour as r,g,b
(CaramOS light 43,106,68). Prints, for each shot: the card's box (from the row over today), today's size and place,
the top-left corner's profile (where the card's colour starts, every 2 px down: a round corner of 24 px starts about
20 px in, one of 8 px about 5 px in), every row of dark text from the card's top, and the last row (the footer). Two
editions alike: the same numbers within 1 px. Take both shots in the same language: an English lunar date takes two
lines on Xfce (tools: restart xfce4-panel with LANGUAGE=vi for the shot)."""
import sys
from collections import Counter

from PIL import Image


def clusters(ys, gap=2):
    ys = sorted(set(ys))
    if not ys:
        return []
    out, start, last = [], ys[0], ys[0]
    for y in ys[1:]:
        if y - last > gap:
            out.append((start, last))
            start = y
        last = y
    out.append((start, last))
    return out


def measure(path, x0, x1, accent):
    im = Image.open(path).convert("RGB")
    px = im.load()
    height = im.size[1]
    near = lambda p, c, d: sum(abs(p[k] - c[k]) for k in range(3)) <= d  # noqa: E731
    today = [(x, y) for y in range(40, height - 40) for x in range(x0, x1) if near(px[x, y], accent, 30)]
    if not today:
        raise SystemExit(f"{path}: no day in {accent} (today) between x {x0} and {x1}")
    tx0, tx1 = min(p[0] for p in today), max(p[0] for p in today)
    ty0, ty1 = min(p[1] for p in today), max(p[1] for p in today)
    row = ty0 - 4
    card = Counter(px[x, row] for x in range(x0, x1)).most_common(1)[0][0]
    xs = [x for x in range(x0, x1) if near(px[x, row], card, 6)]
    left, right = min(xs), max(xs)
    # The card's top and bottom: the first and last bands of 8 rows of one colour all across, near the card's (a
    # window or a light wallpaper next to the card never is, all the way across; the wallpaper under a see-through
    # card tints it a little, more at the bottom).
    def plain(y):
        samples = [px[x, y] for x in range(left + 30, right - 30, 3)]
        mode = Counter(samples).most_common(1)[0][0]
        return near(mode, card, 30) and sum(near(p, mode, 8) for p in samples) >= len(samples) * 0.95
    plain = [plain(y) for y in range(height)]
    bands = [y for y in range(height - 8) if all(plain[y:y + 8])]
    top, bottom = min(bands), max(bands) + 7
    corner = []
    for dy in range(0, 26, 2):
        inside = [x for x in range(left - 4, left + 40) if near(px[x, top + dy], card, 10)]
        corner.append(min(inside) - left if inside else None)
    rows = clusters([y for y in range(top, bottom) for x in range(left + 6, right - 6)
                     if min(px[x, y]) < 150 and not near(px[x, y], accent, 120)])
    print(f"{path}: card x {left}-{right} ({right - left + 1} px), y {top}-{bottom} ({bottom - top + 1} px); "
          f"today {tx1 - tx0 + 1} x {ty1 - ty0 + 1} at {tx0 - left}, {ty0 - top}")
    print(f"  corner: {corner}")
    print(f"  rows from the top: {[(a - top, b - top) for a, b in rows]}")


def main():
    if len(sys.argv) < 5:
        raise SystemExit(__doc__)
    x0, x1 = int(sys.argv[3]), int(sys.argv[4])
    accent = tuple(int(v) for v in (sys.argv[5] if len(sys.argv) > 5 else "43,106,68").split(","))
    for path in sys.argv[1:3]:
        measure(path, x0, x1, accent)


if __name__ == "__main__":
    main()
