"""Checks on the built look folder (dist/look, made by tools/build.py; `make test` builds it first).

Nothing here touches the desktop: the engine runs with its build folder pointed at a temporary directory, and
apply.py is only imported.
"""
import hashlib
import inspect
import itertools
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import types
import xml.etree.ElementTree as ET

import pytest
from conftest import draws_svg

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "engine.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import engine  # noqa: E402

MODS = engine.load_modules()
PRESETS = sorted(p.stem for p in engine.PRESETS.glob("*.json"))
VARIANTS = ("light", "dark")
LEFTOVER = re.compile(r"@\{|\}@|@[A-Za-z_][A-Za-z0-9_]*@|/\*@")


@pytest.fixture(autouse=True)
def build_dir(tmp_path, monkeypatch):
    import download
    monkeypatch.setattr(download, "CACHE", tmp_path / "cache")  # never the manifest cache of the account running them
    monkeypatch.setattr(engine, "BUILD", tmp_path / "build")
    return tmp_path / "build"


def all_modules():
    return [(slot, mid) for slot in engine.SLOTS for mid in MODS[slot]]


def compose_checked(sel, variant, build_dir):
    """Compose a selection, then check the stylesheets and every drawn asset."""
    css, gtk = engine.compose(MODS, sel, variant)
    xfce = engine.compose_xfce(MODS, sel, variant)
    for name, text in (("cinnamon.css", css), ("gtk.css", gtk), ("xfce.css", xfce)):
        bad = [l for l in text.splitlines() if LEFTOVER.search(l)]
        assert not bad, f"{name}: template left over: {bad[:3]}"
        assert text.count("{") == text.count("}"), f"{name}: braces do not match"
    for f in build_dir.rglob("*"):
        if f.suffix == ".svg":
            ET.fromstring(f.read_text())  # raises on a broken drawing
        if f.is_file() and f.suffix in (".svg", ".css"):
            assert not LEFTOVER.search(f.read_text()), f"{f.name}: template left over"
    return css, gtk


# ---------------------------------------------------------------- modules

def test_every_slot_has_a_module():
    assert set(MODS) == set(engine.SLOTS)


@pytest.mark.parametrize("slot,mid", all_modules())
def test_module_json(slot, mid):
    m = MODS[slot][mid]
    assert m["schema"] == 1
    assert (m["dir"].parent.name, m["dir"].name) == (slot, mid)
    assert m["name"]["vi"]
    for key in ("css", "gtk"):
        if key in m:
            assert (m["dir"] / m[key]).is_file(), f"{key} file missing"
    if "css" in m.get("xfce", {}):
        assert (m["dir"] / m["xfce"]["css"]).is_file(), "xfce css file missing"
    for key, default, allowed in (("panel", "bar", ("bar", "islands", "dock")),
                                  ("background", "clear", ("clear", "theme", "color"))):
        v = m.get("xfce", {}).get(key, default)
        if isinstance(v, dict):  # picked by an option: a value for each of its choices
            by = next(o for o in m["options"] if o["key"] == v["by"])
            assert set(v) - {"by"} == {c["value"] for c in by["choices"]}, key
            assert set(v[c["value"]] for c in by["choices"]) <= set(allowed), key
        else:
            assert v in allowed, key
    for o in m.get("options", []):
        # false (Xfce has no such thing), or the xfce4-caramos-plugin feature that brings it (engine.xfce_off)
        assert o.get("xfce", False) is False or o["xfce"] in engine.XFCE_FEATURES, f"{o['key']}: \"xfce\""
    if m.get("xfce", {}).get("background") == "color":
        assert {"color", "transparency"} <= {o["key"] for o in m.get("options", [])}
    keys = [o["key"] for o in m.get("options", [])]
    assert len(keys) == len(set(keys)), "an option key is used twice"
    for o in m.get("options", []):
        assert o["label"]["vi"]
        for v in VARIANTS:
            d = engine.by_variant(o["default"], v)
            assert engine.clean(o, d, v) == d, f"{o['key']}: default {d!r} is not a valid value"
        if o["type"] in ("choice", "image"):
            values = [c["value"] for c in o["choices"]]
            assert len(values) == len(set(values))
        if o["type"] == "image":
            for c in (c for c in o["choices"] if not c.get("custom")):  # its own picture, or the ones it names
                for stem in {c.get("picture"), c.get("dark_bar"), c.get("light_bar")} - {None} or {c["value"]}:
                    assert list((LOOK / o["folder"]).glob(stem + ".*")), f"no file for {c['value']}"
        if o["type"] == "file":
            assert (LOOK / o["folder"] / o["default"]).is_file() or (o["default"] == "" and o.get("same"))


@pytest.mark.parametrize("slot,mid", [(s, i) for s, i in all_modules() if "layout" in MODS[s][i]])
def test_layout_names_known_items(slot, mid):
    m = MODS[slot][mid]
    items = [i for zone in ("left", "center", "right") for i in m["layout"].get(zone, [])]
    items += [i for moved in m.get("moves", {}).values() for i in moved]
    assert set(items) <= set(engine.ITEMS), set(items) - set(engine.ITEMS)


# ---------------------------------------------------------------- presets

@pytest.mark.parametrize("pid", PRESETS)
def test_preset(pid, build_dir):
    p = engine.load_preset(pid)
    assert p["id"] == pid and p["variant"] in VARIANTS and p["summary"]["vi"]
    assert "summary_xfce" not in p or p["summary_xfce"]["vi"]
    for slot, want in p["modules"].items():
        assert slot in engine.SLOTS
        assert want["use"] in MODS[slot], f"{slot}: no module {want['use']}"
        opts = {o["key"]: o for o in MODS[slot][want["use"]].get("options", [])}
        for key, value in want.items():
            if key == "use":
                continue
            assert key in opts, f"{slot}.{key} is not an option of {want['use']}"
            assert engine.clean(opts[key], value, p["variant"]) == value, f"{slot}.{key}={value!r} is not valid"
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    compose_checked(sel, p["variant"], build_dir)
    import apply
    assert engine.SHADOWS and apply.WALLS == "Hình nền giao diện"
    if not p.get("restore"):
        # What apply.save_orig() keeps of the user's own settings, with made-up values.
        orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
        look = engine.build_look(MODS, sel, p["variant"], orig, p.get("pins"))
        for key in ("panels-enabled", "enabled-applets", "theme", "icons", "cursor"):
            assert look[key], key
        assert "font" not in look  # the user's own (test_a_look_keeps_the_users_font)
        # The person's accent stays ("auto" by default): Control Center shows the look's own colour for "auto".
        assert "accent" not in look
        if look.get("bg"):
            assert (LOOK / look["bg"]).is_file()


# ---------------------------------------------------------------- every option value draws

def option_values(o):
    if o["type"] == "text":
        return [o["default"]]
    if o["type"] in ("choice", "image"):
        return [c["value"] for c in o["choices"]]
    if o["type"] == "switch":
        return [True, False]
    if o["type"] == "int":
        return sorted({o["min"], o["max"], o["default"] if isinstance(o["default"], int) else o["min"]})
    if o["type"] == "color":
        values = ["auto"] if o.get("auto") else []
        if o.get("swatches") is True:
            values += list(engine.SWATCHES["green"])  # a pale and a deep one
        elif o.get("swatches") == "text":
            values += list(engine.TEXT_SWATCHES.values())
        elif o.get("auto"):
            values.append("#123456")
        return values
    return []


def cases():
    for slot, mid in all_modules():
        for o in MODS[slot][mid].get("options", []):
            for value in option_values(o):
                yield slot, mid, o["key"], value
        yield slot, mid, None, None


@pytest.mark.parametrize("slot,mid,key,value", list(cases()))
def test_every_option_value_draws(slot, mid, key, value, build_dir):
    base = engine.load_preset("win-light")["modules"]
    chosen = {**base, slot: {"use": mid, **({key: value} if key else {})}}
    for v in VARIANTS:
        if build_dir.exists():
            shutil.rmtree(build_dir)
        sel = engine.resolve(MODS, chosen, v)
        if slot == "taskbar" and mid != "blocks":
            # A style before the blocks: the taskbar in blocks, and Xfce's bars as that style with that value
            # (engine.legacy_sel, until Xfce goes by blocks too).
            assert sel[slot]["use"] == "blocks"
            old = engine.legacy_sel(MODS, sel, v)[slot]
            assert old["use"] == mid
            if key:
                assert old[key] == value, (mid, key, value, old[key])
        elif key:  # "Ngày" with "Ngày âm lịch" on (its default) is "date-lunar", as before 17/12
            assert sel[slot][key] == value or (slot, key, value, sel[slot][key]) == ("clock", "format", "date", "date-lunar")
        compose_checked(sel, v, build_dir)
        for p in engine.xfce_layout(MODS, sel):
            assert p["size"] > 0 and p["plugins"], p
            assert p["background"] == "theme" or (len(p["background"]) == 4
                                                   and all(0 <= c <= 1 for c in p["background"])), p


def test_taskbar_with_every_topbar():
    """Panels from two modules never clash: each taskbar with each top bar gives distinct panels."""
    for tb, top in itertools.product(MODS["taskbar"], MODS["topbar"]):
        sel = engine.resolve(MODS, {"taskbar": {"use": tb}, "topbar": {"use": top}}, "light")
        look = engine.layout(MODS, sel)
        ids = [p.split(":")[0] for p in look["panels-enabled"]]
        assert len(ids) == len(set(ids)), (tb, top, look["panels-enabled"])
        sides = [p.split(":")[2] for p in look["panels-enabled"]]
        assert len(sides) == len(set(sides)), (tb, top, sides)


def test_feedback_and_help_ends_the_bar_it_is_on():
    """Feedback & Help is last on the right of its bar, or at the bottom of a bar on the side; only the show-desktop
    sliver in the corner comes after it (design 7.4, the owner's rule for CaramOS's own bar)."""
    for tb, top in itertools.product(MODS["taskbar"], MODS["topbar"]):
        sel = engine.resolve(MODS, {"taskbar": {"use": tb}, "topbar": {"use": top}}, "light")
        for _side, _m, _o, lay in engine.bars(MODS, sel):
            right = [i for i in lay["right"] if i != "show-desktop"]
            if "help" in right:
                assert right[-1] == "help", (tb, top, lay["right"])

# ---------------------------------------------------------------- what may be published

TEXT = (".py", ".js", ".json", ".css", ".in", ".svg", ".md", ".yml", ".sh", ".txt")
# Brand marks the looks must never ship (see the README): names of logo icons and of the fonts.
BANNED_NAMES = re.compile(r"apple(?!t)|finder|app-?store|windows-?logo|distributor-logo-(mac|windows)|segoe|sf-?pro", re.I)
BANNED_TEXT = re.compile(r"\bSegoe\b|\bSF Pro\b|San Francisco|distributor-logo-(mac|windows)|activities-apple", re.I)
PRIVATE = re.compile(r"/home/[a-z]|@gmail\.com|scratchpad|claude\.ai/code|BEGIN [A-Z ]*PRIVATE KEY")


def repo_files():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
    files = [ROOT / f for f in out.stdout.splitlines()] if out.returncode == 0 else [
        p for p in ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]
    return [f for f in files if f.is_file() and "dist" not in f.relative_to(ROOT).parts]


def test_no_brand_marks_or_private_data():
    me = pathlib.Path(__file__).resolve()
    for f in repo_files():
        rel = f.relative_to(ROOT).as_posix()
        assert not BANNED_NAMES.search(f.name), f"{rel}: banned file name"
        if f.suffix in TEXT and f.resolve() != me:
            text = f.read_text(encoding="utf-8", errors="replace")
            if f.suffix != ".md" and rel != "tools/strip_logos.py":  # these name them to forbid them
                assert not BANNED_TEXT.search(text), f"{rel}: names a brand font or logo"
            assert not PRIVATE.search(text), f"{rel}: private path or secret"


def test_python_compiles():
    for f in [*LOOK.rglob("*.py"), *(ROOT / "tools").glob("*.py")]:
        compile(f.read_text(encoding="utf-8"), str(f), "exec")


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_javascript_parses():
    for f in [*LOOK.rglob("*.js"), *(ROOT / "applets").rglob("*.js")]:
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, f"{f.name}: {r.stderr[:400]}"


def test_cinnamon_calls_outwait_a_busy_cinnamon(monkeypatch):
    """Cinnamon can be busy for 25 s after a theme change (fcitx5's X server grab): both kinds of call wait longer."""
    gi = pytest.importorskip("gi")
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    import apply

    seen = []

    class Bus:
        def call_sync(self, name, path, iface, method, args, reply, flags, timeout, cancellable):
            seen.append((method, timeout))
            return GLib.Variant("(bs)", (True, "1"))

    monkeypatch.setattr(Gio, "bus_get_sync", lambda kind: Bus())
    apply.dbus("ReloadXlet", "(ss)", ("x@y", "APPLET"))
    assert apply.cinnamon_eval("1") == 1
    assert [m for m, _ in seen] == ["ReloadXlet", "Eval"]
    assert all(timeout >= 30000 for _, timeout in seen)

def test_nemo_menu_popup_setting_is_saved_and_given_back():
    """A look hides Nemo's menu bar with its "menu hidden" popup off; the user's own choice comes back with CaramOS."""
    import apply
    keys = [tuple(k) for k in apply.GS]
    assert ("org.nemo.preferences", "disable-menu-warning") in keys
    src = (LOOK / "apply.py").read_text()
    assert src.index('"disable-menu-warning", "true"') < src.index('"start-with-menu-bar", "false"')


@pytest.mark.parametrize("applets, running, shown, restarted", [
    (["panel1:right:0:calendar@cinnamon.org:7"], True, False, False),  # no tray in the layout
    (["panel1:right:0:systray@cinnamon.org:2"], False, False, False),  # fcitx5 does not run
    (["panel1:right:0:systray@cinnamon.org:2"], True, True, False),    # the V is in the tray
    (["panel1:right:0:systray@cinnamon.org:2"], True, False, True),    # the V was let go: fcitx5 restarts in place
])
def test_input_method_back_in_tray(monkeypatch, applets, running, shown, restarted):
    gi = pytest.importorskip("gi")
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    import apply

    calls = []

    class Bus:
        def call_sync(self, name, path, iface, method, args, reply, flags, timeout, cancellable):
            calls.append(method)
            return GLib.Variant("(b)", (running,)) if method == "NameHasOwner" else None

    monkeypatch.setattr(Gio, "bus_get_sync", lambda kind: Bus())
    monkeypatch.setattr(apply, "tray_shows", lambda wm_class: shown and wm_class == "fcitx")
    monkeypatch.setattr(apply.time, "sleep", lambda s: None)
    asked = []
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: asked.append(js))
    assert apply.input_method_back_in_tray(applets) is restarted
    assert ("Restart" in calls) is restarted
    # A layout with a tray: the tray shows every icon again (a tray moved to another bar was left empty).
    has_tray = any(":systray@cinnamon.org:" in a for a in applets)
    assert asked == ([apply.TRAY_REDISPLAY] if has_tray else [])


@pytest.mark.parametrize("text_colour, scheme, value", [
    ("#dfdbd2", "prefer-light", "Dark"),   # Unity's dark top bar in the light look: the white V
    ("#dfdbd2", "prefer-dark", "Auto"),    # the dark mode gives the white V anyway
    ("#1d1d1f", "prefer-light", "Auto"),
    ("#1d1d1f", "prefer-dark", "Light"),   # a light bar in a dark look: the black V
])
def test_lotus_v_takes_the_colour_of_the_tray(text_colour, scheme, value):
    import apply
    assert apply.lotus_icons_for(text_colour, scheme) == value


def test_lotus_icon_colour_is_written_and_given_back(tmp_path, monkeypatch):
    import apply
    conf = tmp_path / "lotus.conf"
    lib = tmp_path / "liblotus.so"
    monkeypatch.setattr(apply, "LOTUS_CONF", conf)
    monkeypatch.setattr(apply, "SYSTEM_ICONS", tmp_path / "no-icons")  # no Tela-circle: no links
    monkeypatch.setattr(apply, "LOTUS_LIB", str(tmp_path / "nothing.so"))
    assert apply.set_lotus_icons("Dark") is False and not conf.exists()  # no Lotus: nothing written
    monkeypatch.setattr(apply, "LOTUS_LIB", str(lib))
    lib.touch()
    conf.write_text('# CaramOS defaults for Lotus.\nInputMethod="Telex"\nShowModePreedit=True')
    assert apply.lotus_icons() == "Auto"
    assert apply.set_lotus_icons("Auto") is False
    assert apply.set_lotus_icons("Dark") is True
    assert conf.read_text() == '# CaramOS defaults for Lotus.\nInputMethod="Telex"\nShowModePreedit=True\nIconTheme=Dark\n'
    assert apply.lotus_icons() == "Dark" and apply.set_lotus_icons("Dark") is False
    assert apply.set_lotus_icons("Auto") is True
    assert conf.read_text().count("IconTheme") == 1 and apply.lotus_icons() == "Auto"
    assert 'InputMethod="Telex"' in conf.read_text()


def test_lotus_v_takes_the_bars_colour_in_caramos_icon_themes(tmp_path, monkeypatch):
    """CaramOS's Tela-circle-light draws the black V under both of Lotus's names, Tela-circle-dark the white V (caramos-ota
    migration 20261124170000): "Icon Color" alone kept the black V on a deep bar in the light look. The account's own
    links give both names the V the bar needs, and go again at Auto; a picture of the person's own stays."""
    import apply
    system, user, pictures = tmp_path / "system", tmp_path / "user", tmp_path / "hicolor"
    for theme in apply.LOTUS_THEMES:
        (system / theme).mkdir(parents=True)
        (system / theme / "index.theme").write_text("[Icon Theme]\n")
    pictures.mkdir()
    for base in apply.LOTUS_BASES:
        for name in (f"{base}-default", f"{base}-default-black"):
            (pictures / f"{name}.svg").write_text("<svg/>")
    lib = tmp_path / "liblotus.so"
    lib.touch()
    for name, value in (("SYSTEM_ICONS", system), ("USER_ICONS", user), ("LOTUS_PICTURES", pictures),
                        ("LOTUS_CONF", tmp_path / "lotus.conf"), ("LOTUS_LIB", str(lib))):
        monkeypatch.setattr(apply, name, value)
    folder = user / "Tela-circle-light" / apply.LOTUS_FOLDER
    assert apply.set_lotus_icons("Dark") is True
    assert (folder / "fcitx-lotus-default.svg").readlink() == pictures / "fcitx-lotus-default.svg"
    assert (folder / "fcitx-lotus-default-black.svg").readlink() == pictures / "fcitx-lotus-default.svg"
    dark = user / "Tela-circle-dark" / apply.LOTUS_FOLDER
    assert (dark / "fcitx-lotus-off-default-black.svg").readlink() == pictures / "fcitx-lotus-off-default.svg"
    assert len(list(folder.iterdir())) == 6
    assert apply.set_lotus_icons("Dark") is False  # nothing to do again
    assert apply.set_lotus_icons("Dark", own=True) is True  # CaramOS's own look again: no link stays
    assert not list(folder.iterdir()) and apply.lotus_icons() == "Dark"
    assert apply.set_lotus_icons("Dark") is True
    assert apply.set_lotus_icons("Light") is True  # a light bar in the dark look: the black V
    assert (dark / "fcitx-lotus-default.svg").readlink() == pictures / "fcitx-lotus-default-black.svg"
    (folder / "mine.svg").write_text("<svg/>")
    assert apply.set_lotus_icons("Auto") is True
    assert not list(dark.iterdir())  # every link gone; the folder stays (a running panel keeps it)
    assert [f.name for f in folder.iterdir()] == ["mine.svg"]  # the person's own stays
    assert apply.set_lotus_icons("Auto") is False


def test_desktop_labels_follow_the_wallpaper():
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("GdkPixbuf", "2.0")
    except ValueError:
        pytest.skip("GdkPixbuf not installed")
    import apply
    walls = sorted((LOOK / apply.WALLS).glob("*.jpg"))
    assert walls
    for f in walls:
        tone = engine.wallpaper_tone(f)
        if "sáng" in f.stem:
            assert tone == "light", f.name
        elif "tối" in f.stem:
            assert tone == "dark", f.name
    assert engine.wallpaper_tone(LOOK / "missing.jpg") is None


def test_compose_takes_the_label_colour():
    p = engine.load_preset("unity-light")
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    gtk_dark_walls = engine.compose(MODS, sel, p["variant"], build=False, labels="dark")[1]
    gtk_variant = engine.compose(MODS, sel, p["variant"], build=False)[1]
    assert engine.DESKTOP_LABELS["dark"] in gtk_dark_walls and engine.DESKTOP_LABELS["light"] in gtk_variant


WRITES_HERE = re.compile(r"HERE\s*/[^,\n]*\)\s*\.(write_text|write_bytes|mkdir|unlink|touch|rename|replace)\b"
                         r"|rmtree\(\s*HERE|(copytree|copy2|copy|move)\([^,\n]+,\s*HERE")


def test_look_files_are_only_read():
    """Installed, the look folder is read-only (/usr/share): what belongs to the user goes to ~/.config and STATE."""
    for name in ("apply.py", "engine.py", "customize.py"):
        for n, line in enumerate((LOOK / name).read_text(encoding="utf-8").splitlines(), 1):
            assert not WRITES_HERE.search(line), f"{name}:{n} writes into the look folder: {line.strip()}"
    import apply
    assert apply.ORIG.parent == apply.STATE


def test_copies_from_a_read_only_install_can_be_replaced(tmp_path):
    import apply
    src = tmp_path / "install" / "caramos-today"
    (src / "icons").mkdir(parents=True)
    (src / "applet.js").write_text("a")
    (src / "icons" / "moon.svg").write_text("<svg/>")
    for p in (src / "icons" / "moon.svg", src / "applet.js", src / "icons", src):
        p.chmod(0o555 if p.is_dir() else 0o444)
    dst = tmp_path / "home" / "caramos-today"
    try:
        apply.copy_in(src, dst)
        assert (dst / "icons" / "moon.svg").read_text() == "<svg/>"
        (dst / "applet.js").write_text("b")  # the user's copy is writable
        apply.copy_in(src / "applet.js", dst / "applet.js")  # and can be copied over
        assert (dst / "applet.js").read_text() == "a"
        old = tmp_path / "home" / "old-copy"  # what an older version left: read-only folders
        apply.copy_in(src, old)
        for p in (old / "icons", old):
            p.chmod(0o555)
        apply.remove_tree(old)
        assert not old.exists()
    finally:
        for p in (src, src / "icons"):
            p.chmod(0o755)


# ---------------------------------------------------------------- panel applets: Cinnamon's instance ids

# CaramOS's own panel (the ISO and the 1.5.x migrations): the Start menu and the Control Center are both instance 0.
STOCK = ["panel1:left:0:Cinnamenu@json:0", "panel1:center:0:grouped-window-list@cinnamon.org:1",
         "panel1:right:0:systray@cinnamon.org:2", "panel1:right:1:caramos-printers@caramos:10",
         "panel1:right:3:notifications@cinnamon.org:5", "panel1:right:5:calendar@cinnamon.org:7",
         "panel1:right:6:caramos-control-center@caramos:0", "panel1:right:7:caramos-help@caramos:8",
         "panel1:right:8:cornerbar@cinnamon.org:9"]


def cinnamon_takes_off(old, new):
    """What Cinnamon 6.6 (appletManager.onEnabledAppletsChanged) does when enabled-applets goes from old to new:
    the applets left on the panel that the new list no longer has, and the applets whose settings file it deletes
    (removed without the 'changed' flag while not limited to one instance; only the Control Center is)."""
    def parse(a):
        p = a.split(":")
        return {"panel": p[0], "loc": p[1], "order": int(p[2]), "uuid": p[3], "id": p[4]}

    olds, news = [parse(a) for a in old], [parse(a) for a in new]
    same = lambda a, b: (a["panel"], a["loc"], a["order"]) == (b["panel"], b["loc"], b["order"])
    removed, unchanged = [], []
    for d in news:
        o = next((x for x in olds if (x["uuid"], x["id"]) == (d["uuid"], d["id"])), None)
        if o and not same(o, d):
            removed.append([True, o])
        if o and same(o, d):
            unchanged.append(d["id"])
    for o in olds:
        if o["id"] not in unchanged:
            removed.append([False, o])
        else:
            hit = next((r for r in removed if r[1]["id"] == o["id"]), None)
            if hit:
                hit[0] = False
    gone, wiped = set(), set()
    for changed, o in removed:
        key = (o["uuid"], o["id"])
        if key in gone:
            continue
        gone.add(key)
        if o["uuid"] != "caramos-control-center@caramos" and not changed:
            wiped.add(key)
    left = {(o["uuid"], o["id"]) for o in olds} - gone - {(d["uuid"], d["id"]) for d in news}
    return left, wiped


def test_cinnamon_model_shows_the_ghost_control_center():
    """The model reproduces what the VM showed: the Control Center dropped while the menu (also 0) stays."""
    left, _ = cinnamon_takes_off(STOCK, [a for a in STOCK if "control-center" not in a])
    assert left == {("caramos-control-center@caramos", "0")}


def panel_layouts():
    import apply
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    out = {"stock": STOCK, "caramos(orig)": apply.caramos(orig)["enabled-applets"]}
    for pid in PRESETS:
        p = engine.load_preset(pid)
        if p.get("restore"):
            continue
        sel = engine.resolve(MODS, p["modules"], p["variant"])
        out[pid] = engine.build_look(MODS, sel, p["variant"], orig, p.get("pins"))["enabled-applets"]
    return out


def test_looks_give_each_applet_its_own_instance():
    for name, applets in panel_layouts().items():
        if name == "stock":
            continue
        ids = [a.split(":")[4] for a in applets]
        assert len(ids) == len(set(ids)), f"{name}: instance ids repeat: {applets}"
    ids = [inst for uuid, inst in engine.ITEMS.values()]
    assert len(ids) == len(set(ids))


def test_switching_looks_leaves_no_second_applet_and_keeps_settings():
    """Every look to every look, through apply's first step: nothing stays behind on a panel, and an applet that
    keeps its panel keeps its settings file (the Start menu lost its own on some switches)."""
    import apply
    layouts = panel_layouts()
    for a, cur in layouts.items():
        for b, new in layouts.items():
            pre = apply.first_step(cur, new)
            stays = {(x.split(":")[0], x.split(":")[3], x.split(":")[4]) for x in cur} & \
                    {(x.split(":")[0], x.split(":")[3], x.split(":")[4]) for x in new}
            for step, (old, nxt) in (("first", (cur, pre)), ("second", (pre, new))):
                left, wiped = cinnamon_takes_off(old, nxt)
                assert not left, f"{a} -> {b}, {step} step: {left} stay on the panel"
                lost = {k for k in wiped if any((k[0], k[1]) == (s[1], s[2]) for s in stays)}
                assert not lost, f"{a} -> {b}, {step} step: settings of {lost} deleted"
                # An applet the look moves to another panel is taken off, then added: apply gives its file back.
                back = {(x.split(":")[3], x.split(":")[4]) for x in new}
                if step == "first":
                    assert wiped & back <= set(apply.moved_away(cur, pre, new)), f"{a} -> {b}"
                else:
                    assert not wiped & back, f"{a} -> {b}, second step deletes {wiped & back}"


def test_the_macos_clock_says_the_month_in_the_language_of_the_dates(monkeypatch):
    """The macOS look's clock "Thứ, ngày và giờ" has the Vietnamese "thg" (tháng) in its format: English dates show the
    month's short name instead."""
    import apply
    import words
    p = engine.load_preset("mac-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    assert sel["clock"]["format"] == "%a %e thg %m  %H:%M"
    assert engine.build_look(MODS, sel, "light", orig, None)["clock"] == "%a %e thg %m  %H:%M"
    monkeypatch.setattr(words, "TIME_LANG", "en")
    assert engine.build_look(MODS, sel, "light", orig, None)["clock"] == "%a %e %b  %H:%M"



def test_the_clock_tooltip_says_the_date_the_caramos_way(tmp_path, monkeypatch):
    """A look with its own clock format makes Cinnamon read the tooltip's format too. Its default has no translation:
    "Thứ năm, Tháng 12 10, 17:30". The look writes the date the CaramOS way, and CaramOS's look gives back the user's
    own, also for a kept file from before this key."""
    import apply
    import words
    orig = {"menu": {}, "pins": [], "calendar": {"custom-tooltip-format": "mine"}, "shadows": {},
            "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    sel = engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light")
    assert engine.build_look(MODS, sel, "light", orig, None)["clock-tip"] == "%A, ngày %-e tháng %-m năm %Y"
    monkeypatch.setattr(words, "LANG", "en")  # English words, Vietnamese dates: still the Vietnamese order
    assert engine.build_look(MODS, sel, "light", orig, None)["clock-tip"] == "%A, ngày %-e tháng %-m năm %Y"
    monkeypatch.setattr(words, "TIME_LANG", "en")
    assert engine.build_look(MODS, sel, "light", orig, None)["clock-tip"] == "%A, %B %-e, %Y"
    back = engine.build_look(MODS, engine.resolve(MODS, engine.load_preset(engine.CLASSIC)["modules"], "light"), "light",
                             orig, None)
    assert "clock-tip" not in back and back["calendar"]["custom-tooltip-format"] == "mine"

    monkeypatch.setattr(apply, "SPICES", tmp_path)
    monkeypatch.setattr(apply, "ORIG", tmp_path / "orig.json")
    cal = tmp_path / "calendar@cinnamon.org" / "7.json"
    cal.parent.mkdir()
    cal.write_text(json.dumps({"custom-tooltip-format": {"value": "mine"}, "custom-format": {"value": "%H:%M"}}))
    kept = {"menu": {k: None for k in apply.MENU_KEYS}, "pins": [], "shadows": {}, "lotus-icons": "Auto",
            "calendar": {"use-custom-format": False, "custom-format": ""},
            "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    apply.ORIG.write_text(json.dumps(kept))
    assert apply.save_orig()["calendar"] == {"use-custom-format": False, "custom-format": "",
                                             "custom-tooltip-format": "mine"}
    assert json.loads(apply.ORIG.read_text())["calendar"]["custom-tooltip-format"] == "mine"

def test_window_names_on_the_solid_bar(tmp_path, monkeypatch):
    """"Hiện tên cửa sổ" (Dải liền, design 7.6; in blocks the apps' own, every bar has it): each window its own button
    with its title, as in Windows 7 and 10. Off, and in CaramOS's own look, the taskbar's labels are the user's own."""
    import apply
    o = next(o for o in MODS["taskbar"]["blocks"]["options"] if o["key"] == "apps_labels")
    assert o["default"] is False and "xfce" not in o  # on Xfce the window list takes docklike's place (test_xfce)
    mine = {"title-display": 2, "group-apps": True}
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gwl": mine,
            "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    for pid in ("win-light", "mac-light"):
        for labels, want in ((True, {"title-display": 3, "group-apps": False}), (False, mine)):
            sel = engine.resolve(MODS, active_look(pid, taskbar={"apps_labels": labels})["modules"], "light")
            assert engine.build_look(MODS, sel, "light", orig, None)["gwl"] == want
            css = engine.compose(MODS, sel, "light", build=False)[0]
            assert (".grouped-window-list-button-label" in css) is labels
    # A look of the Windows bar from before the blocks keeps its window names.
    old = engine.resolve(MODS, {"taskbar": {"use": "bar", "labels": True}}, "light")
    assert old["taskbar"]["apps_labels"] is True
    assert apply.caramos(orig)["gwl"] == mine
    assert engine.build_look(MODS, sel, "light", {**orig, "gwl": {}}, None)["gwl"] == {}  # an orig.json from before

    # orig.json from before this option: the taskbar's labels as they are (no look has set them yet).
    monkeypatch.setattr(apply, "SPICES", tmp_path)
    monkeypatch.setattr(apply, "ORIG", tmp_path / "orig.json")
    kept = {"menu": {k: None for k in apply.MENU_KEYS}, "pins": [], "shadows": {}, "lotus-icons": "Auto",
            "calendar": {k: None for k in apply.CAL_KEYS}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    apply.ORIG.write_text(json.dumps(kept))
    assert apply.save_orig()["gwl"] == {"title-display": None, "group-apps": None}  # no settings file: left alone
    apply.ORIG.write_text(json.dumps(kept))
    gwl = tmp_path / "grouped-window-list@cinnamon.org" / "1.json"
    gwl.parent.mkdir()
    gwl.write_text(json.dumps({"title-display": {"value": 2}, "group-apps": {"value": True}}))
    assert apply.save_orig()["gwl"] == mine
    assert json.loads(apply.ORIG.read_text())["gwl"] == mine
    src = (LOOK / "apply.py").read_text(encoding="utf-8")
    assert "if v is not None:  # a key the applet's settings file did not have" in src


def test_a_look_sets_the_pointer_size_only_when_one_is_picked():
    """Cỡ con trỏ (design 7.6, Nâng cao): "Như trong cài đặt Chuột" leaves the account's size alone, so a look never
    undoes a bigger pointer someone needs; every pointer set offers the same sizes up to 48, and 64, 96 where it
    draws them."""
    import apply
    sizes = {json.dumps({**(o := next(o for o in m["options"] if o["key"] == "size")), "choices": o["choices"][:4]},
                        sort_keys=True) for m in MODS["cursor"].values()}
    assert len(sizes) == 1
    p = engine.load_preset("win-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    assert sel["cursor"]["size"] == "mouse"
    assert engine.build_look(MODS, sel, "light", orig, None)["cursor-size"] is None
    sel["cursor"]["size"] = "48"
    assert engine.build_look(MODS, sel, "light", orig, None)["cursor-size"] == 48
    sel["cursor"] = engine.resolve(MODS, {"cursor": {"use": "bibata", "size": "40"}}, "light")["cursor"]
    assert sel["cursor"]["size"] == "mouse"  # not one of the sizes: the default
    # 64 and 96 px for people who see poorly (gap doc 15.2), only on the sets that draw them: Xcursor takes the
    # nearest size a set has, so DMZ (24 to 48) or Fluent (to 48) would not grow.
    sizes = {mid: [c["value"] for c in m["options"][0]["choices"]] for mid, m in MODS["cursor"].items()}
    assert sizes["bibata"][-2:] == ["64", "96"] and sizes["googledot"][-2:] == ["64", "96"]
    assert sizes["mactahoe"][-1] == "64" and sizes["dmz"][-1] == "48" and sizes["fluent"][-1] == "48"
    sel["cursor"] = engine.resolve(MODS, {"cursor": {"use": "bibata", "size": "96"}}, "light")["cursor"]
    assert engine.build_look(MODS, sel, "light", orig, None)["cursor-size"] == 96
    sel["cursor"] = engine.resolve(MODS, {"cursor": {"use": "dmz", "size": "96"}}, "light")["cursor"]
    assert sel["cursor"]["size"] == "mouse"


@pytest.mark.parametrize("installed", [True, False])
def test_caramos_own_pointer_is_the_smooth_busy_one_where_caramos_has_it(installed, monkeypatch, tmp_path):
    """"Bibata đen (CaramOS)" and CaramOS's own look set CaramOS's pointer, Bibata-Modern-Classic-CaramOS (its busy
    pointer turns evenly, H-1269); a CaramOS from before it has only Bibata's own, and keeps that."""
    import apply
    folder = tmp_path / "icons" / apply.CARAMOS_CURSOR
    if installed:
        folder.mkdir(parents=True)
    monkeypatch.setattr(apply, "CARAMOS_CURSOR_DIR", folder)
    want = "Bibata-Modern-Classic-CaramOS" if installed else "Bibata-Modern-Classic"
    assert MODS["cursor"]["bibata"]["set"] == "Bibata-Modern-Classic-CaramOS"
    assert MODS["cursor"]["bibata"]["preview_cursor"] == "Bibata-Modern-Classic"  # the busy pointers only: no arrow
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    sel = engine.resolve(MODS, {**engine.load_preset("win-light")["modules"], "cursor": {"use": "bibata"}}, "light")
    assert engine.build_look(MODS, sel, "light", orig, None)["cursor"] == want
    assert apply.caramos(orig)["cursor"] == want
    monkeypatch.setattr(engine, "STYLES", tmp_path / "no-styles")
    assert engine.own_set(False)["cursor"] == want
    assert apply.own_cursor("Bibata-Modern-Ice") == "Bibata-Modern-Ice"


def test_both_bibata_pointers_are_caramos_own_when_reading_the_desktop(monkeypatch):
    """CaramOS moves the accounts from Bibata's own pointer to its own (migration 20261215130000): neither is a pointer
    changed by hand, nor a change of a locked look for every account."""
    want = {"icons": "caramos-fluent", "cursor": "Bibata-Modern-Classic", "wallpaper": None}
    for now in ("Bibata-Modern-Classic-CaramOS", "Bibata-Modern-Classic"):
        monkeypatch.setattr(engine, "live_parts", lambda: {"icons": "caramos-fluent", "cursor": now})
        assert engine.by_hand({"modules": {}, "set": want}) == {}
        assert engine.by_hand({"modules": {}, "set": {**want, "cursor": "Bibata-Modern-Classic-CaramOS"}}) == {}
    monkeypatch.setattr(engine, "live_parts", lambda: {"icons": "caramos-fluent", "cursor": "Bibata-Modern-Ice"})
    assert engine.by_hand({"modules": {}, "set": want}) == {"cursor": "Bibata-Modern-Ice"}
    key, xkey = "org.cinnamon.desktop.interface cursor-theme", "xsettings /Gtk/CursorThemeName"
    assert engine.same_keys({key: "'Bibata-Modern-Classic'", xkey: "Bibata-Modern-Classic", "a": "1"},
                            {key: "'Bibata-Modern-Classic-CaramOS'", xkey: "Bibata-Modern-Classic-CaramOS", "a": "1"})
    assert not engine.same_keys({key: "'Bibata-Modern-Classic'"}, {key: "'Bibata-Modern-Ice'"})
    assert not engine.same_keys({"a": "Bibata-Modern-Classic"}, {"a": "Bibata-Modern-Classic-CaramOS"})
    assert not engine.same_keys(None, {key: "x"})


def test_a_look_keeps_the_users_font():
    """Cài đặt > Phông chữ: someone who made the text bigger (Be Vietnam Pro 12) kept it only until the next look,
    which wrote Be Vietnam Pro 10 again. No look, CaramOS's own included, sets the font; only "Phông chữ" and "Cỡ
    chữ" picked in Cửa sổ (Nâng cao) do, as the pointer size."""
    import apply
    assert "font" not in apply.caramos({"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}})
    for wid, m in MODS["windows"].items():
        assert all("font" not in s for s in m["set"].values()), wid
    for pid in ("win-light", "mac-dark", "unity-light", "caramos"):
        p = engine.load_preset(pid)
        sel = engine.resolve(MODS, p["modules"], p.get("variant", "light"))
        assert engine.font_pick(sel) is None, pid
        assert "font" not in engine.xfce_look(MODS, sel, p.get("variant", "light"), {"wallpapers": {}}, "", None)


def test_font_and_text_size_picked_in_advanced(tmp_path, monkeypatch):
    """"Phông chữ" and "Cỡ chữ" (Cửa sổ, Nâng cao, design 7.6): the same in every window style, the fonts both
    editions have; a pick changes the family or the size and keeps the rest of the account's font, and the window
    titles move by as much (CaramOS's are 0.5 pt smaller, and bold on Xfce)."""
    import apply
    opts = {json.dumps([o for o in m["options"] if o["key"] in ("font", "font_size")], sort_keys=True)
            for m in MODS["fonts"].values()}
    assert len(opts) == 1
    fonts = [c["value"] for o in json.loads(opts.pop()) if o["key"] == "font" for c in o["choices"]]
    assert fonts == ["system", "Be Vietnam Pro", "Noto Sans", "DejaVu Sans", "Liberation Sans", "Noto Sans Mono",
                     "Liberation Mono", "JetBrains Mono", "IBM Plex Mono"]
    assert apply.split_font("Be Vietnam Pro Bold 10") == ("Be Vietnam Pro", ["Bold"], 10.0)
    assert apply.split_font("Ubuntu Sans 9.5") == ("Ubuntu Sans", [], 9.5)
    assert apply.with_font("Be Vietnam Pro 10", "Noto Sans") == "Noto Sans 10"
    assert apply.with_font("Be Vietnam Pro 12", size="11") == "Be Vietnam Pro 11"
    assert apply.with_font("Be Vietnam Pro Bold 10", "Ubuntu", "12", base=10) == "Ubuntu Bold 12"
    assert apply.with_font("Be Vietnam Pro 9.5", size="12", base=10) == "Be Vietnam Pro 11.5"
    assert apply.with_font("", "Noto Sans") == "Noto Sans 10"
    assert apply.title_font({"size": "11"}, "Be Vietnam Pro 9.5") == "Be Vietnam Pro 10.5"  # titles go with 10 pt
    assert apply.title_font({"family": "Ubuntu"}, "Be Vietnam Pro SemiBold 10") == "Ubuntu SemiBold 10"
    # A pick changes the font the account had before the first pick; "Như trong cài đặt" puts that back.
    monkeypatch.setattr(apply, "FONT_MARK", tmp_path / "font.json")
    font = ["Be Vietnam Pro 12"]  # made bigger in Cài đặt > Phông chữ

    def follow(pick):
        apply.follow_font(pick, font[0], lambda name: font.__setitem__(0, name))
        return font[0]
    assert follow({"family": "Noto Sans"}) == "Noto Sans 12"
    assert follow({"size": "10"}) == "Be Vietnam Pro 10"  # the family back to the account's: not Noto Sans 10
    assert follow({"family": "Ubuntu", "size": "11"}) == "Ubuntu 11"
    assert follow(None) == "Be Vietnam Pro 12" and not apply.FONT_MARK.exists()
    assert follow(None) == "Be Vietnam Pro 12"
    follow({"size": "9"})
    font[0] = "DejaVu Sans 11"  # changed by hand afterwards: the account's own now
    assert follow(None) == "DejaVu Sans 11"
    assert follow({"family": "Noto Sans"}) == "Noto Sans 11"
    apply.FONT_MARK.write_text("{not json")  # a broken mark is no mark
    assert follow({"size": "12"}) == "Noto Sans 12"
    p = engine.load_preset("win-light")
    for font, size, want in (("Noto Sans", "system", {"family": "Noto Sans"}), ("system", "12", {"size": "12"}),
                             ("Ubuntu", "9", {"family": "Ubuntu", "size": "9"})):
        sel = engine.resolve(MODS, active_look("win-light", windows={"font": font, "font_size": size})["modules"],
                             "light")
        assert engine.font_pick(sel) == want
        assert engine.xfce_look(MODS, sel, "light", {"wallpapers": {}}, "", None)["font"] == want


# Every font family CaramOS Looks offers has each Vietnamese letter: fc-list, letter by letter, on a CaramOS 1.5.4 VM
# (16/12) for the fonts CaramOS has; packs.check (fc-query) when the release builds the downloaded ones. Not here, as
# they lack ả, ẳ, ồ... and Vietnamese words then mix two fonts: Ubuntu Sans, Ubuntu, Ubuntu Sans Mono, Ubuntu Mono,
# DejaVu Sans Mono, Fira Code. A new font goes here only after the same check.
VIETNAMESE_FONTS = {"Be Vietnam Pro", "Noto Sans", "DejaVu Sans", "Liberation Sans", "Noto Sans Mono", "Liberation Mono",
                    "JetBrains Mono", "IBM Plex Mono"}


def offered_fonts():
    """{family: the module options offering it}: every font a pick list of any part offers (title fonts included)."""
    import apply
    out = {}
    for slot, mid in all_modules():
        for o in MODS[slot][mid].get("options", []):
            if o["type"] == "choice" and o["key"] in ("font", "mono_font", "title") or o["key"].endswith("_font"):
                for c in o["choices"]:
                    if c["value"] not in ("system", "caramos"):
                        family = apply.split_font(c["value"])[0]
                        out.setdefault(family, set()).add(f"{slot}/{mid}.{o['key']}")
    return out


def test_every_font_offered_has_every_vietnamese_letter():
    fonts = offered_fonts()
    assert {"Be Vietnam Pro", "Noto Sans Mono", "JetBrains Mono"} <= set(fonts)
    assert set(fonts) <= VIETNAMESE_FONTS, {f: sorted(at) for f, at in fonts.items() if f not in VIETNAMESE_FONTS}


def test_a_font_no_longer_offered_still_applies_from_a_saved_look():
    """Ubuntu Sans and Ubuntu left "Phông chữ" (they lack Vietnamese letters): a look saved with one keeps it, but no
    pick list offers it again."""
    for wid, m in MODS["fonts"].items():
        o = next(o for o in m["options"] if o["key"] == "font")
        assert o["retired"] == ["Ubuntu Sans", "Ubuntu"], wid
        assert not set(o["retired"]) & {c["value"] for c in o["choices"]}
        assert engine.clean(o, "Ubuntu Sans", "light") == "Ubuntu Sans"
        assert engine.clean(o, "Comic Sans", "light") == "system"
    sel = engine.resolve(MODS, active_look("win-light", windows={"font": "Ubuntu"})["modules"], "light")
    assert engine.font_pick(sel) == {"family": "Ubuntu"}


def test_a_font_not_downloaded_yet_waits_and_the_window_style_stays(monkeypatch):
    """With no network, a downloaded font picked in Phông chữ is the account's own meanwhile: the window style and the
    other options stay, and Phông chữ is named among the parts that wait (engine.without_missing_sets)."""
    import download
    monkeypatch.setattr(download, "here", lambda key, system=False: not key.startswith("fonts/"))
    sel = engine.resolve(MODS, active_look("caramos-dark", windows={
        "font": "Noto Sans", "mono_font": "JetBrains Mono", "title_buttons": "close"})["modules"], "dark")
    out, missing = engine.without_missing_sets(MODS, sel, "dark")
    assert missing == ["fonts"]
    assert out["fonts"] == {**sel["fonts"], "mono_font": "system"} and out["windows"] == sel["windows"]


def test_fonts_have_a_page_of_their_own_and_old_looks_keep_theirs(tmp_path):
    """Owner (17/12): "làm hết, làm kỹ" — Cửa sổ was "pick one style and lose everything": its four styles had the same
    fonts. The fonts are a part of their own (page Phông chữ); a style change leaves them alone. A look saved before
    (active.json, a .caramos-look, engine.py set windows.font_size) keeps its fonts there; every look as before."""
    import customize
    assert engine.SLOTS.index("fonts") == engine.SLOTS.index("windows") + 1 and list(MODS["fonts"]) == ["fonts"]
    assert customize.PAGE_ORDER.index("fonts") == customize.PAGE_ORDER.index("windows") + 1
    assert '"modules": engine.migrate(self.mods, a["modules"])' in (LOOK / "customize.py").read_text(encoding="utf-8")
    keys = ("font", "font_size", "mono_font", "title")
    assert [o["key"] for o in MODS["fonts"]["fonts"]["options"]] == list(keys)
    for mid, m in MODS["windows"].items():
        assert not {o["key"] for o in m["options"]} & set(keys), mid
        assert m["moved"] == dict.fromkeys(keys, "fonts"), mid
    # The window styles share every option, so a style picked instead of another keeps them all (engine.takes).
    assert len({json.dumps(m["options"], sort_keys=True) for m in MODS["windows"].values()}) == 1
    old = {"use": "fluent", "buttons": "left", "font": "Noto Sans", "font_size": "12", "mono_font": "JetBrains Mono",
           "title": "Noto Sans Bold 10"}
    sel = engine.resolve(MODS, {"windows": old}, "light")
    assert sel["windows"]["buttons"] == "left" and not set(keys) & set(sel["windows"])
    assert {k: sel["fonts"][k] for k in keys} == {k: old[k] for k in keys}
    assert engine.migrate(MODS, {"windows": old})["windows"] == {"use": "fluent", "buttons": "left"}
    # What the page Phông chữ says wins over a value left in Cửa sổ by an older record.
    assert engine.resolve(MODS, {"windows": old, "fonts": {"use": "fonts", "font_size": "9"}}, "light")["fonts"][
        "font_size"] == "9"
    plain = {"windows": {"use": "caramos"}}
    assert engine.migrate(MODS, plain) is plain  # nothing moved: the same record
    raw = json.dumps({"schema": 1, "kind": "caramos-look", "preset": "mac-light", "variant": "light",
                      "modules": {"windows": old}}).encode()
    look, dropped = engine.read_look_json(raw, MODS)
    assert dropped == [] and look["modules"]["fonts"]["title"] == "Noto Sans Bold 10"
    assert look["modules"]["fonts"]["mono_font"] == "JetBrains Mono"
    jsonschema = pytest.importorskip("jsonschema")
    check = jsonschema.Draft202012Validator(json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8")))
    assert not list(check.iter_errors(json.loads(raw)))  # an older file still fits the schema
    # The presets: the title font of the macOS and Windows looks moved with the rest, and builds the same look.
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    for pid, title in (("mac-light", "Be Vietnam Pro SemiBold 10"), ("win-dark", "Be Vietnam Pro 9.5")):
        p = engine.load_preset(pid)
        assert p["modules"]["fonts"] == {"use": "fonts", "title": title} and "title" not in p["modules"]["windows"]
        before = json.loads(json.dumps(p["modules"]))
        before["windows"]["title"] = before.pop("fonts")["title"]  # as the preset was
        for v in VARIANTS:
            new, was = (engine.resolve(MODS, x, v) for x in (p["modules"], before))
            assert new == was
            assert engine.build_look(MODS, new, v, orig, p.get("pins"))["wm-font"] == title
            assert engine.xfce_look(MODS, new, v, orig, "", p.get("pins"))["title"] == title


@pytest.mark.parametrize("pid", PRESETS)
def test_new_wallpaper_options_change_no_preset(pid):
    """"Cách đặt ảnh" and "Biểu tượng trên màn hình nền" at their defaults (the account's own) build the same look as
    a selection without them."""
    p = engine.load_preset(pid)
    if p.get("restore"):
        return
    # Hyprland picks "icons": false on purpose (owner 20/12); the others leave every wallpaper option at its default.
    picked = {"icons"} if pid.startswith("hypr-") else set()
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    for variant in VARIANTS:
        sel = engine.resolve(MODS, p["modules"], variant)
        old = json.loads(json.dumps(sel))
        for key in {"fit", "icons", "blur", "dim", "dark_file", "slideshow"} - picked:
            del old["wallpaper"][key]
        assert engine.build_look(MODS, sel, variant, orig, p.get("pins")) == \
            engine.build_look(MODS, old, variant, orig, p.get("pins"))
        assert engine.xfce_look(MODS, sel, variant, orig, "", p.get("pins")) == \
            engine.xfce_look(MODS, old, variant, orig, "", p.get("pins"))


def test_a_blurred_or_darkened_wallpaper_is_made_once(tmp_path, build_dir):
    """"Làm mờ ảnh" and "Làm tối ảnh": a copy of the picture, made once into build/wall (wallimg), 1080 px high when
    blurred; the picture itself with neither, or when it cannot be read."""
    from PIL import Image, ImageStat
    pic = tmp_path / "ảnh.jpg"
    Image.new("RGB", (2560, 1440), (200, 200, 200)).save(pic)
    sel = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    assert engine.wallpaper_with_effects(sel, pic) == pic
    sel["wallpaper"].update(blur="soft", dim=50)
    made = engine.wallpaper_with_effects(sel, pic)
    assert made.parent == build_dir / "wall" and Image.open(made).size == (1920, 1080)
    assert ImageStat.Stat(Image.open(made).convert("L")).mean[0] == pytest.approx(100, abs=3)
    assert engine.wallpaper_with_effects(sel, pic) == made
    sel["wallpaper"].update(blur="none", dim=20)
    assert Image.open(engine.wallpaper_with_effects(sel, pic)).size == (2560, 1440)  # darkened only: its own size
    assert engine.wallpaper_with_effects(sel, tmp_path / "không có.jpg") == tmp_path / "không có.jpg"
    assert engine.wallpaper_with_effects(sel, None) is None


def test_scroll_bars(tmp_path, monkeypatch):
    """Cửa sổ, "Thanh cuộn": Cinnamon's gtk-overlay-scrollbars while picked, the account's own back once the pick
    goes; the same pick on every style of window."""
    import apply
    for mid, m in MODS["windows"].items():
        assert next(o for o in m["options"] if o["key"] == "scrollbars")["default"] == "system", mid
    sel = engine.resolve(MODS, active_look("win-light", windows={"scrollbars": "always"})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["overlay-scrolling"] is False
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["overlay-scrolling"] is False
    for pid in PRESETS:
        plain = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        assert "overlay-scrolling" not in engine.build_look(MODS, plain, "light", orig, None), pid
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    gs = {"gtk-overlay-scrollbars": "true"}
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, v))
    apply.set_scrollbars(look)
    assert gs == {"gtk-overlay-scrollbars": "false"}
    apply.set_scrollbars({"overlay-scrolling": True})
    assert gs == {"gtk-overlay-scrollbars": "true"}
    apply.set_scrollbars(look)
    apply.set_scrollbars({})
    assert gs == {"gtk-overlay-scrollbars": "true"} and not apply.LOOK_SET.exists()


def test_hot_corner(tmp_path, monkeypatch):
    """Cửa sổ, "Góc nóng" (gap doc 15.3 #3), Cinnamon only: org.cinnamon hotcorner-layout while picked, the corner
    picked on hover and the others off; the account's own back once the pick goes. Xfce has none of its own: the
    plugin's caramos-hot-corner with hot-corner-1 (test_xfce.py), never org.cinnamon's."""
    import apply
    for mid, m in MODS["windows"].items():
        opts = {o["key"]: o for o in m["options"]}
        assert opts["hot_corner"]["default"] == "system" and opts["hot_corner"]["xfce"] == "hot-corner-1", mid
        assert opts["hot_corner_place"]["xfce"] == "hot-corner-1", mid
        assert opts["hot_corner_place"]["applies"] == {"hot_corner": ["scale", "expo", "desktop"]}, mid
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}

    def corners(**w):
        sel = engine.resolve(MODS, active_look("mac-light", windows=w)["modules"], "light")
        return engine.build_look(MODS, sel, "light", orig, None).get("hot-corners")
    assert corners(hot_corner="scale") == \
        "['scale:true:0', 'scale:false:0', 'scale:false:0', 'desktop:false:0']"
    assert corners(hot_corner="desktop", hot_corner_place="bottom-right") == \
        "['expo:false:0', 'scale:false:0', 'scale:false:0', 'desktop:true:0']"
    assert corners(hot_corner="none", hot_corner_place="bottom-right") == \
        "['expo:false:0', 'scale:false:0', 'scale:false:0', 'desktop:false:0']"
    assert corners() is None
    for pid in PRESETS:
        plain = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        assert "hot-corners" not in engine.build_look(MODS, plain, "light", orig, None), pid
    sel = engine.resolve(MODS, active_look("mac-light", windows={"hot_corner": "expo"})["modules"], "light")
    assert "hot-corners" not in engine.xfce_look(MODS, sel, "light", orig, "", None)
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    own = "['expo:true:150', 'scale:false:0', 'scale:false:0', 'desktop:false:0']"
    gs = {"hotcorner-layout": own}
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, v))
    apply.set_hot_corners({"hot-corners": corners(hot_corner="scale", hot_corner_place="top-right")})
    assert gs["hotcorner-layout"] == "['expo:false:0', 'scale:true:0', 'scale:false:0', 'desktop:false:0']"
    apply.set_hot_corners({})
    assert gs["hotcorner-layout"] == own and not apply.LOOK_SET.exists()


def test_what_the_desktop_shows(tmp_path, monkeypatch):
    """Hình nền, "Mục trên màn hình nền" (gap doc 15.2): CaramOS shows only the Trash; another pick writes all four of
    Nemo's keys, so the desktop matches the ticks, and the account's own come back once it is the Trash alone again."""
    import apply
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    for pid in PRESETS:
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert "desktop-items" not in engine.build_look(MODS, sel, "light", orig, None), pid
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"desktop_items": ["home", "trash"]})["modules"],
                         "light")
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["desktop-items"] == {"home": True, "trash": True, "computer": False, "drives": False}
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["desktop-items"] == look["desktop-items"]
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    gs = {"picture-options": "'zoom'", "desktop-layout": "'true::false'", "home-icon-visible": "false",
          "trash-icon-visible": "true", "computer-icon-visible": "true", "volumes-visible": "false"}
    before = dict(gs)
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, v if k.endswith("visible") else f"'{v}'"))
    apply.set_desktop(look)
    assert (gs["home-icon-visible"], gs["trash-icon-visible"], gs["computer-icon-visible"],
            gs["volumes-visible"]) == ("true", "true", "false", "false")
    apply.set_desktop({})
    assert gs == before and not apply.LOOK_SET.exists()


def test_where_notifications_appear(tmp_path, monkeypatch):
    """Khay và trạng thái, "Thông báo hiện ở": Cinnamon's bottom-notifications while picked, the account's own back
    once the pick goes; not a Control Center choice (no copy of it for that alone)."""
    import apply
    sel = engine.resolve(MODS, active_look("win-light", status={"notify_place": "bottom"})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["notify-place"] == "bottom" and "cc-status" not in look
    assert engine.status_choices(MODS, sel) == {}
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["notify-place"] == "bottom"
    plain = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    assert "notify-place" not in engine.build_look(MODS, plain, "light", orig, None)
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    gs = {"bottom-notifications": "false"}
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, v))
    apply.set_notify_place(look)
    assert gs == {"bottom-notifications": "true"}
    apply.set_notify_place({"notify-place": "top"})
    assert gs == {"bottom-notifications": "false"}
    apply.set_notify_place({})
    assert gs == {"bottom-notifications": "false"} and not apply.LOOK_SET.exists()


def test_wallpaper_position_and_desktop_icons(tmp_path, monkeypatch):
    """Hình nền: "Cách đặt ảnh" (Cinnamon's picture-options) and "Biểu tượng trên màn hình nền" (Nemo's desktop): the
    account's own until picked, and back as it was once the pick goes, unless changed by hand meanwhile."""
    import apply
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"fit": "scaled", "icons": False})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert (look["fit"], look["desktop-icons"]) == ("scaled", False)
    assert {k: v for k, v in engine.xfce_look(MODS, sel, "light", orig, "", None).items()
            if k in ("fit", "desktop-icons")} == {"fit": "scaled", "desktop-icons": False}
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    gs = {"picture-options": "'zoom'", "desktop-layout": "'true::false'"}  # icons on the main screen only
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, f"'{v}'"))
    apply.set_desktop(look)
    assert gs == {"picture-options": "'scaled'", "desktop-layout": "'false::false'"}
    apply.set_desktop({"fit": "spanned"})
    assert gs == {"picture-options": "'spanned'", "desktop-layout": "'true::false'"}
    apply.set_desktop({})
    assert gs == {"picture-options": "'zoom'", "desktop-layout": "'true::false'"} and not apply.LOOK_SET.exists()
    apply.set_desktop(look)
    gs["picture-options"] = "'centered'"  # changed in Cài đặt > Hình nền since: the account's own now
    apply.set_desktop({})
    assert gs == {"picture-options": "'centered'", "desktop-layout": "'true::false'"}


def test_files_view_options(tmp_path, monkeypatch):
    """Tệp: "Cách xem", "Cỡ biểu tượng", "Thanh bên", "Đường dẫn" in each Files style, "Như trong cài đặt" by default
    (every preset as before). A pick sets Nemo's own setting (by view for the size), only while picked: the account's
    own comes back after, unless changed by hand meanwhile."""
    import apply
    for mid, m in MODS["files"].items():
        opts = {o["key"]: o for o in m["options"]}
        assert list(opts) == ["view", "icon_size", "sidebar", "path"], mid
        assert all(o["default"] == "system" and o["choices"][0]["value"] == "system" for o in opts.values()), mid
        assert not any("xfce" in o for o in opts.values()), mid  # Nemo and Thunar on Xfce too (xfce.set_files)
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    sel = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    assert "files" not in engine.build_look(MODS, sel, "light", orig, None)
    assert "files" not in engine.xfce_look(MODS, sel, "light", orig, "", None)
    sel = engine.resolve(MODS, active_look("win-light", files={"view": "list", "icon_size": "large", "sidebar": "hide",
                                                                "path": "system"})["modules"], "light")
    want = {"view": "list", "icon_size": "large", "sidebar": "hide"}
    assert engine.build_look(MODS, sel, "light", orig, None)["files"] == want
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["files"] == want
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    own = {("org.nemo.preferences", "default-folder-viewer"): "'icon-view'",
           ("org.nemo.icon-view", "default-zoom-level"): "'standard'",
           ("org.nemo.list-view", "default-zoom-level"): "'smaller'",
           ("org.nemo.compact-view", "default-zoom-level"): "'standard'",
           ("org.nemo.window-state", "start-with-sidebar"): "true",
           ("org.nemo.preferences", "show-location-entry"): "false"}
    gs = dict(own)
    monkeypatch.setattr(apply, "run", lambda *a: gs[(a[-2], a[-1])])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__((s, k), v if v in ("true", "false") else f"'{v}'"))
    apply.set_files(want)
    assert gs == {**own, ("org.nemo.preferences", "default-folder-viewer"): "'list-view'",
                  ("org.nemo.icon-view", "default-zoom-level"): "'large'",
                  ("org.nemo.list-view", "default-zoom-level"): "'small'",
                  ("org.nemo.compact-view", "default-zoom-level"): "'large'",
                  ("org.nemo.window-state", "start-with-sidebar"): "false"}
    apply.set_files({"path": "entry"})
    assert gs == {**own, ("org.nemo.preferences", "show-location-entry"): "true"}
    gs[("org.nemo.preferences", "show-location-entry")] = "false"  # changed in Nemo by hand since: stays so
    gs[("org.nemo.preferences", "default-folder-viewer")] = "'compact-view'"
    apply.set_files(None)
    assert gs == {**own, ("org.nemo.preferences", "default-folder-viewer"): "'compact-view'"}
    assert not apply.LOOK_SET.exists()


def test_menu_caramos_options(tmp_path, monkeypatch):
    """Menu CaramOS (Cinnamenu): "Kiểu menu", "Cỡ biểu tượng", "Cỡ menu", "Nhóm Gần đây", "Như trong cài đặt" by
    default, and "Bỏ nhóm" under "Nâng cao", off. A pick sets Cinnamenu's own setting (both icon sizes, list and
    grid), only while picked: the account's own comes back after, unless changed in the menu's settings meanwhile."""
    import apply
    opts = {o["key"]: o for o in MODS["start-menu"]["cinnamenu"]["options"]}
    # "Số cột" and "Độ trong suốt", shared by the Start menus (17/12), greyed: Cinnamenu cannot; "xfce_menu" hidden
    assert list(opts) == ["view", "icon_size", "size", "recent", "xfce_menu", "columns", "transparency", "flat"]
    assert MODS["start-menu"]["cinnamenu"]["cannot"] == ["columns", "transparency"]
    assert all(opts[k]["default"] == "system" and opts[k]["choices"][0]["value"] == "system"
               for k in ("view", "icon_size", "size", "recent"))
    assert opts["flat"]["default"] is False and opts["flat"]["advanced"]
    # Whisker (xfce.MENU_WHISKER) has neither; caramos-launcher with launcher-3 has both
    assert [k for k, o in opts.items() if o.get("xfce") == "launcher-3"] == ["recent", "flat"]
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    sel = engine.resolve(MODS, active_look("caramos-classic")["modules"], "light")
    assert sel["start-menu"]["use"] == "cinnamenu"
    assert "menu-options" not in engine.build_look(MODS, sel, "light", orig, None)
    assert "menu-options" not in engine.xfce_look(MODS, sel, "light", orig, "", None)
    picks = {"view": "list", "icon_size": "large", "size": "system", "recent": "hide", "flat": True}
    sel = engine.resolve(MODS, active_look("caramos-classic", **{"start-menu": picks})["modules"], "light")
    want = {"view": "list", "icon_size": "large", "recent": "hide", "flat": True}
    assert engine.build_look(MODS, sel, "light", orig, None)["menu-options"] == want
    xl = engine.xfce_look(MODS, sel, "light", orig, "", None)
    assert xl["menu-options"] == want and xl["view"] == 1  # Whisker's list
    other = engine.resolve(MODS, active_look("win-light", **{"start-menu": {"use": "launchpad"}})["modules"], "light")
    assert engine.cinnamenu_options(other) == {}  # only under Menu CaramOS
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    own = {"applications-view-mode": 1, "apps-list-icon-size": 24, "apps-grid-icon-size": 64,
           "custom-menu-width": 800, "custom-menu-height": 530, "show-recents-category": True, "show-categories": True}
    cm = dict(own)
    monkeypatch.setattr(apply, "read_setting", lambda applet, key: cm.get(key))
    monkeypatch.setattr(apply, "write_setting", lambda applet, key, v: cm.__setitem__(key, v))
    apply.set_menu_options(want)
    assert cm == {**own, "applications-view-mode": 0, "apps-list-icon-size": 32, "apps-grid-icon-size": 80,
                  "show-recents-category": False, "show-categories": False}
    apply.set_menu_options({"size": "small"})
    assert cm == {**own, "custom-menu-width": 680, "custom-menu-height": 450}
    cm["custom-menu-width"] = 700  # changed in the menu's settings since: stays so
    apply.set_menu_options(None)
    assert cm == {**own, "custom-menu-width": 700}
    assert not apply.LOOK_SET.exists()

START_SHARED = ("view", "columns", "icon_size", "size", "recent", "transparency", "flat")


def test_the_start_menus_share_one_set_of_options():
    """Owner (17/12): "làm hết, làm kỹ". The four Start menus said "Kiểu menu" here and "Kiểu bảng" there, "Số cột" 1-8
    (default 5) or 5-9 (7), "Gần đây" a choice or a switch. Now one set, the same key, name, choices and range in each;
    a menu that cannot do one shows it greyed with why (engine.module_options, "cannot"). A value set in one menu
    stays for the next (Kiểu menu: Danh sách); every look's menu as before; a look saved before reads as it was."""
    menus = MODS["start-menu"]
    same = ("type", "label", "choices", "min", "max", "unit", "advanced", "retired")
    for key in START_SHARED:
        shapes = {json.dumps({k: o.get(k) for k in same}, sort_keys=True, ensure_ascii=False)
                  for m in menus.values() for o in m["options"] if o["key"] == key}
        assert len(shapes) == 1, key
        assert all(key in [o["key"] for o in m["options"]] for m in menus.values()), key
    by = {o["key"]: o for o in menus["launcher"]["options"]}
    assert (by["view"]["label"]["vi"], by["size"]["label"]["vi"]) == ("Kiểu menu", "Cỡ menu")
    assert (by["columns"]["min"], by["columns"]["max"]) == (1, 9) and by["recent"]["type"] == "choice"
    assert {mid: m.get("cannot", []) for mid, m in menus.items()} == {
        "cinnamenu": ["columns", "transparency"], "launcher": [],
        "launchpad": ["view", "icon_size", "size", "recent", "transparency"], "win11": list(START_SHARED)}
    shown = {o["key"]: o for o in engine.module_options(menus["win11"])}
    assert all(shown[k]["cannot"] == menus["win11"]["name"] for k in START_SHARED)
    assert not shown["pin_rows"].get("cannot")
    cm = {o["key"]: o for o in engine.module_options(menus["cinnamenu"])}
    assert "none" not in [c["value"] for c in cm["icon_size"]["choices"]]
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "for o in engine.module_options(m)" in src and 'tr("{name} không có lựa chọn này")' in src
    # Every look, and each menu at its defaults on it, makes the menu it made before (the defaults are "Mặc định
    # của menu": the launcher's grid, normal size, recent apps shown).
    for pid, variant in itertools.product(PRESETS, VARIANTS):
        for mid in menus:
            chosen = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
            chosen["start-menu"] = {"use": mid, **({"xfce_menu": "whisker"} if pid == "caramos-classic" else {})}
            sel = engine.resolve(MODS, chosen, variant)
            assert engine.launcher_options(sel) == engine.launchpad_options(sel) == engine.winstart_options(sel) == \
                engine.cinnamenu_options(sel) == {}, (pid, mid)
    # A value carried to another menu: done where it can, its own setting where not.
    sel = engine.resolve(MODS, {"start-menu": {"use": "launcher", "view": "list", "icon_size": "small", "size": "large",
                                               "recent": "hide", "columns": 9}}, "light")
    assert engine.launcher_options(sel) == {"view": "list", "columns": 8, "icon-size": 16, "size": "large",
                                            "show-recent": False}
    sel["start-menu"]["use"] = "cinnamenu"
    assert engine.cinnamenu_options(sel) == {"view": "list", "icon_size": "small", "size": "large", "recent": "hide"}
    sel["start-menu"].update(use="launchpad", columns=3)
    assert engine.launchpad_options(sel) == {"columns": 5}
    sel["start-menu"].update(use="cinnamenu", icon_size="none")
    assert "icon_size" not in engine.cinnamenu_options(sel)
    sel["start-menu"].update(use="launcher", view="grid", icon_size="large")
    assert engine.launcher_options(sel)["icon-size"] == 64
    # A look saved before: the launcher's "Mở gần đây" was a switch, its icon sizes pixels.
    old = {"use": "launcher", "view": "grid", "recent": False, "icon_size": "32", "size": "normal"}
    raw = json.dumps({"schema": 1, "kind": "caramos-look", "variant": "light", "modules": {"start-menu": old}})
    look, dropped = engine.read_look_json(raw.encode(), MODS)
    assert dropped == [] and look["modules"]["start-menu"]["recent"] == "hide"
    assert engine.launcher_options(look["modules"]) == {"icon-size": 32, "show-recent": False}
    assert engine.resolve(MODS, {"start-menu": {**old, "recent": True}}, "light")["start-menu"]["recent"] == "show"
    jsonschema = pytest.importorskip("jsonschema")
    check = jsonschema.Draft202012Validator(json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8")))
    assert not list(check.iter_errors(json.loads(raw)))


def test_desktop_icon_size(tmp_path, monkeypatch):
    """"Cỡ biểu tượng trên màn hình nền": Nemo's zoom level of each screen's desktop (desktop-metadata, as its menu
    "Kích thước biểu tượng" writes it), the rest of the file as it is; back as it was once the pick goes."""
    import apply
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"icon_size": "large"})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    assert engine.build_look(MODS, sel, "light", orig, None)["desktop-icon-size"] == "large"
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["desktop-icon-size"] == "large"
    plain = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    assert "desktop-icon-size" not in engine.build_look(MODS, plain, "light", orig, None)
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    meta = tmp_path / "desktop-metadata"
    monkeypatch.setattr(apply, "NEMO_DESKTOP", meta)
    apply.set_desktop_icon_size({"desktop-icon-size": "small"})  # nemo-desktop never ran: the first screen
    assert apply.desktop_zooms() == {"desktop-monitor-0": "2"}
    apply.set_desktop_icon_size({})
    assert apply.desktop_zooms() == {"desktop-monitor-0": None}
    before = ("[desktop-monitor-0]\nnemo-icon-view-keep-aligned=true\n\n[desktop-monitor-1]\n"
              "nemo-icon-view-zoom-level=1\n\n[trash]\nnemo-icon-position=96,34\nmonitor=0\n")
    meta.write_text(before)
    apply.set_desktop_icon_size({"desktop-icon-size": "large"})
    assert apply.desktop_zooms() == {"desktop-monitor-0": "4", "desktop-monitor-1": "4"}
    assert "[trash]\nnemo-icon-position=96,34\nmonitor=0" in meta.read_text()
    apply.set_desktop_icon_size({})
    assert meta.read_text() == before  # each screen's own again
    apply.set_desktop_icon_size({"desktop-icon-size": "normal"})
    apply.set_desktop_zooms({"desktop-monitor-0": "5"})  # Lớn hơn, in the desktop's menu since: it stays
    apply.set_desktop_icon_size({})
    assert apply.desktop_zooms() == {"desktop-monitor-0": "5", "desktop-monitor-1": "3"}
    text = (LOOK / "apply.py").read_text(encoding="utf-8")
    assert text.index("set_desktop_icon_size(look)") < text.index("        restart_nemo_desktop()")


def test_slideshow(tmp_path, monkeypatch):
    """"Tự đổi sang ảnh khác trong cùng thư mục": Cinnamon's slideshow over the folder of the picture set, every N minutes; the
    pictures themselves (no blurred copy); back as it was once off. A picture it moved on to is not "changed by hand"."""
    import apply
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"slideshow": "60", "blur": "soft"})["modules"],
                         "light")
    assert engine.slideshow(sel) == 60 and engine.wallpaper_with_effects(sel, own_jpg(tmp_path)) == own_jpg(tmp_path)
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["slideshow"] == 60
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    gs = {"picture-uri": "'file:///home/a/Ảnh/biển.jpg'", "image-source": "''", "delay": "15",
          "slideshow-enabled": "false"}
    monkeypatch.setattr(apply, "run", lambda *a: gs[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: gs.__setitem__(k, v if k in ("delay", "slideshow-enabled")
                                                                         else f"'{v}'"))
    apply.set_desktop(look)
    assert (gs["image-source"], gs["delay"], gs["slideshow-enabled"]) == ("'directory:///home/a/Ảnh'", "60", "true")
    apply.set_desktop({})
    assert (gs["image-source"], gs["delay"], gs["slideshow-enabled"]) == ("''", "15", "false")
    assert not apply.LOOK_SET.exists()
    was = "file:///home/a/Ảnh/biển.jpg"
    assert engine.same_folder("file:///home/a/Ảnh/núi.jpg", was)
    assert not engine.same_folder("file:///home/b/núi.jpg", was)
    assert engine.same_folder(json.dumps(["/x/a.jpg", "/x/b.jpg"]), json.dumps(["/x/c.jpg"]))


# The window options of building-blocks-gap 9 (Cửa sổ): left out of a look, they are their defaults.
WINDOW_NEW = ("title_buttons", "frame", "frame_width", "frame_color", "corner", "titlebar")


@pytest.mark.parametrize("pid", PRESETS)
def test_new_window_options_change_no_preset(pid):
    """Every look the chooser has stays as it was: the new window options at their defaults (all three buttons, the
    account's monospace font) build the same look as a selection without them (an older .caramos-look)."""
    p = engine.load_preset(pid)
    if p.get("restore"):
        return
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    for variant in VARIANTS:
        sel = engine.resolve(MODS, p["modules"], variant)
        old = json.loads(json.dumps(sel))
        for key in WINDOW_NEW:
            assert key in sel["windows"]
            del old["windows"][key]
        del old["fonts"]["mono_font"]  # on the page Phông chữ since 17/12
        assert engine.build_look(MODS, sel, variant, orig, p.get("pins")) == \
            engine.build_look(MODS, old, variant, orig, p.get("pins"))
        assert engine.xfce_look(MODS, sel, variant, orig, "", p.get("pins")) == \
            engine.xfce_look(MODS, old, variant, orig, "", p.get("pins"))
        assert engine.compose(MODS, sel, variant) == engine.compose(MODS, old, variant)


def test_window_frame_options(frame_themes, tmp_path):
    """"Viền cửa sổ", "Góc cửa sổ", "Thanh tiêu đề": frame_look() names the frame only when one is picked; "Tự động"
    is the style's accent, CaramOS green where that is orange; frames.gtk() makes a copy of the GTK theme whose CSS
    adds the frame's (Muffin draws the frames with it), once, and deletes the others."""
    import frames
    for use in MODS["windows"]:
        keys = [o["key"] for o in MODS["windows"][use]["options"]]
        assert all(k in keys for k in WINDOW_NEW)
    sel = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    assert engine.frame_look(MODS, sel, "light") == {}
    sel["windows"].update(frame="line", frame_width=3, corner="rounder", titlebar="thin")
    spec = engine.frame_look(MODS, sel, "light")["frame"]
    accent = MODS["windows"][sel["windows"]["use"]]["palette"]["light"]["ACCENT"]
    assert spec == {"width": 3, "active": accent if sel["windows"]["use"] != "caramos" else "#2b6a44",
                    "inactive": engine.FRAME_GREY["light"], "corner": 12, "titlebar": "thin",
                    "close": sel["windows"]["use"] == "caramos"}
    sel["windows"].update(use="caramos", frame_color="#3fae6a")
    assert engine.frame_look(MODS, sel, "dark")["frame"]["active"] == "#3fae6a"
    sel["windows"]["frame_color"] = "auto"
    assert engine.frame_look(MODS, sel, "dark")["frame"]["active"] == "#327a50"  # never the orange accent
    css = frames.css({**spec, "close": True})
    assert ".ssd decoration { box-shadow: 0 0 0 3px" in css and ".ssd decoration:backdrop" in css
    assert "border-radius: 12px 12px 0 0" in css and "min-height: 20px" in css
    assert ".ssd.maximized decoration" in css and "button.titlebutton.close { border-radius: 0 12px 0 0; }" in css
    assert frames.css({"width": 0, "corner": None, "titlebar": "on"}).count("{") == 0
    src = tmp_path / "frame-system-themes" / "Mint-Y-Dark"
    for part in ("gtk-3.0", "gtk-4.0", "cinnamon"):
        (src / part).mkdir(parents=True)
    (src / "gtk-3.0" / "gtk.css").write_text("decoration {}")
    (src / "gtk-3.0" / "thumbnail.png").write_bytes(b"png")
    name = frames.gtk("Mint-Y-Dark", spec)
    # "Dark" still in it: Control Center reads the mode there.
    assert re.fullmatch(r"Mint-Y-Dark-CaramOS-Looks-[0-9a-f]{8}", name)
    made = frame_themes / name
    assert (made / "gtk-3.0" / "gtk.css").read_text().startswith(f'@import url("{(src / "gtk-3.0" / "gtk.css").as_uri()}");')
    assert (made / "gtk-4.0").resolve() == src / "gtk-4.0" and not (made / "gtk-3.0" / "gtk-dark.css").exists()
    assert (made / "gtk-3.0" / "thumbnail.png").resolve() == src / "gtk-3.0" / "thumbnail.png"  # its picture in Cài đặt
    assert not (made / "cinnamon").exists()  # not listed among the desktop themes in Cài đặt > Giao diện
    assert frames.gtk("Mint-Y-Dark", spec) == name  # the same frame: made once
    # Every other frame has a name that was never used for another one in the session: Muffin reads a theme once per name
    # (1.6.0 went back and forth between two names, and the third "Góc cửa sổ" showed the first one). One stays on the disk.
    names = {name}
    for corner in (0, 8, None):
        other = frames.gtk("Mint-Y-Dark", {**spec, "corner": corner})
        assert other not in names and [d.name for d in frame_themes.iterdir()] == [other]
        names.add(other)
    assert (src / "gtk-4.0").is_dir()
    assert frames.gtk("Mint-Y-Dark", spec) == name and [d.name for d in frame_themes.iterdir()] == [name]
    (frame_themes / "Mint-Y-Dark-CaramOS-Looks-2").mkdir()  # 1.6.0's name: goes too
    frames.prune()
    assert not list(frame_themes.iterdir())
    assert frames.gtk("Không có", spec) is None


def test_a_gtk_theme_picked_by_hand_over_the_frame(frame_themes, tmp_path, monkeypatch):
    """Cinnamon: a GTK theme picked in Cài đặt > Giao diện while the look's frame is on (another theme, or the bare
    one the copy is made from) is a change by hand: the next look keeps it, without the frame, and the copy goes."""
    import frames
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    src = tmp_path / "frame-system-themes" / "caramos-dark" / "gtk-3.0"
    src.mkdir(parents=True)
    (src / "gtk.css").write_text("decoration {}")
    spec = {"width": 2, "active": "#327a50", "inactive": "#5c5c5c", "corner": 12, "titlebar": "on", "close": False}
    look = {"icons": "Tela-circle-dark", "cursor": "Bibata", "theme": "caramos-dark", "frame": spec}
    want = engine.look_parts(look)
    assert want["windows"] == "caramos-dark-CaramOS-Looks-*"
    assert engine.look_parts({**look, "frame": None})["windows"] == "caramos-dark"
    copy = frames.gtk("caramos-dark", spec)
    now = {"icons": "Tela-circle-dark", "cursor": "Bibata", "wallpaper": None, "windows": copy}
    monkeypatch.setattr(engine, "live_parts", lambda: dict(now))
    assert engine.by_hand({"modules": {}, "set": want}) == {}  # either copy is the look's own
    now["windows"] = "caramos-dark-CaramOS-Looks-2"  # an account that got its look from 1.6.0
    assert engine.by_hand({"modules": {}, "set": want}) == {}
    for picked in ("caramos-dark", "Mint-Y-Aqua"):  # the bare theme too: the frame is gone
        now["windows"] = picked
        assert engine.by_hand({"modules": {}, "set": want}) == {"windows": picked}
    assert frames.is_copy_of("Không-có", "Không-có" + frames.MARK + "*")  # no copy can be made of it: the theme
    kept = engine.keep_by_hand(dict(look), {"windows": "Mint-Y-Aqua"})
    assert kept["keep-theme"] == "Mint-Y-Aqua" and kept["theme"] == "caramos-dark"  # the desktop's theme stays the look's
    text = (LOOK / "apply.py").read_text(encoding="utf-8")
    assert text.index('look.get("keep-theme")') < text.index("frames.gtk(")
    # The unused copy goes (the extension, engine.py frames-unused); the one in use stays.
    frames.unused(copy)
    assert (frame_themes / copy).is_dir()
    import apply
    gs = {"gtk-theme": "Mint-Y-Aqua", "theme": copy}
    monkeypatch.setattr(apply, "run", lambda *a, **kw: f"'{gs[a[-1]]}'")
    monkeypatch.setattr(apply, "gset", lambda schema, key, v: gs.__setitem__(key, v))
    monkeypatch.setattr(engine, "LOCK", tmp_path / "lock")
    engine.commands(["frames-unused"])
    assert not list(frame_themes.iterdir())
    assert gs["theme"] == "Mint-Y-Aqua"  # the window theme named the copy: the GTK theme's name, as a look sets it
    js = (LOOK / "extension" / "caramos-look@caramos" / "extension.js").read_text(encoding="utf-8")
    assert "'frames-unused'" in js and "changed::gtk-theme" in js and frames.MARK.strip("-") in js


def test_title_bar_buttons_and_the_monospace_font(tmp_path, monkeypatch):
    """"Nút trên thanh tiêu đề" (all three, minimise and close, close only) on either side, the new title fonts, and
    "Phông chữ đều" (Terminal, code): the same in every window style."""
    import apply
    keys = ("buttons", "title_buttons")
    opts = {json.dumps([o for o in m["options"] if o["key"] in keys], sort_keys=True) for m in MODS["windows"].values()}
    assert len(opts) == 1
    opts = {o["key"]: o for o in json.loads(opts.pop())}
    opts |= {o["key"]: o for o in MODS["fonts"]["fonts"]["options"] if o["key"] in ("title", "mono_font")}
    assert [c["value"] for c in opts["title_buttons"]["choices"]] == ["all", "min_close", "close"]
    # Only monospace fonts CaramOS has with every Vietnamese letter (fc-list on 1.5.4): Ubuntu Sans Mono, Ubuntu Mono and
    # DejaVu Sans Mono lack some (ả, ẳ, ồ...), which then come from another font.
    assert [c["value"] for c in opts["mono_font"]["choices"]] == ["system", "Noto Sans Mono", "Liberation Mono",
                                                                   "JetBrains Mono", "IBM Plex Mono"]
    assert not opts["mono_font"].get("advanced") and not opts["title_buttons"].get("advanced")  # a page of its own
    titles = [c["value"] for c in opts["title"]["choices"]]
    assert titles[:3] == ["caramos", "Be Vietnam Pro SemiBold 10", "Be Vietnam Pro 9.5"]
    assert all(apply.split_font(t)[2] == 10 for t in titles[3:])  # with 10 pt text (apply.TITLE_BASE)
    for side, which, want in (("right", "all", ":minimize,maximize,close"), ("left", "all", "close,minimize,maximize:"),
                              ("right", "min_close", ":minimize,close"), ("left", "min_close", "close,minimize:"),
                              ("right", "close", ":close"), ("left", "close", "close:")):
        sel = engine.resolve(MODS, active_look("win-light", windows={"buttons": side, "title_buttons": which})[
            "modules"], "light")
        orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
        assert engine.build_look(MODS, sel, "light", orig, None)["buttons"] == want
        xl = engine.xfce_look(MODS, sel, "light", orig, "", None)
        assert xl["buttons"] == side and xl.get("title-buttons") == (None if which == "all" else which)
    sel = engine.resolve(MODS, active_look("win-light", windows={"mono_font": "Noto Sans Mono"})["modules"], "light")
    assert engine.build_look(MODS, sel, "light", orig, None)["mono-font"] == "Noto Sans Mono"
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["mono-font"] == "Noto Sans Mono"
    # Cinnamon: GNOME's monospace font (Terminal reads it); the size stays the account's, none picked puts it back.
    monkeypatch.setattr(apply, "MONO_MARK", tmp_path / "mono-font.json")
    mono = ["'Ubuntu Sans Mono 13'"]
    monkeypatch.setattr(apply, "run", lambda *a: mono[0])
    monkeypatch.setattr(apply, "gset", lambda s, k, v: mono.__setitem__(0, f"'{v}'"))
    apply.set_mono_font("Liberation Mono")
    assert mono[0] == "'Liberation Mono 13'"
    apply.set_mono_font("Noto Sans Mono")
    assert mono[0] == "'Noto Sans Mono 13'"
    apply.set_mono_font(None)
    assert mono[0] == "'Ubuntu Sans Mono 13'" and not apply.MONO_MARK.exists()
    apply.set_mono_font(None)
    assert mono[0] == "'Ubuntu Sans Mono 13'"


def test_next_applet_id_stays_above_the_looks(monkeypatch):
    """Cinnamon numbers an applet the user adds from next-applet-id: it must not reuse an id a look gave out."""
    import apply
    set_to = []
    monkeypatch.setattr(apply, "run", lambda *a, **k: "11")
    monkeypatch.setattr(apply, "gset", lambda schema, key, value: set_to.append((key, value)))
    apply.next_id_above(["panel1:left:0:Cinnamenu@json:0", "panel2:right:4:caramos-control-center@caramos:24"])
    assert set_to == [("next-applet-id", "25")]
    set_to.clear()
    monkeypatch.setattr(apply, "run", lambda *a, **k: "40")
    apply.next_id_above(["panel2:right:4:caramos-control-center@caramos:24"])
    assert set_to == []


def test_settings_of_an_applet_moved_to_another_panel_come_back(tmp_path, monkeypatch):
    """Cinnamon deletes the settings file of an applet it takes off the panel: the Start menu and the clock lost
    the user's own settings whenever a look put them on another panel."""
    import apply
    monkeypatch.setattr(apply.time, "sleep", lambda s: None)
    gone = tmp_path / "Cinnamenu@json" / "0.json"
    gone.parent.mkdir()
    kept = tmp_path / "calendar@cinnamon.org" / "7.json"
    kept.parent.mkdir()
    kept.write_text("written since")
    apply.give_back({gone: b"the user's", kept: b"older"})
    assert gone.read_bytes() == b"the user's"
    assert kept.read_text() == "written since"


def test_only_applets_with_more_instances_lose_their_settings(tmp_path, monkeypatch):
    """Cinnamon keeps the file of an applet limited to one instance (max-instances 1, the default)."""
    import apply
    user, system = tmp_path / "user", tmp_path / "system"
    for d, uuid, meta in ((system, "Cinnamenu@json", {"max-instances": -1}), (system, "one@x", {}),
                          (system, "shadowed@x", {"max-instances": 1}), (user, "shadowed@x", {"max-instances": "3"})):
        (d / uuid).mkdir(parents=True)
        (d / uuid / "metadata.json").write_text(json.dumps(meta))
    monkeypatch.setattr(apply, "APPLETS", (user, system))
    assert apply.multi_instance("Cinnamenu@json")
    assert not apply.multi_instance("one@x")
    assert apply.multi_instance("shadowed@x")
    assert not apply.multi_instance("missing@x")


def test_the_look_keeps_only_small_wallpapers():
    """caramos-ota ships the look: the wallpapers (4 MB) come from the release when a look uses one, the look holds
    a small copy of each for the chooser, and every one has its full and blurred picture in the release set."""
    import apply
    small = sorted((LOOK / apply.WALLS).glob("*.jpg"))
    full = LOOK.parent / "wallpapers" / "caramos-wallpapers"
    assert small and [f.name for f in small] == sorted(f.name for f in (full / apply.WALLS).glob("*.jpg"))
    assert [f.name for f in small] == sorted(f.name for f in (full / "blur").glob("*.jpg"))
    assert all(f.stat().st_size < 60_000 for f in small)
    assert not (LOOK / "blur").exists()
    # The look as tools/build.py makes it: the tests' own __pycache__ (Python writes it when they import the look's
    # modules) is not in it. 2.2 MB: the taskbar in blocks (17/12) and its drawings came in beside the five styles it
    # replaces; their own drawings go once Xfce draws the blocks too.
    # +60 KB for the Hyprland look (19/12); +10 KB for the rules the design system's QA rounds add (20/12: 181 bytes were
    # left, a fix's CSS and its comments are about 1 KB); +10 KB for round 3 (20/12: the marks under running apps on
    # Xfce as Cinnamon's took 5 KB, 3.6 KB were left); +10 KB for the launcher's glass of the wallpaper (20/12:
    # launcher.js finds the blurred picture, wallimg.py makes it, 7.3 KB; main was at the line); +10 KB for the lead's
    # re-check rounds (20/12: the sliders' round end and the calendar's today took 1.6 KB, 0.6 KB were left); +10 KB for
    # the lead's round 2 (20/12: the calendars of macOS and Unity left 0 KB); +15 KB for the Start menus' search of
    # the home folder's files (20/12: homesearch.js, 9 KB, and its use in the three menus); +10 KB for the glass of
    # the macOS Control Center on Xfce (20/12: control-center/tahoe/gtk.css, 10 KB, its colours inline for each variant);
    # +5 KB for the parity fixes of 21/12 (the Control Center button lit while open, no brighter icons on Xfce's bars:
    # 0.5 KB over the line); +25 KB for Xfce's lock screen (21/12: greeter.py, 18 KB, the message drawn on the login
    # screen's picture as Cinnamon places it, and the root side that checks what it is given); +2 KB for the Control
    # Center's light and dark on Xfce (21/12: the panel starts again when gtk.css changes and the look did not start it)
    # +5 KB on 21/12: the chooser as a page for CaramOS's first-login welcome.
    # +6 KB for Feedback & Help as the plugin's button on Xfce (21/12, X8: its icon size, CaramOS's own panels, CSS)
    # +50 kB on 21/12: the chooser's pictures of five looks, light and dark, on both editions
    # +16 KB on 21/12 (G6): Xfce draws each block apart in its own colour, corners and outline (xfce_block_islands)
    # +12 KB on 22/12: the Windows 11 pointers' module and pictures, and a link so X finds a downloaded pointer set
    # +4 KB on 22/12: the launcher's pinned apps and their right-click menu
    # +4 KB on 24/12: the three Start menus draw the files of a search alone, not the apps again with them
    # +4 KB on 24/12: those files wait for the mouse button, and the best match stays the one chosen (homesearch.js)
    # +10 KB on 24/12: "Đưa ra màn hình nền", "Gỡ cài đặt" and the power button in the launcher (5.5 KB, 2 KB were left)
    # +10 KB on 24/12: the person's own wallpaper kept through every look, CaramOS cổ điển in the dark, menukey.js (11 KB, 6 KB were left)
    # +10 KB on 24/12: the same right click in the Windows 11 Start and Launchpad (appmenu.js, 9 KB, 6 KB were left)
    # +12 KB on 24/12: a look on Xfce comes back after CaramOS was purged and installed again (xfce.bars_untouched)
    # +4 KB on 24/12: on Xfce the files the purge set aside go back to their places (xfce.put_back_set_aside)
    # +6 KB on 24/12: the same on Cinnamon, from the values the purge took out of dconf (apply.put_back_set_aside)
    # +1 KB on 24/12: the bars' heights that Cinnamon wrote over the look's go back once (engine.heights_again, 3.6 KB)
    # +4 KB on 24/12: an Xfce installed beside CaramOS Cinnamon keeps its own bar (engine.xfce_beside)
    # +4 KB on 24/12: and gets it back once, where 1.6.0 broke it (engine.mend_beside)
    # 24/12: the two lists above meet in the patch 1.7.0.1, 2,536,784 bytes then
    assert sum(f.stat().st_size for f in LOOK.rglob("*") if f.is_file() and "__pycache__" not in f.parts) < 2_540_000


def test_launchpad_reads_the_blurred_wallpapers_where_they_land():
    import apply
    import download
    js = (LOOK / "launchpad.js").read_text()
    # Next to "Hình nền giao diện" in the set, the account's own download or the one for every account.
    assert apply.WALLPAPERS.name == apply.SYSTEM_WALLPAPERS.name == "caramos-wallpapers"
    assert f"=== '{apply.WALLPAPERS.name}'" in js and "[set, 'blur'," in js
    assert download.SYSTEM_FOLDERS["wallpapers"] / "caramos-wallpapers" == apply.SYSTEM_WALLPAPERS


def test_backgrounds_list_the_downloaded_wallpapers_only(tmp_path, monkeypatch):
    import apply
    monkeypatch.setattr(apply, "BG_FOLDERS", tmp_path / "user-folders.lst")
    monkeypatch.setattr(apply, "WALLPAPERS", tmp_path / "caramos-wallpapers")
    apply.BG_FOLDERS.write_text(f"/home/u/Ảnh\n{apply.HERE / apply.WALLS}\n{apply.STATE / apply.WALLS}\n")
    apply.walls_folder(True)  # not downloaded: nothing to list, and the small copies are never listed
    assert apply.BG_FOLDERS.read_text() == "/home/u/Ảnh\n"
    (apply.WALLPAPERS / apply.WALLS).mkdir(parents=True)
    apply.walls_folder(True)
    assert apply.BG_FOLDERS.read_text() == f"/home/u/Ảnh\n{apply.WALLPAPERS / apply.WALLS}\n"
    apply.walls_folder(False)
    assert apply.BG_FOLDERS.read_text() == "/home/u/Ảnh\n"


# ---------------------------------------------------------------- after an update: the copies made again

def fake_system(root, mark):
    """Stand-ins for the system applets the looks copy and patch, each with what the patches look for, plus `mark`."""
    import apply
    gwl = root / "grouped-window-list@cinnamon.org"
    gwl.mkdir(parents=True)
    (gwl / "appGroup.js").write_text(f"{apply.GWL_FIXED}\nthis.actor.height = 40 * global.ui_scale;\n"
                                     f"{apply.GWL_WIDTH}\n// {mark}\n")
    cc = root / "caramos-control-center@caramos"
    cc.mkdir()
    anchors = dict.fromkeys([a for a, _ in apply.CC_APPLET + getattr(apply, "CC_QUICK", [])
                             + getattr(apply, "CC_STATUS_PATCHES", [])] + ["        this.actor.add_child(box);\n"])
    (cc / "applet.js").write_text("\n".join(anchors) + f"\n// {mark}\n")
    (cc / "stylesheet.css").write_text(f"/* {mark} */\n")
    cal = root / "calendar@cinnamon.org"
    cal.mkdir()
    (cal / "calendar.js").write_text(f"x\n// CARAMOS_LUNAR_START\nvar lunar = '{mark}';\n// CARAMOS_LUNAR_END\n"
                                     + "\n".join(a for a, _ in getattr(apply, "CAL_CALENDAR", [])) + "\n")
    (cal / "applet.js").write_text("\n".join(a for a, _ in getattr(apply, "CAL_APPLET", [])) + f"\n// {mark}\n")
    menu = root / "Cinnamenu@json" / "5.8"
    menu.mkdir(parents=True)
    (menu / "display.js").write_text("\n".join(a for a, _ in apply.START_DISPLAY) + f"\n// {mark}\n")
    anchors = dict.fromkeys([apply.START_APPLET[0]] + [a for a, _ in apply.LP_APPLET + apply.KEY_KEPT])
    anchors = [a for a in anchors if not any(a != b and a in b for b in anchors)]  # each once
    (menu / "applet.js").write_text("\n".join(anchors) + f"\n// {mark}\n")
    (menu / "settings-schema.json").write_text(json.dumps({"layout": {"type": "section", "keys": ["sidebar-placement"]}}))
    notif = root / "notifications@cinnamon.org"
    notif.mkdir()
    (notif / "applet.js").write_text("\n".join(a for a, _ in getattr(apply, "NOTIF_PATCHES", [])) + f"\n// {mark}\n")
    return gwl, cc, cal / "calendar.js", root / "Cinnamenu@json"


@pytest.fixture
def copies(tmp_path, monkeypatch):
    import apply
    gwl, cc, cal, menu = fake_system(tmp_path / "sys", "v1")
    user = tmp_path / "home" / "applets"
    for name, value in (("GWL_SYS", gwl), ("CC_SYS", cc), ("CAL_JS", cal), ("CMENU_SYS", menu),
                        ("GWL_USER", user / gwl.name), ("CC_USER", user / cc.name), ("CMENU_USER", user / menu.name),
                        ("TODAY_USER", user / "caramos-today@caramos"), ("CAL_USER", user / cal.parent.name),
                        ("NOTIF_JS", tmp_path / "sys" / "notifications@cinnamon.org" / "applet.js"),
                        ("NOTIF_USER", user / "notifications@cinnamon.org"),
                        ("STATE", tmp_path / "home" / "state"),
                        ("TRASH", tmp_path / "home" / "applications" / "caramos-trash.desktop"),
                        ("LOCALE", tmp_path / "home" / "locale")):
        monkeypatch.setattr(apply, name, value)
    return apply



XLETS = [LOOK / "caramos-today", ROOT / "applets" / "caramos-appname@caramos", LOOK / "extension" / "caramos-look@caramos"]


def test_the_applet_names_are_english_with_vietnamese_where_cinnamon_reads_it(copies):
    """Cinnamon shows an applet's metadata name in System Settings and in "Remove '…'" on the panel, translated with
    the catalog named after the applet in ~/.local/share/locale: "Hôm nay" showed on English Cinnamon."""
    import gettext
    apply = copies
    names = json.loads((LOOK / "xlet-names.json").read_text(encoding="utf-8"))
    metas = [json.loads((d / "metadata.json").read_text(encoding="utf-8")) for d in XLETS]
    assert sorted(m["uuid"] for m in metas) == sorted(names)
    assert {m["uuid"] for m in metas} >= {d.name for d in (ROOT / "applets").iterdir()}  # a new applet gets one too
    apply.xlet_names()
    for m in metas:
        for key in ("name", "description"):
            assert m[key] == names[m["uuid"]][key]["en"] and not re.search(r"[À-ỹđĐ]", m[key])
        vi = gettext.translation(m["uuid"], str(apply.LOCALE), languages=["vi_VN", "vi"])
        assert vi.gettext(m["name"]) == names[m["uuid"]]["name"]["vi"]
        assert vi.gettext(m["description"]) == names[m["uuid"]]["description"]["vi"]
        assert vi.gettext("Remove") == "Remove"
        assert not list(apply.LOCALE.glob(f"en*/LC_MESSAGES/{m['uuid']}.mo"))  # English stays the metadata's


def test_the_applet_catalogs_are_written_once_and_never_through_a_link(copies, tmp_path):
    apply = copies
    apply.xlet_names()
    mo = apply.LOCALE / "vi" / "LC_MESSAGES" / "caramos-today@caramos.mo"
    before = mo.stat()
    apply.xlet_names()
    assert (mo.stat().st_ino, mo.stat().st_mtime_ns) == (before.st_ino, before.st_mtime_ns)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.write_text("x")
    mo.unlink()
    mo.symlink_to(elsewhere)
    apply.xlet_names()
    assert elsewhere.read_text() == "x" and not mo.is_symlink() and mo.read_bytes().startswith(b"\xde\x12\x04\x95")
    apply.refresh_copies()  # an update that renamed an applet
    assert mo.is_file()


def test_a_catalog_that_cannot_be_written_does_not_stop_a_look(copies, monkeypatch, tmp_path):
    apply = copies
    blocker = tmp_path / "file"
    blocker.write_text("")
    monkeypatch.setattr(apply, "LOCALE", blocker / "locale")
    apply.xlet_names()

def test_the_windows_start_finds_its_sleep_icon(copies):
    """winstart.js shows Sleep with ~/.local/share/caramos/look/ws-sleep-symbolic.svg: the copy puts it there."""
    apply = copies
    import re
    js = (LOOK / "winstart.js").read_text(encoding="utf-8")
    where = re.search(r"SLEEP_ICON = GLib\.build_filenamev\(\[GLib\.get_home_dir\(\), '([^']+)'\]\)", js)[1]
    assert where == ".local/share/caramos/look/ws-sleep-symbolic.svg"
    apply.start_copy(False, False, True)
    assert (apply.STATE / "ws-sleep-symbolic.svg").read_bytes() == (LOOK / "ws-sleep-symbolic.svg").read_bytes()


def test_today_options(copies):
    """"Hôm nay": "Ngày âm lịch" (on) and "Thứ" (in full, or short: T4 / Wed). Those not at their default go to
    today.json, which the applet reads when it starts; at the defaults (every preset) there is no file."""
    apply = copies
    opts = {o["key"]: o for o in MODS["today"]["today"]["options"]}
    lunar = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "lunar")  # one switch, Đồng hồ's (17/12)
    assert (lunar["type"], lunar["default"]) == ("switch", True)
    assert [c["value"] for c in opts["weekday"]["choices"]] == ["full", "short"] and opts["weekday"]["default"] == "full"
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    for pid in ("win-light", "caramos", "mac-light"):
        sel = engine.resolve(MODS, active_look(pid)["modules"], "light")
        assert engine.today_options(sel) == {} and "today-options" not in engine.build_look(MODS, sel, "light", orig, None)
    sel = engine.resolve(MODS, active_look("win-light", today={"lunar": False, "weekday": "short"})["modules"], "light")
    assert engine.build_look(MODS, sel, "light", orig, None)["today-options"] == {"lunar": False, "weekday": "short"}
    sel = engine.resolve(MODS, active_look("win-light", today={"weekday": "short"})["modules"], "light")
    assert engine.today_options(sel) == {"weekday": "short"}
    apply.today_options({"lunar": False})
    assert json.loads(apply.TODAY_OPTIONS.read_text()) == {"lunar": False}
    apply.today_options({})
    assert not apply.TODAY_OPTIONS.exists()
    apply.today_copy(True)
    js = (apply.TODAY_USER / "applet.js").read_text()
    assert "'caramos', 'look', 'today.json'" in js and "SHORT_DAYS" in js
    assert "this._lunar.visible = this._options.lunar !== false;" in js
    assert "icon.visible = this._options.moon !== false;" in js  # "Hình trăng" off
    assert (opts["moon"]["type"], opts["moon"]["default"], opts["moon"]["xfce"]) == ("switch", True, "today-2")
    sel = engine.resolve(MODS, active_look("win-light", today={"moon": False})["modules"], "light")
    assert engine.today_options(sel) == {"moon": False}
    assert "['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7']" in js


def test_refresh_makes_the_copies_again_from_the_updated_applets(copies):
    apply = copies
    apply.gwl_copy(True)
    apply.start_copy(False, True)  # the Launchpad menu
    apply.cc_copy(True)
    apply.today_copy(True)
    apply.cal_copy(True)
    for f in (apply.GWL_SYS / "appGroup.js", apply.CC_SYS / "applet.js", apply.CAL_JS, apply.CAL_JS.parent / "applet.js",
              apply.CMENU_SYS / "5.8" / "applet.js"):
        f.write_text(f.read_text().replace("v1", "v2"))
    assert apply.refresh_copies() == []
    assert "v2" in (apply.GWL_USER / "appGroup.js").read_text()
    assert apply.GWL_FIXED not in (apply.GWL_USER / "appGroup.js").read_text()
    assert apply.GWL_GAP in (apply.GWL_USER / "appGroup.js").read_text()  # "Khoảng cách giữa icon"
    assert "v2" in (apply.CC_USER / "applet.js").read_text()
    assert "v2" in (apply.TODAY_USER / "lunar.js").read_text()
    assert "v2" in (apply.CAL_USER / "applet.js").read_text() and "caramos-pill" in (apply.CAL_USER / "applet.js").read_text()
    menu = apply.CMENU_USER / "5.8"
    assert "v2" in (menu / "applet.js").read_text() and (menu / "launchpad.js").exists()
    keys = json.loads((menu / "settings-schema.json").read_text())
    assert apply.LP_KEY in keys and apply.START_KEY not in keys and apply.WS_KEY not in keys  # the same switches


def test_refresh_drops_a_copy_whose_patch_no_longer_fits(copies):
    """A Control Center changed so much that the macOS patch has nothing to hold on to: the stock one runs."""
    apply = copies
    apply.gwl_copy(True)
    apply.cc_copy(True)
    (apply.CC_SYS / "applet.js").write_text("// rewritten\n")
    assert apply.refresh_copies() == ["caramos-control-center@caramos"]
    assert not apply.CC_USER.exists()
    assert (apply.GWL_USER / "appGroup.js").exists()
    # The calendar of the date pill too: the stock calendar (no lunar date on the bar) runs.
    apply.cal_copy(True)
    (apply.CAL_JS.parent / "applet.js").write_text("// rewritten\n")
    assert apply.refresh_copies() == ["calendar@cinnamon.org"]
    assert not apply.CAL_USER.exists()


def test_refresh_makes_no_copy_a_look_did_not_make(copies):
    apply = copies
    assert apply.refresh_copies() == []
    assert not apply.GWL_USER.parent.exists()
    assert not apply.TRASH.exists()


def test_refresh_gives_the_docks_trash_its_english_name(copies):
    """A Dock look applied before CaramOS Looks spoke English wrote a Trash with only "Thùng rác"."""
    apply = copies
    apply.TRASH.parent.mkdir(parents=True)
    apply.TRASH.write_text("[Desktop Entry]\nType=Application\nName=Thùng rác\nExec=nemo trash:///\n", encoding="utf-8")
    assert apply.refresh_copies() == []
    assert apply.TRASH.read_text(encoding="utf-8") == apply.TRASH_TEXT


@pytest.fixture
def user_files(tmp_path, monkeypatch):
    import apply
    conf = tmp_path / "config"
    conf.mkdir()
    monkeypatch.setattr(engine, "CONF", conf)
    monkeypatch.setattr(engine, "ACTIVE", conf / "active.json")
    monkeypatch.setattr(engine, "CSS_OUT", conf / "cinnamon.css")
    monkeypatch.setattr(engine, "ENGINE_MARK", conf / "engine")
    monkeypatch.setattr(apply, "STATE", tmp_path / "state")
    monkeypatch.setattr(apply, "REFRESHED", tmp_path / "state" / "refreshed")
    monkeypatch.setattr(apply, "USER_GTK", tmp_path / "gtk-3.0" / "gtk.css")
    monkeypatch.setattr(apply, "LN_OPTIONS", conf / "launcher.json")
    monkeypatch.setattr(apply, "refresh_copies", lambda: [])
    monkeypatch.setattr(engine, "extension_files", lambda: False)
    # What a purge of CaramOS set aside in the account running the tests stays there; test_cinnamon_set_aside.py and
    # test_xfce_set_aside.py have accounts of their own.
    import xfce
    monkeypatch.setattr(apply, "put_back_set_aside", lambda: None)
    monkeypatch.setattr(xfce, "put_back_set_aside", lambda: False)
    return apply


def test_refresh_writes_the_stylesheets_again(user_files):
    apply = user_files
    p = engine.load_preset("mac-light")
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": "mac-light", "restore": False, "variant": "light",
                                         "modules": sel, "labels": "dark"}))
    engine.CSS_OUT.write_text("/* old */")
    apply.USER_GTK.parent.mkdir()
    apply.USER_GTK.write_text(apply.MARK + "\n/* old */")
    engine.refresh()
    css, gtk = engine.compose(MODS, sel, "light", build=False, labels="dark")
    assert engine.CSS_OUT.read_text() == css
    assert apply.USER_GTK.read_text() == apply.MARK + "\n" + gtk
    assert engine.DESKTOP_LABELS["dark"] in gtk  # the labels the wallpaper asked for, not the variant's
    apply.USER_GTK.write_text(apply.MARK + "\n/* old */" + engine.XFCE_WRAPPER_PLAIN)  # Xfce, a bar with a strip
    apply.REFRESHED.unlink()
    engine.refresh()
    assert apply.USER_GTK.read_text() == apply.MARK + "\n" + gtk + engine.XFCE_WRAPPER_PLAIN
    assert apply.REFRESHED.exists()
    assert engine.ENGINE_MARK.read_text() == str(engine.HERE / "engine.py")  # for the extension's repairs


@pytest.mark.parametrize("name", ["hypr-dark", "hypr-light", "caramos", "caramos-dark"])
def test_refresh_tells_the_launcher_about_the_power_button(user_files, monkeypatch, name):
    """An account that put its look on with 1.6.0 has a launcher.json without "power": the login after the update writes
    it again, or the square search box of the Hyprland look got the round power button."""
    apply = user_files
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    p = engine.load_preset(name)
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": name, "restore": False, "variant": p["variant"],
                                         "modules": sel}))
    old = engine.launcher_options(sel)  # what 1.6.0 wrote
    apply.launcher_options(old)
    engine.refresh()
    new = json.loads(apply.LN_OPTIONS.read_text()) if apply.LN_OPTIONS.exists() else {}
    assert new == old | ({"power": False} if name.startswith("hypr") else {})


def test_refresh_puts_the_moon_of_sleep_in_place_on_xfce(user_files, monkeypatch):
    """caramos-launcher draws "Ngủ" with it, and only a change of look wrote it before."""
    apply = user_files
    monkeypatch.setattr(engine, "desktop", lambda: "xfce")
    monkeypatch.setattr(engine, "refresh_layer", lambda *a: None)
    monkeypatch.setattr("xfce.parts_here", lambda: True)  # CaramOS's own Xfce, not one beside CaramOS Cinnamon
    p = engine.load_preset("caramos")
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": "caramos", "restore": False, "variant": p["variant"],
                                         "modules": sel}))
    engine.refresh()
    assert (apply.STATE / "ws-sleep-symbolic.svg").read_bytes() == (LOOK / "ws-sleep-symbolic.svg").read_bytes()


def test_the_looks_gtk_css_is_written_only_when_it_changes(user_files):
    """~/.config/gtk-3.0/gtk.css: every open GTK app reads it again when it changes, so the same text is not written
    again; a file of the person's own stays as it is, Xfce's line for a bar's strip with it (engine.xfce_user_gtk)."""
    apply = user_files
    text = engine.xfce_user_gtk("/* look */", {"strips": True})
    apply.user_gtk(text)
    before = apply.USER_GTK.stat().st_mtime_ns
    os.utime(apply.USER_GTK, ns=(before - 10**9, before - 10**9))
    apply.user_gtk(text)
    assert apply.USER_GTK.stat().st_mtime_ns == before - 10**9 and apply.USER_GTK.read_text() == text
    apply.user_gtk(engine.xfce_user_gtk("/* look */", {"strips": False}))
    assert engine.XFCE_WRAPPER_PLAIN not in apply.USER_GTK.read_text()
    apply.user_gtk(None)  # CaramOS's own look
    assert not apply.USER_GTK.exists()
    mine = "/* mine */\n.window { color: red; }\n"
    apply.USER_GTK.write_text(mine)
    with pytest.raises(SystemExit):
        apply.user_gtk(text)
    apply.user_gtk(None)
    assert apply.USER_GTK.read_text() == mine


def test_refresh_leaves_the_users_own_gtk_css_and_a_restored_look(user_files):
    apply = user_files
    engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": "caramos", "restore": True, "variant": "light",
                                         "modules": {}}))
    engine.CSS_OUT.write_text("")
    apply.USER_GTK.parent.mkdir()
    apply.USER_GTK.write_text("/* mine */")
    engine.refresh()
    assert engine.CSS_OUT.read_text() == "" and apply.USER_GTK.read_text() == "/* mine */"


def test_refresh_makes_the_start_menus_glass_again(user_files, build_dir, tmp_path, monkeypatch):
    """The Start menu takes no blurred copy older than its picture, and an update of CaramOS's wallpapers gives them a new
    time: the menu was solid until the look was chosen again (rehearsal of CaramOS 1.7.0, 23/12). "Xong" in the
    first-run window changes no wallpaper and notes none: CaramOS's pictures that had a glass get it again then."""
    import wallimg
    walls, asked = tmp_path / "walls", []
    walls.mkdir()
    day, night = engine.OWN_DAY[0], engine.OWN_NIGHT
    for name in ("own.jpg", day, night):
        (walls / name).touch()
    monkeypatch.setattr(engine, "OWN_WALLPAPER_DIRS", (str(walls),))
    monkeypatch.setattr(wallimg, "glass", lambda path: asked.append(pathlib.Path(path).name))
    glasses = build_dir / "wall"

    def refresh(wallpaper, start_menu="launcher", had=()):
        """The pictures whose glass a refresh asks for: the look put `wallpaper` on (None: it left the one that was
        there), and there is a glass of the pictures `had`."""
        asked.clear()
        shutil.rmtree(glasses, ignore_errors=True)
        glasses.mkdir(parents=True)
        for name in had:
            (glasses / wallimg.glass_name(walls / name)).touch()
        modules = {**engine.load_preset("caramos-dark")["modules"], "start-menu": {"use": start_menu}}
        engine.ACTIVE.write_text(json.dumps({"schema": 1, "restore": False, "variant": "dark", "modules": modules,
                                             "set": {"wallpaper": wallpaper and (walls / wallpaper).as_uri()}}))
        engine.refresh()
        return sorted(asked)

    both = sorted((day, night))
    assert refresh(night) == both, "both halves: Control Center swaps them"
    assert refresh("own.jpg") == ["own.jpg"]
    assert refresh(None, had=both) == both and refresh(None, had=(night,)) == [night]
    assert refresh(None) == [], "a picture that had none costs the login nothing"
    assert refresh(night, "cinnamenu", had=both) == [], "no launcher, no glass"


def test_refresh_runs_once_per_update_even_when_it_fails(user_files, monkeypatch):
    apply = user_files

    def broken():
        raise RuntimeError("no")
    monkeypatch.setattr(apply, "refresh_copies", broken)
    with pytest.raises(RuntimeError):
        engine.refresh()
    assert apply.REFRESHED.exists()


def test_the_installed_extension_wins_over_an_old_copy(tmp_path, monkeypatch):
    src, system, user = (tmp_path / n / "caramos-look@caramos" for n in ("app", "system", "user"))
    src.mkdir(parents=True)
    (src / "extension.js").write_text("new")
    (src / "metadata.json").write_text("{}")
    for name, value in (("EXT_SRC", src), ("EXT_SYS", system), ("EXT_DST", user)):
        monkeypatch.setattr(engine, name, value)
    # Not installed (running from a tree): a copy in the user's folder.
    assert engine.extension_files() and (user / "extension.js").read_text() == "new"
    assert not engine.extension_files()
    # An older one installed: the copy stays, it shadows the old one.
    system.mkdir(parents=True)
    (system / "extension.js").write_text("old")
    (system / "metadata.json").write_text("{}")
    assert not engine.extension_files() and user.exists()
    # The same one installed: the copy goes, Cinnamon loads the installed one.
    (system / "extension.js").write_text("new")
    assert engine.extension_files() and not user.exists()
    assert not engine.extension_files()


# ---------------------------------------------------------------- Hoàn tác and "Giữ giao diện này?"

@pytest.fixture
def looks(tmp_path, monkeypatch):
    """The engine's files in a temporary folder, and run() recording instead of changing a desktop."""
    conf = tmp_path / "look"
    for name, value in (("CONF", conf), ("ACTIVE", conf / "active.json"), ("HISTORY", conf / "history"),
                        ("PENDING", conf / "pending"), ("LOCK", conf / "lock")):
        monkeypatch.setattr(engine, name, value)
    ran, said = [], []

    def run(chosen, variant, pins=None, restore=False, dry=False, preset_id=None, keep=True, hand=engine.HAND,
            partial=False, css_late=False):
        run.partial = partial
        new = {"schema": 1, "preset": preset_id, "restore": restore, "variant": variant, "modules": chosen,
               **({"pins": pins} if pins else {})}
        run.hand = hand
        if keep:
            engine.remember(new)
        conf.mkdir(parents=True, exist_ok=True)
        engine.ACTIVE.write_text(json.dumps(new))
        ran.append(new)
    monkeypatch.setattr(engine, "run", run)
    monkeypatch.setattr(engine, "notify", lambda *a: said.append(a))
    return ran, said


def look(n):
    return {"preset": f"p{n}", "restore": False, "variant": "light", "modules": {"taskbar": {"use": "dock", "n": n}}}


def test_each_change_keeps_the_look_before(looks):
    engine.run(look(1)["modules"], "light", preset_id="p1")
    first = json.loads(engine.history()[0].read_text())
    assert first == {k: engine.OWN[k] for k in engine.LOOK_KEYS if k in engine.OWN}  # the user's own desktop
    engine.run(look(1)["modules"], "light", preset_id="p1")  # the same again: nothing new to go back to
    assert len(engine.history()) == 1
    for n in range(2, 14):
        engine.run(look(n)["modules"], "light", preset_id=f"p{n}")
    kept = [json.loads(f.read_text()) for f in engine.history()]
    assert len(kept) == engine.HISTORY_KEEP
    assert [k["preset"] for k in kept] == [f"p{n}" for n in range(3, 13)]


def test_undo_goes_back_one_look_at_a_time(looks):
    ran, _ = looks
    engine.run(look(1)["modules"], "light", preset_id="p1")
    engine.run(look(2)["modules"], "light", preset_id="p2")
    engine.undo()
    assert ran[-1]["preset"] == "p1" and ran[-1]["modules"] == look(1)["modules"]
    engine.undo()
    assert ran[-1]["restore"] is True  # back to the desktop before any look (orig.json)
    with pytest.raises(SystemExit) as e:
        engine.undo()
    assert e.value.code == engine.NOTHING_TO_UNDO
    assert len(ran) == 4  # going back added nothing to go back to


def test_going_back_to_caramos_own_look_records_its_parts(capsys, monkeypatch):
    # Hoàn tác to the desktop before any look (engine.OWN has no parts): the record and CaramOS Looks show CaramOS's look,
    # not the first module of every part.
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "X-Cinnamon")
    engine.run({}, "light", restore=True, dry=True, preset_id=engine.CLASSIC)
    shown, _ = json.JSONDecoder().raw_decode(capsys.readouterr().out)
    assert shown["selection"] == engine.resolve(MODS, engine.load_preset(engine.CLASSIC)["modules"], "light")
    # the classic islands, in blocks: three islands apart
    tb = shown["selection"]["taskbar"]
    assert tb["use"] == "blocks" and tb["joined"] is False and tb["start_color"] != "none" and \
        shown["selection"]["topbar"]["use"] == "none"


def test_a_change_never_kept_goes_back_once(looks, monkeypatch):
    ran, said = looks
    engine.run(look(1)["modules"], "light", preset_id="p1")
    engine.run(look(2)["modules"], "light", preset_id="p2")
    engine.undo(pending=True)  # nothing waits for "Giữ"
    assert ran[-1]["preset"] == "p2"
    import time
    engine.PENDING.write_text(json.dumps({"engine": "/x/engine.py", "since": time.time() - 600}))
    engine.undo(pending=True)
    assert ran[-1]["preset"] == "p1" and not engine.PENDING.exists() and said
    engine.undo(pending=True)  # a second login, or CaramOS Looks opened after the extension went back
    assert ran[-1]["preset"] == "p1"


def test_a_failed_going_back_is_not_tried_at_every_login(looks, monkeypatch):
    ran, _ = looks
    engine.run(look(1)["modules"], "light", preset_id="p1")
    engine.run(look(2)["modules"], "light", preset_id="p2")
    engine.PENDING.write_text(json.dumps({"engine": "/x/engine.py", "since": 0}))

    def broken(*a, **kw):
        raise OSError("disk full")
    monkeypatch.setattr(engine, "run", broken)
    with pytest.raises(OSError):
        engine.undo(pending=True)
    assert not engine.PENDING.exists() and len(engine.history()) == 2  # Hoàn tác can still go back by hand


def test_going_back_waits_for_the_question(looks, monkeypatch):
    """Cinnamon restarted while CaramOS Looks still asks: the extension's undo waits, and CaramOS Looks's "Giữ" wins."""
    ran, _ = looks
    engine.run(look(1)["modules"], "light", preset_id="p1")
    engine.run(look(2)["modules"], "light", preset_id="p2")
    import time
    engine.PENDING.write_text(json.dumps({"engine": "/x/engine.py", "since": time.time()}))
    waited = []
    monkeypatch.setattr(time, "sleep", lambda s: (waited.append(s), engine.PENDING.unlink()))  # "Giữ" meanwhile
    engine.undo(pending=True)
    assert 15 < waited[0] <= engine.PENDING_WAIT
    assert ran[-1]["preset"] == "p2"


def test_the_window_applies_through_stdin(looks, monkeypatch):
    import io
    ran, _ = looks
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({**look(5), "pins": ["firefox.desktop"]})))
    engine.commands(["apply"])
    assert ran[-1]["preset"] == "p5" and ran[-1]["pins"] == ["firefox.desktop"]
    assert len(engine.history()) == 1  # kept the look before
    assert engine.run.hand == ()  # without "follow" (an older window): the look sets every part, as before
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({**look(6), "follow": ["icons"]})))
    engine.commands(["apply"])
    assert engine.run.hand == ("cursor", "wallpaper", "windows")  # the parts not picked again keep a change by hand


def test_a_run_under_way_is_seen(monkeypatch, tmp_path):
    """CaramOS Looks's window waits for a run() of another process before it reads the parts changed by hand: active.json
    comes before the settings, and the icons, pointer and wallpaper not set yet read as changed by hand."""
    import subprocess
    import sys
    monkeypatch.setattr(engine, "APPLYING", tmp_path / "applying")
    assert not engine.applying()
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        engine.APPLYING.write_text(str(child.pid))
        assert engine.applying()
    finally:
        child.kill()
        child.wait()
    assert not engine.applying(), "a run that died leaves its file: not under way"
    engine.APPLYING.write_text("")
    assert not engine.applying()


def test_parts_changed_by_hand(monkeypatch, tmp_path):
    """Design 7.16: what a person changed outside CaramOS Looks (icons, pointer, wallpaper) is found by comparing with
    what the look set, and a look applied over it leaves those parts as they are."""
    import apply
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/srv/Ảnh"))
    look = {"icons": "MacTahoe-light", "cursor": "MacTahoe", "bg": "Hình nền giao diện/Sóng sáng.jpg"}
    want = engine.look_parts(look)
    assert want["wallpaper"] == "file:///srv/%E1%BA%A2nh/H%C3%ACnh%20n%E1%BB%81n%20giao%20di%E1%BB%87n/" \
                                "S%C3%B3ng%20s%C3%A1ng.jpg"  # as apply.py writes picture-uri
    now = {**want, "wallpaper": "file:///srv/%E1%BA%A2nh/con%20m%C3%A8o.jpg"}
    monkeypatch.setattr(engine, "live_parts", lambda: dict(now))
    assert engine.by_hand({"modules": {}, "set": want}) == {"wallpaper": now["wallpaper"]}
    assert engine.by_hand({"modules": {}, "set": want, "restore": True}) == {}  # CaramOS's own look
    assert engine.by_hand({"modules": {}}) == {}  # applied before CaramOS Looks kept track
    assert engine.by_hand({"modules": {}, "set": {**want, "wallpaper": None}}) == {}  # the look left it
    assert engine.hand_picture(now["wallpaper"]) == pathlib.Path("/srv/Ảnh/con mèo.jpg")
    kept = engine.keep_by_hand(dict(look), {"wallpaper": now["wallpaper"], "icons": "Papirus"})
    assert kept == {"icons": "Papirus", "cursor": "MacTahoe", "bg": None, "keep-bg": True}
    # Without a picture of its own a look puts back the one from before the first look: keep-bg comes first.
    for f in ("apply.py", "xfce.py"):
        text = (LOOK / f).read_text(encoding="utf-8")
        assert text.index('look.get("keep-bg")') < text.index('look.get("bg")'), f


@pytest.mark.parametrize("change, big", [
    ({"preset": "other"}, True),
    ({"modules": {"taskbar": {"use": "bar"}}}, True),
    ({"modules": {"taskbar": {"use": "dock", "autohide": "intellihide"}}}, True),
    ({"modules": {"taskbar": {"use": "dock", "icon": 64}}}, False),
    ({"modules": {"taskbar": {"use": "dock", "position": "top"}}}, True),  # the bar to the top edge
    ({"modules": {"taskbar": {"use": "dock"}, "icons": {"use": "fluent"}}}, False),
    ({"preset": "mac-dark", "variant": "dark"}, False),  # Sáng hay tối: the same bars
    ({"variant": "dark"}, False),  # an edited look keeps its preset when it turns dark
    ({"preset": "win-dark", "variant": "dark"}, True),
    ({"preset": "caramos", "restore": True}, True),
])
def test_big_changes_ask_to_be_kept(change, big):
    old = {"preset": "mac-light", "variant": "light", "modules": {"taskbar": {"use": "dock"}}}
    assert engine.big_change(old, {**old, **change}) is big


@pytest.mark.parametrize("a, b, big", [
    ("mac-light", "mac-dark", False), ("win-light", "win-dark", False), ("unity-light", "unity-dark", False),
    ("mac-light", "win-light", True), ("caramos", "mac-dark", True), ("unity-dark", "caramos", True),
])
def test_light_or_dark_of_a_look_is_a_small_change(a, b, big):
    """As CaramOS Looks compares them: every part resolved, with all its options."""
    mods = engine.load_modules()

    def chosen(pid):
        p = engine.load_preset(pid)
        return {"preset": pid, "variant": p["variant"], "modules": engine.resolve(mods, p["modules"], p["variant"])}
    assert engine.big_change(chosen(a), chosen(b)) is big


# Owner 19/12: CaramOS's own look went ChromeOS-like (a see-through pill shelf 4 px off the edges, the tray in groups,
# a see-through menu of every app, the turning star fruit). The tests of the parts at their defaults keep checking
# them on the CaramOS look without those choices; test_the_caramos_look_is_like_chromeos checks the look itself.
GLASS = {"taskbar": ("bar_transparency", "tray_split", "float", "bar_radius"),
         "start-menu": ("transparency", "flat", "view", "groups", "pinned")}


def before_glass(pid, modules):
    """A copy of a preset's parts; CaramOS's own without its ChromeOS-like choices (GLASS)."""
    modules = json.loads(json.dumps(modules))
    if pid in ("caramos", "caramos-dark"):
        for slot, keys in GLASS.items():
            for k in keys:
                modules.get(slot, {}).pop(k, None)
        modules["start-button"]["icon"] = "khe-circle"
    return modules


def active_look(pid, **changes):
    """A look as active.json has it: every part resolved."""
    mods = engine.load_modules()
    p = engine.load_preset(pid)
    modules = before_glass(pid, p["modules"])
    for slot, values in changes.items():
        modules.setdefault(slot, {}).update(values)
    return {"schema": 1, "preset": pid, "restore": False, "variant": p["variant"],
            "modules": engine.resolve(mods, modules, p["variant"])}


def test_a_look_turns_dark_with_its_pair():
    mods = engine.load_modules()
    new = engine.with_variant(mods, active_look("win-light"), "dark")
    assert new["preset"] == "win-dark" and new["variant"] == "dark"
    assert engine.resolve(mods, new["modules"], "dark") == \
        engine.resolve(mods, engine.load_preset("win-dark")["modules"], "dark")
    assert not engine.big_change(active_look("win-light"), {**new, "modules": engine.resolve(mods, new["modules"], "dark")})


def test_an_edited_look_keeps_its_parts_in_the_dark():
    mods = engine.load_modules()
    light = active_look("mac-light", topbar={"use": "none"})
    assert engine.edited(mods, light)
    new = engine.with_variant(mods, light, "dark")
    assert new["preset"] == "mac-dark" and new["variant"] == "dark" and new["modules"]["topbar"]["use"] == "none"
    # what the user left alone follows the dark look: its wallpaper and its white Start logo
    sel = engine.resolve(mods, new["modules"], "dark")
    assert sel["wallpaper"]["file"] == "Sóng xanh tối.jpg" and engine.start_logo(mods, sel, "dark")[0].stem == "khe-white"
    # colours chosen for light go back to the dark default: the module's, or the dark look's own (the Dock's 84 %)
    dark = engine.blocks_look(mods, engine.load_preset("mac-dark")["modules"])
    for slot, chosen in new["modules"].items():
        for o in mods[slot][chosen["use"]].get("options", []):
            if isinstance(o["default"], dict) and o["key"] in chosen:
                assert chosen[o["key"]] == dark[slot][o["key"]], (slot, o["key"])
    assert sel["taskbar"]["apps_transparency"] == 84


def test_space_between_icons_on_the_bar_and_the_dock():
    """"Khoảng cách giữa icon" (Nâng cao, design 7.6; the apps' own in blocks): the taskbar sets its buttons' padding
    to none itself and makes them the icon and 16 px wide, so the look gives the width (-caramos-gap, read by the
    taskbar's copy) and the drawings under the icons are that wide; on Xfce docklike's padding. 16 px is the width
    they always had."""
    o = next(o for o in MODS["taskbar"]["blocks"]["options"] if o["key"] == "apps_gap")
    assert (o["default"], o["min"], o["max"], o["step"], o.get("advanced")) == (16, 4, 32, 2, True)
    for preset in ("win-light", "mac-light"):
        for gap in (16, 4, 32):
            sel = engine.resolve(MODS, active_look(preset, taskbar={"apps_gap": gap})["modules"], "light")
            css = engine.compose(MODS, sel, "light", build=False)[0]
            assert f"-caramos-gap: {gap}px;" in css
    # Xfce: tests/test_xfce.py, test_an_app_every_icon_and_gap_px_on_every_xfce_bar
    # The marks of the solid bar stay under the icon: in the middle of its icon + gap wide drawing.
    for gap in (16, 32, 4):
        sel = engine.resolve(MODS, active_look("win-light", taskbar={"apps_gap": gap})["modules"], "light")
        env = blocks_svg_env(sel)
        focus = engine.render((ROOT / "look/modules/taskbar/blocks/h-f.svg.in").read_text(encoding="utf-8"), env, "f")
        assert f'width="{24 + gap}"' in focus and f'x="{(24 + gap) // 2 - 8}"' in focus, gap
    # The Unity bar is vertical: its buttons are as wide as the bar, and the taskbar keeps their padding there. The
    # space goes above and below the tiles, drawn for 10 px (as before) and moved to the middle of the taller button.
    for gap, shift in ((10, "0"), (6, "-2"), (32, "11")):
        unity = engine.resolve(MODS, active_look("unity-light", taskbar={"apps_gap": gap})["modules"], "light")
        assert unity["taskbar"]["position"] == "left"
        css = engine.compose(MODS, unity, "light", build=False)[0]
        assert "-caramos-gap: " not in css and "-caramos-tile: " not in css and f"padding: {gap // 2}px 0;" in css
        # Xfce: each button as tall as Cinnamon's, the same drawing behind it (test_the_unity_launcher_is_drawn_as_on_cinnamon)
        xcss = engine.compose_xfce(MODS, unity, "light")
        assert f"padding: {gap // 2 + 1}px 0 {max(0, gap - gap // 2 - 1)}px 2px;" in xcss
        assert f"background-size: 64px {48 + gap}px;" in xcss
        env = blocks_svg_env(unity)
        for name in ("n", "h", "r", "f", "rh", "fh"):
            svg = engine.render((ROOT / "look/modules/taskbar/blocks" / f"v-{name}.svg.in").read_text(encoding="utf-8"),
                                env, name)
            assert f'height="{48 + gap}"' in svg and f'<g transform="translate(0 {shift})">' in svg, (gap, name)
            ET.fromstring(svg)


def blocks_svg_env(sel, variant="light"):
    """What the drawings of the taskbar in blocks are rendered with (engine.compose)."""
    m = MODS["taskbar"]["blocks"]
    lay = [lay for _s, b, _o, lay in engine.bars(MODS, sel) if b["slot"] == "taskbar"][0]
    palette = MODS["windows"][sel["windows"]["use"]]["palette"][variant]
    vars_ = engine.by_variant(m["vars"], variant)
    return {**palette, **vars_, "VARIANT": variant, **sel["taskbar"],
            **engine.blocks_env(sel["taskbar"], lay, palette, vars_, variant)}


def test_the_solid_bar_at_the_top():
    """"Vị trí" (design 7.6; the whole bar's in blocks): bottom, as before, top or left. Cinnamon has one panel an
    edge, so a bar on top takes the top bar's place; the top bar comes back with the bar at the bottom. On top the
    line and the rounded corners go to the bar's lower side and the marks to the screen's side."""
    o = next(o for o in MODS["taskbar"]["blocks"]["options"] if o["key"] == "position")
    assert o["default"] == "bottom" and [c["value"] for c in o["choices"]] == ["bottom", "top", "left"]
    assert not o.get("advanced")
    chosen = {**engine.load_preset("mac-light")["modules"], "taskbar": {"use": "bar", "position": "top"}}
    sel = engine.resolve(MODS, chosen, "light")
    assert sel["topbar"]["use"] == "none" and chosen["topbar"]["use"] == "menubar"
    lay = engine.layout(MODS, sel)
    assert lay["panels-enabled"] == ["1:0:top"]
    assert any(a.endswith("Cinnamenu@json:0") for a in lay["enabled-applets"])  # Start back on the bar
    css = engine.compose(MODS, sel, "light", build=False)[0]
    bar = css[css.index("taskbar: blocks"):]
    bar = bar[:bar.index("/* =====", 10)] if "/* =====" in bar[10:] else bar
    assert ".panel-bottom" not in bar and "#panel.panel-top {" in bar
    assert "border-bottom: 1px solid" in bar and "border-radius: 0px;" in bar
    focus = engine.render((ROOT / "look/modules/taskbar/blocks/h-f.svg.in").read_text(encoding="utf-8"),
                          blocks_svg_env(sel), "f")
    assert 'y="0" width="16" height="3"' in focus and 'y="3"' in focus  # the mark at the top, the plate below it
    bottom = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    focus = engine.render((ROOT / "look/modules/taskbar/blocks/h-f.svg.in").read_text(encoding="utf-8"),
                          blocks_svg_env(bottom), "f")
    assert 'y="36" width="16" height="3"' in focus  # as before, at the foot of its 39 px button
    assert engine.layout(MODS, bottom)["panels-enabled"] == ["1:0:bottom"]
    # Xfce: the panel on the top edge, the window list's marks at its top.
    panels = engine.xfce_layout(MODS, sel)
    # the bar on the top edge, its middle (the Start button and the apps) in a panel of its own in the middle of it
    assert [(p["slot"], p["position"], p["length"]) for p in panels] == [("taskbar", engine.XFCE_EDGES["top"], 100),
                                                                         ("taskbar", 9, 1)]
    labels = engine.resolve(MODS, active_look("win-light", taskbar={"position": "top", "apps_labels": True})["modules"],
                            "light")
    xcss = engine.compose_xfce(MODS, labels, "light")
    assert "background-position: center top;" in xcss and "center bottom" not in xcss
    # the line under it xfce4-panel's own, in Cinnamon's colour (taskbar/blocks/gtk.css)
    assert "@define-color caramos_bar_line" in xcss
    assert "border-bottom-color: @caramos_bar_line;" in engine.compose(MODS, labels, "light", build=False)[1]
    import xfce
    dock = engine.xfce_look(MODS, sel, "light", {"wallpapers": {}}, "", None)["dock"]
    assert xfce.docklike_values(dock)["indicatorOrientation"] == "3"  # docklike's marks at the top too
    dock = engine.xfce_look(MODS, bottom, "light", {"wallpapers": {}}, "", None)["dock"]
    assert xfce.docklike_values(dock)["indicatorOrientation"] == "1"



def test_the_top_bar_comes_back_with_the_bar_at_the_bottom(tmp_path):
    """active.json holds the parts resolved, so the top bar a bar on top took has to wait in the record itself
    ("under"), through a save, a dark turn and the bar going back down; a .caramos-look file leaves it out."""
    import zipfile
    mods = engine.load_modules()
    look = active_look("mac-light", taskbar={"use": "bar"}, topbar={"color": "#fafafa", "appname": False})
    up = {**look, "modules": engine.resolve(mods, {**look["modules"], "taskbar": {**look["modules"]["taskbar"],
                                                                               "position": "top"}}, "light")}
    assert up["modules"]["topbar"]["use"] == "none"
    saved = json.loads(json.dumps(up))  # active.json, then read again (engine.py set, CaramOS Looks)
    again = engine.resolve(mods, saved["modules"], "light")
    assert again == up["modules"] and again["topbar"]["under"]["appname"] is False
    dark = engine.with_variant(mods, saved, "dark")
    dark_sel = engine.resolve(mods, dark["modules"], "dark")
    assert dark_sel["topbar"]["use"] == "none"
    for rec, v, colour in ((saved, "light", "#fafafa"), (dict(dark, modules=dark_sel), "dark", "#000000")):
        down = engine.resolve(mods, {**rec["modules"], "taskbar": {**rec["modules"]["taskbar"], "position": "bottom"}},
                              v)
        assert down["topbar"]["use"] == "menubar" and "under" not in down["topbar"], v
        assert down["topbar"]["appname"] is False and down["topbar"]["color"] == colour, v  # dark: its own colour
    # A top bar of the user's own choice, none, stays none; a bad "under" is left out.
    none = engine.resolve(mods, {**look["modules"], "topbar": {"use": "none"}}, "light")
    assert none["topbar"] == {"use": "none"}
    for bad in ("x", {"use": "nope"}, {"use": "none"}):
        assert engine.resolve(mods, {**saved["modules"], "topbar": {"use": "none", "under": bad},
                                     "taskbar": {"use": "bar"}}, "light")["topbar"] == {"use": "none"}, bad
    engine.export_look(saved, tmp_path / "a.caramos-look")
    with zipfile.ZipFile(tmp_path / "a.caramos-look") as z:
        assert json.loads(z.read("look.json"))["modules"]["topbar"] == {"use": "none"}
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'if slot == "topbar" and mid != "none" and tb.get("position") == "top":' in src


@pytest.mark.parametrize("pid, colour, ink", [
    ("mac-light", None, "#1d1d1f"),  # MacTahoe's panels are white on this light strip
    ("mac-dark", None, "#f5f5f7"),
    ("win-light", None, "#1b1b1b"),
    ("win-light", "#1f3a2b", "#ffffff"),  # a deep colour picked in light mode
    ("win-dark", "#e8f3ec", "#1b1b1b"),
])
def test_the_bar_writes_in_its_own_ink(pid, colour, ink):
    """Once the bar holds the clock and the tray (no top bar, or the bar on top), its text and tray icons are in the
    look's ink, or the opposite one on a colour of the other tone."""
    p = engine.load_preset(pid)
    modules = json.loads(json.dumps(p["modules"]))
    modules["taskbar"] = {"use": "bar", "position": "top", **({"color": colour} if colour else {})}
    sel = engine.resolve(MODS, modules, p["variant"])
    css = engine.compose(MODS, sel, p["variant"], build=False)[0]
    bar = css[css.index("taskbar: blocks"):]
    rule = bar[bar.index("#panel.panel-top #panelRight,\n.caramos-look .panel-top .panelRight .applet-box"):]
    assert rule[:rule.index("}")].rstrip().endswith(f"color: {ink};"), (pid, colour)
    xcss = engine.compose_xfce(MODS, sel, p["variant"], None, None)
    for name in ("#systray-3 {", "#systray-3 button {"):
        rule = xcss[xcss.index(name):]
        assert f"color: {ink};" in rule[:rule.index("}")], (pid, colour, name)
    assert f"#clock-button label {{\n  color: {ink};" in xcss

def test_a_bar_offers_five_colours_in_its_tone():
    """Design 7.6: "Màu thanh", five colours besides the look's own. Pale where the look's own colour is light (the
    theme writes dark text on it), deep where it is dark, so the text always reads."""
    seen = 0
    for slot, mid in all_modules():
        for o in MODS[slot][mid].get("options", []):
            if o.get("swatches") is not True:
                continue
            assert o["type"] == "color" and not o.get("advanced"), (slot, mid)
            seen += 1
            for v in VARIANTS:
                own = engine.by_variant(o["default"], v)
                tone = engine.by_variant(o.get("tone", o["default"]), v)  # an "auto" colour names its tone
                assert own != "auto" or o.get("auto") and tone != "auto", (mid, o["key"])
                s = engine.swatches(o, v)
                assert list(s) == ["green", "caramel", "blue", "rose", "stone"] and own not in s.values()
                assert all(engine.light_colour(c) == engine.light_colour(tone) for c in s.values()), (mid, v)
    # the bar, the dock, the Unity bar, the top bar, the shelf and its pills, the islands; and the plate behind the app
    # in use on the five taskbars; the taskbar in blocks: its bar, each block, the app in use, the tray's pills
    assert seen == 18
    for pale, deep in engine.SWATCHES.values():
        assert engine.light_colour(pale) and not engine.light_colour(deep)
    unity = next(o for o in MODS["taskbar"]["unity"]["options"] if o["key"] == "color")
    assert engine.swatches(unity, "light") == engine.swatches(unity, "dark")  # dark in light mode too: deep both ways
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'if t == "color" and o.get("swatches"):' in src and "def _swatch_row" in src


def test_the_status_says_applying_once_the_download_is_done():
    """A look with sets to download: "Đang tải … 10,5 / 10,5 MB" stayed up the whole minute the look was then being
    applied. Once all is there the status goes back to what the window is doing ("Đang áp dụng…")."""
    import ast
    import types
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_downloading")
    ns = {"tr": lambda s: s, "megabytes": lambda n: f"{n / 1e6:.1f}"}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "customize.py", "exec"), ns)
    shown = []
    covered = []
    win = types.SimpleNamespace(busy_status="Đang áp dụng…", status=types.SimpleNamespace(set_label=shown.append),
                                _busy=covered.append)
    ns["_downloading"](win, 2_900_000, 10_500_000)
    ns["_downloading"](win, 10_500_000, 10_500_000)
    assert shown == ["Đang tải phần còn thiếu của kiểu này… 2.9 / 10.5 MB", "Đang áp dụng…"]
    assert covered == shown  # the cover over the window says the same (test_the_window_waits_while_a_look_applies)
    assert "self.busy_status = status" in src
    # Once applied, the cards and parts whose sets came with it lose their "Tải … MB".
    fin = src[src.index("    def _finished(self, code, err, done):"):src.index("    def _downloading(")]
    assert fin.index("done(code, err)") < fin.index("self._refresh_notes()")


def test_the_chooser_says_changing_once_the_download_is_done():
    """The first-login chooser the same way: "Đang tải … 9,8 / 9,8 MB" stayed under the cards while the look was put
    on the screen afterwards; it goes back to "Đang chuyển sang giao diện macOS…"."""
    import ast
    import types
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name == "_downloading")
    ns = {"tr": lambda s: s, "megabytes": lambda n: f"{n / 1e6:.1f}"}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "firstrun.py", "exec"), ns)
    shown = []
    win = types.SimpleNamespace(busy_status="Đang chuyển sang giao diện macOS…",
                                status=types.SimpleNamespace(set_label=shown.append))
    ns["_downloading"](win, 2_900_000, 9_800_000)
    ns["_downloading"](win, 9_800_000, 9_800_000)
    assert shown == ["Đang tải bộ biểu tượng và theme cho giao diện này… 2.9 / 9.8 MB",
                     "Đang chuyển sang giao diện macOS…"]
    assert "self.status.set_label(self.busy_status)" in src[src.index("    def _run(self):"):src.index("    def work")]


def test_a_bar_colour_picked_stays_in_the_dark():
    mods = engine.load_modules()
    bar = next(o for o in mods["taskbar"]["blocks"]["options"] if o["key"] == "bar_color")
    light = active_look("win-light", taskbar={"bar_color": engine.swatches(bar, "light")["green"]})
    assert light["modules"]["taskbar"]["use"] == "blocks"
    dark = engine.with_variant(mods, light, "dark")
    assert dark["modules"]["taskbar"]["bar_color"] == engine.swatches(bar, "dark")["green"] == "#1f3a2b"
    again = engine.with_variant(mods, {**dark, "modules": engine.resolve(mods, dark["modules"], "dark")}, "light")
    assert engine.resolve(mods, again["modules"], "light")["taskbar"]["bar_color"] == "#dcebe0"
    other = engine.with_variant(mods, active_look("win-light", taskbar={"bar_color": "#123456"}), "dark")
    assert other["modules"]["taskbar"]["bar_color"] == "#123456"  # any other colour stays as picked


def test_control_center_dark_mode_goes_through_the_engine(looks, monkeypatch):
    ran, _ = looks
    engine.ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    engine.ACTIVE.write_text(json.dumps(active_look("mac-light")))
    engine.commands(["variant", "dark"])
    assert ran[-1]["preset"] == "mac-dark" and ran[-1]["variant"] == "dark"
    assert len(engine.history()) == 1  # Hoàn tác goes back to light
    engine.commands(["variant", "dark"])  # already dark: nothing to do
    assert len(ran) == 1
    engine.ACTIVE.write_text(json.dumps(engine.OWN))
    with pytest.raises(SystemExit) as e:
        engine.commands(["variant", "light"])
    assert e.value.code == engine.NOT_A_LOOK and len(ran) == 1


def test_control_center_moves_the_windows_taskbar_through_the_engine(looks):
    ran, _ = looks
    engine.ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    engine.ACTIVE.write_text(json.dumps(active_look("win-light")))
    engine.commands(["set", "taskbar.align=left"])  # Control Center's Taskbar tile: the apps, with Start, to the left
    tb = ran[-1]["modules"]["taskbar"]
    assert ran[-1]["preset"] == "win-light" and tb["apps_place"] == tb["start_place"] == "left"
    assert ran[-1]["modules"]["start-menu"]["use"] == "win11"  # only the one option changes
    assert len(engine.history()) == 1  # Hoàn tác moves it back
    engine.commands(["set", "taskbar.align=left"])  # already there: nothing to do
    assert len(ran) == 1
    with pytest.raises(SystemExit) as e:
        engine.commands(["set", "taskbar.align=right"])  # not one of the choices
    assert e.value.code == engine.NO_SUCH_OPTION and len(ran) == 1
    engine.commands(["set", "taskbar.apps_icon=32"])  # an option of the blocks
    assert ran[-1]["modules"]["taskbar"]["apps_icon"] == 32 and len(ran) == 2
    # A choice that reads as a number (Cỡ con trỏ, Cỡ chữ): the word, not the number the command line made of it.
    engine.commands(["set", "windows.font_size=12"])  # as before Phông chữ had a page of its own (17/12)
    assert ran[-1]["modules"]["fonts"]["font_size"] == "12" and len(ran) == 3
    assert "font_size" not in ran[-1]["modules"]["windows"]
    engine.commands(["set", "fonts.font_size=12"])  # already so
    assert len(ran) == 3
    engine.commands(["set", "cursor.size=48"])
    assert ran[-1]["modules"]["cursor"]["size"] == "48"
    # engine.py preset … --set the same way (parse_changes reads numbers too).
    chosen = engine.parse_changes(["--set", "windows.font_size=12", "--set", "cursor.size=48"],
                                  json.loads(json.dumps(engine.load_preset("win-light")["modules"])))
    sel = engine.resolve(engine.load_modules(), chosen, "light")
    assert sel["fonts"]["font_size"] == "12" and sel["cursor"]["size"] == "48"


def test_caramos_taskbar_has_centre_and_left():
    """CaramOS Looks has the Centre/Left that Control Center's Taskbar tile gave CaramOS's own taskbar (ticket H-1181; the
    tile went away 10/12): Left puts the apps after Start, on Xfce in the menu's panel as the tile did."""
    modules = engine.load_preset(engine.CLASSIC)["modules"]
    for align, zones in (("center", {"start": "left", "tasks": "center"}), ("left", {"start": "left", "tasks": "left"})):
        sel = engine.resolve(MODS, {**modules, "taskbar": {"use": "islands", "align": align}}, "light")
        applets = engine.layout(MODS, sel)["enabled-applets"]
        for item, zone in zones.items():
            uuid, inst = engine.ITEMS[item]
            assert any(a.startswith(f"panel1:{zone}:") and a.endswith(f":{uuid}:{inst}") for a in applets), (align, item)
        bars = {p["position"]: p["plugins"] for p in engine.xfce_layout(MODS, sel)}
        start, tasks = engine.XFCE_ITEMS["start"], engine.XFCE_ITEMS["tasks"]
        assert bars[8][:2] == ([start, tasks] if align == "left" else [start]), align
        assert (10 in bars) == (align == "center"), align


def test_tui_bien_shows_where_caramos_has_the_apps(monkeypatch):
    """Before any look CaramOS Looks shows CaramOS's parts: "align" says where the apps are now, or the next change of a
    part moved them back to the middle."""
    import apply
    import xfce
    monkeypatch.delenv("XDG_CURRENT_DESKTOP", raising=False)
    tasks = engine.ITEMS["tasks"][0]
    for zone, want in (("left", "left"), ("center", None)):
        monkeypatch.setattr(apply, "run", lambda *a, z=zone: f"['panel1:left:0:Cinnamenu@json:0', 'panel1:{z}:1:{tasks}:1']")
        assert engine.own_align() == want
    monkeypatch.setattr(apply, "run", lambda *a: "")  # no Cinnamon settings
    assert engine.own_align() is None

    def missing(*a):
        raise FileNotFoundError("gsettings")
    monkeypatch.setattr(apply, "run", missing)
    assert engine.own_align() is None

    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "XFCE")
    monkeypatch.setattr(xfce, "plugin_types", lambda: {1: "whiskermenu", 2: "docklike", 3: "systray"})
    monkeypatch.setattr(xfce, "panels_now", lambda: {1: [1, 2], 3: [3]})
    assert engine.own_align() == "left"
    monkeypatch.setattr(xfce, "panels_now", lambda: {1: [1], 2: [2], 3: [3]})
    assert engine.own_align() is None

    preset = engine.load_preset(engine.CLASSIC)["modules"]
    monkeypatch.setattr(engine, "own_align", lambda: "left")
    shown = engine.own_modules(preset)
    tb = engine.resolve(MODS, shown, "light")["taskbar"]
    assert tb["apps_place"] == "left" and tb["start_place"] == "left" and shown["taskbar"]["use"] == "blocks"
    assert preset["taskbar"] == engine.load_preset(engine.CLASSIC)["modules"]["taskbar"]  # the preset left alone
    monkeypatch.setattr(engine, "own_align", lambda: None)
    assert engine.own_modules(preset) == preset


def test_set_leaves_looks_without_the_option_alone(looks):
    ran, _ = looks
    engine.ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    engine.ACTIVE.write_text(json.dumps(active_look("mac-light")))
    for bad in (["set", "taskbar.style=shelf"], ["set", "nothing.align=left"], ["set", "taskbar"]):
        with pytest.raises(SystemExit) as e:
            engine.commands(bad)
        assert e.value.code in (engine.NO_SUCH_OPTION, "engine.py set SLOT.KEY=VALUE")
    engine.ACTIVE.write_text(json.dumps(engine.OWN))
    with pytest.raises(SystemExit) as e:
        engine.commands(["set", "taskbar.align=left"])
    assert e.value.code == engine.NOT_A_LOOK and not ran


def test_a_look_on_screen_is_the_same_however_it_is_written():
    """CaramOS Looks follows active.json when Control Center changes the look: its own record of a look and the engine's
    must compare equal, or the window would reload over the user's work after every apply."""
    mods = engine.load_modules()
    p = engine.load_preset("win-light")
    window = {"schema": 1, "preset": "win-light", "restore": False, "variant": "light",
              "modules": engine.resolve(mods, p["modules"], "light")}
    assert engine.on_screen(mods, window) == engine.on_screen(mods, active_look("win-light"))
    assert engine.on_screen(mods, {"preset": "win-light", "variant": "light", "modules": p["modules"]}) == \
        engine.on_screen(mods, window)
    assert engine.on_screen(mods, active_look("win-light", taskbar={"apps_place": "left"})) != \
        engine.on_screen(mods, window)
    # A record of a style before the blocks is the same look in blocks.
    old = {"preset": "win-light", "variant": "light", "modules": {**p["modules"], "taskbar": {"use": "bar"}}}
    assert engine.on_screen(mods, old) == engine.on_screen(mods, window)


def test_an_edited_option_and_the_users_own_wallpaper_stay_in_the_dark():
    mods = engine.load_modules()
    light = active_look("win-light", taskbar={"apps_place": "left"}, wallpaper={"file": "Đồi kính sáng.jpg"})
    sel = engine.resolve(mods, engine.with_variant(mods, light, "dark")["modules"], "dark")
    assert sel["taskbar"]["apps_place"] == "left" and sel["wallpaper"]["file"] == "Đồi kính sáng.jpg"
    # back to light: the Windows look's own parts again, the user's changes kept
    back = engine.with_variant(mods, {**engine.with_variant(mods, light, "dark"), "modules": sel}, "light")
    assert back["preset"] == "win-light"
    assert engine.on_screen(mods, back) == engine.on_screen(mods, light)



def have_gdkpixbuf():
    try:
        import gi
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import GdkPixbuf  # noqa: F401
    except (ImportError, ValueError):
        return False
    return True


def test_desktop_labels_follow_the_variant_without_gdkpixbuf(monkeypatch):
    """No GdkPixbuf (CI): wallpaper_tone says None, and the variant decides, rather than an UnboundLocalError."""
    import builtins
    real = builtins.__import__

    def no_gi(name, *args, **kwargs):
        if name == "gi" or name.startswith("gi."):
            raise ImportError(name)
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", no_gi)
    assert engine.wallpaper_tone(LOOK / "missing.jpg") is None


def own_jpg(tmp_path, name="Ảnh nhà mình.jpg"):
    from PIL import Image
    pic = tmp_path / "Ảnh" / name
    pic.parent.mkdir(exist_ok=True)
    Image.new("RGB", (160, 90), (20, 30, 40)).save(pic)
    return pic


def test_a_picture_of_the_users_own_is_the_wallpaper(tmp_path):
    """"Ảnh khác…" on the Hình nền page: the picture stays where it is, as in System Settings > Backgrounds."""
    import apply
    pic = own_jpg(tmp_path)
    o = MODS["wallpaper"]["picture"]["options"][0]
    assert engine.clean(o, str(pic), "light") == str(pic)
    for bad in (str(tmp_path / "Ảnh" / "gone.jpg"), str(tmp_path / "Ảnh"), "Ảnh/nhà.jpg", "../Sóng sáng.jpg"):
        assert engine.clean(o, bad, "light") == o["default"], bad
    (tmp_path / "notes.txt").write_text("x")
    assert engine.clean(o, str(tmp_path / "notes.txt"), "light") == o["default"]
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"file": str(pic)})["modules"], "light")
    assert engine.wallpaper_path(sel, {}) == pic
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert apply.wallpapers() / look["bg"] == pic  # where apply.py sets picture-uri
    assert engine.look_parts(look)["wallpaper"] == pic.as_uri()  # what by_hand() compares with
    assert engine.wallpaper_tone(pic) in ({"dark"} if have_gdkpixbuf() else {None})  # the desktop labels: white
    import download
    assert not any(w.startswith("wallpapers/") for w in download.wanted(MODS, sel))  # nothing to download for it


def test_a_wallpaper_of_one_colour(tmp_path, monkeypatch):
    """Hình nền, "Màu trơn" (gap doc 15.2): "solid:#rrggbb" in the look, a small plain PNG on the desktop (wallimg.solid,
    made once), as a picture of the user's own; nothing to download; a .caramos-look keeps it; a bad colour is the
    default."""
    pytest.importorskip("PIL")
    import download
    import wallimg
    monkeypatch.setattr(wallimg, "CACHE", tmp_path / "cache")
    sel = engine.resolve(MODS, active_look("win-light", wallpaper={"file": "solid:#2F4A3A"})["modules"], "light")
    assert sel["wallpaper"]["file"] == "solid:#2f4a3a" and engine.solid_colour("solid:#2f4a3a") == "#2f4a3a"
    assert "wallpaper" not in download.wanted(MODS, sel)
    shown = engine.for_mode(sel, "light")
    pic = pathlib.Path(shown["wallpaper"]["file"])
    assert pic == tmp_path / "cache" / "solid-2f4a3a.png" and engine.own_picture(pic)
    from PIL import Image
    with Image.open(pic) as im:
        assert im.getpixel((10, 10)) == (0x2f, 0x4a, 0x3a)
    assert sel["wallpaper"]["file"] == "solid:#2f4a3a"  # the look keeps the colour, not the file
    sel["wallpaper"]["dark_file"] = "solid:#1f2a38"
    assert engine.for_mode(sel, "dark")["wallpaper"]["file"] == str(tmp_path / "cache" / "solid-1f2a38.png")
    bad = engine.resolve(MODS, active_look("win-light", wallpaper={"file": "solid:#zz"})["modules"], "light")
    assert bad["wallpaper"]["file"] == next(o for o in MODS["wallpaper"]["picture"]["options"]
                                            if o["key"] == "file")["default"]
    look = {"preset": "win-light", "variant": "light", "modules": active_look("win-light", wallpaper={
        "file": "solid:#e9e4d8"})["modules"]}
    back, dropped = engine.read_look_json(json.dumps({"schema": 1, "kind": "caramos-look", **look}).encode(), MODS)
    assert "wallpaper" not in dropped and back["modules"]["wallpaper"]["file"] == "solid:#e9e4d8"
    assert all(engine.solid_colour(v) for v in engine.SOLIDS)

def test_picture_options_grey_out_with_a_colour(tmp_path, monkeypatch):
    """Owner (17/12): "làm hết, làm kỹ". With "Màu trơn" "Làm mờ ảnh", "Làm tối ảnh", "Tự đổi sang ảnh khác trong cùng thư mục" and
    "Cách đặt ảnh" did nothing (or what was not asked for: a centred 64 px picture, the next of the made colours):
    greyed out, "Không dùng khi chọn Ảnh: Màu trơn", and left out of the look, also when set before. A picture in
    dark mode ("Ảnh khi dùng chế độ tối") takes them: then they stay, for that mode."""
    pytest.importorskip("PIL")
    import wallimg
    monkeypatch.setattr(wallimg, "CACHE", tmp_path / "cache")
    opts = {o["key"]: o for o in MODS["wallpaper"]["picture"]["options"]}
    rule = {"file": ["solid:*"], "dark_file": ["", "solid:*"]}
    for key in ("blur", "dim", "slideshow", "fit"):
        assert opts[key]["applies_not_all"] == rule
        o = opts[key]
        assert engine.not_applying(o, {"file": "solid:#2f4a3a", "dark_file": ""}) == {("not", "file"): ["solid:*"]}
        assert engine.not_applying(o, {"file": "solid:#2f4a3a", "dark_file": "solid:#1f2a38"}) == {
            ("not", "file"): ["solid:*"]}
        assert engine.not_applying(o, {"file": "solid:#2f4a3a", "dark_file": "/home/u/a.jpg"}) == {}
        assert engine.not_applying(o, {"file": "Sóng sáng.jpg", "dark_file": ""}) == {}
    for key in ("file", "dark_file", "icons", "desktop_items", "icon_size"):
        assert "applies_not_all" not in opts[key]
    assert engine.VALUE_NAMES["solid:*"] == "Màu trơn"
    set_before = {"file": "solid:#2f4a3a", "blur": "strong", "dim": 30, "slideshow": "15", "fit": "centered"}
    sel = engine.resolve(MODS, active_look("win-light", wallpaper=set_before)["modules"], "light")
    assert {k: sel["wallpaper"][k] for k in set_before} == set_before  # kept in the look, for a picture again
    shown = engine.for_mode(sel, "light")
    assert engine.wallpaper_with_effects(shown, shown["wallpaper"]["file"]) == shown["wallpaper"]["file"]
    assert engine.desktop_look(shown) == {} and engine.slideshow(shown) is None
    sel["wallpaper"]["dark_file"] = str(own_jpg(tmp_path))
    dark = engine.for_mode(sel, "dark")["wallpaper"]
    assert (dark["blur"], dark["dim"], dark["fit"]) == ("strong", 30, "centered")
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "[engine.VALUE_NAMES[v] for v in values if v in engine.VALUE_NAMES]" in src
    assert 'key in o.get("applies_not_all", {})' in src


def test_a_picture_of_its_own_in_dark_mode(tmp_path):
    """"Ảnh khi dùng chế độ tối" (Hình nền): the desktop shows it in dark mode (Control Center's switch runs the look
    again in the other mode), the picture above in light mode; "Như ảnh trên" ("") and a picture that is gone: the
    picture above in both. Only that option may be ""."""
    import download
    pic = own_jpg(tmp_path)
    sel = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    light = sel["wallpaper"]["file"]
    assert sel["wallpaper"]["dark_file"] == "" and engine.for_mode(sel, "dark") is sel
    sel["wallpaper"]["dark_file"] = str(pic)
    assert engine.for_mode(sel, "light") is sel
    dark = engine.for_mode(sel, "dark")
    assert dark["wallpaper"]["file"] == str(pic) and sel["wallpaper"]["file"] == light  # sel left as it was
    assert dark["wallpaper"]["blur"] == sel["wallpaper"]["blur"]
    pic.rename(pic.with_suffix(".bak"))
    assert engine.for_mode(sel, "dark") is sel
    opts = {o["key"]: o for o in MODS["wallpaper"][sel["wallpaper"]["use"]]["options"]}
    assert engine.clean(opts["dark_file"], "", "dark") == ""
    assert engine.clean(opts["file"], "", "dark") == opts["file"]["default"]
    sel["wallpaper"].update(file="caramos", dark_file=light)  # a look's picture in dark mode only: still downloaded
    assert "wallpapers/caramos-wallpapers" in download.wanted(MODS, sel)


def test_a_picture_of_the_users_own_that_is_gone(tmp_path):
    """Deleted, moved, or on a USB drive that is out: CaramOS Looks shows the look's wallpaper, and Áp dụng is on."""
    mods = engine.load_modules()
    pic = own_jpg(tmp_path)
    look = active_look("win-light", wallpaper={"file": str(pic)})
    look["modules"]["wallpaper"]["file"] = str(pic)
    assert engine.picture_gone(look) is None
    pic.rename(pic.with_suffix(".bak"))
    assert engine.picture_gone(look) == pic
    assert engine.on_screen(mods, look)["modules"]["wallpaper"] != active_look("win-light")["modules"]["wallpaper"]
    back = engine.without_gone_picture(look)  # the look's own wallpaper, not the module's first picture
    assert engine.same_on_screen(mods, back, active_look("win-light"))
    assert look["modules"]["wallpaper"]["file"] == str(pic)  # left as it was
    assert engine.picture_gone(back) is None and engine.without_gone_picture(back) is back
    from_file = {**look, "preset": None}
    assert "wallpaper" not in engine.without_gone_picture(from_file)["modules"]
    assert engine.picture_gone(active_look("win-light")) is None
    assert engine.picture_gone({**look, "restore": True}) is None and engine.picture_gone(None) is None
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "engine.picture_gone(active) is not None" in src and src.count("self.dirty = self._needs_apply()") == 3  # and after an apply (changed while it ran)
    assert "engine.classic(engine.without_gone_picture(\n                json.loads(engine.ACTIVE.read_text(" in src


def test_a_picture_of_the_users_own_stays_in_the_dark_and_out_of_look_files(tmp_path):
    mods = engine.load_modules()
    pic = own_jpg(tmp_path)
    light = active_look("win-light", wallpaper={"file": str(pic)})
    dark = engine.with_variant(mods, light, "dark")
    assert engine.resolve(mods, dark["modules"], "dark")["wallpaper"]["file"] == str(pic)
    path = tmp_path / "Kiểu của mình.caramos-look"
    engine.export_look(light, path)
    import zipfile
    with zipfile.ZipFile(path) as z:
        text = z.read("look.json").decode()
    assert str(tmp_path) not in text and "Ảnh nhà mình" not in text
    back, dropped = engine.read_look_file(path, mods)
    assert not dropped and back["modules"]["wallpaper"]["file"] == engine.load_preset("win-light")["modules"]["wallpaper"]["file"]
    assert light["modules"]["wallpaper"]["file"] == str(pic)  # export_look left the look in use as it was
    raw = json.dumps({"schema": 1, "kind": "caramos-look", **light}).encode()  # a file someone wrote by hand
    look, dropped = engine.read_look_json(raw, mods)
    assert "wallpaper" in dropped and not look["modules"]["wallpaper"]["file"].startswith("/")

def test_control_center_parts_name_an_accent_control_center_has():
    """Control Center's "auto" accent under a look is the "accent" of the look's Control Center part; CaramOS's
    Control Center has a stylesheet block for each of these colours (ACCENTS in its applet.js)."""
    known = {"orange", "blue", "teal", "green", "purple", "pink", "red", "graphite"}
    for mid, m in MODS["control-center"].items():
        assert m.get("accent") in known | {None}, mid


# ---------------------------------------------------------------- .caramos-look files

def test_a_look_file_round_trip(tmp_path):
    mods = engine.load_modules()
    look = active_look("win-light", taskbar={"apps_place": "left"})
    path = tmp_path / "Kiểu của mình.caramos-look"
    engine.export_look(look, path)
    import zipfile
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["look.json"]
        data = json.loads(z.read("look.json"))
    assert data["kind"] == "caramos-look" and data["schema"] == 1
    assert str(pathlib.Path.home()) not in json.dumps(data)  # nothing of this computer or person
    back, dropped = engine.read_look_file(path, mods)
    assert not dropped and engine.on_screen(mods, back) == engine.on_screen(mods, look)
    assert back["modules"]["taskbar"]["apps_place"] == "left"


def test_a_look_file_of_the_look_in_use_has_nothing_to_apply(tmp_path):
    """Saved, then opened again: CaramOS Looks says the look is in use, and Áp dụng stays off."""
    mods = engine.load_modules()
    look = {**active_look("win-light"), "pins": ["firefox.desktop", "nemo.desktop"]}
    path = tmp_path / "Kiểu Windows.caramos-look"
    engine.export_look(look, path)
    back, _dropped = engine.read_look_file(path, mods)
    assert engine.same_on_screen(mods, back, look)
    assert not engine.same_on_screen(mods, {**back, "variant": "dark"}, look)
    assert not engine.same_on_screen(mods, {**back, "pins": ["firefox.desktop"]}, look)
    other = json.loads(json.dumps(back))
    other["modules"]["taskbar"] = {**other["modules"]["taskbar"], "apps_place": "left"}
    assert not engine.same_on_screen(mods, other, look)
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert engine.same_on_screen(mods, {**engine.OWN, "pins": ["firefox.desktop"]}, engine.OWN)  # CaramOS's own, both
    assert not engine.same_on_screen(mods, {**engine.OWN, "variant": "dark"}, engine.OWN)  # "Tối" has something to apply
    assert not engine.same_on_screen(mods, engine.OWN, look)
    # Compared with active.json, which has the pins (the window's own record of the screen has none).
    assert "active = self._active_record()" in src and \
        "not engine.same_on_screen(self.mods, self._data(), active)" in src


def write_look_file(path, files):
    import zipfile
    with zipfile.ZipFile(path, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return path


def test_a_look_file_from_elsewhere_is_checked(tmp_path, capsys):
    mods = engine.load_modules()
    good = {"schema": 1, "kind": "caramos-look", "preset": "mac-dark", "variant": "dark",
            "modules": {"taskbar": {"use": "dock", "icon": 999, "evil": "rm -rf"}, "nothing": {"use": "x"},
                        "icons": {"use": "no-such-set"}},
            "pins": ["firefox.desktop", "../../etc/passwd"], "comment": "made by hand",
            "award": {"contest": "2027-1", "prize": "first"}}
    look, dropped = engine.read_look_file(write_look_file(tmp_path / "a.caramos-look", {"look.json": json.dumps(good)}), mods)
    assert sorted(dropped) == ["icons", "nothing"]
    # fields and options it does not know are logged (design 7.2); the parts it lacks are said to the person instead
    assert capsys.readouterr().err == "look-file: left out comment, taskbar.evil\n"
    assert look["preset"] == "mac-dark" and look["variant"] == "dark"
    assert "evil" not in look["modules"]["taskbar"]  # options the part does not have are left out
    blocks = {o["key"]: o for o in mods["taskbar"]["blocks"]["options"]}
    assert look["modules"]["taskbar"]["apps_icon"] <= blocks["apps_icon"]["max"]  # values cleaned, the Dock in blocks
    # a part left out falls back to the look's own
    assert look["modules"]["icons"] == engine.resolve(mods, engine.load_preset("mac-dark")["modules"], "dark")["icons"]
    assert "pins" not in look  # one bad pin and none are taken
    for files, words in (({"look.json": "{}", "run.sh": "x"}, "tệp lạ"),
                         ({"look.json": "not json"}, "hỏng"),
                         ({"look.json": json.dumps({"kind": "other"})}, "không phải"),
                         ({"look.json": json.dumps({**good, "schema": 2})}, "mới hơn"),
                         ({"../look.json": "{}"}, "tệp lạ")):
        with pytest.raises(engine.LookFileError) as e:
            engine.read_look_file(write_look_file(tmp_path / "b.caramos-look", files), mods)
        assert words in str(e.value)
    (tmp_path / "c.caramos-look").write_bytes(b"PK not a zip")
    with pytest.raises(engine.LookFileError):
        engine.read_look_file(tmp_path / "c.caramos-look", mods)
    own, dropped = engine.read_look_file(write_look_file(tmp_path / "d.caramos-look", {"look.json": json.dumps(
        {"schema": 1, "kind": "caramos-look", "restore": True})}), mods)
    assert own["restore"] is True and not dropped


def test_the_start_button_may_be_hidden_with_super_still_opening_the_menu(user_files, monkeypatch):
    """Owner (17/12): a desktop like Hyprland, without a Start button, the menu on the Super key. "Nút Start: Ẩn" on
    both Start buttons: engine.START_HIDDEN for the look's extension, which hides the Start applet's button and keeps
    the applet (its hotkey opens the menu); a look without it, or CaramOS's own, shows it again. On Xfce the option
    waits for xfce4-caramos-plugin's start-hidden-1."""
    for mid in ("khe",):  # one Start button since 17/12; "Như CaramOS" is a logo
        o = {o["key"]: o for o in MODS["start-button"][mid]["options"]}["button"]
        assert o["default"] == "shown" and [c["value"] for c in o["choices"]] == ["shown", "hidden"], mid
        assert o["xfce"] == "start-hidden-1" and engine.xfce_off(o, set()), mid
    ext = (LOOK / "extension/caramos-look@caramos/extension.js").read_text(encoding="utf-8")
    assert "actor.visible = !hidden;" in ext and "'start-hidden'" in ext
    assert "getRunningInstancesForUuid(START)) applet.actor.visible = true;" in ext  # disabled: shown again
    apply = user_files
    import download
    for name in ("ENGINE_MARK", "APPLYING", "REPAIR_OFF", "HISTORY", "LOCK", "START_HIDDEN", "NO_TASKS"):
        monkeypatch.setattr(engine, name, engine.CONF / name.lower())
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: None)
    monkeypatch.setattr(apply, "save_orig", lambda: {"pins": []})
    monkeypatch.setattr(engine, "wallpaper_path", lambda sel, orig, variant=None: None)
    monkeypatch.setattr(engine, "ensure_extension", lambda: None)
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    monkeypatch.setattr(apply, "caramos", lambda orig, *half: {})
    monkeypatch.setattr(apply, "apply", lambda look: None)
    monkeypatch.setattr(engine, "build_look", lambda *a, **k: {"spin": False})
    monkeypatch.setattr(engine, "compose", lambda *a, **k: ("", ""))
    monkeypatch.setattr(engine, "keep_by_hand", lambda look, kept: None)
    monkeypatch.setattr(engine, "look_parts", lambda look: {})
    chosen = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
    chosen["start-button"]["button"] = "hidden"
    engine.run(chosen, "light", preset_id="mac-light")
    assert engine.START_HIDDEN.exists()
    chosen["start-button"]["button"] = "shown"
    engine.run(chosen, "light", preset_id="mac-light")
    assert not engine.START_HIDDEN.exists()
    engine.START_HIDDEN.touch()
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert not engine.START_HIDDEN.exists()


def test_a_missing_file_of_looks_itself_says_so(monkeypatch, tmp_path):
    """A copy of CaramOS Looks without its start/ pictures (a VM copy, 16/12) failed with a bare StopIteration. It
    says which file is missing, and the engine exits MISSING_FILE, which the window explains: reinstall."""
    monkeypatch.setattr(engine, "HERE", tmp_path)
    (tmp_path / "start").mkdir()
    sel = engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light")
    with pytest.raises(engine.MissingFile, match="start"):
        engine.start_logo(MODS, sel, "light")
    monkeypatch.setattr(engine, "commands", lambda argv: engine.start_logo(MODS, sel, "light"))
    with pytest.raises(SystemExit) as e:
        engine.main(["apply"])
    assert e.value.code == engine.MISSING_FILE
    ui = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert ui.count("code == engine.MISSING_FILE") == 2


def test_every_taskbar_may_be_fully_see_through():
    """Owner (17/12): the taskbar at the bottom could not be made fully see-through (Dải liền stopped at 60 %, the dock
    at 90 %). Every taskbar goes to 100 %, and there its lines and the dock's shadow go too: nothing is left. In blocks
    the whole bar and every block."""
    for mid, m in MODS["taskbar"].items():
        opts = {o["key"]: o for o in m.get("options", [])}
        for key in ("transparency", "bar_transparency", "start_transparency", "apps_transparency", "tray_transparency"):
            if key in opts:
                assert opts[key]["max"] == 100, (mid, key)
    for mid in ("bar", "unity", "dock"):
        modules = json.loads(json.dumps(engine.load_preset("win-dark")["modules"]))
        modules["taskbar"] = {"use": mid, "transparency": 100}
        sel = engine.resolve(MODS, modules, "dark")
        assert sel["taskbar"]["bar_transparency" if sel["taskbar"]["joined"] else "apps_transparency"] == 100, mid
        css = engine.compose(MODS, sel, "dark")[0]
        part = css[css.index("/* ===== taskbar: blocks ===== */"):]
        part = part[:part.find("/* ===== ", 10)] if "/* ===== " in part[10:] else part
        lines = [ln for ln in part.splitlines() if ln.strip().startswith(("border", "box-shadow"))]
        assert not [ln for ln in lines if "@" not in ln and ("rgba(255, 255, 255, 0." in ln
                                                               or "rgba(0, 0, 0, 0." in ln)], mid


def test_the_schema_is_what_the_modules_make():
    """schema/look-1.json (design 7.2) is made by tools/schema.py: a module or option added without running it fails."""
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools/schema.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    schema = json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8"))
    assert schema["properties"]["pins"]["items"]["pattern"] == f"^{engine.PIN_RE.pattern}$"
    assert set(schema["properties"]) == set(engine.LOOK_FILE_FIELDS)
    assert sorted(schema["properties"]["modules"]["properties"]) == sorted(engine.SLOTS)


def test_every_look_file_tuy_bien_saves_fits_the_schema(tmp_path):
    jsonschema = pytest.importorskip("jsonschema")
    import zipfile
    check = jsonschema.Draft202012Validator(json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8")))
    check.check_schema(check.schema)
    mods = engine.load_modules()
    for preset, variant in itertools.product(sorted(p.stem for p in (LOOK / "presets").glob("*.json")), engine.VARIANTS):
        look = {"preset": preset, "restore": False, "variant": variant, "pins": ["firefox.desktop"],
                "modules": engine.resolve(mods, engine.load_preset(preset)["modules"], variant)}
        engine.export_look(look, tmp_path / "a.caramos-look")
        with zipfile.ZipFile(tmp_path / "a.caramos-look") as z:
            data = json.loads(z.read("look.json"))
        assert not list(check.iter_errors(data)), (preset, variant)
    engine.export_look(engine.OWN, tmp_path / "own.caramos-look")
    with zipfile.ZipFile(tmp_path / "own.caramos-look") as z:
        assert not list(check.iter_errors(json.loads(z.read("look.json"))))
    good = {"schema": 1, "kind": "caramos-look", "variant": "dark", "award": {"contest": "2027-1", "prize": "most-voted"},
            "modules": {"taskbar": {"use": "dock", "icon": 40}}}
    assert not list(check.iter_errors(good))
    for bad in ({"taskbar": {"use": "dock", "icon": 999}}, {"taskbar": {"use": "dock", "evil": "rm -rf"}},
                {"taskbar": {"use": "no-such-bar"}}, {"nothing": {"use": "x"}},
                {"wallpaper": {"use": "picture", "file": "/home/an/Ảnh/mèo.jpg"}}):
        assert list(check.iter_errors({**good, "modules": bad})), bad
    for field in ({"comment": "x"}, {"schema": 2}, {"pins": ["../../etc/passwd"]}, {"award": {"prize": "first"}}):
        assert list(check.iter_errors({**good, **field})), field


def test_customize_opens_at_a_page():
    """caramos-customize --page KEY (design 7.3), for Control Center and other apps: a page of the sidebar; through an
    action, so a CaramOS Looks already open turns to it."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'self.add_main_option("page"' in src and 'self.activate_action("page", GLib.Variant("s", page))' in src
    assert "win.show_page(self.page)" in src and "self.split.set_show_content(True)" in src


def test_a_look_file_bomb_is_not_unpacked(tmp_path, monkeypatch):
    mods = engine.load_modules()
    path = write_look_file(tmp_path / "big.caramos-look", {"look.json": " " * (engine.LOOK_JSON_MAX + 1)})
    with pytest.raises(engine.LookFileError):
        engine.read_look_file(path, mods)
    monkeypatch.setattr(engine, "LOOK_FILE_MAX", 10)
    with pytest.raises(engine.LookFileError) as e:
        engine.read_look_file(path, mods)
    assert "20 MB" in str(e.value)


def test_a_look_file_never_brings_a_picture_this_computer_lacks(tmp_path):
    mods = engine.load_modules()
    data = {"schema": 1, "kind": "caramos-look", "preset": "win-light", "variant": "light",
            "modules": {"wallpaper": {"use": "picture", "file": "Ảnh cưới của mình.jpg"}}}
    look, dropped = engine.read_look_file(write_look_file(tmp_path / "w.caramos-look", {"look.json": json.dumps(data)}),
                                          mods)
    assert dropped == ["wallpaper"]
    own = engine.resolve(mods, engine.load_preset("win-light")["modules"], "light")["wallpaper"]
    assert look["modules"]["wallpaper"] == own


def test_a_look_file_names_a_picture_never_a_path(tmp_path):
    mods = engine.load_modules()
    for name in ("../engine.py", "../../look/engine.py", ".hidden.jpg", 7):  # files that exist next to the look
        data = {"schema": 1, "kind": "caramos-look", "preset": "win-light", "variant": "light",
                "modules": {"wallpaper": {"use": "picture", "file": name}}}
        look, dropped = engine.read_look_json(json.dumps(data).encode(), mods)
        got = look["modules"]["wallpaper"]["file"]
        assert "/" not in got and not got.startswith(".") and (LOOK / "Hình nền giao diện" / got).is_file(), name


# ---------------------------------------------------------------- a look for every account (design 7.18)

@pytest.fixture
def lab(tmp_path, monkeypatch):
    import download
    monkeypatch.setattr(engine, "SYSTEM_DIR", tmp_path / "etc")
    monkeypatch.setattr(engine, "SYSTEM_LOOK", tmp_path / "etc/system.json")
    monkeypatch.setattr(engine, "SYSTEM_LOCK", tmp_path / "etc/lock")
    monkeypatch.setattr(engine, "CONF", tmp_path / "conf")
    monkeypatch.setattr(engine, "LOCK", tmp_path / "conf/lock")
    monkeypatch.setattr(engine, "SYSTEM_DONE", tmp_path / "conf/system")
    monkeypatch.setattr(engine, "FIRST_RUN", tmp_path / "conf/first-run")
    monkeypatch.setattr(engine, "OPEN_MARK", tmp_path / "run/caramos-look-first-run")
    fetched = []
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: fetched.append((keys, system)))
    return fetched


def look_json(**kw):
    return json.dumps({"schema": 1, "kind": "caramos-look", "preset": "win-light", "variant": "light",
                       "modules": {}, **kw}).encode()


def test_a_look_for_every_account_is_checked_and_its_sets_installed_for_all(lab):
    fetched = lab
    dropped = engine.system_set(look_json(modules={"icons": {"use": "no-such-set"}}), lock=True)
    assert dropped == ["icons"]
    (keys, system), = fetched
    assert system and "icons/caramos-fluent" in keys
    data = json.loads(engine.SYSTEM_LOOK.read_text(encoding="utf-8"))
    assert data["kind"] == "caramos-look" and data["preset"] == "win-light" and not data["restore"]
    assert engine.SYSTEM_LOCK.exists() and oct(engine.SYSTEM_LOOK.stat().st_mode & 0o777) == "0o644"
    assert engine.system_look() == (data, True)
    engine.system_set(look_json(restore=True), lock=False)  # CaramOS's own look: nothing to download
    assert len(fetched) == 1 and not engine.SYSTEM_LOCK.exists()
    assert engine.system_look()[0]["restore"] is True
    with pytest.raises(engine.LookFileError):
        engine.system_set(b"not json", lock=False)
    assert engine.system_look()[0]["restore"] is True  # the one before stays
    engine.system_clear()
    assert engine.system_look() == (None, False) and not engine.SYSTEM_DIR.joinpath(".system.json.tmp").exists()


def test_only_root_sets_a_look_for_every_account(lab, monkeypatch, capsys):
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    for sub in ("set", "clear"):
        with pytest.raises(SystemExit) as e:
            engine.system_command([sub])
        assert e.value.code == engine.NOT_ROOT
    assert not engine.SYSTEM_LOOK.exists()


def test_each_account_gets_it_once_or_at_every_login_while_locked(lab, monkeypatch):
    applied, keys = [], {"org.cinnamon enabled-applets": "['panel1:left:0:menu@cinnamon.org:0']"}
    engine.OPEN_MARK.parent.mkdir()

    def run(*a, **kw):  # the other first-login windows wait meanwhile
        assert engine.OPEN_MARK.read_text() == str(os.getpid())
        applied.append((a, kw))
    monkeypatch.setattr(engine, "run", run)
    monkeypatch.setattr(engine, "live_keys", lambda: dict(keys))
    monkeypatch.setattr(engine, "is_admin", lambda: False)
    assert not engine.system_login() and not applied  # no look for every account
    engine.system_set(look_json(), lock=False)
    engine.CONF.mkdir(parents=True)
    engine.FIRST_RUN.touch()
    assert engine.system_login()
    (args, kw), = applied
    assert args[3] is False and kw["preset_id"] == "win-light"
    assert not engine.FIRST_RUN.exists()  # never asks "Bạn quen dùng máy nào?" after that
    keys["org.cinnamon enabled-applets"] = "[]"  # changed by hand: not locked, so it stays
    assert not engine.system_login() and len(applied) == 1
    engine.system_set(look_json(), lock=True)  # the lock alone changes nothing for an account that has the look
    keys["org.cinnamon enabled-applets"] = "['panel1:left:0:menu@cinnamon.org:0']"
    engine.SYSTEM_DONE.write_text(json.dumps({**json.loads(engine.SYSTEM_DONE.read_text()), "keys": dict(keys)}))
    assert not engine.system_login() and len(applied) == 1
    keys["org.cinnamon enabled-applets"] = "[]"  # locked and changed: back at the next login
    monkeypatch.setattr(engine, "is_admin", lambda: True)
    assert not engine.system_login() and len(applied) == 1  # not for an admin: the lock is for the others
    monkeypatch.setattr(engine, "is_admin", lambda: False)
    assert engine.system_login() and len(applied) == 2
    assert not engine.system_login() and len(applied) == 2
    engine.system_set(look_json(preset="mac-light"), lock=False)  # a new look for every account: once more
    assert engine.system_login() and applied[-1][1]["preset_id"] == "mac-light"
    assert not engine.OPEN_MARK.exists()


def test_the_admin_who_set_it_from_the_look_in_use_has_nothing_to_apply_at_login(lab, monkeypatch):
    monkeypatch.setattr(engine, "ACTIVE", engine.CONF / "active.json")
    monkeypatch.setattr(engine, "live_keys", lambda: {"k": "v"})
    monkeypatch.setattr(engine, "run", lambda *a, **kw: pytest.fail("applied again"))
    mods = engine.load_modules()
    mine = {"schema": 1, "preset": "win-light", "restore": False, "variant": "light",
            "modules": engine.resolve(mods, engine.load_preset("win-light")["modules"], "light")}
    engine.CONF.mkdir(parents=True)
    engine.ACTIVE.write_text(json.dumps(mine))
    engine.system_set(look_json(preset="mac-light"), lock=False)
    engine.system_done_here()  # another look than this account's: its next login applies it
    assert not engine.SYSTEM_DONE.exists()
    engine.system_set(json.dumps({"kind": "caramos-look", **mine}).encode(), lock=True)
    engine.system_done_here()
    assert not engine.system_login()


def test_a_locked_look_cannot_be_picked():
    """An account that is not an admin, on a computer whose look an admin locked: the pages show the look, greyed out
    (picking a part changed the window, and Áp dụng stayed off). Mọi tài khoản and the motion level stay as they are."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'if self.locked and row.key != "machine":\n            self._lock_page(page)' in src
    assert "w.set_sensitive(w is self.motion_group)" in src
    assert "self.motion_group = g" in src
    # "…nên bạn không đổi được ở đây" is not said on Mọi tài khoản, where an admin's password still changes everything.
    assert 'self.lock_banner.set_revealed(self.locked and row.key != "machine")' in src
    assert 'self.lock_banner.set_revealed(self.locked and self.current != "machine")' in src


def test_machine_page_runs_the_helper_caramos_installs():
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'SYSTEM_HELPER = pathlib.Path("/usr/share/caramos-ota/look-system/caramos-look-system-helper")' in src
    assert 'return ["pkexec", str(SYSTEM_HELPER), *args]' in src


def test_about_lists_every_set_and_its_licence(build_dir):
    credits = json.loads((LOOK / "credits.json").read_text(encoding="utf-8"))
    sets = sorted(f.stem for f in (ROOT / "catalog").glob("*.json"))
    assert sorted(c["id"] for c in credits) == sets
    for c in credits:
        assert c["author"] and c["license"] and c["upstream"].startswith("https://"), c["id"]


# ---------------------------------------------------------------- "Bạn quen dùng máy nào?" (firstrun.py)

def test_the_first_login_chooser_asks_once_and_only_new_accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "FIRST_RUN", tmp_path / "first-run")
    monkeypatch.setattr(engine, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(engine, "SYSTEM_LOOK", tmp_path / "system.json")
    assert not engine.first_run_wanted()  # no mark: an account from before CaramOS Looks
    engine.FIRST_RUN.touch()
    assert engine.first_run_wanted()
    engine.ACTIVE.write_text(json.dumps(engine.OWN))
    assert engine.first_run_wanted()  # CaramOS's own look: still asks
    engine.SYSTEM_LOOK.write_text("{}")
    assert not engine.first_run_wanted() and not engine.FIRST_RUN.exists()  # a look for every account: never asks
    engine.SYSTEM_LOOK.unlink()
    engine.FIRST_RUN.touch()
    engine.ACTIVE.write_text(json.dumps({"preset": "win-light", "restore": False, "modules": {}}))
    assert not engine.first_run_wanted() and not engine.FIRST_RUN.exists()  # chose a look already


def test_a_new_account_gets_the_caramos_look_before_its_desktop_starts(tmp_path, monkeypatch):
    """The first session of a new account opened on the classic desktop and changed to the CaramOS look 5 to 7 s in
    (VM, 16/12). CaramOS's Xsession hook now runs `engine.py first-login` before Cinnamon or xfce4-panel start: the
    look is set with apply.LIVE off (nothing waits for the desktop, asks it anything or starts a part of it), and the
    chooser still opens once over it, with it picked. Only a new account's mark: an invitation, a look in use or a look
    for every account leave it."""
    import apply
    monkeypatch.setattr(engine, "CONF", tmp_path / "conf")
    monkeypatch.setattr(engine, "LOCK", tmp_path / "conf/lock")
    monkeypatch.setattr(engine, "FIRST_RUN", tmp_path / "conf/first-run")
    monkeypatch.setattr(engine, "FIRST_LOOK", tmp_path / "conf/first-look")
    monkeypatch.setattr(engine, "ACTIVE", tmp_path / "conf/active.json")
    monkeypatch.setattr(engine, "SYSTEM_LOOK", tmp_path / "system.json")
    monkeypatch.setattr(apply, "LIVE", True)
    runs = []

    def run(chosen, variant, pins, restore, *a, **kw):
        runs.append((variant, restore, kw["preset_id"], kw["partial"], apply.LIVE))
        engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": kw["preset_id"], "restore": restore,
                                             "variant": variant, "modules": chosen}))
    monkeypatch.setattr(engine, "run", run)
    engine.CONF.mkdir()
    assert not engine.first_login() and not runs  # no mark: an account from before CaramOS Looks
    engine.FIRST_RUN.write_text(engine.INVITE + "\n")
    assert not engine.first_login() and not runs  # an update's invitation keeps the look on screen
    engine.FIRST_RUN.write_text("# a new account\n")
    engine.SYSTEM_LOOK.write_text("{}")
    assert not engine.first_login() and not runs  # a look for every account comes from system_login
    engine.SYSTEM_LOOK.unlink()
    assert engine.first_login()
    assert runs == [("dark", False, "caramos-dark", True, False)]
    assert engine.FIRST_LOOK.read_text() == "caramos-dark"
    assert engine.first_run_wanted() and engine.FIRST_RUN.exists()  # the chooser still opens once
    assert not engine.first_login() and len(runs) == 1  # a look in use: once
    # A look the person picks afterwards is theirs: no more chooser.
    engine.ACTIVE.write_text(json.dumps({"preset": "win-light", "restore": False, "modules": {}}))
    assert not engine.first_run_wanted() and not engine.FIRST_RUN.exists() and not engine.FIRST_LOOK.exists()
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert 'elif cmd == "first-login":' in src
    # The chooser shows the half on screen from the look in use, so it changes nothing when it opens.
    chooser = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    assert "half = on_screen_half(is_dark())" in chooser and "engine.FIRST_LOOK.unlink(missing_ok=True)" in chooser


def test_before_the_desktop_starts_nothing_waits_for_or_starts_a_part_of_it(tmp_path, monkeypatch):
    """apply.LIVE off: no sleep, no D-Bus call to Cinnamon, no nemo-desktop, no shadows (Muffin's own), and Xfce's
    panel is written without stopping or starting xfce4-panel. An applet's settings file a new account does not have
    yet is made from its schema, as Cinnamon makes it."""
    import apply
    import xfce
    monkeypatch.setattr(apply, "LIVE", False)
    slept, called = [], []
    monkeypatch.setattr(apply.time, "sleep", lambda s: slept.append(s))
    monkeypatch.setattr(apply, "cinnamon_call", lambda *a: called.append(a))
    apply.settle(2)
    apply.dbus("ReloadXlet", "(ss)", ("x", "APPLET"))
    assert not slept and not called
    assert apply.get_shadows() is None and apply.tray_text_colour() is None
    assert apply.input_method_back_in_tray(["panel1:right:0:systray@cinnamon.org:2"], restart=True) is False
    text = (LOOK / "apply.py").read_text(encoding="utf-8")
    body = text[text.index("def apply(look):"):]
    body = body.split("\ndef ")[0]
    assert "time.sleep(" not in body.replace("            time.sleep(0.1)", "")  # only the nemo-desktop wait, live
    assert "    elif LIVE and SKIP_SAME:\n        nemo_due = True" in body
    assert "    elif LIVE:\n        restart_nemo_desktop()" in body
    assert 'if "shadows" in look and LIVE:' in body
    assert not xfce.live()
    stops = []
    monkeypatch.setattr(xfce, "stop_panel", lambda: stops.append("stop"))
    monkeypatch.setattr(xfce, "start_panel", lambda: stops.append("start"))
    asked = []
    monkeypatch.setattr(xfce, "props", lambda ch, base="/": asked.append(base) or ["/plugins/plugin-1", "/plugins/plugin-205",
                                                                                   "/plugins/plugin-205/expand"])
    assert xfce.own_plugins() == [205] and asked == ["/plugins"]  # one xfconf-query, not one per id of OWN
    # The wallpaper also for the screens xfdesktop has not met yet (it would make them from the system's picture).
    written = {}
    monkeypatch.setattr(xfce, "props", lambda ch, base="/": [])
    monkeypatch.setattr(xfce, "put", lambda ch, p, t, v: written.__setitem__(p, v))
    monkeypatch.setattr(xfce, "get", lambda ch, p: "2" if p == "/general/workspace_count" else None)
    monkeypatch.setattr(xfce.subprocess, "run", lambda *a, **kw: type("R", (), {"stdout": (
        "Screen 0: minimum 320 x 200\nVirtual-1 connected primary 1280x800+0+0\nHDMI-1 disconnected\n")})())
    xfce.set_wallpaper("/usr/share/backgrounds/CaramOS/02-indigo-night-2k.jpg")
    assert {p for p, v in written.items() if p.endswith("last-image")} == {
        "/backdrop/screen0/monitorVirtual-1/workspace0/last-image", "/backdrop/screen0/monitorVirtual-1/workspace1/last-image"}
    assert written["/backdrop/screen0/monitorVirtual-1/workspace1/image-style"] == 5
    src = (LOOK / "xfce.py").read_text(encoding="utf-8")  # the account's own picture (CaramOS's look) goes there too
    assert "own.update({p: first for p in (wallpapers() if live() else first_backdrops()) if p not in own})" in src
    xtext = (LOOK / "xfce.py").read_text(encoding="utf-8")
    assert "if restart and running:\n        stop_panel()" in xtext and "if restart and running:\n            start_panel()" in xtext
    # A new account's settings file, made from the applet's schema and its override.
    applets = tmp_path / "applets"
    d = applets / "x@y"
    (d / "5.8").mkdir(parents=True)
    (d / "metadata.json").write_text(json.dumps({"uuid": "x@y", "multiversion": True}))
    (d / "5.8/settings-schema.json").write_text(json.dumps({
        "head": {"type": "header", "description": "x"},
        "pins": {"type": "list", "default": ["a.desktop"], "description": "p"},
        "size": {"type": "spinbutton", "default": 24, "description": "s"}}))
    (d / "5.8/settings-override.json").write_text(json.dumps({"size": {"override-props": True, "default": 32}}))
    monkeypatch.setattr(apply, "APPLETS", (tmp_path / "none", applets))
    monkeypatch.setattr(apply, "SPICES", tmp_path / "spices")
    monkeypatch.setattr(apply, "cinnamon_version", lambda: (6, 4, 13))
    assert apply.applet_value("x@y", "3", "size") == 32
    apply.write_setting(("x@y", "3"), "pins", ["b.desktop"])
    data = json.loads((tmp_path / "spices/x@y/3.json").read_text())
    assert data["pins"]["value"] == ["b.desktop"] and data["size"]["value"] == 32 and "value" not in data["head"]
    assert "__md5__" not in data  # Cinnamon fills it in at load and keeps the values
    assert not called


def test_module_rules_outweigh_the_theme():
    """St takes the stylesheet loaded first on a tie (the theme), so a module rule that named its element as the theme
    did (.dialog, .menu) did nothing: every selector starts with the class the extension puts on Main.uiGroup."""
    assert engine.over_theme("/* a, b { } */\n.a,\n#b > .c:hover {\n  color: red;\n}\n.d { x: y; }\n") == (
        "/* a, b { } */\n.caramos-look .a,\n.caramos-look #b > .c:hover {\n  color: red;\n}\n.caramos-look .d { x: y; }\n")
    with pytest.raises(ValueError):
        engine.over_theme(".a, { color: red; }")
    for pid in PRESETS:
        p = engine.load_preset(pid)
        for variant in VARIANTS:
            sel = engine.resolve(MODS, p["modules"], variant)
            css = re.sub(r"/\*.*?\*/", "", engine.compose(MODS, sel, variant, build=False)[0], flags=re.S)
            for prelude in re.findall(r"([^{}]+)\{", css):
                for s in prelude.split(","):
                    assert s.strip().startswith(".caramos-look "), (pid, variant, s)
    ext = (LOOK / "extension/caramos-look@caramos/extension.js").read_text(encoding="utf-8")
    assert f"const SCOPE = '{engine.SCOPE}';" in ext
    assert "Main.uiGroup.add_style_class_name(SCOPE);" in ext and "Main.uiGroup.remove_style_class_name(SCOPE);" in ext


def test_mac_dialogs_are_opaque_with_light_text():
    """The password prompt in Kiểu macOS: MacTahoe draws dialogs dark and 96 % opaque in light and dark alike, so the
    page behind showed through, and its light theme wrote the account name dark on that dark (VM, 10/12)."""
    mods = engine.load_modules()
    for pid in ("mac-light", "mac-dark"):
        p = engine.load_preset(pid)
        sel = engine.resolve(mods, p["modules"], p["variant"])
        css = engine.compose(mods, sel, p["variant"], build=False)[0]
        mac = css[css.index("===== windows: mactahoe ====="):]
        assert ".modal-dialog {\n  background-color: rgb(42, 42, 42);" in mac, pid
        assert ".polkit-dialog-user-combo:insensitive {\n  color: #dedede;" in mac, pid
        assert ".prompt-dialog-password-entry:focus {\n  color: #ffffff;" in mac, pid


def test_menus_are_opaque():
    """Menus and the Windows Start menu fill with MENUBG: at 98 % the wallpaper showed through the Start menu once
    the module's rules began to win over the theme's (VM, 10/12). The CaramOS look is see-through on purpose, as
    ChromeOS (owner, 15/12), with its text checked in test_see_through_surfaces_keep_text_readable."""
    for f in sorted((LOOK / "modules/windows").glob("*/module.json")):
        for variant, values in json.loads(f.read_text(encoding="utf-8"))["palette"].items():
            if f.parent.name == "chromeos":
                assert re.fullmatch(r"rgba\(\d+, \d+, \d+, 0\.\d+\)", values["MENUBG"]), variant
                continue
            assert re.fullmatch(r"rgb\(\d+, \d+, \d+\)", values["MENUBG"]), (f.parent.name, variant)


def _rgba(value):
    value = value.strip()
    if value.startswith("#"):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5)), 1.0
    n = [float(x) for x in re.findall(r"[\d.]+", value)]
    return tuple(n[:3]), (n[3] if len(n) > 3 else 1.0)


def _over(colour, alpha, under):
    return tuple(alpha * c + (1 - alpha) * u for c, u in zip(colour, under))


def _contrast(a, b):
    def lum(c):
        lin = [v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in c]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_see_through_surfaces_keep_text_readable():
    """The CaramOS look's bar, quick settings and menus are see-through, as ChromeOS (owner, 15/12), with no blur:
    blur would be drawn on the CPU at every frame without a graphics driver. Their text and grey text keep a contrast
    of 4.5:1 over the brightest and the darkest thing behind them (a white window, a black wallpaper). The popups stay
    at 0.94: at 0.86 the desktop's icons and the text of windows behind read through (review, 15/12); only the bar is
    lighter. The launcher lies on a glass of the blurred wallpaper instead (owner, 20/12): nothing behind it shows."""
    pal = MODS["windows"]["chromeos"]["palette"]
    for v in ("light", "dark"):
        text, sub = _rgba(pal[v]["TEXT"])[0], _rgba(pal[v]["SUBTEXT"])[0]
        surfaces = {"quick": MODS["control-center"]["quick"]["vars"][v]["QSURFACE"], "menus": pal[v]["MENUBG"]}
        shelf = MODS["taskbar"]["shelf"]["vars"][v]
        see_through = next(o for o in MODS["taskbar"]["shelf"]["options"] if o["key"] == "transparency")["default"][v]
        shelf = {**shelf, "SHELF_ALPHA": 1 - see_through / 100}
        bar = "#eef3ef" if v == "light" else "#161a17"
        for under in ((255, 255, 255), (0, 0, 0)):
            for name, value in surfaces.items():
                colour, alpha = _rgba(value)
                assert 0.92 <= alpha < 1, (v, name)
                behind = _over(colour, alpha, under)
                assert _contrast(text, behind) >= 4.5 and _contrast(sub, behind) >= 4.5, (v, name, under)
            behind = _over(_rgba(bar)[0], float(shelf["SHELF_ALPHA"]), under)
            pill = _over(_rgba(shelf["PILL"])[0], float(shelf["PILL_ALPHA"]), behind)
            assert _contrast(text, pill) >= 4.5 and _contrast(sub, pill) >= 4.5, (v, "pill", under)
    # No blur, and no blurred shadow under the see-through popups (St blurs a shadow on the CPU at every opening).
    for f in ("control-center/quick/style.css", "windows/chromeos/style.css", "start-menu/launcher/style.css",
              "taskbar/shelf/style.css"):
        css = (LOOK / "modules" / f).read_text(encoding="utf-8")
        for shadow in re.findall(r"box-shadow:([^;]*);", css):
            # a ring (0 0 0 Npx) or a line along the top or bottom edge (inset 0 ±Npx 0 0): no blur either way
            assert shadow.strip() == "none" or re.match(r"\s*(inset )?0 0 0 \d+px |\s*inset 0 -?\d+px 0 0 ", shadow), \
                (f, shadow)


def test_windows_control_center_tiles_react_to_hover():
    """The win11 tile rules outweigh the applet's own :hover: without rules of their own the tiles did not react to
    the pointer (VM, 10/12). They come before the "on" rules, which win on a tie and keep the accent."""
    mods = engine.load_modules()
    for pid in ("win-light", "win-dark"):
        p = engine.load_preset(pid)
        sel = engine.resolve(mods, p["modules"], p["variant"])
        css = engine.compose(mods, sel, p["variant"], build=False)[0]
        cc = css[css.index("===== control-center: win11 ====="):]
        for part in ("simple-tile", "split-main", "split-arrow"):
            hover = cc.index(f".caramos-cc-grid-row .caramos-cc-{part}:hover")
            assert hover < cc.index(".caramos-cc-grid-row .caramos-cc-simple-tile.caramos-cc-tile-active"), (pid, part)
        assert "@" not in cc.split("\n/* =====")[0], pid


def test_caramos_light_and_dark_come_from_its_cinnamon_style(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "STYLES", tmp_path)
    (tmp_path / "10_mint.styles").write_text(json.dumps({"styles": [{"name": "Mint-Y", "light": [{"gtk": "Mint-Y"}]}]}))
    (tmp_path / "20_broken.styles").write_text("{")
    (tmp_path / "30_caramos.styles").write_text(json.dumps({"styles": [{"name": "CaramOS", "default": "light",
        "light": [{"name": "aqua", "gtk": "Cinnamon-Delight", "icons": "Tela-circle-light", "cinnamon": "Cinnamon-Delight",
                   "cursor": "Bibata-Modern-Classic", "default": "true"}],
        "dark": [{"name": "aqua", "gtk": "Cinnamon-Delight-Dark", "icons": "Tela-circle-dark",
                  "cinnamon": "Cinnamon-Delight-Dark", "cursor": "Bibata-Modern-Classic", "default": "true"}]}]}))
    dark = engine.own_variant(True)
    assert dark[0] == ("org.x.apps.portal", "color-scheme", "prefer-dark")  # first, as Control Center does
    assert ("org.cinnamon.desktop.interface", "gtk-theme", "Cinnamon-Delight-Dark") in dark
    assert ("org.cinnamon.theme", "name", "Cinnamon-Delight-Dark") in dark
    assert ("org.cinnamon.desktop.interface", "icon-theme", "Tela-circle-light") in engine.own_variant(False)
    (tmp_path / "30_caramos.styles").unlink()
    assert engine.own_variant(False) == [("org.x.apps.portal", "color-scheme", "prefer-light")]


def test_every_look_of_the_chooser_has_its_presets_and_pictures(build_dir):
    src = (ROOT / "look/firstrun.py").read_text(encoding="utf-8")
    families = re.findall(r'^    \("([a-z-]+)", (?:tr\()?"[^"]+"\)?, tr\("[^"]+"\)\),$', src, re.M)
    # design 7.5, Hyprland since 21/12 (owner: "5 kiểu, thêm Hyprland"), CaramOS cổ điển last since 22/12 (owner)
    assert families == ["caramos", "win", "mac", "hypr", "caramos-classic"]
    assert engine.load_preset(engine.CLASSIC)["restore"] is True
    for family in families:
        for half in ("light", "dark"):
            if family != engine.CLASSIC:
                assert engine.load_preset(engine.preset_for(family, half))["variant"] == half
            assert (LOOK / "previews" / f"{family}-{half}.jpg").is_file(), (family, half)
            assert (LOOK / "previews/xfce" / f"{family}-{half}.jpg").is_file(), (family, half)  # the Xfce edition's


def test_the_chooser_picks_caramos_for_a_new_account(tmp_path, monkeypatch):
    """The card picked when "Bạn quen dùng máy nào?" opens, (on screen, picked): a new account (no active.json) gets
    the new CaramOS look, put on the screen at once; an account on the old look (the {"preset": "caramos",
    "restore": true} of older engines, or caramos-classic) has it picked too, on the screen only with Xong (owner,
    22/12: the newest look is the default, CaramOS cổ điển comes last); another look of the chooser itself."""
    import ast
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("first_pick", "offered")]
    assert len(keep) == 2
    active = tmp_path / "active.json"
    ns = {"engine": engine, "json": json, "CLASSIC": engine.CLASSIC,
          "LOOKS": [("caramos", "", ""), (engine.CLASSIC, "", ""), ("win", "", ""), ("mac", "", ""), ("hypr", "", "")]}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "firstrun.py", "exec"), ns)
    monkeypatch.setattr(engine, "ACTIVE", active)
    # A new account gets the new look dark, as ChromeOS (owner, 15/12); the others keep the half they have.
    assert ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark")
    active.write_text(json.dumps({"schema": 1, "preset": "caramos", "restore": True, "variant": "light"}))
    assert ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark") and ns["offered"]()
    active.write_text(json.dumps({"schema": 1, "preset": engine.CLASSIC, "restore": True, "variant": "dark"}))
    assert ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark") and ns["offered"]()
    active.write_text(json.dumps({"schema": 1, "preset": "caramos-dark", "variant": "dark", "modules": {}}))
    assert ns["first_pick"]() == ("caramos", "caramos", None)
    active.write_text("{")
    assert ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark") and ns["offered"]()
    # An account from before 1.6.0 that CaramOS's update invites (first-run mark "invite") keeps its look on the
    # screen: nothing changes until Xong or a card.
    active.unlink()
    monkeypatch.setattr(engine, "FIRST_RUN", tmp_path / "first-run")
    engine.FIRST_RUN.write_text("# a new account\n")
    assert not engine.invited() and not ns["offered"]() and ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark")
    engine.FIRST_RUN.write_text(engine.INVITE + "\n")
    assert engine.invited() and ns["first_pick"]() == (engine.CLASSIC, "caramos", "dark") and ns["offered"]()
    assert 'tr("CaramOS có giao diện mới") if invite else' in src
    assert "self.on_screen = (on, half)" in src and "self.want = (pick, picked_half or half)" in src
    assert "GLib.idle_add(self._first)" in src


def test_the_offered_look_waits_for_done():
    """An invited account: CaramOS is picked on the page, the desktop stays. Sáng and Tối change the pictures only, Để
    sau closes with nothing changed, Xong puts the look on."""
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    assert [f for f in re.findall(r'^    \("([a-z-]+)", ', src, re.M)] == ["caramos", "win", "mac", "hypr", engine.CLASSIC]
    assert "self.offer = self.want[0] != on and offered()" in src
    assert "if not self.untouched and not self.offer:" in src
    half = src[src.index("    def _on_half("):src.index("    def _choose(")]
    assert half.index("if self.offer:") < half.index("return") < half.index("self._choose(")
    window = src[src.index("class Chooser("):]
    assert "self.later.set_visible(page.untouched or page.offer)" in window
    assert window.count("self.page.accept()") == 1 and 'self.done.connect("clicked", self._on_done)' in window
    assert 'self.later.connect("clicked", lambda _b: self.close())' in window


def test_the_chooser_grows_on_a_full_hd_screen():
    """The five looks in a grid of three columns (owner 21/12: "xếp cho nó thành những cái hình kiểu grid"): 1120 x 680
    with 224 x 126 pictures; on Full HD or larger 1440 x 900 with 336 x 189 ones, by the smallest screen (the window
    opens on any of them). The pictures are screenshots of 1920 x 1080 made at 512 x 288."""
    import ast
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name == "chooser_size")
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "SIZES" for t in n.targets))]
    ns = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "firstrun.py", "exec"), ns)
    small, big = (1120, 690, 192, 108), (1440, 900, 336, 189)
    assert ns["chooser_size"]([]) == small
    assert ns["chooser_size"]([(1366, 768)]) == small
    assert ns["chooser_size"]([(1280, 1024)]) == small
    assert ns["chooser_size"]([(1920, 1080)]) == big
    assert ns["chooser_size"]([(2560, 1440), (1920, 1080)]) == big
    assert ns["chooser_size"]([(1920, 1080), (1366, 768)]) == small
    assert "width_request=pic_width, height_request=pic_height," in src
    assert "default_width=width, default_height=height)" in src
    assert "COLUMNS = 3" in src
    from PIL import Image
    for f in [*(LOOK / "previews").glob("*.jpg"), *(LOOK / "previews/xfce").glob("*.jpg")]:
        assert Image.open(f).size == (512, 288), f.name


def test_the_picked_card_is_drawn_as_the_looks_page():
    """Owner 21/12 ("Như trang Kiểu trong Looks"): the picked look has the frame of CaramOS Looks's picture tiles, a
    2 px line in the accent colour and no tint, and a check mark on its picture."""
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    css = src.split('CSS = b"""', 1)[1].split('"""', 1)[0]
    assert ".thumb-frame { border-radius: 10px; padding: 3px; border: 2px solid transparent; }" in css
    assert ".thumb-frame.picked { border-color: @accent_bg_color; }" in css
    assert "alpha(@accent_bg_color" not in css  # no tinted card
    looks = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert ".thumb-frame.picked { border-color: @accent_bg_color; }" in looks


# ---------------------------------------------------------------- self-repair of the bars (design 7.16)

def test_every_look_has_a_start_button_and_a_window_list():
    """What engine.broken looks for is in every combination of bars, so a missing one is never a look's own."""
    for tb, top in itertools.product(MODS["taskbar"], MODS["topbar"]):
        for align in ("center", "left"):
            p = engine.load_preset("win-light")
            sel = engine.resolve(MODS, {**p["modules"], "taskbar": {"use": tb, "align": align},
                                        "topbar": {"use": top}}, "light")
            uuids = {a.split(":")[3] for a in engine.layout(MODS, sel)["enabled-applets"]}
            assert set(engine.ESSENTIAL) <= uuids, (tb, top, align)
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "const ESSENTIAL = " + json.dumps(list(engine.ESSENTIAL)).replace('"', "'") in js


@pytest.fixture
def applet_dirs(tmp_path):
    d = tmp_path / "applets"
    for uuid in engine.ESSENTIAL:
        (d / uuid).mkdir(parents=True)
    return [tmp_path / "none", d]


WHOLE = ["panel1:left:0:Cinnamenu@json:0", "panel1:center:0:grouped-window-list@cinnamon.org:1",
         "panel1:right:0:calendar@cinnamon.org:7", "panel1:right:1:gone@someone:30"]


@pytest.mark.parametrize("panels, applets, gone, reason", [
    (["1:0:bottom"], WHOLE, None, None),
    (["1:0:bottom", "2:0:top"], WHOLE, None, None),
    ([], WHOLE, None, "no-panel"),
    (["1:0:bottom"], WHOLE[1:], None, "no-start"),
    (["1:0:bottom"], [WHOLE[0]], None, "no-tasks"),
    (["2:0:top"], WHOLE, None, "no-start"),                  # on a bar that is not on
    (["1:0:bottom"], WHOLE, "Cinnamenu@json", "no-start"),   # its applet is gone
    (["1:0:bottom"], ["bad", *WHOLE], None, None),           # a line Cinnamon skips; an applet of the person's own
])
def test_what_broken_bars_are(applet_dirs, panels, applets, gone, reason):
    if gone:
        (applet_dirs[1] / gone).rmdir()
    assert engine.broken(panels, applets, applet_dirs) == reason


def test_gsettings_arrays_are_read():
    assert engine.strv("@as []") == []
    assert engine.strv("['1:0:bottom', '2:0:top']") == ["1:0:bottom", "2:0:top"]
    assert engine.strv(None) == []


@pytest.fixture
def repairs(tmp_path, monkeypatch):
    conf = tmp_path / "conf"
    conf.mkdir()
    for name, rel in (("CONF", ""), ("ACTIVE", "active.json"), ("LOCK", "lock"), ("REPAIRED", "repaired.json"),
                      ("REPAIR_OFF", "repair-off")):
        monkeypatch.setattr(engine, name, conf / rel if rel else conf)
    state = {"broken": ["no-panel", None], "ran": [], "notices": [], "set": []}
    before = {"enabled-applets": "['panel1:left:0:Cinnamenu@json:0']", "panels-enabled": "@as []",
              "panels-height": "['1:40']", "panels-autohide": "['1:false']"}
    monkeypatch.setattr(engine, "bars_broken", lambda: (state["broken"].pop(0), dict(before)))
    monkeypatch.setattr(engine, "run", lambda *a, **kw: state["ran"].append((a, kw)))
    monkeypatch.setattr(engine.subprocess, "Popen", lambda argv, **kw: state["notices"].append(argv))
    engine.ACTIVE.write_text(json.dumps({"schema": 1, "preset": "win-light", "restore": False, "variant": "light",
                                         "modules": {"taskbar": {"use": "bar"}}}))
    return state, before


def test_broken_bars_are_built_again_from_the_look_in_use(repairs):
    state, before = repairs
    assert engine.repair()
    (args, kw), = state["ran"]
    assert args[:2] == ({"taskbar": {"use": "bar"}}, "light")
    assert kw == {"preset_id": "win-light", "keep": False, "partial": True, "hand": engine.HAND}
    assert json.loads(engine.REPAIRED.read_text()) == before  # for the notice's Hoàn tác
    assert state["notices"][0][-1] == "repair-notice"
    state["broken"] = [None]
    assert not engine.repair()  # whole: nothing to do
    assert len(state["ran"]) == 1


def test_a_repair_that_does_not_help_stops_trying(repairs):
    state, _ = repairs
    state["broken"] = ["no-start", "no-start"]
    assert not engine.repair() and engine.REPAIR_OFF.read_text() == "no-start"
    assert not engine.repair() and len(state["ran"]) == 1 and not state["notices"]


def test_no_repair_without_a_look_from_tuy_bien(repairs):
    state, _ = repairs
    engine.ACTIVE.unlink()
    assert not engine.repair() and not state["ran"]


def test_hoan_tac_of_a_repair_puts_the_bars_back_and_stops_repairs(repairs, monkeypatch):
    state, before = repairs
    assert engine.repair()
    monkeypatch.setattr(engine.subprocess, "run", lambda argv, **kw: state["set"].append(argv))
    assert engine.repair_undo()
    assert state["set"] == [["gsettings", "set", "org.cinnamon", k, before[k]] for k in engine.PANEL_KEYS]
    assert engine.REPAIR_OFF.exists() and not engine.REPAIRED.exists()
    assert not engine.repair_undo()  # once


def test_the_notice_asks_before_it_undoes(repairs, monkeypatch):
    undone = []
    monkeypatch.setattr(engine, "repair_undo", lambda: undone.append(1))
    for answer, want in (("undo\n", [1]), ("\n", [1])):
        monkeypatch.setattr(engine.subprocess, "run", lambda argv, **kw: types.SimpleNamespace(stdout=answer))
        engine.repair_notice()
        assert undone == want


def test_the_repair_notice_waits_for_hoan_tac_only_so_long(repairs, monkeypatch):
    """notify-send --action waits until the notice is closed, and a notice nobody clicks can stay for good: the notice
    process gives up after engine.NOTICE_WAIT, and the bars stay repaired."""
    undone, waits = [], []
    monkeypatch.setattr(engine, "repair_undo", lambda: undone.append(1))

    def nobody(argv, timeout=None, **kw):
        waits.append(timeout)
        raise subprocess.TimeoutExpired(argv, timeout)
    monkeypatch.setattr(engine.subprocess, "run", nobody)
    engine.repair_notice()
    assert waits == [engine.NOTICE_WAIT] and 0 < engine.NOTICE_WAIT <= 900 and not undone


def test_a_look_being_applied_is_marked_and_turns_repairs_back_on(user_files, monkeypatch, tmp_path):
    apply = user_files
    import download
    for name in ("ENGINE_MARK", "APPLYING", "REPAIR_OFF", "HISTORY", "LOCK"):
        monkeypatch.setattr(engine, name, engine.CONF / name.lower())
    engine.REPAIR_OFF.write_text("undo")
    seen = []
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: None)
    monkeypatch.setattr(apply, "save_orig", lambda: {"pins": []})
    monkeypatch.setattr(engine, "wallpaper_path", lambda sel, orig, variant=None: None)
    monkeypatch.setattr(engine, "ensure_extension", lambda: seen.append(engine.APPLYING.read_text()))
    monkeypatch.setattr(apply, "caramos", lambda orig, *half: {})
    monkeypatch.setattr(apply, "apply", lambda look: seen.append("applied"))
    monkeypatch.setattr(download, "prune", lambda keep=(): seen.append("pruned"))
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    # The downloaded sets go once CaramOS's own look is on (owner, 17/12), not before.
    assert seen == [str(os.getpid()), "applied", "pruned"] and not engine.APPLYING.exists()
    assert engine.ENGINE_MARK.read_text() == str(engine.HERE / "engine.py") and not engine.REPAIR_OFF.exists()
    monkeypatch.setattr(apply, "apply", lambda look: 1 / 0)
    seen.clear()
    with pytest.raises(ZeroDivisionError):
        engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert not engine.APPLYING.exists()  # also when it fails
    assert "pruned" not in seen  # a look that did not come back keeps its sets


# ---------------------------------------------------------------- Màn khởi động (Mọi tài khoản, design 7.9)

@pytest.fixture
def boot(tmp_path, monkeypatch):
    themes = tmp_path / "themes"
    for name in ("caramos/caramos.plymouth", "caramos-khe/caramos-khe.plymouth", "bgrt/bgrt.plymouth"):
        (themes / name).parent.mkdir(parents=True)
        (themes / name).write_text("[Plymouth Theme]\n")
    monkeypatch.setattr(engine, "PLYMOUTH", themes)
    state = {"listed": [str(themes / "caramos/caramos.plymouth"), str(themes / "bgrt/bgrt.plymouth")],
             "initramfs": 0, "calls": []}
    link = themes / "default.plymouth"

    def fake_run(args, **kw):
        state["calls"].append(list(args))
        if args[:2] == ["update-alternatives", "--list"]:
            return subprocess.CompletedProcess(args, 0, "\n".join(state["listed"]) + "\n", "")
        if args[:2] == ["update-alternatives", "--install"]:
            state["listed"].append(args[4])
        if args[:2] == ["update-alternatives", "--set"]:
            link.unlink(missing_ok=True)
            link.symlink_to(args[3])
        if args[0] == "update-initramfs":
            return subprocess.CompletedProcess(args, state["initramfs"], "", "E: No space left on device\n")
        return subprocess.CompletedProcess(args, 0, "", "")
    monkeypatch.setattr(engine.subprocess, "run", fake_run)
    link.symlink_to(themes / "caramos/caramos.plymouth")
    return state


def test_the_boot_screen_moves_between_khe_dong_and_khe_tinh(boot):
    themes = engine.PLYMOUTH
    assert engine.boot_screen() == ("still", ["khe", "still"])
    assert engine.system_boot("khe") is None
    khe = str(themes / "caramos-khe/caramos-khe.plymouth")
    assert boot["calls"][1:] == [
        ["update-alternatives", "--install", str(themes / "default.plymouth"), "default.plymouth", khe, "100"],
        ["update-alternatives", "--set", "default.plymouth", khe],
        ["update-initramfs", "-u"]]
    assert engine.boot_screen()[0] == "khe"
    boot["calls"].clear()
    assert engine.system_boot("khe") is None and boot["calls"] == []  # already: nothing to write
    assert engine.system_boot("still") is None  # registered by the ISO with 300: its priority stays
    assert not any(c[:2] == ["update-alternatives", "--install"] for c in boot["calls"])
    assert engine.boot_screen()[0] == "still"
    (themes / "default.plymouth").unlink()
    (themes / "default.plymouth").symlink_to(themes / "bgrt/bgrt.plymouth")
    assert engine.boot_screen()[0] is None  # someone chose another one: neither is ticked


def test_a_boot_screen_that_cannot_be_written_stays_as_it_was(boot, monkeypatch):
    boot["initramfs"] = 1
    assert engine.system_boot("khe") == "Ổ /boot đã đầy, nên chưa đổi được màn khởi động."
    assert engine.boot_screen()[0] == "still"
    (engine.PLYMOUTH / "caramos-khe/caramos-khe.plymouth").unlink()
    assert engine.boot_screen() == ("still", ["still"])
    assert engine.system_boot("khe") == "Chưa cài màn khởi động đó."
    monkeypatch.setattr(os, "geteuid", lambda: 1000)
    for argv in (["boot", "still"], ["boot", "khe"]):
        with pytest.raises(SystemExit) as e:
            engine.system_command(argv)
        assert e.value.code == engine.NOT_ROOT
    with pytest.raises(SystemExit) as e:
        engine.system_command(["boot", "bgrt"])
    assert "boot khe|still" in str(e.value.code)


def test_machine_page_offers_the_boot_screen_through_the_helper():
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'command=system_command("boot", which)' in src
    assert 'if len(have) < 2:' in src  # hidden without both boot screens


def test_picture_tiles_work_from_the_keyboard_and_show_a_mark():
    """Design 7.3: the window works from the keyboard alone, and colour is not the only sign of the picked tile. Every
    grid of pictures (sets, logos, wallpapers) goes through pick_flow: FlowBox's child-activated (a click, Enter or
    Space), a check mark on the picked tile, and its name for screen readers. The first-run cards are buttons."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "GestureClick" not in src
    assert len(re.findall(r"^ +(tiles = )?pick_flow\(flow, ", src, re.M)) == 3
    assert 'flow.connect("child-activated", activated)' in src
    assert 'icon_name="object-select-symbolic"' in src and "mark.set_visible(v == value)" in src
    # Tab from the sidebar goes into the page, not to the next page (GtkListBox takes Tab as Down).
    assert "Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)" in src
    assert "self.page_box.child_focus(Gtk.DirectionType.TAB_FORWARD)" in src
    first = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    assert 'Gtk.Button(css_classes=["first-card"], valign=Gtk.Align.START)' in first
    assert "card.mark.set_visible(f == family)" in first


def test_picking_back_the_part_in_use_leaves_nothing_to_apply():
    """A tile picked and then the one in use again: Áp dụng stays off and "(đã chỉnh)" goes, as for a file of the
    look in use. The engine's same_on_screen decides, the same check as _open_file's."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    changed = src[src.index("    def _changed(self):"):src.index("    def _sync_buttons(self):")]
    assert "self.dirty = self._needs_apply()" in changed
    assert "not engine.same_on_screen(self.mods, self._data(), active)" in changed  # in _needs_apply
    assert "self.dirty = True" not in changed
    p = engine.load_preset("win-light")
    a = {"preset": "win-light", "variant": "light", "modules": engine.resolve(MODS, p["modules"], "light")}
    b = json.loads(json.dumps(a))
    b["modules"]["icons"] = {"use": "humanity"}
    assert not engine.same_on_screen(MODS, a, b)
    b["modules"]["icons"] = json.loads(json.dumps(a["modules"]["icons"]))
    assert engine.same_on_screen(MODS, a, b)


@pytest.fixture
def no_network(tmp_path, monkeypatch):
    """engine.run() on Cinnamon with none of the caramos-* sets on the computer and no network to download them."""
    import apply
    import download
    conf = tmp_path / "look"
    rel = {name: getattr(engine, name).relative_to(engine.CONF)
           for name in ("CONF", "ACTIVE", "HISTORY", "PENDING", "LOCK", "ENGINE_MARK", "APPLYING", "REPAIR_OFF")}
    for name, path in rel.items():
        monkeypatch.setattr(engine, name, conf / path)
    monkeypatch.setattr(apply, "STATE", tmp_path / "state")
    monkeypatch.setattr(apply, "REFRESHED", tmp_path / "state" / "refreshed")
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    monkeypatch.setattr(engine, "by_hand", lambda a=None: {})
    monkeypatch.setattr(engine, "ensure_extension", lambda: None)
    monkeypatch.setattr(engine, "write_css", lambda css: None)
    monkeypatch.setattr(download, "here", lambda key, system=False: False)

    def offline(keys, progress=None, system=False):
        raise download.DownloadError(download.OFFLINE)
    monkeypatch.setattr(download, "ensure", offline)
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gwl": {},
            "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    monkeypatch.setattr(apply, "save_orig", lambda: orig)
    applied = []
    monkeypatch.setattr(apply, "apply", applied.append)
    return applied


def test_a_look_picked_with_no_network_changes_what_it_can(no_network, capsys):
    """The first login with no network (design 7.5): Kiểu macOS still moves the bars, the window buttons and the
    Start logo; the icons, window theme, cursor and wallpaper stay CaramOS's own until CaramOS Looks can download their
    sets."""
    import apply
    p = engine.load_preset("mac-light")
    with pytest.raises(download_error()):  # CaramOS Looks's Áp dụng: all of it or nothing
        engine.run(p["modules"], "light", p.get("pins"), preset_id="mac-light", hand=())
    assert not no_network and not engine.ACTIVE.exists()
    engine.run(p["modules"], "light", p.get("pins"), preset_id="mac-light", hand=(), partial=True)
    assert "download-error Không tải được" in capsys.readouterr().err
    [look] = no_network
    own = engine.resolve(MODS, engine.load_preset(engine.CLASSIC)["modules"], "light")
    mac = engine.resolve(MODS, p["modules"], "light")
    want = engine.build_look(MODS, own, "light", apply.save_orig(), None)
    for key in ("theme", "icons", "cursor"):
        assert look[key] == want[key], key
    assert look["enabled-applets"] == engine.build_look(MODS, mac, "light", apply.save_orig(), p.get("pins"))[
        "enabled-applets"]  # the macOS bars
    a = json.loads(engine.ACTIVE.read_text(encoding="utf-8"))
    assert a["modules"] == mac and a["preset"] == "mac-light"  # CaramOS Looks shows the look picked
    assert a["missing"] == ["windows", "icons", "cursor", "wallpaper"] == engine.missing_parts()
    assert look["bg"] is None  # the user's own picture from before, as in CaramOS's look


def test_the_parts_waiting_for_their_sets_keep_their_options(monkeypatch):
    import download
    p = engine.load_preset("mac-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    sel["wallpaper"]["file"] = "Hoa khế sáng.jpg"
    monkeypatch.setattr(download, "wanted_by_part", lambda mods, s: {"windows": ["themes/caramos-mactahoe-light"],
                                                                     "wallpaper": ["wallpapers/caramos-wallpapers"]})
    monkeypatch.setattr(download, "here", lambda key, system=False: key.startswith("wallpapers/"))
    shown, parts = engine.without_missing_sets(MODS, sel, "light")
    assert parts == ["windows"] and shown["wallpaper"] == sel["wallpaper"]  # the wallpapers are here
    assert shown["windows"]["use"] == "caramos" and shown["windows"]["buttons"] == "left"  # on the left, as macOS
    assert {s: shown[s] for s in engine.SLOTS if s != "windows"} == {s: sel[s] for s in engine.SLOTS if s != "windows"}
    monkeypatch.setattr(download, "here", lambda key, system=False: False)
    shown, parts = engine.without_missing_sets(MODS, sel, "light")
    assert parts == ["windows", "wallpaper"] and shown["wallpaper"]["file"] == "caramos"


def download_error():
    import download
    return download.DownloadError


def test_the_window_fits_a_small_screen():
    """1180 x 780, smaller on a smaller screen with room for the panel and the title bar (the App Center's rule): Xfce
    left the bottom of the window below a 1366 x 768 screen."""
    import ast
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    keep = [n for n in ast.parse(src).body if (isinstance(n, ast.FunctionDef) and n.name == "window_size")
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "WINDOW_SIZE" for t in n.targets))]
    ns = {}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "customize.py", "exec"), ns)
    size = ns["window_size"]
    assert size([]) == (1180, 780)
    assert size([(1920, 1080)]) == (1180, 780)
    assert size([(1280, 800)]) == (1180, 736)
    assert size([(1368, 768)]) == (1180, 704)
    assert size([(1024, 768)]) == (976, 704)
    assert size([(1920, 1080), (1366, 768)]) == (1180, 704)
    assert "width, height = window_size(firstrun.screens())" in src
    assert "default_width=width, default_height=height)" in src


def test_the_pages_grow_on_a_full_hd_screen():
    """Adw.PreferencesPage keeps its groups in a 600 px column: maximized on 1920x1080 that was a thin strip in the
    middle. Every page of the window gets the App Center's 1040 px (narrowing below 720), the cards of a part three to a
    line."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "CONTENT_WIDTH = 1040\nTIGHTENING_WIDTH = 720\n" in src
    assert "page = Adw.PreferencesPage()\n        self._widen(page)\n        if row.key == \"presets\":" in src
    assert "max_children_per_line=3, min_children_per_line=1," in src
    # Cards side by side: the icons of one with "Tải 5,8 MB" under its name stay level with the next card's.
    assert "vexpand=True, valign=Gtk.Align.END)" in src
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    # What _widen counts on: the page's clamp is there as soon as the page is made.
    todo, clamps = [Adw.PreferencesPage()], []
    while todo:
        w = todo.pop()
        if isinstance(w, Adw.Clamp):
            clamps.append(w)
        child = w.get_first_child()
        while child is not None:
            todo.append(child)
            child = child.get_next_sibling()
    assert [c.get_maximum_size() for c in clamps] == [600]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_launchpad_darkens_a_light_wallpaper_more():
    """White labels and search text on the blurred wallpaper: 30 % darker on a dark picture, as before, up to 55 % on
    a light one (the macOS look's light wallpaper left the search text white on #b5b5ae)."""
    js = (LOOK / "launchpad.js").read_text(encoding="utf-8")
    start = js.index("function dimForLightness(")
    body = js[start:js.index("\n}\n", start) + 3]
    check = body + "console.log(JSON.stringify([0, 0.2, 0.45, 0.675, 0.83, 0.9, 1].map(dimForLightness)));"
    r = subprocess.run(["node", "-e", check], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [0.3, 0.3, 0.3, 0.43, 0.51, 0.55, 0.55]
    assert "dim.style = `background-color: rgba(0, 0, 0, ${dimFor(blur)});`;" in js
    assert "GdkPixbuf.Pixbuf.new_from_file_at_scale(blur, 16, 16, false)" in js
    # Xfce's Launchpad (wallimg.launchpad, pad-background) dims its own copy the same way.
    import wallimg
    assert [wallimg.pad_dim(x) for x in (0, 0.2, 0.45, 0.675, 0.83, 0.9, 1)] == [30, 30, 30, 43, 51, 55, 55]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_menus_lay_out_in_pixels_of_the_screen():
    """Mkt, 22/12: at 200 % the menus were half their size, the tiles over each other. An actor's length is in real
    pixels (St scales only the stylesheet and the icons), so each constant goes through px()."""
    constants = {"launcher.js": "WIDTH HEIGHT GAP SIDE SHADE PAD MIN_HEIGHT", "launchpad.js": "",
                 "winstart.js": "WIDTH PAD CELL_W CELL_H"}
    for name, names in constants.items():
        js = (LOOK / name).read_text(encoding="utf-8")
        assert "const px = n => n * (global.ui_scale || 1);" in js, name
        code = [line.split("//")[0] for line in js.splitlines()]
        for const in names.split():
            for line in code:
                if re.search(rf"\b{const}\b", line) and not line.startswith("const "):
                    assert re.search(rf"px\([^()]*\b{const}\b", line), f"{name}: {line.strip()}"
        for line in code:  # no bare number for an actor's size or place
            assert not re.search(r"\b(?:width|height): \d|set_(?:width|height|size|position)\(\d", line), f"{name}: {line.strip()}"


def test_the_launchers_search_as_the_start_menu_with_the_app_center():
    """Owner (17/12): Launchpad found nothing for "any desk", and neither launcher offered apps from the App Center as
    CaramOS's classic Start Menu does. Both search with its caramosSearch.js (a copy of caramos-ota's
    start_menu_search, kept the same), copied next to them, and list up to three apps to get from the App Center."""
    for name in ("launcher.js", "launchpad.js"):
        js = (LOOK / name).read_text(encoding="utf-8")
        assert "require('./caramosSearch')" in js and "caramosSearch.appCenterApps(q, " in js, name
        assert "caramosSearch.rank(q, entries)" in js, name
    apply_py = (LOOK / "apply.py").read_text(encoding="utf-8")
    assert 'copy_in(HERE / "caramosSearch.js", d / "caramosSearch.js")' in apply_py
    check = """
const s = require(process.argv[1]);
const catalog = {apps: [{id: 'anydesk', name: 'AnyDesk', install: {flatpak: 'com.anydesk.Anydesk'}},
                        {id: 'zalo', name: 'Zalo', install: {}}]};
const out = {};
for (const q of ['any desk', 'anydesk', 'Any Desk', 'zalo', 'an']) {
    out[q] = s.suggest(q, catalog, null, () => false).map(r => s.appCenterLink(r));
}
out.joined = s.fieldScore(s.words('team viewer'), s.words('Teamviewer')) > 0.9;
console.log(JSON.stringify(out));"""
    r = subprocess.run(["node", "-e", check, str(LOOK / "caramosSearch.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    for q in ("any desk", "anydesk", "Any Desk"):
        assert out[q] == ["caramos-app://install/com.anydesk.Anydesk"], q
    assert out["zalo"] == ["caramos-app://install/zalo"] and out["an"] == [] and out["joined"]


def test_launchpad_search_finds_settings_panes_its_grid_leaves_out():
    """Launchpad's grid leaves Cinnamon's settings panes in System Settings (folders and "Bỏ nhóm" alike), as a Mac
    does, but its search finds them, as xfce4-caramos-plugin's Launchpad does on Xfce."""
    js = (LOOK / "launchpad.js").read_text(encoding="utf-8")
    assert "get_all().filter(findable)" in js
    assert "this.root = FLAT ? this.allApps.filter(listed) : menuGroups(listed);" in js
    assert "this.allApps.map(app => caramosSearch.entryFor(app))" in js  # the search: every app
    start = js.index("function findable(")
    body = js[start:js.index("\n}\n", js.index("function listed(")) + 3]
    check = body + """
const app = (id, nodisplay = false) => ({get_id: () => id, get_nodisplay: () => nodisplay,
                                         get_app_info: () => ({should_show: () => true})});
console.log(JSON.stringify([findable(app('cinnamon-settings-display.desktop')),
                            listed(app('cinnamon-settings-display.desktop')), listed(app('firefox.desktop')),
                            findable(app('x.desktop', true))]));"""
    r = subprocess.run(["node", "-e", check], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [True, False, True, False]


# ---------------------------------------------------------------- Start logos (design 7.9)

def test_the_start_logo_choices():
    mods = engine.load_modules()
    opt = next(o for o in mods["start-button"]["khe"]["options"] if o["key"] == "icon")
    assert opt["default"] == "khe-spin"
    for c in opt["choices"]:  # the pictures themselves: test_module_json
        assert ("dark_bar" in c) == ("light_bar" in c)


def logo_for(pid, variant=None, **parts):
    mods = engine.load_modules()
    p = engine.load_preset(pid)
    variant = variant or p["variant"]
    chosen = json.loads(json.dumps(p["modules"]))
    for slot, values in parts.items():
        chosen[slot] = values if "use" in values else {**chosen.get(slot, {}), **values}
    sel = engine.resolve(mods, chosen, variant)
    path, spin = engine.start_logo(mods, sel, variant)
    return path.stem, spin


def test_a_one_colour_logo_is_white_on_a_dark_bar_and_dark_on_a_light_one():
    assert logo_for("mac-light") == ("khe-dark", False)    # the see-through top bar, dark text
    assert logo_for("mac-dark") == ("khe-white", False)
    mono = {"use": "khe", "icon": "khe-mono"}
    assert logo_for("win-light", **{"start-button": mono})[0] == "khe-dark"   # light taskbar
    assert logo_for("win-dark", **{"start-button": mono})[0] == "khe-white"
    assert logo_for("unity-light", **{"start-button": mono})[0] == "khe-white"  # its bar is dark in light too
    assert logo_for("win-light", **{"start-button": mono, "taskbar": {"bar_color": "#101010"}})[0] == "khe-white"
    # Start on the taskbar below a top bar: the taskbar decides
    out = {"use": "khe", "icon": "khe-outline"}
    assert logo_for("mac-dark", **{"start-button": out, "topbar": {"start_here": False}})[0] == "khe-outline-white"
    assert logo_for("mac-light", **{"start-button": out, "topbar": {"use": "none"}})[0] == "khe-outline-dark"


def test_like_caramos_turns_when_the_logo_is_caramos_own():
    mods = engine.load_modules()
    p = engine.load_preset("win-light")
    sel = engine.resolve(mods, {**p["modules"], "start-button": {"use": "caramos"}}, "light")
    for icon, spin in ((engine.CARAMOS_LOGO, True), ("/home/me/mine.png", False)):
        orig = {"menu": {"menu-icon": icon}, "pins": [], "calendar": {}, "gs": {}}
        look = engine.build_look(mods, sel, "light", orig, None)
        assert look["spin"] is spin and look["menu"]["menu-icon"] == icon


def test_the_new_notifications_card_is_the_extension_s(user_files, monkeypatch):
    """"Thẻ nhỏ báo thông báo mới" (status notify_summary) on Cinnamon: off in every preset; on, the look carries the
    words and whether it is dark, and run() leaves them in NOTIFY_SUMMARY for the extension after the applets are set,
    and takes the mark away for a look without it and for CaramOS's own. The extension has the card and its CSS."""
    apply = user_files
    import download
    m = MODS["status"]["caramos"]
    opt = next(o for o in m["options"] if o["key"] == "notify_summary")
    assert opt["type"] == "switch" and opt["default"] is False
    orig = {"pins": [], "menu": {}, "gs": {}, "calendar": {}}
    for pid in PRESETS:
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert "notify-summary" not in engine.build_look(MODS, sel, "light", orig, None), pid
    modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
    modules.setdefault("status", {"use": "caramos"})["notify_summary"] = True
    sel = engine.resolve(MODS, modules, "dark")
    assert engine.build_look(MODS, sel, "dark", orig, None)["notify-summary"] == {"words": "%d thông báo mới",
                                                                                  "dark": True}
    assert engine.status_choices(MODS, sel) == {}  # not the Control Center's: no copy for it
    monkeypatch.setattr(engine, "NOTIFY_SUMMARY", engine.CONF / "notify-summary")
    for name in ("APPLYING", "REPAIR_OFF", "HISTORY", "LOCK", "SPIN"):
        monkeypatch.setattr(engine, name, engine.CONF / name.lower())
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: None)
    monkeypatch.setattr(apply, "save_orig", lambda: orig)
    monkeypatch.setattr(engine, "wallpaper_path", lambda sel, orig, variant=None: None)
    monkeypatch.setattr(engine, "ensure_extension", lambda: None)
    looks = [{"spin": False, "notify-summary": {"words": "%d thông báo mới", "dark": False}}, {"spin": False}]
    monkeypatch.setattr(engine, "build_look", lambda *a: looks.pop(0))
    monkeypatch.setattr(apply, "caramos", lambda orig, *half: {})
    applied = []
    monkeypatch.setattr(apply, "apply", lambda look: applied.append((look, engine.NOTIFY_SUMMARY.exists())))
    engine.run({}, "light", preset_id="win-light")
    assert json.loads(engine.NOTIFY_SUMMARY.read_text(encoding="utf-8")) == {"words": "%d thông báo mới", "dark": False}
    assert "notify-summary" not in applied[-1][0] and applied[-1][1] is False  # written after the applets
    engine.run({}, "light", preset_id="win-light")
    assert not engine.NOTIFY_SUMMARY.exists()
    engine.NOTIFY_SUMMARY.write_text("{}")
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert not engine.NOTIFY_SUMMARY.exists()
    ext = LOOK / "extension" / engine.EXT_UUID
    js = (ext / "extension.js").read_text(encoding="utf-8")
    assert "const SUMMARY = GLib.build_filenamev([DIR, 'notify-summary']);" in js and "summaryEnable();" in js
    assert "summaryDisable();" in js and "'notifications@cinnamon.org'" in js
    assert ".caramos-notify-summary {" in (ext / "stylesheet.css").read_text(encoding="utf-8")


def test_the_title_bar_of_maximised_windows_goes_with_the_option(user_files, monkeypatch):
    """"Ẩn thanh tiêu đề khi phóng to" (topbar max_titleless) on Cinnamon: off in every preset; on, with the app name on
    the top bar to hold the window's buttons, run() leaves TITLELESS for the extension and the applet; without the app
    name, a look without the option and CaramOS's own take it away. The extension restores every frame it took."""
    apply = user_files
    import download
    opt = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "max_titleless")
    assert opt["type"] == "switch" and opt["default"] is False and opt["xfce"] == "appname-2"
    assert "appname-2" in engine.XFCE_FEATURES
    orig = {"pins": [], "menu": {}, "gs": {}, "calendar": {}}
    for pid in PRESETS:
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert "titleless" not in engine.build_look(MODS, sel, "light", orig, None), pid

    def sel_with(**topbar):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"].update(topbar)
        return engine.resolve(MODS, modules, "light")
    assert engine.build_look(MODS, sel_with(max_titleless=True), "light", orig, None)["titleless"] is True
    assert "titleless" not in engine.build_look(MODS, sel_with(max_titleless=True, appname=False), "light", orig, None)
    monkeypatch.setattr(engine, "TITLELESS", engine.CONF / "titleless")
    for name in ("APPLYING", "REPAIR_OFF", "HISTORY", "LOCK", "SPIN", "NOTIFY_SUMMARY"):
        monkeypatch.setattr(engine, name, engine.CONF / name.lower())
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: None)
    monkeypatch.setattr(apply, "save_orig", lambda: orig)
    monkeypatch.setattr(engine, "wallpaper_path", lambda sel, orig, variant=None: None)
    monkeypatch.setattr(engine, "ensure_extension", lambda: None)
    looks = [{"spin": False, "titleless": True}, {"spin": False}]
    monkeypatch.setattr(engine, "build_look", lambda *a: looks.pop(0))
    monkeypatch.setattr(apply, "caramos", lambda orig, *half: {})
    applied = []
    monkeypatch.setattr(apply, "apply", lambda look: applied.append(look))
    engine.run({}, "light", preset_id="mac-light")
    assert engine.TITLELESS.exists() and "titleless" not in applied[-1]
    engine.run({}, "light", preset_id="mac-light")
    assert not engine.TITLELESS.exists()
    engine.TITLELESS.touch()
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert not engine.TITLELESS.exists()
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "const TITLELESS = GLib.build_filenamev([DIR, 'titleless']);" in js
    assert "bareEnable();" in js and "bareDisable();" in js and "!w.is_client_decorated()" in js
    assert "bareMonitors().has(w.get_monitor())" in js  # a monitor with no app name on its bar keeps frames
    applet = (ROOT / "applets" / "caramos-appname@caramos" / "applet.js").read_text(encoding="utf-8")
    assert "'caramos', 'look', 'titleless'" in applet and "w.unmaximize(Meta.MaximizeFlags.BOTH)" in applet


def test_the_moving_logo_is_the_colour_one_and_says_so():
    assert logo_for("win-light", **{"start-button": {"use": "khe", "icon": "khe-spin"}}) == ("khe-color", True)
    assert logo_for("win-light", **{"start-button": {"use": "khe", "icon": "khe-color"}}) == ("khe-color", False)
    assert logo_for("win-light") == ("glass-1", False)


def test_the_spin_mark_follows_the_look(user_files, monkeypatch):
    apply = user_files
    import download
    monkeypatch.setattr(engine, "SPIN", engine.CONF / "start-spin")
    for name in ("APPLYING", "REPAIR_OFF", "HISTORY", "LOCK"):
        monkeypatch.setattr(engine, name, engine.CONF / name.lower())
    monkeypatch.setattr(download, "ensure", lambda keys, progress=None, system=False: None)
    orig = {"pins": [], "menu": {}, "gs": {}, "calendar": {}}
    monkeypatch.setattr(apply, "save_orig", lambda: orig)
    monkeypatch.setattr(engine, "wallpaper_path", lambda sel, orig, variant=None: None)
    monkeypatch.setattr(engine, "ensure_extension", lambda: None)
    monkeypatch.setattr(engine, "build_look", lambda *a: {"spin": seen.pop(0)})
    monkeypatch.setattr(apply, "caramos", lambda orig, *half: {})
    applied = []
    monkeypatch.setattr(apply, "apply", applied.append)
    seen = [True, False]
    engine.run({}, "light", preset_id="win-light")
    assert engine.SPIN.exists() and "spin" not in applied[-1]
    engine.run({}, "light", preset_id="win-light")
    assert not engine.SPIN.exists()
    engine.SPIN.touch()
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert not engine.SPIN.exists()  # someone's own logo: who knows how it looks turned
    orig["menu"]["menu-icon"] = engine.CARAMOS_LOGO
    engine.run({}, "light", restore=True, preset_id=engine.CLASSIC)
    assert engine.SPIN.exists()  # CaramOS's own khế
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "'start-spin'" in js and f"const START = '{engine.ESSENTIAL[0]}'" in js
    assert f"const CARAMOS_LOGO = '{engine.CARAMOS_LOGO}'" in js


def test_the_own_logo_is_used_while_it_is_there(tmp_path, monkeypatch):
    monkeypatch.setattr(engine, "OWN_LOGO", tmp_path / "share")
    mine = {"start-button": {"use": "khe", "icon": "custom"}}
    assert logo_for("win-light", **mine) == ("khe-color", True)  # none picked: the module's default
    first = engine.save_own_logo(b"\x89PNG one")
    assert logo_for("win-light", **mine) == (first.stem, False)  # it stands still
    second = engine.save_own_logo(b"\x89PNG two")
    assert second != first and not first.exists() and engine.own_logo() == second  # a new name for Cinnamon
    assert not list(engine.OWN_LOGO.glob("*.tmp"))


def test_a_picked_picture_becomes_a_small_png(tmp_path):
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("GTK 4 not installed")
    from gi.repository import GdkPixbuf
    big = tmp_path / "big.png"
    big.write_bytes(b"\x89PNG" + bytes(engine.OWN_LOGO_MAX))
    other = tmp_path / "a.png"
    other.write_text("not a picture")
    assert customize.own_logo_png(str(big)) == "Ảnh lớn hơn 1 MB. Hãy chọn ảnh nhỏ hơn."
    assert customize.own_logo_png(str(other)) == "Chỉ dùng được ảnh PNG hoặc SVG."
    png = customize.own_logo_png(str(ROOT / "assets/logo/khe-outline-dark.svg"))
    out = tmp_path / "out.png"
    out.write_bytes(png)
    pb = GdkPixbuf.Pixbuf.new_from_file(str(out))
    assert (pb.get_width(), pb.get_height()) == (256, 256) and pb.get_has_alpha()


def test_xfce_gets_the_logo_the_bar_needs_and_never_a_turning_one():
    """Whisker draws a still picture: the turning khế is the coloured one there, and the one-colour khế follows the
    bar as on Cinnamon. CaramOS Looks leaves the turning choice out on Xfce and shows the coloured one picked."""
    mods = engine.load_modules()
    for pid, icon, want in (("win-light", "khe-spin", "khe-color"), ("win-dark", "khe-mono", "khe-white"),
                            ("win-light", "khe-mono", "khe-dark"), ("unity-light", None, "khe-white")):
        p = engine.load_preset(pid)
        chosen = json.loads(json.dumps(p["modules"]))
        if icon:
            chosen["start-button"] = {"use": "khe", "icon": icon}
        sel = engine.resolve(mods, chosen, p["variant"])
        look = engine.xfce_look(mods, sel, p["variant"], {"menu": {}, "pins": [], "gs": {}, "calendar": {}}, "")
        assert pathlib.Path(look["logo"]).stem == want, (pid, icon)
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "if XFCE and c.get(\"spin\"):" in src and "value = shown_value(o, value)" in src


def test_the_white_and_black_khe_of_older_looks_become_the_one_colour_khe():
    """Before the one-colour khế the module had "khe-white" and "khe-dark" (looks saved then, the Unity and macOS
    presets): they read as the one-colour khế, which is white on their dark bars, not as the default."""
    mods = engine.load_modules()
    opt = next(o for o in mods["start-button"]["khe"]["options"] if o["key"] == "icon")
    for old in ("khe-white", "khe-dark"):
        assert engine.clean(opt, old, "dark") == "khe-mono"
    assert engine.clean(opt, "khe-nothing", "dark") == opt["default"]
    assert logo_for("mac-dark", **{"start-button": {"use": "khe", "icon": "khe-white"}}) == ("khe-white", False)


# ---------------------------------------------------------------- the new default look: the shelf

def shelf_sel(variant="light", **taskbar):
    """win-light with the shelf for a taskbar (the new look's preset comes with Task 7)."""
    modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
    modules["taskbar"] = {"use": "shelf", **taskbar}
    modules["windows"] = {"use": "chromeos"}
    return engine.resolve(MODS, modules, variant)


def test_shelf_has_no_show_desktop():
    """The shelf (design 0, 3): the round khế left, the apps in the middle, then the tray, the date and the status
    pills and Feedback & Help; no Show desktop corner and no option for one."""
    m = MODS["taskbar"]["shelf"]
    assert m["layout"] == {"panel": "bottom", "left": ["start"], "center": ["tasks"],
                           "right": ["tray", "printers", "notifications", "clock", "control-center", "help"]}
    assert not any(o["key"] == "show_desktop" for o in m["options"])
    style = next(o for o in m["options"] if o["key"] == "style")
    assert style["default"] == "shelf" and [c["value"] for c in style["choices"]] == ["shelf", "islands"]
    assert [c["label"]["vi"] for c in style["choices"]] == ["Một thanh liền", "Ba cụm"]
    icon = next(o for o in m["options"] if o["key"] == "icon")
    assert (icon["default"], icon["min"], icon["max"]) == (32, 24, 32)
    for style in ("shelf", "islands"):
        sel = shelf_sel(style=style)
        (_, _, _, lay), = engine.bars(MODS, sel)
        assert "show-desktop" not in lay["right"], style
        css = engine.compose(MODS, sel, "light", build=False)[0]
        assert "show-desktop" not in css
    # The marks: the focused app on a plate with an orange mark under it, a dot under the others that run.
    for v, pill in (("light", "#d8e3db"), ("dark", "#2b322d")):
        sel = shelf_sel(v)
        env = {**engine.legacy_sel(MODS, sel, v)["taskbar"], "VARIANT": v, **MODS["windows"]["chromeos"]["palette"][v],
               **MODS["taskbar"]["shelf"]["vars"][v]}  # the shelf's own drawings, Xfce's until it has the blocks
        focus = engine.render((ROOT / "look/modules/taskbar/shelf/focus.svg.in").read_text(encoding="utf-8"), env, "f")
        assert f'fill="{pill}"' in focus and 'fill="#f9a825"' in focus and 'width="14" height="4"' in focus
        run = engine.render((ROOT / "look/modules/taskbar/shelf/run.svg.in").read_text(encoding="utf-8"), env, "r")
        assert 'width="4" height="4"' in run and MODS["windows"]["chromeos"]["palette"][v]["SUBTEXT"] in run
        ET.fromstring(focus), ET.fromstring(run)


def test_shelf_islands_on_cinnamon_draw_their_own_islands():
    """"Ba cụm" on Cinnamon: the new colours, so the islands are the shelf's own CSS, not Cinnamon-Delight's."""
    css = engine.compose(MODS, shelf_sel(style="islands"), "light", build=False)[0]
    assert ".panel-bottom .grouped-window-list-box {" in css and ".panel-bottom .panelRight {" in css
    assert "rgba(238, 243, 239, 0.82)" in css
    flat = engine.compose(MODS, shelf_sel(), "light", build=False)[0]
    assert "#panel.panel-bottom {\n  background-color: rgba(238, 243, 239, 0.82);" in flat


def test_shelf_islands_on_xfce_keep_the_round_right_island():
    """"Ba cụm" on Xfce: the right island is xfce_block_islands's pieces in the tray block's look (Feedback & Help
    ends it round); the shelf's round patches and pills for the one bar would square it off and leave Feedback & Help
    outside it."""
    islands = engine.compose_xfce(MODS, shelf_sel(style="islands"), "light")
    shelf = engine.compose_xfce(MODS, shelf_sel(), "light")
    for rule in ("\n#clock-button:hover label,", "\n#caramos-cc-indicator image,"):
        assert rule not in islands and rule in shelf, rule
    # G6: the right island in the tray block's look (engine.xfce_block_islands), Feedback & Help its round end
    help_ = islands.split("#launcher-6 button {\n")[-1].split("}")[0]
    assert "border-radius: 0px 20px 20px 0px;" in help_ and "rgba(238, 243, 239, 0.82)" in help_
    assert "@define-color caramos_island " in islands


def test_khe_circle_is_orange_on_a_round_plate():
    """The round menu button (owner, section 0): CaramOS's orange khế, 32 of 36 px, on a circle in the pill colour of
    the bar's tone."""
    opt = next(o for o in MODS["start-button"]["khe"]["options"] if o["key"] == "icon")
    c = next(c for c in opt["choices"] if c["value"] == "khe-circle")
    assert (c["light_bar"], c["dark_bar"]) == ("khe-circle-light", "khe-circle-dark")
    size = next(o for o in MODS["start-button"]["khe"]["options"] if o["key"] == "size")
    assert size["max"] >= 36
    for style in ("shelf", "islands"):
        for v, stem in (("light", "khe-circle-light"), ("dark", "khe-circle-dark")):
            sel = shelf_sel(v, style=style)
            sel["start-button"] = {**sel["start-button"], "use": "khe", "icon": "khe-circle"}
            path, spin = engine.start_logo(MODS, sel, v)
            assert (path.stem, spin) == (stem, False)
    for stem, plate in (("khe-circle-light", "#d8e3db"), ("khe-circle-dark", "#2b322d")):
        svg = (engine.HERE / "start" / f"{stem}.svg").read_text(encoding="utf-8")
        root = ET.fromstring(svg)
        assert root.get("width") == root.get("height") == "72"
        assert f'<circle cx="36" cy="36" r="36" fill="{plate}"/>' in svg
        assert 'fill="#f9a825"' in svg and 'x="4" y="4" width="64" height="64"' in svg


def test_a_changed_drawing_gets_a_new_name(build_dir):
    """Cinnamon keeps a picture it has shown by its file name, even after the file changed: the shelf kept its marks
    for "Một thanh liền" after "Ba cụm" (same for a bar's corners, its light and dark accent mark). A module's drawings go to
    a folder named after what they hold, so new drawings get a new name; the old folder goes; Xfce uses the same."""
    def assets(sel, v="light"):
        css = engine.compose(MODS, sel, v)[0]
        folder = re.search(r'url\("file://([^"]+)/h-f\.svg"\)', css)[1]
        return pathlib.Path(folder), engine.compose_xfce(MODS, sel, v)
    one, _ = assets(shelf_sel())
    two, xcss = assets(shelf_sel(style="islands"))
    assert one != two and two.is_dir() and not one.exists()
    assert one.parent == two.parent == build_dir and two.name.startswith("taskbar-blocks-")
    assert assets(shelf_sel(style="islands"))[0] == two  # the same drawings, the same name
    assert assets(shelf_sel(style="islands"), "dark")[0] != two
    # Xfce draws with the nearest style before the blocks (engine.legacy_sel): its folder, named the same way.
    bar = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    engine.compose(MODS, bar, "light")
    folder = engine.ASSETS_NOW[("taskbar", "bar")]
    xcss = engine.compose_xfce(MODS, bar, "light")
    assert f"file://{folder}/pill-accent.svg" in xcss or "pill-accent" not in xcss
    # At login Xfce writes its layer again without drawing (engine.refresh_layer): the folder drawn at apply time.
    named = engine.resolve(MODS, active_look("win-light", taskbar={"apps_labels": True})["modules"], "light")
    engine.compose(MODS, named, "light")
    drawn = engine.ASSETS_NOW[("taskbar", "bar")]
    engine.ASSETS_NOW.clear()
    assert f'url("file://{drawn}/pill-grey.svg")' in engine.compose_xfce(MODS, named, "light")
    assert drawn.is_dir() and engine.ASSETS_NOW[("taskbar", "bar")] == drawn

def test_date_lunar_clock_makes_the_calendar_copy(copies):
    """The new look's date pill (design 3, "Date pill"): Đồng hồ "Ngày và âm lịch" shows "15/12" and the lunar day,
    lighter ("7/11 âm"; mùng 1 and rằm in orange), from a patched copy of CaramOS's lunar calendar that also makes
    the applet a pill (.caramos-pill, the shelf's CSS). The month grid marks mùng 1 and rằm in orange too. A
    calendar without CaramOS's lunar block gets no copy: the stock clock shows the date."""
    apply = copies
    opt = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "format")
    c = next(c for c in opt["choices"] if c["value"] == "date")  # "Ngày", with "Ngày âm lịch" (17/12)
    assert c["label"]["vi"] == "Ngày" and c["was"] == ["date-lunar"]
    orig = {"menu": {}, "pins": [], "calendar": {"use-custom-format": False}, "gs": {}}
    for fmt, lunar in (("date-lunar", True), ("%H:%M", False)):
        sel = engine.resolve(MODS, active_look("win-light", clock={"format": fmt})["modules"], "light")
        look = engine.build_look(MODS, sel, "light", orig, None)
        assert look["clock"] == ("%d/%m" if lunar else "%H:%M") and look["cal-lunar"] is lunar
    assert apply.cal_copy(True) is False  # nothing was running from the user's folder before
    js = (apply.CAL_USER / "applet.js").read_text()
    assert "this.actor.add_style_class_name('caramos-pill');" in js
    assert "Calendar.caramosLunar(" in js and "clutter_text.set_markup(" in js and "typeof Calendar.caramosLunar" in js
    # The markup set twice: once, right after set_applet_label changed the words, the lunar date showed as dark as the
    # date and mùng 1 not orange, every minute (Cinnamon 6.6, VM 20/12); the same markup again keeps the span's look.
    assert "set_markup(markup);\n            this._applet_label.clutter_text.set_markup(markup);" in js
    # Opening the calendar redraws its month grid only when the day changed since it was drawn: the redraw holds
    # Cinnamon for about 100 ms on a 2016 laptop (measured 17/12), every time the date pill was clicked.
    assert "this._calendar.setDate(new Date(), true);" not in js
    assert "this._calendar.setDate(new Date(), this._caramosGridDay !== today);" in js
    # The first opening after the applet loaded held Cinnamon 105 to 220 ms there (measured 18/12), later ones 50 to
    # 90: the popup is mapped once while Cinnamon is idle, transparent, below the bar, and hidden again.
    warm = js[js.index("this._caramosWarm = () => {"):js.index("this._caramosWarm();")]
    assert "GLib.idle_add(GLib.PRIORITY_LOW" in warm and "this.menu.isOpen || actor.visible" in warm
    order = ["Main.uiGroup.set_child_below_sibling(actor, panel);", "this.menu.setMaxHeight();", "actor.opacity = 0;",
             "actor.show();", "actor.add_style_pseudo_class('focus');", "actor.hide();", "actor.opacity = opacity;"]
    assert [warm.index(o) for o in order] == sorted(warm.index(o) for o in order)
    assert "connect('changed', this._caramosWarm)" in warm and "connect('notify::style-class', this._caramosWarm)" in warm
    assert "GLib.source_remove(this._caramosWarmId);" in js and "object.disconnect(id)" in js
    cal = (apply.CAL_USER / "calendar.js").read_text()
    assert "#d1493f" not in cal and "' color: #e8930c;'" in cal
    assert apply.cal_copy(True) is True  # made again: the running copy changed
    assert apply.cal_copy(False) is True and not apply.CAL_USER.exists()
    assert apply.cal_copy(False) is False
    # CaramOS's own calendar orange already (caramos-ota migration 20261220120000_lunar_mark_orange, owner 20/12):
    # the copy is still made, mùng 1 and rằm orange.
    sys_cal = apply.CAL_JS.parent / "calendar.js"
    sys_cal.write_text(sys_cal.read_text().replace("' color: #d1493f;'", "' color: #e8930c;'"))
    assert apply.cal_copy(True) is False and (apply.CAL_USER / "calendar.js").exists()
    assert "' color: #e8930c;'" in (apply.CAL_USER / "calendar.js").read_text()
    apply.cal_copy(False)
    apply.CAL_JS.write_text("// no CaramOS lunar calendar\n")
    assert apply.cal_copy(True) is False and not apply.CAL_USER.exists()
def quick_method(js):
    return js[js.index("    _caramosQuick() {"):js.index("    _buildOverlay() {")]


def test_a_vertical_bar_keeps_the_clock_and_the_status_icons_inside_it(copies):
    """Owner's machine (18/12, 1920x1080): "Thanh dọc Unity" picked on the CaramOS look. The Control Center's time and
    status icons stood in a row wider than the bar, over the window beside it, and the date pill read "8/12 10/1…",
    cut at both ends. On a bar down the side every item stays inside its width: the status icons one under another,
    the clock's time over its date, the date pill's lunar day under the date."""
    apply = copies
    orig = {"menu": {}, "pins": [], "calendar": {"use-custom-format": False}, "gs": {}}

    def look(pid, taskbar, **clock):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["taskbar"] = taskbar
        modules["clock"] = {**modules.get("clock", {}), **clock}
        sel = engine.resolve(MODS, modules, "light")
        return sel, engine.build_look(MODS, sel, "light", orig, None)
    sel, unity = look("caramos", engine.quick_pick(MODS, "unity"))
    assert sel["taskbar"]["position"] == "left" and sel["clock"]["format"] == "date-lunar"
    assert unity["cc-status"] == {"vertical": True} and unity["cc-copy"] == "quick"
    assert unity["clock"] == "%d/%m" and unity["cal-lunar"] is True
    _sel, bottom = look("caramos", engine.quick_pick(MODS, "shelf"))
    assert "cc-status" not in bottom
    # A clock in one line: its time over the day and month, the time alone when it shows no date.
    for fmt, vertical in (("%H:%M", "%H:%M"), ("%a %d/%m  %H:%M", "%H:%M%n%d/%m"),
                          ("%a %e thg %m  %H:%M", "%H:%M%n%d/%m"), ("%H:%M  %d/%m/%Y", "%H:%M%n%d/%m")):
        assert look("caramos", engine.quick_pick(MODS, "unity"), format=fmt)[1]["clock"] == vertical, fmt
        assert look("caramos", engine.quick_pick(MODS, "shelf"), format=fmt)[1]["clock"] == fmt, fmt
    assert look("caramos", engine.quick_pick(MODS, "unity"), format="%H:%M", hours="12")[1]["clock"] == "%-I:%M%n%p"
    # The Control Center's copy stacks its panel icons when its bar stands up, and again when the bar moves.
    assert apply.cc_copy("quick", (), unity["cc-status"]) is True
    js = (apply.CC_USER / "applet.js").read_text()
    assert "    _caramosVertical() {" in js and "    on_orientation_changed(orientation) {" in js
    assert js.count("this._caramosVertical();") == 2
    assert "box.vertical = vertical;" in js and "this._panelBattery.vertical = vertical;" in js
    assert ".caramos-cc-vertical" in (apply.CC_USER / "stylesheet.css").read_text()
    assert apply.refresh_copies() == [] and apply.cc_status(apply.CC_USER) == {"vertical": True}
    # The date pill: the lunar day under the date on a vertical bar, without "âm".
    apply.cal_copy(True)
    js = (apply.CAL_USER / "applet.js").read_text()
    assert "this.orientation == St.Side.LEFT || this.orientation == St.Side.RIGHT" in js
    assert "${vertical ? '\\n' : '  '}" in js and "${vi && !vertical ? ' âm' : ''}" in js
    # "Hôm nay" there: the moon over short lines ("T6", "18/12", "10/11"), again when the bar moves.
    today = (LOOK / "caramos-today" / "applet.js").read_text()
    assert "    on_orientation_changed(orientation) {" in today and "this._box.vertical = this._vertical;" in today
    assert "`${short}\\n${now.getDate()}/${now.getMonth() + 1}`" in today
    # The bar's labels (the clock's two lines) centred in its width.
    css = engine.compose(MODS, sel, "light", build=False)[0]
    assert re.search(r"\.panel-left \.applet-label \{[^}]*text-align: center;", css)


def test_quick_patch_applies_to_caramos_cc(copies):
    """Quick settings of the new look (design 3): a patched copy of CaramOS's Control Center, as the macOS one. The
    status pill shows the time before its icons; the popup has the tiles first, the sliders after them and today's
    date with the lunar date at the end (lunar.js: the lunar block of CaramOS's calendar, as "Hôm nay" has it)."""
    apply = copies
    for cc, kind in (("quick", "quick"), ("tahoe", "tahoe"), ("caramos", None), ("win11", "win11")):
        sel = engine.resolve(MODS, active_look("win-light", **{"control-center": {"use": cc}})["modules"], "light")
        look = engine.build_look(MODS, sel, "light", {"menu": {}, "pins": [], "calendar": {}, "gs": {}}, None)
        assert look["cc-copy"] == kind, cc
    assert MODS["control-center"]["quick"]["accent"] == "green"
    assert apply.cc_copy("quick") is True
    js = (apply.CC_USER / "applet.js").read_text()
    assert "        this._container = container;\n        this._caramosQuick();\n" in js
    assert "_caramosTahoe" not in js and "add_style_class_name('caramos-cc-quick')" in js
    assert "this.actor.add_style_class_name('caramos-pill');" in js
    assert "new CinnamonDesktop.WallClock()" in js and "get_clock_for_format('%H:%M')" in js
    assert "const CinnamonDesktop = imports.gi.CinnamonDesktop;" in js
    assert "caramosLunarText(" in js and "require('./lunar')" in js
    assert "v1" in (apply.CC_USER / "lunar.js").read_text()
    assert apply.refresh_copies() == []  # made again as the same kind
    assert "_caramosQuick();" in (apply.CC_USER / "applet.js").read_text()
    apply.cc_copy("tahoe")
    js = (apply.CC_USER / "applet.js").read_text()
    assert "_caramosTahoe();" in js and "_caramosQuick" not in js
    assert apply.refresh_copies() == [] and "_caramosTahoe();" in (apply.CC_USER / "applet.js").read_text()
    apply.cc_copy(True)  # what an older caller passes: the macOS one
    assert "_caramosTahoe();" in (apply.CC_USER / "applet.js").read_text()
    assert apply.cc_copy(None) is True and not apply.CC_USER.exists()


def test_the_windows_look_s_control_center_is_blue_on_cinnamon(copies):
    """control-center/win11 keys its style on the blue accent's class. The Control Center gives "theo chủ đề" the colour
    word of the window theme's name, and the Windows look's (caramos-fluent-*) has none: orange, and none of the look
    (round 3, 20/12). Its copy names that theme blue; the other themes keep the Control Center's own rule."""
    apply = copies
    assert MODS["control-center"]["win11"]["accent"] == "blue"
    assert apply.cc_copy("win11") is True
    js = (apply.CC_USER / "applet.js").read_text()
    assert apply.CC_WIN11_MARK + "    if (/^caramos-fluent-/i.test(gtk)) return 'blue';\n" in js
    assert "_caramosQuick" not in js and "_caramosTahoe" not in js
    assert apply.cc_kind(apply.CC_USER) == "win11"
    assert apply.refresh_copies() == [] and apply.cc_kind(apply.CC_USER) == "win11"
    css = (LOOK / "modules/control-center/win11/style.css").read_text(encoding="utf-8")
    assert ".menu.caramos-cc-popup.caramos-cc-accent-blue" in css  # what the blue accent turns on
    assert apply.cc_copy(None) is True and not apply.CC_USER.exists()


def test_the_windows_control_center_has_cinnamon_s_shapes_on_xfce(build_dir):
    """control-center/win11 on Xfce: the flyout of style.css (round 3, 20/12: Xfce drew the program's own card, 24 px
    round with round tiles, under the Windows look). Its frame is every card's, the calendar's too; its spacing hangs
    on the header, which only the Control Center's card has, so the calendar keeps its width."""
    assert MODS["control-center"]["win11"]["gtk"] == "gtk.css"
    sel = engine.resolve(MODS, active_look("win-light")["modules"], "light")
    gtk = engine.compose(MODS, sel, "light")[1]
    cinnamon = (LOOK / "modules/control-center/win11/style.css").read_text(encoding="utf-8")

    def block(css, head):
        return css[css.index(head):].split("}", 1)[0]

    def px(text, prop):
        return int(text.split(f"{prop}: ", 1)[1].split("px", 1)[0])

    flyout = block(cinnamon, ".menu.caramos-cc-popup.caramos-cc-accent-blue,")
    tile = block(cinnamon, ".caramos-cc-popup.caramos-cc-accent-blue .caramos-cc-grid-row .caramos-cc-split-tile,")
    card = block(gtk, ".caramos-cc-card,\n.dark .caramos-cc-card {")
    assert px(card, "border-radius") == px(flyout, "border-radius") == 8
    assert "padding" not in card and "min-width" not in card and "background-clip: border-box" in card
    head = block(gtk, ".caramos-cc-card > .caramos-cc-header {")
    assert px(head, "min-width") + 2 * 10 + 2 * 12 + 2 == 382  # the program's card: 12 px padding at each side
    assert ".caramos-cc-card > .caramos-cc-header ~ * {" in gtk and ".caramos-cc-header ~ *:last-child {" in gtk
    tiles = block(gtk, ".caramos-cc-card .caramos-cc-split-tile,\n.caramos-cc-card .caramos-cc-simple-tile {")
    assert px(tiles, "border-radius") == px(tile, "border-radius") == 6
    assert px(tiles, "min-height") == px(tile, "min-height") == 46
    assert px(block(gtk, ".caramos-cc-card scale trough {"), "min-height") == px(cinnamon, "-slider-height") == 4
    assert px(block(gtk, ".caramos-cc-card scale slider {"), "min-width") == 2 * px(cinnamon, "-slider-handle-radius")
    # On: the look's accent, as on Cinnamon (the program's own blue is lighter).
    st = engine.compose(MODS, sel, "light")[0]
    on = block(gtk, ".caramos-cc-card .caramos-cc-tile-active.caramos-cc-split-tile,")
    st_on = block(st, ".caramos-cc-popup.caramos-cc-accent-blue .caramos-cc-grid-row "
                      ".caramos-cc-split-tile.caramos-cc-tile-active,")
    fill = on.split("background-color: ", 1)[1].split(";", 1)[0]
    assert fill == st_on.split("background-color: ", 1)[1].split(";", 1)[0] and not fill.startswith("@")


def test_the_control_center_tiles_a_look_leaves_out(copies):
    """"Ô trong bảng" (control-center option tiles, an option of kind "set"): the tiles switched off. Every one on, as
    in every preset, changes nothing; switched off, the Control Center's copy leaves them out (a copy also for the
    looks that had none), on top of the quick or Tahoe patch, and a refresh after an update keeps them out."""
    apply = copies
    tiles = [c["value"] for c in next(o for o in MODS["control-center"]["caramos"]["options"]
                                      if o["key"] == "tiles")["choices"]]
    # The ids and order of xfce4-caramos-plugin's Control Center (cc-tiles), the same on Cinnamon.
    assert tiles == ["wired", "wifi", "vpn", "bluetooth", "dark", "night-light", "power-mode", "accent", "dnd", "taskbar"]
    for cc in ("quick", "tahoe", "caramos", "win11"):
        opt = next(o for o in MODS["control-center"][cc]["options"] if o["key"] == "tiles")
        assert opt["type"] == "set" and opt["default"] == tiles and opt["xfce"] == "cc-tiles", cc
        assert engine.xfce_off(opt) and not engine.xfce_off(opt, {"cc-tiles"}), cc  # Xfce: with the plugin's cc-tiles

    def look(cc, **o):
        sel = engine.resolve(MODS, active_look("win-light", **{"control-center": {"use": cc, **o}})["modules"],
                             "light")
        return engine.build_look(MODS, sel, "light", {"menu": {}, "pins": [], "calendar": {}, "gs": {}}, None)
    assert "cc-tiles" not in look("caramos") and "cc-tiles" not in look("quick", tiles=tiles)
    assert look("caramos", tiles=["wifi", "bluetooth"])["cc-tiles"] == [t for t in tiles if t not in ("wifi", "bluetooth")]
    assert look("win11", tiles=[])["cc-tiles"] == tiles
    # The values: those of the choices, in their order, once each; anything else is the default.
    opt = next(o for o in MODS["control-center"]["caramos"]["options"] if o["key"] == "tiles")
    assert engine.clean(opt, ["vpn", "wifi", "vpn", "nope"], "light") == ["wifi", "vpn"]
    assert engine.clean(opt, "wifi", "light") == tiles and engine.clean(opt, None, "light") == tiles
    # No copy for every tile on; a copy that only leaves tiles out for the Control Center as it is.
    assert apply.cc_copy(None, []) is False and not apply.CC_USER.exists()
    assert apply.cc_copy(None, ["vpn", "dnd"]) is True
    js = (apply.CC_USER / "applet.js").read_text()
    assert '        this._container = container;\n        this._caramosTiles(["vpn", "dnd"]);\n' in js
    assert "    _caramosTiles(hidden) {" in js and "_caramosQuick" not in js and "_caramosTahoe" not in js
    assert apply.cc_kind(apply.CC_USER) is None and apply.cc_tiles(apply.CC_USER) == ["vpn", "dnd"]
    assert apply.refresh_copies() == [] and apply.cc_tiles(apply.CC_USER) == ["vpn", "dnd"]
    for kind in ("quick", "tahoe", "win11"):
        apply.cc_copy(kind, ["night-light"])
        js = (apply.CC_USER / "applet.js").read_text()
        assert apply.cc_kind(apply.CC_USER) == kind and apply.cc_tiles(apply.CC_USER) == ["night-light"], kind
        assert apply.refresh_copies() == [] and apply.cc_tiles(apply.CC_USER) == ["night-light"], kind
        assert apply.cc_kind(apply.CC_USER) == kind
    apply.cc_copy("quick")
    assert apply.cc_tiles(apply.CC_USER) == [] and "_caramosTiles" not in (apply.CC_USER / "applet.js").read_text()
    assert apply.cc_copy(None) is True and not apply.CC_USER.exists()
    # A tile left out stays out when the Control Center shows it again (a cable comes), and a row with no tile left
    # goes; the other tiles keep their rows (the details open under the row they know).
    method = apply.CC_TILES_METHOD
    assert "tile.actor.connect('notify::visible', a => { if (a.visible) a.hide(); });" in method
    assert "row.visible = row.get_children().some(a => a.visible);" in method
    assert "remove_child" not in method and "destroy" not in method
    for name in ("_ethernetTile", "_wifiTile", "_vpnTile", "_bluetoothTile", "_powerModeTile", "_darkModeTile",
                 "_nightLightTile", "_accentTile", "_dndTile", "_lookTile", "_taskbarTile", "_networkRow", "_connectionsRow",
                 "_displayRow", "_powerRow", "_notificationsRow"):
        assert f"this.{name}" in method, name


def test_the_set_option_row(tmp_path):
    """The option kind "set" in CaramOS Looks: a row that folds out a switch for each choice, says how many are on, and
    gives the list of those on, in the choices' order."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()
    opt = next(o for o in MODS["control-center"]["caramos"]["options"] if o["key"] == "tiles")

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page, sets = Page(), []
    page.state = {"variant": "light", "modules": {}}
    page._set = lambda slot, key, value: sets.append((slot, key, value))
    row = page._option_row("control-center", opt, ["wifi", "bluetooth"])
    assert isinstance(row, Adw.ExpanderRow) and row.get_title() == "Ô trong bảng"
    assert row.get_subtitle() == "2/10 đang bật"
    switches, todo = [], [row]
    while todo:
        w = todo.pop(0)
        if isinstance(w, Adw.SwitchRow):
            switches.append(w)
        child = w.get_first_child()
        while child is not None:
            todo.append(child)
            child = child.get_next_sibling()
    assert [s.get_title() for s in switches] == [c["label"]["vi"] for c in opt["choices"]]
    assert [s.get_active() for s in switches] == [c["value"] in ("wifi", "bluetooth") for c in opt["choices"]]
    switches[0].set_active(True)
    assert sets[-1] == ("control-center", "tiles", ["wired", "wifi", "bluetooth"])
    switches[1].set_active(False)
    assert sets[-1] == ("control-center", "tiles", ["wired", "bluetooth"]) and row.get_subtitle() == "2/10 đang bật"


def _page_of_window():
    """An object with CaramOS Looks' window methods and no window, for drawing one row (None: no GTK 4 or display)."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    # Gtk.init_check crashes the process on a computer without any display (not only fails)
    if not any(os.environ.get(v) for v in ("DISPLAY", "WAYLAND_DISPLAY", "BROADWAY_DISPLAY")) or not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page = Page()
    page.state = {"variant": "light", "modules": {}}
    page.sets = []
    page._set = lambda slot, key, value: page.sets.append((slot, key, value))
    return page


def test_an_options_description_is_its_rows_subtitle():
    """Owner (17/12), UX review: what an option does was lost, or only in a tooltip nobody finds ("Đưa chuột vào góc
    màn hình để mở nhanh"). It is the row's second line for a switch, a list, a slider and a colour; a switch with
    "off_hint" says that while off, its description while on; a line of text (no second line there) has a button that
    shows it, the clock's "%H giờ, %M phút…" among them. An option that does not apply keeps saying why (_applying)."""
    from gi.repository import Adw, Gtk
    import customize
    page = _page_of_window()
    label, about = {"vi": "Nhãn", "en": "Label"}, {"vi": "Giải thích <b> & %H", "en": "About"}
    choices = [{"value": v, "label": {"vi": v, "en": v}} for v in ("x", "y")]
    rows = {
        "switch": page._option_row("t", {"key": "a", "type": "switch", "label": label, "description": about}, True),
        "choice": page._option_row("t", {"key": "b", "type": "choice", "label": label, "description": about,
                                         "choices": choices}, "y"),
        "int": page._option_row("t", {"key": "c", "type": "int", "label": label, "description": about, "min": 0,
                                      "max": 10}, 4),
        "color": page._option_row("t", {"key": "d", "type": "color", "label": label, "description": about}, "#336699"),
    }
    for kind, row in rows.items():
        assert row.get_subtitle() == "Giải thích <b> & %H" and not row.get_use_markup(), kind  # as written
    # A switch with what to do without it: that while off, the description while on.
    hint = {"vi": "Bấm phím Super", "en": "Press Super"}
    o = {"key": "tasks", "type": "switch", "label": label, "description": about, "off_hint": hint}
    row = page._option_row("t", o, True)
    assert row.get_subtitle() == "Giải thích <b> & %H"
    row.set_active(False)
    assert row.get_subtitle() == "Bấm phím Super" and page.sets[-1] == ("t", "tasks", False)
    row.set_active(True)
    assert row.get_subtitle() == "Giải thích <b> & %H"
    assert page._option_row("t", {**o, "description": None}, True).get_subtitle() == ""
    assert page._option_row("t", {**o, "description": None}, False).get_subtitle() == "Bấm phím Super"
    # Without a description, rows are as before (tests/option-rows.json).
    assert page._option_row("t", {"key": "b", "type": "choice", "label": label, "choices": choices}, "y") \
        .get_subtitle() == ""
    # Swatches: a line under the colour's name.
    sw = page._option_row("t", {"key": "e", "type": "color", "label": label, "description": about, "default": "#ffffff",
                                "swatches": True}, "#ffffff")
    assert "Giải thích <b> & %H" in [w.get_label() for w in customize.Window._all(sw, Gtk.Label)]
    # A line of text: no tooltip on the row, a button whose popover holds the description.
    clock = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "custom")
    row = page._option_row("clock", clock, "%H:%M")
    assert row.get_tooltip_text() is None
    btn = [b for b in customize.Window._all(row, Gtk.MenuButton)]
    assert len(btn) == 1 and btn[0].get_tooltip_text() == "Giải thích"
    texts = [w.get_label() for w in customize.Window._all(btn[0].get_popover(), Gtk.Label)]
    assert clock["description"]["vi"] in texts
    no_about = page._option_row("clock", {**clock, "description": None}, "%H:%M")
    assert not customize.Window._all(no_about, Gtk.MenuButton)
    # Greyed out: why wins over the description.
    o = {"key": "corner", "type": "choice", "label": label, "description": about, "choices": choices,
         "applies": {"shape": ["round"]}}
    shape = {"key": "shape", "type": "choice", "label": {"vi": "Dáng", "en": "Shape"},
             "choices": [{"value": "round", "label": {"vi": "Tròn", "en": "Round"}}]}
    row = customize.Window._applying(page._option_row("t", o, "x"), o, [o, shape], {"shape": "flat"})
    assert not row.get_sensitive() and row.get_subtitle() == "Chỉ dùng khi chọn Dáng: Tròn"


def _window_logic(preset, modules):
    """CaramOS Looks' window methods on a look, without GTK: what changes the look, not what draws it (recorded)."""
    import customize

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page = Page()
    page.mods = MODS
    page.presets = {p.stem: engine.load_preset(p.stem) for p in sorted(engine.PRESETS.glob("*.json"))}
    page.state = {"preset": preset, "variant": "light", "modules": json.loads(json.dumps(modules)), "edited": True}
    page.calls, page.toasted = [], []
    page._changed = lambda: page.calls.append("changed")
    page._refresh_sidebar = lambda: None
    page._rerender = lambda: page.calls.append("rerender")
    page.toasts = type("Toasts", (), {"add_toast": lambda _s, t: page.toasted.append(t)})()
    return page


def test_a_part_resets_to_the_looks_own_and_back():
    """Owner (17/12), UX review: "Đặt lại phần này" at the foot of a part's page gives the part back as the look picked
    has it (the module's defaults without one), the other parts as they are; its toast's "Hoàn tác" brings back what
    was there. A page of two parts (Ngày giờ) resets both."""
    win = engine.load_preset("win-light")
    mine = json.loads(json.dumps(win["modules"]))
    mine["taskbar"] = {"use": "dock", "size": 40}
    mine["clock"] = {"use": "clock", "format": "%H:%M", "seconds": True}
    mine["today"] = {"use": "none"}
    page = _window_logic("win-light", mine)
    assert not page._is_reset(["taskbar"]) and page._reset_base()[1] == "Kiểu Windows"
    page._reset_part(["taskbar"], "Thanh tác vụ")
    assert page._sel()["taskbar"] == engine.resolve(MODS, win["modules"], "light")["taskbar"]
    assert page._sel()["clock"]["seconds"]  # the other parts stay
    assert page._is_reset(["taskbar"]) and page.state["edited"]  # the clock is still the user's
    toast = page.toasted[-1]
    assert toast.get_title() == "Đã đặt lại Thanh tác vụ" and toast.get_button_label() == "Hoàn tác"
    toast.emit("button-clicked")
    assert page.state["modules"]["taskbar"] == {"use": "dock", "size": 40} and page.state["edited"]
    page._reset_part(["clock", "today"], "Ngày giờ")
    page._reset_part(["taskbar"], "Thanh tác vụ")
    assert page._sel() == engine.resolve(MODS, win["modules"], "light") and not page.state["edited"]
    assert page.calls.count("changed") == 4
    # No look (a file of parts of its own): the part's module with its defaults.
    page = _window_logic(None, {"taskbar": {"use": "dock", "size": 40}})
    assert page._reset_base() == (None, None)
    page._reset_part(["taskbar"], "Thanh tác vụ")
    # the taskbar's module is the blocks now (an old style comes in as them): their defaults
    assert page._sel()["taskbar"] == engine.resolve(MODS, {"taskbar": {"use": "blocks"}}, "light")["taskbar"]
    # CaramOS cổ điển: its own parts, then nothing edited (it is CaramOS's own look again).
    own = engine.load_preset(engine.CLASSIC)
    mine = json.loads(json.dumps(engine.own_modules(own["modules"])))
    mine["cursor"] = {"use": next(m for m in MODS["cursor"] if m != own["modules"]["cursor"]["use"])}
    page = _window_logic(engine.CLASSIC, mine)
    page._reset_part(["cursor"], "Con trỏ chuột")
    assert page._sel() == engine.resolve(MODS, engine.own_modules(own["modules"]), "light")
    assert not page.state["edited"]
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "page.add(self._reset_group(slots, title))" in src


def test_the_applied_toast_can_undo():
    """Owner (17/12), UX review: "Đã áp dụng" came and went in a second, with nothing to press. It stays a few seconds
    with "Hoàn tác", which goes back to the look before (the engine's Hoàn tác, as the button in the sidebar's bar)."""
    page = _window_logic("win-light", engine.load_preset("win-light")["modules"])
    undone = []
    page._undo = lambda *a, **k: undone.append(a)
    page._applied_toast()
    first, gone = page.toasted[-1], []
    assert page.applied_toast is first
    page.applied_toast = types.SimpleNamespace(dismiss=lambda: gone.append(1))  # as the overlay has it
    page._applied_toast()  # a second change applied: one toast, not a queue of them
    toast = page.toasted[-1]
    assert gone == [1] and toast is not first and page.applied_toast is toast
    assert toast.get_title() == "Đã áp dụng" and toast.get_button_label() == "Hoàn tác"
    assert 3 <= toast.get_timeout() <= 6
    toast.emit("button-clicked")
    assert undone == [()]
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert src.count("self._applied_toast()") == 2 and src.count('Adw.Toast(title=tr("Đã áp dụng")') == 1


def test_light_dark_and_auto_are_in_the_windows_header():
    """Owner (17/12), UX review: Sáng, Tối and Tự động were only on Chọn nhanh. The header has them on every page: the
    same choice as there (_pick_variant), shown as the look has it after any change; Tự động greyed out with CaramOS
    cổ điển, which keeps CaramOS's own light and dark."""
    page = _page_of_window()
    page.presets = {p.stem: engine.load_preset(p.stem) for p in sorted(engine.PRESETS.glob("*.json"))}
    page.state = {"preset": "win-light", "variant": "light", "modules": {}, "edited": False, "auto": None}
    picked = []
    page._pick_variant = lambda b, v: picked.append((v, b.get_active()))
    box = page._variant_switcher()
    buttons = page.variant_buttons
    assert [buttons[v].get_label() for v in ("light", "dark", "auto")] == ["Sáng", "Tối", "Tự động"]
    page._sync_variant()
    assert [v for v, b in buttons.items() if b.get_active()] == ["light"] and picked == []
    buttons["dark"].set_active(True)
    assert picked == [("dark", True)] and not buttons["light"].get_active()
    page.state.update(variant="dark", auto={"dark": "18:00", "light": "06:00"})
    page._sync_variant()  # the look changed elsewhere (Chọn nhanh, Control Center): shown, not picked again
    assert [v for v, b in buttons.items() if b.get_active()] == ["auto"] and picked == [("dark", True)]
    page.state.update(preset=engine.CLASSIC, auto=None)
    page._sync_variant()
    assert not buttons["auto"].get_sensitive() and buttons["dark"].get_active()
    assert box.has_css_class("linked")
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "header.pack_start(self._variant_switcher())" in src
    sidebar = src[src.index("    def _refresh_sidebar(self):"):src.index("    def _summary(")]
    assert "self._sync_variant()" in sidebar


def test_the_pointer_size_is_not_hidden_under_advanced():
    """Owner (17/12), UX review: a bigger pointer is for whoever cannot see the small one (accessibility); folded under
    "Nâng cao" it was not found. Every cursor's "Cỡ con trỏ" is on the page itself."""
    for mid, m in MODS["cursor"].items():
        o = next(o for o in m["options"] if o["key"] == "size")
        assert o["label"]["vi"] == "Cỡ con trỏ" and not o.get("advanced"), mid


def test_apply_shows_only_when_a_change_waits_for_it(monkeypatch):
    """Owner (17/12), UX review: a change applies by itself (AUTO_APPLY_MS), yet "Áp dụng" stayed in the header and
    "Có thay đổi chưa áp dụng" flashed for the wait. Both show only when a change waits for the button: what has to
    be downloaded first, an apply that failed, a file opened; not while the change is about to apply by itself, nor
    while "Giữ giao diện này?" asks. The motion page no longer says "không cần bấm Áp dụng"."""
    import customize

    class Widget:
        def __init__(self):
            self.visible, self.sensitive, self.label = True, True, ""

        def set_visible(self, v):
            self.visible = v

        def set_sensitive(self, v):
            self.sensitive = v

        def set_label(self, v):
            self.label = v

        def set_enabled(self, v):
            pass
    page = _window_logic("win-light", engine.load_preset("win-light")["modules"])
    page.apply_btn, page.undo_btn, page.status, page.variant_box = Widget(), Widget(), Widget(), Widget()
    page.actions = {"open-look": Widget(), "restore-own": Widget()}
    page.dirty = page.applying = page.locked = False
    page.auto_timer = page.keep_timer = 0
    page.auto_applying = False
    page.manifest, page.online, page.notes, page.hand = None, None, [], {}
    page._needs_apply = lambda: True
    page._initial_state = lambda: {"edited": False}
    del page._changed  # the real one
    wanted = []
    monkeypatch.setattr(customize.download, "wanted", lambda *_a: list(wanted))
    monkeypatch.setattr(customize.engine, "history", lambda: [])
    try:
        page._changed()  # applies by itself in a moment: nothing to press, nothing to say
        assert page.auto_timer and not page.apply_btn.visible and page.status.label == ""
        page.auto_applying = True  # _auto_apply: applying, then the engine failed
        GLib_remove(page)
        page._sync_buttons()
        assert not page.apply_btn.visible
        page.auto_applying = False  # _finished; the change is still to apply: the button, to try again
        page._sync_buttons()
        assert page.apply_btn.visible and page.apply_btn.sensitive
        wanted.append("icons/caramos-icons")  # to download first: the button, with what it takes
        page._changed()
        assert not page.auto_timer and page.apply_btn.visible and page.status.label.startswith("Có thay đổi chưa áp dụng")
        wanted.clear()
        page.keep_timer = 1  # "Giữ giao diện này?": its bar answers, Giữ applies the change after
        page._changed()
        assert not page.auto_timer and not page.apply_btn.visible and page.status.label == ""
    finally:
        GLib_remove(page)
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "không cần bấm Áp dụng" not in src and "without\n        Áp dụng" not in src
    auto = src[src.index("    def _auto_apply(self):"):src.index("    def _needs_apply(self):")]
    assert "self.auto_applying = True" in auto
    finished = src[src.index("    def _finished(self"):src.index("    def _downloading(")]
    assert "self.auto_applying = False" in finished


def GLib_remove(page):
    """The auto-apply timer a test started, gone."""
    from gi.repository import GLib
    if page.auto_timer:
        GLib.source_remove(page.auto_timer)
        page.auto_timer = 0


def test_one_word_for_a_thing_everywhere():
    """Owner (17/12), UX review: "Icon" in the sidebar, "biểu tượng" in the options; "Tệp" for the file manager's page;
    four ways to say "as it is" ("Như trong cài đặt", "Như CaramOS", "Như kiểu này", "Như kiểu thanh"); "khóa" and
    "khoá". One word a thing (the rule in customize.py, over SLOT_INFO): "Biểu tượng", "Quản lý tệp", "khoá", "xoá";
    a value that keeps the system's settings says "Mặc định của máy" (owner 20/12: "Như trong cài đặt" was not
    understood), one that keeps the style's own "Như kiểu này"."""
    import customize
    assert customize.SLOT_INFO["icons"][0] == "Biểu tượng" and customize.SLOT_INFO["files"][0] == "Quản lý tệp"
    vi = list(json.loads((LOOK / "en.json").read_text(encoding="utf-8")))
    for f in sorted((ROOT / "look" / "modules").glob("*/*/module.json")) + sorted((ROOT / "look" / "presets").glob("*.json")):
        text = f.read_text(encoding="utf-8")
        vi += re.findall(r'"vi": "([^"]*)"', text)
        for o in json.loads(text).get("options", []):
            for c in o.get("choices", []):
                said = c["label"]["vi"]
                assert "Như trong cài đặt" not in said and "As in the" not in c["label"]["en"], (f, o["key"])
                if said.startswith("Mặc định của m") and said != "Mặc định của menu":
                    assert said == "Mặc định của máy" and c["label"]["en"] == "System default", (f, o["key"])
                if said.startswith("Như "):
                    assert said in (
                        "Như kiểu này", "Như CaramOS", "Như Windows", "Như macOS", "Như ảnh trên",
                        "Như đồng hồ trên thanh", "Như thường"), (f, o["key"], said)
    for text in vi:
        assert not re.search(r"\bicon\b", text, re.I), text
        assert not re.search(r"khóa|xóa", text, re.I), text
    for f in (ROOT / "look").glob("*.js"):
        assert not re.search(r"khóa|xóa", f.read_text(encoding="utf-8"), re.I), f.name


def test_the_sidebar_says_when_a_part_is_not_the_looks():
    """Owner (17/12), one rule for the sidebar: the part's name, " (đã chỉnh)" after it when it is not as the look has
    it, for a page of two parts (Ngày giờ) when either is not."""
    win = engine.load_preset("win-light")
    page = _window_logic("win-light", win["modules"])
    sel = page._sel()
    assert page._part_line("taskbar", sel) == "Dưới · Một thanh liền" and not page._part_line("clock", sel).endswith(" (đã chỉnh)")
    page.state["modules"]["taskbar"] = {"use": "bar", "icon": 40}
    page.state["modules"]["today"] = {"use": "none"}
    sel = page._sel()
    assert page._part_line("taskbar", sel).endswith(" (đã chỉnh)")  # owner 18/12: where it is, never a style
    assert page._part_line("clock", sel).endswith(" (đã chỉnh)")
    page.state["modules"]["taskbar"] = engine.quick_pick(MODS, "dock")
    page.state["modules"]["taskbar"] = {k: engine.by_variant(v, "light") for k, v in
                                        page.state["modules"]["taskbar"].items()}
    assert page._part_line("taskbar", page._sel()) == "Dưới (đã chỉnh)"  # the dock's fill, not the look's


def test_sliders_say_what_they_set_and_the_top_bar_has_one_kieu(monkeypatch):
    """Owner (17/12), UX review: a screen reader read a slider as a bare number; it is named by its row ("Cỡ biểu
    tượng"). The top bar's page had two headings "Kiểu" (its styles, then its option): the option is "Dáng thanh"."""
    style = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "style")
    assert style["label"] == {"vi": "Dáng thanh", "en": "Bar shape"}
    page = _page_of_window()
    from gi.repository import Gtk
    named = []
    real = Gtk.Scale.update_property
    monkeypatch.setattr(Gtk.Scale, "update_property",
                        lambda self, props, values: (named.append((props, values)), real(self, props, values))[1])
    page._option_row("taskbar", {"key": "c", "type": "int", "label": {"vi": "Cỡ biểu tượng", "en": "Icon size"},
                                 "min": 16, "max": 48}, 32)
    assert named == [([Gtk.AccessibleProperty.LABEL], ["Cỡ biểu tượng"])]


def test_an_apply_that_failed_says_so(monkeypatch):
    """An apply the engine could not do: its toast with the engine's last lines ("Xem lỗi"), and Áp dụng to try again.
    It raised NameError instead (17/12), so neither came and the window stayed "Đang áp dụng…"."""
    import customize
    page = _window_logic("win-light", engine.load_preset("win-light")["modules"])
    page.applied, page.keep_timer, page.auto_timer, page.auto_applying, page.hand = {}, 0, 0, False, {}
    page.dirty, page.applying = True, False
    page.manifest, page.online = None, None
    failed, synced = [], []
    page._failed = lambda title, err: failed.append((title, err))
    page._sync_buttons = lambda: synced.append(1)
    page._waits_for_button = lambda: True
    page.status = types.SimpleNamespace(set_label=lambda _t: None)
    page._run_engine = lambda args, data, status, done, command=None: done(1, "boom")
    monkeypatch.setattr(customize.engine, "big_change", lambda *_a: False)
    page._apply(None)
    assert failed == [("Không áp dụng được", "boom")] and synced and page.dirty


def test_quick_patch_keeps_hidden_rows_hidden(copies):
    """The quick layout only moves the Control Center's own rows: a row that hides itself (no backlight: no
    brightness; no DDC monitor) stays hidden, and the rows the inline panels open under stay the ones they know."""
    apply = copies
    apply.cc_copy("quick")
    q = quick_method((apply.CC_USER / "applet.js").read_text())
    assert ".show()" not in q and "visible = true" not in q and "destroy" not in q
    for row in ("this._audioOutputGroup", "this._audioInputGroup", "this._brightnessRow.actor", "this._ddcGroup"):
        assert row in q
    for row in ("_networkRow", "_connectionsRow", "_displayRow", "_powerRow", "_notificationsRow"):
        assert row not in q  # the tile rows stay where they are, first


def test_quick_settings_stop_8_px_from_the_edge_and_the_bar(copies):
    """Mockups 05 and 06: the CaramOS look's quick settings end 8 px before the screen's edge and 8 px above the bar.
    The Control Center's own popup (CaramOS cổ điển, the other looks) stays at the edge, on the bar."""
    apply = copies
    apply.cc_copy("quick")
    js = (apply.CC_USER / "applet.js").read_text()
    assert "const POPUP_EDGE_MARGIN = 8;\n" in js and "const POPUP_EDGE_MARGIN = 0;" not in js
    assert "Math.min(sourceY - menuHeight, y2 - menuHeight) - POPUP_EDGE_MARGIN);" in js
    apply.cc_copy("tahoe")
    assert "const POPUP_EDGE_MARGIN = 0;\n" in (apply.CC_USER / "applet.js").read_text()


def test_quick_settings_module_is_green_on_both_editions(build_dir):
    """control-center/quick: green tiles and sliders (the owner: tiles that are on stay green), round 56 px tiles; on
    Cinnamon from the patched copy (cc-copy "quick"), on Xfce from the user's gtk.css, which outranks the Control
    Center's own style."""
    import apply
    sel = engine.resolve(MODS, active_look("win-light", **{"control-center": {"use": "quick"}})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    css, gtk = engine.compose(MODS, sel, "light")
    assert ".caramos-cc-quick" in css and "#2b6a44" in css and "border-radius: 28px" in css
    assert ".caramos-cc-card scale highlight" in gtk and "#2b6a44" in gtk
    dark = engine.compose(MODS, engine.resolve(MODS, active_look(
        "win-light", **{"control-center": {"use": "quick"}})["modules"], "dark"), "dark")[1]
    assert "#327a50" in dark and "#1e2320" in dark
    assert MODS["control-center"]["quick"]["accent"] == "green"
    assert look["cc-copy"] == "quick"
def test_quick_settings_card_has_cinnamon_s_sizes_on_xfce(build_dir):
    """control-center/quick on Xfce: Cinnamon's card, tiles, rows and sliders (round 3, 20/12: the Xfce card was
    362 px wide with 48 px tiles 8 px apart and 24 px sliders; Cinnamon's, measured on the two VMs, is 434 px wide with
    56 px tiles 12 px apart and 28 px sliders). The calendar's card keeps its own size: the card rule names the quick
    settings' window."""
    sel = engine.resolve(MODS, active_look("caramos")["modules"], "light")
    gtk = engine.compose(MODS, sel, "light")[1]
    cinnamon = (LOOK / "modules/control-center/quick/style.css").read_text(encoding="utf-8")

    def block(css, head):
        return css[css.index(head):].split("}", 1)[0]

    def px(text, prop):
        return int(text.split(f"{prop}: ", 1)[1].split("px", 1)[0])

    tile = px(block(cinnamon, ".caramos-cc-popup.caramos-cc-quick .caramos-cc-grid-row .caramos-cc-split-tile,"),
              "min-height")
    assert tile == 56 and px(cinnamon, "-slider-height") == 28
    card = block(gtk, ".caramos-cc-quick .caramos-cc-card,")
    top, side, bottom, side2 = (int(v[:-2]) for v in card.split("padding: ", 1)[1].split(";", 1)[0].split())
    assert px(card, "min-width") + 2 * side + 2 == 434 and side == side2 == 22 and (top, bottom) == (28, 30)
    assert ".caramos-cc-card .caramos-cc-split-tile,\n.caramos-cc-card .caramos-cc-simple-tile {" in gtk
    tiles = block(gtk, ".caramos-cc-card .caramos-cc-split-tile,\n.caramos-cc-card .caramos-cc-simple-tile,\n"
                       ".caramos-cc-card .caramos-cc-split-main,")
    assert px(tiles, "min-height") == tile
    rows = block(gtk, ".caramos-cc-card .caramos-cc-split-tile,\n.caramos-cc-card .caramos-cc-simple-tile {")
    assert px(rows, "margin-top") + px(rows, "margin-bottom") + 8 == 12  # the card's box: 8 px between its parts
    assert px(rows, "border-radius") == tile // 2
    assert "margin-right: -1px" in block(gtk, ".caramos-cc-card .caramos-cc-split-tile:first-child,")
    assert "margin-left: -1px" in block(gtk, ".caramos-cc-card .caramos-cc-split-tile:last-child,")
    assert px(block(gtk, ".caramos-cc-card scale trough {"), "min-height") == 28
    assert px(block(gtk, ".caramos-cc-card scale highlight {"), "min-height") == 28
    assert "transparent" in block(gtk, ".caramos-cc-card scale slider {")  # no handle, as Cinnamon's
    # The icon and the arrow at Cinnamon's places, the bar as long: the row's padding goes, the bar's grows.
    assert "padding: 0;" in block(gtk, ".caramos-cc-card .caramos-cc-slider-row {")
    assert px(block(gtk, ".caramos-cc-card .caramos-cc-slider-value {"), "margin-right") == 4
    assert block(gtk, ".caramos-cc-card scale {").split("padding: ", 1)[1].split(";", 1)[0] == "0 14px 0 19px"
    assert "min-width" not in block(gtk, ".caramos-cc-card,\n.dark .caramos-cc-card {")  # the calendar's card too


def test_the_quick_sliders_end_round_at_100_percent():
    """Lead's re-check (20/12, docs/qa.md, vòng soát 3): at 100 % the quick settings' bar showed a pale square round
    its round end on Cinnamon. slider.js draws the fill square up to the end with a handle of radius 0, then paints
    the corners in the track's colour. A handle as thick as the bar (28 px), in the fill's own colour, for each of
    the Control Center's colours, inline for a colour of one's own. Xfce's fill runs as long, with round ends."""
    import apply
    sel = engine.resolve(MODS, active_look("caramos")["modules"], "light")
    css, gtk = engine.compose(MODS, sel, "light")[:2]

    def rule(text, head):
        return text.split(head, 1)[1].split("}", 1)[0]

    green = rule(css, ".caramos-cc-popup.caramos-cc-quick.caramos-cc-accent-green .caramos-cc-slider-item,")
    green = green.split("-slider-active-background-color: ", 1)[1].split(";", 1)[0]
    accents = {"orange": "#f59f22", "blue": "#3584e4", "teal": "#1a9aa0", "green": green, "purple": "#8c5dd8",
               "pink": "#d9488b", "red": "#e0353b", "graphite": "#66707c"}  # the applet's ACCENTS; green: the look's
    for key, colour in accents.items():
        knob = rule(css, f".caramos-cc-popup.caramos-cc-quick.caramos-cc-accent-{key} .caramos-cc-slider-item "
                         ".popup-slider-menu-item {")
        assert "-slider-handle-radius: 14px;" in knob and f"color: {colour};" in knob, key
    assert "-slider-handle-radius: 0;" in rule(css, ".caramos-cc-popup.caramos-cc-quick .caramos-cc-slider-item,")
    # A colour of one's own ("Màu khác…"): the applet's stylesheet ranks under the theme, so the copy sets it inline.
    walk = next(new for _old, new in apply.CC_QUICK if "_caramosPaintTiles() {" in new)
    assert "has_style_class_name('popup-slider-menu-item')" in walk
    assert "`-slider-handle-radius: 14px; color: ${color}; -slider-active-background-color: ${color};`" in walk
    # Xfce: the fill runs 28 + (width - 28) x value long, as Cinnamon's (both measured 20/12 at 0, 45 and 100 %).
    trough = rule(gtk, ".caramos-cc-card scale trough {")
    assert "padding: 0 14px;" in trough and "border-radius: 14px;" in trough
    highlight = rule(gtk, ".caramos-cc-card scale highlight {")
    assert "margin: 0 -14px;" in highlight and "border-radius: 14px;" in highlight


def test_the_launcher_lies_on_a_glass_of_the_wallpaper():
    """Owner, 20/12: the launcher's background is the wallpaper under it, blurred (as Mica), never the windows or the
    desktop's icons behind it. The glass is as big as the bubble, with its corners, and solid in the bubble's colour
    until launcher.js gives it the picture; "Độ trong suốt" is how much of the picture shows through the bubble's
    colour (0 %: solid). Square (Hyprland): square glass in Catppuccin's ground."""
    for preset, square in (("caramos", False), ("caramos-dark", False), ("hypr-light", True), ("hypr-dark", True)):
        p = engine.load_preset(preset)
        sel = engine.resolve(MODS, p["modules"], p["variant"])
        css, _ = engine.compose(MODS, sel, p["variant"], build=False)
        part = css[css.index("/* ===== start-menu: launcher ===== */"):]
        glass = re.findall(r"\.caramos-ln-glass \{([^}]*)\}", part)
        bubble = re.findall(r"\.caramos-ln \{([^}]*)\}", part)
        assert glass and bubble, preset
        radius = lambda rule: re.findall(r"border-radius: ([^;]*);", rule)[-1]  # noqa: E731
        assert radius(glass[-1]) == radius(bubble[-1]) == ("0" if square else "24px"), preset
        hexes = MODS["start-menu"]["launcher"]["vars"][p["variant"]]
        assert re.findall(r"background-color: ([^;]*);", glass[-1])[-1] == hexes["HYBG" if square else "LNBG_HEX"]
        alpha = (100 - int(sel["start-menu"].get("transparency", 0))) / 100
        colour = _rgba(re.findall(r"background-color: ([^;]*);", bubble[-1])[-1])
        assert colour[0] == _rgba(hexes["HYBG" if square else "LNBG_HEX"])[0], preset
        assert abs(colour[1] - alpha) < 0.005, preset
    assert engine.load_preset("caramos")["modules"]["start-menu"]["transparency"] == 30
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    # The pictures it looks for, with wallimg.glass's names: the copy CaramOS Looks made (blurred a little, owner 20/12
    # "Mờ vừa"), not older than the picture; else the release set's blur/<name> or <name>-blur.jpg (Launchpad's,
    # blurred 36 px), so a picture put on the desktop without the look still lies on glass.
    for want in ("style_class: 'caramos-ln-glass'", "found.push(GLib.build_filenamev([set, 'blur', "
                 "GLib.path_get_basename(path)]));", "'-blur.jpg'",
                 "GLib.compute_checksum_for_string(GLib.ChecksumType.SHA256, path, -1).slice(0, 16)",
                 "`glass-${sum}.jpg`", "modified(made) >= modified(path)",
                 "GLib.build_filenamev([GLib.get_home_dir(), '.config', 'caramos', 'look', 'build', 'wall'])",
                 "Math.max(mon.width / pic.width, mon.height / pic.height)"):
        assert want in js, want
    assert js.index("`glass-${sum}.jpg`") < js.index("found.push(GLib.build_filenamev([set, 'blur', ")
    import wallimg
    assert engine.CONF / "build" / "wall" == pathlib.Path.home() / ".config/caramos/look/build/wall"  # engine.BUILD
    assert wallimg.glass_name("/a/b.jpg") == "glass-" + hashlib.sha256(b"/a/b.jpg").hexdigest()[:16] + ".jpg"


def test_putting_the_launcher_on_makes_the_glass_of_its_wallpaper(tmp_path, build_dir):
    """engine.run makes the launcher's glass (engine.menu_glass) with the look's other files: of each picture the
    desktop may show, in BUILD/wall, under the name launcher.js and caramos-launcher look for. Only for the launcher."""
    from PIL import Image
    pic = tmp_path / "pic.png"
    Image.new("RGB", (640, 360), (40, 90, 160)).save(pic)
    p = engine.load_preset("caramos")
    sel = engine.resolve(MODS, p["modules"], p["variant"])
    import wallimg
    made = engine.menu_glass(sel, [pic, None, pic])
    assert made == [build_dir / "wall" / wallimg.glass_name(pic)] and made[0].is_file()
    with Image.open(made[0]) as im:
        assert im.size == (1280, 720)
    p = engine.load_preset("win-light")
    assert engine.menu_glass(engine.resolve(MODS, p["modules"], p["variant"]), [tmp_path / "other.png"]) == []


def test_launcher_switch_in_the_menu_copy(copies):
    """start-menu/launcher: the patched Cinnamenu copy carries launcher.js behind its own switch (caramos-launcher);
    the look turns it on, and a refresh after an update keeps it."""
    apply = copies
    assert apply.start_copy(False, False, False, True) is True
    menu = apply.CMENU_USER / "5.8"
    assert (menu / "launcher.js").read_text(encoding="utf-8") == (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert (menu / "recent.js").read_text(encoding="utf-8") == (LOOK / "recent.js").read_text(encoding="utf-8")
    js = (menu / "applet.js").read_text()
    assert "const {Launcher} = require('./launcher');" in js and "this.launcher = new Launcher(this);" in js
    assert "this.settings.caramosLauncher" in js and "launchpad" not in js.replace("Launchpad", "")
    keys = json.loads((menu / "settings-schema.json").read_text())
    assert keys[apply.LN_KEY]["type"] == "switch" and apply.LP_KEY not in keys
    (apply.CMENU_SYS / "5.8" / "applet.js").write_text((apply.CMENU_SYS / "5.8" / "applet.js").read_text() + "// v9\n")
    assert apply.refresh_copies() == []
    assert apply.LN_KEY in json.loads((menu / "settings-schema.json").read_text())
    assert "// v9" in (menu / "applet.js").read_text()
    sel = engine.resolve(MODS, active_look("win-light", **{"start-menu": {"use": "launcher"}})["modules"], "light")
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["menu"][apply.LN_KEY] is True and not look["menu"][apply.LP_KEY] and not look["menu"][apply.WS_KEY]
    # On Xfce the launcher is caramos-launcher; Whisker standing in for it shows its icons in a grid.
    import xfce
    assert "launcher" not in engine.XFCE_VIEW and xfce.LAUNCHER_VIEW == 0
    # Any other look, CaramOS cổ điển first, has the classic Cinnamenu as it was (owner, 15/12): the copy goes, the
    # system's Cinnamenu was never touched.
    system = {p: p.read_bytes() for p in sorted(apply.CMENU_SYS.rglob("*")) if p.is_file()}
    assert apply.start_copy(False, False, False, False) is True and not apply.CMENU_USER.exists()
    assert {p: p.read_bytes() for p in sorted(apply.CMENU_SYS.rglob("*")) if p.is_file()} == system
    classic = engine.resolve(MODS, engine.load_preset(engine.CLASSIC)["modules"], "light")
    assert classic["start-menu"]["use"] != "launcher"


def test_the_windows_key_is_kept_while_the_menu_loads_again(copies):
    """A press of the Windows key right after a change of look did nothing, or crashed Cinnamon: the menu's applet was
    being loaded again and had given the key up (1.7.0's test). Now the key stays taken (menukey.js) and opens the menu
    that comes, CaramOS's or the system's; an applet that does not come back leaves the key free."""
    apply = copies
    for args in ((True, False), (False, True), (False, False, True), (False, False, False, True)):
        apply.start_copy(*args)
        js = (apply.CMENU_USER / "5.8" / "applet.js").read_text()
        assert "takeKey(\n                this," in js and "        leaveKey(this);" in js, args
        assert js.count("require('./menukey')") == 1 and "addHotKey" not in js and "removeHotKey" not in js
        assert (apply.CMENU_USER / "5.8" / "menukey.js").read_bytes() == (LOOK / "menukey.js").read_bytes()
    if not shutil.which("node"):
        pytest.skip("node not installed")
    steps = """
const timers = []; let list = ['panel1:left:0:Cinnamenu@json:7'], shown = [];
const tick = ms => timers.splice(0).filter(t => t.ms !== ms || t.f()).forEach(t => timers.push(t));
const files = new Set(), bound = {}, log = [];  // as Cinnamon's: the same name again keeps the handler it had
const Main = {overview: {}, expo: {}, keybindingManager: {
    addHotKey: (n, k, f) => { if (!(n in bound)) { bound[n] = f; log.push('+' + n); } },
    removeHotKey: n => { if (n in bound) { delete bound[n]; log.push('-' + n); } }}};
global.settings = {get_strv: () => list};
global.imports = {ui: {main: Main, appletManager: {getRunningInstancesForUuid: () => shown}},
                  gi: {GLib: {PRIORITY_DEFAULT: 0, SOURCE_CONTINUE: true, SOURCE_REMOVE: false, FileTest: {EXISTS: 16},
                              build_filenamev: p => p.join('/'), get_home_dir: () => '/h', file_test: p => files.has(p),
                              timeout_add: (p, ms, f) => { timers.push({ms, f}); return 1; }}}};
const {takeKey, leaveKey} = require(process.argv[1]);
const make = (id, ours = true) => {
    const a = {instance_id: id, metadata: {uuid: 'Cinnamenu@json'}, settings: {overlayKey: 'Super_L'}, opened: 0, panel: {peekPanel() {}},
               menu: {toggle_with_options() { a.opened++; }}};
    if (ours) takeKey(a, () => a.opened++);
    shown = [a];
    return a;
};
const off = a => { leaveKey(a); shown = []; };
const KEY = 'overlay-key-7', out = {};
const a = make(7); bound[KEY](); out.plain = a.opened;
off(a); bound[KEY](); bound[KEY](); tick(100); const b = make(7); tick(100); tick(100); out.pressed = [a.opened, b.opened];
bound[KEY](); out.after = b.opened;
off(b); const c = make(7); tick(100); out.quiet = c.opened; tick(5000); out.log = [...log];  // taken once, never given up
off(c); const system = make(7, false); bound[KEY](); out.system = system.opened;
const d = make(7); off(d); bound[KEY](); for (let i = 0; i < 60; i++) tick(100); tick(5000); out.late = [KEY in bound, timers.length];
const e = make(7); list = ['panel1:left:0:Cinnamenu@json:71']; off(e); out.gone = [KEY in bound, timers.length];
// To or from the macOS look the menu is on no bar for some ten seconds (apply.first_step), "applying" says why.
const APPLYING = '/h/.config/caramos/look/applying', home = ['panel1:left:0:Cinnamenu@json:7'];
list = home; const f = make(7); log.length = 0; files.add(APPLYING); list = []; off(f); tick(5000); tick(5000);
list = home; const g = make(7); files.delete(APPLYING); tick(5000); bound[KEY](); out.moved = [g.opened, [...log], timers.length];
files.add(APPLYING); list = []; off(g); for (let i = 0; i < 20; i++) tick(5000); out.died = [KEY in bound, timers.length];  // left by a dead engine
files.delete(APPLYING); list = home;
// Two changes within five seconds: the timer of the first does not let go the key the second holds.
const h = make(7); off(h); const first = timers.splice(0); const i2 = make(7); off(i2); log.length = 0;
first.forEach(t => t.f()); out.twice = [KEY in bound, [...log]];
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "-e", steps, str(LOOK / "menukey.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"plain": 1, "pressed": [1, 1], "after": 2, "quiet": 0, "log": ["+overlay-key-7"],
                                    "system": 1, "late": [False, 0], "gone": [False, 0],
                                    "moved": [1, [], 0], "died": [False, 0], "twice": [True, []]}


def test_the_caramos_menu_has_pinned_apps_over_its_square_groups():
    """Owner, 22/12: the square groups stay, some well-known apps pinned over them, on both editions; no "Mở gần đây"
    unless picked. launcher.js and caramos-launcher (launcher-6) read the same list, and the account's own once a right
    click pinned or unpinned an app ("đôi khi nhiều người không muốn dùng")."""
    for pid in ("caramos", "caramos-dark"):
        p = engine.load_preset(pid)
        sel = engine.resolve(MODS, p["modules"], p["variant"])
        out = engine.launcher_options(sel)
        assert "groups" not in out and out["show-recent"] is False  # folders, the default
        pins = out["pins"].split(",")
        assert tuple(pins) == engine.LAUNCHER_PINS and len(pins) >= 12  # two rows of 5, with apps some computers lack
        assert all(re.fullmatch(r"[\w.-]+\.desktop(\|[\w.-]+\.desktop)*", x) for x in pins)
        assert len(out["pins"]) < 1024  # LN_SETTINGS_PATH_MAX: the plugin drops a longer list
        sel["start-menu"]["recent"] = "show"
        assert "show-recent" not in engine.launcher_options(sel)
    side = engine.resolve(MODS, {"start-menu": {"use": "launcher", "groups": "sidebar", "pinned": True}}, "light")
    assert engine.launcher_options(side)["groups"] == "sidebar" and "show-recent" not in engine.launcher_options(side)
    for other in ({}, {"pinned": True, "flat": True}):
        sel = engine.resolve(MODS, {"start-menu": {"use": "launcher", **other}}, "light")
        assert "pins" not in engine.launcher_options(sel)
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert "GLib.get_user_config_dir(), 'caramos', 'menu-pins'" in js  # not in caramos/look, which a look rewrites
    for word in ("tr('Đã ghim', 'Pinned')", "tr('Bỏ ghim', 'Unpin')", "tr('Ghim lên đầu menu', 'Pin to the top')"):
        assert word in js, word
    assert "launcher-6" in engine.XFCE_FEATURES


@pytest.mark.skipif(shutil.which("node") is None, reason="no node")
def test_the_pins_file():
    """recent.js: an app's id on each line, each once, nothing else; a pin goes to the end."""
    script = """
const {parsePins, togglePin} = require(process.argv[1]);
console.log(JSON.stringify([parsePins("a.desktop\\n\\n org.x.b.desktop \\na.desktop\\n../x\\n"), parsePins(""),
                            togglePin(["a", "b"], "a"), togglePin(["a"], "c")]));"""
    r = subprocess.run(["node", "-e", script, str(LOOK / "recent.js")], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [["a.desktop", "org.x.b.desktop"], [], ["b"], ["a", "c"]]


def test_launcher_select_border_and_font(copies):
    """Block 7 on the launcher: "Mục đang chọn" (filled, or a CaramOS green outline), "Viền bảng" (none, hairline as
    today, green) and "Phông chữ" (Nâng cao). CSS only, none of it in launcher.json; at the defaults the CSS is as
    before. Never orange: that is the khế's."""
    def css(**changes):
        sel = engine.resolve(MODS, active_look("caramos", **{"start-menu": {"use": "launcher", **changes}})["modules"],
                             "light")
        assert engine.launcher_options(sel) == {}
        return engine.compose(MODS, sel, "light")[0]
    plain = css()
    assert "@LNMARK@" not in plain and "#2b6a44" not in plain.split("start-menu: launcher")[1].split("=====")[0]
    assert css(select="fill", border="hairline", font="system") == plain
    out = css(select="outline")
    assert ".caramos-ln-tile:selected:hover,\n.caramos-look .caramos-ln-group:checked {\n  background-color: transparent;\n" \
        "  border: 1px solid #2b6a44;" in out
    assert "border: none;" in css(border="none") and ".caramos-ln { border: 1px solid #2b6a44; }" in css(border="accent")
    assert '.caramos-ln { font-family: "Noto Sans"; }' in css(font="Noto Sans")
    menu = {o["key"]: o for o in MODS["start-menu"]["launcher"]["options"]}
    assert [c["value"] for c in menu["border"]["choices"]] == ["none", "hairline", "accent"]
    assert menu["border"]["default"] == "hairline" and menu["select"]["default"] == "fill"
    # One fixed-width face, for the Hyprland look (owner 19/12)
    assert [c["value"] for c in menu["font"]["choices"] if "Mono" in c["value"]] == ["Noto Sans Mono"]
    for v in ("light", "dark"):
        assert MODS["start-menu"]["launcher"]["vars"][v]["LNMARK"] not in ("#e8772e", "#f08a3c")


def test_launcher_options(copies):
    """Block 7: the launcher's options in "Menu Start" (Kiểu bảng, Số cột, Cỡ biểu tượng, Chỗ mở, Cỡ bảng, "Mở gần đây",
    Nhóm ứng dụng, Độ trong suốt; "Bỏ nhóm" under Nâng cao) as xfce4-caramos-plugin's launcher-1 names them. Only
    those not at their default reach the look, so the launcher as it was has none and no file for launcher.js."""
    apply = copies

    def look(**changes):
        sel = engine.resolve(MODS, active_look("caramos", **{"start-menu": {"use": "launcher", **changes}})["modules"],
                             "light")
        orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
        return sel, engine.build_look(MODS, sel, "light", orig, None)
    sel, plain = look()
    assert "launcher-options" not in plain and engine.launcher_options(sel) == {}
    # Solid at 0 %: "Độ trong suốt" is how much of the blurred wallpaper under it shows (owner, 20/12).
    assert ".caramos-ln {\n  background-color: rgba(247, 249, 247, 1);" in engine.compose(MODS, sel, "light")[0]
    sel, made = look(view="list", columns=1, icon_size="none", place="center", size="large", recent=False,
                     groups="sidebar", transparency=20)
    assert made["launcher-options"] == {"view": "list", "columns": 1, "icon-size": 0, "place": "center",
                                        "size": "large", "show-recent": False, "groups": "sidebar", "opacity": 80}
    assert "background-color: rgba(247, 249, 247, 0.8);" in engine.compose(MODS, sel, "light")[0]
    assert look(icon_size="32")[1]["launcher-options"] == {"icon-size": 32}
    # A list has one column unless more are picked (default_by), and its columns always reach the look: launcher-1's
    # plugin takes 5 when none is written (launcher-3: 1 for a list, docs/xfce-plugin-spec-launcher.md).
    assert look(view="list")[0]["start-menu"]["columns"] == 1
    assert look(view="list")[1]["launcher-options"] == {"view": "list", "columns": 1}
    assert look(view="list", columns=5)[1]["launcher-options"] == {"view": "list", "columns": 5}
    assert look(view="grid")[0]["start-menu"]["columns"] == 5 and look(columns=3)[1]["launcher-options"] == {"columns": 3}
    assert look(flat=True, groups="sidebar")[1]["launcher-options"] == {"groups": "flat"}
    menu = MODS["start-menu"]["launcher"]
    assert [o["key"] for o in menu["options"] if o.get("advanced")] == ["flat", "font"]
    # "Mục đang chọn", "Viền bảng", "Phông chữ": CSS on Cinnamon; on Xfce the plugin's own properties from launcher-2
    # (its launcher.css is above the look's gtk.css).
    css_only = ("select", "border", "font")
    assert menu["options"][[o["key"] for o in menu["options"]].index("frame")]["xfce"] == "launcher-4"  # 2.20.0 (20/12)
    assert all(o["xfce"] == "launcher-1" for o in menu["options"] if o["key"] not in css_only + ("frame", "pinned"))
    assert all(o["xfce"] == "launcher-2" for o in menu["options"] if o["key"] in css_only)
    # Only the CaramOS look's launcher has them.
    assert engine.launcher_options(engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light")) == {}
    apply.launcher_options(made["launcher-options"])
    assert json.loads(apply.LN_OPTIONS.read_text())["columns"] == 1
    apply.launcher_options(None)
    assert not apply.LN_OPTIONS.exists()
    apply.launcher_options(None)  # nothing there: nothing to do
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert "'.config', 'caramos', 'look', 'launcher.json'" in js
    assert "o.columns = o.view === 'list' ? 1 : 5;" in js


def test_a_block_row_takes_no_background_and_fully_round(tmp_path):
    """The taskbar in blocks: a block's "Màu nền" may be "Không nền" (engine.NONE), its "Bo góc" "Tròn hẳn"
    (engine.PILL). CaramOS Looks shows both, a chip and a check box, and sets them; the slider stays for a number."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()
    opts = {o["key"]: o for o in MODS["taskbar"]["blocks"]["options"]}

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page, sets = Page(), []
    page.state = {"variant": "light", "modules": {}}
    page._set = lambda slot, key, value: sets.append((slot, key, value))

    def widgets(row, kind):
        out, todo = [], [row]
        while todo:
            w = todo.pop(0)
            if isinstance(w, kind):
                out.append(w)
            child = w.get_first_child()
            while child is not None:
                todo.append(child)
                child = child.get_next_sibling()
        return out
    row = page._option_row("taskbar", opts["apps_color"], "none")  # no crash on "none", its chip picked
    chips = [b for b in widgets(row, Gtk.Box) if b.has_css_class("swatch")]
    assert [b.get_tooltip_text() for b in chips][:2] == ["Không nền", "Tự động"]
    assert [b.get_tooltip_text() for b in chips if b.has_css_class("picked")] == ["Không nền"]
    flow, = widgets(row, Gtk.FlowBox)
    flow.emit("child-activated", flow.get_child_at_index(1))
    assert sets[-1] == ("taskbar", "apps_color", engine.AUTO)
    flow.emit("child-activated", flow.get_child_at_index(0))
    assert sets[-1] == ("taskbar", "apps_color", engine.NONE)
    row = page._option_row("taskbar", opts["start_color"], "auto")  # "Không nền" its default, "Tự động" beside it
    chips = [b for b in widgets(row, Gtk.Box) if b.has_css_class("swatch")]
    assert [b.get_tooltip_text() for b in chips][:2] == ["Không nền", "Tự động"]
    assert [b.get_tooltip_text() for b in chips if b.has_css_class("picked")] == ["Tự động"]
    row = page._option_row("taskbar", opts["bar_color"], "auto")  # the bar has no "Không nền"
    assert "Không nền" not in [b.get_tooltip_text() for b in widgets(row, Gtk.Box) if b.has_css_class("swatch")]
    row = page._option_row("taskbar", opts["apps_radius"], "pill")
    check, = widgets(row, Gtk.CheckButton)
    scale, = widgets(row, Gtk.Scale)
    assert check.get_active() and not scale.get_sensitive() and check.get_label() == "Tròn hẳn"
    check.set_active(False)
    assert scale.get_sensitive() and sets[-1] == ("taskbar", "apps_radius", int(scale.get_value()))
    check.set_active(True)
    assert sets[-1] == ("taskbar", "apps_radius", engine.PILL)
    row = page._option_row("taskbar", opts["apps_radius"], 12)
    check, = widgets(row, Gtk.CheckButton)
    assert not check.get_active() and widgets(row, Gtk.Scale)[0].get_value() == 12



def test_the_top_bar_islands_take_bo_goc():
    """Owner 18/12: "Dáng thanh" greyed "Bo góc" for "Hai đảo". The islands now round by it, at most half their height
    (round ends, as before, by default)."""
    def css(**o):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"].update(style="islands", **o)
        out = engine.compose(MODS, engine.resolve(MODS, modules, "light"), "light", build=False)[0]
        return out[out.index("topbar: menubar"):].split("/* =====")[0]
    assert "border-radius: 13px;" in css()
    assert "border-radius: 6px;" in css(corners=6) and "border-radius: 13px;" not in css(corners=6)


def test_the_maximised_windows_buttons_may_be_macos_dots():
    """Owner 18/12: with the title bar of maximised windows hidden, macOS showed grey x - o on its top bar while the
    windows have red, yellow and green dots. "Ba chấm màu" draws the dots; macOS's looks pick them."""
    def css(**o):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"].update(max_titleless=True, **o)
        out = engine.compose(MODS, engine.resolve(MODS, modules, "light"), "light", build=False)[0]
        return out[out.index("topbar: menubar"):].split("/* =====")[0]
    assert "#ff5f57" in css() and "#28c840" in css()  # the macOS looks' own
    assert "#ff5f57" not in css(max_buttons="icons") and "#e5484d" in css(max_buttons="icons")
    assert engine.load_preset("mac-dark")["modules"]["topbar"]["max_buttons"] == "dots"


def test_options_that_apply_only_with_some_values():
    """"applies" (module.json, gap doc 15.1 #5): an option that changes nothing with the part as it is, such as "Bo góc"
    of the top bar in "Một thanh liền", names the option and values it needs; CaramOS Looks greys it out and says so.
    Each names an option of its part and values that option has."""
    for slot, mid in all_modules():
        opts = {o["key"]: o for o in MODS[slot][mid].get("options", [])}
        for o in opts.values():
            for key, values in o.get("applies", {}).items():
                assert key in opts and key != o["key"], (mid, o["key"])
                # a switch's values are on and off (the taskbar in blocks: "Màu thanh" only for "Liền một thanh")
                have = {True, False} if opts[key]["type"] == "switch" else {c["value"] for c in opts[key]["choices"]}
                assert set(values) <= have, (mid, o["key"])
    menubar = {o["key"]: o for o in MODS["topbar"]["menubar"]["options"]}
    # owner 18/12: "Bo góc" applies with every "Dáng thanh" (the islands' corners too); only Xfce's islands keep it
    assert engine.not_applying(menubar["corners"], {"style": "islands"}) == {}
    assert menubar["corners"]["xfce_grey"]["applies"] == {"style": ["strip", "floating"]}
    assert engine.not_applying(menubar["gap"], {"style": "strip"}) == {}
    assert engine.not_applying(menubar["transparency"], {"style": "strip"}) == {}
    shelf = {o["key"]: o for o in MODS["taskbar"]["shelf"]["options"]}
    assert engine.not_applying(shelf["border_color"], {"border": "auto"}) == {"border": ["custom"]}
    assert engine.not_applying(shelf["workspaces"], {"workspaces_place": "none"})
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()
    opts = list(menubar.values())
    row = customize.Window._applying(Adw.ActionRow(title="Bo góc"), menubar["corners"], opts, {"style": "islands"})
    assert row.get_sensitive() and not row.get_subtitle()
    customize.XFCE, was = True, customize.XFCE
    try:
        row = customize.Window._applying(Adw.ActionRow(title="Bo góc"), menubar["corners"], opts, {"style": "islands"})
        assert not row.get_sensitive() and row.get_subtitle() == "Trên Xfce, hai cụm luôn bo tròn hai đầu"
    finally:
        customize.XFCE = was
    row = customize.Window._applying(Adw.ActionRow(title="Bo góc"), menubar["corners"], opts, {"style": "strip"})
    assert row.get_sensitive() and not row.get_subtitle()


def test_an_option_whose_default_follows_another():
    """"default_by" (module.json): Số cột of the CaramOS launcher is 5 for a grid, 1 for a list, until picked by hand.
    CaramOS Looks moves it with Kiểu bảng while it is at the default it had (customize._set), so a look saved with
    every value (active.json) follows too; one picked stays."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    sel = engine.resolve(MODS, {"start-menu": {"use": "launcher"}}, "light")

    class Win:
        mods = MODS
        state = {"modules": {"start-menu": dict(sel["start-menu"])}}
        _changed = lambda self: None  # noqa: E731
        _rerender = lambda self: False  # noqa: E731

        def _sel(self):
            return engine.resolve(MODS, self.state["modules"], "light")
    w = Win()
    customize.Window._set(w, "start-menu", "view", "list")
    assert w.state["modules"]["start-menu"]["columns"] == 1
    customize.Window._set(w, "start-menu", "columns", 3)
    customize.Window._set(w, "start-menu", "view", "grid")
    assert w.state["modules"]["start-menu"]["columns"] == 3
    customize.Window._set(w, "start-menu", "columns", 1)
    customize.Window._set(w, "start-menu", "view", "list")
    customize.Window._set(w, "start-menu", "view", "grid")
    assert w.state["modules"]["start-menu"]["columns"] == 5


def test_launchpad_and_windows_start_options(copies):
    """Launchpad: "Số cột", "Số hàng", "Bỏ nhóm" (Nâng cao); Start kiểu Windows 11: "Số hàng ứng dụng ghim", mục "Đề
    xuất" (6, 4, 2 tệp or none). Only those not at their default reach the look, each Start's own file for its JS
    (read at each opening), none for the menus as they were. On Xfce Launchpad's come with launchpad-1, the Windows 11
    Start's two with launcher-5 (its own menu in the plugin); the 7 it cannot do are shown greyed, as on Cinnamon."""
    apply = copies

    def look(use, **changes):
        sel = engine.resolve(MODS, active_look("win-light", **{"start-menu": {"use": use, **changes}})["modules"],
                             "light")
        orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
        return engine.build_look(MODS, sel, "light", orig, None)
    for use, key in (("launchpad", "launchpad-options"), ("win11", "winstart-options")):
        assert key not in look(use)
    assert all(o["xfce"] == "launchpad-1" for o in MODS["start-menu"]["launchpad"]["options"])
    win11 = MODS["start-menu"]["win11"]
    assert all(o.get("xfce") == ("launcher-5" if o["key"] in ("pin_rows", "recommended") else None)
               for o in win11["options"])
    assert all(o["key"] in win11["cannot"] for o in win11["options"] if "xfce" not in o)
    assert look("launchpad", columns=9, rows=4, flat=True)["launchpad-options"] == {"columns": 9, "rows": 4,
                                                                                    "groups": "flat"}
    assert look("launchpad", columns=7, rows=6)["launchpad-options"] == {"rows": 6}
    assert [o["key"] for o in MODS["start-menu"]["launchpad"]["options"] if o.get("advanced")] == ["flat"]
    assert look("win11", pin_rows=2, recommended="0")["winstart-options"] == {"pin-rows": 2, "recommended": 0}
    assert look("win11", recommended="4")["winstart-options"] == {"recommended": 4}
    made = look("win11", pin_rows=2, columns=9)  # another Start's option left behind: not this one's
    assert "launchpad-options" not in made and made["winstart-options"] == {"pin-rows": 2}
    apply.launcher_options({"rows": 6}, apply.LP_OPTIONS)
    assert json.loads(apply.LP_OPTIONS.read_text()) == {"rows": 6} and not apply.LN_OPTIONS.exists()
    apply.launcher_options(None, apply.LP_OPTIONS)
    assert not apply.LP_OPTIONS.exists()
    lp = (LOOK / "launchpad.js").read_text(encoding="utf-8")
    ws = (LOOK / "winstart.js").read_text(encoding="utf-8")
    assert "'.config', 'caramos', 'look', 'launchpad.json'" in lp and "'.config', 'caramos', 'look', 'winstart.json'" in ws
    assert "readOptions();" in lp.split("    open() {")[1][:200] and "readOptions();" in ws.split("    open() {")[1][:200]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_recently_opened_is_never_empty():
    """The owner (15/12): "Mở gần đây" is never empty. A new account sees Tệp, App Center, the web browser (the default
    for http links, Firefox without one) and Cài đặt; apps opened take the places first and the everyday apps fill
    the rest, five at most, none twice; an app that is not on the computer is left out."""
    script = """
const r = require(process.argv[1]);
const row = (used, browser, have) => r.recentRow(used, r.everyday(browser), 5, id => (have.includes(id) ? id : null))
    .join(' ');
const all = ['nemo.desktop', 'caramos-app-center.desktop', 'firefox.desktop', 'cinnamon-settings.desktop',
             'google-chrome.desktop', 'zalo.desktop', 'vlc.desktop', 'org.gnome.Calculator.desktop'];
console.log(JSON.stringify([
    row([], null, all),
    row([], 'google-chrome.desktop', all),
    row(['zalo.desktop'], null, all),
    row(['zalo.desktop', 'nemo.desktop', 'vlc.desktop'], null, all),
    row(['vlc.desktop', 'zalo.desktop', 'org.gnome.Calculator.desktop', 'google-chrome.desktop', 'nemo.desktop',
         'firefox.desktop'], null, all),
    row([], null, ['nemo.desktop', 'cinnamon-settings.desktop']),
    row([null, 'gone.desktop'], null, all),
]));
"""
    r = subprocess.run(["node", "-e", script, str(LOOK / "recent.js")], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [
        "nemo.desktop caramos-app-center.desktop firefox.desktop cinnamon-settings.desktop",
        "nemo.desktop caramos-app-center.desktop google-chrome.desktop cinnamon-settings.desktop",
        "zalo.desktop nemo.desktop caramos-app-center.desktop firefox.desktop cinnamon-settings.desktop",
        "zalo.desktop nemo.desktop vlc.desktop caramos-app-center.desktop firefox.desktop",
        "vlc.desktop zalo.desktop org.gnome.Calculator.desktop google-chrome.desktop nemo.desktop",
        "nemo.desktop cinnamon-settings.desktop",
        "nemo.desktop caramos-app-center.desktop firefox.desktop cinnamon-settings.desktop",
    ]
    ln = (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert "const {everyday, recentRow, parsePins, togglePin} = require('./recent');" in ln
    assert "Gio.AppInfo.get_default_for_uri_scheme('http')" in ln
    assert "return recentRow(used, fill, RECENT, app => (shown(app) ? app.get_id() : null));" in ln
    assert "tr('Mở gần đây', 'Recently opened')" in ln and "STARTERS" not in ln


def test_launcher_is_the_new_looks_bubble():
    """The launcher of the CaramOS look: a 624 x 656 bubble 8 px from the screen edge and the shelf, 5 columns, the
    5 most used apps first and the Lotus preedit searched."""
    # St blurs a box-shadow on the CPU at every opening: 48 px held the first frame 1.2 s without a graphics driver.
    # The shadow is a picture under the bubble instead.
    css = (ROOT / "look/modules/start-menu/launcher/style.css").read_text(encoding="utf-8")
    bubble = re.search(r"\n\.caramos-ln \{[^}]*\}", css)[0]
    assert "box-shadow" not in bubble
    assert 'border-image: url("file://@ASSETS@/shadow.svg") 96 96 96 96;' in css
    js = (ROOT / "look/launcher.js").read_text(encoding="utf-8")
    assert "style_class: 'caramos-ln-shade'" in js and "const SHADE = 56;" in js
    for v in ("light", "dark"):
        env = MODS["windows"]["chromeos"]["palette"][v]
        svg = engine.render((ROOT / "look/modules/start-menu/launcher/shadow.svg.in").read_text(encoding="utf-8"),
                            env, "shadow")
        root = ET.fromstring(svg)
        assert root.get("width") == root.get("height") == "208"
        assert f'fill-opacity="{env["MENUSHADOW"]}"' in svg
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    for want in ("const WIDTH = 624;", "const HEIGHT = 656;", "const RECENT = 5;", "const GAP = 8;",
                 "Cinnamon.AppUsage.get_default()", "'update-preedit-text'", "Main.pushModal(this._modalActor)",
                 # perfbench menu-open: 1.7 s with every tile built before the first frame; the first rows now
                 "const FIRST = 4;", "FIRST * this.cols", "GLib.PRIORITY_DEFAULT_IDLE, this._rest", "this._startRest();",
                 "FITS.get(text)"):
        assert want in js, want
    assert "GLib.timeout_add" not in js
    # perfbench menu-open, first visible change 301 ms against 49 for the classic menu (review of #96): a see-through
    # layer over the whole screen made every opening repaint all of it; the grab and the search box's focus held the
    # first frame back; every row of the kept list was laid out again. Now clicks outside are caught on the stage,
    # the grab waits for the first frame, the rows under the first ones wait for the rise.
    assert "caramos-ln-catcher" not in js and "global.stage.connect('captured-event'" in js
    assert "global.stage.connect('after-paint'" in js and "_grab()" in js
    assert "this._fold(true);" in js and "this._fold(false);" in js
    assert "this._prepId = GLib.idle_add(GLib.PRIORITY_LOW," in js  # built before the first opening
    assert "this.applet.actor.add_style_pseudo_class('checked');" in js
    shelf = (LOOK / "modules/taskbar/shelf/style.css").read_text(encoding="utf-8")
    ring = re.search(r"\.panel-@\{ position \}@ \.panelLeft \.applet-box:hover,\n\.panel-@\{ position \}@ \.panelLeft \.applet-box:checked \{[^}]*\}",
                     shelf.split("while the launcher is open")[1])[0]
    assert "box-shadow: 0 0 0 4px" in ring  # no blur
    # Two-line names kept clear of the next row's icons (review of #96): 112 px cells, the two lines close together.
    assert ": this.icon + 64);" in js and "this.list ? 24 : 48;" in js
    css = (LOOK / "modules/start-menu/launcher/style.css").read_text(encoding="utf-8")
    assert ".caramos-ln-tile-box { padding-top: 10px; spacing: 0; }" in css
    assert ".caramos-ln-tile-box StIcon { margin-bottom: 8px; }" in css
    assert "border-radius: 24px" in css
    # On the glass of the wallpaper (test_the_launcher_lies_on_a_glass_of_the_wallpaper): solid at 0 %.
    assert "background-color: @{ rgba(LNBG_HEX, (100 - transparency) / 100) }@;" in css
    assert MODS["start-menu"]["launcher"]["vars"]["light"]["LNBG_HEX"] == "#f7f9f7"
    assert MODS["start-menu"]["launcher"]["vars"]["dark"]["LNBG_HEX"] == "#1e2320"


def test_every_menu_keeps_the_classic_groups(copies):
    """Every Start menu of the looks keeps apps in the classic menu's groups (the XDG menu's folders with their own
    names and translations), CaramOS's own folder first (caramos-ota's caramos.menu), Quản trị and Cài đặt last as in
    Cinnamenu. The launcher shows them as folders under "Mở gần đây" (four icons two by two and the name), opens one
    in place with a way back (Esc goes back one level), makes a group of one app a folder too, and searches every
    app flat; Launchpad shows them as folders too; the Windows 11 Start lists "Tất cả" by group."""
    groups = (LOOK / "menugroups.js").read_text(encoding="utf-8")
    assert "const FIRST_GROUP = 'CARAMOS';" in groups and "const LAST = ['ADMINISTRATION', 'PREFERENCES'];" in groups
    assert "get_root_directory()" in groups and "dir.get_name()" in groups and "get_is_nodisplay()" in groups
    assert "rank(a) - rank(b) || a.name.localeCompare(b.name, 'vi')" in groups
    assert "module.exports = {menuGroups, FIRST_GROUP};" in groups
    for name in ("launcher.js", "launchpad.js", "winstart.js"):
        assert "const {menuGroups} = require('./menugroups');" in (LOOK / name).read_text(encoding="utf-8"), name
    ln = (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert "this.groups = menuGroups(shown);" in ln  # with the app list, before the first opening
    # Every group is a folder, one of one app too: only "Mở gần đây" holds apps at the top (owner, 15/12).
    assert "this._gridSoon(this.groups || []);" in ln and "apps.length === 1" not in ln
    # The first opening after login: the bubble is built and styled while Cinnamon is idle (review of #100: 2-2.7 s).
    assert "this._warmSoon();" in ln and "todo.splice(0, WARM_STEP).forEach(w => w.get_stage() && w.ensure_style());" in ln
    assert "app.apps ? this._folderTile(app) : this.list ? this._line(app) : this._tile(app)" in ln
    assert "this._gridSoon(group.apps);" in ln
    assert "else if (this.view === 'folder') this._home();" in ln
    assert "Math.round(20 * k)" in ln and "const k = this.icon / 48;" in ln  # 20 on the 48 px plate
    css = (LOOK / "modules/start-menu/launcher/style.css").read_text(encoding="utf-8")
    assert ".caramos-ln-folder {" in css and "width: 48px;" in css and ".caramos-ln-back" in css
    lp = (LOOK / "launchpad.js").read_text(encoding="utf-8")
    # The groups unless "Bỏ nhóm" (Nâng cao) is on.
    assert "this.root = FLAT ? this.allApps.filter(listed) : menuGroups(listed);" in lp and "apps.length === 1" not in lp
    assert "else if (this.folder) this._openFolder(null);" in lp and "this.shown = this.folder ? this.folder.apps : this.root;" in lp
    ws = (LOOK / "winstart.js").read_text(encoding="utf-8")
    assert "for (const group of menuGroups(listed))" in ws and "letterOf" not in ws
    # The patched menu copy carries the shared file next to the menus that use it.
    apply = copies
    for args in ((False, True, False, False), (False, False, True, False), (False, False, False, True)):
        apply.start_copy(*args)
        assert (apply.CMENU_USER / "5.8" / "menugroups.js").read_text(encoding="utf-8") == groups
        # and the right click on an app (test_app_menu.py) with the two that use it; the launcher has its own
        assert (apply.CMENU_USER / "5.8" / "appmenu.js").exists() is not args[3]
    apply.start_copy(True, False, False, False)
    assert not (apply.CMENU_USER / "5.8" / "menugroups.js").exists()


def test_old_records_of_caramos_own_look_are_the_classic_one():
    """active.json of an older engine says {"preset": "caramos", "restore": true}: that is CaramOS cổ điển, never the
    new CaramOS look that has the id "caramos" now."""
    old = {"schema": 1, "preset": "caramos", "restore": True, "variant": "dark", "modules": {}}
    assert engine.classic(old)["preset"] == engine.CLASSIC and engine.classic(old)["variant"] == "dark"
    assert engine.family(old) == engine.CLASSIC
    assert not engine.edited(MODS, old)
    new = {"schema": 1, "preset": "caramos", "restore": False, "variant": "light",
           "modules": engine.load_preset("caramos")["modules"]}
    assert engine.classic(new) is new and engine.family(new) == "caramos"
    assert engine.OWN["preset"] == engine.CLASSIC
    p = engine.load_preset(engine.CLASSIC)
    assert p["restore"] is True and p["name"]["vi"] == "CaramOS cổ điển" and p["modules"]["taskbar"]["use"] == "blocks"
    assert engine.legacy_sel(MODS, engine.resolve(MODS, p["modules"], "light"))["taskbar"]["use"] == "islands"
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'self.presets["caramos"]' not in src and "engine.classic(engine.without_gone_picture(" in src


def test_the_new_look_turns_dark_with_its_pair():
    """caramos (light) and caramos-dark are one look: the dark half takes caramos-dark's parts with the user's edits
    on top (here the islands apart, "Ba cụm" before the blocks), and back."""
    light = engine.load_preset("caramos")
    assert light["variant"] == "light" and engine.load_preset("caramos-dark")["variant"] == "dark"
    assert engine.preset_for("caramos", "dark") == "caramos-dark" and engine.preset_for("caramos", "light") == "caramos"
    assert engine.preset_for("win", "dark") == "win-dark" and engine.preset_for(engine.CLASSIC, "dark") is None
    look = {"preset": "caramos", "variant": "light", "modules": json.loads(json.dumps(light["modules"])),
            "pins": light["pins"]}
    look["modules"]["taskbar"]["joined"] = False
    dark = engine.with_variant(MODS, look, "dark")
    assert dark["preset"] == "caramos-dark" and dark["variant"] == "dark"
    assert dark["modules"]["taskbar"]["joined"] is False and dark["pins"] == light["pins"]
    back = engine.with_variant(MODS, dark, "light")
    assert back["preset"] == "caramos" and back["modules"]["taskbar"]["joined"] is False
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'pid = engine.preset_for(stem, self.state["variant"]) or stem' in src


def test_the_chooser_offers_the_new_and_the_classic_look():
    """The new look is the CaramOS one; its parts are the new modules, its pins the owner's list."""
    for pid, variant in (("caramos", "light"), ("caramos-dark", "dark")):
        p = engine.load_preset(pid)
        assert p["name"]["vi"].startswith("CaramOS") and not p.get("restore") and p["variant"] == variant
        m = p["modules"]
        assert (m["windows"]["use"], m["taskbar"]["use"], m["start-menu"]["use"], m["control-center"]["use"]) == \
            ("chromeos", "blocks", "launcher", "quick")
        assert engine.legacy_sel(MODS, engine.resolve(MODS, m, variant), variant)["taskbar"]["use"] == "shelf"
        assert m["start-button"] == {"use": "khe", "icon": "khe-spin", "size": 36}  # turning (owner 19/12)
        assert m["clock"]["format"] == "date" and m["today"]["use"] == "none"  # with "Ngày âm lịch": "date-lunar"
        assert engine.resolve(MODS, m, variant)["clock"]["format"] == "date-lunar"
        assert p["pins"] == ["firefox.desktop", "nemo.desktop", "onlyoffice-desktopeditors.desktop", "zalo.desktop",
                             "caramos-app-center.desktop", "cinnamon-settings.desktop"]
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    assert 'code, err = self._engine(["preset", engine.preset_for(family, half), "--partial"])' in src
    assert 'self._engine(["preset", CLASSIC])' in src


def test_the_dark_look_applied_again_keeps_indigo_night(tmp_path, monkeypatch):
    """Applying the dark CaramOS look again (Áp dụng once more, the first login's chooser, a repair) put back the
    wallpaper from before, Sage Mist: Control Center swaps in Indigo Night only when the colour scheme changes, and it
    was dark already. The look now sets CaramOS's own wallpaper of its half itself; a picture of the user's own stays
    the one from before."""
    own = tmp_path / "backgrounds" / "caramos"
    own.mkdir(parents=True)
    for name in ("default.png", "03-sage-mist-2k.jpg", "02-indigo-night-2k.jpg"):
        (own / name).write_bytes(b"x")
    monkeypatch.setattr(engine, "OWN_WALLPAPER_DIRS", (str(own),))
    sel = engine.resolve(MODS, engine.load_preset("caramos-dark")["modules"], "dark")
    day = {"gs": {"org.cinnamon.desktop.background picture-uri": f"'file://{own}/default.png'"}}
    pic = engine.wallpaper_path(sel, day, "dark")
    assert engine.own_half_uri(sel, day, pic) == (own / "02-indigo-night-2k.jpg").as_uri()
    light = engine.resolve(MODS, engine.load_preset("caramos")["modules"], "light")
    assert engine.own_half_uri(light, day, engine.wallpaper_path(light, day, "light")) is None  # as before
    mine = {"gs": {"org.cinnamon.desktop.background picture-uri": f"'file://{tmp_path}/my%20photo.jpg'"}}
    assert engine.own_half_uri(sel, mine, engine.wallpaper_path(sel, mine, "dark")) is None
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert 'own_bg = own_half_uri(shown, orig, pic) if "wallpaper" not in kept else None' in src
    text = (LOOK / "apply.py").read_text(encoding="utf-8")
    # A wallpaper changed by hand still comes first, then a look's own picture, then CaramOS's in the look's half.
    assert text.index('look.get("keep-bg")') < text.index('elif look.get("bg")') < text.index('look.get("own-bg")')


def test_desktop_labels_follow_caramos_own_wallpaper_in_the_dark(tmp_path, monkeypatch):
    """The look keeps CaramOS's own wallpaper ("caramos"); in the dark half Control Center shows Indigo Night where
    the account had Sage Mist. The labels' tone comes from that picture: white labels, not dark ones on the night."""
    own = tmp_path / "backgrounds" / "caramos"
    own.mkdir(parents=True)
    for name in ("03-sage-mist-2k.jpg", "02-indigo-night-2k.jpg"):
        (own / name).write_bytes(b"x")
    monkeypatch.setattr(engine, "OWN_WALLPAPER_DIRS", (str(own),))
    sel = engine.resolve(MODS, engine.load_preset("caramos-dark")["modules"], "dark")
    orig = {"gs": {"org.cinnamon.desktop.background picture-uri": f"'file://{own}/03-sage-mist-2k.jpg'"}}
    assert engine.wallpaper_path(sel, orig, "dark") == own / "02-indigo-night-2k.jpg"
    assert engine.wallpaper_path(sel, orig, "light") == own / "03-sage-mist-2k.jpg"
    night = {"gs": {"org.cinnamon.desktop.background picture-uri": f"'file://{own}/02-indigo-night-2k.jpg'"}}
    assert engine.wallpaper_path(sel, night, "light") == own / "03-sage-mist-2k.jpg"
    mine = {"gs": {"org.cinnamon.desktop.background picture-uri": f"'file://{tmp_path}/mine.jpg'"}}
    assert engine.wallpaper_path(sel, mine, "dark") == tmp_path / "mine.jpg"  # the user's own picture as it is
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert "pic = wallpaper_path(shown, orig, variant) if orig else None" in src


# ---------------------------------------------------------------- the bars' colours (docs/building-blocks-gap.md, 2)

def taskbar_modules(preset, variant, slot_choices):
    """A preset's parts (its half for the variant) with some options of its taskbar changed. Options of a style before
    the blocks (an old look) go on that style, the one the preset was made of (resolve() turns it into blocks)."""
    pid = engine.preset_for(preset, variant) or preset
    modules = before_glass(pid, engine.load_preset(pid)["modules"])
    blocks = {o["key"] for o in MODS["taskbar"]["blocks"]["options"]}
    if set(slot_choices) - blocks - {"use"}:
        old = engine.legacy_sel(MODS, engine.resolve(MODS, modules, variant), variant)["taskbar"]["use"]
        modules["taskbar"] = {"use": old}
    modules["taskbar"].update(slot_choices)
    return modules


def bar_css(slot_choices, variant, preset="caramos"):
    """The Cinnamon and Xfce stylesheets of a preset (its half for the variant) with some options of its taskbar
    changed."""
    sel = engine.resolve(MODS, taskbar_modules(preset, variant, slot_choices), variant)
    return engine.compose(MODS, sel, variant, build=False)[0], engine.compose_xfce(MODS, sel, variant)


def test_a_colour_option_may_be_auto():
    """"Tự động": the look picks the colour. Only an option that says so takes "auto"; others keep their default."""
    shelf = {o["key"]: o for o in MODS["taskbar"]["shelf"]["options"]}
    bar = {o["key"]: o for o in MODS["taskbar"]["bar"]["options"]}
    assert engine.clean(shelf["fg"], "auto", "light") == "auto"
    assert engine.clean(shelf["fg"], "#ABCDEF", "light") == "#ABCDEF"
    assert engine.clean(bar["color"], "auto", "light") == "#f3f3f3"
    assert engine.swatches(shelf["fg"], "dark") == {"white": "#ffffff", "black": "#1b1b1b"}
    assert engine.Expr({"fg": "auto", "TEXT": "#111111"}).eval("auto(fg, TEXT)") == "#111111"
    assert engine.Expr({"fg": "#222222", "TEXT": "#111111"}).eval("auto(fg, TEXT)") == "#222222"
    schema = json.loads((ROOT / "schema" / "look-1.json").read_text(encoding="utf-8"))
    assert "|auto)$" in json.dumps(schema)


def test_the_shelf_takes_its_colours():
    """Kệ CaramOS: see-through as the look says (18 % light, 22 % dark: as before the option), the pills' colour,
    the text colour and an outline, on Cinnamon and Xfce. The defaults draw what the shelf drew before."""
    css, xcss = bar_css({}, "light")
    assert "background-color: rgba(238, 243, 239, 0.82);" in css and "rgba(238, 243, 239, 0.82)" in xcss
    assert "background-color: rgba(216, 227, 219, 0.88);" in css  # the pills: PILL as before
    assert "inset 0 1px 0 0" not in css + xcss  # one shelf: no outline
    dark, xdark = bar_css({}, "dark")
    assert "rgba(22, 26, 23, 0.78)" in dark and "rgba(22, 26, 23, 0.78)" in xdark
    css, xcss = bar_css({"transparency": 40, "pill_color": "#123456", "fg": "#ffffff", "border": "accent"}, "light")
    assert "rgba(238, 243, 239, 0.6)" in css and "rgba(238, 243, 239, 0.6)" in xcss
    assert "rgba(18, 52, 86, 0.88)" in css and "rgba(18, 52, 86, 0.88)" in xcss
    assert "color: #ffffff;" in css and "color: #ffffff;" in xcss
    assert "border-top: 1px solid #2b6a44;" in css and "inset 0 1px 0 0 #2b6a44" in xcss  # the bar's line, blocks
    # "Tự động" pills go with the shelf's colour, not the mode: deep pills on a deep green shelf in the light look
    css, xcss = bar_css({"color": "#1f3a2b"}, "light")
    assert "rgba(43, 50, 45, 0.82)" in css and "rgba(43, 50, 45, 0.82)" in xcss
    css, xcss = bar_css({"pill_color": "#dcebe0"}, "dark")  # pale pills on the dark shelf: dark text on them
    assert "color: #1b1b1b;" in css[css.index("A pill colour of the person's own"):]
    assert "color: #1b1b1b;" in xcss[xcss.index("#clock-button label {"):]
    css, xcss = bar_css({"style": "islands", "border": "none"}, "dark")
    assert "inset 0 0 0 1px" not in css and "@define-color caramos_island_ring transparent;" in xcss
    css, xcss = bar_css({"style": "islands"}, "dark")  # 3 đảo keeps its hairline
    assert "inset 0 0 0 1px rgba(255, 255, 255, 0.08)" in css


def test_the_islands_change_only_what_was_picked():
    """Đảo CaramOS in blocks: the look draws the three islands itself, in the colours CaramOS's theme gave them (the
    islands' colour at the theme's see-through, their own line); each option picked changes only its own value. Xfce
    keeps the islands' own @define-color rules (legacy_sel)."""
    for v, colour, line in (("light", "rgba(247, 243, 233, 0.82)", "rgba(31, 79, 50, 0.14)"),
                            ("dark", "rgba(43, 34, 39, 0.86)", "rgba(255, 255, 255, 0.10)")):
        css, xcss = bar_css({}, v, "caramos-classic")
        for zone in ("Left", "Center", "Right"):
            rule = css[css.index(f".caramos-look .panel-bottom .panel{zone} {{"):].split("}")[0]
            assert f"background-color: {colour};" in rule and f"inset 0 0 0 1px {line}" in rule, (v, zone)
            assert "border-radius: 999px;" in rule
        assert "@define-color" not in xcss[xcss.index("taskbar: islands"):].replace(
            "@define-color caramos_island_hover mix(@caramos_island, @caramos_island_fg, 0.08);", ""), v
    css, xcss = bar_css({"color": "#1f3a2b"}, "dark", "caramos-classic")
    assert "background-color: rgba(31, 58, 43, 0.86);" in css and "@define-color caramos_island rgba(31, 58, 43, 0.86);" in xcss
    assert "inset 0 0 0 1px rgba(255, 255, 255, 0.08)" in css  # a colour of one's own: the plain hairline
    assert "@define-color caramos_island_fg" not in xcss
    css, xcss = bar_css({"color": "#dcebe0"}, "light", "caramos-classic")
    assert "rgba(220, 235, 224, 0.82)" in css and "rgba(220, 235, 224, 0.86)" in xcss  # each edition's own alpha
    css, xcss = bar_css({"transparency": 50, "fg": "#1b1b1b", "border": "hairline"}, "light", "caramos-classic")
    assert "rgba(247, 243, 233, 0.5)" in css and "rgba(247, 243, 233, 0.5)" in xcss
    assert "color: #1b1b1b;" in css and "@define-color caramos_island_fg #1b1b1b;" in xcss
    assert "inset 0 0 0 1px rgba(0, 0, 0, 0.08)" in css


def test_the_dock_draws_no_plate_under_the_mouse_and_centres_the_names():
    """Owner (17/12): in the macOS look's dock the icon under the mouse got a light plate, and its name sat off the
    icon. No plate now on either edition (the app in use keeps its own); the dock asks the look's extension for the
    names over the middle of their icon (-caramos-tip-gap), which wraps Cinnamon's PanelItemTooltip.show."""
    for v in VARIANTS:
        css, xcss = bar_css({}, v, f"mac-{v}")
        part = css[css.index("taskbar: blocks"):]
        hover = part[part.index(".caramos-look .panel-bottom .grouped-window-list-item-box:hover {"):].split("}")[0]
        assert "background-color: transparent;" in hover and "rgba(255, 255, 255" not in hover, v
        assert "-caramos-tip-gap: 6px;" in part, v
        sel = engine.resolve(MODS, engine.load_preset(f"mac-{v}")["modules"], v)
        env = blocks_svg_env(sel, v)
        for name in ("h", "fh", "rh"):  # the drawings under the mouse: no plate, only the mark of an open app
            svg = engine.render((ROOT / f"look/modules/taskbar/blocks/h-{name}.svg.in").read_text(encoding="utf-8"),
                                env, name)
            assert "<rect" not in svg, (v, name)
        xhover = xcss[xcss.index("#docklike-plugin button:hover {"):].split("}")[0]
        assert "background-color: transparent;" in xhover, v
    css, xcss = bar_css({"active_color": "#1c2a3c"}, "dark", "mac-dark")
    assert "#docklike-plugin button.active_group:hover {\n  background-color: rgba(28, 42, 60, 0.7);" in xcss
    ext = (LOOK / "extension/caramos-look@caramos/extension.js").read_text(encoding="utf-8")
    assert "get_length('-caramos-tip-gap')" in ext and "tipEnable();" in ext and "tipDisable();" in ext
    assert ext.index("function tipDisable()") < ext.index("function enable()")


def test_the_islands_draw_themselves_over_another_looks_theme():
    """Owner (17/12): Đảo CaramOS in the macOS look showed one bar across the screen and no island: MacTahoe's Cinnamon
    theme paints the panel and draws no island. The sheet clears the panel and draws the islands, with CaramOS's own
    colours; "Độ trong suốt" reaches 100 %: the islands' colour and line go, only the icons stay."""
    islands = {"use": "islands"}
    opts = {o["key"]: o for o in MODS["taskbar"]["islands"]["options"]}
    assert opts["transparency"]["max"] == 100
    for v, line in (("light", "rgba(31, 79, 50, 0.14)"), ("dark", "rgba(255, 255, 255, 0.10)")):
        css, _ = bar_css(islands, v, f"mac-{v}")
        part = css[css.index("taskbar: blocks"):]
        assert "#panel.panel-bottom" in part and "background-color: transparent;" in part, v
        island = part[part.index(".caramos-look .panel-bottom .panelCenter {"):].split("}")[0]
        assert "border-radius: 999px;" in island and line in island, v
    for preset in ("mac-light", "caramos-classic"):
        css, _ = bar_css({**islands, "transparency": 100}, "light", preset)
        part = css[css.index("taskbar: blocks"):]
        island = part[part.index(".caramos-look .panel-bottom .panelCenter {"):].split("}")[0]
        assert "rgba(247, 243, 233, 0)" in island and "box-shadow" not in island, preset


def test_lotus_reads_the_islands_own_colour_on_xfce():
    """The islands' panels are clear (their CSS paints them): the colour picked for them is what Lotus's V stands on, a
    white V on deep blue islands in the light look. At "Tự động" the mode decides, as before; xfce4-panel paints
    nothing and the Control Center gets no fill behind the clock either way."""
    def look(**taskbar):
        modules = json.loads(json.dumps(engine.load_preset("caramos-classic")["modules"]))
        modules["taskbar"].update(taskbar)
        sel = engine.resolve(MODS, modules, "light")
        return engine.xfce_layout(MODS, sel), engine.compose_xfce(MODS, sel, "light")
    panels, xcss = look()
    assert engine.xfce_lotus(panels, "light") == "Auto"
    panels, xcss = look(**{f"{b}_{k}": v for b in ("start", "apps", "tray")
                           for k, v in (("color", "#1c2a3c"), ("transparency", 25))})  # every island deep blue
    assert engine.xfce_lotus(panels, "light") == "Dark"
    assert all(p["background"] == [0.0, 0.0, 0.0, 0.0] for p in panels if p["slot"] == "taskbar")
    assert "Control Center: the colour of its panel" not in xcss


def test_a_pill_colour_turns_with_the_look():
    """A pill colour from the five goes to its pair in the other tone; "auto" and one from the picker stay."""
    mods = engine.load_modules()
    pill = next(o for o in mods["taskbar"]["blocks"]["options"] if o["key"] == "tray_pill_color")
    light = active_look("caramos", taskbar={"tray_pill_color": engine.swatches(pill, "light")["blue"]})
    dark = engine.with_variant(mods, light, "dark")
    assert dark["modules"]["taskbar"]["tray_pill_color"] == engine.swatches(pill, "dark")["blue"] == "#1c2a3c"
    own = engine.with_variant(mods, active_look("caramos", taskbar={"tray_pill_color": "#123456", "fg": "#ffffff"}),
                              "dark")
    assert own["modules"]["taskbar"]["tray_pill_color"] == "#123456" and own["modules"]["taskbar"]["fg"] == "#ffffff"
    auto = engine.with_variant(mods, {**light, "modules": {**light["modules"], "taskbar": {
        **light["modules"]["taskbar"], "tray_pill_color": "auto"}}}, "dark")
    assert engine.resolve(mods, auto["modules"], "dark")["taskbar"]["tray_pill_color"] == "auto"
    # A look from before the blocks: the shelf's "pill_color" is the tray's pills now.
    old = engine.resolve(mods, {"taskbar": {"use": "shelf", "pill_color": "#123456"}}, "light")
    assert old["taskbar"]["tray_pill_color"] == "#123456"


def test_text_on_a_deep_shelf_reads_on_xfce_too():
    """A deep shelf in the light look (or a pale one in the dark look): Xfce's tray, Feedback & Help and the text of
    the date and status pills turn white (or near black) as on Cinnamon. The tray draws Lotus's V in that colour
    there too. As the look has it, nothing changes."""
    _, xcss = bar_css({"color": "#1f3a2b"}, "light")
    tray = xcss[xcss.index("#launcher-6,\n#systray-3 {"):]
    assert "color: #ffffff;" in tray.split("}")[0]
    clock = xcss[xcss.index("#clock-button label {", xcss.index("#caramos-cc-indicator image,")):]
    assert "color: #ffffff;" in clock.split("}")[0]
    _, xcss = bar_css({"color": "#dcebe0"}, "dark")
    assert "color: #1b1b1b;" in xcss[xcss.index("#launcher-6,\n#systray-3 {"):].split("}")[0]
    _, xcss = bar_css({}, "light")
    assert "color: #ffffff;" not in xcss[xcss.index("#launcher-6,\n#systray-3 {"):].split("}")[0]
    _, xcss = bar_css({"style": "islands", "color": "#1f3a2b"}, "light")
    assert "@define-color caramos_island_fg #ffffff;" in xcss


def drawn(slot_choices, preset, picture, variant=None):
    """A picture of a preset's taskbar (an .svg.in) with some options changed, as compose() draws it: the blocks' own
    (h-f, island…), or the one of the style before the blocks that Xfce draws (engine.legacy_sel)."""
    p = engine.load_preset(preset)
    v = variant or p["variant"]
    sel = engine.resolve(MODS, taskbar_modules(preset, v, slot_choices), v)
    if (MODS["taskbar"]["blocks"]["dir"] / f"{picture}.svg.in").exists():
        env, folder = blocks_svg_env(sel, v), MODS["taskbar"]["blocks"]["dir"]
    else:
        old = engine.legacy_sel(MODS, sel, v)["taskbar"]
        m = MODS["taskbar"][old["use"]]
        env = {**{k: x for k, x in old.items() if k != "use"}, "VARIANT": v,
               **MODS["windows"][sel["windows"]["use"]]["palette"][v], **engine.by_variant(m.get("vars", {}), v)}
        folder = m["dir"]
    text = engine.render((folder / f"{picture}.svg.in").read_text(encoding="utf-8"), env, picture)
    ET.fromstring(text)
    return text


def test_every_taskbar_colours_the_app_in_use():
    """Step 1.2 of docs/building-blocks-gap.md: the plate behind the app in use ("Màu nền ứng dụng đang dùng") and its
    mark ("Màu dấu ứng dụng đang dùng", bright colours the same in light and dark). In blocks both are the apps'
    own, every bar has them (h-f.svg, v-f.svg); "Tự động" is the look as it was. Xfce draws the style's (legacy_sel)."""
    for mid in ("bar", "dock", "unity", "shelf", "islands"):
        opts = {o["key"]: o for o in MODS["taskbar"][mid]["options"]}
        assert opts["active_color"]["default"] == "auto" and opts["active_color"]["swatches"] is True, mid
        assert ("mark_color" in opts) is (mid != "islands"), mid
        if mid != "islands":
            assert opts["mark_color"]["advanced"] and engine.swatches(opts["mark_color"], "dark") == engine.MARK_SWATCHES
    blocks = {o["key"]: o for o in MODS["taskbar"]["blocks"]["options"]}
    assert blocks["apps_active_color"]["swatches"] is True and blocks["apps_mark_color"]["advanced"]
    assert engine.swatches(blocks["apps_mark_color"], "dark") == engine.MARK_SWATCHES
    assert list(engine.MARK_SWATCHES.values())[0] == "#f9a825"  # CaramOS's orange first
    # The Windows bar: its plate and its accent line, or its dot.
    focus = drawn({"active_color": "#dde7f3"}, "win-light", "h-f")
    assert 'fill="#dde7f3"' in focus and 'width="16" height="3" rx="1.5" fill="#005fb8"' in focus
    _, xcss = bar_css({"active_color": "#dde7f3"}, "light", "win-light")
    active = "#docklike-plugin button.active_group {\n  background-color"  # not the marks' rule (B26)
    assert "background-color: #dde7f3;" in xcss[xcss.index(active):].split("}")[0]
    assert 'fill="#3fae6a"' in drawn({"mark_color": "#3fae6a"}, "win-light", "pill-accent")  # Xfce's
    assert '<circle cx="20" cy="36.5" r="2.5" fill="#3fae6a"' in \
        drawn({"indicator": "dot", "mark_color": "#3fae6a"}, "win-light", "h-f")
    # a dot at "Tự động": the app in use's as the others' (as it was)
    assert 'r="2.5" fill="#1b1b1b"' in drawn({"indicator": "dot"}, "win-light", "h-f")
    assert 'r="2.5" fill="#1b1b1b"' in drawn({"indicator": "dot"}, "win-light", "h-r")
    # The dock: a tile and its own dot, drawn only when picked.
    focus = drawn({"active_color": "#1c2a3c", "mark_color": "#f9a825"}, "mac-dark", "h-f")
    assert 'fill="#1c2a3c"' in focus and 'fill="#f9a825"' in focus
    _, xcss = bar_css({"active_color": "#1c2a3c", "mark_color": "#f9a825"}, "dark", "mac-dark")
    assert "rgba(28, 42, 60, 0.7)" in xcss
    focus = drawn({}, "mac-dark", "h-f")
    assert "<rect" not in focus and focus.count("<circle") == 1 and focus == \
        drawn({}, "mac-dark", "h-r").replace("<svg", "<svg")  # the app in use as the others
    # Unity: its tile, the arrow at the right edge (the app in front) in the mark's colour.
    f = drawn({"active_color": "#dde7f3", "mark_color": "#f9a825"}, "unity-light", "v-f")
    assert 'Z" fill="#f9a825"' in f and 'Z" fill="#ffffff"' in f
    assert 'fill="#dde7f3" fill-opacity="0.5"' in drawn({"active_color": "#dde7f3"}, "unity-light", "f")  # Xfce's
    assert 'fill="#f9a825"' not in drawn({"mark_color": "#f9a825"}, "unity-light", "v-r")  # the running arrow stays
    # The shelf: the plate, the orange line or a dot, or no mark.
    focus = drawn({"active_color": "#f5e4cf", "mark_color": "#3d8fe0"}, "caramos", "h-f")
    assert 'fill="#f5e4cf"' in focus and 'width="16" height="3" rx="1.5" fill="#3d8fe0"' in focus
    focus = drawn({"indicator": "dot"}, "caramos", "h-f")
    assert 'r="2.5" fill="#f9a825"' in focus and 'width="16"' not in focus
    assert "<rect" not in drawn({"indicator": "none"}, "caramos", "h-r")
    assert drawn({"indicator": "none"}, "caramos", "h-f").count("<rect") == 1  # the plate only
    # The islands (CaramOS classic): the plate only when picked.
    assert 'fill="#dcebe0"' in drawn({"active_color": "#dcebe0"}, "caramos-classic", "h-f")
    _, xcss = bar_css({"active_color": "#dcebe0"}, "light", "caramos-classic")
    assert "#docklike-plugin button.active_group {\n  background-color: #dcebe0;" in xcss
    # at "Tự động" the look's own soft plate, where CaramOS's theme drew its own before the blocks
    palette = MODS["windows"][engine.load_preset("caramos-classic")["modules"]["windows"]["use"]]["palette"]["light"]
    assert f'fill="{palette["FOCUS"]}"' in drawn({}, "caramos-classic", "h-f")
    _, xcss = bar_css({}, "light", "caramos-classic")
    assert "active_group" not in xcss[xcss.index("taskbar: islands"):]


def test_docklike_marks_follow_the_shelf_and_the_mark_colour():
    """Xfce's docklike draws the marks: the shelf's line, dot or none ("Dấu ứng dụng đang mở"), its orange or the
    colour picked for the app in use."""
    shelf = MODS["taskbar"]["shelf"]
    assert engine.xfce_marks(shelf, {"indicator": "pill", "mark_color": "auto"}) == {
        "indicator": "pill", "inactive_indicator": "dot", "color": "#f9a825"}
    assert engine.xfce_marks(shelf, {"indicator": "dot", "mark_color": "#3d8fe0"}) == {
        "indicator": "dot", "inactive_indicator": "dot", "color": "#3d8fe0"}
    assert engine.xfce_marks(shelf, {"indicator": "none", "mark_color": "auto"})["inactive_indicator"] == "none"
    assert engine.xfce_marks(MODS["taskbar"]["bar"], {"mark_color": "#3fae6a"}) == {"color": "#3fae6a"}
    assert engine.xfce_marks(MODS["taskbar"]["dock"], {"mark_color": "auto"}) == {}
    import xfce
    rc = xfce.docklike_values({"icon": 32, "indicator": "none", "inactive_indicator": "none", "color": "#3d8fe0"})
    assert (rc["indicatorStyle"], rc["inactiveIndicatorStyle"], rc["indicatorColor"]) == ("5", "5", "rgb(61,143,224)")


def bar_height(slot_choices, preset):
    """The taskbar panel's height of a preset with some taskbar options changed (Cinnamon's panels-height)."""
    v = engine.load_preset(preset)["variant"]
    layout = engine.layout(MODS, engine.resolve(MODS, taskbar_modules(preset, v, slot_choices), v))
    return int(layout["panels-height"][0].split(":")[1])


def test_every_bar_takes_its_shape():
    """Step 1.3 of docs/building-blocks-gap.md: the shelf's strip rounds its corners and floats off the screen edges
    as the Windows bar does, the dock's gap from the bottom edge is a choice, the islands' space between icons too.
    At the defaults every look is as it was."""
    assert bar_height({}, "caramos") == 48 and bar_height({"float": 8}, "caramos") == 64
    assert bar_height({"style": "islands", "float": 8}, "caramos") == 48  # the islands float as they are
    def panel(css):  # the joined bar's own rule (style.css of the blocks), after the one that clears the theme's
        part = css[css.index("taskbar: blocks"):]
        part = part[part.index("Liền một thanh"):]
        return part[part.index("#panel.panel-bottom {"):].split("}")[0]
    css, xcss = bar_css({}, "light")
    assert "border-radius: 0px;" in panel(css) and "strip.svg" not in css and "strip.svg" not in xcss
    css, xcss = bar_css({"radius": 12}, "light")
    assert "border-radius: 12px;" in panel(css)  # all four corners (owner 18/12)
    css, xcss = bar_css({"radius": 12, "float": 8, "border": "accent"}, "light")
    assert "border: 8px solid transparent;" in panel(css) and "strip.svg\") 20 20 20 20;" in panel(css)
    assert "background-color: transparent;" in css[css.index(".caramos-look #panel.panel-bottom,"):].split("}")[0]
    # Xfce: xfce4-panel paints strip.svg stretched under the panel (engine.xfce_strips), no border; the plugins in a
    # window of their own paint it under them; the Start button and the last one sit inside it.
    assert "8px solid transparent" not in xcss and "12px 12px 0 0" not in xcss
    if draws_svg():  # the strip is a picture drawn from strip.svg
        # the apps in the middle are in a see-through panel of their own over the strip: nothing painted under them
        # owner 19/12: nor under the tray, in the panel's own window (X-XFCE-Internal=true): twice the strip, a dark box
        assert "#docklike-2 > * {" not in xcss and "#systray-3 > * {" not in xcss
        assert "#caramos-launcher-1 button {\n  margin-left: 12px;" in xcss
    for picture in ("strip", "strip.svg"):  # the blocks' (Cinnamon) and the shelf's (Xfce)
        name = "strip" if picture == "strip.svg" else picture
        strip = drawn({"radius": 12, "float": 8, "border": "accent"}, "caramos", name)
        assert 'height="64"' in strip and 'rx="12"' in strip and 'stroke="#2b6a44"' in strip  # the shelf's accent green
        assert 'stroke="none"' in drawn({"float": 8}, "caramos", name)
    css, _ = bar_css({"style": "islands", "radius": 12, "float": 8}, "light")
    assert "strip.svg" not in css and "12px 12px 0 0" not in css  # "Một thanh liền" only
    assert not any("xfce" in o for o in MODS["taskbar"]["shelf"]["options"] if o["key"] in ("radius", "float"))
    _, xcss = bar_css({"radius": 12}, "light")  # no strip without float
    assert "#docklike-2 > *" not in xcss
    # The dock: 6 px from the bottom edge as before, or what the person picks; the panel grows with it.
    assert bar_height({}, "mac-light") == bar_height({"float": 6}, "mac-light") == 84
    assert bar_height({"float": 16}, "mac-light") == 94
    css, xcss = bar_css({"float": 16}, "light", "mac-light")
    assert "margin-bottom: 16px;" in css and "margin: 4px 0 16px;" in xcss
    # The islands: 16 px between icons as the theme has them; another space only when picked.
    css, xcss = bar_css({}, "light", "caramos-classic")
    assert "-caramos-gap: 16px;" in css and "#docklike-plugin button {\n  padding" not in xcss
    css, xcss = bar_css({"gap": 24}, "light", "caramos-classic")
    assert "-caramos-gap: 24px;" in css and "#docklike-plugin button {\n  padding: 0 10px;" in xcss


def test_a_clock_format_glib_cannot_read_is_refused():
    """engine.STRFTIME takes only what GLib.DateTime.format (Cinnamon's clock, xfce4-caramos-plugin's) reads: every
    format it takes gives a text there, and one it refuses gives none."""
    gi = pytest.importorskip("gi")
    from gi.repository import GLib
    now = GLib.DateTime.new_now_local()
    taken = ["%" + c for c in "aAbBcCdeFgGhHIjklmMnpPrRsStTuVwxXyYzZ%"] + ["%-d/%-m", "%_H", "%OH", "%:z", "%::z",
                                                                              "giờ %H, %A"]
    for f in taken:
        assert engine.strftime_ok(f) and now.format(f) is not None, f
    for f in ("%Q", "%", "%H:%", "%-", "a\nb"):
        assert not engine.strftime_ok(f), f
    assert now.format("%Q") is None


def test_the_clock_has_12_hours_and_seconds(tmp_path, monkeypatch):
    """Khối 5 of docs/building-blocks-gap.md: "Kiểu giờ" (24 or 12) and "Hiện giây". A look's own clock format takes
    them in its time; "Như CaramOS" is Cinnamon's own clock, which reads the desktop's settings, so the look writes
    those, and gives back the account's own once a look no longer changes them. Untouched, nothing changes."""
    import apply
    assert engine.clock_time("%a %e thg %m  %H:%M", "24", False) == "%a %e thg %m  %H:%M"
    assert engine.clock_time("%H:%M", "12", False) == "%-I:%M %p"
    assert engine.clock_time("%H:%M", "24", True) == "%H:%M:%S"
    assert engine.clock_time("%a %e thg %m  %H:%M", "12", True) == "%a %e thg %m  %-I:%M:%S %p"
    assert engine.clock_time("%d/%m", "12", True) == "%d/%m"  # the date pill has no time
    orig = {"menu": {}, "pins": [], "calendar": {"use-custom-format": False}, "shadows": {},
            "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}

    def look(pid, **clock):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules.setdefault("clock", {}).update(clock)
        return engine.build_look(MODS, engine.resolve(MODS, modules, "light"), "light", orig, None)
    assert look("mac-light", hours="12")["clock"] == "%a %e thg %m  %-I:%M %p"
    assert look("mac-light", seconds=True)["clock"] == "%a %e thg %m  %H:%M:%S"
    # Round 3 (gap doc 15.2): the date in figures, after the weekday or after the time (as Windows 11).
    assert look("mac-light", format="%a %d/%m  %H:%M")["clock"] == "%a %d/%m  %H:%M"
    assert look("mac-light", format="%H:%M  %d/%m/%Y", hours="12")["clock"] == "%-I:%M %p  %d/%m/%Y"
    # "Tự đặt" (gap doc 15.2 #8): "Cách hiện tự đặt" as it is, with "Kiểu giờ"; one GLib cannot read is the default,
    # never a blank clock.
    assert look("mac-light", format="custom", custom="%A %H:%M")["clock"] == "%A %H:%M"
    assert look("mac-light", format="custom", custom="%H:%M %d.%m", hours="12")["clock"] == "%-I:%M %p %d.%m"
    opt = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "custom")
    for bad in ("%Q", "%H:%", "", "  ", "a\tb", "%H" * 21):
        assert look("mac-light", format="custom", custom=bad)["clock"] == opt["default"], bad
    assert look("mac-light", custom="%A")["clock"] == "%a %e thg %m  %H:%M"  # only with "Tự đặt"
    plain = look("caramos-classic")
    assert not any(k in plain for k in apply.CLOCK_GS)
    own = look("caramos-classic", hours="12", seconds=True)
    assert own["clock-use-24h"] == "false" and own["clock-show-seconds"] == "true" and "clock" not in own
    # Writing them: only while a look changes them; then the account's own once.
    monkeypatch.setattr(apply, "CLOCK_SET", tmp_path / "clock-set")
    monkeypatch.setattr(apply, "save_orig", lambda: {"gs": {
        "org.cinnamon.desktop.interface clock-use-24h": "true",
        "org.cinnamon.desktop.interface clock-show-seconds": "false"}})
    wrote = []
    monkeypatch.setattr(apply, "gset", lambda s, k, v: wrote.append((k, v)))
    apply.set_clock_gs(plain)
    assert wrote == []
    apply.set_clock_gs(own)
    assert wrote == [("clock-use-24h", "false"), ("clock-show-seconds", "true")] and apply.CLOCK_SET.exists()
    wrote.clear()
    apply.set_clock_gs(plain)
    assert wrote == [("clock-use-24h", "true"), ("clock-show-seconds", "false")] and not apply.CLOCK_SET.exists()
    wrote.clear()
    apply.set_clock_gs(plain)
    assert wrote == []  # what the person sets in Cinnamon's settings afterwards stays


def test_the_date_pill_stays_round_while_its_popup_is_open_on_xfce():
    """Xfce's Kệ liền: the date and status buttons draw nothing of their own, also while their popup is open (the
    theme's button:checked painted a rectangle round the date pill then); only the pill inside lights up."""
    _, xcss = bar_css({}, "light")
    flat = xcss[xcss.index("#caramos-cc-indicator:hover,\n#caramos-cc-indicator:active,"):].split("}")[0]
    assert "#clock-button:checked" in flat and "background-color: transparent;" in flat
    lit = xcss[xcss.index("#caramos-cc-indicator:hover > box,"):].split("{")[0]
    assert "#caramos-cc-indicator:checked > box" in lit and "#clock-button:checked label" in lit


def test_every_horizontal_taskbar_goes_on_top():
    """Step 1.4 of docs/building-blocks-gap.md: "Vị trí" for the shelf, the islands and the dock, as the Windows bar has
    it. On top a taskbar takes the top bar's place (engine.resolve), its marks go to the screen's side, its line and
    corners to the other one; on Xfce the panels sit along the top edge."""
    for mid in ("shelf", "islands", "dock"):
        opt = next(o for o in MODS["taskbar"][mid]["options"] if o["key"] == "position")
        assert opt["default"] == "bottom" and [c["value"] for c in opt["choices"]] == ["bottom", "top"]
    css, xcss = bar_css({"position": "top", "radius": 12, "border": "accent"}, "light")
    shelf = css[css.index("taskbar: blocks"):].split("/* =====")[0]
    assert ".panel-bottom" not in shelf and "#panel.panel-top {" in shelf
    panel = shelf[shelf.index("Liền một thanh"):]
    panel = panel[panel.index("#panel.panel-top {"):].split("}")[0]
    assert "border-radius: 12px;" in panel and "border-bottom: 1px solid #2b6a44;" in panel
    assert "inset 0 -1px 0 0" in xcss
    mark = drawn({"position": "top"}, "caramos", "h-f")
    assert 'y="3"' in mark and 'y="0" width="16"' in mark  # the plate under the line, the line at the screen's edge
    assert 'y="0" width="6"' in drawn({"position": "top"}, "caramos", "h-r")
    mark = drawn({"position": "top"}, "caramos", "focus")  # Xfce's
    assert 'y="5"' in mark and 'y="0" width="14"' in mark
    css, xcss = bar_css({"position": "top", "float": 12}, "light", "mac-light")
    assert "margin-top: 12px;" in css and "margin-bottom: 4px;" in css
    assert 'cy="2.5"' in drawn({"position": "top"}, "mac-light", "h-r")  # the dock's dots at the top
    assert "margin: 12px 0 4px;" in xcss
    css, _ = bar_css({"position": "top"}, "light", "caramos-classic")
    rest = re.sub(r"/\* ===== today: today ===== \*/.*?(?=/\* =====|$)", "", css[css.index("taskbar: blocks"):], flags=re.S)
    assert ".panel-top" in rest and ".panel-bottom" not in rest  # Hôm nay's lines stay, for either edge (CSS_WHEN_OFF)

    def xpanels(pid, **taskbar):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["taskbar"].update(taskbar)
        return engine.xfce_layout(MODS, engine.resolve(MODS, modules, engine.load_preset(pid)["variant"]))
    assert [p["position"] for p in xpanels("caramos-classic")] == [8, 10, 4]
    assert [p["position"] for p in xpanels("caramos-classic", position="top")] == [6, 9, 2]
    assert [p["position"] for p in xpanels("caramos", position="top")] == [11, 9]  # the bar, its middle over it
    assert [p["position"] for p in xpanels("mac-light", position="top")] == [6, 9, 2]  # the dock and its corners
    sel = engine.resolve(MODS, {**engine.load_preset("mac-light")["modules"],
                                "taskbar": {**engine.load_preset("mac-light")["modules"]["taskbar"], "position": "top"}},
                         "light")
    assert sel["topbar"]["use"] == "none" and sel["topbar"]["under"]["use"] == "menubar"


def test_the_top_bar_icons_take_their_size():
    """Owner (18/12, real machine, macOS light): "icon thì lại quá nhỏ không chỉnh to ra tý được". "Cỡ biểu tượng" of
    the top bar: the tray, the status icons, the Control Center's and the Start button, on Cinnamon and Xfce; the bar
    grows when the icons need it. 16 px, as before, by default."""
    opts = {o["key"]: o for o in MODS["topbar"]["menubar"]["options"]}
    icon = opts["icon"]
    assert (icon["type"], icon["default"], icon["min"], icon["max"], icon["unit"]) == ("int", 16, 14, 24, "px")
    assert icon["label"] == {"vi": "Cỡ biểu tượng", "en": "Icon size"}
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in __import__("apply").GS}}

    def top(name="mac-light", **changes):
        p = engine.load_preset(name)
        modules = json.loads(json.dumps(p["modules"]))
        modules["topbar"].update(changes)
        sel = engine.resolve(MODS, modules, p["variant"])
        css = engine.compose(MODS, sel, p["variant"], build=False)[0]
        bar = [b for b in engine.bars(MODS, sel) if b[1]["slot"] == "topbar"][0]
        xf = [x for x in engine.xfce_layout(MODS, sel) if x["slot"] == "topbar"]
        return (sel, css, engine.panel_size(bar[1], bar[2], bar[3]), xf, engine.compose_xfce(MODS, sel, p["variant"]),
                engine.build_look(MODS, sel, p["variant"], orig, None))
    for name in ("mac-light", "mac-dark", "unity-light", "unity-dark"):  # as before
        sel, css, size, xf, xcss, look = top(name)
        assert size == (26, [18, 16, 16, 16, 16, 16]) and xf[0]["size"] == 26, name
        assert xf[0]["icon"] == 16 and xf[0]["tray"] == 16 and "#caramos-cc-indicator image {" not in xcss, name
        assert ".panel-top .caramos-cc-panel-icon" not in css and "-caramos-tray-icon" not in css, name
        assert "margin: 2px 1px;" in css[css.index("topbar: menubar"):], name  # 2 px between two patches
    sel, css, size, xf, xcss, look = top()
    assert look["menu"]["menu-icon-size"] == 18 and "scale(1.125)" in xcss
    sel, css, size, xf, xcss, look = top(icon=22)
    assert size == (32, [24, 22, 22, 22, 22, 22])  # 26 px holds 16 px icons: 32 px holds 22 px ones
    assert ".panel-top .caramos-cc-panel-icon {\n  icon-size: 22px;" in css
    bar = css[css.index("topbar: menubar"):].split("/* =====")[0]
    assert "margin: 2px 1px;" in bar  # the hover patch as far from the bar's edges as before
    # Cinnamon's tray (systray@cinnamon.org) keeps its icons at 16 px whatever the panel's: the look's extension lifts
    # that to the size the stylesheet names on it.
    assert ".panel-top .systray {\n  -caramos-tray-icon: 22px;" in bar
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "lookup_length('-caramos-tray-icon'" in js and "'systray@cinnamon.org'" in js
    assert look["menu"]["menu-icon-size"] == 24  # the Start button's "Cỡ" (18) grows with them
    assert [(x["size"], x["icon"], x["tray"]) for x in xf] == [(32, 22, 22)]
    assert "scale(1.09091)" in xcss  # Xfce's Start: 24 px on a panel of 22 px icons
    assert "#caramos-cc-indicator image {\n  -gtk-icon-transform: scale(1.375);\n  margin: 0 3px;" in xcss
    sel, css, size, xf, xcss, look = top(icon=22, height=36)
    assert size[0] == 36  # a bar already high enough keeps its height
    assert "margin: 4px 1px;" in css[css.index("topbar: menubar"):].split("/* =====")[0]
    sel, css, size, xf, xcss, look = top(icon=20, style="islands")
    assert {x["icon"] for x in xf} == {20}  # both islands, the tray's too
    sel, css, size, xf, xcss, look = top(icon=22, start_here=False)
    assert look["menu"]["menu-icon-size"] == 18  # Start on the taskbar: its own "Cỡ"


def test_the_top_bar_strip_floats_and_rounds():
    """Owner (18/12, real machine): "cách mép màn hình và bo góc đang bị ẩn đi" with "Một thanh liền". They work with it
    now: "Cách mép màn hình" above 0 floats the strip off the screen's edges, as "Một thanh nổi"; "Bo góc" rounds its
    ends. 0 and 0, the strip's defaults, keep it as it was, across the top. The islands and the floating strip keep
    their own (4 px, 10 px)."""
    opts = {o["key"]: o for o in MODS["topbar"]["menubar"]["options"]}
    assert [opts[k]["label"]["vi"] for k in ("gap", "corners")] == ["Cách mép màn hình", "Bo góc"]

    def top(variant="light", **changes):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"] = {"use": "menubar", **changes}
        sel = engine.resolve(MODS, modules, variant)
        css = engine.compose(MODS, sel, variant, build=False)[0]
        return (sel["topbar"], css[css.index("topbar: menubar"):].split("/* =====")[0],
                engine.layout(MODS, sel)["panels-height"][-1], engine.xfce_strip_spec(MODS, sel, variant, "topbar"))
    o, css, height, spec = top()
    assert (o["gap"], o["corners"], height, spec) == (0, 0, "2:26", None) and "strip.svg" not in css
    for style, gap, corners in (("islands", 4, 18), ("floating", 4, 10)):  # islands: round ends, min(18, height // 2)
        assert (top(style=style)[0]["gap"], top(style=style)[0]["corners"]) == (gap, corners), style
    o, css, height, spec = top(gap=6)
    assert height == "2:38" and "border: 6px solid transparent;" in css and "strip.svg\") 8 8 8 8;" in css
    assert spec is not None and spec[2] == 6  # Xfce: xfce4-panel paints the strip's picture, 6 px in
    o, css, height, spec = top(corners=8)
    assert height == "2:26" and "border: 0px solid transparent;" in css and "strip.svg\") 8 8 8 8;" in css
    assert spec is not None and spec[2] == 0
    # The strip's picture all see-through at 100, as the strip itself (owner 18/12: no film, no line); 85 % opaque
    # only for "Một thanh nổi", as before.
    svg = engine.render((MODS["topbar"]["menubar"]["dir"] / "strip.svg.in").read_text(encoding="utf-8"),
                        {**{k: v for k, v in top(gap=6)[0].items() if k != "use"}, "VARIANT": "light", "LINE": "#ddd"},
                        "strip")
    assert 'fill-opacity="0"' in svg and "stroke=\"none\"" in svg and "feGaussianBlur" not in svg
    floating = engine.render((MODS["topbar"]["menubar"]["dir"] / "strip.svg.in").read_text(encoding="utf-8"),
                             {**{k: v for k, v in top(style="floating")[0].items() if k != "use"}, "VARIANT": "light",
                              "LINE": "#ddd"}, "strip")
    assert 'fill-opacity="0.85"' in floating and 'stroke="#ddd"' in floating
    # A look saved before: the strip's 4 and 10 did nothing, they stay so; the islands' and the floating strip's carry.
    assert {k: top(style="strip", float=4, radius=10)[0][k] for k in ("gap", "corners")} == {"gap": 0, "corners": 0}
    assert top(style="islands", float=6)[0]["gap"] == 6
    assert {k: top(style="floating", float=8, radius=12)[0][k] for k in ("gap", "corners")} == {"gap": 8,
                                                                                               "corners": 12}
    data = {"schema": 1, "kind": "caramos-look", "preset": "mac-light",
            "modules": {"topbar": {"use": "menubar", "style": "islands", "float": 6}}}
    assert engine.read_look_json(json.dumps(data).encode(), MODS)[0]["modules"]["topbar"]["gap"] == 6


def test_the_top_bar_has_islands_or_floats():
    """Step 1.4 of docs/building-blocks-gap.md: the top bar (macOS's menu bar) as two islands, left and right, or one
    floating strip, off the screen's edge; the panel is that much higher. Cinnamon only for now. One strip as before by
    default."""
    def topbar(variant="light", **changes):
        p = engine.load_preset("mac-light")
        modules = json.loads(json.dumps(p["modules"]))
        modules["topbar"].update(changes)
        sel = engine.resolve(MODS, modules, variant)
        css = engine.compose(MODS, sel, variant, build=False)[0]
        return css[css.index("topbar: menubar"):].split("/* =====")[0], engine.layout(MODS, sel)["panels-height"]
    css, heights = topbar()
    assert "panelLeft,\n.panel-top .panelRight {\n  background-color" not in css and "strip.svg" not in css
    assert heights[-1] == "2:26"
    css, heights = topbar(style="islands", gap=6)
    assert heights[-1] == "2:38"
    islands = css[css.index("/* \"Hai đảo\""):]
    assert "background-color: rgba(255, 255, 255, 0.85);" in islands and "border-radius: 13px;" in islands
    assert "margin: 6px;" in islands and "box-shadow: inset 0 0 0 1px" in islands
    css, _ = topbar(style="islands", transparency=40)
    assert "rgba(255, 255, 255, 0.6)" in css
    css, heights = topbar(style="floating", gap=4, corners=12)
    assert heights[-1] == "2:34" and "border: 4px solid transparent;" in css and "strip.svg\") 16 16 16 16;" in css
    # Xfce draws the islands (two panels) and the floating strip: xfce4-panel paints strip.svg under the panel.
    opts = {o["key"]: o for o in MODS["topbar"]["menubar"]["options"]}
    assert [c["value"] for c in engine.xfce_option(opts["style"])["choices"]] == ["strip", "islands", "floating"]
    assert "xfce" not in opts["corners"] and "xfce" not in opts["gap"]

    def xfce(**changes):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"].update(changes)
        sel = engine.resolve(MODS, modules, "light")
        engine.compose(MODS, sel, "light", build=False)
        return [p for p in engine.xfce_layout(MODS, sel) if p["slot"] == "topbar"], engine.compose_xfce(MODS, sel, "light")
    panels, xcss = xfce()
    assert [(p["position"], p["length"]) for p in panels] == [(11, 100)] and "Hai đảo" not in xcss
    # One panel as before, float px higher above and below (4 by default); its picture: xfce_look (test_xfce_strips).
    assert xfce(style="floating")[0] == [{**panels[0], "size": panels[0]["size"] + 8}]
    floating = xfce(style="floating", gap=4)[1]
    if draws_svg():
        assert "#systray-3 > * {" not in floating  # in the panel's own window: the strip under it already
        assert "Control Center: the colour of its panel" not in floating  # the strip shows through it
    panels, xcss = xfce(style="islands", gap=6)
    start, tray, cc, help_ = (engine.XFCE_ITEMS[k] for k in ("start", "tray", "control-center", "help"))
    assert [(p["position"], p["length"], p["size"], p["plugins"], p["background"]) for p in panels] == [
        (6, 1, 38, [start], [0.0, 0.0, 0.0, 0.0]), (2, 1, 38, [tray, cc, help_], [0.0, 0.0, 0.0, 0.0])]
    islands = xcss[xcss.index("\"Hai đảo\""):]
    assert "margin: 6px;" in islands and "radial-gradient(circle 13px at 13px 19px" in islands
    assert "rgba(255, 255, 255, 0.85)" in islands


def test_the_xfce_dock_with_no_top_bar_has_its_corners():
    """With no top bar, the Start button, the tray and the clock come down to the dock. On Cinnamon they sit at the two
    ends of its see-through panel; on Xfce they hung beside the shelf in its one panel (owner 16/12). Now as CaramOS's
    islands: a panel in each corner at the top bar's icon size, the shelf alone in the middle, centred, and sized to
    the screen (xfce.dock_fit) so that it does not run into the corners."""
    def xpanels(**changes):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        for slot, v in changes.items():
            modules[slot] = {**modules.get(slot, {}), **v}
        sel = engine.resolve(MODS, modules, "light")
        return engine.xfce_layout(MODS, sel), sel
    start, dock, tray = [engine.XFCE_ITEMS[k] for k in ("start", "tasks", "tray")]
    panels, _ = xpanels()
    assert (panels[0]["position"], panels[0]["length"], panels[0]["plugins"]) == (10, 1, [dock, engine.XFCE_TRASH])
    assert "fit" not in panels[0]
    for changes, at in (({"topbar": {"use": "none"}}, [8, 10, 4]), ({"taskbar": {"position": "top"}}, [6, 9, 2])):
        panels, sel = xpanels(**changes)
        assert [p["position"] for p in panels] == at and all(p["length"] == 1 for p in panels)
        assert [p["plugins"][0] for p in panels] == [start, dock, tray]
        assert [p["icon"] for p in panels][::2] == [16, 16] and panels[1]["fit"] == engine.XFCE_DOCK_SIDE
        assert all(p["background"] == [0.0, 0.0, 0.0, 0.0] for p in panels)
        look = engine.xfce_look(MODS, sel, "light", {}, "")
        assert look["dock"]["fit"] == engine.XFCE_DOCK_SIDE and look["dock"]["gap"] == 16


def test_the_clock_can_sit_in_the_middle_of_its_bar():
    """"Đồng hồ: Ở giữa thanh" (gap doc 3.1, the owner's example): the clock alone in the middle zone of the bar that
    holds it, what was there (Start and the apps of the Windows bar) at the left after what is there. On Xfce: Xfce's
    own clock (engine.XFCE_CLOCK), in a see-through panel over a strip's middle, in the middle island of islands; the
    Control Center's clock hides itself then."""
    def bars_of(pid, slot):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        key = "tray_clock" if slot == "taskbar" else "clock_place"  # the taskbar in blocks: the tray's clock
        modules[slot] = {**modules.get(slot, {}), key: "center"}
        sel = engine.resolve(MODS, modules, "light")
        return sel, {m["slot"]: lay for _, m, _, lay in engine.bars(MODS, sel)}
    sel, lay = bars_of("win-light", "taskbar")
    assert lay["taskbar"]["center"] == ["clock"] and lay["taskbar"]["left"] == ["today", "start", "tasks"]
    z = engine.layout(MODS, sel)["zones"][0]
    assert z[1] == 24 and z[2] == z[3] == 16  # the apps' icon size at the left now, the clock the tray's
    panels = engine.xfce_layout(MODS, sel)
    assert [p["position"] for p in panels] == [12, 10] and panels[1]["plugins"] == [engine.XFCE_CLOCK]
    assert panels[1]["struts"] is False and panels[1]["background"] == [0.0, 0.0, 0.0, 0.0]
    assert engine.XFCE_CLOCK not in panels[0]["plugins"] and 5 in panels[0]["plugins"]
    assert panels[1]["own"][0][1:] == list(engine.xfce_center_clock(sel)) and panels[1]["own"][0][1] == "clock"
    assert engine.xfce_center_clock(sel)[1]["digital-time-format"] == ["string", "%H:%M"]
    sel, lay = bars_of("mac-light", "topbar")
    assert lay["topbar"]["center"] == ["clock"] and "clock" not in lay["topbar"]["right"]
    sel, lay = bars_of("caramos-classic", "taskbar")
    assert [p["plugins"] for p in engine.xfce_layout(MODS, sel)] == [[1, 2], [engine.XFCE_CLOCK], [3, 5, 6, 15]]
    # The clock elsewhere: nothing moves (Unity's bar has no such option, a top bar holding the clock decides).
    sel, lay = bars_of("mac-light", "taskbar")
    assert lay["topbar"]["right"][-2:] == ["clock", "help"] and lay["topbar"]["center"] == []


def test_no_comment_inside_a_selector_list():
    """The engine puts .caramos-look before every selector of a list, one a line: a comment after a selector's comma
    hides the next line from it (seen with the top bar's islands, 16/12), so the rule loses to the theme's."""
    bad = [f"{f.relative_to(engine.MODULES)}:{n}" for f in sorted(engine.MODULES.glob("*/*/style.css"))
           for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1)
           if re.search(r",\s*/\*", line)]
    assert bad == []


def test_the_workspaces_can_be_on_the_bar():
    """"Không gian làm việc" (gap doc 3.3): Cinnamon's switcher (as buttons, apply.WS) next to the Start button or
    before the tray, drawn as dots or numbers; Xfce's pager (engine.XFCE_PAGER) in the same place. One switcher: a top
    bar that holds one keeps the taskbar's from adding another."""
    def look(pid, **topbar_or_taskbar):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        for slot, o in topbar_or_taskbar.items():
            modules[slot] = {**modules.get(slot, {}), **o}
        sel = engine.resolve(MODS, modules, "light")
        return sel, {m["slot"]: lay for _, m, _, lay in engine.bars(MODS, sel)}
    sel, lay = look("win-light", taskbar={"workspaces": "after-start"})  # the taskbar in blocks: its own words
    assert lay["taskbar"]["center"][:2] == ["start", "workspaces"]
    assert "panel1:center:1:workspace-switcher@cinnamon.org:25" in engine.layout(MODS, sel)["enabled-applets"]
    panel = engine.xfce_layout(MODS, sel)[1]  # the bar's middle, a panel of its own
    assert panel["plugins"][panel["plugins"].index(1) + 1] == engine.XFCE_PAGER and [engine.XFCE_PAGER, "pager", {"rows": ["uint", 1],
                                                       "miniature-view": ["bool", False]}] in panel["own"]
    sel, lay = look("caramos", taskbar={"workspaces": "before-tray"})
    assert lay["taskbar"]["right"][:2] == ["workspaces", "tray"]
    sel, lay = look("mac-light", topbar={"workspaces_place": "left"}, taskbar={"workspaces": "after-start"})
    assert lay["topbar"]["left"][:2] == ["start", "workspaces"] and "workspaces" not in sum(lay["taskbar"].values(), [])
    for kind in ("dots", "numbers"):
        sel, _ = look("caramos", taskbar={"workspaces": "after-start", "workspaces_style": kind})
        css = engine.compose(MODS, sel, "light", build=False)
        css = css if isinstance(css, str) else css[0]
        assert (".workspace-button:outlined" in css) and (("width: 20px;" in css) == (kind == "dots"))
        assert "#pager-250 button:checked" in engine.compose_xfce(MODS, sel, "light")
    assert [c["value"] for c in engine.xfce_option(next(o for o in MODS["taskbar"]["bar"]["options"]
                                                        if o["key"] == "workspaces"))["choices"]] == ["dots", "numbers"]
    sel, lay = look("caramos")
    assert "workspaces" not in sum(lay["taskbar"].values(), [])
    # a look from before the blocks: the style's place, the same switcher
    sel, lay = look("caramos", taskbar={"use": "shelf", "workspaces_place": "right"})
    assert lay["taskbar"]["right"][:2] == ["workspaces", "tray"] and sel["taskbar"]["workspaces"] == "before-tray"


def _widget_tree(w):
    """A widget and every widget under it, as plain data: its kind and the properties a person sees or that place it."""
    from gi.repository import GObject, Gtk
    names = ("title", "subtitle", "label", "active", "selected", "tooltip-text", "css-classes", "xalign", "visible",
             "sensitive", "width-request", "height-request", "margin-top", "margin-bottom", "margin-start",
             "margin-end", "spacing", "halign", "valign", "hexpand", "vexpand", "max-children-per-line",
             "min-children-per-line", "column-spacing", "row-spacing", "homogeneous", "selection-mode", "icon-name",
             "pixel-size", "ellipsize", "max-width-chars", "content-width", "content-height", "activatable",
             "expanded", "show-enable-switch", "orientation")
    out = {"kind": type(w).__name__}
    for name in names:
        spec = w.find_property(name)
        if spec is not None and spec.flags & GObject.ParamFlags.READABLE:
            v = w.get_property(name)
            out[name] = v if isinstance(v, (bool, int, float, str, type(None))) else \
                list(v) if isinstance(v, list) else str(v)
    if isinstance(w, Gtk.Range):
        a = w.get_adjustment()
        out["range"] = [a.get_lower(), a.get_upper(), a.get_step_increment(), a.get_value()]
    kids, child = [], w.get_first_child()
    while child is not None:
        kids.append(_widget_tree(child))
        child = child.get_next_sibling()
    if kids:
        out["children"] = kids
    return out


OPTION_ROWS = ROOT / "tests" / "option-rows.json"


def test_the_option_rows_are_drawn_as_before(tmp_path):
    """CaramOS Looks draws every kind of option (switch, choice, int, colour, swatches, picture, file) exactly as before
    the kind "set" came (16/12): the widgets of one option of each kind against tests/option-rows.json, which was made
    by the CaramOS Looks before it (UPDATE_OPTION_ROWS=1 writes it again)."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()
    from PIL import Image
    walls = tmp_path / "walls"
    walls.mkdir()
    Image.new("RGB", (64, 36), "#336699").save(walls / "Hồ Gươm.jpg")
    khe = next(o for o in MODS["start-button"]["khe"]["options"] if o["type"] == "image")
    label = {"vi": "Nhãn", "en": "Label"}
    cases = {
        "switch": ({"key": "a", "type": "switch", "label": label, "default": True}, True),
        "choice": ({"key": "b", "type": "choice", "label": label, "default": "x",
                    "choices": [{"value": v, "label": {"vi": v, "en": v}} for v in ("x", "y", "z")]}, "y"),
        "int": ({"key": "c", "type": "int", "label": label, "default": 6, "min": 0, "max": 40, "step": 2,
                 "unit": "%"}, 10),
        "color": ({"key": "d", "type": "color", "label": label, "default": "#336699"}, "#336699"),
        "swatches": ({"key": "e", "type": "color", "label": label, "default": "#ffffff", "swatches": True},
                     "#dcebe0"),
        "image": (khe, khe["default"]),
        "file": ({"key": "f", "type": "file", "label": label, "default": "", "folder": str(walls),
                  "same": {"vi": "Như ảnh trên", "en": "As above"}}, "Hồ Gươm.jpg"),
    }

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page = Page()
    page.state = {"variant": "light", "modules": {}}
    page._set = lambda *a: None
    got = {kind: _widget_tree(page._option_row("taskbar", o, v)) for kind, (o, v) in cases.items()}
    got = json.loads(json.dumps(got).replace(str(walls), "WALLS"))
    if os.environ.get("UPDATE_OPTION_ROWS"):
        OPTION_ROWS.write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    def gtks_own(tree):
        """Without the size GTK gives the colour button's swatch from the font (17 or 18 px, the fonts installed)."""
        if isinstance(tree, dict):
            return {k: gtks_own(v) for k, v in tree.items()
                    if not (tree.get("kind") == "GtkColorSwatch" and k == "height-request")}
        return [gtks_own(v) for v in tree] if isinstance(tree, list) else tree
    assert gtks_own(got) == gtks_own(json.loads(OPTION_ROWS.read_text(encoding="utf-8")))


def test_the_right_side_can_take_another_order():
    """"Thứ tự góc phải" (gap doc 3.1): the status pill first, or the clock last as on Windows; "Như CaramOS" keeps each
    bar's own order. What is not in the order (the workspaces before the tray) keeps its place. Xfce: the clock is
    inside the Control Center's plugin, so only the status's place moves."""
    def right(pid, slot, **o):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules[slot].update(o)
        sel = engine.resolve(MODS, modules, "light")
        lay = {m["slot"]: lay for _, m, _, lay in engine.bars(MODS, sel)}[slot]["right"]
        return lay, [p for p in engine.xfce_layout(MODS, sel) if p["slot"] == slot and p.get("struts") is not False][-1]["plugins"]
    own, xf = right("win-light", "taskbar")
    assert own == ["tray", "printers", "control-center", "clock", "notifications", "help", "show-desktop"]
    assert right("win-light", "taskbar", tray_order="windows") == (own, xf)  # the taskbar in blocks: its own words
    assert right("win-light", "taskbar", use="bar", right_order="caramos") == (own, xf)  # a look from before them
    lay, xf = right("win-light", "taskbar", tray_order="status_first")
    assert lay[:2] == ["control-center", "tray"] and xf[-4:] == [5, 3, 6, 15]
    lay, _ = right("caramos", "taskbar", tray_order="clock_last")
    assert lay == ["tray", "printers", "notifications", "control-center", "help", "clock"]
    lay, _ = right("mac-light", "topbar", right_order="status_first", workspaces_place="right")
    assert lay[:3] == ["workspaces", "control-center", "tray"]


def test_the_bar_can_go_without_its_apps(applet_dirs, monkeypatch, tmp_path):
    """"Ứng dụng trên thanh" off (gap doc 13.1): no window list on any bar, both editions; the bar keeps its Start
    button. A bar without the window list is then not broken (engine.NO_TASKS, read by the extension too), and the
    switch tells how to reach the apps without it."""
    monkeypatch.setattr(engine, "NO_TASKS", tmp_path / "no-tasks")
    for pid in ("win-light", "caramos", "caramos-classic", "mac-light", "unity-light"):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["taskbar"]["tasks"] = False
        sel = engine.resolve(MODS, modules, "light")
        items = [i for _, _, _, lay in engine.bars(MODS, sel) for z in lay.values() for i in z]
        assert "tasks" not in items and "start" in items, pid
        applets = engine.layout(MODS, sel)["enabled-applets"]
        assert not [a for a in applets if engine.ESSENTIAL[1] in a] and [a for a in applets if engine.ESSENTIAL[0] in a]
        assert 2 not in [i for p in engine.xfce_layout(MODS, sel) for i in p["plugins"]], pid
    assert engine.broken(["1:0:bottom"], [WHOLE[0]], applet_dirs) == "no-tasks"
    engine.NO_TASKS.touch()
    assert engine.broken(["1:0:bottom"], [WHOLE[0]], applet_dirs) is None
    assert engine.broken(["1:0:bottom"], WHOLE[1:], applet_dirs) == "no-start"
    js = (LOOK / "extension" / "caramos-look@caramos" / "extension.js").read_text()
    assert "const NO_TASKS = GLib.build_filenamev([DIR, 'no-tasks']);" in js and "!(i === 1 && noTasks)" in js
    o = next(o for o in MODS["taskbar"]["bar"]["options"] if o["key"] == "tasks")
    assert o["default"] is True and o["advanced"] and "Alt + Tab" in o["off_hint"]["vi"]


def test_the_status_icons_a_look_changes(copies, tmp_path, monkeypatch):
    """"Khay và trạng thái" (slot status, gap doc 4.1 and 4.2): CaramOS's own choices change nothing (no copy of the
    Control Center, the presets as before); others go to the Control Center's copy as one call, on top of the quick or
    Tahoe patch and the tiles, kept by a refresh after an update; the colours go to the copy's stylesheet, the bolt
    to the account's icons."""
    apply = copies
    monkeypatch.setattr(apply, "CC_BOLT_USER", tmp_path / "icons" / "caramos-cc-bolt-symbolic.svg")
    m = MODS["status"]["caramos"]
    assert engine.SLOTS[-1] == "status" and list(MODS["status"]) == ["caramos"]
    assert [o["key"] for o in m["options"]] == ["icons", "volume_percent", "battery_percent", "battery_charging",
                                                "battery_low", "battery_low_at", "notify_count", "notify_summary", "notify_place"]
    for pid in (p for p in PRESETS if not p.startswith("hypr-")):  # the Hyprland look: pills on purpose
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert engine.status_choices(MODS, sel) == {}, pid
        assert "cc-status" not in engine.build_look(MODS, sel, "light", {"menu": {}, "pins": [], "calendar": {},
                                                                          "gs": {}}, None), pid

    def look(**o):
        sel = engine.resolve(MODS, active_look("win-light", status={"use": "caramos", **o})["modules"], "light")
        return engine.build_look(MODS, sel, "light", {"menu": {}, "pins": [], "calendar": {}, "gs": {}}, None)
    status = look(icons=["volume", "network"], battery_charging="green_bolt", battery_low_at=15)["cc-status"]
    assert status == {"icons": ["network", "volume"], "battery_charging": "green_bolt", "battery_low_at": 15}
    assert apply.cc_copy(None, (), {}) is False and not apply.CC_USER.exists()
    assert apply.cc_copy(None, (), status) is True
    js = (apply.CC_USER / "applet.js").read_text()
    call = '        this._caramosStatus({"battery_charging": "green_bolt", "battery_low_at": 15, "icons": ["network", "volume"]});\n'
    assert "        this.actor.add_child(box);\n" + call in js
    assert "    _caramosStatus(s) {" in js and "    _caramosBattery(battery) {" in js and "_caramosTiles" not in js
    assert "percent, charging,  // CaramOS Looks" in js and "if (this._caramosStatusSet) this._caramosBattery(battery);" in js
    assert apply.cc_status(apply.CC_USER) == status and apply.cc_kind(apply.CC_USER) is None
    assert ".caramos-cc-battery-charging .caramos-cc-panel-icon" in (apply.CC_USER / "stylesheet.css").read_text()
    assert apply.CC_BOLT_USER.read_bytes() == apply.CC_BOLT.read_bytes()
    assert apply.refresh_copies() == [] and apply.cc_status(apply.CC_USER) == status
    for kind in ("quick", "tahoe"):
        apply.cc_copy(kind, ["vpn"], {"volume_percent": True})
        assert apply.cc_kind(apply.CC_USER) == kind and apply.cc_tiles(apply.CC_USER) == ["vpn"], kind
        assert apply.refresh_copies() == [] and apply.cc_status(apply.CC_USER) == {"volume_percent": True}, kind
    apply.cc_copy("quick")
    assert apply.cc_status(apply.CC_USER) == {} and "_caramosStatus" not in (apply.CC_USER / "applet.js").read_text()
    # An icon switched off stays off when the Control Center shows it again (a VPN connects).
    assert "actor.connect('notify::visible', a => { if (a.visible) a.hide(); });" in apply.CC_STATUS_METHODS

def test_one_start_button_with_cara_mos_own_logo_as_a_choice():
    """Owner (17/12): "làm hết, làm kỹ". The Start button was two styles, "Như CaramOS" (no options of its own) and
    "Chọn logo"; now one, CaramOS's own logo one of its logos. A look saved with the old "caramos" reads as that logo,
    its "Nút Start" and "Chữ trên nút" kept; every look's button as before; "Cỡ" greyed with CaramOS's own logo
    (engine.not_applying, "applies_not")."""
    assert list(MODS["start-button"]) == ["khe"]
    m = MODS["start-button"]["khe"]
    by = {o["key"]: o for o in m["options"]}
    assert by["icon"]["choices"][0]["value"] == "caramos" and m["replaces"] == {"caramos": {"icon": "caramos"}}
    assert engine.not_applying(by["size"], {"button": "shown", "icon": "caramos"}) == {("not", "icon"): ["caramos"]}
    assert engine.not_applying(by["size"], {"button": "shown", "icon": "khe-spin"}) == {}
    assert engine.load_preset("caramos-classic")["modules"]["start-button"] == {"use": "khe", "icon": "caramos"}
    old = {"use": "caramos", "button": "hidden", "label": "start"}
    sel = engine.resolve(MODS, {"start-button": old}, "light")
    assert {k: sel["start-button"][k] for k in ("use", "icon", "button", "label")} == {
        "use": "khe", "icon": "caramos", "button": "hidden", "label": "start"}
    raw = json.dumps({"schema": 1, "kind": "caramos-look", "variant": "light", "preset": "win-light",
                      "modules": {"start-button": old}})
    look, dropped = engine.read_look_json(raw.encode(), MODS)
    assert dropped == [] and look["modules"]["start-button"]["icon"] == "caramos"
    jsonschema = pytest.importorskip("jsonschema")
    check = jsonschema.Draft202012Validator(json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8")))
    assert not list(check.iter_errors(json.loads(raw)))  # a file made before still fits
    # CaramOS's own logo leaves the account's logo and its size as they are, on Cinnamon and on Xfce.
    orig = {"menu": {"menu-icon": engine.CARAMOS_LOGO}, "pins": [], "calendar": {}, "shadows": {}, "gs": {},
            "wallpapers": {}}
    sel = engine.resolve(MODS, engine.load_preset("caramos-classic")["modules"], "light")
    look = engine.build_look(MODS, sel, "light", orig, None)
    assert look["menu"].get("menu-icon") == engine.CARAMOS_LOGO and look["spin"] is True  # the account's own
    assert not look["menu"].get("menu-icon-size-custom")
    assert engine.xfce_look(MODS, sel, "light", orig, "", None)["logo"] is None
    sel["start-button"]["icon"] = "khe-color"
    assert engine.build_look(MODS, sel, "light", orig, None)["menu"]["menu-icon"].endswith("khe-color.svg")

def test_a_style_picked_instead_keeps_what_was_set_not_the_old_defaults():
    """Owner (17/12): picking another style keeps what was set (engine.takes, #231). active.json holds every option,
    so the old style's defaults went over too: Bảng ứng dụng's 5 columns gave Launchpad 5 instead of its own 7. Only
    values set away from the old style's default go over (engine.carried)."""
    before = engine.resolve(MODS, {"start-menu": {"use": "launcher", "view": "list", "size": "large"}}, "light")[
        "start-menu"]
    keep = engine.carried(MODS, "start-menu", before, "launchpad")
    assert "columns" not in keep and keep["size"] == "large" and keep["view"] == "list"
    sel = engine.resolve(MODS, {"start-menu": {"use": "launchpad", **keep}}, "light")
    assert sel["start-menu"]["columns"] == 7 and engine.launchpad_options(sel) == {}
    keep = engine.carried(MODS, "start-menu", {**before, "columns": 3}, "launchpad")
    assert keep["columns"] == 3  # set by hand: it goes over (Launchpad shows 5, its least)
    a, b = (MODS["cursor"][k] for k in list(MODS["cursor"])[:2])
    cur = engine.resolve(MODS, {"cursor": {"use": a["id"]}}, "light")["cursor"]
    assert engine.carried(MODS, "cursor", cur, b["id"]) == {}
    assert '"use"' not in engine.carried(MODS, "cursor", cur, b["id"])
    assert "engine.carried(self.mods, slot, before, mid" in (LOOK / "customize.py").read_text(encoding="utf-8")

def test_the_top_bar_and_today_switch_off_and_on_keeping_what_was_set(tmp_path):
    """Owner (17/12): "làm hết, làm kỹ". Thanh trên and Hôm nay were "Không có" or the one style: off lost every change.
    Now a switch; off keeps what was set in "off" (engine.OFF, in active.json), on brings it back. A look saved with
    {"use": "none"} reads as before; a .caramos-look leaves "off" out; light and dark change it with the rest."""
    import customize
    assert engine.switched(MODS["topbar"]) == "menubar" and engine.switched(MODS["today"]) == "today"
    assert engine.switched(MODS["start-menu"]) is None

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    page = Page()
    page.mods, page._changed, page._rerender = MODS, lambda: None, lambda: False
    page.state = {"variant": "light", "modules": json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))}
    page.state["modules"]["topbar"].update(height=30, bold=True)
    page._switch_part("topbar", "menubar", False)
    sel = page._sel()
    assert sel["topbar"]["use"] == "none" and sel["topbar"]["off"]["height"] == 30
    assert set(sel["topbar"]) == {"use", "off"}  # nothing of the top bar's on the screen
    page._switch_part("topbar", "menubar", True)
    sel = page._sel()
    assert sel["topbar"]["use"] == "menubar" and sel["topbar"]["height"] == 30 and sel["topbar"]["bold"] is True
    assert "off" not in sel["topbar"]
    page._switch_part("today", "today", True)  # mac-light has no Hôm nay: its defaults
    page.state["modules"]["today"]["weekday"] = "short"
    page._switch_part("today", "today", False)
    page._switch_part("today", "today", True)
    assert page._sel()["today"]["weekday"] == "short"
    # A taskbar on top took the top bar ("under"): switched on, the top bar comes back and the taskbar goes down.
    page.state["modules"]["taskbar"]["position"] = "top"
    assert page._sel()["topbar"]["use"] == "none" and page._sel()["topbar"]["under"]["height"] == 30
    page._switch_part("topbar", "menubar", True)
    assert page._sel()["taskbar"]["position"] == "bottom" and page._sel()["topbar"]["height"] == 30
    # As before for a look without "off"; a file leaves it out; dark mode turns its colour too.
    assert engine.resolve(MODS, {"today": {"use": "none"}}, "light")["today"] == {"use": "none"}
    green = engine.SWATCHES["green"]
    look = {"preset": "mac-light", "variant": "light", "modules": engine.resolve(MODS, {"topbar": {
        "use": "none", "off": {"use": "menubar", "color": green[0]}}}, "light")}
    assert look["modules"]["topbar"]["off"]["color"] == green[0]
    dark = engine.with_variant(MODS, look, "dark")
    assert engine.resolve(MODS, dark["modules"], "dark")["topbar"]["off"]["color"] == green[1]
    import zipfile
    engine.export_look(look, tmp_path / "off.caramos-look")
    with zipfile.ZipFile(tmp_path / "off.caramos-look") as z:
        assert json.loads(z.read("look.json"))["modules"]["topbar"] == {"use": "none"}
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "other = engine.switched(mods)" in src and "self._off(self._applying(" in src

def test_the_lunar_date_is_one_switch_on_the_date_and_time_page():
    """Owner (17/12): "làm hết, làm kỹ". Ngày giờ offered the lunar date twice: Đồng hồ's "Ngày và âm lịch" and Hôm
    nay's "Ngày âm lịch", both on put it twice on the bar. Now one switch, "Ngày âm lịch" (Đồng hồ): in Hôm nay while
    it is shown, by the date otherwise (Cách hiện "Ngày"), never twice. "Ngày" with it is "date-lunar", as every look
    and xfce4-caramos-plugin had it; looks saved before keep what they showed."""
    clock = {o["key"]: o for o in MODS["clock"]["clock"]["options"]}
    assert clock["lunar"]["type"] == "switch" and clock["lunar"]["default"] is True
    values = [c["value"] for c in clock["format"]["choices"]]
    assert "date" in values and "date-lunar" not in values
    assert next(c for c in clock["format"]["choices"] if c["value"] == "date")["was"] == ["date-lunar"]
    today = MODS["today"]["today"]
    assert "lunar" not in [o["key"] for o in today["options"]] and today["moved"] == {"lunar": "clock"}

    def sel_of(**parts):
        return engine.resolve(MODS, {k: v for k, v in parts.items()}, "light")
    s = sel_of(clock={"use": "clock", "format": "date"})
    assert s["clock"]["format"] == "date-lunar" and s["clock"]["lunar"] is True  # every look as before
    assert engine.resolve(MODS, s, "light") == s
    s = sel_of(clock={"use": "clock", "format": "date-lunar", "lunar": False})  # switched off on the page
    assert s["clock"]["format"] == "date"
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {}, "wallpapers": {}}
    look = engine.build_look(MODS, s, "light", orig, None)
    assert look["cal-lunar"] is False and look["clock"] == "%d/%m"
    engine_features = engine.plugin_features
    try:
        engine.plugin_features = lambda: {*engine.XFCE_FEATURES, "clock-2", "status-2"}
        assert engine.xfce_center_clock(s)[1]["clock-lunar"] == ["string", "none"]
        assert engine.xfce_clock(s)["clock-format"] == ("string", "%-d/%-m")
        on = sel_of(clock={"use": "clock", "format": "date"})
        assert engine.xfce_center_clock(on)[1]["clock-lunar"] == ["string", "short"] and engine.xfce_clock(on) is None
    finally:
        engine.plugin_features = engine_features
    # Never twice: Hôm nay leaves it to the date; without "Ngày" Hôm nay has it; off, neither.
    both = sel_of(clock={"use": "clock", "format": "date"}, today={"use": "today"})
    assert engine.today_options(both) == {"lunar": False} and engine.build_look(MODS, both, "light", orig, None)[
        "cal-lunar"] is True
    assert engine.today_options(sel_of(clock={"use": "clock", "format": "%H:%M"}, today={"use": "today"})) == {}
    assert engine.today_options(sel_of(clock={"use": "clock", "lunar": False}, today={"use": "today"})) == {
        "lunar": False}
    # Looks saved before: Hôm nay's "lunar" is the switch; a clock "date-lunar" kept its lunar date.
    old = sel_of(clock={"use": "clock", "format": "%H:%M"}, today={"use": "today", "lunar": False})
    assert old["clock"]["lunar"] is False and "lunar" not in old["today"]
    old = sel_of(clock={"use": "clock", "format": "date-lunar"}, today={"use": "today", "lunar": False})
    assert old["clock"]["format"] == "date-lunar" and old["clock"]["lunar"] is True
    raw = json.dumps({"schema": 1, "kind": "caramos-look", "preset": "win-light", "variant": "light",
                      "modules": {"today": {"use": "today", "lunar": False}}})
    look, dropped = engine.read_look_json(raw.encode(), MODS)
    assert dropped == [] and look["modules"]["clock"]["lunar"] is False
    jsonschema = pytest.importorskip("jsonschema")
    check = jsonschema.Draft202012Validator(json.loads((ROOT / "schema/look-1.json").read_text(encoding="utf-8")))
    assert not list(check.iter_errors(json.loads(raw)))
    for pid in ("caramos", "win-light"):  # every look as before
        p = engine.load_preset(pid)
        s = engine.resolve(MODS, p["modules"], p["variant"])
        assert s["clock"]["lunar"] is True and engine.today_options(s) == {}
    # With neither Hôm nay nor "Ngày" it has no place: greyed out, and why.
    assert engine.lunar_unused(both) is None and engine.lunar_unused(sel_of(today={"use": "today"})) is None
    assert engine.lunar_unused(sel_of(clock={"use": "clock", "format": "%H:%M"}, today={"use": "none"})) == \
        "Chỉ dùng khi bật Hôm nay hoặc chọn Cách hiện: Ngày"
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'engine.lunar_unused(self._sel())' in src and '(slot, key) == ("clock", "format")' in src
    assert src.count('if value in c.get("was", ())), value)') == 2  # the pick list and the sidebar show "Ngày"


def test_the_start_button_can_have_words():
    """"Chữ trên nút" (start-button option label, gap doc 6): "Bắt đầu" or "Ứng dụng" beside the Start button's icon,
    Cinnamenu's menu-label. None, as in every preset, gives the account's own words back (MENU_KEYS keeps them), and
    writes nothing when the account's own were never kept (looks as before)."""
    import apply
    assert "menu-label" in apply.MENU_KEYS
    for m in ("khe",):  # one Start button since 17/12; "Như CaramOS" is a logo
        opt = next(o for o in MODS["start-button"][m]["options"] if o["key"] == "label")
        assert opt["default"] == "none" and [c["value"] for c in opt["choices"]] == ["none", "start", "apps"]
        assert opt["xfce"] == "launcher-2"

    def menu(pid, orig_menu=None, **sb):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["start-button"].update(sb)
        sel = engine.resolve(MODS, modules, "light")
        orig = {"menu": orig_menu or {}, "pins": [], "calendar": {}, "gs": {}}
        return engine.build_look(MODS, sel, "light", orig, None)["menu"]
    for pid in PRESETS:
        assert "menu-label" not in menu(pid), pid
    assert menu("win-light", label="start")["menu-label"] == " Bắt đầu"
    assert menu("caramos-classic", label="apps")["menu-label"] == " Ứng dụng"
    assert menu("win-light", {"menu-label": "Menu"})["menu-label"] == "Menu"


def test_the_right_side_can_be_pills(copies):
    """"Nền bo tròn ở góc phải" (right_split, gap doc 3.2) on bar, shelf, islands and menubar: "one" as every preset has it
    (nothing changes); "groups" and "each" make every applet at the right a pill with no island round them, and the
    Control Center's copy splits its button into chunks (the time, the status icons, the battery; or every icon)."""
    apply = copies
    for slot, m in (("taskbar", "bar"), ("taskbar", "shelf"), ("taskbar", "islands"), ("topbar", "menubar")):
        opt = next(o for o in MODS[slot][m]["options"] if o["key"] == "right_split")
        assert opt["default"] == "one" and [c["value"] for c in opt["choices"]] == ["one", "groups", "each"], m
        assert opt["xfce"] == "status-2"
    for pid in (p for p in PRESETS if not p.startswith("hypr-")):  # the Hyprland look: pills on purpose
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert engine.right_split_css(MODS, sel, "light") == "", pid

    def sel_of(pid, slot, **o):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules[slot].update(o)
        return engine.resolve(MODS, modules, "light")
    blocks = next(o for o in MODS["taskbar"]["blocks"]["options"] if o["key"] == "tray_split")  # the tray's, in blocks
    assert blocks["default"] == "one" and blocks["xfce"] == "status-2"
    sel = sel_of("caramos", "taskbar", tray_split="groups")
    css = engine.compose(MODS, sel, "light", build=False)[0]
    assert ".panel-bottom .panelRight .applet-box.caramos-cc-panel-button" in css and ".caramos-cc-chunk" in css
    look = engine.build_look(MODS, sel, "light", {"menu": {}, "pins": [], "calendar": {}, "gs": {}}, None)
    assert look["cc-status"] == {"chunks": "groups"}
    sel = sel_of("caramos-classic", "taskbar", tray_split="groups")  # on the wallpaper: the islands' colour
    assert "background-color: rgba(247, 243, 233, 0.82);" in engine.right_split_css(MODS, sel, "light")
    sel = sel_of("mac-light", "topbar", right_split="each")
    assert ".panel-top .panelRight" in engine.right_split_css(MODS, sel, "light")
    apply.cc_copy("quick", (), {"chunks": "each", "volume_percent": True})
    js = (apply.CC_USER / "applet.js").read_text()
    assert "    _caramosChunks(mode) {" in js and "if (s.chunks) this._caramosChunks(s.chunks);" in js
    assert apply.cc_status(apply.CC_USER) == {"chunks": "each", "volume_percent": True}


def test_new_notifications_can_show_as_words_or_a_bell(copies):
    """"Thông báo mới trên thanh" (status notify_count): "Như CaramOS" and "Chuông có số" leave Cinnamon's
    notifications applet as it is (no copy, every preset); "pill" and "bell" make a patched copy that shows "3 thông
    báo mới" in a pill, or the bell alone, its choice kept by a refresh after an update."""
    apply = copies
    m = MODS["status"]["caramos"]
    opt = next(o for o in m["options"] if o["key"] == "notify_count")
    assert opt["default"] == "system" and [c["value"] for c in opt["choices"]] == ["system", "number", "pill", "bell"]
    orig = {"menu": {}, "pins": [], "calendar": {}, "gs": {}}
    for pid in PRESETS:
        sel = engine.resolve(MODS, before_glass(pid, engine.load_preset(pid)["modules"]), "light")
        assert engine.notify_choice(sel) is None and "notify" not in engine.build_look(MODS, sel, "light", orig, None)

    def look(count):
        modules = before_glass("caramos", engine.load_preset("caramos")["modules"])
        modules.setdefault("status", {"use": "caramos"})["notify_count"] = count
        sel = engine.resolve(MODS, modules, "light")
        return engine.build_look(MODS, sel, "light", orig, None)
    assert "notify" not in look("number") and "cc-status" not in look("pill")
    choice = look("pill")["notify"]
    assert choice["mode"] == "pill" and choice["words"] in ("%d thông báo mới", "%d new notifications")
    assert apply.notif_copy(choice) is False
    js = (apply.NOTIF_USER / "applet.js").read_text()
    assert "    _caramosNotify(count) {" in js and "this._caramosNotify(count);" in js
    assert "caramos-notify-pill" in (apply.NOTIF_USER / "stylesheet.css").read_text()
    assert apply.notif_choice(apply.NOTIF_USER) == choice
    apply.NOTIF_JS.write_text(apply.NOTIF_JS.read_text().replace("v1", "v2"))
    assert apply.refresh_copies() == []
    assert "v2" in (apply.NOTIF_USER / "applet.js").read_text() and apply.notif_choice(apply.NOTIF_USER) == choice
    assert apply.notif_copy(look("bell")["notify"]) is True
    assert apply.notif_choice(apply.NOTIF_USER)["mode"] == "bell"
    assert apply.notif_copy(None) is True and not apply.NOTIF_USER.exists()
    apply.NOTIF_JS.write_text("// rewritten\n")  # a patch that no longer fits: the stock applet
    assert apply.notif_copy(choice) is False and not apply.NOTIF_USER.exists()


def test_a_switch_skips_what_changes_nothing(tmp_path, monkeypatch):
    """engine.py's runs (apply.SKIP_SAME): a gsettings value already so is not written again, an applet copy rewritten
    the same is not reloaded (nor waited for), an applet setting already so is not sent to Cinnamon. Code calling
    apply.py on its own (SKIP_SAME off) does as before."""
    import apply
    values = {("org.cinnamon", "panel-zone-icon-sizes"): '[{"panelId": 1, "left": 60, "center": 60, "right": 60}]',
              ("org.cinnamon.theme", "name"): "caramos-mactahoe-dark", ("org.cinnamon", "panels-height"): ["1:84"]}
    monkeypatch.setattr(apply, "gs_now", lambda s, k: values.get((s, k)))
    monkeypatch.setattr(apply, "SKIP_SAME", True)
    assert apply.gs_same("org.cinnamon", "panel-zone-icon-sizes",
                         json.dumps([{"panelId": 1, "left": 60, "center": 60, "right": 60}]))  # other spacing
    assert apply.gs_same("org.cinnamon.theme", "name", "caramos-mactahoe-dark")
    assert apply.gs_same("org.cinnamon.theme", "name", "'caramos-mactahoe-dark'")
    assert not apply.gs_same("org.cinnamon.theme", "name", "caramos-mactahoe-light")
    assert apply.gs_same("org.cinnamon", "panels-height", ["1:84"])
    assert not apply.gs_same("org.cinnamon", "panels-height", ["1:40"])
    assert not apply.gs_same("org.cinnamon", "unknown-key", "x")  # cannot tell: written
    copy = tmp_path / "applet"
    copy.mkdir()
    (copy / "applet.js").write_text("one")
    assert apply.copy_changed(copy, lambda: (copy / "applet.js").write_text("one") or True) is False
    assert apply.copy_changed(copy, lambda: (copy / "applet.js").write_text("two") or True) is True
    assert not apply.copy_changed(copy, lambda: (copy / "applet.js").write_text("three") and False)  # make(): no
    sent = []
    monkeypatch.setattr(apply, "dbus", lambda *a: sent.append(a))
    spice = tmp_path / "0.json"
    spice.write_text(json.dumps({"pinned-apps": {"value": ["a.desktop"]}}))
    monkeypatch.setattr(apply, "spice_file", lambda uuid, inst: spice)
    assert apply.write_setting(("grouped-window-list@cinnamon.org", 0), "pinned-apps", ["a.desktop"]) is False
    assert sent == []
    assert apply.write_setting(("grouped-window-list@cinnamon.org", 0), "pinned-apps", ["b.desktop"]) is True
    assert len(sent) == 1
    monkeypatch.setattr(apply, "SKIP_SAME", False)
    assert not apply.gs_same("org.cinnamon.theme", "name", "caramos-mactahoe-dark")
    assert apply.copy_changed(copy, lambda: True) is True


def test_the_tray_colour_is_waited_for_once(tmp_path, monkeypatch):
    """The tray's text colour (Lotus's V follows it): read after the new theme and stylesheet are on (wait_for_look),
    then known for that theme, stylesheet and bar, so a light/dark switch ends without waiting for Cinnamon."""
    import apply
    monkeypatch.setattr(apply, "SKIP_SAME", True)
    monkeypatch.setattr(apply, "LIVE", True)
    monkeypatch.setattr(apply, "TRAY_COLOURS", tmp_path / "tray-colours.json")
    monkeypatch.setattr(engine, "CSS_OUT", tmp_path / "cinnamon.css")
    engine.CSS_OUT.write_text("/* dark */")
    waited, read = [], []
    wait_for_look = apply.wait_for_look
    monkeypatch.setattr(apply, "wait_for_look", lambda: waited.append(1))
    monkeypatch.setattr(apply, "tray_text_colour", lambda: read.append(1) or "#ffffff")
    look = {"theme": "caramos-mactahoe-dark", "enabled-applets": ["panel1:right:3:systray@cinnamon.org:9"]}
    assert apply.tray_colour_now(look) == "#ffffff" and waited == [1] and read == [1]
    assert apply.tray_colour_now(look) == "#ffffff" and waited == [1] and read == [1]  # known
    engine.CSS_OUT.write_text("/* light */")
    assert apply.tray_colour_now(look) == "#ffffff" and waited == [1, 1]  # another stylesheet: read again
    # The extension's signal: loaded (0), still loading (1), or an older extension without it (-1: the fixed 2 s).
    states = iter([1, 1, 0])
    slept = []
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: next(states))
    monkeypatch.setattr(apply.time, "sleep", lambda s: slept.append(s))
    wait_for_look()
    assert slept == [0.05, 0.05]
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: -1)
    slept.clear()
    wait_for_look()
    assert slept == [2]


def test_xfconf_in_process_answers_as_xfconf_query(monkeypatch):
    """xfce.query() on engine.py's runs: Xfconf's D-Bus API in-process, with xfconf-query's output for what this file
    reads (scalars, arrays), and xfconf-query itself for anything else."""
    import apply
    import xfce
    from gi.repository import GLib
    store = {("xfce4-panel", "/panels"): [1, 2], ("xsettings", "/Net/ThemeName"): "caramos-dark",
             ("xfwm4", "/general/use_compositing"): True, ("x", "/d"): 1.5}
    calls = []

    def call(method, sig, args):
        calls.append((method, args))
        if method == "GetProperty":
            if args not in store:
                raise GLib.Error("no such property")
            return (store[args],)
        if method == "GetAllProperties":
            return ({k[1]: v for k, v in store.items() if k[0] == args[0]},)
        if method == "SetProperty":
            store[args[:2]] = args[2].unpack()
        if method == "ResetProperty":
            store.pop(args[:2], None)
        return ()
    monkeypatch.setattr(xfce, "xfconf_call", call)
    monkeypatch.setattr(xfce, "xfconf_known", lambda channel: None)  # each read asked (the panel's channel)
    monkeypatch.setattr(apply, "SKIP_SAME", True)
    assert xfce.get("xfce4-panel", "/panels") == ["1", "2"]
    assert xfce.get("xsettings", "/Net/ThemeName") == "caramos-dark"
    assert xfce.get("xfwm4", "/general/use_compositing") == "true"
    assert xfce.get("xfwm4", "/nothing") is None
    xfce.put("xfce4-panel", "/panels", "int", [1, 2, 3])
    assert store[("xfce4-panel", "/panels")] == [1, 2, 3]
    xfce.put("xsettings", "/Gtk/OverlayScrolling", "bool", False)
    assert store[("xsettings", "/Gtk/OverlayScrolling")] is False
    xfce.reset("xsettings", "/Gtk/OverlayScrolling")
    assert ("xsettings", "/Gtk/OverlayScrolling") not in store
    assert xfce.props("xfce4-panel") == ["/panels"]
    assert xfce.query_dbus(("-c", "x", "-p", "/d")) is None  # a double: xfconf-query prints it
    assert xfce.query_dbus(("-c", "xfce4-panel", "-l", "-v")) is None  # another form


def test_xfconf_values_already_so_are_not_written_again(monkeypatch):
    """engine.py's runs: each channel read once (GetAllProperties); a value already so (type included) is not written
    again, a reset of nothing sends nothing, reads cost no round trip. xfce4-panel's channel is asked each time: the
    panel writes its own values when it starts again."""
    import apply
    import xfce
    from gi.repository import GLib
    V = GLib.Variant
    store = {("xsettings", "/Net/ThemeName"): V("s", "caramos-dark"), ("xsettings", "/Gtk/OverlayScrolling"): V("b", True),
             ("xfwm4", "/general/frame_opacity"): V("i", 100),
             ("xfce4-panel", "/panels"): V("av", [V("i", 1), V("i", 2)])}
    calls = []

    def call(method, sig, args, raw=False):
        calls.append((method, args[:2]))
        if method == "GetAllProperties":
            assert raw
            return V("(a{sv})", ({k[1]: v for k, v in store.items() if k[0] == args[0]},))
        if method == "GetProperty":
            return (store[args].unpack(),)
        if method == "SetProperty":
            store[args[:2]] = args[2]
        if method == "ResetProperty":
            store.pop(args[:2], None)
        return ()
    monkeypatch.setattr(xfce, "xfconf_call", call)
    monkeypatch.setattr(xfce, "XFCONF_KNOWN", {})
    monkeypatch.setattr(apply, "SKIP_SAME", True)
    xfce.put("xsettings", "/Net/ThemeName", "string", "caramos-dark")
    xfce.put("xsettings", "/Gtk/OverlayScrolling", "bool", True)
    xfce.put("xfwm4", "/general/frame_opacity", "int", 100)
    assert [c[0] for c in calls] == ["GetAllProperties", "GetAllProperties"]  # one read per channel, no write
    xfce.put("xsettings", "/Net/ThemeName", "string", "caramos-light")
    assert calls[-1] == ("SetProperty", ("xsettings", "/Net/ThemeName"))
    assert xfce.get("xsettings", "/Net/ThemeName") == "caramos-light" and calls[-1][0] == "SetProperty"
    xfce.put("xfwm4", "/general/frame_opacity", "uint", 100)  # another type: written
    assert calls[-1] == ("SetProperty", ("xfwm4", "/general/frame_opacity"))
    n = len(calls)
    xfce.reset("xsettings", "/Gtk/Nothing")
    assert len(calls) == n  # nothing to drop
    xfce.reset("xsettings", "/Gtk", recursive=True)
    assert calls[-1] == ("ResetProperty", ("xsettings", "/Gtk")) and xfce.get("xsettings", "/Gtk/OverlayScrolling") is None
    xfce.put("xfce4-panel", "/panels", "int", [1, 2])
    assert calls[-1] == ("SetProperty", ("xfce4-panel", "/panels"))  # the panel's channel: always written


def test_a_light_dark_switch_loads_the_stylesheet_once(tmp_path, monkeypatch):
    """engine.run(css_late), the light/dark switch: the look's stylesheet is written right after Cinnamon's theme, so
    the extension loads it once with the new theme (each load restyles the whole shell); written all the same when
    apply() stops before. nemo-desktop starts again only when what it reads at start changed."""
    import apply
    order = []
    monkeypatch.setattr(apply, "gset", lambda s, k, v: order.append(f"{s} {k}"))
    apply.BEFORE_THEMES = lambda: order.append("css")
    text = (LOOK / "apply.py").read_text(encoding="utf-8")
    body = text[text.index("def apply(look):"):]
    assert body.index('gset("org.cinnamon.theme", "name"') < body.index("if BEFORE_THEMES:") < body.index(
        'gset("org.cinnamon.desktop.wm.preferences", "theme"')
    assert body.index("if nemo_due:") > body.index('gset("org.cinnamon.theme", "name"')
    assert "desktop_files() == desktop_before and nemo_desktop_running()" in body
    apply.BEFORE_THEMES = None
    eng = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert "partial=True, css_late=True)" in eng[eng.index("def switch_variant"):eng.index("def apply_look")]
    run_body = eng[eng.index("def run(chosen"):]
    assert "apply.BEFORE_THEMES = lambda: write_css(css)" in run_body
    assert "finally:\n                if apply.BEFORE_THEMES:" in run_body
    monkeypatch.setattr(apply, "USER_GTK", tmp_path / "gtk.css")
    monkeypatch.setattr(apply, "desktop_zooms", lambda: {})
    before = apply.desktop_files()
    assert apply.desktop_files() == before
    (tmp_path / "gtk.css").write_text("x")
    assert apply.desktop_files() != before


def test_fcitx5_starts_again_only_once_cinnamon_is_quiet(monkeypatch):
    """The V docks again only once Cinnamon answers at once again (it ended once when fcitx5 started again while it
    restyled for the new theme): four quick answers in a row, a slow one starts the count again, at most 20 s."""
    import apply
    monkeypatch.setattr(apply, "LIVE", True)
    monkeypatch.setattr(apply, "SKIP_SAME", True)
    clock = [0.0]
    answers = iter([1.0, 0.01, 0.01, 2.0, 0.01, 0.01, 0.01, 0.01, 5.0])
    asked = []

    def eval_(js):
        asked.append(js)
        clock[0] += next(answers)
    monkeypatch.setattr(apply, "cinnamon_eval", eval_)
    monkeypatch.setattr(apply.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(apply.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    apply.wait_cinnamon_idle()
    assert len(asked) == 8
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: (_ for _ in ()).throw(RuntimeError("no Cinnamon")))
    apply.wait_cinnamon_idle()  # Xfce: nothing to wait for
    monkeypatch.setattr(apply, "SKIP_SAME", False)
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: asked.append(js))
    apply.wait_cinnamon_idle()
    assert len(asked) == 8  # apply.py on its own: as before


def test_light_and_dark_keep_the_docks_colours():
    """docklike reads its colours only when it starts, so a colour of its own for light and for dark restarted
    xfce4-panel at every light/dark switch (1.3 s on the test machine): its marks are halfway between the two."""
    import xfce
    assert engine.dock_colour({"light": {"A": "#2b6a44"}, "dark": {"A": "#327a50"}}, "dark", "A") == "#2f724a"
    assert engine.dock_colour({"light": {"A": "#2b6a44"}, "dark": {"A": "#327a50"}}, "light", "A") == "#2f724a"
    rgba = {"light": {"A": "rgba(60, 60, 67, 0.70)"}, "dark": {"A": "rgba(235, 235, 245, 0.62)"}}
    assert engine.dock_colour(rgba, "dark", "A") == "rgba(235, 235, 245, 0.62)"  # not #rrggbb: the variant's own
    for pid in ("caramos", "caramos-dark", "win-light", "mac-dark", "unity-light"):
        p = engine.load_preset(pid)
        docks = []
        for variant in ("light", "dark"):
            sel = engine.resolve(MODS, p["modules"], variant)
            dock = engine.xfce_look(MODS, sel, variant, {"wallpapers": {}}, "", None)["dock"]
            docks.append({k: v for k, v in xfce.docklike_values(dock).items() if "Color" in k})
        assert docks[0] == docks[1], pid  # what docklike's rc gets (#rrggbb only)


def test_nemo_desktop_starts_again_only_for_its_own_rules():
    """A light/dark switch keeping the wallpaper (so the colour of the desktop's labels) does not start nemo-desktop
    again: the rules only Control Center's widgets match change with light and dark, the desktop's do not."""
    import apply
    mods = engine.load_modules()
    for pid in ("caramos", "caramos-classic", "mac-light", "win-dark"):
        p = engine.load_preset(pid)
        css = {}
        for v in ("light", "dark"):
            sel = engine.for_mode(engine.resolve(mods, p["modules"], v), v)
            css[v] = apply.desktop_css(engine.compose(mods, sel, v, build=False, labels="light")[1])
        assert css["light"] == css["dark"], pid
        sel = engine.for_mode(engine.resolve(mods, p["modules"], "light"), "light")
        tones = [apply.desktop_css(engine.compose(mods, sel, "light", build=False, labels=t)[1]) for t in ("light", "dark")]
        assert tones[0] == tones[1], pid  # white over any picture since 19/12 (as macOS): no start again
    assert apply.desktop_css("/* a, b */ .caramos-cc-card, .dark .caramos-cc-x { color: red; } label { color: blue; }"
                             ).strip() == "label { color: blue; }"
    assert apply.desktop_css(".caramos-cc-card, label { color: red; }") == ".caramos-cc-card, label { color: red; }"
    assert apply.desktop_css(None) is None


def test_the_lock_screen_follows_the_clock(tmp_path, monkeypatch):
    """Đồng hồ: Cinnamon's lock screen (cinnamon-screensaver) like the bar's clock, in Vietnamese, still, hidden, with a
    message; each setting only while picked, the account's own back after (follow_setting)."""
    import apply
    import words
    monkeypatch.setattr(words, "TIME_LANG", "vi")
    clock = {"use": "clock", "format": "caramos", "hours": "24", "seconds": False, "lock_clock": "system",
             "lock_still": False, "lock_message": ""}
    assert engine.lock_screen_look({"clock": clock}) == {}
    keys = engine.lock_screen_look({"clock": {**clock, "lock_clock": "bar", "hours": "12", "seconds": True}})["lock"]
    assert keys == {"show-clock": "true", "use-custom-format": "true", "time-format": "'%-I:%M:%S %p'",
                    "date-format": "'%A, %-d tháng %-m'"}
    assert engine.lock_screen_look({"clock": {**clock, "lock_clock": "bar"}})["lock"]["time-format"] == "'%H:%M'"
    assert engine.lock_screen_look({"clock": {**clock, "lock_clock": "hide", "lock_still": True}}) == \
        {"lock": {"show-clock": "false"}}  # nothing to hold still
    msg = engine.lock_screen_look({"clock": {**clock, "lock_still": True, "lock_message": "Gọi 0912 'Lan' <3"}})
    assert msg == {"lock": {"floating-widgets": "false", "default-message": "\"Gọi 0912 'Lan' <3\""}}
    monkeypatch.setattr(words, "TIME_LANG", "en")
    assert engine.lock_screen_look({"clock": {**clock, "lock_clock": "bar"}})["lock"]["date-format"] == "'%A, %B %-e'"
    # The message: one line, at most 80, empty is "none"; the schema the same.
    o = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "lock_message")
    sel = engine.resolve(MODS, {"clock": {"use": "clock", "lock_message": "  "}}, "light")
    assert sel["clock"]["lock_message"] == "" and o["empty"] and o["max"] == 80
    assert engine.resolve(MODS, {"clock": {"use": "clock", "lock_message": "a\nb"}}, "light")["clock"]["lock_message"] == ""
    # apply: written while picked, the account's own back after.
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    store = {"show-clock": "true", "use-custom-format": "false", "time-format": "'%H:%M'",
             "date-format": "'%A %B %-e'", "floating-widgets": "true", "default-message": "''"}
    monkeypatch.setattr(apply, "run", lambda *a: store[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda schema, key, v: store.__setitem__(key, v))
    before = dict(store)
    apply.set_lock_screen({"lock": {"show-clock": "false", "default-message": "'Gọi 0912'"}})
    assert store["show-clock"] == "false" and store["default-message"] == "'Gọi 0912'"
    apply.set_lock_screen({})
    assert store == before


def test_the_set_command_empties_a_text_that_may_be_empty(looks):
    """engine.py set clock.lock_message= (nothing after "="): the lock screen message goes back to none. The command
    line refused an empty value although the option takes one ("empty": true)."""
    ran, _ = looks
    engine.ACTIVE.parent.mkdir(parents=True, exist_ok=True)
    engine.ACTIVE.write_text(json.dumps(active_look("mac-light")))
    engine.commands(["set", "clock.lock_message=Gọi 0912"])
    assert ran[-1]["modules"]["clock"]["lock_message"] == "Gọi 0912"
    engine.ACTIVE.write_text(json.dumps(ran[-1]))
    engine.commands(["set", "clock.lock_message="])
    assert ran[-1]["modules"]["clock"]["lock_message"] == ""
    with pytest.raises(SystemExit) as e:
        engine.commands(["set", "clock.custom="])  # no "empty" flag: still refused
    assert e.value.code == engine.NO_SUCH_OPTION


def test_an_empty_text_is_a_value_only_with_the_empty_flag(tmp_path, monkeypatch):
    """"empty": true (Lời nhắn trên màn hình khoá): an empty value comes through clean() as "" and gives the account's
    own message back on apply; a text option without the flag still refuses it (its default instead)."""
    import apply
    msg = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "lock_message")
    custom = next(o for o in MODS["clock"]["clock"]["options"] if o["key"] == "custom")
    assert msg.get("empty") and not custom.get("empty")
    for value in ("", "   "):
        assert engine.clean(msg, value, "light") == ""
        assert engine.clean(custom, value, "light") == custom["default"]
    assert engine.clean(msg, "Gọi 0912", "light") == "Gọi 0912"
    assert engine.clean(msg, "x" * 81, "light") == "" and engine.clean(custom, "%H" * 30, "light") == custom["default"]
    assert engine.clean(msg, "a\tb", "light") == ""  # one line, no control characters
    # Through a look: picked, then emptied: written, then the account's own back.
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "look-set.json")
    store = {k: "''" if k == "default-message" else "x" for k in apply.LOCK_KEYS}
    monkeypatch.setattr(apply, "run", lambda *a: store[a[-1]])
    monkeypatch.setattr(apply, "gset", lambda schema, key, v: store.__setitem__(key, v))
    for value, want in (("Gọi 0912", "'Gọi 0912'"), ("", "''")):
        sel = engine.resolve(MODS, {"clock": {"use": "clock", "lock_message": value}}, "light")
        assert sel["clock"]["lock_message"] == value
        apply.set_lock_screen(engine.lock_screen_look(sel))
        assert store["default-message"] == want


def test_the_launcher_reads_its_options_at_each_opening():
    """Owner (17/12): "Chỗ mở: Giữa màn hình" and "Kiểu: Danh sách" picked for "Bảng ứng dụng CaramOS" did nothing: a look
    that changes only these options leaves the menu applet as it was, and launcher.js read them once, when it was made.
    It reads them in _ready() at each opening now (as launchpad.js and winstart.js do), and a change builds the bubble
    again (the options are part of _where). Seen on caram1.5.4: place, view and size follow engine.py set at once."""
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    ready = js[js.index("    _ready() {"):js.index("    get isOpen()")]
    assert "this.o = readOptions();" in ready and "JSON.stringify(this.o)" in ready
    assert ready.index("this.o = readOptions();") < ready.index("this._build(mon, barH)")


def test_the_start_button_has_a_place_of_its_own():
    """Owner (17/12): the Start button moved only with the apps ("Nút Start và ứng dụng"). "Chỗ nút Start" puts it
    beside the apps, or alone in the left or the right corner, wherever the apps are."""
    def lay(use, **taskbar):
        modules = json.loads(json.dumps(engine.load_preset("win-dark")["modules"]))
        modules["taskbar"] = {"use": use, **taskbar}
        sel = engine.resolve(MODS, modules, "dark")
        return {m["slot"]: z for _, m, _, z in engine.bars(MODS, sel)}["taskbar"]
    assert lay("bar")["center"][:2] == ["start", "tasks"]            # the default keeps the old bar
    for align in ("center", "left"):
        z = lay("bar", align=align, start_place="left")
        assert z["left"][0] == "start" and "start" not in z["center"], align
        z = lay("bar", align=align, start_place="right")
        # in blocks Start is a block of its own: before the tray in the right corner (accepted in the design)
        assert z["right"][0] == "start" and z["right"][-1] == "show-desktop" and z["right"].count("start") == 1, align
    assert lay("islands")["left"] == ["start"]                      # its default: the left corner, as before
    z = lay("islands", start_place="apps")
    assert z["center"][:2] == ["start", "tasks"] and "start" not in z["left"]
    z = lay("dock", start_place="right")
    assert z["right"][0] == "start" and "start" not in z["left"]
    z = lay("blocks", start_place="right", apps_place="left")  # the blocks' own words
    assert z["right"][0] == "start" and z["left"] == ["today", "tasks"]  # today at the left, as the bar has it


def test_the_windows_11_start_searches_with_the_app_center():
    """Owner (17/12): typing "anydesk" in the Windows 11 Start offered nothing to install: only the launcher and
    Launchpad searched with caramosSearch.js. The Windows 11 Start does too, with "Cài thêm từ App Center"."""
    js = (LOOK / "winstart.js").read_text(encoding="utf-8")
    assert "require('./caramosSearch')" in js and "caramosSearch.appCenterApps(q, " in js
    assert "caramosSearch.rank(q, " in js and "caramosSearch.appCenterTitle(more)" in js


def test_a_floating_bar_fully_see_through_leaves_no_line_or_shadow():
    """Owner (17/12) wants only the icons floating: the floating Dải liền and the shelf at 100 % drew their hairline
    and shadow (bar.svg, strip.svg) with nothing inside them."""
    for path, extra in (("bar/bar.svg.in", {}), ("shelf/strip.svg.in", {"border": "hairline"})):
        text = (LOOK / "modules/taskbar" / path).read_text(encoding="utf-8")
        assert "0 if transparency >= 100 else 0.10" in text, path
        assert "'none' if transparency >= 100 else LINE" in text, path
    dock = (LOOK / "modules/taskbar/dock/dock.svg.in").read_text(encoding="utf-8")
    assert "0 if transparency >= 100 else 0.6" in dock


def test_the_icon_size_grows_the_tray_too():
    """Owner (17/12, the Hyprland-like look: no apps on the bar): "Cỡ biểu tượng" made nothing bigger, the tray's
    icons stayed at 18/16 px. They grow with it past the default and stay as before at it. Not on the Windows bar,
    whose right corner stays 16 px (test_the_windows_right_corner_stays_as_it_was)."""
    for mid, at_default in (("islands", (18, 16)), ("shelf", (18, 18))):
        z = MODS["taskbar"][mid]["panel"]["zones"]
        default = next(o["default"] for o in MODS["taskbar"][mid]["options"] if o["key"] == "icon")
        sizes = engine.panel_expr(z, {"icon": default})
        assert (sizes[2], sizes[5]) == at_default, mid
        big = engine.panel_expr(z, {"icon": 40})
        assert big[2] > sizes[2] and big[5] > sizes[5], mid


def test_the_quick_control_center_takes_the_accent_picked():
    """Owner (17/12): red picked in the Control Center, the CaramOS quick settings stayed green, and a slider under the
    pointer showed a grey square. Its green is the accent green's only; the other accents, orange with its class, and
    a colour of one's own (on the tile itself: St ranks an applet's stylesheet under the theme's) colour the tiles."""
    css = (LOOK / "modules/control-center/quick/style.css").read_text(encoding="utf-8")
    assert ".caramos-cc-quick.caramos-cc-accent-green .caramos-cc-grid-row .caramos-cc-simple-tile.caramos-cc-tile-active" in css
    for key, colour in (("red", "#e0353b"), ("orange", "#f59f22"), ("blue", "#3584e4")):
        block = css[css.index(f".caramos-cc-quick.caramos-cc-accent-{key} .caramos-cc-grid-row .caramos-cc-split-tile"):]
        assert f"background-color: {colour};" in block[:400], key
    assert ".caramos-cc-quick .caramos-cc-slider-item:hover" in css
    import apply
    news = "\n".join(new for _old, new in apply.CC_QUICK)
    assert "} else if (key !== 'custom') {" in news and "_caramosPaintTiles" in news and "set_style(" in news


def test_every_menu_finds_apps_only_shown_in_gnome():
    """Owner (17/12): the classic menu finds Terminal, the looks' menus did not. GNOME Terminal says
    OnlyShowIn=GNOME;Unity;, so GAppInfo.should_show() is false on Cinnamon; Cinnamon's own menu lists every app
    without NoDisplay, and so do the launcher, Launchpad and the Windows 11 Start."""
    for name, fn in (("launcher.js", "shown"), ("launchpad.js", "findable"), ("winstart.js", "listed")):
        js = (LOOK / name).read_text(encoding="utf-8")
        assert ".should_show()" not in js, name
        start = js.index(f"function {fn}(")
        body = js[start:js.index("\n}\n", start) + 3]
        if fn == "listed":
            body = js[js.index("function isSetting("):js.index("\n}\n", js.index("function isSetting(")) + 3] + body
        check = body + f"""
const app = (id, nodisplay = false) => ({{get_id: () => id, get_nodisplay: () => nodisplay,
    get_app_info: () => ({{should_show: () => false, get_categories: () => 'GTK;System;TerminalEmulator;'}})}});
console.log(JSON.stringify([{fn}(app('org.gnome.Terminal.desktop')), {fn}(app('x.desktop', true))]));"""
        r = subprocess.run(["node", "-e", check], capture_output=True, text=True)
        assert r.returncode == 0, (name, r.stderr)
        assert json.loads(r.stdout) == [True, False], name


def test_the_control_center_keeps_its_look_when_the_taskbar_moves():
    """Owner (17/12): the taskbar moved from the top to the bottom and the quick settings lost their look (grey on
    grey, thin sliders). Cinnamon's setOrientation sets the popup's classes anew; every copy keeps its caramos-*."""
    import apply
    (old, new), = apply.CC_KEEP_CLASSES
    assert old in new and "startsWith('caramos-')" in new and "_updateStyleClassName" in new
    src = inspect.getsource(apply.cc_copy)
    assert "CC_KEEP_CLASSES + (" in src


def test_a_hover_in_the_islands_is_a_soft_round_glow():
    """Owner (17/12): the clock under the pointer showed a grey square in its island; every hover is a soft glow."""
    css = (LOOK / "modules/taskbar/islands/style.css").read_text(encoding="utf-8")
    block = css[css.index(".panel-@{ position }@ .panelCenter .applet-box:hover,"):]
    rule = block[:block.index("}\n") + 2]
    assert "border-radius: 999px;" in rule and "0.08" in rule and "0.06" in rule


def test_every_hover_is_a_soft_glow():
    """Owner (17/12): "mọi cử chỉ hover chỉ là sáng nhẹ lên thôi". The applets' menu lines glow 8 % white (6 % black
    on light) in a round box, and an islands pill under the pointer is a shade lighter, not just more opaque."""
    for v, glow in (("dark", "rgba(255, 255, 255, 0.08)"), ("light", "rgba(0, 0, 0, 0.06)")):
        css, _x = bar_css({}, v, "caramos-classic")
        block = css[css.index("every hover a soft glow"):]
        assert ".popup-menu-item:hover" in block and glow in block and "border-radius: 10px;" in block, v
    m = engine.load_modules()["taskbar"]["islands"]
    pill, hover, _margin = engine.pill_tones(m, {"color": "#1e1e2e", "transparency": 6}, "dark")
    assert pill == "rgba(30, 30, 46, 0.94)" and hover == "rgba(48, 48, 63, 1)"


def test_an_island_under_the_pointer_on_xfce_is_a_soft_glow():
    """Owner (17/12): every hover a soft glow, on Xfce too: the island 8 % towards its text, not a fifth darker."""
    for v in VARIANTS:
        _css, xcss = bar_css({}, v, "caramos-classic")
        assert "@define-color caramos_island_hover mix(@caramos_island, @caramos_island_fg, 0.08);" in xcss, v


def test_the_windows_bar_is_its_icons_and_the_space_around_them():
    """Owner (17/12): on the Windows look the icons stayed small (32 px at most); now up to 48 px. Then, the mark under
    an open app was cut off with 40 px icons on a 54 px bar: "không có khái niệm chiều cao taskbar, chỉ có khoảng cách
    từ taskbar đến icon và kích thước icon". The bar is the icons and "Khoảng cách tới biểu tượng" above and below;
    a look saved with the old "Chiều cao" keeps its bar, never with less than 9 px (the mark's room)."""
    mods = engine.load_modules()
    opts = {o["key"]: o for o in mods["taskbar"]["bar"]["options"]}
    assert "height" not in opts and opts["icon"]["max"] == 48 and opts["pad"]["min"] == 9
    assert opts["pad"]["label"]["vi"] == "Khoảng cách tới biểu tượng"
    for chosen, pad, shown in (({"icon": 24}, 12, 48), ({"icon": 40, "pad": 10}, 10, 60), ({"icon": 48, "pad": 16}, 16, 80),
                               ({"icon": 24, "height": 40}, 9, 42), ({"icon": 40, "height": 54}, 9, 58),
                               ({"icon": 24, "height": 56}, 16, 56)):
        sel = engine.resolve(mods, {"taskbar": {"use": "bar", **chosen}}, "dark")
        assert sel["taskbar"]["pad"] == pad and "height" not in sel["taskbar"], chosen
        assert engine.layout(mods, sel)["panels-height"][0] == f"1:{shown}", chosen


def test_the_mark_under_an_open_app_stays_in_its_button():
    """Owner (17/12, a picture): the line under the app in use was cut off under the bar. The taskbar's copy makes its
    buttons as tall as the look says (-caramos-tile), and the drawings of its marks (h-f, h-r…) are that tall, the
    mark inside them."""
    import apply
    assert "get_length('-caramos-tile')" in apply.GWL_HEIGHT
    for icon in (16, 24, 32, 40, 48):
        for pad in (9, 12, 16):
            for indicator in ("pill", "dot", "arrow"):
                sel = engine.resolve(MODS, {"taskbar": {"use": "blocks", "apps_icon": icon, "pad": pad,
                                                        "apps_indicator": indicator}}, "dark")
                css = engine.compose(MODS, sel, "dark", build=False)[0]
                tile = icon + 2 * pad - 9
                assert f"-caramos-tile: {tile}px;" in css
                env = blocks_svg_env(sel, "dark")
                for name in ("f", "r", "fh", "rh"):
                    svg = ET.fromstring(engine.render(
                        (ROOT / f"look/modules/taskbar/blocks/h-{name}.svg.in").read_text(encoding="utf-8"), env, name))
                    assert svg.get("height") == str(tile)
                    for shape in svg:
                        if shape.tag.endswith("rect") and shape.get("height") == "3":  # the pill
                            assert 0 <= float(shape.get("y")) and float(shape.get("y")) + 3 <= tile
                        if shape.tag.endswith("circle"):
                            assert float(shape.get("cy")) + float(shape.get("r")) <= tile
                        if shape.tag.endswith("path"):
                            ys = [float(v) for v in re.findall(r"[ML][\d.]+ ([\d.]+)", shape.get("d"))]
                            assert ys and max(ys) <= tile, (icon, pad, indicator)


def test_the_windows_right_corner_stays_as_it_was():
    """Owner (17/12): grown with the icons, the right corner's own pictures (Lotus's V nearly fills its box,
    Flameshot's flame two thirds of it, Wi-Fi sits lower than the speaker) showed 6-8 px apart: "mỗi cái 1 size".
    Picked "Cố định như trước": on the Windows bar only the apps and the Start button grow; the tray, the Control
    Center's status and the symbolic ones stay 16 px, the words their own size."""
    mods = engine.load_modules()
    for icon in (24, 32, 40, 48):
        sel = engine.resolve(mods, {"taskbar": {"use": "bar", "icon": icon}}, "dark")
        z = engine.layout(mods, sel)["zones"][0]  # (panel, full-colour left, middle, right, symbolic left…)
        assert (z[2], z[3], z[6]) == (icon, 16, 16), icon
        assert engine.status_icons_css(mods, sel) == "", icon


def test_the_start_button_among_the_apps_is_as_big_as_they_are():
    """Owner (17/12): "lệch size ở giữa". On the Windows look the Start button sits with the apps; it takes their
    "Cỡ biểu tượng" and not its own "Cỡ" (24 px). Elsewhere (macOS: its own place at the left) its own size stays."""
    import apply
    orig = {"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "gs": {f"{s} {k}": "'x'" for s, k in apply.GS}}
    p = engine.load_preset("win-dark")
    for icon in (24, 40, 48):
        mods = {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "apps_icon": icon}}
        sel = engine.resolve(MODS, mods, "dark")
        assert engine.build_look(MODS, sel, "dark", orig, None)["menu"]["menu-icon-size"] == icon
    sel = engine.resolve(MODS, {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "start_place": "left"}}, "dark")
    assert engine.build_look(MODS, sel, "dark", orig, None)["menu"]["menu-icon-size"] == 24


def test_a_task_button_is_never_taller_than_the_bar():
    """Owner (17/12): on the Windows look with 40 px icons the icons sat low. The taskbar's buttons were the icon and
    14 px tall (54 px), and with the bar CSS's 4 px above and below taller than the 52 px bar. Now no taller than the
    bar less 8 px, never less than the icon."""
    import apply
    check = f"""
const global = {{ui_scale: 1}};
const run = (iconSize, panelHeight, tile) => {{ const self = {{actor: {{connect: () => 1}}, iconSize,
  state: {{appletActor: {{get_theme_node: () => ({{get_length: (name) => name === '-caramos-tile' ? tile : 0}})}}}}}};
  (function () {{ {apply.GWL_HEIGHT.replace('this.', 'self.')} }})(); return self.actor.height; }};
console.log(JSON.stringify([run(24, 48, 0), run(40, 52, 0), run(48, 60, 0), run(60, 52, 0), run(40, 58, 49)]));"""
    check = check.replace("this.", "self.")
    r = subprocess.run(["node", "-e", check], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    # Without the look's -caramos-tile (another look's CSS), as before; with it, its height.
    assert json.loads(r.stdout) == [38, 43, 51, 60, 49]


def test_the_islands_draw_no_empty_island_when_the_top_bar_took_its_items():
    """Owner (17/12, the Hyprland-like islands with "Thanh trên" on): the bottom bar showed one long empty pill. The
    top bar took the clock, the tray and the Control Center; the clock's island in the middle stayed, with nothing
    in it. An island is drawn only round what the bar holds (block.css, once for each zone that holds a block)."""
    taskbar = {"use": "islands", "clock_place": "center", "tasks": False, "workspaces_place": "left"}
    alone = engine.resolve(MODS, {"taskbar": taskbar, "topbar": {"use": "none"}}, "dark")
    css = engine.compose(MODS, alone, "dark", build=False)[0]
    assert re.findall(r"--- (\w+): \w+ \(block\.css\)", css) == ["Left", "Center", "Right"]
    both = engine.resolve(MODS, {"taskbar": taskbar, "topbar": {"use": "menubar", "tray_here": True}}, "dark")
    lay = {m["slot"]: z for _s, m, _o, z in engine.bars(MODS, both)}
    assert lay["taskbar"]["center"] == [] and "clock" in sum(lay["topbar"].values(), [])
    assert lay["taskbar"]["right"] == ["show-desktop"]
    css = engine.compose(MODS, both, "dark", build=False)[0]
    assert re.findall(r"--- (\w+): \w+ \(block\.css\)", css) == ["Left"]  # the workspaces' island only


def test_the_app_has_the_caramos_apps_icon():
    """Owner (17/12): every CaramOS app one kind of icon (VN-Linux-Family/CaramOS#224): CaramOS Looks is the shirt on
    the indigo plate, caramos-customize (caramos-ota), in its window, its notices and its menu entry."""
    import customize
    assert customize.ICON == "caramos-customize"
    for f in ("customize.py", "engine.py", "motion.py"):
        assert "preferences-desktop-theme" not in (LOOK / f).read_text(encoding="utf-8"), f
    # Its window's WM_CLASS is caramos-customize, as its menu entry: Xfce's top bar named it "customize.py" and the
    # taskbars could not match the window to caramos-customize.desktop (VM, 18/12).
    from gi.repository import GLib
    assert GLib.get_prgname() == "caramos-customize"


def test_a_change_applies_by_itself_and_what_came_while_applying_follows():
    """Owner (17/12): every change had to be applied, it took a while, and what was dragged while it applied was not
    taken. As the settings of Windows, macOS and GNOME: a change applies by itself a moment after the last one; one
    made while it applies is still to apply when it ends, and applies right after (the newest of them)."""
    import customize
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 400 <= customize.AUTO_APPLY_MS <= 1500
    changed = src[src.index("    def _changed(self):"):src.index("    def _needs_apply(self):")]
    assert "self._schedule_auto()" in changed and "download.wanted(self.mods, self._sel())" in changed
    assert "if self.applying:  # the change waits" in changed
    done = src[src.index("    def _apply(self, _btn):"):src.index("    def _run_engine(")]
    assert "self.dirty = self._needs_apply()" in done and "self.dirty = False" not in done
    assert "self._schedule_auto()" in done


def test_today_and_the_clock_are_one_page():
    """Owner (17/12): "cái chỗ hôm nay và đồng hồ đưa vào với nhau": one page, Ngày giờ, the clock then Hôm nay;
    --page today opens it."""
    import customize
    assert "today" not in customize.PAGE_ORDER and customize.PAGE_SLOTS["clock"] == ["clock", "today"]
    assert customize.PAGE_TITLES["clock"] == "Ngày giờ"
    if not customize.XFCE:
        assert customize.page_slots("clock") == ["clock", "today"]


def test_libadwaita_apps_take_the_window_buttons_of_the_macos_and_windows_looks(tmp_path, monkeypatch):
    """Owner (17/12), on the macOS look: App Center's buttons were still libadwaita's grey circles. libadwaita apps
    read no GTK theme, only ~/.config/gtk-4.0/gtk.css: the theme's window button rules go there, their pictures by
    full path; CaramOS's own look leaves the apps as they are, and a file of the user's own stays."""
    import apply
    import engine
    import frames
    theme = tmp_path / "themes" / "t-dark" / "gtk-4.0"
    theme.mkdir(parents=True)
    (theme / "gtk.css").write_text(
        "/* x { } */\nwindow { color: red; }\n"
        "headerbar windowcontrols button.close {\n  background-image: -gtk-scaled(url(\"windows-assets/c.png\"), "
        "url(\"windows-assets/c@2.png\"));\n}\n@media (prefers-color-scheme: dark) { }\n"
        "headerbar windowcontrols { border-spacing: 6px; }\n")
    monkeypatch.setattr(frames, "BASES", [tmp_path / "themes"])
    css = apply.app_buttons_css("t-dark")
    assert "window { color" not in css and "border-spacing: 6px" in css
    assert f'url("{(theme / "windows-assets/c.png").as_uri()}")' in css and 'url("windows-assets' not in css
    assert apply.app_buttons_css("none-such") is None

    monkeypatch.setattr(apply, "USER_GTK4", tmp_path / "gtk-4.0" / "gtk.css")
    apply.user_gtk4("t-dark")
    assert apply.USER_GTK4.read_text().startswith(apply.MARK) and "button.close" in apply.USER_GTK4.read_text()
    apply.user_gtk4(None)
    assert not apply.USER_GTK4.exists()
    apply.USER_GTK4.parent.mkdir(exist_ok=True)
    apply.USER_GTK4.write_text("/* mine */")
    apply.user_gtk4("t-dark")
    assert apply.USER_GTK4.read_text() == "/* mine */"

    mods = engine.load_modules()
    for use, want in (("mactahoe", "caramos-mactahoe-dark"), ("fluent", "caramos-fluent-round-dark"), ("caramos", None)):
        assert engine.app_buttons(mods, {"windows": {"use": use}}, "dark") == want


def test_a_page_drawn_again_keeps_its_scroll_and_its_open_folds():
    """Owner (17/12): once a change applied, the page came back at its top with "Nâng cao" folded; they scrolled down
    and opened it again each time. Drawn again (the same page), it keeps where it was scrolled to and its open folds;
    another page opens at its top."""
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    page = src[src.index("    def _on_page(self, box, row):"):src.index("    @staticmethod\n    def _widen(page):")]
    assert 'state = self._page_state() if row.key == getattr(self, "current", None) else None' in page
    assert "self._keep_state(page, state)" in page
    keep = src[src.index("    def _keep_state(self, page, state):"):src.index("    def _on_page(self, box, row):")]
    assert "e.set_expanded(was)" in keep and "adj.set_value(" in keep
def test_the_docks_right_corner_stays_small_whatever_its_icons():
    """Owner (17/12, Dock without a top bar): "nát bét", the tray's V 48 px, Wi-Fi, sound and battery as big as the
    dock's 60 px icons, the per cent and date in big letters, the clock small. The corner the tray, the status and the
    clock take at the dock's end stays the top bar's size (18/16 px), as the Windows bar's; the apps keep "Cỡ biểu
    tượng"."""
    z = MODS["taskbar"]["dock"]["panel"]["zones"]
    for icon in (40, 60, 80):
        sizes = engine.panel_expr(z, {"icon": icon})
        assert sizes[1] == icon and (sizes[2], sizes[5]) == (18, 16)
    sel = engine.resolve(MODS, {**engine.load_preset("mac-dark")["modules"], "topbar": {"use": "none"}}, "dark")
    assert "font-size" not in engine.status_icons_css(MODS, sel)

def test_the_wallpaper_page_offers_the_systems_pictures_each_in_its_mode(tmp_path, monkeypatch):
    """Owner (17/12): "không map với hình nền của os, mất 5 hình của caramos, mất bộ hình nền việt nam mỗi ngày", and
    "sao trong hình tối lại có cả những hình sáng và bên sáng cũng vậy". The looks' pictures and CaramOS's own five have
    a tone, the page offers each in its mode only; "Việt Nam mỗi ngày" is today's photo each time the look applies."""
    assert engine.picture_tone("Sóng sáng.jpg") == "light" and engine.picture_tone("Sóng tối.jpg") == "dark"
    assert engine.picture_tone("Hoa khế to 1.jpg") == "light" and engine.picture_tone("Cánh hoa.jpg") is None
    assert engine.picture_tone("/usr/share/backgrounds/caramos/02-indigo-night-2k.jpg") == "dark"
    assert engine.picture_tone("/usr/share/backgrounds/caramos/03-sage-mist-2k.jpg") == "light"
    assert [t for _n, t in engine.OS_WALLPAPERS].count("dark") == 2
    monkeypatch.setattr(engine, "DAILY_DIR", tmp_path)
    sel = {"wallpaper": {"file": engine.DAILY, "dark_file": ""}}
    assert engine.for_mode(sel, "light")["wallpaper"]["file"] == "caramos"  # none came yet: CaramOS's own
    for name in ("2026-12-16 Hạ Long.jpg", "2026-12-17 Cao Bằng.jpg", ".2026-12-18 half.jpg"):
        (tmp_path / name).write_bytes(b"")
    assert engine.for_mode(sel, "dark")["wallpaper"]["file"] == str(tmp_path / "2026-12-17 Cao Bằng.jpg")
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert all(f'"{name}": tr(' in src for name, _t in engine.OS_WALLPAPERS)
    assert 'want = "dark" if o["key"] == "dark_file" or self.state["variant"] == "dark" else "light"' in src


# ---------------------------------------------------------------- the taskbar in blocks (17/12)
# docs/superpowers/specs/2026-12-17-taskbar-blocks-design.md. Owner (17/12): "đừng chọn kiểu kệ nữa tất cả là module
# mà… mỗi cái là 1 cục riêng, mỗi cái cài như nhau thôi". The layouts before it (bars() at 3c6e740: every preset in
# light and dark, the look files in tests/data/looks, a seeded grid of the five styles' layout options with and
# without the top bar) are in tests/data/layouts-3c6e740.json (made with the engine of 3c6e740).

BEFORE = json.loads((ROOT / "tests" / "data" / "layouts-3c6e740.json").read_text(encoding="utf-8"))
OLD_LOOKS = ROOT / "tests" / "data" / "looks"


def blocks_bars(chosen, variant):
    sel = engine.resolve(MODS, engine.blocks_look(MODS, chosen), variant)
    assert sel["taskbar"]["use"] == "blocks"
    return [[side, m["slot"], {z: lay[z] for z in ("left", "center", "right")}] for side, m, _o, lay in
            engine.bars(MODS, sel)]


def accepted(bars, use):
    """The layout before, with the two differences the design accepts (section 1): Start in the right corner stands
    before the tray (it stood last, before the show-desktop corner), and Unity's trash is at the end of the apps after
    a line (it was with the tray)."""
    out = json.loads(json.dumps(bars))
    for _side, slot, lay in out:
        if slot != "taskbar":
            continue
        right = lay["right"]
        if "start" in right:
            n = right.index("start")
            moved = right[n:n + 2] if right[n + 1:n + 2] == ["workspaces"] else right[n:n + 1]
            del right[n:n + len(moved)]
            right[:0] = moved
        if use == "unity" and "launchers" in right:
            right.remove("launchers")
            lay["left"] += (["separator"] if "tasks" in lay["left"] else []) + ["launchers"]
    return out


@pytest.mark.parametrize("key", sorted(BEFORE["presets"]))
def test_every_preset_keeps_its_layout_in_blocks(key):
    pid, variant = key.split("/")
    chosen = engine.load_preset(pid)["modules"]
    style = engine.legacy_sel(MODS, engine.resolve(MODS, chosen, variant), variant)["taskbar"]["use"]  # made of
    assert blocks_bars(chosen, variant) == accepted(BEFORE["presets"][key], style)


@pytest.mark.parametrize("name", sorted(BEFORE["files"]))
def test_an_old_look_file_keeps_its_layout_in_blocks(name):
    look, dropped = engine.read_look_json((OLD_LOOKS / name).read_bytes(), MODS)
    assert not dropped
    use = json.loads((OLD_LOOKS / name).read_text())["modules"]["taskbar"]["use"]
    assert blocks_bars(look["modules"], look["variant"]) == accepted(BEFORE["files"][name], use)


def test_old_looks_keep_their_layout_in_blocks():
    """600 looks of the five styles, their layout options picked at random (seeded), with and without a top bar that
    takes Start or the tray, "Hôm nay" on or off."""
    assert len(BEFORE["grid"]) == 600
    assert {e["modules"]["taskbar"]["use"] for e in BEFORE["grid"]} == {"bar", "dock", "islands", "shelf", "unity"}
    for e in BEFORE["grid"]:
        assert blocks_bars(e["modules"], "light") == accepted(e["bars"], e["modules"]["taskbar"]["use"]), e["modules"]


def test_the_two_accepted_differences_are_the_only_ones():
    """The comparison above changes the layout before only where Start is in the right corner or Unity has its trash:
    every other look of the data compares as it was."""
    changed = [e for e in BEFORE["grid"] if accepted(e["bars"], e["modules"]["taskbar"]["use"]) != e["bars"]]
    assert changed
    for e in changed:
        tb = [lay for _s, slot, lay in e["bars"] if slot == "taskbar"][0]
        assert "start" in tb["right"] or (e["modules"]["taskbar"]["use"] == "unity" and "launchers" in tb["right"])
    # Start in the right corner: before the tray now.
    lay = blocks_bars({"taskbar": {"use": "dock", "start_place": "right"}, "topbar": {"use": "none"}}, "light")[0][2]
    assert lay["right"][:2] == ["start", "tray"]
    # Unity's trash: at the end of the apps, after a line.
    lay = blocks_bars({"taskbar": {"use": "unity", "trash": True}, "topbar": {"use": "none"}}, "light")[0][2]
    assert lay["left"] == ["start", "tasks", "separator", "launchers"] and "launchers" not in lay["right"]


def test_today_stays_on_only_where_the_old_taskbar_showed_it():
    """Ngày giờ said "Có" with a Dock, the islands, the shelf or Unity, which had no place for it: the look in blocks
    keeps the bar as it was and says so (Hôm nay off). The Windows bar keeps it on."""
    for use in ("dock", "islands", "shelf", "unity"):
        out = engine.blocks_look(MODS, {"taskbar": {"use": use}, "today": {"use": "today", "lunar": False}})
        assert out["today"] == {"use": "none", "lunar": False}
    out = engine.blocks_look(MODS, {"taskbar": {"use": "bar"}, "today": {"use": "today"}})
    assert out["today"] == {"use": "today"} and out["taskbar"]["today_place"] == "left"
    # Dải liền with its apps at the left had it in the tray's corner.
    assert engine.blocks_look(MODS, {"taskbar": {"use": "bar", "align": "left"}})["taskbar"]["today_place"] == "tray"
    # A look already in blocks is left as it is.
    chosen = {"taskbar": {"use": "blocks", "start_place": "right"}, "today": {"use": "today"}}
    assert engine.blocks_look(MODS, chosen) is chosen


def test_today_and_the_show_desktop_corner_have_a_place_whatever_the_blocks():
    """Owner (17/12): "Hôm nay" showed only with Dải liền, the show-desktop corner only with it and the islands, the
    trash only with the Dock and Unity, the workspaces not with these two. In blocks each belongs to a block."""
    base = engine.blocks_from_style(MODS, "dock", {})
    chosen = {"taskbar": {"use": "blocks", **base, "tray_show_desktop": True, "apps_trash": True,
                          "workspaces": "after-start"}, "today": {"use": "today"}, "topbar": {"use": "none"}}
    lay = blocks_bars(chosen, "light")[0][2]
    assert lay["left"] == ["start", "workspaces", "today"]
    assert lay["center"] == ["tasks", "separator", "launchers"]
    assert lay["right"][-1] == "show-desktop"
    chosen["taskbar"]["today_place"] = "tray"
    assert blocks_bars(chosen, "light")[0][2]["right"][0] == "today"


def test_blocks_in_one_zone_stand_in_the_order_start_apps_tray():
    chosen = {"taskbar": {"use": "blocks", "start_place": "right", "apps_place": "right", "tray_place": "right"},
              "topbar": {"use": "none"}, "today": {"use": "none"}}
    lay = blocks_bars(chosen, "light")[0][2]
    assert lay["left"] == lay["center"] == [] and lay["right"][:2] == ["start", "tasks"]
    chosen["taskbar"]["tray_clock"] = "center"
    lay = blocks_bars(chosen, "light")[0][2]
    assert lay["center"] == ["clock"] and "clock" not in lay["right"]


def test_every_block_has_the_same_options():
    """Owner (17/12): "mỗi cái cài như nhau thôi". The colour, transparency, corners, icon size, outline and glass of
    Start, the apps and the tray: the same names, labels and ranges."""
    m = MODS["taskbar"]["blocks"]
    by = {o["key"]: o for o in m["options"]}
    common = ("place", "color", "transparency", "radius", "icon", "border", "border_color", "glass")
    # what Xfce can do may differ by block (the tray's place, Start's corners: "xfce", "xfce_why"; design, section 7)
    own = ("key", "default", "block", "applies", "xfce", "xfce_why", "xfce_grey")
    for part in common:
        first = {k: v for k, v in by[f"start_{part}"].items() if k not in own}
        for b in ("apps", "tray"):
            o = by[f"{b}_{part}"]
            assert {k: v for k, v in o.items() if k not in own} == first, o["key"]
    assert all(o.get("block") in (None, *engine.BLOCKS) for o in m["options"])
    assert m.get("hidden") is True  # not a style among the others: the page in blocks comes with its own PR


def test_a_value_may_differ_in_light_and_dark():
    """A look made from a style keeps the style's own defaults in each half: the Dock's glass, 70 % see-through in
    light, 84 % in dark."""
    tb = engine.blocks_from_style(MODS, "dock", {})
    assert tb["apps_transparency"] == {"light": 70, "dark": 84}
    for variant, want in (("light", 70), ("dark", 84)):
        sel = engine.resolve(MODS, {"taskbar": {"use": "blocks", **tb}}, variant)
        assert sel["taskbar"]["apps_transparency"] == want


def test_a_block_has_no_background_or_round_ends():
    m = MODS["taskbar"]["blocks"]
    by = {o["key"]: o for o in m["options"]}
    assert engine.clean(by["start_color"], "none", "light") == "none"
    assert engine.clean(by["start_color"], "auto", "light") == "auto"
    assert engine.clean(by["tray_radius"], "pill", "light") == "pill"
    assert engine.clean(by["tray_radius"], 40, "light") == 32
    # Not where the option does not offer it.
    assert engine.clean(by["bar_color"], "none", "light") == "auto"
    assert engine.clean(by["bar_radius"], "pill", "light") == 0


def test_a_bar_in_blocks_is_as_high_as_before():
    """The height and the zones' icon sizes of each old style, once in blocks: the panel's height the same, the tray
    18/16 (#227) and the apps' size where they are. Before: the style itself laid out (bars() still knows them)."""
    for use, options in (("dock", {}), ("dock", {"icon": 48, "float": 10}), ("islands", {}), ("islands", {"icon": 40}),
                         ("shelf", {}), ("shelf", {"float": 6}), ("shelf", {"style": "islands"}), ("bar", {}),
                         ("bar", {"icon": 32, "pad": 14, "float": 4}), ("unity", {})):
        new = engine.resolve(MODS, {"taskbar": {"use": use, **options}, "topbar": {"use": "none"}}, "light")
        assert new["taskbar"]["use"] == "blocks"
        m = MODS["taskbar"][use]
        style = {"use": use, **{x["key"]: engine.clean(x, options.get(x["key"]), "light") for x in m["options"]}}
        was, now = engine.layout(MODS, {**new, "taskbar": style}), engine.layout(MODS, new)
        assert now["panels-height"] == was["panels-height"], (use, options)
        apps_zone = 0 if use == "unity" else 1
        assert now["zones"][0][1 + apps_zone] == int(style["icon"]), (use, options)
    dock = engine.resolve(MODS, {"taskbar": {"use": "dock"}, "topbar": {"use": "none"}}, "light")
    assert engine.layout(MODS, dock)["zones"][0][3] == 18 and engine.layout(MODS, dock)["zones"][0][6] == 16
    dock["taskbar"]["tray_icon"] = 24
    assert engine.layout(MODS, dock)["zones"][0][3] == 24 and engine.layout(MODS, dock)["zones"][0][6] == 22
def test_the_review_of_17_12_options_that_do_nothing_grey_out_and_styles_keep_what_was_set():
    """Owner's review (17/12): options that change nothing as the part is now stay live (the frame's colour without a
    frame, the desktop's items without its icons, the Start button's logo when it is hidden, the low battery's level
    without a warning, the clock's own format unless "Tự đặt"); picking another style reset what was set; a change
    made while "Giữ giao diện này?" counts down kept the look without anyone pressing Giữ; a failure said "xem nhật
    ký" with no log to find."""
    for mid, m in MODS["windows"].items():
        by = {o["key"]: o for o in m["options"]}
        assert engine.not_applying(by["frame_color"], {"frame": "theme"}) and \
            not engine.not_applying(by["frame_color"], {"frame": "line"}), mid
    wp = {o["key"]: o for o in MODS["wallpaper"]["picture"]["options"]}
    assert engine.not_applying(wp["desktop_items"], {"icons": False})
    khe = {o["key"]: o for o in MODS["start-button"]["khe"]["options"]}
    assert all(engine.not_applying(khe[k], {"button": "hidden"}) for k in ("icon", "size", "label"))
    st = {o["key"]: o for o in MODS["status"]["caramos"]["options"]}
    assert engine.not_applying(st["battery_low_at"], {"battery_low": "none"})
    ck = {o["key"]: o for o in MODS["clock"]["clock"]["options"]}
    assert engine.not_applying(ck["custom"], {"format": "caramos"})
    a, b = (MODS["cursor"][k] for k in list(MODS["cursor"])[:2])
    size = next(o for o in a["options"] if o["key"] == "size")
    v = next(c["value"] for c in size["choices"] if c["value"] != size["default"])
    assert engine.takes(b, "size", v) and not engine.takes(b, "nothing-like-it", v)
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert "not self.keep_timer and not download.wanted" in src
    assert 'self._failed(tr("Không áp dụng được"), _err)' in src and "xem nhật ký\")))" not in src.replace(
        "Không làm được, xem nhật ký", "").replace("Không đổi được hiệu ứng chuyển động, xem nhật ký", "")


def test_quick_picks_fill_the_whole_taskbar_and_name_it_only_when_exact():
    """Thanh tác vụ theo khối, phần 3 (design, section 5): Chọn nhanh is the five styles before the blocks. One fills in
    the whole bar and its blocks; the bar is named after it while it is exactly that, "Tùy chỉnh" once changed. Every
    look keeps its name (CaramOS's own shelf, the Dock, the Windows bar, Unity, CaramOS cổ điển's islands)."""
    for pid, style in {"caramos": "shelf", "caramos-dark": "shelf", "caramos-classic": "islands", "mac-light": "dock",
                       "mac-dark": "dock", "win-light": "bar", "win-dark": "bar", "unity-light": "unity",
                       "unity-dark": "unity"}.items():
        p = engine.load_preset(pid)
        tb = engine.resolve(MODS, before_glass(pid, p["modules"]), p["variant"])["taskbar"]
        assert engine.quick_match(MODS, tb, p["variant"]) == style, pid
    for style in engine.QUICK_PICKS:
        for v in ("light", "dark"):
            filled = engine.quick_pick(MODS, style, {"autohide": "true"})
            assert filled["autohide"] == "true"  # how the bar behaves stays: a quick pick is how it looks
            tb = engine.resolve(MODS, {"taskbar": filled}, v)["taskbar"]
            assert engine.quick_match(MODS, tb, v) == style, (style, v)
            assert engine.quick_match(MODS, {**tb, "pad": tb["pad"] + 1}, v) is None


def test_a_quick_pick_turns_with_light_and_dark():
    """The Dock picked in light, then dark: the Dock's dark glass, still the Dock (not "Tùy chỉnh" with light glass on
    a dark desktop). A colour picked by hand stays as it was picked."""
    look = {"preset": "mac-light", "variant": "light",
            "modules": {"taskbar": engine.quick_pick(MODS, "dock")}}
    look["modules"]["taskbar"] = {k: engine.by_variant(v, "light") for k, v in look["modules"]["taskbar"].items()}
    dark = engine.with_variant(MODS, look, "dark")
    tb = engine.resolve(MODS, dark["modules"], "dark")["taskbar"]
    assert engine.quick_match(MODS, tb, "dark") == "dock"
    look["modules"]["taskbar"]["apps_color"] = "#123456"
    dark = engine.with_variant(MODS, look, "dark")
    assert engine.resolve(MODS, dark["modules"], "dark")["taskbar"]["apps_color"] == "#123456"


def test_blocks_in_one_place_share_its_background():
    """Two blocks in one zone of the bar share the first one's background (block.css draws one per zone): the page
    greys the second one's colour and shape, and says why."""
    tb = engine.resolve(MODS, {"taskbar": {"use": "blocks"}}, "light")["taskbar"]
    assert engine.shared_place(MODS, tb) == {}
    assert engine.shared_place(MODS, {**tb, "start_place": "center", "apps_place": "center"}) == {"apps": "start"}
    assert engine.shared_place(MODS, {**tb, "start_place": "right", "tray_place": "right"}) == {"tray": "start"}


def taskbar_page(sel_modules=None, variant="light", xfce=False):
    """The taskbar page of CaramOS Looks (Window._taskbar_page) drawn without the window: (page, the shim, widgets)."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
        from gi.repository import Adw, Gtk
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    if not Gtk.init_check():
        pytest.skip("no display")
    Adw.init()

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    shim = Page()
    shim.mods = MODS
    shim.state = {"variant": variant, "modules": dict(sel_modules or {})}
    shim.calls = []
    shim._changed = lambda: shim.calls.append("changed")
    shim._rerender = lambda: False
    shim.show_page = lambda key: shim.calls.append(("page", key))
    old = customize.XFCE
    customize.XFCE = xfce
    try:
        page = Adw.PreferencesPage()
        shim._taskbar_page(page, "taskbar", shim._sel()["taskbar"])
    finally:
        customize.XFCE = old

    def widgets(kind):
        out, todo = [], [page]
        while todo:
            w = todo.pop(0)
            if isinstance(w, kind):
                out.append(w)
            child = w.get_first_child()
            while child is not None:
                todo.append(child)
                child = child.get_next_sibling()
        return out
    return page, shim, widgets, Adw, Gtk


def test_the_taskbar_page_is_the_whole_bar_and_its_blocks():
    """Owner 18/12: no styles here (only on the Chọn nhanh page). Cả thanh, then Nền thanh, Start, Ứng dụng and Khay,
    each a fold, closed the first time. The tray's fold has Hôm nay (the same switch as on Ngày giờ) and points to
    Khay và trạng thái for its icons and % pin instead of saying them twice."""
    p = engine.load_preset("mac-light")
    page, shim, widgets, Adw, Gtk = taskbar_page(p["modules"])
    titles = [g.get_title() for g in widgets(Adw.PreferencesGroup)]
    assert titles == ["", "Các khối"]
    # Cả thanh a fold of its own (owner 18/12: "nên cho thu lại mở ra"), open the first time, saying where the bar is
    whole, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Cả thanh"]
    assert whole.get_expanded() and whole.get_subtitle().startswith("Dưới")
    assert any(r.get_title() == "Nâng cao" for r in widgets(Adw.ExpanderRow) if r.is_ancestor(whole))
    assert not [b for b in widgets(Gtk.Box) if b.has_css_class("pick") and b.has_css_class("card")]
    folds = [e for e in widgets(Adw.ExpanderRow) if e.get_title() in ("Nền thanh", "Start", "Ứng dụng", "Khay")]
    assert [e.get_title() for e in folds] == ["Nền thanh", "Start", "Ứng dụng", "Khay"]
    folds = folds[1:]
    assert not any(e.get_expanded() for e in widgets(Adw.ExpanderRow) if e is not whole)
    tray = folds[2]
    rows = [r for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is tray]
    today, = [r for r in rows if isinstance(r, Adw.SwitchRow) and r.get_title() == "Hôm nay"]
    assert today.get_active() == (shim._sel()["today"]["use"] != "none")
    link, = [r for r in rows if r.get_title() == "Biểu tượng trong khay, số % pin"]
    link.emit("activated")
    assert ("page", "status") in shim.calls


def test_the_strip_is_a_block_and_nothing_greys_out_for_it():
    """Owner 18/12: picking Dải liền or Dock turned "Liền một thanh" on or off and greyed or lit the bar's colour,
    transparency and corners. Now the strip is its own fold, Nền thanh: its switch first, its options shown only
    while it is on, never greyed; Cả thanh holds none of them."""
    for preset, on in (("mac-light", False), ("win-light", True)):
        p = engine.load_preset(preset)
        page, shim, widgets, Adw, Gtk = taskbar_page(p["modules"])
        whole, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Cả thanh"]
        strip, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Nền thanh"]
        in_whole = {r.get_title() for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is whole}
        assert not in_whole & {"Màu thanh", "Trong suốt của thanh", "Bo góc thanh", "Một thanh liền phía sau các khối"}
        rows = [r for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is strip and r is not strip]
        switch, = [r for r in rows if isinstance(r, Adw.SwitchRow)]
        assert switch.get_title() == "Một thanh liền phía sau các khối" and switch.get_active() == on
        others = [r for r in rows if r is not switch and r.get_parent() is not None]
        assert others and all(r.get_sensitive() for r in others)
        assert strip.get_subtitle() == ("Một thanh liền phía sau các khối" if on else "Không có")
        switch.set_active(not on)
        assert strip.get_subtitle() == ("Không có" if on else "Một thanh liền phía sau các khối")


def test_a_block_sharing_a_place_is_greyed_with_why():
    """Start and the apps in the middle share Start's background. Owner (18/12): the apps' colour, transparency and
    corners were greyed; they are live in the apps' fold too, set Start's, and say so (never hidden)."""
    tb = {"use": "blocks", "start_place": "center", "apps_place": "center"}
    page, shim, widgets, Adw, Gtk = taskbar_page({"taskbar": tb, "topbar": {"use": "none"}})
    why = "Start và Ứng dụng đang chung một chỗ nên dùng chung nền"
    shared = "Dùng chung với khối Start, vì đang chung một chỗ"
    apps, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Ứng dụng"]
    rows = [r for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is apps and r is not apps]
    place, = [r for r in rows if r.get_title() == "Chỗ trên thanh"]
    assert place.get_sensitive() and place.get_subtitle() == why
    said = [r for r in rows if (getattr(r, "get_subtitle", lambda: None)() or r.get_tooltip_text()) == shared]
    assert len([r for r in said if r.get_sensitive()]) >= 3  # its colour, transparency, corners
    colour, = [r for r in said if not hasattr(r, "get_subtitle")]
    assert colour.why.get_visible() and colour.why.get_label() == shared  # seen, not only a tooltip
    assert all(r.get_visible() for r in rows)
    start, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Start"]
    assert all(r.get_sensitive() for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is start)


def test_the_sidebar_says_where_the_taskbar_is_not_a_style():
    """The sidebar's line under Thanh tác vụ (owner 18/12, styles only on Chọn nhanh): where the bar is, and its
    strip when it has one; never a style's name."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")

    class Page:
        pass
    for name, f in vars(customize.Window).items():
        if name.startswith("_") and not name.startswith("__"):
            setattr(Page, name, f)
    shim = Page()
    shim.mods, shim.state = MODS, {"variant": "dark", "modules": {}}
    tb = engine.resolve(MODS, engine.load_preset("win-dark")["modules"], "dark")["taskbar"]
    assert shim._summary("taskbar", tb) == "Dưới · Một thanh liền"
    assert shim._summary("taskbar", {**tb, "joined": False}) == "Dưới"


def test_on_xfce_the_taskbar_page_greys_what_xfce_cannot_do_and_says_why():
    """Design, section 7: what Xfce cannot do is greyed with its reason, never hidden (it was hidden before). Every
    such option of the taskbar in blocks says why; the tray's own place and Hôm nay's say where they stay."""
    m = MODS["taskbar"]["blocks"]
    off = [o for o in m["options"] if engine.xfce_off(o, set())]
    assert {"start_glass", "tray_place", "today_place", "tray_split", "tray_glass"} <= {o["key"] for o in off}
    assert all(o.get("xfce_why", {}).get("vi") and o["xfce_why"].get("en") for o in off if o.get("xfce") is False)
    assert "tray_icon" not in {o["key"] for o in off}  # Xfce's tray follows it (xfce_layout's "tray")
    page, shim, widgets, Adw, Gtk = taskbar_page({"taskbar": {"use": "blocks"}, "topbar": {"use": "none"}}, xfce=True)
    tray, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Khay"]
    rows = {r.get_title(): r for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is tray}
    place = rows["Chỗ trên thanh"]
    assert not place.get_sensitive() and place.get_visible()
    assert place.get_subtitle() == "Trên Xfce khay luôn ở cuối thanh."
    assert rows["Cỡ biểu tượng"].get_sensitive()


def test_xfces_tray_icons_follow_the_trays_size():
    """#229 for the taskbar in blocks: Xfce's tray icons are the tray block's size as Cinnamon draws them (16 up to
    18, then 2 less), every preset as before."""
    p = engine.load_preset("win-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    for icon, want in ((16, 16), (18, 16), (24, 22), (32, 30)):
        s = {**sel, "taskbar": {**sel["taskbar"], "tray_icon": icon}}
        assert {x["tray"] for x in engine.xfce_layout(MODS, s) if x["slot"] == "taskbar"} == {want}
    for pid in ("caramos", "caramos-classic", "mac-light", "win-dark", "unity-light"):
        p = engine.load_preset(pid)
        s = engine.resolve(MODS, p["modules"], p["variant"])
        assert engine.xfce_layout(MODS, s) == engine.xfce_layout(MODS, engine.legacy_sel(MODS, s, p["variant"])), pid


def test_the_top_bar_takes_a_whole_block():
    """Design, section 4: "Khay … ở thanh trên" takes the tray block, "Nút Start ở thanh trên" the Start block. "Hiện
    màn hình nền" stays at the end of the taskbar, and "Hôm nay" in the tray with it: a look saved with the Windows
    bar under a top bar had it there (test_old_looks_keep_their_layout_in_blocks)."""
    p = engine.load_preset("mac-light")
    modules = json.loads(json.dumps(p["modules"]))
    modules["taskbar"] = {**engine.resolve(MODS, modules, "light")["taskbar"], "today_place": "tray",
                          "tray_show_desktop": True}
    modules["today"] = {"use": "today"}
    sel = engine.resolve(MODS, modules, "light")
    lay = {m["slot"]: lay for _side, m, _o, lay in engine.bars(MODS, sel)}
    assert lay["topbar"]["left"][0] == "start" and lay["topbar"]["right"][0] == "tray"
    assert [i for z in lay["taskbar"].values() for i in z if i in ("tray", "start", "clock")] == []
    assert lay["taskbar"]["right"] == ["today", "show-desktop"]
    assert engine.blocks_on_top(MODS, sel) == {"start": "start_here", "tray": "tray_here"}
    sel["topbar"] = {**sel["topbar"], "start_here": False}
    assert engine.blocks_on_top(MODS, sel) == {"tray": "tray_here"}
    assert engine.blocks_on_top(MODS, {**sel, "topbar": {"use": "none"}}) == {}


def test_a_block_on_the_top_bar_is_shown_greyed_with_a_way_back():
    """The page keeps a block the top bar holds: "Đang ở Thanh trên", its look greyed with "chỉnh ở trang Thanh
    trên", never hidden; "Đưa về thanh dưới" turns the top bar's switch off."""
    p = engine.load_preset("mac-light")
    page, shim, widgets, Adw, Gtk = taskbar_page(p["modules"])
    folds = {e.get_title(): e for e in widgets(Adw.ExpanderRow) if e.get_title() in ("Start", "Ứng dụng", "Khay")}
    assert folds["Start"].get_subtitle() == folds["Khay"].get_subtitle() == "Đang ở Thanh trên"
    assert folds["Ứng dụng"].get_subtitle() != "Đang ở Thanh trên"
    why = "Đang ở Thanh trên: chỉnh ở trang Thanh trên"
    tray = [r for r in widgets(Adw.PreferencesRow) if r.get_ancestor(Adw.ExpanderRow) is folds["Khay"]
            and r is not folds["Khay"]]
    rows = {r.get_title(): r for r in tray}
    assert not rows["Chỗ trên thanh"].get_sensitive() and rows["Chỗ trên thanh"].get_subtitle() == why
    assert not rows["Trong suốt"].get_sensitive() and all(r.get_visible() for r in tray)
    assert rows["Nút hiện màn hình nền ở cuối thanh"].get_sensitive()  # it stays on the taskbar
    sets = []
    shim._set = lambda slot, key, value: sets.append((slot, key, value))
    back = rows["Đưa về thanh dưới"]
    button, = [w for w in widgets(Gtk.Button) if w.get_ancestor(Adw.ActionRow) is back]
    button.emit("clicked")
    assert sets == [("topbar", "tray_here", False)]


def test_xfce_has_hom_nay_where_the_blocks_put_it(monkeypatch):
    """Owner's check (18/12): CaramOS's look with Hôm nay on showed it at the left on Cinnamon, nowhere on Xfce (the
    shelf, its nearest style before the blocks, had no place for it). Xfce has it where the blocks put it: after
    Start."""
    monkeypatch.setattr(engine, "plugin_features", lambda: {"today-1", "today-2"})
    p = engine.load_preset("caramos")
    modules = {**p["modules"], "today": {"use": "today"}, "clock": {"use": "clock", "format": "date", "lunar": True}}
    sel = engine.resolve(MODS, modules, "light")
    lay = next(lay for _s, m, _o, lay in engine.bars(MODS, sel) if m["slot"] == "taskbar")
    assert lay["left"] == ["start", "today"]
    panels = engine.xfce_layout(MODS, sel)
    left, = [x for x in panels if engine.XFCE_TODAY in x["plugins"]]
    assert left["plugins"][:2] == [engine.XFCE_ITEMS["start"], engine.XFCE_TODAY]  # the shelf: one panel
    assert engine.xfce_layout(MODS, engine.resolve(MODS, p["modules"], "light")) == engine.xfce_layout(
        MODS, engine.legacy_sel(MODS, engine.resolve(MODS, p["modules"], "light"), "light"))  # Hôm nay off: as before
    win = engine.load_preset("win-light")
    sel = engine.resolve(MODS, {**win["modules"], "today": {"use": "today"}}, "light")
    assert sum(engine.XFCE_TODAY in x["plugins"] for x in engine.xfce_layout(MODS, sel)) == 1  # once, as before


def test_a_setting_the_running_applet_threw_on_reloads_the_applet(tmp_path, monkeypatch):
    """VM (18/12): CaramOS with Hôm nay, then CaramOS on a plain colour, then Windows sáng: the date pill's copy went,
    the calendar was reloaded, and the clock's format sent to it reached the instance just taken off. That one threw
    (this._applet_label.clutter_text is null), the look stopped half way and the bar had no clock. The setting is in
    the file already: an applet that throws on it is reloaded, and reads it from there."""
    import apply
    from gi.repository import GLib
    sent = []

    def dbus(method, sig, args):
        sent.append((method, args))
        if method == "updateSetting":
            raise GLib.Error("GDBus.Error:org.gnome.gjs.JSError.TypeError: this._applet_label.clutter_text is null")
    monkeypatch.setattr(apply, "dbus", dbus)
    spice = tmp_path / "13.json"
    spice.write_text(json.dumps({"custom-format": {"value": "%d/%m"}}))
    monkeypatch.setattr(apply, "spice_file", lambda uuid, inst: spice)
    assert apply.write_setting(("calendar@cinnamon.org", 13), "custom-format", "%H:%M") is True
    assert json.loads(spice.read_text())["custom-format"]["value"] == "%H:%M"
    assert sent[-1] == ("ReloadXlet", ("calendar@cinnamon.org", "APPLET"))


def test_start_in_the_trays_corner_keeps_the_trays_icon_size():
    """Owner's machine (18/12): an old Dock look with Start in the right corner and 60 px icons became blocks with
    "start_icon" 60, and the right zone of panel-zone-icon-sizes went to 60: the Lotus V, Wi-Fi, sound, battery and
    "98%" all huge. Start there was at that corner's 18 px; a zone holding the tray takes the tray's size, whatever
    Start's; Hôm nay (the tray's) and the workspaces (the apps') the same."""
    old = {"use": "dock", "start_place": "right", "icon": 60, "position": "bottom", "radius": 24, "float": 6,
           "transparency": 52, "indicator": "dot", "trash": True, "glass": "soft", "color": "#262827",
           "active_color": "auto", "gap": 16, "autohide": "intel", "mark_color": "auto", "right_order": "caramos",
           "tasks": True}
    sel = engine.resolve(MODS, {"taskbar": old, "topbar": {"use": "none"}}, "dark")
    assert sel["taskbar"]["start_icon"] == 18
    lay = engine.layout(MODS, sel)
    assert lay["zones"][0][3] == 18 and lay["zones"][0][2] == 60 and lay["panels-height"] == ["1:84"]
    tb = {**sel["taskbar"], "start_icon": 60}
    assert engine.layout(MODS, {**sel, "taskbar": tb})["zones"][0][3] == 18  # the tray's, not Start's
    for icon in (16, 24, 32):
        z = engine.layout(MODS, {**sel, "taskbar": {**tb, "tray_icon": icon}})["zones"][0]
        assert z[3] == icon
    alone = {**tb, "start_place": "left"}  # Start alone in its corner: its own size
    assert engine.layout(MODS, {**sel, "taskbar": alone})["zones"][0][1] == 60
    sel = engine.resolve(MODS, {"taskbar": {**tb, "start_place": "left", "today_place": "left"},
                                "topbar": {"use": "none"}, "today": {"use": "today"}}, "dark")
    assert engine.layout(MODS, sel)["zones"][0][1] == sel["taskbar"]["tray_icon"]  # Start with Hôm nay: the tray's


def test_a_long_part_name_never_slides_the_sidebar():
    """Owner (18/12, real machine): "Menu Start  Bảng ứng dụng CaramOS (đã chỉnh)" was wider than the sidebar, which
    then scrolled sideways and cut the icons in half. The line under a part shortens with "…" (the whole of it as a
    tooltip), and the sidebar never scrolls sideways."""
    import customize
    from gi.repository import Gtk, Pango
    row = customize.side_row("view-app-grid-symbolic", "Menu Start")
    customize.set_side_line(row, "Bảng ứng dụng CaramOS (đã chỉnh) " * 4)
    assert row.sub.get_ellipsize() == Pango.EllipsizeMode.END
    assert row.sub.get_tooltip_text().startswith("Bảng ứng dụng CaramOS")
    assert row.get_preferred_size()[0].width <= 300  # min_sidebar_width
    sw = customize.side_scroll(Gtk.ListBox())
    assert sw.get_policy()[0] == Gtk.PolicyType.NEVER


def test_switching_today_on_and_off_leaves_the_other_applets_where_they_are():
    """Owner (18/12, real machine): Hôm nay on or off made the bar jump. Today came in before the apps in the left
    zone, so the apps went from order 1 to 2, and Cinnamon took a changed order for another applet: it took the
    window list off and put it back. The applets that stay keep their numbers; a new one goes in a gap between them
    (the numbers are spaced out once when there is none)."""
    import apply
    start, today, gwl = "Cinnamenu@json:0", "caramos-today@caramos:23", "grouped-window-list@cinnamon.org:1"
    cal = "calendar@cinnamon.org:7"
    off = [f"panel1:left:0:{start}", f"panel1:left:1:{gwl}", f"panel1:center:0:{cal}"]
    on = [f"panel1:left:0:{start}", f"panel1:left:1:{today}", f"panel1:left:2:{gwl}", f"panel1:center:0:{cal}"]
    first = apply.keep_orders(off, on)  # no gap between 0 and 1: spaced out, once
    assert [a.split(":", 3)[3] for a in first] == [start, today, gwl, cal]
    assert [int(a.split(":")[2]) for a in first[:3]] == sorted({int(a.split(":")[2]) for a in first[:3]})
    back = apply.keep_orders(first, off)  # Hôm nay off: start and the apps keep their numbers
    assert back == [a for a in first if today not in a]
    again = apply.keep_orders(back, on)  # and on again: Hôm nay in the gap, the others as they were
    assert again == first
    assert apply.keep_orders([], on) == on  # nothing on the panel yet: as the look says


def test_switching_today_on_and_off_keeps_the_cinnamon_theme_as_it_is():
    """Owner (18/12, real machine): Hôm nay on or off made the bar jump. Its eight lines of CSS came and went, so the
    look's cinnamon.css changed and Cinnamon loaded the whole theme again (140-176 ms). They stay in it while Hôm nay
    is off: they only style .caramos-today, which is then not there. (Where Hôm nay is a block of its own, the Windows
    and macOS bars, its zone's drawing still comes and goes with it.)"""
    for preset in ("caramos", "caramos-dark"):
        p = engine.load_preset(preset)
        variant = "dark" if preset.endswith("dark") else "light"
        on = engine.resolve(MODS, {**p["modules"], "today": {"use": "today"}}, variant)
        off = engine.resolve(MODS, {**p["modules"], "today": {"use": "none"}}, variant)
        assert engine.compose(MODS, on, variant, build=False)[0] == engine.compose(MODS, off, variant, build=False)[0]


def test_the_solid_bar_keeps_its_colours_settable():
    """Owner (18/12): "chọn thanh tác vụ dải liền thì không chọn được màu nền và độ trong suốt nữa". The page asked
    shared_place() with the whole look instead of the taskbar's options: no block had a place, so every block after
    Start "shared" it, the apps' and the tray's colours greyed whatever their places. With the Windows bar (joined),
    the bar's colour and transparency are live in Cả thanh; Start and the apps share the middle, the apps' look is
    Start's (said so, pointing there); the tray, alone at the right, keeps its own."""
    tb = {k: engine.by_variant(v, "light") for k, v in engine.quick_pick(MODS, "bar").items()}
    page, shim, widgets, Adw, Gtk = taskbar_page({"taskbar": tb, "topbar": {"use": "none"}})
    rows = list(widgets(Adw.PreferencesRow))
    fold, = [e for e in widgets(Adw.ExpanderRow) if e.get_title() == "Nền thanh"]  # owner 18/12: its own fold
    whole = {r.get_title(): r for r in rows if r.get_ancestor(Adw.ExpanderRow) is fold}
    assert whole["Trong suốt của thanh"].get_sensitive() and whole["Bo góc thanh"].get_sensitive()
    assert whole["Trong suốt của thanh"].get_visible()
    colour = next(r for r in rows if getattr(r, "why", None) is not None and r.get_ancestor(Adw.ExpanderRow) is fold)
    assert colour.get_sensitive()
    folds = {e.get_title(): e for e in widgets(Adw.ExpanderRow) if e.get_title() in ("Start", "Ứng dụng", "Khay")}
    assert folds["Start"].get_subtitle() == "Giữa"

    def inside(fold):
        return [r for r in rows if r.get_ancestor(Adw.ExpanderRow) is folds[fold] and r is not folds[fold]]
    assert all(r.get_sensitive() for r in inside("Start") if r.get_title() != "Kính mờ")
    tray = {r.get_title(): r for r in inside("Khay")}
    assert tray["Trong suốt"].get_sensitive() and "chung một chỗ" not in (tray["Chỗ trên thanh"].get_subtitle() or "")
    apps = {r.get_title(): r for r in inside("Ứng dụng")}
    # Owner (18/12): "ở khối ứng dụng vẫn không có chọn trong suốt được của màu nền và bo góc". The shared zone's look
    # is live in either fold: the apps' rows show and set Start's values, and say they are shared.
    for title in ("Trong suốt", "Bo góc"):
        assert apps[title].get_sensitive(), title
    assert all(r.get_sensitive() for r in inside("Ứng dụng") if getattr(r, "why", None) is not None)  # its colour
    assert "Dùng chung với khối Start" in apps["Trong suốt"].get_subtitle()
    scale, = [w for w in widgets(Gtk.Scale) if w.is_ancestor(apps["Trong suốt"])]
    scale.set_value(40)
    assert shim._sel()["taskbar"]["start_transparency"] == 40
    assert shim._sel()["taskbar"].get("apps_transparency") != 40


def test_the_see_through_top_bar_takes_the_ink_its_picture_needs(tmp_path):
    """Owner 18/12: macOS turns the menu bar's text and icons white or black by how light the picture under it is,
    whatever the mode: white text over a light picture could not be read. The top band of the picture decides; a
    picture that cannot be read keeps the white text."""
    from PIL import Image
    fg = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "fg")["default"]
    light, dark, sky = tmp_path / "light.png", tmp_path / "dark.png", tmp_path / "sky.png"
    Image.new("RGB", (400, 225), (245, 245, 240)).save(light)
    Image.new("RGB", (400, 225), (20, 30, 40)).save(dark)
    pic = Image.new("RGB", (400, 225), (250, 250, 250))  # light below, MacTahoe's mid blue at the top: white
    pic.paste((120, 150, 200), (0, 0, 400, 12))
    pic.save(sky)
    assert engine.wallpaper_top_tone(light) == "light" and engine.wallpaper_top_tone(dark) == "dark"
    assert engine.wallpaper_top_tone(sky) == "dark"
    assert engine.wallpaper_top_tone(tmp_path / "none.png") is None
    for variant in ("light", "dark"):
        sel = engine.resolve(MODS, engine.load_preset(f"mac-{variant}")["modules"], variant)
        assert engine.white_on_see_through(MODS, sel, variant, "light")["topbar"]["fg"] == fg["light"], variant
        assert engine.white_on_see_through(MODS, sel, variant, "dark")["topbar"]["fg"] == fg["dark"], variant
    sel = engine.resolve(MODS, engine.load_preset("mac-light")["modules"], "light")
    assert engine.white_on_see_through(MODS, sel, "light", None)["topbar"]["fg"] == fg["dark"]  # as before
    hand = engine.resolve(MODS, {**engine.load_preset("mac-light")["modules"],
                                 "topbar": {"use": "menubar", "fg": "#123456"}}, "light")
    assert engine.white_on_see_through(MODS, hand, "light", "light") == hand  # coloured by hand: its own
    # the owner's look kept the light mode's text colour as a value: in dark mode it is not a colour by hand
    saved = engine.resolve(MODS, {**engine.load_preset("mac-dark")["modules"],
                                  "topbar": {"use": "menubar", "fg": fg["light"]}}, "dark")
    assert engine.white_on_see_through(MODS, saved, "dark", "dark")["topbar"]["fg"] == fg["dark"]


def test_the_see_through_macos_top_bar_is_white_in_light_mode_too():
    """Owner (18/12): macOS light, and the whole top bar's icons and text were black; "ở macOS lúc nào tụi nó cũng là
    icon màu trắng hết". The see-through strip takes the dark mode's white text (white_on_see_through), with a soft
    shadow under it; the islands, a mostly opaque bar or text coloured by hand keep theirs."""
    p = engine.load_preset("mac-light")
    fg = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "fg")["default"]
    sel = engine.resolve(MODS, p["modules"], "light")
    white = engine.white_on_see_through(MODS, sel, "light")
    assert white["topbar"]["fg"] == fg["dark"] and sel["topbar"]["fg"] == fg["light"]
    # Owner (18/12, real machine): "vẫn có nét mờ mờ" at 100. No film: the bar all see-through, as set.
    assert white["topbar"]["color"] == sel["topbar"]["color"] and white["topbar"]["transparency"] == 100
    assert white["topbar"] == {**sel["topbar"], "fg": fg["dark"]}
    bar = engine.compose(MODS, white, "light", build=False)[0]
    bar = bar[bar.index("topbar: menubar"):].split("/* =====")[0]
    assert f"color: {fg['dark']}" in bar and "text-shadow" in bar and "icon-shadow" in bar
    assert engine.white_on_see_through(MODS, engine.resolve(MODS, p["modules"], "dark"), "dark")["topbar"]["fg"] == \
        fg["dark"]
    for change in ({"transparency": 20}, {"style": "islands"}, {"fg": "#123456"}):
        other = engine.resolve(MODS, {**p["modules"], "topbar": {"use": "menubar", **change}}, "light")
        assert engine.white_on_see_through(MODS, other, "light") == other, change
    unity = engine.resolve(MODS, engine.load_preset("unity-light")["modules"], "light")
    assert engine.white_on_see_through(MODS, unity, "light") == unity
    xcss = engine.compose_xfce(MODS, white, "light")
    assert "Control Center: the colour of its panel" not in xcss  # all see-through: nothing behind the tray, the clock
    # Xfce: Lotus's V white among the words
    assert engine.xfce_look(MODS, white, "light", {}, "")["lotus"] == "Dark"
    assert engine.xfce_look(MODS, sel, "light", {}, "")["lotus"] == "Auto"


def test_today_takes_the_bar_s_text_colour():
    """Owner (18/12): Hôm nay's words were dark on the dark Unity bar. They set no colour of their own on Cinnamon:
    they take the bar's, as the clock does."""
    css = (ROOT / "look/modules/today/today/style.css").read_text(encoding="utf-8")
    for rule in (".caramos-today-day {", ".caramos-today-lunar {"):
        assert "color" not in css[css.index(rule):].split("}")[0], rule


def test_the_finder_style_never_paints_the_desktop():
    """Owner's machine (18/12): the floating sidebar's files colour went on the Nemo window and its pane, and the
    desktop, a Nemo window with a pane too, turned white over the wallpaper (black in dark mode). Only the toolbar,
    the gap and the card's own shadow carry it."""
    import re
    css = re.sub(r"/\*.*?\*/", "", (ROOT / "look/modules/files/finder/gtk.css").read_text(encoding="utf-8"), flags=re.S)
    for rule in re.findall(r"([^{}]+)\{([^}]*)\}", css):
        if "theme_base_color" in rule[1] and "background-color" in rule[1]:
            for sel in rule[0].split(","):
                sel = sel.strip()
                assert not re.fullmatch(r"\.nemo-window(\.background)?( paned(\.horizontal)?)?", sel), sel



def test_tray_icons_take_the_bars_white_in_a_light_icon_set(tmp_path, monkeypatch):
    """Owner's machine (18/12): macOS light has white text on its see-through top bar, but Flameshot's tray icon came
    from MacTahoe Light, a dark grey drawing for light bars. With white tray text and a light set that has a dark
    sibling, the look uses a small set of the account's own: the light set, with the dark set's status icons."""
    import apply
    user = tmp_path / "icons"
    for v, colour in (("light", "#363636"), ("dark", "#f2f2f2")):
        (user / f"caramos-mactahoe-{v}/status/22").mkdir(parents=True)
        (user / f"caramos-mactahoe-{v}/status/22/flameshot-tray.svg").write_text(f'<svg fill="{colour}"/>')
        (user / f"caramos-mactahoe-{v}/index.theme").write_text(
            f"[Icon Theme]\nName=MacTahoe {v}\nInherits=hicolor,Tela-circle-{v}\nDirectories=status/22\n\n"
            "[status/22]\nSize=22\nContext=Status\nType=Fixed\n")
    monkeypatch.setattr(apply, "USER_ICONS", user)
    assert apply.tray_icon_theme("caramos-mactahoe-light", "Auto") == "caramos-mactahoe-light"
    assert apply.tray_icon_theme("caramos-mactahoe-light", "Light") == "caramos-mactahoe-light"
    assert apply.tray_icon_theme("caramos-mactahoe-dark", "Dark") == "caramos-mactahoe-dark"
    black = apply.tray_icon_theme("caramos-mactahoe-dark", "Light")  # black text on the dark set: the light set's
    assert black == "caramos-mactahoe-dark-tray-black"
    assert (user / black / "status/22/flameshot-tray.svg").read_text() == '<svg fill="#363636"/>'
    assert apply.tray_icon_theme("Tela-circle-light", "Dark") == "Tela-circle-light"  # no dark sibling of the account
    name = apply.tray_icon_theme("caramos-mactahoe-light", "Dark")
    assert name == "caramos-mactahoe-light-tray-white"
    own = user / name
    index = (own / "index.theme").read_text()
    assert "Inherits=caramos-mactahoe-light,hicolor\n" in index and "Directories=status/22\n" in index
    assert "Name=MacTahoe light\n" not in index
    assert (own / "status/22/flameshot-tray.svg").read_text() == '<svg fill="#f2f2f2"/>'
    assert apply.tray_icon_theme("caramos-mactahoe-light", "Dark") == name  # again: the same, nothing breaks


def test_the_white_tray_set_is_not_a_change_by_hand(monkeypatch):
    """The look's own "<set>-tray-white" (apply.tray_icon_theme) is the look's set, not one picked by hand."""
    monkeypatch.setattr(engine, "live_parts", lambda: {"icons": "caramos-mactahoe-light-tray-white"})
    a = {"set": {"icons": "caramos-mactahoe-light"}, "modules": {}}
    assert engine.by_hand(a) == {}
    monkeypatch.setattr(engine, "live_parts", lambda: {"icons": "caramos-mactahoe-light-tray-black"})
    assert engine.by_hand(a) == {}
    monkeypatch.setattr(engine, "live_parts", lambda: {"icons": "Papirus"})
    assert engine.by_hand(a) == {"icons": "Papirus"}


def test_flameshot_starts_again_when_the_icon_set_changes(monkeypatch):
    """Owner 18/12: Flameshot reads its tray icon once, when it starts: after a switch between light and dark it kept
    the other mode's icon, white among black ones or black among white. A change of icon set starts it again, only
    when it runs."""
    import apply
    calls = []
    monkeypatch.setattr(apply, "LIVE", True)
    alive = {"flameshot": True}

    def fake_run(cmd, **k):
        calls.append(("run", cmd))
        if cmd[0] == "pkill":
            alive["flameshot"] = False  # gone: the new one may start
        return types.SimpleNamespace(returncode=0 if cmd[0] != "pgrep" or alive["flameshot"] else 1, stdout="")
    monkeypatch.setattr(apply.subprocess, "run", fake_run)
    monkeypatch.setattr(apply.subprocess, "Popen", lambda cmd, **k: calls.append(("start", cmd)))
    monkeypatch.setattr(apply.subprocess, "Popen", lambda cmd, **k: calls.append(("start", cmd)))
    assert apply.tray_apps_again("Tela-circle-light", "Tela-circle-light") is False and calls == []
    assert apply.tray_apps_again("caramos-mactahoe-dark", "caramos-mactahoe-light-tray-white") is True
    assert ("run", ["pkill", "-x", "flameshot"]) in calls and ("start", ["flameshot"]) in calls
    calls.clear()
    monkeypatch.setattr(apply.subprocess, "run", lambda cmd, **k: calls.append(("run", cmd)) or
                        types.SimpleNamespace(returncode=1, stdout=""))  # not running
    assert apply.tray_apps_again("a", "b") is False and not any(c[0] == "start" for c in calls)


def test_the_window_waits_while_a_look_applies():
    """Owner 18/12: after Áp dụng the window could still be changed, and once the look was on, Áp dụng was gone with
    changes left. While the engine runs, a cover over the whole window takes the pointer and says what goes on (the
    download's MB too); it goes when the engine is done."""
    import customize
    page = _page_of_window()
    page.blocker, page.blocker_label = customize.busy_cover()
    assert not page.blocker.get_visible() and page.blocker.get_can_target()
    page._busy("Đang áp dụng…")
    assert page.blocker.get_visible() and page.blocker_label.get_label() == "Đang áp dụng…"
    page._busy(None)
    assert not page.blocker.get_visible()
    src = (ROOT / "look/customize.py").read_text(encoding="utf-8")
    run = src[src.index("    def _run_engine(self"):src.index("    def _finished(self")]
    fin = src[src.index("    def _finished(self"):src.index("    def _failed(self")]
    dl = src[src.index("    def _downloading(self"):src.index("    # ---", src.index("    def _downloading(self"))]
    assert "self._busy(status)" in run and "self._busy(None)" in fin and dl.count("self._busy(") == 2


def test_a_new_daily_photo_gets_the_menu_s_glass(monkeypatch, tmp_path):
    """Owner 20/12 ("Mờ vừa"): the launcher lies on the glass CaramOS Looks makes of the wallpaper (wallimg.glass).
    caramos-daily-wallpaper puts each day's photo on the desktop without the look, so the menu was solid all day:
    engine.py daily-photo makes the new photo's glass, even when its text needs no other colour."""
    folder = tmp_path / "Việt Nam mỗi ngày"
    folder.mkdir()
    old, new = folder / "2026-12-19 Hà Giang.jpg", folder / "2026-12-20 Cao Bằng.jpg"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    monkeypatch.setattr(engine, "DAILY_DIR", folder)
    active = tmp_path / "active.json"
    monkeypatch.setattr(engine, "ACTIVE", active)
    look = {"preset": "caramos-dark", "variant": "dark",
            "modules": {"wallpaper": {"file": "daily"}, "start-menu": {"use": "launcher"}}, "set": {"wallpaper": old.as_uri()}}
    active.write_text(json.dumps(look))
    ran, made = [], []
    monkeypatch.setattr(engine, "run", lambda *a, **k: ran.append(a))
    monkeypatch.setattr(engine, "wallpaper_top_tone", lambda p: "dark")
    monkeypatch.setattr(engine, "wallpaper_tone", lambda p: "dark")
    import wallimg
    monkeypatch.setattr(wallimg, "glass", lambda p: made.append(pathlib.Path(p)) or p)
    engine.daily_photo()
    assert made == [new] and ran == []
    look["modules"]["start-menu"]["use"] = "win11"  # no glass under another menu
    active.write_text(json.dumps(look))
    made.clear()
    engine.daily_photo()
    assert made == []


def test_the_new_daily_photo_is_not_a_change_by_hand(monkeypatch, tmp_path):
    """"Việt Nam mỗi ngày": caramos-daily-wallpaper puts each day's photo on the desktop by itself. The look then counted
    it as a wallpaper changed by hand ("Theo kiểu"), and kept it so at the next apply."""
    monkeypatch.setattr(engine, "DAILY_DIR", tmp_path / "Việt Nam mỗi ngày")
    day = (tmp_path / "Việt Nam mỗi ngày").as_uri()
    a = {"set": {"wallpaper": day + "/2026-12-17%20H%E1%BB%99i%20An.jpg"},
         "modules": {"wallpaper": {"use": "picture", "file": "daily"}}}
    monkeypatch.setattr(engine, "live_parts", lambda: {"wallpaper": day + "/2026-12-18%20Sa%20Pa.jpg"})
    assert engine.by_hand(a) == {}
    monkeypatch.setattr(engine, "live_parts", lambda: {"wallpaper": "file:///home/a/Ảnh/núi.jpg"})
    assert engine.by_hand(a) == {"wallpaper": "file:///home/a/Ảnh/núi.jpg"}
    a["modules"]["wallpaper"]["file"] = "/home/a/Ảnh/biển.jpg"  # a picture of the folder, without "daily": by hand
    monkeypatch.setattr(engine, "live_parts", lambda: {"wallpaper": day + "/2026-12-18%20Sa%20Pa.jpg"})
    assert engine.by_hand(a) == {"wallpaper": day + "/2026-12-18%20Sa%20Pa.jpg"}


def test_a_new_daily_photo_of_another_tone_applies_the_look_again(monkeypatch, tmp_path):
    """Owner 18/12: the top bar's text follows the picture (white_on_see_through). Each day's photo of "Việt Nam mỗi
    ngày" came without the look, so a bright photo kept yesterday's white text. engine.py daily-photo
    (caramos-daily-wallpaper, after it changed the picture): the look again, in the same variant, only when the new
    photo needs other text, on the bar or the desktop."""
    folder = tmp_path / "Việt Nam mỗi ngày"
    folder.mkdir()
    old, new = folder / "2026-12-17 Hội An.jpg", folder / "2026-12-18 Sa Pa.jpg"
    old.write_bytes(b"x")
    new.write_bytes(b"x")
    monkeypatch.setattr(engine, "DAILY_DIR", folder)
    active = tmp_path / "active.json"
    monkeypatch.setattr(engine, "ACTIVE", active)
    look = {"preset": "mac-light", "variant": "dark", "modules": {"wallpaper": {"file": "x", "dark_file": "daily"}},
            "set": {"wallpaper": old.as_uri()}}
    active.write_text(json.dumps(look))
    ran = []
    monkeypatch.setattr(engine, "run", lambda *a, **k: ran.append((a, k)))
    tones = {old: "dark", new: "light"}
    monkeypatch.setattr(engine, "wallpaper_top_tone", lambda p: tones[pathlib.Path(p)])
    monkeypatch.setattr(engine, "wallpaper_tone", lambda p: "dark")
    engine.daily_photo()
    assert len(ran) == 1 and ran[0][0][:2] == (look["modules"], "dark") and ran[0][1]["css_late"]
    tones[new] = "dark"  # the same text: nothing to do
    engine.daily_photo()
    assert len(ran) == 1
    look["variant"] = "light"  # the light picture is not "Việt Nam mỗi ngày"
    tones[new] = "light"
    active.write_text(json.dumps(look))
    engine.daily_photo()
    assert len(ran) == 1
    active.write_text(json.dumps({"restore": True}))
    engine.daily_photo()
    assert len(ran) == 1
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert 'elif cmd == "daily-photo":' in src and "locked(daily_photo)()" in src


def test_xfce_tray_icons_take_the_text_of_the_bar_with_the_tray(tmp_path, monkeypatch):
    """Xfce as on Cinnamon (test_tray_icons_take_the_bars_white_in_a_light_icon_set): white text on the bar holding
    the tray, in a light set with a dark sibling, gives the "<set>-tray-white" set; Flameshot draws its tray icon so.
    Xfce has no running bar to ask: the colour is the text the look gives that bar (white_on_see_through)."""
    import apply
    user = tmp_path / "icons"
    for v in ("light", "dark"):
        (user / f"caramos-mactahoe-{v}/status").mkdir(parents=True)
        (user / f"caramos-mactahoe-{v}/index.theme").write_text(f"[Icon Theme]\nName=MacTahoe {v}\n")
    monkeypatch.setattr(apply, "USER_ICONS", user)
    mods = engine.load_modules()
    sel = engine.resolve(mods, engine.load_preset("mac-light")["modules"], "light")
    white = {**sel, "topbar": {**sel["topbar"], "fg": "#f5f5f7"}}
    assert engine.xfce_tray_icons(mods, white, "caramos-mactahoe-light") == "caramos-mactahoe-light-tray-white"
    assert engine.xfce_tray_icons(mods, sel, "caramos-mactahoe-light") == "caramos-mactahoe-light"  # black text
    own = engine.resolve(mods, engine.load_preset("caramos")["modules"], "light")  # tray on the bottom bar, "auto"
    assert engine.xfce_tray_icons(mods, own, "caramos-mactahoe-light") == "caramos-mactahoe-light"
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert 'look["icons"] = xfce_tray_icons(mods, shown, look["icons"])' in src
    assert "apply.tray_apps_again(" in src[src.index("def apply_xfce("):src.index("def run(")]


def test_xfce_draws_the_macos_dots_too(monkeypatch):
    """"Ba chấm màu" on Xfce (xfce4-caramos-plugin appname-2 names its buttons caramos-appname-min, -max, -close): the
    red, yellow and green dots, 12 px across in the bar's height, the sign shown when pointed at."""
    monkeypatch.setattr(engine, "plugin_features", lambda: {*engine.XFCE_FEATURES})
    modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
    modules["topbar"].update(max_titleless=True, max_buttons="dots")
    sel = engine.resolve(MODS, modules, "light")
    css = engine.compose_xfce(MODS, sel, "light", None, None)
    assert "#ff5f57" in css and "#febc2e" in css and "#28c840" in css and ".caramos-appname-min" in css
    modules["topbar"]["max_buttons"] = "icons"
    assert "#ff5f57" not in engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light", None, None)
    opt = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "max_buttons")
    assert opt.get("xfce") == "appname-2"  # with the plugin's window buttons, as "Ẩn thanh tiêu đề khi phóng to"


def test_caramos_apps_keep_their_own_icons_in_the_mactahoe_sets(tmp_path, monkeypatch):
    """Owner 20/12: in the macOS look every CaramOS app sat smaller in a grey rounded tile ("không được làm như vậy,
    bản chất icon của caramos gốc đã là hình vuông rồi nên ở macos vẫn cho tụi nó như bình thường"). No tile is made
    any more, and the tiles made from 18/12 go, when a look is applied and at login (refresh), so the sets fall back
    to CaramOS's own icons (hicolor, which they inherit first); the set's own icons and links stay."""
    import apply
    old = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="64" height="64">\n'
           '<!-- CaramOS Looks: a macOS tile for an app the set lacks (apply.mac_app_tiles) -->\n<rect/></svg>\n')
    user = tmp_path / "icons"
    for v in ("light", "dark"):
        tiles = user / f"caramos-mactahoe-{v}/apps/scalable"
        tiles.mkdir(parents=True)
        (tiles / "caramos-app-center.svg").write_text(old)
        (tiles / "caramos-customize.svg").write_text(old)
        (tiles / "caramos-business.svg").write_text("<svg>own</svg>")  # the set's own
        (tiles / "caramos-logo.svg").write_text("<svg>logo</svg>")
    (user / "caramos-mactahoe-light/apps/scalable/caramos-link.svg").symlink_to("caramos-logo.svg")
    (user / "Tela-circle-light/scalable/apps").mkdir(parents=True)
    (user / "Tela-circle-light/scalable/apps/caramos-help.svg").write_text(old)  # not a MacTahoe set: left alone
    monkeypatch.setattr(apply, "USER_ICONS", user)
    monkeypatch.setattr(apply, "icon_cache_again", lambda d: None)
    assert apply.drop_mac_app_tiles("caramos-mactahoe-light") == ["caramos-app-center", "caramos-customize"]
    tiles = user / "caramos-mactahoe-light/apps/scalable"
    assert sorted(p.name for p in tiles.iterdir()) == ["caramos-business.svg", "caramos-link.svg", "caramos-logo.svg"]
    assert apply.drop_mac_app_tiles("caramos-mactahoe-light") == []  # once
    assert apply.drop_mac_app_tiles("caramos-mactahoe-dark") == ["caramos-app-center", "caramos-customize"]
    assert apply.drop_mac_app_tiles("Tela-circle-light") == [] and apply.drop_mac_app_tiles("caramos-mactahoe") == []
    assert (user / "Tela-circle-light/scalable/apps/caramos-help.svg").exists()
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert "mac_app_tiles(" not in src.replace("drop_mac_app_tiles(", "")
    assert src.count("apply.drop_mac_app_tiles(") == 3  # Cinnamon, Xfce, and at login:
    assert "apply.drop_mac_app_tiles(theme)" in src[src.index("def refresh():"):src.index("def refresh_layer(")]
    # Nothing in the MacTahoe pack names CaramOS's apps: they come from hicolor, which it inherits before Tela.
    packs = (ROOT / "tools/packs.py").read_text(encoding="utf-8")
    assert 'INHERITS = "hicolor,' in packs


def test_a_wallpaper_the_downloaded_set_lacks_falls_back_to_caramos_own(tmp_path, monkeypatch):
    """The macOS looks' "Sóng xanh" came after some accounts downloaded the wallpapers: applied there, the desktop got a
    picture that was not there (an empty desktop until the next picture). A picture the set lacks takes CaramOS's own."""
    import apply
    walls = tmp_path / "set" / apply.WALLS
    walls.mkdir(parents=True)
    (walls / "Đồi kính sáng.jpg").write_bytes(b"x")
    monkeypatch.setattr(apply, "wallpapers", lambda: tmp_path / "set")
    assert engine.for_mode({"wallpaper": {"file": "Đồi kính sáng.jpg"}}, "light")["wallpaper"]["file"] == "Đồi kính sáng.jpg"
    assert engine.for_mode({"wallpaper": {"file": "Sóng xanh sáng.jpg"}}, "light")["wallpaper"]["file"] == "caramos"
    assert engine.for_mode({"wallpaper": {"file": "x", "dark_file": "Đồi kính sáng.jpg"}}, "dark")["wallpaper"][
        "file"] == "Đồi kính sáng.jpg"


def test_the_top_bar_page_is_set_out_in_blocks():
    """Owner 18/12: as the taskbar, the top bar in blocks, but only its page: "Cả thanh", then the left, middle and right
    blocks, each with what is in it (module "sections", an option's "section"). Colours stay the whole bar's."""
    m = MODS["topbar"]["menubar"]
    names = [s["id"] for s in m["sections"]]
    assert names == ["bar", "left", "center", "right"]
    basic = [o for o in m["options"] if not o.get("advanced")]
    assert all(o.get("section") in names for o in basic), [o["key"] for o in basic if o.get("section") not in names]
    where = {o["key"]: o["section"] for o in basic}
    assert where["start_here"] == where["appname"] == where["max_titleless"] == "left"
    assert where["clock_place"] == "center" and where["tray_here"] == where["right_split"] == "right"
    assert where["color"] == where["transparency"] == where["style"] == "bar"
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'o.get("section")' in src[src.index("    def _slot_page("):src.index("    def _taskbar_page(")]


def test_the_picture_is_picked_after_the_wallpapers_came():
    """Xfce VM 18/12: the first macOS look on an account downloads the wallpapers in run(); for_mode ran before, saw no
    set and kept "Sóng xanh sáng.jpg", which the downloaded set lacks: a bare navy desktop. for_mode after the download."""
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    body = src[src.index("\ndef run("):]
    body = body[:body.index("\ndef ", 1)]
    assert body.index("download.ensure(download.wanted(mods, sel)") < body.index("for_mode(sel, variant)")


def test_xfce_draws_lotus_again_when_the_mode_changes(monkeypatch):
    """Xfce VM 18/12: mac-light to mac-dark keeps Lotus on "Auto" both times, so fcitx5 never started again and kept
    its black V on the dark top bar. As on Cinnamon (redraw), a new mode or icon set starts it again."""
    import xfce, apply
    calls = []
    monkeypatch.setattr(apply, "set_lotus_icons", lambda value, own=False: False)
    monkeypatch.setattr(apply, "input_method_back_in_tray", lambda applets, restart=False, **k: calls.append(restart))
    monkeypatch.setattr(__import__("glob"), "glob", lambda p: ["lotus.so"])
    xfce.set_lotus("Auto")
    assert calls == []
    xfce.set_lotus("Auto", redraw=True)
    assert calls == [True]


def test_the_launcher_is_as_tall_as_its_home_view():
    """Owner 19/12: at Full HD the launcher of the CaramOS look stood 656 px tall over its groups, about 220 px of it
    empty. Its home view now sets its height: its own natural height, never more than "Cỡ bảng" or the screen allows,
    never under MIN_HEIGHT; a search, a folder or another group keeps that height and scrolls. Still kept tall while
    rows wait to be built (they are longer than the bubble)."""
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    assert "const MIN_HEIGHT = 320;" in js
    fit = re.search(r"\n    _fitHeight\(\) \{.*?\n    \}\n", js, re.S)[0]
    for want in ("this.panel.height = -1;", "this.panel.get_preferred_height(", "Math.min(this._maxHeight",
                 "MIN_HEIGHT", "this._shade.height", "this.bubble.height", "this._rest || this._restId"):
        assert want in fit, want
    # Margins and spacing first (22/12: 4 px short at the first opening after a login, with a scroll bar).
    # From the bubble in: only it learns of a new look while the menu is closed (tests/test_launcher_warm.py).
    assert fit.index("styled(this.bubble);") < fit.index("this.panel.get_preferred_height(")
    opening = re.search(r"\n    open\(\) \{.*?\n    \}\n", js, re.S)[0]
    assert opening.index("this._fitHeight();") < opening.index("this._fold(true);")


def test_the_hyprland_look():
    """Owner 19/12: "Kiểu Hyprland" in Chọn nhanh, light and dark: three islands off the screen's edges (workspace dots
    at the left, the clock alone in the middle, the tray in pills at the right), no Start button (Super opens the
    menu), the launcher square with a lavender line in the middle of the screen, two columns of names without icons in
    a fixed-width font. One time on screen: the Control Center's own goes when the clock is in the middle."""
    for v in ("light", "dark"):
        p = engine.load_preset(f"hypr-{v}")
        assert p["variant"] == v and p["pins"] == []
        t, sm = p["modules"]["taskbar"], p["modules"]["start-menu"]
        assert (t["joined"], t["tasks"], t["workspaces"], t["tray_clock"], t["tray_split"]) == \
            (False, False, "after-start", "center", "groups")
        assert p["modules"]["start-button"]["button"] == "hidden"
        assert (sm["use"], sm["view"], sm["columns"], sm["icon_size"], sm["place"], sm["frame"], sm["font"]) == \
            ("launcher", "list", 2, "none", "center", "square", "Noto Sans Mono")
    css = (ROOT / "look/modules/start-menu/launcher/style.css").read_text(encoding="utf-8")
    square = css[css.index("/*@if frame == 'square'@*/"):]
    assert "border: 2px solid @HYLINE@;" in square and "border-radius: 0;" in square
    quick = (ROOT / "look/modules/control-center/quick/style.css").read_text(encoding="utf-8")
    assert "/*@if CLOCK_MID@*/" in quick and ".caramos-cc-chunk.caramos-cc-chunk-time" in quick
    block = (ROOT / "look/modules/taskbar/blocks/block.css").read_text(encoding="utf-8")
    assert "margin-bottom: @{ INNER + OUTER }@px;" in block
    bar = (ROOT / "look/modules/taskbar/blocks/style.css").read_text(encoding="utf-8")
    assert "/*@if not joined and float and not VERT@*/" in bar


def test_the_macos_tray_draws_solid_icons(tmp_path, monkeypatch):
    """Owner 19/12: the macOS look's tray (Wi-Fi, sound, battery, the question mark) drew MacTahoe's thin outlines,
    thinner and paler than the Windows and Hyprland looks' and than macOS's own. In the account's MacTahoe sets the
    tray's symbolic status icons move aside (status-thin, which no Directories line names), so CaramOS's solid ones
    (Tela-circle, which the sets inherit) draw them; the sets' other icons stay. Once; any other set untouched."""
    import apply
    user = tmp_path / "icons"
    for v in ("light", "dark"):
        for d in ("16", "symbolic"):
            (user / f"caramos-mactahoe-{v}/status/{d}").mkdir(parents=True)
        for name in ("network-wireless-signal-good-symbolic", "battery-full-charging-symbolic",
                     "audio-volume-muted-symbolic", "dialog-question-symbolic", "avatar-default-symbolic",
                     "network-wireless-signal-good", "flameshot-tray"):
            (user / f"caramos-mactahoe-{v}/status/symbolic/{name}.svg").write_text("<svg/>")
        (user / f"caramos-mactahoe-{v}/status/16/audio-volume-high-symbolic.svg").write_text("<svg/>")
        # a sized folder's link to the thin panel drawing, which Xfce's 16 px asked for first (owner 19/12, the VM)
        (user / f"caramos-mactahoe-{v}/status/22").mkdir()
        (user / f"caramos-mactahoe-{v}/status/22/audio-volume-high-panel.svg").write_text("<svg/>")
        (user / f"caramos-mactahoe-{v}/status/22/audio-volume-high-symbolic.svg").symlink_to("audio-volume-high-panel.svg")
    (user / "Tela-circle-light/status/symbolic").mkdir(parents=True)
    (user / "Tela-circle-light/status/symbolic/battery-full-symbolic.svg").write_text("<svg/>")
    monkeypatch.setattr(apply, "USER_ICONS", user)
    monkeypatch.setattr(apply, "icon_cache_again", lambda d: None)
    reloads = []
    monkeypatch.setattr(apply, "icons_reload", lambda: reloads.append(1))
    monkeypatch.setattr(apply, "LIVE", True)
    solid = tmp_path / "tela-question.svg"
    solid.write_text("<svg>solid</svg>")
    monkeypatch.setattr(apply, "SOLID_QUESTION", solid)
    moved = apply.mac_solid_tray()
    status = user / "caramos-mactahoe-light/status"
    assert sorted(p.name for p in (status / "symbolic").iterdir()) == [
        "avatar-default-symbolic.svg", "dialog-question-symbolic.svg", "flameshot-tray.svg",
        "network-wireless-signal-good.svg", "xsi-dialog-question-symbolic.svg"]
    assert not (status / "16/audio-volume-high-symbolic.svg").exists()
    assert (status.parent / "status-thin/16/audio-volume-high-symbolic.svg").exists()
    # the question mark: Tela's solid round one by both names (owner 19/12: not thin, not hicolor's diamond)
    assert (status.parent / "status-thin/symbolic/dialog-question-symbolic.svg").exists()
    for name in ("dialog-question-symbolic.svg", "xsi-dialog-question-symbolic.svg"):
        assert (status / "symbolic" / name).read_text() == "<svg>solid</svg>"
    assert not (status / "22/audio-volume-high-symbolic.svg").is_symlink()
    assert (status / "22/audio-volume-high-panel.svg").exists()
    assert moved == 16 and apply.mac_solid_tray() == 0 and reloads == [1]  # Cinnamon looks them up again, once
    assert (user / "Tela-circle-light/status/symbolic/battery-full-symbolic.svg").exists()
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert src.count("apply.mac_solid_tray()") == 3  # Xfce, Cinnamon, and the login's refresh


def test_the_macos_top_bar_words_are_regular():
    """Owner 19/12: the macOS look's words at the right as on its Xfce top bar, Be Vietnam Pro regular (bold in the
    morning, beside the solid icons), the battery's per cent too."""
    css = (LOOK / "modules/topbar/menubar/style.css").read_text(encoding="utf-8")
    rule = css[css.index(".panel-top .panelRight .applet-label,"):]
    rule = rule[:rule.index("}")]
    assert ".caramos-cc-panel-time" in rule and ".caramos-cc-panel-battery" in rule and "font-weight: normal" in rule
    gap = css[css.index(".panel-top .caramos-cc-indicator {"):]
    assert "spacing: 16px;" in gap[:gap.index("}")]  # as far apart as the icons in the boxes beside them


def test_the_caramos_look_is_like_chromeos():
    """Owner 19/12 (a ChromeOS picture): CaramOS's own look see-through, its shelf a pill 4 px off the edges, the tray
    in round groups, the menu every app in a see-through grid, the star fruit turning, the Super key too. "Bo góc" of
    the whole bar is at most half its height: more cut strip.svg across itself, a second band along the bar."""
    for pid in ("caramos", "caramos-dark"):
        m = engine.load_preset(pid)["modules"]
        assert {k: m["taskbar"][k] for k in GLASS["taskbar"]} == \
            {"bar_transparency": 65, "tray_split": "groups", "float": 4, "bar_radius": 24}
        assert {k: m["start-menu"][k] for k in GLASS["start-menu"]} == \
            {"transparency": 30, "flat": False, "view": "grid", "groups": "folders", "pinned": True}  # owner, 22/12
        assert m["start-button"]["icon"] == "khe-spin"
        sel = engine.resolve(MODS, m, engine.load_preset(pid)["variant"])
        css = engine.compose(MODS, sel, engine.load_preset(pid)["variant"])[0]
        assert "border-image: url(" in css and " 28 28 28 28;" in css  # float 4 + radius 24
    wide = bar_css({"float": 4, "bar_radius": 32, "joined": True}, "light")[0]
    assert " 28 28 28 28;" in wide  # 32 on a 48 px bar: 24, half of it
    ext = (LOOK / "extension/caramos-look@caramos/extension.js").read_text(encoding="utf-8")
    assert "menu.connect('open-state-changed', (m, open) => { if (open) spin(applet); })" in ext


def test_the_desktop_labels_are_white_as_on_macos():
    """Owner 19/12 ("làm như macOS"): the names under the desktop's icons are white with a dark shadow over any picture,
    and a picked one sits in a rounded box of the accent colour, on Cinnamon (Nemo) and Xfce (xfdesktop) alike."""
    for tone in ("light", "dark"):
        rule = engine.DESKTOP_LABELS[tone]
        assert "color: #ffffff;" in rule and "rgba(0, 0, 0, 0.9)" in rule
        assert ".nemo-desktop.nemo-canvas-item:selected {" in rule and "border-radius: 6px;" in rule
        xfce = engine.XFCE_DESKTOP_LABELS.format(**engine.XFCE_LABEL_COLOURS[tone])
        label = xfce[xfce.index("XfdesktopIconView.view.label {"):]
        assert "color: #ffffff;" in label[:label.index("}")]
        # 1.7.0's test: on a pale picture one soft shadow below the letters was not enough to read them by. An edge on
        # every side, the same on both desktops.
        for text in (rule, label[:label.index("}")]):
            assert engine.LABEL_SHADOW in text
        assert engine.LABEL_SHADOW.count("0 0 2px rgba(0, 0, 0, 0.9)") == 2
        assert "border-radius: 6px;" in xfce[:xfce.index("XfdesktopIconView.view:active")]


def test_flameshots_tray_icon_is_solid_in_caramos_sets(tmp_path, monkeypatch):
    """Owner 21/12: Flameshot's tray icon was faint on the CaramOS look: Tela-circle draws it #505050 with one flame at
    30 %, where the tray's other icons are near black. The account's copy of each Tela-circle set gets it with both
    flames whole, in the tray's colour of the set. Once: nothing made the second time."""
    import apply
    system = tmp_path / "usr-icons"
    drawn = ('<svg xmlns="http://www.w3.org/2000/svg"><style id="current-color-scheme">'
             '.ColorScheme-Text { color:#505050; } .ColorScheme-Highlight { color:#4285f4; }</style>'
             '<path style="fill:currentColor;opacity:0.3" class="ColorScheme-Text" d="M1"/>'
             '<path style="fill:currentColor" class="ColorScheme-Text" d="M2"/></svg>')
    for t, size in (("Tela-circle-light", "22"), ("Tela-circle-light", "24@2x"), ("Tela-circle-dark", "22")):
        (system / t / size / "panel").mkdir(parents=True, exist_ok=True)
        text = drawn if t.endswith("light") else drawn.replace("#505050", "#dfdfdf")
        (system / t / size / "panel" / "flameshot-tray.svg").write_text(text)
    user = tmp_path / "icons"
    monkeypatch.setattr(apply, "USER_ICONS", user)
    monkeypatch.setattr(apply, "SYSTEM_ICONS", system)
    monkeypatch.setattr(apply, "LIVE", False)
    assert apply.solid_flameshot_tray() == 3
    light = (user / "Tela-circle-light/22/panel/flameshot-tray.svg").read_text()
    assert "opacity" not in light and "#505050" not in light and "color:#212121" in light and 'd="M1"' in light
    assert (user / "Tela-circle-light/24@2x/panel/flameshot-tray.svg").is_file()
    dark = (user / "Tela-circle-dark/22/panel/flameshot-tray.svg").read_text()
    assert "opacity" not in dark and "color:#f5f5f5" in dark
    assert not (user / "Tela-circle").exists()
    assert apply.solid_flameshot_tray() == 0


def test_caramos_apps_are_round_in_the_round_icon_set(tmp_path, monkeypatch):
    """Owner 19/12: "bộ icon của mình làm luôn bộ tròn": in CaramOS's own icon set (Tela-circle, every icon a circle)
    CaramOS's apps lose their squircle tile corners: the same picture cut to the circle inside its tile, in the
    account's copy of each Tela-circle set the computer has. Made again when the app's icon changes."""
    import os
    import apply
    sys_icons = tmp_path / "hicolor"
    (sys_icons / "512x512/apps").mkdir(parents=True)
    (sys_icons / "scalable/apps").mkdir(parents=True)
    (sys_icons / "512x512/apps/caramos-help.png").write_bytes(b"\x89PNG fake")
    (sys_icons / "scalable/apps/caramos-app-center.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    (sys_icons / "512x512/apps/caramos-logo.png").write_bytes(b"\x89PNG logo")  # the logo is no app
    system = tmp_path / "usr-icons"
    for t in ("Tela-circle-light", "Tela-circle-dark"):
        (system / t).mkdir(parents=True)  # Tela-circle itself is not on this computer
    user = tmp_path / "icons"
    monkeypatch.setattr(apply, "USER_ICONS", user)
    monkeypatch.setattr(apply, "HICOLOR", sys_icons)
    monkeypatch.setattr(apply, "SYSTEM_ICONS", system)
    monkeypatch.setattr(apply, "LIVE", False)
    made = apply.round_app_icons()
    assert sorted(made) == ["caramos-app-center", "caramos-help"]
    for t in ("Tela-circle-light", "Tela-circle-dark"):
        icon = (user / t / "scalable/apps/caramos-help.svg").read_text()
        assert '<circle cx="256" cy="256" r="237"/>' in icon and "data:image/png;base64," in icon
        assert "data:image/svg+xml;base64," in (user / t / "scalable/apps/caramos-app-center.svg").read_text()
        assert not (user / t / "scalable/apps/caramos-logo.svg").exists()
    assert not (user / "Tela-circle").exists()
    assert apply.round_app_icons() == []  # made once
    later = (sys_icons / "512x512/apps/caramos-help.png")
    later.write_bytes(b"\x89PNG new")
    os.utime(later, (later.stat().st_mtime + 60,) * 2)
    assert apply.round_app_icons() == ["caramos-help"]  # the app's icon changed: made again
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert src.count("apply.round_app_icons()") == 3  # Xfce, Cinnamon, and the login's refresh


def test_the_windows_question_mark_is_solid_and_round(tmp_path, monkeypatch):
    """Owner 19/12 ("windows xấu quá, cái dấu hỏi chấm nó cứ mỏng dính"): in the Windows look's Fluent sets the
    question mark is Tela's solid round one too, by both names; Fluent's thin ring goes aside. Once."""
    import apply
    user = tmp_path / "icons"
    for theme in apply.FLUENT_SETS:
        (user / theme / "symbolic/status").mkdir(parents=True)
        for name in ("dialog-question-symbolic", "xsi-dialog-question-symbolic", "network-wireless-symbolic"):
            (user / theme / f"symbolic/status/{name}.svg").write_text("<svg>thin</svg>")
    solid = tmp_path / "tela-question.svg"
    solid.write_text("<svg>solid</svg>")
    monkeypatch.setattr(apply, "USER_ICONS", user)
    monkeypatch.setattr(apply, "SOLID_QUESTION", solid)
    monkeypatch.setattr(apply, "icon_cache_again", lambda d: None)
    reloads = []
    monkeypatch.setattr(apply, "icons_reload", lambda family="mactahoe": reloads.append(family))
    monkeypatch.setattr(apply, "LIVE", True)
    assert apply.mac_solid_tray() == 4 and apply.mac_solid_tray() == 0 and reloads == ["fluent"]
    for theme in apply.FLUENT_SETS:
        status = user / theme / "symbolic/status"
        for name in ("dialog-question-symbolic.svg", "xsi-dialog-question-symbolic.svg"):
            assert (status / name).read_text() == "<svg>solid</svg>"
            assert (status.parent / "status-thin" / name).read_text() == "<svg>thin</svg>"
        assert (status / "network-wireless-symbolic.svg").read_text() == "<svg>thin</svg>"  # the rest as Windows draws it


def test_the_windows_tray_icons_are_evenly_apart_on_cinnamon():
    """Owner 19/12 ("windows xấu quá"): on a bar whose right side is one piece (the Windows look) the Control Center's
    icons 16 px apart, as far as the tray's; the pills of CaramOS and Hyprland keep their own."""
    css = (LOOK / "modules/taskbar/blocks/style.css").read_text(encoding="utf-8")
    rule = css[css.index("/*@if tray_split == 'one'@*/"):]
    assert ".panel-@POS@ .caramos-cc-indicator {\n  spacing: 16px;" in rule[:rule.index("/*@end@*/")]
    assert engine.load_preset("win-dark")["modules"]["taskbar"].get("tray_split", "one") == "one"
    assert engine.load_preset("caramos-dark")["modules"]["taskbar"]["tray_split"] == "groups"


def test_as_in_the_settings_says_which_font(tmp_path, monkeypatch):
    """Owner 19/12 (Phông chữ): "ghi là như cài đặt... thì là cài đặt gì font gì chứ". The choices that keep the
    account's own font name it: the family, the size, the monospace family, read from the account's settings, or from
    what a look's pick replaced while one is on (follow_font's mark)."""
    import apply
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    now = {"font": "Be Vietnam Pro 10", "mono": "DejaVu Sans Mono 11"}
    monkeypatch.setattr(engine, "current_fonts", lambda: dict(now))
    monkeypatch.setattr(apply, "FONT_MARK", tmp_path / "font.json")
    monkeypatch.setattr(apply, "MONO_MARK", tmp_path / "mono.json")
    assert engine.own_value("font-family") == "Be Vietnam Pro"
    assert engine.own_value("font-size") == "10"
    assert engine.own_value("mono-family") == "DejaVu Sans Mono"
    # a look's pick is on: the account's own is the one it replaced
    now["font"] = "Noto Sans 10"
    apply.FONT_MARK.write_text(json.dumps({"before": "Ubuntu 11", "wrote": "Noto Sans 10"}))
    assert (engine.own_value("font-family"), engine.own_value("font-size")) == ("Ubuntu", "11")
    assert engine.own_value("nothing") == ""
    # fontconfig's names for "the default one" say which font they are (Xfce's own default is "Monospace 10")
    now["mono"] = "Monospace 10"
    monkeypatch.setattr(engine, "fc_family", lambda name: {"Monospace": "DejaVu Sans Mono"}.get(name, name))
    assert engine.own_value("mono-family") == "DejaVu Sans Mono"
    mod = MODS["fonts"]["fonts"]
    owns = {o["key"]: o.get("own") for o in mod["options"]}
    assert owns == {"font": "font-family", "font_size": "font-size", "mono_font": "mono-family",
                    "title": "title-family"}
    now["title"] = "Be Vietnam Pro Medium 10"  # "Như CaramOS": the one the window style set
    assert engine.own_value("title-family") == "Be Vietnam Pro Medium"
    src = (LOOK / "customize.py").read_text(encoding="utf-8")
    # Owner 20/12: "Như trong cài đặt" and "Đang dùng Be Vietnam Pro" under it said nothing. The drop-down itself says
    # what the account has: "Be Vietnam Pro (mặc định của máy)"; the part's line in the list says the font too.
    import customize
    monkeypatch.setattr(customize.engine, "current_fonts", lambda: dict(now))
    now.update(font="Be Vietnam Pro 10", mono="DejaVu Sans Mono 11")
    apply.FONT_MARK.unlink(missing_ok=True)
    opts = {o["key"]: o for o in mod["options"]}
    words = {k: [customize.choice_words(o, c) for c in o["choices"]] for k, o in opts.items()}
    assert words["font"][0] == "Be Vietnam Pro (mặc định của máy)"
    assert words["font_size"][0] == "Cỡ 10 (mặc định của máy)"
    assert words["mono_font"][0] == "DejaVu Sans Mono (mặc định của máy)"
    assert words["title"][0] == "Như CaramOS (Be Vietnam Pro Medium)"
    assert words["font"][1:] == [c["label"]["vi"] for c in opts["font"]["choices"][1:]]  # the others as they are
    assert "labels = [choice_words(o, c) for c in o[\"choices\"]]" in src and "return own_in_use(o, value) or" in src
    assert "in_use_words" not in src and "subtitle=about, **plain," in src
    # whole in the drop-down (Adw.ComboRow's own cut them at about 20 letters), the chosen one marked in its list
    assert "row.set_factory(whole_words_factory())" in src and "row.set_list_factory(choice_list_factory())" in src


def test_every_patch_on_a_bar_has_the_bars_shape():
    """Owner 19-20/12 ("hover hình tròn bên này, hình vuông bên kia"; "xfce PHẢI GIỐNG CINNAMON"): on Cinnamon "Hôm nay"
    lit the bar's whole height and had more room on its right, the Start button among the apps lit the bar's whole
    height too, the top bar's patches were square (a rule of its zones, more specific than the 6 px corners) and the
    Start button there touched the screen's edge. Each now has the shape docs/design-system.md gives it: "Hôm nay" as
    the tray's items, 8 px either side (on Xfce in gtk.css, above the plugin's own padding); Start as an app's tile;
    the top bar's patches round, 2 px apart, the first one 8 px off the screen's edge."""
    p = engine.load_preset("win-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    css, gtk = engine.compose(MODS, sel, "light", build=False)[:2]
    assert ".panel-bottom .applet-box.caramos-today {\n  margin-top: 4px;\n  margin-bottom: 4px;" in css
    assert ".panel-top .caramos-today { padding: 0 8px; margin-left: 4px; }" in css and "12px 0 8px" not in css
    assert "caramos-today-button.caramos-cc-today {\n  padding: 0 8px;" in gtk
    # Start: the tile T = 24 + 2 * 12 - 9 = 39 px in the middle of the 47 px under the bar's line, its middle 33 px lit;
    # in the bar's middle 4 px before it, as an app's button has round its tile (B24)
    start = css[css.index(".panel-bottom .applet-box.cinnamenu-json-applet,"):]
    assert start.split("}")[0].endswith("{\n  margin: 7px 0 7px 4px;\n  padding: 0 4px;\n  border-radius: 6px;\n")
    alone = engine.compose(MODS, engine.resolve(MODS, engine.load_preset("caramos")["modules"], "light"), "light",
                           build=False)[0]
    # Start alone at the end of a joined bar (the CaramOS look): a 44 px circle round the khế, as Xfce's ring (owner
    # 15/12: no square patch), not the bar's whole height
    alone = alone[alone.index(".panel-bottom .applet-box.cinnamenu-json-applet,"):].split("}")[0]
    assert "margin: 2px 4px;" in alone and "padding: 0 4px;" in alone and "border-radius: 999px;" in alone
    p = engine.load_preset("mac-light")
    css = engine.compose(MODS, engine.resolve(MODS, p["modules"], "light"), "light", build=False)[0]
    assert ".panel-top .applet-box {\n  border-radius: 6px;\n  padding: 0 8px;\n  margin: 2px 1px;" in css
    square = css[css.index("/* Square zones;"):].split("}")[0]
    assert "border-radius: 0" in square and ".applet-box" not in square.split("*/")[1]
    assert ".panel-top .panelLeft {\n  padding-left: 8px;" in css


def test_an_app_s_icon_is_in_the_middle_of_its_tile_on_both():
    """QA 20/12 (CaramOS and Windows looks, the VMs at 1280x800): the lit tile behind an app was the top T - 5 px of its
    T px button, the icon in the middle of the button: on Cinnamon the icon 6 px from the tile's top and 1 from its
    bottom, its 32 px box 1.5 px past it (CaramOS); on Xfce the icon in the middle of the tile, 2.5 px above the
    tray, the clock and the khế. The tile is now T - 6 px in the middle of the button, round the icon, on both, and the
    running app's mark under it."""
    for pid, variant in (("caramos", "light"), ("win-light", "light"), ("win-dark", "dark")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        env = blocks_svg_env(sel)
        t = env["T"]
        hover = engine.render((ROOT / "look/modules/taskbar/blocks/h-h.svg.in").read_text(encoding="utf-8"), env, "h")
        assert f'y="3" width="{int(sel["taskbar"]["apps_icon"]) + 8}" height="{t - 6}"' in hover, pid
        assert 3 + (t - 6) / 2 == t / 2  # the tile's middle is the button's, where the icon is
        xfce = engine.compose_xfce(MODS, sel, variant)
        dock = xfce[re.search(r"#docklike-plugin button \{\n(  margin: [^\n]*\n)?  padding: 0 4px;\n  border-width:",
                              xfce).start():]
        dock = dock.split("}")[0]
        top, bottom = (int(v) for v in re.search(r"border-width: (\d+)px \d+px (\d+)px;", dock).groups())
        # Xfce's tile in the middle of the bar too: as far from both its sides, the bar's line (Windows) the 1 px more
        assert top - bottom in (0, 1, -1), (pid, top, bottom)


def test_the_sweep_destroys_an_applet_only_after_cinnamons_flash():
    """VM 20/12, a look switch (Windows -> CaramOS): the Control Center was reloaded (Cinnamon flashes an applet 300 ms
    after it adds one, reading its actor then: applet.js on_applet_added_to_panel_internal; finishExtensionLoad adds a
    reloaded applet that way) and moved on the bar before the flash. The sweep (#200) destroyed the old actor at once,
    the flash read a disposed StBoxLayout ("has been already disposed", "st_widget_get_theme_node called on the widget
    ... not in the stage") and Cinnamon died into its fallback mode. Reproduced in the VM: reload then move the Control
    Center in one turn; with the sweep off nothing. The actor now goes a second later, at low priority (after every
    default-priority source of that turn, the flash among them), and only if it is still off every bar and alive."""
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    sweep = js.split("function sweepApplet(", 1)[1].split("\nfunction ", 1)[0]
    assert ".destroy()" not in sweep.split("menu.destroy();", 1)[1], "the actor is destroyed later, not in the sweep"
    assert "sweepActorLater(uuid, applet);" in sweep
    later = js.split("function sweepActorLater(", 1)[1].split("\nfunction ", 1)[0]
    assert "GLib.timeout_add(GLib.PRIORITY_LOW, SWEEP_DELAY," in later
    assert int(re.search(r"const SWEEP_DELAY = (\d+);", js).group(1)) >= 1000
    assert "connect('destroy'" in later and "getRunningInstancesForUuid(uuid).includes(applet)" in later
    assert "!actor.get_parent()" in later and "actor.destroy();" in later


def test_the_hyprland_look_has_no_desktop_icons():
    """Owner 20/12 (the shots of every look): "hyprland thì nên ẩn luôn ứng dụng ngoài desktop". Hyprland has no desktop
    icons; both Hyprland looks turn them off (Cinnamon: Nemo's desktop-layout, Xfce: /desktop-icons/style 0)."""
    for name in ("hypr-light", "hypr-dark"):
        preset = json.loads((LOOK / "presets" / f"{name}.json").read_text())
        assert preset["modules"]["wallpaper"].get("icons") is False, name
        sel = engine.resolve(MODS, preset["modules"], preset["variant"])
        assert engine.desktop_look(sel).get("desktop-icons") is False, name


def test_the_launcher_s_cells_fit_inside_its_frame():
    """Owner 20/12 (Hyprland, "Khung bảng: Vuông"): the line under the search box ran 13 px past the frame's right
    side, and the scroll bar with it. The cells were sized for a 1 px frame and a 12 px scroll bar; the square frame
    is 2 px and the theme's bar 21 px (Cinnamon VM: the scroll view asked 633 px in a 620 px panel). launcher.js
    sizes them from the frame and the bar it is drawn with, once they are styled."""
    js = (LOOK / "launcher.js").read_text(encoding="utf-8")
    cells = js[js.index("    _cells(width"):js.index("\n    }\n", js.index("    _cells(width"))]
    assert "frame" in cells and "bar" in cells and "BAR" not in cells
    build = js[js.index("    _build(mon, barH)"):js.index("\n    }\n", js.index("    _build(mon, barH)"))]
    # Styled first (on the stage), then measured, then the cells: the rows are built after _build.
    assert build.index("Main.uiGroup.add_child(this.actor)") < build.index("this._cells(")
    for want in ("get_theme_node()", "get_border_width(St.Side.LEFT)", "get_border_width(St.Side.RIGHT)",
                 "this.scroll.vscroll.get_preferred_width(-1)"):
        assert want in build, want
    # The square frame has no line under the search box, as on Xfce (the plugin draws none): the rule beats the
    # square frame's .caramos-ln-line, which came after it.
    css = (LOOK / "modules/start-menu/launcher/style.css").read_text(encoding="utf-8")
    square = css[css.index("/*@if frame == 'square'@*/"):]
    assert ".caramos-ln-line.caramos-ln-top-line { background-color: transparent; }" in square


def test_the_caramos_looks_have_the_windows_look_s_fonts_and_pointer():
    """Owner 20/12 ("phông chữ và con trỏ chuột trên bản win đẹp quá"): CaramOS, light and dark, set the fonts and
    the mouse pointer as the Windows look does (window titles "Thường, nhỏ", the pointer drawn
    like Windows 11's since 22/12: "nhớ đem qua")."""
    for caramos, win in (("caramos", "win-light"), ("caramos-dark", "win-dark")):
        mine, theirs = engine.load_preset(caramos)["modules"], engine.load_preset(win)["modules"]
        assert mine["fonts"] == theirs["fonts"]
        assert mine["cursor"] == theirs["cursor"] == {"use": "win11"}


def test_the_star_fruit_turns_on_a_machine_without_a_graphics_driver():
    """Owner 20/12 (a Cinnamon VM): pointing at the star fruit or clicking it did not turn it. Cinnamon turns its
    animations off when the CPU draws the desktop (Main.animations_enabled false, main.js) and "Chuyển động: Tự động"
    picks Tắt there too, so spin() returned at once. The turn is the Start button's own mark, 300 ms on a 22 px icon:
    it asks for its animation (animationRequired) and stops only when the user picked "Tắt" in CaramOS Looks."""
    ext = (LOOK / "extension/caramos-look@caramos/extension.js").read_text(encoding="utf-8")
    spin = ext[ext.index("function spin(applet)"):ext.index("\n}\n", ext.index("function spin(applet)"))]
    assert "Main.animations_enabled" not in spin and "motionOff()" in spin
    assert spin.count("animationRequired: true") == 3  # the turn, the grow and the shrink
    off = ext[ext.index("function motionOff()"):ext.index("\n}\n", ext.index("function motionOff()"))]
    assert "'motion.json'" in ext and "choice === 'off'" in off


def test_a_closed_fold_inside_an_open_one_shows_a_closed_arrow():
    """Owner 20/12: "Cả thanh", "Nâng cao" and the other folds only opened, a second click did not seem to close them.
    It did; but libadwaita turns the arrows of every row under an open fold up and green
    (row.expander:checked image.expander-row-arrow), so the closed "Nâng cao" inside "Cả thanh" kept the open arrow.
    The app's CSS turns a closed fold's arrow under an open one down and grey, as libadwaita draws a closed one."""
    import customize
    css = customize.CSS.decode()
    for want in ("row.expander:checked row.expander:not(:checked) image.expander-row-arrow:dir(ltr) {\n"
                 "  -gtk-icon-transform: rotate(0.5turn); opacity: 0.55; }",
                 "row.expander:checked row.expander:not(:checked) image.expander-row-arrow:dir(rtl) {\n"
                 "  -gtk-icon-transform: rotate(-0.5turn); opacity: 0.55; }",
                 "row.expander:checked row.expander:not(:checked) image.expander-row-arrow:not(:disabled) "
                 "{ color: inherit; }"):
        assert want in css, want


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_the_start_menus_find_the_files_of_the_home_folder():
    """Owner 20/12: a picture named "2026…" in the home folder, and "2026" in the Windows 11 Start ("Tìm ứng dụng, cài
    đặt và tệp") found nothing: it looked only at the recent files. Every Start menu CaramOS Looks draws (Windows 11,
    the launcher, Launchpad) now finds the files of the home folder too, as the classic Start Menu (Cinnamenu, its
    home-folder search) does, without holding a key: the walk starts once typing pauses, reads the folders with Gio's
    async calls at low priority, stops at the next key or when the menu closes, stays out of hidden folders and other
    file systems, and is capped; the apps show at once."""
    js = (LOOK / "homesearch.js").read_text(encoding="utf-8")
    for want in ("enumerate_children_async(ATTRS, Gio.FileQueryInfoFlags.NOFOLLOW_SYMLINKS, GLib.PRIORITY_LOW, cancel,",
                 "en.next_files_async(BATCH, GLib.PRIORITY_LOW, cancel,", "this._cancel.cancel();",
                 "GLib.timeout_add(GLib.PRIORITY_DEFAULT, DELAY,", "info.get_attribute_uint32('unix::device') === device",
                 "name.startsWith('.')", "folders >= MAX_FOLDERS", "Gio.AppInfo.launch_default_for_uri(uri, null);"):
        assert want in js, want
    for blocking in ("enumerate_children(", "next_file(", "query_info(", "file_get_contents", ".exists()"):
        assert blocking not in js, blocking  # only their _async forms
    for name in ("winstart.js", "launcher.js", "launchpad.js"):
        menu = (LOOK / name).read_text(encoding="utf-8")
        assert "require('./homesearch')" in menu and "this._files.search(q);" in menu and \
            "this._files.stop();" in menu, name
    ws = (LOOK / "winstart.js").read_text(encoding="utf-8")
    assert "recentFiles(60).filter(" not in ws  # the recent files read once per opening, not at each key
    assert 'copy_in(HERE / "homesearch.js", d / "homesearch.js")' in (LOOK / "apply.py").read_text(encoding="utf-8")
    check = """
const h = require(process.argv[1]);
const f = (name, modified) => ({folded: name, modified, uri: 'file:///home/a/' + name});
const found = [f('anh 2026 tet.jpg', 5), f('2026-12-20.png', 1), f('bao cao 2025.odt', 9)].filter(x => h.matches(['2026'], x.folded));
console.log(JSON.stringify({
    order: h.order(found, '2026').map(x => x.folded),
    words: h.matches(['bao', '2025'], 'bao cao 2025.odt') && !h.matches(['bao', '2026'], 'bao cao 2025.odt'),
    none: h.matches([], 'x'),
    merged: h.merge([f('2026-12-20.png', 1)], found, 6).map(x => x.folded),
    limits: [h.DELAY, h.MIN_LENGTH, h.MAX_DEPTH, h.MAX_FOLDERS, h.SHOW]}));"""
    r = subprocess.run(["node", "-e", check, str(LOOK / "homesearch.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    out = json.loads(r.stdout)
    assert out["order"] == ["2026-12-20.png", "anh 2026 tet.jpg"]  # the name starting with it first, then the newest
    assert out["words"] is True and out["none"] is False
    assert out["merged"] == ["2026-12-20.png", "anh 2026 tet.jpg"]  # each file once, the recent first
    assert out["limits"] == [250, 2, 6, 4000, 6]


def test_the_empty_desktop_window_is_not_painted_for_ever():
    """No icons on the desktop (the Hyprland look: desktop-layout false::false): Nemo's empty see-through desktop window
    kept Muffin painting the screen 5 times a second, 60-70 % of a CPU on llvmpipe (VM 20/12). The extension makes its
    actor fully transparent while the layout is false::false (not hidden: no right-click menu then), opaque again
    otherwise and when it is turned off."""
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "blank.settings.get_string('desktop-layout') === 'false::false'" in js
    assert "w.get_window_type() === Meta.WindowType.DESKTOP && w.get_wm_class() === 'Nemo-desktop'" in js
    enable = js[js.index("function enable()"):js.index("function disable()")]
    disable = js[js.index("function disable()"):]
    assert "blankEnable();" in enable and "blankDisable();" in disable
    assert "for (const actor of blankActors()) actor.opacity = empty ? 0 : 255;" in js
    assert "for (const actor of blankActors()) actor.opacity = 255;" in js and ".hide()" not in js[js.index("function blankActors"):]


def test_tray_icons_make_no_mipmaps():
    """A tray icon that never changes (flameshot's) kept Muffin repainting it 5 times a second where the stage drew it
    15.9999 px wide (VM 21/12): the textures of override-redirect windows (tray icons, menus, tooltips) make no
    mipmaps, for the windows there when the extension starts and every new one; turned off, they make them again."""
    js = (LOOK / "extension" / engine.EXT_UUID / "extension.js").read_text(encoding="utf-8")
    assert "if (texture) texture.set_create_mipmaps(on);" in js
    assert "noMipId = global.display.connect('window-created', (d, w) => noMipWindow(w));" in js
    assert "if (!w.is_override_redirect()) return;" in js
    enable = js[js.index("function enable()"):js.index("function disable()")]
    disable = js[js.index("function disable()"):]
    assert "noMipEnable();" in enable and "noMipDisable();" in disable
    assert "if (a.get_meta_window().is_override_redirect()) noMip(a, true);" in js


def test_the_app_name_says_desktop_with_no_window_as_on_xfce():
    """docs/xfce-plugin-spec-appname.md: "Màn hình nền" on the desktop or with no window at all, on both editions. Cinnamon
    shows no window as focused after logging in or applying a look, where xfwm4 makes the desktop the active window:
    the top bar of the macOS and Unity looks said "Màn hình nền" on Xfce and nothing on Cinnamon (21/12)."""
    applet = (ROOT / "applets" / "caramos-appname@caramos" / "applet.js").read_text(encoding="utf-8")
    update = applet[applet.index("    _update() {"):]
    update = update[:update.index("\n    }\n")]
    first = update.index("tr('Màn hình nền', 'Desktop')")
    assert first < update.index("if (w"), update  # the name before any window is looked at: none says "Màn hình nền"


def test_the_chooser_page_is_reusable():
    """CaramOS's first-login welcome (caramos-ota, 1.6.0) shows "Bạn quen dùng máy nào?" as its second step, after
    Driver Check, in one window. So the chooser is a page (ChooserPage, a Gtk.Box) with a thin window around it
    (Chooser) that keeps today's chooser. The window owns the pid file the App Center and Driver Check wait for; the
    page only takes the Looks marks away."""
    import ast
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    assert "ChooserPage" in classes and "Chooser" in classes
    assert ast.unparse(classes["ChooserPage"].bases[0]) == "Gtk.Box"
    page, window = ast.unparse(classes["ChooserPage"]), ast.unparse(classes["Chooser"])
    assert "ChooserPage(" in window
    assert "OPEN_MARK" not in page and "OPEN_MARK.write_text" in window
    for method in ("def finish(self, done)", "def forget(self)"):
        assert method in page
    assert "untouched" in page and "busy" in page


def test_the_chooser_opens_on_dark_pictures():
    """Owner 21/12 ("Mặc định là bây giờ là để dark mode", then "Mọi trường hợp bật sẵn Tối"): the chooser opens with
    Tối pressed and the dark pictures, also on an account an update invited with a light look on screen. What it shows
    is self.view; the look on screen stays until a card or Sáng/Tối is pressed, and a card goes on in the half shown."""
    src = (LOOK / "firstrun.py").read_text(encoding="utf-8")
    init = src[src.index("class ChooserPage"):src.index("    @property\n    def untouched")]
    assert 'self.view = "dark"' in init
    assert '(self.dark if self.view == "dark" else self.light).set_active(True)' in init
    assert "self._choose(family=f, half=self.view)" in init
    show = src[src.index("    def _show(self):"):src.index("    def _on_half(")]
    assert 'PREVIEWS / f"{f}-{self.view}.jpg"' in show
    on_half = src[src.index("    def _on_half("):src.index("    def _choose(")]
    assert "self.view = " in on_half


def test_looks_is_a_beta_in_its_title_only():
    """Owner, 22/12/2026: "(beta)" in the title is enough; no banner, and feedback goes through CaramOS's own way."""
    app = (LOOK / "customize.py").read_text(encoding="utf-8")
    assert 'Adw.NavigationPage(title=tr("CaramOS Looks (beta)"))' in app
    assert "beta_banner" not in app and "win.feedback" not in app and "caramos-help" not in app
    assert "CaramOS Looks (beta)" in (LOOK / "firstrun.py").read_text(encoding="utf-8")


def test_caramos_classic_in_the_dark(monkeypatch, tmp_path):
    """24/12: "Tối" did nothing on "CaramOS cổ điển": the window took both halves for the same desktop, and on Cinnamon
    the engine put the light one back whatever was picked. Its dark half is Control Center's: theme, icons, mode and
    CaramOS's own wallpaper; a picture of the person's own stays."""
    import apply
    dark = {"theme": "Cinnamon-Delight-Dark", "icons": "Tela-circle-dark", "cursor": "c"}
    orig = {"menu": {}, "pins": [], "calendar": {}, "gs": {
        "org.x.apps.portal color-scheme": "'default'", "org.gnome.desktop.interface color-scheme": "'prefer-dark'",
        engine.OWN_WALLPAPER_KEY: "'file:///h/mine.png'"}}
    look = apply.caramos(orig, dark, True)
    assert {k: look[k] for k in dark} == dark
    assert look["gs"]["org.x.apps.portal color-scheme"] == "'prefer-dark'" and \
        look["gs"][engine.OWN_WALLPAPER_KEY] == "'file:///h/mine.png'"
    assert apply.caramos(orig, dark, True, "file:///night.jpg")["gs"][engine.OWN_WALLPAPER_KEY] == "'file:///night.jpg'"
    light = apply.caramos(orig)
    assert light["theme"] == "Cinnamon-Delight" and \
        light["gs"]["org.gnome.desktop.interface color-scheme"] == "'default'"
    assert orig["gs"]["org.x.apps.portal color-scheme"] == "'default'"  # what is kept does not change

    # Control Center turns it without a record: the record's half is the one of the theme in use.
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    monkeypatch.setattr(apply, "gs_now", lambda s, k: "Cinnamon-Delight-Dark")
    assert engine.as_shown(engine.OWN)["variant"] == "dark" and engine.OWN["variant"] == "light"
    monkeypatch.setattr(apply, "gs_now", lambda s, k: "Mint-Y")  # another theme by hand: as the record says
    assert engine.as_shown({**engine.OWN, "variant": "dark"})["variant"] == "dark"
    other = {"restore": False, "variant": "light"}
    assert engine.as_shown(other) is other


def test_root_leaves_no_byte_code_behind(tmp_path):
    """`engine.py system` runs as root in /usr/share. Python takes a .pyc that a full drive cut short for a whole one, and
    every later run that imports the module then ends in "marshal data too short", also once there is room again."""
    look = tmp_path / "look"
    look.mkdir()
    for f in (*LOOK.glob("*.py"), *LOOK.glob("*.json")):
        shutil.copy2(f, look / f.name)
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX")}
    done = subprocess.run([sys.executable, "-I", str(look / "engine.py"), "system"], capture_output=True, text=True,
                          env={**env, "HOME": str(tmp_path)})
    assert "engine.py system" in done.stderr and "Traceback" not in done.stderr
    assert not list(tmp_path.rglob("__pycache__"))
