"""The catalog of packs built from the forks (catalog/*.json) and, once tools/packs.py has run, the packs."""
import json
import os
import pathlib
import re
import struct
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import packs  # noqa: E402

CATALOG = packs.catalog()
PACKS = pathlib.Path(os.environ.get("PACKS_DIR", ROOT / "dist" / "packs"))
FIELDS = {"schema", "id", "kind", "name", "author", "license", "upstream", "fork", "commit", "recipe", "provides"}
# A font comes from an Ubuntu package (packs.fetch_deb), not from a fork.
FONT_FIELDS = FIELDS - {"fork", "commit"} | {"deb", "deb_sha256", "files", "copyright"}


@pytest.mark.parametrize("entry", CATALOG, ids=[e["id"] for e in CATALOG])
def test_entry(entry):
    if entry["kind"] == "fonts":
        assert set(entry) == FONT_FIELDS
        assert re.fullmatch(r"pool/(main|universe|multiverse)/[a-z0-9]/[a-z0-9.+-]+/[a-z0-9.+-]+_[^/]+_all\.deb",
                            entry["deb"]), "a package of the Ubuntu archive"
        assert re.fullmatch(r"[0-9a-f]{64}", entry["deb_sha256"]), "pin the package's SHA-256"
        assert entry["recipe"] == "fonts" and len(entry["provides"]) == 1
        assert entry["files"] and all(f.startswith("usr/share/fonts/") and f.endswith(".ttf") for f in entry["files"])
    else:
        assert set(entry) == FIELDS
        assert entry["kind"] in ("icons", "themes")
        assert entry["fork"].startswith("VN-Linux-Family/")
        assert re.fullmatch(r"[0-9a-f]{40}", entry["commit"]), "pin a full commit"
    assert entry["recipe"] in packs.RECIPES
    assert all(n.startswith("caramos-") for n in entry["provides"]), "packs are named caramos-*"


def test_every_caramos_name_in_the_modules_is_built():
    provided = [n for e in CATALOG for n in e["provides"]]
    by_kind = [(e["kind"], n) for e in CATALOG for n in e["provides"]]
    assert len(by_kind) == len(set(by_kind)), "two packs of one kind share a name"
    used = set()
    for f in (ROOT / "look" / "modules").glob("*/*/module.json"):
        used |= set(re.findall(r'"(caramos-[a-z0-9-]+)"', f.read_text(encoding="utf-8")))
    # Names the engine sets as a theme, icon pack or cursor; other caramos-* strings (applet ids) are not packs.
    names = {n for n in used if not n.endswith("@caramos") and n.startswith(("caramos-mactahoe", "caramos-fluent"))}
    # And every theme, icon set or cursor a module sets ("set"), whatever its caramos-* name.
    for f in (ROOT / "look" / "modules").glob("*/*/module.json"):
        sets = json.loads(f.read_text(encoding="utf-8")).get("set", {})
        for v in (sets.values() if isinstance(sets, dict) else [sets]):
            for n in (v.values() if isinstance(v, dict) else [v]):
                if isinstance(n, str) and n.startswith("caramos-"):
                    names.add(n)
    assert names <= set(provided), names - set(provided)


def test_every_font_cua_so_downloads_is_built():
    """A font choice with "set" (JetBrains Mono, IBM Plex Mono) names a fonts/ set of the catalog."""
    fonts = {f"fonts/{n}" for e in CATALOG if e["kind"] == "fonts" for n in e["provides"]}
    used = set()
    for f in (ROOT / "look" / "modules").glob("*/*/module.json"):
        for o in json.loads(f.read_text(encoding="utf-8")).get("options", []):
            used |= {c["set"] for c in o.get("choices", []) if "set" in c}
    assert used and used <= fonts, used - fonts


def test_check_wants_every_vietnamese_letter_in_a_font(tmp_path, monkeypatch):
    """packs.check: a font without ả, ẳ, ồ... fails the build (the release workflow runs it after make packs)."""
    font = tmp_path / "fonts" / "caramos-x" / "X-Regular.ttf"
    font.parent.mkdir(parents=True)
    font.write_bytes(b"")
    monkeypatch.setattr(packs, "font_gaps", lambda path: "")
    assert packs.check(tmp_path) == []
    monkeypatch.setattr(packs, "font_gaps", lambda path: "ảẳ")
    assert packs.check(tmp_path) == ["fonts/caramos-x/X-Regular.ttf: lacks Vietnamese ảẳ"]
    monkeypatch.setattr(packs, "font_gaps", lambda path: None)
    assert "no fc-query" in packs.check(tmp_path)[0]


@pytest.mark.skipif(not __import__("shutil").which("fc-query"), reason="no fc-query")
def test_font_gaps_reads_the_fonts_letters():
    """With a real font file: DejaVu Sans Mono (on every Ubuntu) lacks some Vietnamese letters, DejaVu Sans has them."""
    folder = pathlib.Path("/usr/share/fonts/truetype/dejavu")
    mono, sans = folder / "DejaVuSansMono.ttf", folder / "DejaVuSans.ttf"
    if not (mono.is_file() and sans.is_file()):
        pytest.skip("no DejaVu fonts")
    assert "ả" in packs.font_gaps(mono) and packs.font_gaps(sans) == ""


def test_the_new_look_theme_comes_from_the_chromeos_fork():
    entry = next(e for e in CATALOG if e["id"] == "chromeos-gtk")
    assert entry["fork"] == "VN-Linux-Family/ChromeOS-theme" and entry["kind"] == "themes"
    assert sorted(entry["provides"]) == ["caramos-dark", "caramos-light"]
    assert entry["recipe"] == "chromeos_gtk" and entry["license"] == "GPL-3.0"


built = pytest.mark.skipif(not PACKS.is_dir(), reason="packs not built (make packs)")


@built
def test_packs_have_no_logos_or_broken_links():
    assert packs.check(PACKS) == []


@built
def test_packs_are_named_for_caramos():
    for entry in CATALOG:
        if entry["kind"] == "fonts":
            continue  # a font has no index.theme: its folder name is caramos-*
        for name in entry["provides"]:
            index = PACKS / entry["kind"] / name / "index.theme"
            if not index.exists():
                index = PACKS / "icons" / name / "index.theme"
            text = index.read_text(encoding="utf-8")
            assert re.search(r"(?m)^Name=.*\(CaramOS\)$", text), f"{name}: Name= must end in (CaramOS)"


@built
def test_caramos_logo_in_icon_packs():
    for name in ("caramos-fluent", "caramos-fluent-dark"):
        assert (PACKS / "icons" / name / "scalable" / "apps" / "caramos-logo.svg").is_file()
    for name in ("caramos-mactahoe", "caramos-mactahoe-light", "caramos-mactahoe-dark"):
        logo = PACKS / "icons" / name / "apps" / "scalable" / "caramos-logo.svg"
        assert logo.is_file() and not logo.is_symlink()


def test_check_lets_only_our_own_system_logo_through(tmp_path):
    apps = tmp_path / "icons" / "caramos-x" / "scalable" / "apps"
    apps.mkdir(parents=True)
    (apps / "caramos-logo.svg").write_text("<svg/>")
    (apps / "start-here.svg").symlink_to("caramos-logo.svg")
    (apps / "distributor-logo.svg").symlink_to("caramos-logo.svg")
    assert packs.check(tmp_path) == []
    (apps / "start-here.svg").unlink()
    (apps / "start-here.svg").write_text("<svg/>")  # somebody else's logo under that name
    assert packs.check(tmp_path) == ["logo name icons/caramos-x/scalable/apps/start-here.svg"]


def test_check_wants_window_frames_for_both_desktops(tmp_path):
    theme = tmp_path / "themes" / "caramos-x"
    (theme / "metacity-1").mkdir(parents=True)
    (theme / "metacity-1" / "metacity-theme-3.xml").write_text("<x/>")
    assert packs.check(tmp_path) == ["no xfwm4/themerc in themes/caramos-x"]
    (theme / "xfwm4").mkdir()
    (theme / "xfwm4" / "themerc").write_text("button_offset=6\n")
    assert packs.check(tmp_path) == []


@built
def test_system_logo_is_the_caramos_logo():
    for entry in CATALOG:
        if entry["kind"] != "icons":
            continue
        for name in entry["provides"]:
            logos = list((PACKS / "icons" / name).rglob("caramos-logo.svg"))
            assert logos or name.endswith("-cursors"), name
            for logo in logos:
                for own in packs.OWN_LOGO_NAMES:
                    link = logo.parent / f"{own}.svg"
                    assert link.is_symlink() and link.resolve() == logo.resolve(), link


@built
def test_every_pack_credits_its_fork():
    for entry in CATALOG:
        for name in entry["provides"]:
            folder = PACKS / entry["kind"] / name
            if not folder.is_dir():
                folder = PACKS / "icons" / name
            text = (folder / "CREDITS").read_text(encoding="utf-8")
            if entry["kind"] == "fonts":
                assert entry["deb"] in text and entry["deb_sha256"] in text and entry["license"] in text, name
                assert (folder / "COPYING").is_file() and sorted(p.name for p in folder.glob("*.ttf")) == sorted(
                    f.rsplit("/", 1)[1] for f in entry["files"])
                continue
            assert entry["fork"] in text and entry["commit"] in text and entry["license"] in text, name
            assert any((folder / n).is_file() for n in packs.LICENCE_FILES), f"{name}: no licence text"
            if entry["recipe"] == "mactahoe_icons" and not name.endswith("-cursors"):
                assert packs.RECIPE_CHANGES["mactahoe_icons"] in text, f"{name}: the redrawn Settings icon"


def test_every_downloaded_set_has_pictures_for_the_pick_lists():
    """CaramOS Looks draws a caramos-* set from tools/previews.py's pictures until the set is downloaded."""
    previews = __import__("previews")
    for mdir in sorted((ROOT / "look/modules/icons").iterdir()):
        m = json.loads((mdir / "module.json").read_text(encoding="utf-8"))
        if not str(m["set"]["light"]).startswith("caramos-"):
            continue
        for variant in m["set"]:
            for name in m["preview_icons"]:
                f = mdir / "preview" / variant / f"{name}.png"
                assert f.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", f
                assert struct.unpack(">II", f.read_bytes()[16:24]) == (previews.ICON, previews.ICON), f
    for mdir in sorted((ROOT / "look/modules/cursor").iterdir()):
        m = json.loads((mdir / "module.json").read_text(encoding="utf-8"))
        if m["set"].startswith("caramos-"):
            for name in previews.POINTERS:
                assert (mdir / "preview" / f"{name}.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", (mdir, name)
    customize = (ROOT / "look/customize.py").read_text(encoding="utf-8")
    shown = re.search(r"^POINTERS = (\(.*?\))", customize, re.M).group(1)
    assert __import__("ast").literal_eval(shown) == previews.POINTERS


@pytest.mark.parametrize("args, want", [
    (("Fixed", 32, 32, 2), 8), (("Scalable", 16, 256, 2), 0), (("Scalable", 48, 256, 2), 8),
    (("Threshold", 32, 32, 2), 6), (("Threshold", 42, 42, 2), 0)])
def test_icon_lookup_distance_is_the_spec_one(args, want):
    previews = __import__("previews")
    typ, lo, hi, th = args
    size = lo if typ != "Scalable" else 32
    assert previews.distance(size, typ, lo, hi, th, 40) == want


# ---------------------------------------------------------------- MacTahoe's Settings icon at 16-32 px

def fake_mactahoe(tmp_path):
    """The folders and names of MacTahoe's Settings icons as tools/packs.py has them before settings_icons()."""
    base = tmp_path / "caramos-mactahoe"
    base.mkdir()
    (base / "index.theme").write_text(
        "[Icon Theme]\nName=MacTahoe (CaramOS)\nDirectories=actions/16,actions/24,apps/16,apps/22,apps/32,"
        "apps/scalable,preferences/32\n\n[apps/22]\nSize=22\nType=Fixed\n\n[apps/32]\nSize=32\nType=Fixed\n")
    for f in ("apps/16/preferences-desktop.svg", "apps/22/preferences-desktop.svg", "apps/22/preferences.svg",
              "apps/scalable/preferences-system.svg", "preferences/32/preferences-desktop.svg",
              "preferences/32/preferences.svg", "actions/16/configure.svg"):
        (base / f).parent.mkdir(parents=True, exist_ok=True)
        (base / f).write_text(f"<svg><!-- {f} --></svg>")
    (base / "apps/32").mkdir()
    (base / "actions/24").mkdir()
    for link, to in (("apps/scalable/preferences-desktop.svg", "preferences-system.svg"),
                     ("actions/16/org.xfce.settings.manager.svg", "configure.svg"),
                     ("actions/24/org.xfce.settings.manager.svg", "../16/configure.svg"),
                     ("apps/22/org.xfce.settings.manager.svg", "preferences-desktop.svg"),
                     ("preferences/32/org.xfce.settings.manager.svg", "preferences-desktop.svg")):
        (base / link).symlink_to(to)
    return base


def test_the_mactahoe_settings_icon_is_mactahoes_own_gear_at_every_size(tmp_path):
    """The owner's pick (15/12): MacTahoe's own grey gears, its smaller drawings up to 32 px, nothing redrawn."""
    base = fake_mactahoe(tmp_path)
    before = {f.relative_to(base): f.read_text() for f in base.rglob("*.svg") if not f.is_symlink()}
    packs.settings_icons(base)
    packs.settings_icons(base)  # twice changes nothing more
    index = (base / "index.theme").read_text()
    assert "apps/22,apps/24,apps/32" in index and index.count("[apps/24]") == 1
    for name in packs.SETTINGS_NAMES:
        for d, target in {**packs.SETTINGS_SMALL, "apps/scalable": packs.SETTINGS_BIG}.items():
            f = base / d / f"{name}.svg"
            assert f.is_symlink() and f.resolve() == (base / target).resolve(), (name, d)
        assert not any((base / d / f"{name}.svg").exists() or (base / d / f"{name}.svg").is_symlink()
                       for d in ("actions/16", "actions/22", "actions/24", "preferences/32"))
    left = {f.relative_to(base): f.read_text() for f in base.rglob("*.svg") if not f.is_symlink()}
    assert all(before[k] == v for k, v in left.items()), "MacTahoe's files as they are"
    assert packs.SETTINGS_SMALL["apps/22"] == "apps/22/preferences.svg"
    assert packs.SETTINGS_SMALL["apps/32"] == "preferences/32/preferences.svg"
    assert packs.check(tmp_path) == []


@built
def test_the_settings_icons_gtk_finds(monkeypatch):
    """What the icon theme spec's lookup (tools/previews.py, as GTK) gives for Settings in each MacTahoe pack."""
    previews = __import__("previews")
    monkeypatch.setattr(previews, "PACKS", PACKS)
    for theme in ("caramos-mactahoe", "caramos-mactahoe-light", "caramos-mactahoe-dark"):
        for name in packs.SETTINGS_NAMES:
            for px in (16, 22, 24):
                assert previews.lookup(name, theme, px).resolve().parts[-2:] == ("22", "preferences.svg"), (theme, px)
            assert previews.lookup(name, theme, 32).resolve().parts[-2:] == ("32", "preferences.svg"), theme
            for px in (33, 48, 128):
                assert previews.lookup(name, theme, px).resolve().name == "preferences-system.svg", (theme, px)


def test_lean_css_drops_only_the_selectors_of_apps_caramos_does_not_ship():
    css = ("@define-color accent #2b6a44;\n"
           "/* a comment, { braces } too */\n"
           "button:hover, .nautilus-window button { color: red; }\n"
           ".budgie-panel, #GearyMainWindow .titlebar {\n  background: none;\n}\n"
           "@keyframes needs-attention { from { opacity: 0; } to { opacity: 1; } }\n"
           "window.background.csd.org-gnome-Calendar headerbar,\n.nemo-window .sidebar { margin: 0; }\n")
    lean, dropped = packs.lean_css(css)
    assert dropped == 3
    assert lean == ("@define-color accent #2b6a44;\n"
                    "/* a comment, { braces } too */\n"
                    "button:hover { color: red; }\n"
                    "\n"
                    "@keyframes needs-attention { from { opacity: 0; } to { opacity: 1; } }\n"
                    "window.background.csd.org-gnome-Calendar headerbar,\n.nemo-window .sidebar { margin: 0; }\n")
    assert packs.lean_css(lean) == (lean, 0)


@built
def test_the_built_gtk_themes_have_no_rules_of_apps_caramos_does_not_ship():
    for css in sorted(PACKS.glob("themes/*/gtk-3.0/*.css")):
        text = css.read_text(encoding="utf-8")
        assert packs.lean_css(text) == (text, 0), css
