#!/usr/bin/python3
"""Build the icon packs, cursors, window themes and fonts the looks use: python3 tools/packs.py [OUT] (default
dist/packs).

Each catalog/<id>.json names a fork in VN-Linux-Family (branch caramos, logos already removed there) and the
commit to build. The source comes as a tarball of that commit (cached in ~/.cache/caramos-looks); nothing in it is
run, files are only copied. Output: OUT/icons/<name> (icon packs and cursors) and OUT/themes/<name>, every name
starting with caramos- so a pack the user installed under its own name is never touched. The build ends with the
same logo check as tools/strip_logos.py and fails if anything is left.

A font (kind "fonts") comes from an Ubuntu package instead: catalog/<id>.json names the .deb in the Ubuntu archive and
its SHA-256, and the font files to take from it (OUT/fonts/<name>). Every font must have each Vietnamese letter
(fc-query), or the build fails: a letter a font lacks comes from another font and the word looks broken.
"""
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
sys.path.insert(0, str(TOOLS))
import strip_logos
import win_cursors  # noqa: E402

CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME", pathlib.Path.home() / ".cache")) / "caramos-looks"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist" / "packs"
WORK = OUT.parent / "packs-src"
INHERITS = "hicolor,Tela-circle-light"  # what a pack does not draw comes from CaramOS's own icons


def catalog():
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "catalog").glob("*.json"))]


UBUNTU = "http://archive.ubuntu.com/ubuntu/"
# Every Vietnamese letter with a mark, both cases: a font CaramOS Looks offers has each of them.
VIETNAMESE = "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ"
VIETNAMESE += VIETNAMESE.upper()


def fetch(entry):
    """The fork at the pinned commit, unpacked -> its folder."""
    if "deb" in entry:
        return fetch_deb(entry)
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


def fetch_deb(entry):
    """The Ubuntu package at the pinned version, checked against its SHA-256 and unpacked with dpkg-deb -x (nothing in
    it runs) -> its folder."""
    deb = CACHE / entry["deb"].rsplit("/", 1)[1]
    if not deb.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        part = deb.with_suffix(".part")
        with urllib.request.urlopen(UBUNTU + entry["deb"], timeout=120) as r, open(part, "wb") as f:
            shutil.copyfileobj(r, f)
        part.rename(deb)
    if hashlib.sha256(deb.read_bytes()).hexdigest() != entry["deb_sha256"]:
        deb.unlink()
        sys.exit(f"{entry['id']}: {deb.name} is not the package the catalog pins")
    dst = WORK / entry["id"]
    dst.mkdir(parents=True)
    subprocess.run(["dpkg-deb", "-x", str(deb), str(dst)], check=True)
    return dst


def font_gaps(path):
    """The Vietnamese letters the font file lacks ("" when none), or None without fc-query."""
    try:
        out = subprocess.run(["fc-query", "-f", "%{charset}\n", str(path)], capture_output=True, text=True,
                             check=True).stdout.split("\n")[0]
    except (OSError, subprocess.CalledProcessError):
        return None
    have = set()
    for part in out.split():
        a, _, b = part.partition("-")
        have.update(range(int(a, 16), int(b or a, 16) + 1))
    return "".join(c for c in VIETNAMESE if ord(c) not in have)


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
    made += cursors(src, "caramos-fluent-cursors", "Fluent Cursors (CaramOS)")
    windows = cursors(src, "caramos-windows-cursors", "Windows Cursors (CaramOS)")
    win_cursors.build(windows[0])
    return made + windows


# The Settings app (Cinnamon's preferences-desktop, Xfce's org.xfce.settings.manager) as MacTahoe's own icons draw
# it: its grey gear. MacTahoe links preferences-desktop to the detailed gear (apps/scalable/preferences-system) and has
# its own simpler gears for small sizes (apps/22/preferences.svg, preferences/32/preferences.svg, which its
# preferences-system uses there); but its lookup gave Settings other drawings below 33 px: a bare slider glyph at
# 16 px, a blue slider tile at 22 and 32 px, the detailed gear blurred into a grey blot at 24 px, and on Xfce the thin
# outline gear of "configure". So every Settings name gets MacTahoe's small gears up to 32 px (files unchanged, as
# links) and its detailed gear from 33 px up.
SETTINGS_NAMES = ("preferences-desktop", "org.xfce.settings.manager", "xfce4-settings-manager", "cinnamon-settings")
SETTINGS_SMALL = {"apps/16": "apps/22/preferences.svg", "apps/22": "apps/22/preferences.svg",
                  "apps/24": "apps/22/preferences.svg", "apps/32": "preferences/32/preferences.svg"}
SETTINGS_BIG = "apps/scalable/preferences-system.svg"


def settings_icons(base):
    """The Settings icons of the MacTahoe pack, before its light and dark variants are made from it."""
    index = base / "index.theme"
    text = index.read_text(encoding="utf-8")
    if "[apps/24]" not in text:  # MacTahoe has no 24 px app folder: the detailed gear came from apps/scalable
        text = re.sub(r"(?m)^(Directories=.*?)apps/22,", r"\1apps/22,apps/24,", text, count=1)
        text = text.replace("[apps/32]", "[apps/24]\nSize=24\nContext=Applications\nType=Fixed\n\n[apps/32]", 1)
        index.write_text(text, encoding="utf-8")

    def link(f, target):
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.is_symlink() or f.exists():
            f.unlink()
        f.symlink_to(os.path.relpath(base / target, f.parent))
    for name in SETTINGS_NAMES:
        for d, target in SETTINGS_SMALL.items():
            link(base / d / f"{name}.svg", target)
        link(base / "apps/scalable" / f"{name}.svg", SETTINGS_BIG)
        # Found before or as well as the folders above: "configure" (actions), and the blue tile, which
        # preferences/32 (32 to 256 px) would also give from 33 px up.
        for d in ("actions/16", "actions/22", "actions/24", "preferences/32"):
            f = base / d / f"{name}.svg"
            if f.is_symlink() or f.exists():
                f.unlink()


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
            f"IconTheme=caramos-fluent{'-dark' if dark else ''}\nCursorTheme=caramos-windows-cursors\n")
        shutil.copy2(src_root / "COPYING", dst / "COPYING")
        # Fluent hides Nemo's whole desktop window (GNOME has none): the desktop icons would vanish on Cinnamon.
        for css in dst.glob("gtk-*/*.css"):
            css.write_text(re.sub(r"\.nemo-desktop-window \{\s*opacity: 0;\s*\}\n?", "", css.read_text()))
        made.append(dst)
    return made


def chromeos_gtk(src_root):
    """CaramOS's own look (caramos-light, caramos-dark): the fork's branch caramos has everything made already (CaramOS
    colours compiled into the GTK CSS, the Cinnamon shell theme and the window frames under src/caramos, see its
    src/caramos/recolour.py); this only puts the files where a theme has them, as install.sh would."""
    src = src_root / "src"
    made = []
    for variant, D in (("light", "Light"), ("dark", "Dark")):
        dst = OUT / "themes" / f"caramos-{variant}"
        g2 = dst / "gtk-2.0"
        g2.mkdir(parents=True)
        for f in ("apps.rc", "hacks.rc", "main.rc"):
            shutil.copy2(src / "gtk-2.0" / f, g2 / f)
        merge(src / "gtk-2.0" / ("assets" if variant == "light" else "assets-Dark"), g2 / "assets")
        shutil.copy2(src / "gtk-2.0" / f"gtkrc-{D}", g2 / "gtkrc")
        for v in ("3.0", "4.0"):
            g = dst / f"gtk-{v}"
            merge(src / "gtk" / "assets", g / "assets")
            shutil.copy2(src / "gtk" / v / f"gtk-{D}.css", g / "gtk.css")
            shutil.copy2(src / "gtk" / v / "gtk-Dark.css", g / "gtk-dark.css")
        own = src / "caramos" / variant
        for part in ("cinnamon", "metacity-1", "xfwm4"):
            merge(own / part, dst / part)
        (dst / "metacity-1" / "metacity-theme-1.xml").symlink_to("metacity-theme-2.xml")
        (dst / "index.theme").write_text(
            f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={D} (CaramOS)\nEncoding=UTF-8\n\n"
            f"[X-GNOME-Metatheme]\nGtkTheme={dst.name}\nMetacityTheme={dst.name}\n"
            f"IconTheme={'Tela-circle-dark' if variant == 'dark' else 'Tela-circle-light'}\n"
            f"CursorTheme=Bibata-Modern-Classic\n")
        shutil.copy2(src_root / "COPYING", dst / "COPYING")
        shutil.copy2(own.parent / "CREDITS", dst / "CREDITS-THEME")
        made.append(dst)
    return made


def fonts(src, entry):
    """The font files the catalog names, unchanged, with the package's copyright file as COPYING."""
    out = OUT / "fonts" / entry["provides"][0]
    out.mkdir(parents=True)
    for f in entry["files"]:
        shutil.copy2(src / f, out / pathlib.PurePosixPath(f).name)
    shutil.copy2(src / entry["copyright"], out / "COPYING")
    return [out]


RECIPES = {"fluent_icons": fluent_icons, "mactahoe_icons": mactahoe_icons, "mactahoe_gtk": mactahoe_gtk,
           "fluent_gtk": fluent_gtk, "chromeos_gtk": chromeos_gtk, "fonts": fonts}


# ---------------------------------------------------------------- lighter GTK 3 CSS

# Every GTK 3 program parses its theme's gtk.css when it starts and keeps every selector in memory, about 1.8 KB
# each: on Cinnamon twenty-odd of them run all day (cinnamon, nemo-desktop, the csd-* daemons, the tray apps), on
# Xfce fifteen (the panel, xfdesktop, xfwm4...). The forks carry rules for apps neither edition of CaramOS ships
# (Budgie, Geary, Nautilus, gedit, Caja...), a quarter of their selectors: measured 20/12 with Gtk.CssProvider,
# caramos-light 7.7 -> 5.9 MiB per program, MacTahoe 8.7 -> 6.7, Fluent 6.9 -> 5.4. A selector naming one of these
# apps' own classes or ids (a prefix below) matches nothing in the apps CaramOS has, so dropping it changes no picture.
# Keep a name here only while its app is in neither edition (gnome-terminal, GNOME Calendar, System Monitor, xed,
# mate-panel and Thunar are, and stay).
UNSHIPPED_APPS = ("budgie", "raven", "geary", "Geary", "conversation_viewer", "conversation-listbox", "nautilus",
                  "org-gnome-Builder", "org-gnome-gedit", "gedit-", "org-gnome-Todo", "dconf-editor", "caja",
                  "pluma", "brisk-menu", "ValaPanel", "unity-panel", "tilix", "polari", "contacts-", "photos-",
                  "documents-", "tweak-")
_CSS_NAME = re.compile(r"[.#]([A-Za-z0-9_-]+)")


def _unshipped(selector):
    return any(n.startswith(UNSHIPPED_APPS) for n in _CSS_NAME.findall(selector))


def lean_css(text):
    """text without the selectors of UNSHIPPED_APPS, in the same order; a rule left without selectors goes, a rule
    without such a selector stays byte for byte. @import, @define-color and @keyframes stay as they are.
    -> (text, selectors dropped)."""
    out, i, n, dropped = [], 0, len(text), 0
    while i < n:
        c = text[i]
        if c.isspace():
            out.append(c)
            i += 1
        elif text.startswith("/*", i):
            j = text.index("*/", i) + 2
            out.append(text[i:j])
            i = j
        elif c == "@":  # @import ...; @define-color ...; or a block (@keyframes) with blocks inside
            j = i
            while text[j] not in ";{":
                j += 1
            if text[j] == "{":
                depth = 0
                while True:
                    depth += {"{": 1, "}": -1}.get(text[j], 0)
                    if depth == 0:
                        break
                    j += 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            j = text.index("{", i)
            k = text.index("}", j)
            parts = text[i:j].split(",")
            live = [p for p in parts if not _unshipped(p)]
            dropped += len(parts) - len(live)
            if len(live) == len(parts):
                out.append(text[i:k + 1])
            elif live:
                out.append(",".join(live).strip() + " " + text[j:k + 1])
            i = k + 1
    return "".join(out), dropped


def lean_gtk(theme):
    """lean_css on the theme's GTK 3 CSS files -> selectors dropped. GTK 4 is left as it is: no GTK 4 program stays
    running in CaramOS."""
    total = 0
    for css in sorted((theme / "gtk-3.0").glob("*.css")):
        text, dropped = lean_css(css.read_text(encoding="utf-8"))
        css.write_text(text, encoding="utf-8")
        total += dropped
    return total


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
CREDITS_DEB = """{name} is built by caramos-looks (tools/packs.py, https://github.com/VN-Linux-Family/caramos-looks)
from {title} by {author}, licence {license}:

  upstream  {upstream}
  package   {ubuntu}{deb}
  sha256    {deb_sha256}

What CaramOS changed: {changes}.
The licence above still applies: COPYING (the package's copyright file), next to this file.
"""
CHANGES = {
    "icons": "the logos of other systems are removed, the CaramOS logo is the system logo (start-here, "
             "distributor-logo), and the folder and theme names start with caramos-",
    "cursors": "the folder and theme names start with caramos-",
    "themes": "the GNOME Shell, Unity and Plank parts are left out, the GTK 3 rules of apps CaramOS does not ship "
              "(Budgie, Geary, Nautilus, gedit, Caja...) are dropped, and the folder and theme names start with caramos-",
    "fonts": "only the font files of the styles CaramOS Looks uses are taken, unchanged, into a folder named caramos-*",
}
# What one recipe changed besides: said in the CREDITS of that pack's icon sets.
RECIPE_CHANGES = {
    "mactahoe_icons": "the Settings icon (preferences-desktop and the other names of Settings) is MacTahoe's own "
                      "grey gear at every size, its smaller drawings up to 32 px (links to MacTahoe's files, not "
                      "redrawn)",
    "chromeos_gtk": "CaramOS's colours (green accent, green-grey surfaces, 12 px windows) compiled in, with the Cinnamon "
                    "shell theme and window frames of vinceliuice's Fluent theme recoloured the same way (CREDITS-THEME)",
}
WINDOWS_CURSORS = ("the arrow, the hand and the other shapes are drawn by CaramOS (tools/win_cursors.py); the blue busy "
                   "ring and a few rare shapes are Fluent's, and the folder and theme names start with caramos-")
LICENCE_FILES = ("COPYING", "LICENSE", "LICENSE.md")


def credits(made, entry, src):
    """CREDITS in every pack, and the fork's licence text where the recipe did not copy it (variants, cursors)."""
    if "deb" in entry:
        for d in made:
            (d / "CREDITS").write_text(CREDITS_DEB.format(
                name=d.name, title=entry["name"], changes=CHANGES["fonts"], ubuntu=UBUNTU,
                **{k: entry[k] for k in ("author", "license", "upstream", "deb", "deb_sha256")}), encoding="utf-8")
        return
    licence = next(src / n for n in LICENCE_FILES if (src / n).is_file())
    for d in made:
        if not any((d / n).exists() for n in LICENCE_FILES):
            shutil.copy2(licence, d / licence.name)
        kind = "cursors" if d.name.endswith("-cursors") else entry["kind"]
        changes = CHANGES[kind]
        if d.name == "caramos-windows-cursors":
            changes = WINDOWS_CURSORS
        if kind != "cursors" and entry["recipe"] in RECIPE_CHANGES:
            changes += "; " + RECIPE_CHANGES[entry["recipe"]]
        (d / "CREDITS").write_text(CREDITS.format(
            name=d.name, title=entry["name"], changes=changes, licence_file=licence.name,
            **{k: entry[k] for k in ("author", "license", "upstream", "fork", "commit")}), encoding="utf-8")


def own_logo(p):
    """A start-here or distributor-logo of ours: a link to the pack's CaramOS logo."""
    return p.stem in OWN_LOGO_NAMES and p.is_symlink() and p.readlink().name == "caramos-logo.svg"


def check(root):
    """Logo files, Apple glyphs and broken links left in the built packs, window themes without the frames of one
    desktop (Cinnamon's metacity-1, Xfce's xfwm4), and fonts without every Vietnamese letter -> list of problems."""
    bad = []
    for f in sorted((root / "fonts").rglob("*.[ot]tf")) if (root / "fonts").is_dir() else []:
        gaps = font_gaps(f)
        rel = f.relative_to(root).as_posix()
        if gaps is None:
            bad.append(f"{rel}: no fc-query to check its Vietnamese letters (apt install fontconfig)")
        elif gaps:
            bad.append(f"{rel}: lacks Vietnamese {gaps}")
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
        made = fonts(src, entry) if entry["recipe"] == "fonts" else RECIPES[entry["recipe"]](src)
        names = sorted(p.name for p in made)
        if names != sorted(entry["provides"]):
            sys.exit(f"{entry['id']}: made {names}, catalog says {sorted(entry['provides'])}")
        if entry["kind"] == "icons":
            for d in made:
                khe_as_system_logo(d)
        if entry["kind"] == "themes":
            for d in made:
                print(d.name, "GTK 3 CSS:", lean_gtk(d), "selectors of apps CaramOS does not ship dropped")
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
