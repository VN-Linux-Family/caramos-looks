#!/usr/bin/env python3
"""Pictures of the caramos-* icon sets and cursors for CaramOS Looks's pick lists, drawn from the built packs.

CaramOS Looks shows each icon module as a row of its preview_icons, and each cursor module as four pointers. The
caramos-* sets are downloaded only once a look uses them (look/download.py), so before that the app has nothing to
draw them from: it shows these pictures instead, kept in the module's folder.

    make packs && python3 tools/previews.py      (needs GdkPixbuf with its SVG loader)

    look/modules/icons/<id>/preview/<light|dark>/<icon>.png   80 px, shown at 40
    look/modules/cursor/<id>/preview/<pointer>.png            the 64 px image, shown at 32

Icons are looked up the way GTK does it (index.theme directories, nearest size, then the themes it inherits that
are packs too), so the picture is what the set shows on the desktop.
"""
import configparser
import json
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULES = ROOT / "look" / "modules"
PACKS = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "packs"
ICON = 80  # drawn at twice the 40 px it is shown at
SEEN_AT = 40
POINTERS = ("left_ptr", "hand2", "xterm", "watch")
CURSOR = 64


def theme_dirs(theme):
    """[(dir, size, type, min, max, threshold)] of an icon theme's index.theme."""
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.optionxform = str
    ini.read(theme / "index.theme", encoding="utf-8")
    out = []
    for d in filter(None, (x.strip() for x in ini.get("Icon Theme", "Directories", fallback="").split(","))):
        if d not in ini:
            continue
        s = ini[d]
        size = int(s.get("Size", "0"))
        out.append((d, size, s.get("Type", "Threshold"), int(s.get("MinSize", size)), int(s.get("MaxSize", size)),
                    int(s.get("Threshold", "2"))))
    return out, [x.strip() for x in ini.get("Icon Theme", "Inherits", fallback="").split(",") if x.strip()]


def distance(size, typ, lo, hi, threshold, want):
    """The freedesktop icon theme spec's DirectorySizeDistance."""
    if typ == "Fixed":
        return abs(size - want)
    if typ == "Scalable":
        return lo - want if want < lo else want - hi if want > hi else 0
    return size - threshold - want if want < size - threshold else want - size - threshold \
        if want > size + threshold else 0


def lookup(name, theme_name, want=SEEN_AT):
    """The file a set draws icon name with at want px, following the themes it inherits that are packs too."""
    seen = []
    queue = [theme_name]
    while queue:
        t = queue.pop(0)
        if t in seen or not (PACKS / "icons" / t / "index.theme").exists():
            continue
        seen.append(t)
        dirs, inherits = theme_dirs(PACKS / "icons" / t)
        best = None
        for d, size, typ, lo, hi, th in dirs:
            for ext in ("svg", "png"):
                f = PACKS / "icons" / t / d / f"{name}.{ext}"
                if f.exists():
                    dist = distance(size, typ, lo, hi, th, want)
                    if best is None or dist < best[0]:
                        best = (dist, f)
        if best:
            return best[1]
        queue += inherits
    return None


def icon_previews(pixbuf):
    made = 0
    for mdir in sorted((MODULES / "icons").iterdir()):
        m = json.loads((mdir / "module.json").read_text(encoding="utf-8"))
        if not all(str(v).startswith("caramos-") for v in m["set"].values()):
            continue
        for variant, theme in m["set"].items():
            out = mdir / "preview" / variant
            out.mkdir(parents=True, exist_ok=True)
            for name in m["preview_icons"]:
                f = lookup(name, theme)
                if f is None:
                    sys.exit(f"{theme} has no icon {name}")
                pixbuf.new_from_file_at_scale(str(f), ICON, ICON, True).savev(str(out / f"{name}.png"), "png", [], [])
                made += 1
    return made


def xcursor_rgba(path, want=CURSOR):
    """(width, height, straight-alpha RGBA bytes) of the image nearest want px in an X cursor file."""
    data = path.read_bytes()
    _h, _v, ntoc = struct.unpack_from("<III", data, 4)
    best = None
    for i in range(ntoc):
        typ, _size, pos = struct.unpack_from("<III", data, 16 + i * 12)
        width = struct.unpack_from("<I", data, pos + 16)[0]
        if typ == 0xfffd0002 and (best is None or abs(width - want) < abs(best[0] - want)):
            best = (width, pos)
    _h, _t, _s, _v, w, h, _xh, _yh, _d = struct.unpack_from("<IIIIIIIII", data, best[1])
    argb = data[best[1] + 36: best[1] + 36 + w * h * 4]
    rgba = bytearray(len(argb))
    rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = argb[2::4], argb[1::4], argb[0::4], argb[3::4]
    for k in range(0, len(rgba), 4):  # X cursors are premultiplied
        a = rgba[k + 3]
        if 0 < a < 255:
            for j in range(3):
                rgba[k + j] = min(255, rgba[k + j] * 255 // a)
    return w, h, bytes(rgba)


def cursor_previews(pixbuf, glib):
    made = 0
    for mdir in sorted((MODULES / "cursor").iterdir()):
        m = json.loads((mdir / "module.json").read_text(encoding="utf-8"))
        if not m["set"].startswith("caramos-"):
            continue
        out = mdir / "preview"
        out.mkdir(parents=True, exist_ok=True)
        for name in POINTERS:
            w, h, rgba = xcursor_rgba(PACKS / "icons" / m["set"] / "cursors" / name)
            pb = pixbuf.new_from_bytes(glib.Bytes.new(rgba), 0, True, 8, w, h, w * 4)  # 0: GdkPixbuf.Colorspace.RGB
            pb.savev(str(out / f"{name}.png"), "png", [], [])
            made += 1
    return made


def main():
    import gi
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    if not (PACKS / "icons").is_dir():
        sys.exit(f"no packs in {PACKS}: run make packs")
    print(f"{icon_previews(GdkPixbuf.Pixbuf)} icon pictures, {cursor_previews(GdkPixbuf.Pixbuf, GLib)} pointers")


if __name__ == "__main__":
    main()
