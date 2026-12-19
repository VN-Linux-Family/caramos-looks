#!/usr/bin/env python3
"""tools/qa/report.py OUT [PRESET...]: the bar rows of docs/acceptance.md, checked on what tools/qa/run.sh measured.

For each look in OUT (or those named): the lit patches of each edition, the same patch once (two things pointed at
in one button light the same patch), each checked against the rules of its bar (B1-B7 of docs/acceptance.md), and
Cinnamon's and Xfce's patches side by side (P1): paired in order from each end of a bar, the nearest in its middle;
a patch on one edition only is a WARN line, for an eye to tell an app's tray icon on one machine from a missing item.
Writes OUT/PRESET/report.md and OUT/PRESET/sheet.png (each patch at 3x: Cinnamon left, Xfce right), and prints the
FAIL lines. Exit status 1 when a rule fails.
"""
import json
import pathlib
import sys

from PIL import Image, ImageDraw

TOL = 1          # px: heights, insets, paddings (docs/acceptance.md)
TOL_R = 2.0      # px: the corner radius as measure.py estimates it (Cinnamon's edges read 2 px rounder than GTK's)
TOL_FILL = 10    # a colour channel, 0-255
EDGE_MIN = 2     # px: no patch nearer the screen's edge


def patches(path):
    """[(edge, m)] of one edition, the same patch once, along each edge in order."""
    out, seen = [], set()
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        d = json.loads(line)
        m = d["m"]
        if not m or m["w"] < 6 or m["h"] < 6:  # nothing lit, or the icon alone changed (a start logo turning)
            continue
        key = (d["edge"], tuple(m["patch"]))
        if key in seen:
            continue
        seen.add(key)
        out.append((d["edge"], dict(m, edge=d["edge"], band=d["band"])))
    return sorted(out, key=lambda e: (e[0], e[1]["patch"][1] if e[0] == "left" else e[1]["patch"][0]))


def along(m):
    """(start, end) of a patch along its bar."""
    p = m["patch"]
    return (p[1], p[3]) if m["edge"] == "left" else (p[0], p[2])


def plate(m, edge):
    """The tile behind an app's icon (docs/design-system.md, mục 3, "Nhóm có chiều cao khác"): about square, round an
    icon that fills 18 px or more (an app's 24 px icon fills 18-21 px of it; a tray icon's 16 px less, a line of words
    less across), or off the middle of its bar as tiles were drawn until 20/12 (room for the running app's mark on
    one side)."""
    if abs(m["inset_top"] - m["inset_bottom"]) >= 3 and edge != "left":
        return True
    if "content" not in m:
        return False
    cx0, cy0, cx1, cy1 = m["content"]
    long_, short = max(m["w"], m["h"]), min(m["w"], m["h"])
    return max(cx1 - cx0, cy1 - cy0) >= 18 and long_ <= 1.6 * short


def band(preset, edition):
    """(edge, top, bottom): on the taskbar's edge, the px of its panel's band outside the bar one sees, on the bar's
    two long sides. Cinnamon's panel of blocks apart (Hyprland, macOS's dock) holds "Cách mép màn hình" on the
    screen's side and the blocks' inner margin (blocks_env INNER) on the other; Xfce's at the bottom (the Hyprland
    look's islands, engine.island_geometry) the screen's side only: its islands start at the panel's top. A joined
    bar's are the same on both sides. Other bars (the top bar) none."""
    look = pathlib.Path(__file__).resolve().parents[2] / "look"
    try:
        tb = json.loads((look / "presets" / f"{preset}.json").read_text())["modules"]["taskbar"]
        opts = json.loads((look / "modules" / "taskbar" / "blocks" / "module.json").read_text())["options"]
    except (OSError, KeyError, ValueError):
        return None, 0, 0
    o = {x["key"]: x.get("default") for x in opts}
    o.update(tb)
    edge = o.get("position") or "bottom"
    if tb.get("use") != "blocks" or o.get("joined") or not int(o.get("float") or 0):
        return edge, 0, 0
    inner, fl = min(4, max(1, int(o.get("pad") or 8) - 4)), int(o["float"])
    if edition != "cinnamon":
        return (edge, 0, fl) if edge == "bottom" else (edge, 0, 0)
    return (edge, fl, inner) if edge == "top" else (edge, inner, fl)


def dot(m):
    """A workspace's dot (or number) lit by the pointer: the dot itself, no patch round it (docs/acceptance.md, B20)."""
    return max(m["w"], m["h"]) <= 20 and "pad_left" not in m


def mode(values):
    values = sorted(values)
    return max(set(values), key=values.count)


def bar_rules(items, size, shift=(None, 0, 0)):
    """FAIL lines of one edition's bar: B1 height, B2 inset, B3 radius, B4 left = right padding, B5 top = bottom
    padding, B6 off the screen's edge, B7 even gaps between patches side by side. Two groups have a shape of their own
    (docs/design-system.md, mục 3, "Nhóm có chiều cao khác"), each checked on its own:
    - the apps' tiles (plate(), in the middle three fifths of the bar): as tall as each other, their own corners, in
      the middle of the bar (B2: the app's icon sits in the middle of its tile, and the tile in the middle of the bar);
      their icons are the apps' own drawings, off their middle at times, so no B4 and B5 for them;
    - the Start button alone at the bar's start, lit as a circle round its picture (the CaramOS look)."""
    fails = []
    for edge in sorted({m["edge"] for m in items}):
        screen = size[1] if edge == "left" else size[0]  # the screen's length along this bar
        # insets from the bar one sees (band()), not from the panel round it
        top, bottom = shift[1:] if edge == shift[0] else (0, 0)
        ms = [dict(m, inset_top=m["inset_top"] - top, inset_bottom=m["inset_bottom"] - bottom)
              for m in items if m["edge"] == edge and not dot(m)]
        middle = [m for m in ms if 0.2 * screen <= sum(along(m)) / 2 <= 0.8 * screen]
        tiles = [m for m in middle if plate(m, edge)]
        # with them every tile of the same size: an app whose icon fills less of it is still an app
        tiles += [m for m in middle if m not in tiles and any((m["w"], m["h"]) == (t["w"], t["h"]) for t in tiles)]
        rest = sorted((m for m in ms if m not in tiles), key=lambda m: along(m)[0])
        start = rest[:1] if rest and abs(rest[0]["w"] - rest[0]["h"]) <= 2 and along(rest[0])[1] < 0.2 * screen \
            and len(rest) > 1 else []
        groups = [g for g in ([m for m in rest if m not in start], tiles, start) if g]
        for g in groups:
            height = mode(m["h"] if edge != "left" else m["w"] for m in g)
            rmode = mode(m["radius"] for m in g)
            for m in g:
                name = f"{edge} {along(m)[0]}-{along(m)[1]}"
                across = m["h"] if edge != "left" else m["w"]
                if abs(across - height) > TOL:
                    fails.append(f"B1 {name}: {across} px across the bar, the others {height}")
                if abs(m["radius"] - rmode) > TOL_R:
                    fails.append(f"B3 {name}: corner ~{m['radius']} px, the others ~{rmode}")
                s, e = along(m)
                if s < EDGE_MIN or e > screen - EDGE_MIN:
                    fails.append(f"B6 {name}: touches the screen's edge")
                if abs(m["inset_top"] - m["inset_bottom"]) > TOL and edge != "left":
                    fails.append(f"B2 {name}: {m['inset_top']} px from the bar's top, {m['inset_bottom']} from its bottom")
                if g is tiles:
                    continue
                if "pad_left" in m:
                    if abs(m["pad_left"] - m["pad_right"]) > TOL:
                        fails.append(f"B4 {name}: padding {m['pad_left']} px left, {m['pad_right']} right")
                    if abs(m["pad_top"] - m["pad_bottom"]) > TOL + 2:  # the descent of g, p, y: 2 px more
                        fails.append(f"B5 {name}: padding {m['pad_top']} px top, {m['pad_bottom']} bottom")
            # B7: in each run of patches side by side (less than 12 px apart), every two as far apart as the others
            g = sorted(g, key=lambda m: along(m)[0])
            runs, run = [], []
            for a, b in zip(g, g[1:]):
                x = along(b)[0] - along(a)[1]
                if x < 12:
                    run.append((x, a, b))
                elif run:
                    runs.append(run)
                    run = []
            runs.append(run)
            for run in runs:
                if len(run) < 2:
                    continue
                gmode = mode(x for x, _a, _b in run)
                for x, a, b in run:
                    if abs(x - gmode) > TOL:
                        fails.append(f"B7 {edge} {along(a)[1]}-{along(b)[0]}: {x} px between two patches, the others {gmode}")
    return fails


def nearest(m, others):
    mid = sum(along(m)) / 2
    cands = [o for o in others if o["edge"] == m["edge"]]
    if not cands:
        return None
    o = min(cands, key=lambda o: abs(sum(along(o)) / 2 - mid))
    return o if abs(sum(along(o)) / 2 - mid) <= 40 else None


def runs(items, screen):
    """{(edge, part): patches}: a bar's patches by where they sit along it, in its first third ("start", in order from
    the screen's edge), its middle, or its last third ("end", in order from the other edge). The two editions' items
    pair up in that order from each end: a tray with one icon more on one machine moves the rest of that end, not
    what each is paired with."""
    out = {}
    for m in items:
        length = screen[0] if m["edge"] in ("top", "bottom") else screen[1]
        mid = sum(along(m)) / 2
        part = "start" if mid < length / 3 else "end" if mid > 2 * length / 3 else "middle"
        out.setdefault((m["edge"], part), []).append(m)
    for (_edge, part), ms in out.items():
        ms.sort(key=lambda m: along(m)[0], reverse=part == "end")
    return out


def span(m):
    s, e = along(m)
    return e - s


def common(a, b):
    """How long two patches are side by side along their bar, in px."""
    return max(0, min(along(a)[1], along(b)[1]) - max(along(a)[0], along(b)[0]))


def content_len(m):
    c = m.get("content")
    if not c:
        return None
    return c[2] - c[0] if m["edge"] in ("top", "bottom") else c[3] - c[1]


def chan(a, b):
    a, b = a.lstrip("#"), b.lstrip("#")
    return max(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) for i in (0, 2, 4))


def parity(cin, xfc, screen=(1280, 800)):
    """P1 lines: what differs between the two editions' patches, paired at the same place first, then in order from each
    end of a bar (runs()), the nearest in its middle. A width differs only with the same content: Vietnamese on one machine and English on the
    other is no fault, the paddings are compared then. -> (fails, warns, pairs): warns, a patch on one edition only
    (an eye tells a tray icon of an app running on one machine from a missing item)."""
    fails, warns, pairs = [], [], []
    rc, rx = runs(cin, screen), runs(xfc, screen)
    for key in sorted(set(rc) | set(rx), key=str):
        mc, mx = rc.get(key, []), rx.get(key, [])
        if key[1] == "middle":
            used, matched = set(), []
            for m in mc:
                o = nearest(m, [x for x in mx if id(x) not in used])
                if o is not None:
                    used.add(id(o))
                matched.append((m, o))
            matched += [(None, o) for o in mx if id(o) not in used]
        else:
            # Those at the same place on both first (most of the shorter one's length in common), then the others in
            # order from the end: a patch the measuring missed on one machine does not move the rest.
            matched, used = [], set()
            for m in mc:
                free = [x for x in mx if id(x) not in used]
                best = max(free, key=lambda x: common(m, x), default=None)
                if best is not None and common(m, best) >= 0.6 * min(span(m), span(best)):
                    used |= {id(m), id(best)}
                    matched.append((m, best))
            lc, lx = [m for m in mc if id(m) not in used], [x for x in mx if id(x) not in used]
            matched += [(lc[i] if i < len(lc) else None, lx[i] if i < len(lx) else None)
                        for i in range(max(len(lc), len(lx)))]
        for m, o in matched:
            pairs.append((m, o))
            if o is None or m is None:
                one, ed = (m, "Cinnamon") if o is None else (o, "Xfce")
                warns.append(f"P1 {one['edge']} {along(one)[0]}-{along(one)[1]}: lit on {ed} only")
                continue
            name = f"{m['edge']} {along(m)[0]}-{along(m)[1]}"
            same = content_len(m) is not None and content_len(o) is not None and abs(content_len(m) - content_len(o)) <= 2
            for k, tol in (("w", TOL), ("h", TOL), ("pad_left", TOL), ("pad_right", TOL), ("radius", TOL_R)):
                if k == "w" and not same:
                    continue
                if k in m and k in o and abs(m[k] - o[k]) > tol:
                    fails.append(f"P1 {name}: {k} {m[k]} on Cinnamon, {o[k]} on Xfce")
            # where it is on the screen, not in its panel: the two panels need not be as thick (Cinnamon's holds the
            # gap under floating blocks). Across the bar always; along it when the content is the same (words of
            # another length shift what comes before them).
            vert = m["edge"] == "left"
            for k, i in ((("left", 0), ("right", 2)) if vert else (("top", 1), ("bottom", 3))):
                if abs(m["patch"][i] - o["patch"][i]) > TOL:
                    fails.append(f"P1 {name}: {k} at {m['patch'][i]} on Cinnamon, {o['patch'][i]} on Xfce")
            if same and abs(along(m)[0] - along(o)[0]) > TOL + 1:
                fails.append(f"P1 {name}: starts at {along(m)[0]} on Cinnamon, {along(o)[0]} on Xfce")
            if chan(m["fill"], o["fill"]) > TOL_FILL:
                fails.append(f"P1 {name}: patch colour {m['fill']} on Cinnamon, {o['fill']} on Xfce")
    return fails, warns, pairs


def crop(path, m, pad=10, scale=3):
    im = Image.open(path).convert("RGB")
    x0, y0, x1, y1 = m["patch"]
    box = (max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))
    c = im.crop(box)
    return c.resize((c.width * scale, c.height * scale), Image.NEAREST)


def sheet(d, pairs, out):
    """Each pair of patches: Cinnamon's crop on the left, Xfce's on the right, at 3x, the hover pictures."""
    rows = []
    for m, o in pairs:
        cells = []
        for ed, x in (("cinnamon", m), ("xfce", o)):
            cells.append(crop(d / ed / x["shot"], x) if x else Image.new("RGB", (60, 60), "#ff00ff"))
        rows.append(cells)
    if not rows:
        return
    w = max(c[0].width for c in rows) + max(c[1].width for c in rows) + 12
    h = sum(max(c[0].height, c[1].height) + 6 for c in rows)
    img = Image.new("RGB", (w, h), "#808080")
    y, left = 0, max(c[0].width for c in rows) + 12
    for a, b in rows:
        img.paste(a, (0, y))
        img.paste(b, (left, y))
        y += max(a.height, b.height) + 6
    img.save(out)


def main(argv):
    out = pathlib.Path(argv[1])
    presets = argv[2:] or sorted(p.name for p in out.iterdir() if p.is_dir())
    failed = False
    for preset in presets:
        d = out / preset
        eds = {}
        for ed in ("cinnamon", "xfce"):
            items = []
            mj = d / ed / "m.jsonl"
            if mj.exists():
                shots = {}
                for line in mj.read_text().splitlines():
                    j = json.loads(line)
                    if j["m"]:
                        shots.setdefault(tuple(j["m"]["patch"]), f"h-{j['edge']}-{j['n']}.png")
                for _e, m in patches(mj):
                    m["shot"] = shots[tuple(m["patch"])]
                    items.append(m)
            bars = (d / ed / "bars.txt").read_text().split() if (d / ed / "bars.txt").exists() else []
            screen = int(bars[1]) if len(bars) > 2 else 1280
            size = (screen, int(bars[2]) if len(bars) > 2 else 800)
            eds[ed] = (items, bar_rules(items, size, band(preset, ed)))
        lines = [f"# {preset}", ""]
        for ed, (items, fails) in eds.items():
            lines += [f"## {ed}: {len(items)} patches", ""]
            lines += ["| bar | box | w x h | inset | radius | padding L/R/T/B | colour |", "|---|---|---|---|---|---|---|"]
            for m in items:
                pads = "/".join(str(m.get(k, "-")) for k in ("pad_left", "pad_right", "pad_top", "pad_bottom"))
                lines.append(f"| {m['edge']} | {m['patch']} | {m['w']} x {m['h']} | {m['inset_top']}/{m['inset_bottom']}"
                             f" | ~{m['radius']} | {pads} | {m['fill']} |")
            lines += [""] + [f"- FAIL {f}" for f in fails] + [""]
        pfails, pwarns, pairs = (parity(eds["cinnamon"][0], eds["xfce"][0], size) if all(eds[e][0] for e in eds)
                                 else ([], [], []))
        lines += ["## Cinnamon / Xfce", ""] + [f"- FAIL {f}" for f in pfails] + [f"- WARN {w}" for w in pwarns] + [""]
        (d / "report.md").write_text("\n".join(lines), encoding="utf-8")
        sheet(d, pairs, d / "sheet.png")
        allf = [f"{ed}: {f}" for ed in eds for f in eds[ed][1]] + pfails
        failed |= bool(allf)
        print(f"== {preset}: {len(allf)} FAIL, {len(pwarns)} WARN")
        for f in allf:
            print("  ", f)
        for w in pwarns:
            print("   WARN", w)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
