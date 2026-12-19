#!/usr/bin/env python3
"""How far each thing on a bar sits on Xfce from where it sits on Cinnamon: for the things report.py cannot pair
because no patch lights up (the Dock's icons, the tiles of a bar down the side, a tray icon at rest).

    shift.py CINNAMON.png XFCE.png AXIS FROM TO AT [AT ...]

AXIS is h for a bar along the bottom or the top (the things side by side; FROM and TO are the rows of the band they
sit in), v for a bar down the side (FROM and TO are its columns). Each AT is the middle of one thing on the Cinnamon
shot, along the bar. For each it finds where the same picture is on the Xfce shot (up to 40 px along the bar, 6 px
across it) and prints "AT along across error": along > 0 means further right (or further down) on Xfce. Error is the
mean difference of the grey levels at the best place, 0-255: above 10 the thing does not look the same on the two
editions (another icon, a patch, a tooltip), and the shift means nothing.

Acceptance: docs/acceptance.md, P1 (±2 px where a thing starts) and B22, B25.
"""
import sys

from PIL import Image, ImageChops, ImageStat


def shift(a, b, axis, lo, hi, at, half=None, reach=40, side=6):
    half = half or max(8, (hi - lo) // 2)
    best = None
    for d in range(-reach, reach + 1):
        for e in range(-side, side + 1):
            if axis == "h":
                box_a = (at - half, lo, at + half, hi)
                box_b = (at - half + d, lo + e, at + half + d, hi + e)
            else:
                box_a = (lo, at - half, hi, at + half)
                box_b = (lo + e, at - half + d, hi + e, at + half + d)
            err = ImageStat.Stat(ImageChops.difference(a.crop(box_a), b.crop(box_b))).mean[0]
            if best is None or err < best[0]:
                best = (err, d, e)
    return best


def main(argv):
    if len(argv) < 7 or argv[3] not in ("h", "v"):
        print(__doc__)
        return 2
    a = Image.open(argv[1]).convert("L")
    b = Image.open(argv[2]).convert("L")
    axis, lo, hi = argv[3], int(argv[4]), int(argv[5])
    for at in (int(x) for x in argv[6:]):
        err, along, across = shift(a, b, axis, lo, hi, at)
        print(f"{at} {along} {across} {err:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
