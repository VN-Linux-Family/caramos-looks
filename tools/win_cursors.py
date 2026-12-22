"""The pointers of the Windows look: a small sharp white arrow with a thin black edge, as on Windows 11, and the other
shapes to match (owner, 22/12/2026: Fluent's are big, dark and round at the bottom).

Drawn here from scratch, nothing copied from Windows. The busy ring and the few shapes hardly anyone meets (pirate,
draft, pencil...) are Fluent's. tools/packs.py calls build(); the X11 pointer files are written directly (Pillow only).

Coordinates are pixels at the nominal size 24, where the arrow is 12 x 19 as Windows' own at 100 %."""

import math
import pathlib
import struct

from PIL import Image, ImageChops, ImageDraw

SIZES = (24, 32, 48, 64, 96)  # "Cỡ con trỏ"; 48 is 24 on a 200 % screen
BUSY_SIZES = SIZES[:-1]       # 23 pictures each: 1.5 MB at 96
CANVAS = 32          # at size 24
SMOOTH = 8           # drawn this much bigger, then scaled down
EDGE = 1.0           # the black edge
WHITE, BLACK = (255, 255, 255), (0, 0, 0)
IMAGE = 0xFFFD0002


class Pen:
    """One picture: shapes in white with a black edge around all of them together, then black lines on top."""

    def __init__(self, size):
        self.k = size / 24 * SMOOTH
        self.px = round(CANVAS * size / 24)
        side = self.px * SMOOTH
        self.outer, self.inner, self.lines = (Image.new("L", (side, side)) for _ in range(3))

    def _pts(self, points):
        return [(x * self.k, y * self.k) for x, y in points]

    def shape(self, points):
        """A sharp polygon given by its outer edge."""
        ImageDraw.Draw(self.outer).polygon(self._pts(points), fill=255)
        ImageDraw.Draw(self.inner).polygon(self._pts(inset(points, EDGE)), fill=255)

    def capsule(self, a, b, r):
        """A round-ended bar from a to b, r half its white width."""
        for layer, radius in ((self.outer, r + EDGE), (self.inner, r)):
            bar(ImageDraw.Draw(layer), a, b, radius, self.k)

    def line(self, a, b, width=EDGE):
        bar(ImageDraw.Draw(self.lines), a, b, width / 2, self.k)

    def ring(self, centre, r, width):
        """A white ring of radius r (the middle of the band) with a black edge on both sides."""
        for layer, w in ((self.outer, width + 2 * EDGE), (self.inner, width)):
            box = [(c + s * (r + w / 2)) * self.k for s in (-1, 1) for c in centre]
            ImageDraw.Draw(layer).ellipse(box, outline=255, width=round(w * self.k))

    def image(self):
        def small(layer):
            return layer.resize((self.px, self.px), Image.BOX)  # no ringing around the edge
        white = ImageChops.subtract(self.inner, self.lines)
        out = Image.new("RGBA", (self.px, self.px), BLACK + (0,))
        out.putalpha(small(ImageChops.lighter(self.outer, self.lines)))
        level, alpha = small(white), out.getchannel("A")
        # The share of white in each pixel, against its cover.
        grey = Image.frombytes("L", level.size, bytes(min(255, round(255 * w / a)) if a else 0
                                                      for w, a in zip(level.tobytes(), alpha.tobytes())))
        return Image.merge("RGBA", (grey, grey, grey, alpha))


def bar(draw, a, b, r, k):
    (ax, ay), (bx, by), r = (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), r * k
    length = math.hypot(bx - ax, by - ay)
    if length:
        nx, ny = -(by - ay) / length * r, (bx - ax) / length * r
        draw.polygon([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)], fill=255)
    for x, y in ((ax, ay), (bx, by)):
        draw.ellipse([x - r, y - r, x + r, y + r], fill=255)


def inset(points, w):
    """The polygon with every edge moved w inside; corners stay sharp."""
    area = sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]))
    side = 1 if area > 0 else -1
    edges = []
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        length = math.hypot(bx - ax, by - ay)
        nx, ny = -(by - ay) / length * side, (bx - ax) / length * side
        edges.append((nx, ny, nx * ax + ny * ay + w))
    out = []
    for (a, b, c), (d, e, f) in zip(edges[-1:] + edges[:-1], edges):
        det = a * e - b * d
        out.append(((c * e - b * f) / det, (a * f - c * d) / det))
    return out


def moved(points, dx, dy):
    return [(x + dx, y + dy) for x, y in points]


def turned(points, degrees, centre=(16, 16)):
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(centre[0] + (x - centre[0]) * c - (y - centre[1]) * s,
             centre[1] + (x - centre[0]) * s + (y - centre[1]) * c) for x, y in points]


# ---------------------------------------------------------------- the shapes

TIP = (2, 2)
ARROW = moved([(0, 0), (0, 17.2), (3.95, 13.35), (6.45, 19.2), (9.1, 18.05), (6.65, 12.3), (12.15, 12.3)], *TIP)
# Shafts 4 px wide from a whole pixel (1 black, 2 white, 1 black): sharp at 100 %.
TWO_WAY = moved([(5.5, 0), (11, 5.6), (7.5, 5.6), (7.5, 16.4), (11, 16.4), (5.5, 22), (0, 16.4), (3.5, 16.4), (3.5, 5.6),
                 (0, 5.6)], 10.5, 5)
FOUR_WAY = [(16, 4), (20.6, 8.8), (18, 8.8), (18, 14), (23.2, 14), (23.2, 11.4), (28, 16), (23.2, 20.6), (23.2, 18),
            (18, 18), (18, 23.2), (20.6, 23.2), (16, 28), (11.4, 23.2), (14, 23.2), (14, 18), (8.8, 18), (8.8, 20.6),
            (4, 16), (8.8, 11.4), (8.8, 14), (14, 14), (14, 8.8), (11.4, 8.8)]
UP = moved([(5.5, 0), (11, 5.8), (7.5, 5.8), (7.5, 20), (3.5, 20), (3.5, 5.8), (0, 5.8)], 10.5, 5)
THIN = (16.5, 16.5)  # the middle of a line one pixel wide


def arrow(pen):
    pen.shape(ARROW)


def two_way(degrees):
    return lambda pen: pen.shape(turned(TWO_WAY, degrees))


def one_way(degrees):
    return lambda pen: pen.shape(turned(UP, degrees))


def four_way(pen):
    pen.shape(FOUR_WAY)


def mirrored(pen):
    pen.shape([(32 - x, y) for x, y in ARROW][::-1])


def fingers(pen, tops):
    """A hand: finger tops (x, y) from the index on, thumb and palm."""
    for x, y in tops:
        pen.capsule((x, y), (x, 18), 1.25)
    pen.capsule((6.7, 15.4), (9.6, 18.6), 1.25)
    for x in (10.6, 12.4, 14.2, 16, 17.8):
        pen.capsule((x, 17), (min(max(x, 11.4), 16.8), 21.4), 1.3)
    for (x, y), (nx, ny) in zip(tops, tops[1:]):
        pen.line(((x + nx) / 2, max(y, ny) + 0.4), ((x + nx) / 2, 16), 0.8)


def pointing(pen):
    fingers(pen, ((10, 5), (12.9, 11), (15.7, 11.6), (18.4, 12.6)))


def open_hand(pen):
    fingers(pen, ((10, 8), (12.9, 6.8), (15.7, 7.6), (18.4, 9.6)))


def closed_hand(pen):
    fingers(pen, ((10, 12.2), (12.9, 11.6), (15.7, 11.9), (18.4, 12.9)))


def beam(pen, turn=0):
    """Thin and black, with a light edge that shows on dark pages."""
    for a, b in (((16.5, 9), (16.5, 24)), ((13.4, 8.5), (15.4, 8.5)), ((17.6, 8.5), (19.6, 8.5)),
                 ((13.4, 24.5), (15.4, 24.5)), ((17.6, 24.5), (19.6, 24.5))):
        a, b = turned([a, b], turn, THIN)
        bar(ImageDraw.Draw(pen.outer), a, b, 1.5, pen.k)
        bar(ImageDraw.Draw(pen.inner), a, b, 1.5, pen.k)
        pen.line(a, b, 1.0)


def cross(pen):
    lines = (((16.5, 6.5), (16.5, 26.5)), ((6.5, 16.5), (26.5, 16.5)))
    for a, b in lines:
        bar(ImageDraw.Draw(pen.outer), a, b, 1.5, pen.k)
        bar(ImageDraw.Draw(pen.inner), a, b, 1.5, pen.k)
    for a, b in lines:
        pen.line(a, b, 1.0)


def cell(pen):
    pen.shape(moved([(7, 0), (11, 0), (11, 7), (18, 7), (18, 11), (11, 11), (11, 18), (7, 18), (7, 11), (0, 11), (0, 7),
                     (7, 7)], 7, 7))


def forbidden(pen, centre=(16, 16), r=7.2):
    d = r * math.sqrt(0.5)
    pen.ring(centre, r, 1.9)
    pen.capsule((centre[0] - d, centre[1] - d), (centre[0] + d, centre[1] + d), 0.95)


def badge(pen, draw_sign):
    """A small box at the arrow's foot."""
    pen.shape([(15, 16), (27, 16), (27, 28), (15, 28)])
    draw_sign(pen)


def plus(pen):
    pen.line((18, 22), (24, 22), 1.4)
    pen.line((21, 19), (21, 25), 1.4)


def shortcut(pen):
    pen.line((18.4, 24.8), (23.4, 19.8), 1.4)
    pen.line((20, 19.2), (23.9, 19.2), 1.4)
    pen.line((23.9, 19.2), (23.9, 23.2), 1.4)


def menu_lines(pen):
    for y in (19.4, 22, 24.6):
        pen.line((18, y), (24, y), 1.2)


def with_badge(sign):
    def draw(pen):
        arrow(pen)
        badge(pen, sign)
    return draw


def question(pen):
    arrow(pen)
    points = [(19.2, 9.4), (19.7, 7.7), (21.4, 6.8), (23.3, 7.4), (24, 9.1), (23.4, 10.7), (21.6, 12), (21.5, 13.6)]
    for a, b in list(zip(points, points[1:])) + [((21.5, 16.6), (21.5, 16.7))]:
        bar(ImageDraw.Draw(pen.outer), a, b, 1.9, pen.k)
        bar(ImageDraw.Draw(pen.inner), a, b, 1.9, pen.k)
        pen.line(a, b, 1.9)


def lens(sign):
    def draw(pen):
        pen.capsule((19.4, 19.4), (24.6, 24.6), 1.1)
        pen.ring((14, 14), 6.4, 1.7)
        bar(ImageDraw.Draw(pen.outer), (11.6, 14), (16.4, 14), 1.4, pen.k)
        bar(ImageDraw.Draw(pen.inner), (11.6, 14), (16.4, 14), 1.4, pen.k)
        pen.line((11.6, 14), (16.4, 14), 1.2)
        if sign == "+":
            bar(ImageDraw.Draw(pen.outer), (14, 11.6), (14, 16.4), 1.4, pen.k)
            bar(ImageDraw.Draw(pen.inner), (14, 11.6), (14, 16.4), 1.4, pen.k)
            pen.line((14, 11.6), (14, 16.4), 1.2)
            pen.line((11.6, 14), (16.4, 14), 1.2)
    return draw


MIDDLE = (16, 16)
# Fluent's file name -> (shape, hot spot). Window edges and corners use the same arrows as on Windows.
SHAPES = {
    "default": (arrow, TIP), "right_ptr": (mirrored, (30, 2)), "center_ptr": (one_way(0), (16, 5)),
    "up-arrow": (one_way(0), (16, 5)), "right-arrow": (one_way(90), (27, 16)), "down-arrow": (one_way(180), (16, 27)),
    "left-arrow": (one_way(270), (5, 16)),
    "pointer": (pointing, (10, 4)), "openhand": (open_hand, (14, 13)), "dnd-move": (closed_hand, (14, 14)),
    "text": (beam, MIDDLE), "vertical-text": (lambda pen: beam(pen, 90), MIDDLE),
    "crosshair": (cross, MIDDLE), "cell": (cell, MIDDLE),
    "help": (question, TIP), "copy": (with_badge(plus), TIP), "alias": (with_badge(shortcut), TIP),
    "context-menu": (with_badge(menu_lines), TIP),
    "not-allowed": (forbidden, MIDDLE), "no-drop": (forbidden, MIDDLE), "dnd-no-drop": (forbidden, MIDDLE),
    "fleur": (four_way, MIDDLE), "all-scroll": (four_way, MIDDLE),
    "zoom-in": (lens("+"), (14, 14)), "zoom-out": (lens("-"), (14, 14)),
    **dict.fromkeys(("size_ver", "row-resize", "top_side", "bottom_side"), (two_way(0), MIDDLE)),
    **dict.fromkeys(("size_hor", "col-resize", "left_side", "right_side"), (two_way(90), MIDDLE)),
    **dict.fromkeys(("size_fdiag", "top_left_corner", "bottom_right_corner"), (two_way(135), MIDDLE)),
    **dict.fromkeys(("size_bdiag", "top_right_corner", "bottom_left_corner"), (two_way(45), MIDDLE)),
}


# ---------------------------------------------------------------- X11 pointer files

def read(path):
    """{nominal size: [(RGBA image, hot spot, delay ms)...]}"""
    data = path.read_bytes()
    _magic, header, _version, count = struct.unpack("<4sIII", data[:16])
    out = {}
    for i in range(count):
        kind, size, at = struct.unpack_from("<3I", data, header + 12 * i)
        if kind == IMAGE:
            w, h, x, y, delay = struct.unpack_from("<5I", data, at + 16)
            raw = data[at + 36:at + 36 + 4 * w * h]
            image = Image.frombytes("RGBa", (w, h), raw, "raw", "BGRa").convert("RGBA")
            out.setdefault(size, []).append((image, (x, y), delay))
    return out


def write(path, frames):
    """frames as read() gives them."""
    flat = [(size, *frame) for size in sorted(frames) for frame in frames[size]]
    at, toc, body = 16 + 12 * len(flat), b"", b""
    for size, image, (x, y), delay in flat:
        w, h = image.size
        toc += struct.pack("<3I", IMAGE, size, at + len(body))
        body += struct.pack("<9I", 36, IMAGE, size, 1, w, h, x, y, delay)
        body += image.convert("RGBa").tobytes("raw", "BGRa")
    path.write_bytes(struct.pack("<4sIII", b"Xcur", 16, 0x10000, len(flat)) + toc + body)


def drawn(name):
    draw, (x, y) = SHAPES[name]
    out = {}
    for size in SIZES:
        pen = Pen(size)
        draw(pen)
        out[size] = [(pen.image(), (round(x * size / 24), round(y * size / 24)), 50)]
    return out


def busy(ring, with_arrow):
    """Fluent's blue ring at every size, 22 px across in the middle, or 12 px at the arrow's foot."""
    big = max(ring)
    out = {}
    for size in BUSY_SIZES:
        k = size / 24
        px = round(CANVAS * k)
        side = round((12 if with_arrow else 22) * k)
        at = (round(14.5 * k),) * 2 if with_arrow else ((px - side) // 2,) * 2
        pen = Pen(size)
        if with_arrow:
            arrow(pen)
        frames = []
        for image, _spot, delay in ring[big]:
            image = image.crop(image.getbbox())
            picture = pen.image()
            picture.alpha_composite(image.resize((side, side), Image.LANCZOS), at)
            spot = tuple(round(c * k) for c in (TIP if with_arrow else MIDDLE))
            frames.append((picture, spot, delay))
        out[size] = frames
    return out


def build(folder):
    """Draws over a copy of Fluent's pointers: folder/cursors. The links between names stay as they are."""
    cursors = pathlib.Path(folder) / "cursors"
    ring = read(cursors / "wait")
    first = {}
    for name, (shape, _spot) in SHAPES.items():
        path = cursors / name
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"{path}: not a pointer of its own")
        if shape in first:  # the same picture under another name
            path.unlink()
            path.symlink_to(first[shape])
            continue
        first[shape] = name
        write(path, drawn(name))
    write(cursors / "wait", busy(ring, False))
    write(cursors / "progress", busy(ring, True))
