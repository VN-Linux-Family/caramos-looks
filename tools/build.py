#!/usr/bin/python3
"""Build the installable look folder: python3 tools/build.py [OUT] (default dist/).

OUT/look is what goes to ~/.local/share/caramos/look (or, installed with CaramOS, /usr/share/caramos-ota/customize):
the code and modules from look/, plus the files made here from assets/ (Start logos, small copies of the
wallpapers for the chooser, the Control Center glass shapes).
OUT/wallpapers/caramos-wallpapers holds the wallpapers and their blurred copies, a set of the release
(tools/release.py) that download.py fetches the first time a look uses one of them.
OUT/applets holds applets that live in Cinnamon's own applet folder.
"""
import base64
import io
import pathlib
import re
import shutil
import subprocess
import sys

from PIL import Image, ImageChops, ImageEnhance, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
LOOK = OUT / "look"
WALLPAPERS = OUT / "wallpapers" / "caramos-wallpapers"
# The wallpaper folder's name shows in System Settings > Backgrounds, so it is Vietnamese. apply.py has the same.
WALLS = "Hình nền giao diện"

# macOS Tahoe Control Center colours, filled into look/cc-tahoe/tahoe.css.in.
TAHOE = {
    "light": dict(FG="#1d1d1f", SUB="rgba(29, 29, 31, 0.62)", OFF="rgba(0, 0, 0, 0.06)",
                  OFFLINE="rgba(255, 255, 255, 0.70)", OFFHOVER="rgba(0, 0, 0, 0.11)", HOVER="rgba(0, 0, 0, 0.04)",
                  SHADOW="rgba(0, 0, 0, 0.10)", TRACK="rgba(0, 0, 0, 0.13)", FILL="rgba(29, 29, 31, 0.82)",
                  CARD="rgba(248, 248, 250, 0.96)", CARDLINE="rgba(0, 0, 0, 0.08)",
                  ONBG="#0088ff", ONLINE="rgba(0, 0, 0, 0.04)", ONGLYPH="#ffffff"),
    "dark": dict(FG="#ffffff", SUB="rgba(255, 255, 255, 0.68)", OFF="rgba(255, 255, 255, 0.16)",
                 OFFLINE="rgba(255, 255, 255, 0.20)", OFFHOVER="rgba(255, 255, 255, 0.26)", HOVER="rgba(255, 255, 255, 0.07)",
                 SHADOW="rgba(0, 0, 0, 0.28)", TRACK="rgba(255, 255, 255, 0.22)", FILL="#ffffff",
                 CARD="rgba(40, 40, 42, 0.96)", CARDLINE="rgba(255, 255, 255, 0.12)",
                 ONBG="#ffffff", ONLINE="rgba(255, 255, 255, 0.9)", ONGLYPH="#0088ff"),
}


def copy_tree(src, dst):
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def squircle_svg(png):
    """The logo drawn as a macOS app icon: the picture cut to MacTahoe's rounded square (khe-squircle.svg)."""
    sq = re.search(r'<path id="sq" d="([^"]+)"', (ASSETS / "logo" / "khe-squircle.svg").read_text()).group(1)
    buf = io.BytesIO()
    Image.open(png).convert("RGB").resize((512, 512), Image.LANCZOS).save(buf, "JPEG", quality=92)
    data = base64.b64encode(buf.getvalue()).decode()
    return f'''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="64" height="64" viewBox="0 0 16.933 16.933">
  <defs><clipPath id="sq"><path d="{sq}"/></clipPath></defs>
  <image x="1.058" y="1.058" width="14.817" height="14.817" preserveAspectRatio="none" clip-path="url(#sq)"
         xlink:href="data:image/jpeg;base64,{data}"/>
</svg>
'''


def keyed(png):
    """A logo drawn on white, with the white (and the seed cut-outs) made see-through, square, 96 px."""
    src = Image.open(png).convert("RGB")
    r, g, b = ImageChops.invert(src).split()
    ink = ImageChops.lighter(ImageChops.lighter(r, g), b)  # how far each pixel is from white
    mask = ink.point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.GaussianBlur(1.2))
    art = src.copy()
    art.putalpha(mask)
    art = art.crop(mask.getbbox())
    side = max(art.size) + 8
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(art, ((side - art.width) // 2, (side - art.height) // 2))
    return square.resize((96, 96), Image.LANCZOS)


def build_start():
    """Every logo the "Chọn logo" option offers, one file per choice (start-button/khe/module.json lists them)."""
    start = LOOK / "start"
    start.mkdir()
    src = ASSETS / "start-src"
    for name in ("khe-color", "khe-white", "khe-dark", "khe-outline-white", "khe-outline-dark"):
        shutil.copy2(ASSETS / "logo" / f"{name}.svg", start / f"{name}.svg")
    for i in (1, 2, 3):
        keyed(src / f"win-start-{i}.png").save(start / f"glass-{i}.png")
        (start / f"square-{i}.svg").write_text(squircle_svg(src / f"mac-light-{i}.png"))
    for i in (1, 2):
        (start / f"square-dark-{i}.svg").write_text(squircle_svg(src / f"mac-dark-{i}.png"))
    for tone, plate in KHE_CIRCLE.items():
        (start / f"khe-circle-{tone}.svg").write_text(khe_circle_svg(ASSETS / "logo" / "khe-color.svg", plate))


# "Khế tròn": the orange khế, 32 of 36 px, on a round plate in the pill colour of the bar's tone (the new look's
# menu button; owner 2026-12-15). At 22 px it looked smaller than the apps next to it (owner, 15/12): Tela's round
# app icons show about 28 of their 32 px.
KHE_CIRCLE = {"light": "#d8e3db", "dark": "#2b322d"}


def khe_circle_svg(khe, plate):
    """khe (an SVG 512 x 512) in the middle of a 72 px circle, 64 px wide: nested whole, its namespaces with it."""
    art = re.sub(r"<\?xml[^>]*\?>\s*", "", khe.read_text(encoding="utf-8"), count=1)
    art = re.sub(r'(<svg\b[^>]*?)\swidth="512"\s+height="512"', r'\1 x="4" y="4" width="64" height="64"', art, count=1)
    if 'x="4" y="4" width="64" height="64"' not in art:
        sys.exit(f"{khe.name}: no width and height of 512 to replace")
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 72 72">\n'
            f'<circle cx="36" cy="36" r="36" fill="{plate}"/>\n{art}</svg>\n')


def build_walls():
    """The wallpapers and Launchpad's backdrops (each one blurred ahead of time: no blur runs on screen) go to the
    release set; the look keeps a small copy of each, twice the size of a tile in the chooser."""
    (LOOK / WALLS).mkdir()
    (WALLPAPERS / WALLS).mkdir(parents=True)
    (WALLPAPERS / "blur").mkdir()
    for f in sorted((ASSETS / "wallpapers").glob("*.jpg")):
        shutil.copy2(f, WALLPAPERS / WALLS / f.name)
        full = Image.open(f).convert("RGB")
        small = full.copy()
        small.thumbnail((400, 225), Image.LANCZOS)
        small.save(LOOK / WALLS / f.name, quality=82)
        im = full.resize((1280, 720), Image.LANCZOS)
        im = ImageEnhance.Color(im.filter(ImageFilter.GaussianBlur(36))).enhance(1.15)
        im.save(WALLPAPERS / "blur" / f.name, quality=86)


def build_cc_tahoe():
    """macOS Tahoe Control Center: the glass shapes, and the stylesheet for both variants."""
    cc = LOOK / "cc-tahoe"
    subprocess.run([sys.executable, "-I", str(cc / "glass.py"), str(cc / "glass")], check=True, stdout=subprocess.DEVNULL)
    tmpl = (cc / "tahoe.css.in").read_text(encoding="utf-8")
    parts = []
    for v, pal in TAHOE.items():
        css = tmpl.replace("@X@", f".menu.caramos-cc-popup.caramos-cc-tahoe.caramos-cc-{v}").replace("@V@", v)
        for k, val in pal.items():
            css = css.replace(f"@{k}@", val)
        if "@" in css:
            sys.exit(f"tahoe.css.in: no value for {[l for l in css.splitlines() if '@' in l][:3]}")
        parts.append(css)
    (cc / "tahoe.css").write_text("\n".join(parts), encoding="utf-8")
    (cc / "tahoe.css.in").unlink()
    (cc / "glass.py").unlink()


def build_previews():
    """The cards of "Bạn quen dùng máy nào?" (look/firstrun.py): a screenshot of each look at 1920 x 1080, light and
    dark, with its Start menu open (macOS: its Control Center), at about twice the card's size on a smaller screen
    (224 x 126; 336 x 189 on Full HD)."""
    for sub in ("", "xfce"):  # xfce/: the Xfce edition's
        (LOOK / "previews" / sub).mkdir(exist_ok=True)
        for f in sorted((ASSETS / "previews" / sub).glob("*.jpg")):
            im = Image.open(f).convert("RGB")
            im = im.resize((512, 288), Image.LANCZOS)
            im.save(LOOK / "previews" / sub / f.name, quality=84)


def build_credits():
    """credits.json for "Giới thiệu và ghi công": the sets of catalog/, who made them and their licence."""
    import json
    sets = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((ROOT / "catalog").glob("*.json"))]
    keep = ("id", "kind", "name", "author", "license", "upstream")
    (LOOK / "credits.json").write_text(json.dumps([{k: s[k] for k in keep} for s in sets], ensure_ascii=False,
                                                  indent=1), encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    copy_tree(ROOT / "look", LOOK)
    shutil.copy(ROOT / "keys" / "caramos-looks-release.gpg", LOOK)  # download.py checks the packs with it
    copy_tree(ROOT / "applets", OUT / "applets")
    build_start()
    build_walls()
    build_cc_tahoe()
    build_credits()
    build_previews()
    print(f"built {LOOK}")


if __name__ == "__main__":
    main()
