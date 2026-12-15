#!/usr/bin/python3
"""Build the icon packs, cursors and window themes the looks use: python3 tools/packs.py [OUT] (default dist/packs).

Each catalog/<id>.json names a fork in VN-Linux-Family (branch caramos, logos already removed there) and the
commit to build. The source comes as a tarball of that commit (cached in ~/.cache/caramos-looks); nothing in it is
run, files are only copied. Output: OUT/icons/<name> (icon packs and cursors) and OUT/themes/<name>, every name
starting with caramos- so a pack the user installed under its own name is never touched. The build ends with the
same logo check as tools/strip_logos.py and fails if anything is left.
"""
import json
import os
import pathlib
import re
import shutil
import sys
import tarfile
import urllib.request

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import strip_logos  # noqa: E402

CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME", pathlib.Path.home() / ".cache")) / "caramos-looks"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "packs"
WORK = OUT.parent / "packs-src"
INHERITS = "hicolor,Tela-circle-light"  # what a pack does not draw comes from CaramOS's own icons


def catalog():
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "catalog").glob("*.json"))]


def fetch(entry):
    """The fork at the pinned commit, unpacked -> its folder."""
    repo = entry["fork"].split("/")[1]
    tgz = CACHE / f"{repo}-{entry['commit']}.tar.gz"
    if not tgz.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        url = f"https://codeload.github.com/{entry['fork']}/tar.gz/{entry['commit']}"
        part = tgz.with_suffix(".part")
        with urllib.request.urlopen(url, timeout=120) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        part.rename(tgz)
    dst = WORK / entry["id"]
    with tarfile.open(tgz) as t:
        t.extractall(dst, filter="data")
    return next(dst.iterdir())


# ---------------------------------------------------------------- helpers

def merge(src, dst):
    """cp -rT: later sources replace files and links already copied."""
    if not src.is_dir():
        return
    for p in sorted(src.rglob("*")):
        target = dst / p.relative_to(src)
        if p.is_dir() and not p.is_symlink():
            target.mkdir(parents=True, exist_ok=True)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.is_symlink() or target.exists():
            target.unlink()
        if p.is_symlink():
            target.symlink_to(os.readlink(p))
        else:
            shutil.copy2(p, target)


def recolor(paths, old, new):
    for p in paths:
        if p.is_file() and not p.is_symlink() and p.suffix == ".svg":
            s = p.read_text(encoding="utf-8", errors="replace")
            if old in s:
                p.write_text(s.replace(old, new), encoding="utf-8")


def index_theme(path, name, inherits):
    s = path.read_text(encoding="utf-8")
    s = re.sub(r"(?m)^Name=.*$", f"Name={name}", s, count=1)
    s = re.sub(r"(?m)^Inherits=.*$", f"Inherits={inherits}", s, count=1)
    path.write_text(s, encoding="utf-8")


def drop_broken_links(root):
    for p in sorted(root.rglob("*")):
        if p.is_symlink() and not p.exists():
            p.unlink()


def link_rest(base, dst):
    """Link every icon folder the variant does not carry to the base pack, as MacTahoe's install.sh does: GTK looks
    through one theme's own folders before the inherited ones."""
    for cat in sorted(p for p in base.iterdir() if p.is_dir()):
        for size in sorted(p for p in cat.iterdir() if p.is_dir()):
            t = dst / cat.name / size.name
            if not t.exists() and not t.is_symlink():
                t.parent.mkdir(parents=True, exist_ok=True)
                t.symlink_to(pathlib.Path("..", "..", base.name, cat.name, size.name))
    shutil.copy2(base / "index.theme", dst / "index.theme")


def own_folder(d):
    """Replace a linked folder by a real one whose files link to the shared ones, so one file in it can differ."""
    if d.is_symlink():
        shared = d.resolve()
        d.unlink()
        d.mkdir()
        for f in shared.iterdir():
            (d / f.name).symlink_to(os.path.relpath(f, d))


def cursors(src, name, label):
    dst = OUT / "icons" / name
    merge(src / "cursors" / "dist", dst)
    index_theme(dst / "index.theme", label, "hicolor")
    return [dst]


# ---------------------------------------------------------------- recipes

def fluent_icons(src):
    made = []
    for dark in (False, True):
        dst = OUT / "icons" / ("caramos-fluent-dark" if dark else "caramos-fluent")
        for d in ("16", "22", "24", "32", "256", "scalable", "symbolic"):
            merge(src / "src" / d, dst / d)
            merge(src / "links" / d, dst / d)
        if not dark:  # light taskbar: dark tray icons, as Fluent's "-light" variant does
            for sz in ("16", "22", "24"):
                recolor((dst / sz / "panel").rglob("*.svg"), "#dedede", "#363636")
        else:  # Fluent's own "-dark" recipe (install.sh, build_shared_dark_base): light symbols for dark menus
            dirs = ["22/categories", "32/devices", "32/status"] + [f"{sz}/actions" for sz in ("16", "22", "24", "32")]
            dirs += [f"{sz}/{c}" for sz in ("16", "22", "24") for c in ("places", "devices")]
            dirs += [f"symbolic/{c}" for c in ("actions", "apps", "categories", "devices", "emblems", "emotes",
                                               "mimetypes", "places", "status")]
            for d in dirs:
                recolor((dst / d).glob("*.svg"), "#363636", "#dedede")
        shutil.copy2(src / "src" / "index.theme", dst / "index.theme")
        (dst / "index.theme").write_text((dst / "index.theme").read_text().replace("%NAME%", "Fluent"))
        index_theme(dst / "index.theme", "Fluent Dark (CaramOS)" if dark else "Fluent (CaramOS)", INHERITS)
        shutil.copy2(src / "COPYING", dst / "COPYING")
        # The CaramOS logo as SVG: hicolor's 24 px PNG would come first otherwise, and it is blurry.
        shutil.copy2(ROOT / "assets" / "logo" / "khe-color.svg", dst / "scalable" / "apps" / "caramos-logo.svg")
        drop_broken_links(dst)  # upstream links to a search.svg it does not draw
        made.append(dst)
    return made + cursors(src, "caramos-fluent-cursors", "Fluent Cursors (CaramOS)")


# The Settings app (Cinnamon's preferences-desktop, Xfce's org.xfce.settings.manager): MacTahoe draws it as a blue
# tile with three sliders from 32 px up (preferences/32), but below that its lookup lands on other drawings: a bare
# slider glyph at 16 px, the grey macOS gear tile at 24 px (its 60 fine teeth blur into a grey blot), and on Xfce the
# thin outline gear of "configure" at 16 and 24 px. The bar and the menu show it at 16-32 px. So the same blue tile,
# drawn again for each small size on whole pixels: thicker sliders, solid knobs, MacTahoe's own gradient and corners.
SETTINGS_NAMES = ("preferences-desktop", "org.xfce.settings.manager", "xfce4-settings-manager", "cinnamon-settings")
SETTINGS_SIZES = {16: (1, 1.5), 22: (1, 2.0), 24: (2, 2.25), 32: (2, 3.0)}  # px: (slider thickness, knob radius)
# The gear symbols of Settings (Control Center buttons, Xfce's menus): MacTahoe's own clear six-tooth gear
# (categories/symbolic) instead of the thin many-tooth one, which is a grey ring at 16 px, and of a switch or a gear
# with a play sign.
SETTINGS_SYMBOLS = ("apps/symbolic/preferences-system-symbolic", "apps/22/preferences-system-symbolic",
                    "emblems/symbolic/emblem-system-symbolic", "emblems/16/emblem-system-symbolic")
SETTINGS_GEAR = "categories/symbolic/preferences-system-symbolic.svg"


def settings_tile(px):
    """MacTahoe's blue Settings tile, drawn for px px."""
    t, r = SETTINGS_SIZES[px]
    pad = px / 16  # MacTahoe's own margin: a 28 px tile in 32
    side = px - 2 * pad

    def snap(v):  # the centre of a line t px thick on whole pixels
        return round(v) if t % 2 == 0 else int(v) + 0.5

    rows = [snap(pad + side * f) for f in (0.29, 0.5, 0.71)]
    x0, x1 = pad + side * 0.24, pad + side * 0.76
    knobs = (x0 + (x1 - x0) * 0.72, x0 + (x1 - x0) * 0.28, x0 + (x1 - x0) * 0.72)  # as MacTahoe: right, left, right
    parts = [f'<rect x="{pad:g}" y="{pad:g}" width="{side:g}" height="{side:g}" rx="{side / 4:g}" fill="url(#a)"/>']
    for y, kx in zip(rows, knobs):
        parts.append(f'<path d="M{x0:g} {y:g}H{x1:g}" stroke="#fff" stroke-width="{t}" stroke-linecap="round"/>')
        parts.append(f'<circle cx="{kx:.2f}" cy="{y:g}" r="{r:g}" fill="#fff"/>')
        if r >= 3:  # big enough for MacTahoe's hollow knob
            parts.append(f'<circle cx="{kx:.2f}" cy="{y:g}" r="{r / 2.5:.2f}" fill="#4287f4"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{px}" height="{px}" viewBox="0 0 {px} {px}">'
            '<defs><linearGradient id="a" x1="0" x2="0" y1="1" y2="0"><stop offset="0" stop-color="#3377f4"/>'
            '<stop offset="1" stop-color="#5194f5"/></linearGradient></defs>' + "".join(parts) + "</svg>\n")


def settings_icons(base):
    """The Settings icons of the MacTahoe pack, before its light and dark variants are made from it."""
    index = base / "index.theme"
    text = index.read_text(encoding="utf-8")
    if "[apps/24]" not in text:  # MacTahoe has no 24 px app folder: the grey gear tile came from apps/scalable
        text = re.sub(r"(?m)^(Directories=.*?)apps/22,", r"\1apps/22,apps/24,", text, count=1)
        text = text.replace("[apps/32]", "[apps/24]\nSize=24\nContext=Applications\nType=Fixed\n\n[apps/32]", 1)
        index.write_text(text, encoding="utf-8")
    for px in SETTINGS_SIZES:
        d = base / "apps" / str(px)
        d.mkdir(exist_ok=True)
        own = d / f"{SETTINGS_NAMES[0]}.svg"
        if own.is_symlink() or own.exists():
            own.unlink()
        own.write_text(settings_tile(px), encoding="utf-8")
        for name in SETTINGS_NAMES[1:]:
            link = d / f"{name}.svg"
            if link.is_symlink() or link.exists():
                link.unlink()
            link.symlink_to(own.name)
    for d in ("actions/16", "actions/22", "actions/24"):  # Xfce's name as "configure": the same size, found first
        for name in SETTINGS_NAMES:
            (base / d / f"{name}.svg").unlink(missing_ok=True)
    for name in SETTINGS_NAMES:  # from 33 px up: MacTahoe's own tile, which apps/scalable gave as the grey gear
        for d in ("apps/scalable", "preferences/32"):
            if d == "preferences/32" and name == SETTINGS_NAMES[0]:
                continue  # the tile itself
            f = base / d / f"{name}.svg"
            if f.is_symlink() or f.exists():
                f.unlink()
            f.symlink_to(os.path.relpath(base / "preferences/32/preferences-desktop.svg", f.parent)
                         if d == "apps/scalable" else "preferences-desktop.svg")
    for sym in SETTINGS_SYMBOLS:
        f = base / f"{sym}.svg"
        if f.is_symlink() or f.exists():
            f.unlink()
        f.symlink_to(os.path.relpath(base / SETTINGS_GEAR, f.parent))


def mactahoe_icons(src):
    import build  # squircle_svg: the logo as a macOS app icon
    base = OUT / "icons" / "caramos-mactahoe"
    base.mkdir(parents=True, exist_ok=True)
    for d in ("actions", "animations", "apps", "categories", "devices", "emotes", "emblems", "mimes", "places", "preferences"):
        merge(src / "src" / d, base / d)
    for d in ("16", "22", "24", "32", "symbolic"):
        merge(src / "src" / "status" / d, base / "status" / d)
    for p in (base / "places" / "scalable").glob("user-trash*-dark.svg"):
        p.unlink()
    for d in ("actions", "apps", "categories", "devices", "emotes", "emblems", "mimes", "places", "status", "preferences"):
        merge(src / "links" / d, base / d)
    shutil.copy2(src / "src" / "index.theme", base / "index.theme")
    index_theme(base / "index.theme", "MacTahoe (CaramOS)", INHERITS)
    shutil.copy2(src / "COPYING", base / "COPYING")
    drop_broken_links(base)
    settings_icons(base)

    # MacTahoe's own "-light" variant: dark status icons for a light top bar, the rest from the base pack.
    light = OUT / "icons" / "caramos-mactahoe-light"
    for sz in ("16", "22", "24", "32"):
        shutil.copytree(base / "status" / sz, light / "status" / sz, symlinks=True)
        recolor((light / "status" / sz).glob("*.svg"), "#f2f2f2", "#363636")
    link_rest(base, light)
    drop_broken_links(light)
    index_theme(light / "index.theme", "MacTahoe Light (CaramOS)", INHERITS)

    # And "-dark": light action, device and place symbols for dark menus.
    dark = OUT / "icons" / "caramos-mactahoe-dark"
    dirs = [f"{c}/{sz}" for c in ("actions", "devices", "places") for sz in ("16", "22", "24")]
    dirs += [f"apps/{sz}" for sz in ("16", "22", "32")] + ["categories/22", "actions/32", "devices/32"]
    dirs += [f"{c}/symbolic" for c in ("actions", "apps", "categories", "emblems", "devices", "mimes", "places", "status")]
    for d in dirs:
        if (base / d).is_dir():
            shutil.copytree(base / d, dark / d, symlinks=True)
            recolor((dark / d).glob("*.svg"), "#363636", "#dedede")
    link_rest(base, dark)
    drop_broken_links(dark)
    index_theme(dark / "index.theme", "MacTahoe Dark (CaramOS)", INHERITS)

    # Every app icon in this pack is a rounded square, so the CaramOS logo sits on one too.
    for pack, png in ((base, "mac-light-1.png"), (light, "mac-light-1.png"), (dark, "mac-dark-1.png")):
        d = pack / "apps" / "scalable"
        own_folder(d)
        logo = d / "caramos-logo.svg"
        if logo.is_symlink() or logo.exists():
            logo.unlink()
        logo.write_text(build.squircle_svg(ROOT / "assets" / "start-src" / png))
    return [base, light, dark] + cursors(src, "caramos-mactahoe-cursors", "MacTahoe Cursors (CaramOS)")


def mactahoe_gtk(src):
    made = []
    for variant in ("Light", "Dark"):
        tmp = WORK / f"mactahoe-{variant}"
        with tarfile.open(src / "release" / f"MacTahoe-{variant}.tar.xz") as t:
            t.extractall(tmp, filter="data")
        dst = OUT / "themes" / f"caramos-mactahoe-{variant.lower()}"
        shutil.move(str(tmp / f"MacTahoe-{variant}"), dst)
        for d in ("gnome-shell", "unity", "plank"):  # GNOME Shell's part carries the Apple logo; Cinnamon needs none
            shutil.rmtree(dst / d, ignore_errors=True)
        index = dst / "index.theme"
        index.write_text(re.sub(r"(?m)^Name=.*$", f"Name=MacTahoe {variant} (CaramOS)", index.read_text(), count=1))
        # Menus fully opaque: the windows/mactahoe module draws them with this copy (St has no backdrop blur).
        menu = dst / "cinnamon" / "assets" / "menu.svg"
        t = menu.read_text(encoding="utf-8")
        hits = re.findall(r'opacity="0?\.95"', t)
        if len(hits) != 1:
            sys.exit(f"{menu}: expected one opacity=.95, found {len(hits)}")
        (menu.parent / "caramos-menu.svg").write_text(re.sub(r'opacity="0?\.95"', 'opacity="1"', t), encoding="utf-8")
        shutil.copy2(src / "COPYING", dst / "COPYING")
        made.append(dst)
    return made


def fluent_gtk(src_root):
    src = src_root / "src"
    made = []
    for dark in (False, True):
        D = "-Dark" if dark else ""
        dst = OUT / "themes" / ("caramos-fluent-round-dark" if dark else "caramos-fluent-round-light")
        g2 = dst / "gtk-2.0"
        g2.mkdir(parents=True)
        for f in ("apps.rc", "hacks.rc", "main.rc"):
            shutil.copy2(src / "gtk-2.0" / "common" / f, g2 / f)
        merge(src / "gtk-2.0" / "assets-folder" / f"assets{D}", g2 / "assets")
        shutil.copy2(src / "gtk-2.0" / f"gtkrc{D}", g2 / "gtkrc")
        for v in ("3.0", "4.0"):
            g = dst / f"gtk-{v}"
            merge(src / "gtk" / "assets", g / "assets")
            merge(src / "gtk" / "scalable", g / "assets" / "scalable")
            shutil.copy2(src / "gtk" / v / ("gtk-Dark.css" if dark else "gtk-Light.css"), g / "gtk.css")
            shutil.copy2(src / "gtk" / v / "gtk-Dark.css", g / "gtk-dark.css")
        c = dst / "cinnamon"
        merge(src / "cinnamon" / "common-assets", c / "assets")
        for svg in (src / "cinnamon" / f"assets{D}").glob("*.svg"):
            shutil.copy2(svg, c / "assets" / svg.name)
        shutil.copy2(src / "cinnamon" / ("cinnamon-Dark.css" if dark else "cinnamon-Light.css"), c / "cinnamon.css")
        shutil.copy2(src / "cinnamon" / ("thumbnail-Dark.png" if dark else "thumbnail-Light.png"), c / "thumbnail.png")
        m = dst / "metacity-1"
        m.mkdir()
        shutil.copy2(src / "metacity-1" / ("metacity-theme-2-Dark.xml" if dark else "metacity-theme-2-Light.xml"),
                     m / "metacity-theme-2.xml")
        shutil.copy2(src / "metacity-1" / "metacity-theme-3-round.xml", m / "metacity-theme-3.xml")
        merge(src / "metacity-1" / "assets-round", m / "assets")
        shutil.copy2(src / "metacity-1" / ("thumbnail-Dark.png" if dark else "thumbnail.png"), m / "thumbnail.png")
        (m / "metacity-theme-1.xml").symlink_to("metacity-theme-2.xml")
        # The window frames on Xfce: round buttons, as install.sh copies them for a light or dark theme.
        x = dst / "xfwm4"
        x.mkdir()
        for png in (src / "xfwm4" / ("assets-Dark" if dark else "assets-Light")).glob("*.png"):
            shutil.copy2(png, x / png.name)
        shutil.copy2(src / "xfwm4" / ("themerc" if dark else "themerc-Light"), x / "themerc")
        name = dst.name
        (dst / "index.theme").write_text(
            f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName=Fluent{' Dark' if dark else ''} (CaramOS)\nEncoding=UTF-8\n\n"
            f"[X-GNOME-Metatheme]\nGtkTheme={name}\nMetacityTheme={name}\n"
            f"IconTheme=caramos-fluent{'-dark' if dark else ''}\nCursorTheme=caramos-fluent-cursors\n")
        shutil.copy2(src_root / "COPYING", dst / "COPYING")
        # Fluent hides Nemo's whole desktop window (GNOME has none): the desktop icons would vanish on Cinnamon.
        for css in dst.glob("gtk-*/*.css"):
            css.write_text(re.sub(r"\.nemo-desktop-window \{\s*opacity: 0;\s*\}\n?", "", css.read_text()))
        made.append(dst)
    return made


RECIPES = {"fluent_icons": fluent_icons, "mactahoe_icons": mactahoe_icons, "mactahoe_gtk": mactahoe_gtk,
           "fluent_gtk": fluent_gtk}


# ---------------------------------------------------------------- check

# Names a menu, an About box or System Info asks for the system's own logo: the CaramOS logo of each pack.
OWN_LOGO_NAMES = ("start-here", "distributor-logo")


def khe_as_system_logo(pack):
    """start-here and distributor-logo show the pack's own CaramOS logo (the forks dropped the Apple and Windows ones,
    and the menus took another pack's then)."""
    for logo in pack.rglob("caramos-logo.svg"):
        for name in OWN_LOGO_NAMES:
            link = logo.parent / f"{name}.svg"
            if link.is_symlink() or link.exists():
                link.unlink()
            link.symlink_to("caramos-logo.svg")


CREDITS = """{name} is built by caramos-looks (tools/packs.py, https://github.com/VN-Linux-Family/caramos-looks)
from {title} by {author}, licence {license}:

  upstream  {upstream}
  fork      https://github.com/{fork} (branch caramos)
  commit    {commit}

What CaramOS changed: {changes}. The licence above still applies: {licence_file}, next to this file.
"""
CHANGES = {
    "icons": "the logos of other systems are removed, the CaramOS logo is the system logo (start-here, "
             "distributor-logo), and the folder and theme names start with caramos-",
    "cursors": "the folder and theme names start with caramos-",
    "themes": "the GNOME Shell, Unity and Plank parts are left out, and the folder and theme names start with caramos-",
}
# What one recipe changed besides: said in the CREDITS of that pack's icon sets.
RECIPE_CHANGES = {
    "mactahoe_icons": "the Settings icon is drawn again for 16 to 32 px after MacTahoe's own blue tile "
                      "(preferences-desktop), and the gear symbols of Settings are MacTahoe's own six-tooth gear",
}
LICENCE_FILES = ("COPYING", "LICENSE", "LICENSE.md")


def credits(made, entry, src):
    """CREDITS in every pack, and the fork's licence text where the recipe did not copy it (variants, cursors)."""
    licence = next(src / n for n in LICENCE_FILES if (src / n).is_file())
    for d in made:
        if not any((d / n).exists() for n in LICENCE_FILES):
            shutil.copy2(licence, d / licence.name)
        kind = "cursors" if d.name.endswith("-cursors") else entry["kind"]
        changes = CHANGES[kind]
        if kind == "icons" and entry["recipe"] in RECIPE_CHANGES:
            changes += "; " + RECIPE_CHANGES[entry["recipe"]]
        (d / "CREDITS").write_text(CREDITS.format(
            name=d.name, title=entry["name"], changes=changes, licence_file=licence.name,
            **{k: entry[k] for k in ("author", "license", "upstream", "fork", "commit")}), encoding="utf-8")


def own_logo(p):
    """A start-here or distributor-logo of ours: a link to the pack's CaramOS logo."""
    return p.stem in OWN_LOGO_NAMES and p.is_symlink() and p.readlink().name == "caramos-logo.svg"


def check(root):
    """Logo files, Apple glyphs and broken links left in the built packs, and window themes without the frames of
    one desktop (Cinnamon's metacity-1, Xfce's xfwm4) -> list of problems."""
    bad = []
    for t in sorted((root / "themes").glob("*/")) if (root / "themes").is_dir() else []:
        for frames in ("metacity-1/metacity-theme-3.xml", "xfwm4/themerc"):
            if not (t / frames).is_file():
                bad.append(f"no {frames} in themes/{t.name}")
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_symlink() and not p.exists():
            bad.append(f"broken link {rel}")
        elif own_logo(p):
            continue
        elif strip_logos.BANNED_NAME.match(p.name):
            bad.append(f"logo name {rel}")
        elif p.suffix == ".svg" and p.is_file() and not p.is_symlink() and strip_logos.APPLE_GLYPH in p.read_text(errors="replace"):
            bad.append(f"Apple glyph {rel}")
    return bad


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    if WORK.exists():
        shutil.rmtree(WORK)
    OUT.mkdir(parents=True)
    for entry in catalog():
        src = fetch(entry)
        made = RECIPES[entry["recipe"]](src)
        names = sorted(p.name for p in made)
        if names != sorted(entry["provides"]):
            sys.exit(f"{entry['id']}: made {names}, catalog says {sorted(entry['provides'])}")
        if entry["kind"] == "icons":
            for d in made:
                khe_as_system_logo(d)
        credits(made, entry, src)
        print(entry["id"], "->", ", ".join(names))
    shutil.rmtree(WORK)
    bad = check(OUT)
    if bad:
        print("\n".join(bad[:40]))
        sys.exit(f"{len(bad)} problem(s) in {OUT}")
    print(f"built {OUT}")


if __name__ == "__main__":
    main()
