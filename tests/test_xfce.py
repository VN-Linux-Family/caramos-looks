"""Tùy biến on Xfce (look/xfce.py, design 7.12): the theme layer, and the settings a look writes through
xfconf-query, against a fake xfconf with CaramOS Xfce's defaults."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "xfce.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import apply  # noqa: E402
import engine  # noqa: E402
import xfce  # noqa: E402

MODS = engine.load_modules()

# CaramOS Xfce's system defaults (/etc/xdg/caramos-xfce/.../xfce-perchannel-xml), the ones a look touches.
DEFAULTS = {
    ("xsettings", "/Net/ThemeName"): "Cinnamon-Delight",
    ("xsettings", "/Net/IconThemeName"): "Tela-circle-light",
    ("xsettings", "/Gtk/CursorThemeName"): "Bibata-Modern-Classic",
    ("xsettings", "/Gtk/FontName"): "Be Vietnam Pro 10",
    ("xfwm4", "/general/theme"): "Cinnamon-Delight",
    ("xfwm4", "/general/button_layout"): "O|HMC",
    ("xfwm4", "/general/title_font"): "Be Vietnam Pro Bold 10",
    ("xfwm4", "/general/shadow_opacity"): "50",
    ("xfce4-panel", "/plugins/plugin-1"): "whiskermenu",
    ("xfce4-panel", "/plugins/plugin-1/button-icon"): "/usr/share/pixmaps/caramos-logo.png",
    ("xfce4-panel", "/panels"): ["1", "2", "3"],
    ("xfce4-panel", "/panels/panel-1/position"): "p=8;x=0;y=0",
    ("xfce4-panel", "/panels/panel-1/plugin-ids"): ["1"],
    ("xfce4-panel", "/panels/panel-2/position"): "p=10;x=0;y=0",
    ("xfce4-panel", "/panels/panel-2/plugin-ids"): ["2"],
    ("xfce4-panel", "/panels/panel-3/position"): "p=4;x=0;y=0",
    ("xfce4-panel", "/panels/panel-3/plugin-ids"): ["3", "5", "6", "15"],
    ("xfce4-panel", "/plugins/plugin-2"): "docklike",
    ("xfce4-panel", "/plugins/plugin-15"): "caramos-show-desktop",
}
DOCKLIKE_RC = "[user]\npinned=firefox;nemo;caramos-app-center;xfce-settings-manager;\nforceIconSize=true\niconSize=32\n" \
              "indicatorStyle=1\ninactiveIndicatorStyle=1\nindicatorOrientation=1\nshowPreviews=false\n"


class Xfconf:
    """xfconf-query over a dict: the account's own values on top of the system's."""

    def __init__(self):
        self.own = {}
        self.calls = []

    def value(self, ch, p):
        return self.own.get((ch, p), DEFAULTS.get((ch, p)))

    def __call__(self, *args):
        self.calls.append(args)
        a = list(args)
        ch = a[a.index("-c") + 1]
        p = a[a.index("-p") + 1] if "-p" in a else "/"
        ok = subprocess.CompletedProcess(args, 0, "", "")
        if "-l" in a:
            names = sorted({q for c, q in [*self.own, *DEFAULTS] if c == ch and q.startswith(p)
                            and self.value(c, q) is not None})
            return subprocess.CompletedProcess(args, 0, "".join(n + "\n" for n in names), "")
        if "-r" in a:
            for key in [k for k in self.own if k[0] == ch and (k[1] == p or "-R" in a and k[1].startswith(p + "/"))]:
                del self.own[key]
            return ok
        if "-s" in a:
            values = [a[i + 1] for i, x in enumerate(a) if x == "-s"]
            types = [a[i + 1] for i, x in enumerate(a) if x == "-t"]
            assert len(types) == len(values), args
            self.own[(ch, p)] = values if "-a" in a else values[0]
            return ok
        v = self.value(ch, p)
        if v is None:
            return subprocess.CompletedProcess(args, 1, "", f'Property "{p}" does not exist on channel "{ch}".\n')
        if isinstance(v, list):
            return subprocess.CompletedProcess(args, 0, f"Value is an array with {len(v)} items:\n\n" + "\n".join(v)
                                               + "\n", "")
        return subprocess.CompletedProcess(args, 0, v + "\n", "")


@pytest.fixture
def xf(tmp_path, monkeypatch):
    fake = Xfconf()
    monkeypatch.setattr(xfce, "query", fake)
    monkeypatch.setattr(xfce, "gset", lambda *a: None)
    themes = tmp_path / "share" / "themes"
    system = tmp_path / "usr-themes"
    monkeypatch.setattr(xfce, "THEMES", themes)
    monkeypatch.setattr(xfce, "THEME_DIRS", (themes, system))
    monkeypatch.setattr(xfce, "ORIG", tmp_path / "orig-xfce.json")
    monkeypatch.setattr(xfce, "PANELS_MARK", tmp_path / "xfce-panels")
    monkeypatch.setattr(xfce, "DOCKLIKE", tmp_path / "panel" / "docklike-2.rc")
    monkeypatch.setattr(xfce, "DOCKLIKE_DEFAULTS", tmp_path / "xdg" / "docklike.rc")
    (tmp_path / "xdg").mkdir()
    (tmp_path / "xdg" / "docklike.rc").write_text(DOCKLIKE_RC)
    fake.restarts = []
    monkeypatch.setattr(xfce, "stop_panel", lambda: fake.restarts.append("stop"))
    monkeypatch.setattr(xfce, "start_panel", lambda: fake.restarts.append("start"))
    for name, islands in (("Cinnamon-Delight", True), ("Cinnamon-Delight-Dark", True),
                          ("caramos-fluent-round-light", False)):
        t = system / name
        for gtk in ("gtk-3.0", "gtk-4.0"):
            (t / gtk / "assets").mkdir(parents=True)
            css = '@import "colors.css";\nbutton { background-image: url("assets/b.png"); }\n'
            if islands and gtk == "gtk-3.0":
                css += ('\n/* CaramOS Xfce: the panel islands (caramos-ota). */\n'
                        '@import url("file:///usr/share/caramos-ota/xfce/panel-islands.css");\n')
            (t / gtk / "gtk.css").write_text(css)
        (t / "gtk-2.0").mkdir()
        (t / "gtk-2.0" / "gtkrc").write_text("")
        (t / "xfwm4").mkdir()
        (t / "xfwm4" / "themerc").write_text("button_offset=6\n")
    fake.themes, fake.system = themes, system
    fake.own[("xfce4-desktop", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image")] = "/srv/ảnh/nhà.jpg"
    return fake


def test_a_look_goes_to_the_layer_not_in_use(xf):
    a = xfce.write_layer("caramos-fluent-round-light", "#x { color: red; }\n", "Cinnamon-Delight")
    b = xfce.write_layer("caramos-fluent-round-light", "#x { color: blue; }\n", a)
    assert (a, b) == ("caramos-look-a", "caramos-look-b")
    assert xfce.write_layer("caramos-fluent-round-light", "", b) == "caramos-look-a"
    css = (xf.themes / b / "gtk-3.0" / "gtk.css").read_text()
    theirs = (xf.system / "caramos-fluent-round-light" / "gtk-3.0" / "gtk.css").as_uri()
    assert f'@import url("{theirs}");' in css and "color: blue" in css
    gtk4 = (xf.themes / b / "gtk-4.0" / "gtk.css").read_text()
    assert theirs.replace("gtk-3.0", "gtk-4.0") in gtk4 and "color: blue" not in gtk4  # the panel is GTK 3
    assert "include" in (xf.themes / b / "gtk-2.0" / "gtkrc").read_text()


def test_the_layer_over_caramos_theme_leaves_the_islands_out_unless_asked(xf):
    name = xfce.write_layer("Cinnamon-Delight", "", None)
    css = (xf.themes / name / "gtk-3.0" / "gtk.css").read_text()
    assert "panel-islands" not in css
    folder = (xf.system / "Cinnamon-Delight" / "gtk-3.0").resolve()
    assert f'url("{(folder / "assets/b.png").as_uri()}")' in css
    assert f'@import url("{(folder / "colors.css").as_uri()}")' in css
    name = xfce.write_layer("Cinnamon-Delight", "", name, islands="dark")
    css = (xf.themes / name / "gtk-3.0" / "gtk.css").read_text()
    assert css.count("panel-islands") == 1 and "panel-islands-dark.css" in css


def look_for(preset, variant=None):
    p = engine.load_preset(preset)
    variant = variant or p.get("variant", "light")
    sel = engine.resolve(MODS, p["modules"], variant)
    orig = {"wallpapers": {"/backdrop/screen0/monitorVirtual-1/workspace0/last-image": "/srv/ảnh/nhà.jpg"}}
    return engine.xfce_look(MODS, sel, variant, orig, "/* modules */\n", p.get("pins")), orig


def test_a_windows_look_on_xfce(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    name = xfce.apply(look, orig)
    assert name in xfce.LAYERS and xf.value("xsettings", "/Net/ThemeName") == name
    assert xf.value("xsettings", "/Net/IconThemeName") == "caramos-fluent"
    assert xf.value("xsettings", "/Gtk/CursorThemeName") == "caramos-fluent-cursors"
    assert xf.value("xfwm4", "/general/theme") == "caramos-fluent-round-light"
    assert xf.value("xfwm4", "/general/button_layout") == "O|HMC"
    assert xf.value("xfwm4", "/general/title_font") == "Be Vietnam Pro 9.5"
    assert xf.value("xfwm4", "/general/shadow_opacity") == "60"
    assert xf.value("xfce4-desktop", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image").endswith(
        "Hoa khế sáng.jpg")
    assert xf.value("xfce4-panel", "/plugins/plugin-1/button-icon").endswith("/start/glass-1.png")


def test_caramos_look_on_xfce_gives_everything_back(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("mac-dark")
    xfce.apply(look, orig)
    assert xf.value("xfwm4", "/general/button_layout") == "CHM|"
    assert (xf.themes / xf.value("xsettings", "/Net/ThemeName")).is_dir()
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert {k: xf.value(*k) for k in DEFAULTS if k[0] != "xsettings" or k[1] != "/Net/IconThemeName"} == {
        k: v for k, v in DEFAULTS.items() if k[0] != "xsettings" or k[1] != "/Net/IconThemeName"}
    assert xf.value("xfce4-desktop", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image") == "/srv/ảnh/nhà.jpg"
    assert not any(xf.themes.glob("caramos-look-*")), "the layers go with the look"


def test_the_wallpapers_from_before_are_kept_once(xf):
    first = xfce.save_orig()
    xf.own[("xfce4-desktop", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image")] = "/walls/x.jpg"
    assert xfce.save_orig() == first == json.loads(xfce.ORIG.read_text())
    assert first["wallpapers"] == {"/backdrop/screen0/monitorVirtual-1/workspace0/last-image": "/srv/ảnh/nhà.jpg"}


@pytest.mark.parametrize("preset", sorted(p.stem for p in engine.PRESETS.glob("*.json") if p.stem != "caramos"))
@pytest.mark.parametrize("variant", ("light", "dark"))
def test_every_look_writes_typed_values(xf, monkeypatch, preset, variant):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for(preset, variant)
    xfce.apply(look, orig)
    for call in xf.calls:
        if "-s" in call:
            assert "-n" in call and "-t" in call, call


def test_a_windows_bar_on_xfce_is_one_panel_written_with_one_restart(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert xf.restarts == ["stop", "start"]
    assert xf.value("xfce4-panel", "/panels") == ["1"]
    assert xf.value("xfce4-panel", "/panels/panel-1/plugin-ids") == ["100", "1", "2", "101", "3", "5", "6", "15"]
    assert xf.value("xfce4-panel", "/panels/panel-1/position") == "p=12;x=0;y=0"
    assert xf.value("xfce4-panel", "/panels/panel-1/length") == "100"
    assert (xf.value("xfce4-panel", "/plugins/plugin-100"), xf.value("xfce4-panel", "/plugins/plugin-100/expand")) == (
        "separator", "true")
    rc = xfce.read_rc(xfce.DOCKLIKE)
    assert (rc["iconSize"], rc["indicatorStyle"], rc["showPreviews"]) == ("24", "2", "false")
    xf.restarts.clear()
    xfce.apply(look, orig)  # the same look again: the running panel takes it
    assert xf.restarts == []


def test_caramos_look_puts_caramos_panels_back_with_the_favourites_and_pins(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    apps = xf.system.parent / "applications"
    apps.mkdir()
    for name in ("nemo.desktop", "firefox.desktop", "caramos-app-center.desktop"):
        (apps / name).write_text("")
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    xf.own[("xfce4-panel", "/plugins/plugin-1/favorites")] = ["firefox.desktop", "my.desktop"]
    xfce.write_rc(xfce.DOCKLIKE, {**xfce.read_rc(xfce.DOCKLIKE_DEFAULTS), "pinned": "mine;firefox;"})
    look, _ = look_for("mac-light")
    orig = xfce.save_orig()
    assert orig["pins"] == "mine;firefox;"
    xfce.apply(look, orig)
    assert xf.value("xfce4-panel", "/panels") == ["1", "2"]
    assert xfce.read_rc(xfce.DOCKLIKE)["pinned"] == "nemo;firefox;caramos-app-center;"
    assert xfce.save_orig()["pins"] == "mine;firefox;"  # kept once, from before the first look
    xf.restarts.clear()
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert xf.restarts == ["stop", "start"]
    assert not [k for k in xf.own if k[0] == "xfce4-panel" and k[1].startswith("/panels")]
    assert ("xfce4-panel", "/plugins/plugin-100") not in xf.own
    assert xf.value("xfce4-panel", "/plugins/plugin-1/favorites") == ["firefox.desktop", "my.desktop"]
    rc = xfce.read_rc(xfce.DOCKLIKE)
    assert (rc["pinned"], rc["iconSize"], rc["indicatorStyle"]) == ("mine;firefox;", "32", "1")
    xf.restarts.clear()
    xfce.apply(xfce.caramos_look(engine.own_set(True), True), orig)  # dark: the panels are CaramOS's already
    assert xf.restarts == []


def test_xfce_panels_keep_caramos_plugin_ids():
    for pid in sorted(p.stem for p in engine.PRESETS.glob("*.json")):
        p = engine.load_preset(pid)
        sel = engine.resolve(MODS, p["modules"], p.get("variant", "light"))
        panels = engine.xfce_layout(MODS, sel)
        ids = [i for q in panels for i in q["plugins"]]
        assert len(ids) == len(set(ids)), pid
        assert 1 in ids and 2 in ids, f"{pid}: no Start menu or dock"
        assert set(ids) <= {1, 2, 3, 5, 6, 15} | set(range(100, 200)), pid


def test_pins_of_cinnamon_programs_become_xfce_ones(monkeypatch, tmp_path):
    apps = tmp_path / "applications"
    apps.mkdir()
    for name in ("nemo.desktop", "xfce4-terminal.desktop", "xfce-settings-manager.desktop"):
        (apps / name).write_text("")
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    assert engine.xfce_pins(["nemo.desktop", "org.gnome.Terminal.desktop", "cinnamon-settings.desktop",
                             "org.x.editor.desktop"]) == ["nemo.desktop", "xfce4-terminal.desktop",
                                                          "xfce-settings-manager.desktop"]
    assert engine.xfce_pins(None) is None and engine.xfce_pins(["gone.desktop"]) is None


def test_xfce_css_puts_a_left_bar_below_the_top_bar_and_paints_the_clock():
    p = engine.load_preset("unity-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    css = engine.compose_xfce(MODS, sel, "light")
    assert "#whiskermenu-1 button {\n  margin-top: 26px;" in css
    # The Unity top bar is opaque: the Control Center's clock takes its colour (#3c3b37).
    assert "background-color: rgba(60, 59, 55, 1);" in css
    p = engine.load_preset("mac-light")
    css = engine.compose_xfce(MODS, engine.resolve(MODS, p["modules"], "light"), "light")
    assert "margin-top: 26px" not in css and "Control Center: the colour" not in css  # see-through top bar
