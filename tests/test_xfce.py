"""CaramOS Looks on Xfce (look/xfce.py, design 7.12): the theme layer, and the settings a look writes through
xfconf-query, against a fake xfconf with CaramOS Xfce's defaults."""
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest
from conftest import draws_svg

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "xfce.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import apply  # noqa: E402
import engine  # noqa: E402
import motion  # noqa: E402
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
    ("xfce4-panel", "/plugins/plugin-3"): "systray",
    ("xfce4-panel", "/plugins/plugin-5"): "caramos-control-center",
    ("xfce4-panel", "/plugins/plugin-6"): "launcher",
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
            if "-v" in a:  # as xfconf-query prints them: arrays it cannot show
                return subprocess.CompletedProcess(args, 0, "".join(
                    f"{n:<46}{'<<UNSUPPORTED>>' if isinstance(self.value(ch, n), list) else self.value(ch, n)}\n"
                    for n in names), "")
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
    monkeypatch.setattr(xfce, "MENU_ORDER", tmp_path / "menus" / "applications-merged" / "caramos-looks-order.menu")
    monkeypatch.setattr(xfce, "WHISKER_BEFORE", tmp_path / "whisker-before.json")
    monkeypatch.setattr(xfce, "WS_NAMES", tmp_path / "workspace-names.json")
    monkeypatch.setattr(xfce, "NO_TASKS", tmp_path / "no-tasks")
    monkeypatch.setattr(apply, "FONT_MARK", tmp_path / "font.json")
    monkeypatch.setattr(apply, "MONO_MARK", tmp_path / "mono-font.json")
    monkeypatch.setattr(apply, "STATE", tmp_path / "state")  # xfce.TERMINAL_MARK, never the account's
    monkeypatch.setattr(xfce, "HOT_CORNER_SET", tmp_path / "state" / "hot-corner")
    monkeypatch.setattr(xfce, "HOT_CORNER_RUNS", False)
    monkeypatch.setattr(apply, "LOOK_SET", tmp_path / "state" / "look-set.json")
    monkeypatch.setattr(motion, "CONF", tmp_path / "look")  # never the motion level of the account running the tests
    monkeypatch.setattr(motion, "STATE", tmp_path / "look" / "motion.json")
    monkeypatch.setattr(xfce, "DOCKLIKE", tmp_path / "panel" / "docklike-2.rc")
    monkeypatch.setattr(engine, "XFCE_TRASH_FILE", tmp_path / "applications" / "caramos-trash-xfce.desktop")
    monkeypatch.setattr(xfce, "CARAMOS_XDG", (str(tmp_path / "xdg"), str(tmp_path / "caramos-settings-xfce")))
    monkeypatch.setattr(xfce, "SYSTEM_HICOLOR", tmp_path / "usr-icons" / "hicolor")
    monkeypatch.setattr(xfce, "TELA", tmp_path / "usr-icons" / "Tela-circle-light")
    monkeypatch.setattr(xfce, "USER_HICOLOR", tmp_path / "icons" / "hicolor")
    (tmp_path / "xdg" / "xfce4" / "panel").mkdir(parents=True)
    (tmp_path / "xdg" / "xfce4" / "panel" / "docklike.rc").write_text(DOCKLIKE_RC)
    plugins = tmp_path / "plugins"
    plugins.mkdir()
    for t in ("whiskermenu", "docklike", "systray", "caramos-control-center", "launcher", "caramos-show-desktop",
              "separator"):
        (plugins / f"{t}.desktop").write_text("")
    monkeypatch.setattr(xfce, "PLUGINS", plugins)
    fake.restarts = []
    monkeypatch.setattr(xfce, "stop_panel", lambda: fake.restarts.append("stop"))
    monkeypatch.setattr(xfce, "start_panel", lambda: fake.restarts.append("start"))
    fake.cleared = []  # never the windows of the computer running the tests
    monkeypatch.setattr(xfce, "clear_of_bars", lambda edges: fake.cleared.append(sorted(edges)))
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
    fake.lotus = []  # never the Lotus of the account running the tests
    monkeypatch.setattr(xfce, "lotus_now", lambda: "Auto")
    monkeypatch.setattr(xfce, "set_lotus", lambda value, own=False, redraw=False: fake.lotus.append((value, own) if own else value))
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
    # The theme's Name and Comment in English, Vietnamese for vi (for the tools that show them).
    index = (xf.themes / b / "index.theme").read_text(encoding="utf-8")
    assert "\nName=CaramOS Looks\n" in index and "\nName[vi]=CaramOS Looks\n" in index
    assert "\nComment=" in index and "\nComment[vi]=" in index


def test_the_layer_gives_the_panel_tooltips_the_colours_of_cinnamons(xf):
    """Owner 21/12 (X18): the CaramOS plugin draws the Xfce panel's tooltips as Cinnamon's #Tooltip, in the colours the
    layer names after the base theme's Cinnamon style sheet."""
    cin = xf.system / "caramos-fluent-round-light" / "cinnamon"
    cin.mkdir()
    (cin / "cinnamon.css").write_text("#panel { color: red; }\n#Tooltip {\n  border-radius: 2px;\n"
                                      "  background-color: rgba(54, 54, 54, 0.9);\n  color: white;\n}\n"
                                      "#Tooltip .x { color: blue; }\n")
    name = xfce.write_layer("caramos-fluent-round-light", "", None)
    css = (xf.themes / name / "gtk-3.0" / "gtk.css").read_text()
    assert "@define-color caramos_tooltip_bg rgba(54, 54, 54, 0.9);" in css
    assert "@define-color caramos_tooltip_fg white;" in css
    assert "#caramos-panel-tooltip { border-radius: 2px; }" in css
    assert "caramos_tooltip" not in (xf.themes / name / "gtk-4.0" / "gtk.css").read_text()
    # No Cinnamon style sheet (or no #Tooltip in it): the plugin keeps its own colours.
    name = xfce.write_layer("Cinnamon-Delight", "", name)
    assert "caramos_tooltip" not in (xf.themes / name / "gtk-3.0" / "gtk.css").read_text()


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


def look_for(preset, variant=None, css=False):
    """(the look xfce.apply() gets, orig); css: the modules' own CSS (engine.compose_xfce) in place of a stand-in."""
    p = engine.load_preset(preset)
    variant = variant or p.get("variant", "light")
    sel = engine.resolve(MODS, before_glass(preset, p["modules"]), variant)
    orig = {"wallpapers": {"/backdrop/screen0/monitorVirtual-1/workspace0/last-image": "/srv/ảnh/nhà.jpg"}}
    own = engine.compose_xfce(MODS, sel, variant) if css else "/* modules */\n"
    return engine.xfce_look(MODS, sel, variant, orig, own, p.get("pins")), orig


def test_a_windows_look_on_xfce(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    name = xfce.apply(look, orig)
    assert name in xfce.LAYERS and xf.value("xsettings", "/Net/ThemeName") == name
    assert xf.value("xsettings", "/Net/IconThemeName") == "caramos-fluent"
    assert xf.value("xsettings", "/Gtk/CursorThemeName") == "caramos-windows-cursors"
    assert xf.value("xfwm4", "/general/theme") == "caramos-fluent-round-light"
    assert xf.value("xfwm4", "/general/button_layout") == "|HMC"  # no window menu button: Cinnamon has none
    assert xf.value("xfwm4", "/general/title_font") == "Be Vietnam Pro 9.5"
    assert xf.value("xfwm4", "/general/shadow_opacity") == "60"
    assert xf.value("xfce4-desktop", "/backdrop/screen0/monitorVirtual-1/workspace0/last-image").endswith(
        "Hoa khế sáng.jpg")
    assert xf.value("xfce4-panel", "/plugins/plugin-1/button-icon").endswith("/start/glass-1.png")


def test_the_account_s_picture_comes_back_on_screens_met_after_the_first_look(xf, monkeypatch):
    """A new account's first look comes before its desktop: orig has the system's monitor0 only, and xfdesktop makes the
    real screen's property after that. Windows, then CaramOS again in the Welcome window left the Windows picture on it
    (VM, 23/12); so did a monitor plugged in later."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    screens = [f"/backdrop/screen0/monitor{m}/workspace0/last-image" for m in ("Virtual-1", "HDMI-1")]
    orig = {"wallpapers": {"/backdrop/screen0/monitor0/last-image": "/srv/ảnh/nhà.jpg"}}
    for screen in screens:
        xfce.put("xfce4-desktop", screen, "string", "/srv/ảnh/nhà.jpg")
    xfce.apply(look_for("win-dark")[0], orig)
    assert all(xf.value("xfce4-desktop", s).endswith("Hoa khế tối.jpg") for s in screens)
    xfce.apply(look_for("caramos-dark")[0], orig)
    assert [xf.value("xfce4-desktop", s) for s in screens] == ["/srv/ảnh/nhà.jpg"] * 2


def test_the_caramos_launcher_on_xfce_is_whisker_set_out_like_cinnamon_s(xf, monkeypatch, tmp_path):
    """Where xfce4-caramos-plugin has no caramos-launcher (the fixture's plugins), Whisker stands in for the CaramOS
    look's launcher on Xfce (owner, 15/12), in its icon grid with the groups: search on top,
    no name or buttons above it, "Recently Used" first, 48 px icons, 624 x 656, the groups in the menu's order with
    CaramOS first and Settings last (a merged menu of the account's own), and a see-through card in its CSS with the
    menu opacity at 99 (Whisker's opacity fades text too: at 88 the windows behind showed through its labels). Until
    the C launcher comes this is only the CaramOS look's (owner, 15/12): every other look, CaramOS cổ điển first, has
    Whisker exactly as before, its settings put back value for value and its CSS without the launcher's."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    for name in ("caramos-light", "caramos-dark"):  # the new look's theme, in the package since 1.6.0
        (tmp_path / "usr-themes" / name / "gtk-3.0").mkdir(parents=True)
        (tmp_path / "usr-themes" / name / "gtk-3.0" / "gtk.css").write_text("button {}\n")
    w = "/plugins/plugin-1"
    keys = [("xfce4-panel", f"{w}/{k}") for k in xfce.WHISKER_SAVED]
    look, orig = look_for(engine.CLASSIC, css=True)
    xfce.apply(look, orig)
    # The account's own Whisker of today: CaramOS's round menus (99), a width of its own, a key it never set (the
    # view: CaramOS cổ điển, as before, leaves CaramOS's list, from the system's settings).
    xf.own.update({("xfce4-panel", f"{w}/menu-opacity"): "99", ("xfce4-panel", f"{w}/menu-width"): "450",
                   ("xfce4-panel", f"{w}/show-command-logout"): "true"})
    start = {k: xf.value(*k) for k in keys}
    def styles():  # the GTK 3 CSS of the layer in use ("" for a look whose theme these tests do not have)
        css = xf.themes / xf.value("xsettings", "/Net/ThemeName") / "gtk-3.0" / "gtk.css"
        return css.read_text(encoding="utf-8") if css.is_file() else ""

    classic_css = styles()
    assert "#whiskermenu-window" not in classic_css
    for preset in ("caramos-dark", "caramos", "win-light", engine.CLASSIC, "caramos-dark", "mac-light", "unity-dark",
                   engine.CLASSIC):
        look, orig = look_for(preset, css=True)
        xfce.apply(look, orig)
        ours = preset.startswith("caramos") and preset != engine.CLASSIC
        if ours:
            assert xf.value("xfce4-panel", f"{w}/menu-opacity") == "99"
            assert xf.value("xfce4-panel", f"{w}/view-mode") == "0"
            assert xf.value("xfce4-panel", f"{w}/position-search-alternate") == "false"
            assert xf.value("xfce4-panel", f"{w}/sort-categories") == "false"
            assert xf.value("xfce4-panel", f"{w}/default-category") == "1"
            assert xf.value("xfce4-panel", f"{w}/launcher-icon-size") == "4"
            assert (xf.value("xfce4-panel", f"{w}/menu-width"), xf.value("xfce4-panel", f"{w}/menu-height")) == (
                "624", "656")
            assert xf.value("xfce4-panel", f"{w}/show-command-logout") == "false"
            order = xfce.MENU_ORDER.read_text(encoding="utf-8")
            assert order.index("<Menuname>CaramOS</Menuname>") < order.index('<Merge type="menus"/>') < order.index(
                "<Menuname>Settings</Menuname>")
            assert "#whiskermenu-window" in styles()
        else:
            now = {k: xf.value(*k) for k in keys}
            # The views the Windows, macOS and Unity menus always had; everything else as at the start.
            if preset != engine.CLASSIC:
                now.pop(("xfce4-panel", f"{w}/view-mode"))
            assert now == {k: v for k, v in start.items() if k in now}, preset
            assert not xfce.WHISKER_BEFORE.exists() and not xfce.MENU_ORDER.exists(), preset
            assert "#whiskermenu-window" not in styles(), preset
            if preset == engine.CLASSIC:
                assert styles() == classic_css
    assert {k: xf.value(*k) for k in keys} == start
    assert set(engine.XFCE_WHISKER["launcher"]) == set(xfce.WHISKER_KEYS)
    sel = engine.resolve(MODS, engine.load_preset("caramos-dark")["modules"], "dark")
    css = engine.compose_xfce(MODS, sel, "dark")
    card = css[css.index("/* ===== start-menu: launcher ===== */"):]
    # Solid (owner, 20/12): nothing behind a menu shows through, and Whisker cannot lie on the blurred wallpaper.
    assert "#whiskermenu-window {\n  border-radius: 24px;\n  background-color: #1e2320;" in card



def test_the_caramos_look_s_start_button_on_xfce_is_caramos_launcher(xf, monkeypatch, tmp_path):
    """With xfce4-caramos-plugin's launcher installed, the CaramOS look's Start button is caramos-launcher (owner,
    15/12), as on Cinnamon: the Start plugin's type is switched while the panel is stopped for the look's bars, and
    caramos-launcher --use points Alt+F1 at it. Whisker keeps its own settings untouched; every other look, CaramOS cổ
    điển first, switches back to Whisker exactly as it was. The menu's order (CaramOS first, Settings last) is the
    launcher's too."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    (xfce.PLUGINS / "caramos-launcher.desktop").write_text("")
    monkeypatch.setattr(xfce.shutil, "which", lambda name: f"/usr/bin/{name}" if name == xfce.LAUNCHER else None)
    used = []
    monkeypatch.setattr(xfce, "use_start_button", used.append)
    w = "/plugins/plugin-1"
    keys = [("xfce4-panel", f"{w}/{k}") for k in xfce.WHISKER_SAVED]
    look, orig = look_for(engine.CLASSIC)
    xfce.apply(look, orig)
    assert used == ["whiskermenu"] and xf.value("xfce4-panel", w) == "whiskermenu"
    xf.own.update({("xfce4-panel", f"{w}/menu-opacity"): "99", ("xfce4-panel", f"{w}/menu-width"): "450"})
    start = {k: xf.value(*k) for k in keys}
    for preset in ("caramos-dark", "caramos", engine.CLASSIC, "caramos-dark", "win-light"):
        used.clear()
        xf.restarts.clear()
        look, orig = look_for(preset)
        assert look["launcher"] is (preset in ("caramos", "caramos-dark"))
        xfce.apply(look, orig)
        want = xfce.LAUNCHER if look["launcher"] else "whiskermenu"
        assert used == [want], preset
        if xf.restarts:  # written while the panel was stopped: caramos-launcher --use has nothing left to restart
            assert xf.value("xfce4-panel", w) == want, preset
        now = {k: xf.value(*k) for k in keys}
        if preset == "win-light":  # the Windows menu's own view, as always
            now.pop(("xfce4-panel", f"{w}/view-mode"))
        assert now == {k: v for k, v in start.items() if k in now}, preset
        assert not xfce.WHISKER_BEFORE.exists(), preset
        assert xfce.MENU_ORDER.exists() is look["launcher"], preset
    # The khế stays the launcher's picture: it reads Whisker's button-icon.
    look, orig = look_for("caramos-dark")
    xfce.apply(look, orig)
    assert xf.value("xfce4-panel", f"{w}/button-icon").endswith("khe-circle-dark.svg")
    assert xfce.STARTS >= {"whiskermenu", xfce.LAUNCHER}


def test_caramos_launcher_use_is_run_only_where_it_is(monkeypatch):
    ran, waits, pids = [], [], ["10"] * 4
    monkeypatch.setattr(xfce.subprocess, "run", lambda args, **kw: ran.append(args))
    monkeypatch.setattr(xfce, "panel_pid", lambda: pids.pop(0))
    monkeypatch.setattr(xfce, "panel_above_soon", lambda: waits.append(1))
    xfce.use_start_button(None)
    xfce.use_start_button(xfce.LAUNCHER)
    xfce.use_start_button("whiskermenu")
    assert ran == [["caramos-launcher", "--use", "launcher"], ["caramos-launcher", "--use", "whisker"]]
    assert not pids and not waits
    # It started the panel again itself (another Start menu on the same bar), and the new one may not be there yet: a
    # panel over a bar goes above again (23/12).
    pids += ["10", "11", "11", None]
    xfce.use_start_button(xfce.LAUNCHER)
    xfce.use_start_button("whiskermenu")
    assert waits == [1, 1]


def test_the_launcher_s_button_has_the_whisker_button_s_style():
    """The C launcher's agent (15/12): its khế button had a square highlight, the bars' CSS did not know its widget.
    Every rule of the bars for Whisker's button names caramos-launcher's button too."""
    for slot, mid in (("taskbar", "bar"), ("taskbar", "shelf"), ("taskbar", "unity"), ("topbar", "menubar")):
        css = (MODS[slot][mid]["dir"] / "xfce.css").read_text(encoding="utf-8")
        whisker = re.findall(r"#whiskermenu-1 button[^,{]*", css)
        assert whisker, mid
        for sel in whisker:
            assert sel.replace("#whiskermenu-1", "#caramos-launcher-1") in css, (mid, sel)
    assert "#caramos-launcher-1 button" in engine.XFCE_WIDGETS[1]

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


def test_the_users_font_stays_on_xfce(xf, monkeypatch):
    """Cài đặt > Giao diện > Phông chữ: a bigger font stays through a look and back to CaramOS's own."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    xf.own[("xsettings", "/Gtk/FontName")] = "Be Vietnam Pro 12"
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert xf.value("xsettings", "/Gtk/FontName") == "Be Vietnam Pro 12"
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert xf.value("xsettings", "/Gtk/FontName") == "Be Vietnam Pro 12"


@pytest.mark.parametrize("preset, lotus", [("unity-light", "Dark"), ("unity-dark", "Auto"), ("mac-light", "Auto"),
                                           ("mac-dark", "Auto"), ("win-light", "Auto"), ("win-dark", "Auto")])
def test_lotus_draws_its_v_for_the_bar_that_holds_the_tray(xf, monkeypatch, preset, lotus):
    """Lotus picks its black or white V by the mode: the light Unity look's dark top bar got the black V. Dark is
    Lotus's white V. A see-through bar (macOS) leaves it to the mode. CaramOS's own look gives back the account's."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for(preset)
    assert look["lotus"] == lotus
    xfce.apply(look, orig)
    orig["lotus-icons"] = "Light"
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert xf.lotus == [lotus, ("Light", True)]  # the own look: no link of Looks stays (apply.set_lotus_icons)


def test_the_panel_always_starts_with_caramos_defaults(tmp_path, monkeypatch):
    """Started without CaramOS's defaults (engine.py from a terminal, ssh, a service), Whisker read Xfce's own
    favourites, hidden on CaramOS, dropped them all and saved an empty Favourites for good (round 3, 10/12). They are
    in /etc/xdg/caramos-xfce up to CaramOS 1.6, and in /usr/share/caramos/xfce, after it, from 1.7.0 on."""
    assert xfce.CARAMOS_XDG == ("/etc/xdg/caramos-xfce", "/usr/share/caramos/xfce")
    old, new = tmp_path / "old", tmp_path / "new"
    monkeypatch.setattr(xfce, "CARAMOS_XDG", (str(old), str(new)))
    assert "XDG_CONFIG_DIRS" not in xfce.panel_env({"LANG": "C.UTF-8"}), "not on a system without them"
    mint = "/etc/xdg/xdg-xfce:/etc/xdg"
    for folder, first in ((old, f"{old}"), (new, f"{old}:{new}")):  # 1.x, then with the package
        folder.mkdir()
        assert xfce.panel_env({"LANG": "C.UTF-8"})["XDG_CONFIG_DIRS"] == f"{first}:/etc/xdg"
        assert xfce.panel_env({"XDG_CONFIG_DIRS": mint})["XDG_CONFIG_DIRS"] == f"{first}:{mint}"
        session = {"XDG_CONFIG_DIRS": f"/srv/lab:{first}:{mint}", "LANG": "vi_VN.UTF-8"}
        assert xfce.panel_env(session) == session, "a session that has them keeps its order"
    assert xfce.panel_env({"XDG_CONFIG_DIRS": f"{old}:{mint}"})["XDG_CONFIG_DIRS"] == f"{old}:{new}:{mint}", \
        "logged in before the package came"
    old.rmdir()
    assert xfce.panel_env({"XDG_CONFIG_DIRS": mint})["XDG_CONFIG_DIRS"] == f"{new}:{mint}"


def test_the_docks_defaults_come_from_the_first_folder_that_has_them(tmp_path, monkeypatch):
    """/etc/xdg/caramos-xfce stays beside the package's folder (CaramOS 1.7.0): with a docklike.rc that the
    administrator changed, or with the order of the menu only."""
    old, new = (tmp_path / name / "xfce4" / "panel" for name in ("old", "new"))
    monkeypatch.setattr(xfce, "CARAMOS_XDG", (str(tmp_path / "old"), str(tmp_path / "new")))
    monkeypatch.setattr(xfce, "DOCKLIKE", tmp_path / "docklike-2.rc")  # an account without its own
    old.mkdir(parents=True)
    new.mkdir(parents=True)
    assert xfce.docklike_values(None) == {}
    (new / "docklike.rc").write_text("[user]\npinned=package;\n")
    assert xfce.docklike_values(None)["pinned"] == "package;"
    (old / "docklike.rc").write_text("[user]\npinned=edited;\n")
    assert xfce.docklike_values(None)["pinned"] == "edited;"
    # With "Hiện tên cửa sổ" the pins are small icons beside the window list (engine.xfce_quick).
    apps = tmp_path / "applications"
    apps.mkdir()
    for name in ("package", "edited"):
        (apps / f"{name}.desktop").touch()
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    assert engine.xfce_quick(None) == [str(apps / "edited.desktop")]
    (old / "docklike.rc").unlink()
    assert engine.xfce_quick(None) == [str(apps / "package.desktop")]


def test_the_pins_from_before_come_from_both_folders_too(xf, tmp_path, monkeypatch):
    """What save_orig() notes for "Giao diện CaramOS gốc", for an account whose dock has no file of its own yet."""
    panel = tmp_path / "new/xfce4/panel"
    panel.mkdir(parents=True)
    (panel / "docklike.rc").write_text("[user]\npinned=package;\n")
    monkeypatch.setattr(xfce, "CARAMOS_XDG", (str(tmp_path / "old"), str(tmp_path / "new")))
    monkeypatch.setattr(xfce, "DOCKLIKE", tmp_path / "docklike-2.rc")
    assert xfce.save_orig()["pins"] == "package;"


def test_the_panel_is_started_with_both_folders(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(xfce, "CARAMOS_XDG", tuple(str(tmp_path / name) for name in ("old", "new")))
    monkeypatch.setattr(xfce, "panel_above_soon", lambda: None)
    monkeypatch.setattr(xfce.subprocess, "Popen", lambda cmd, **kw: started.append(kw["env"]["XDG_CONFIG_DIRS"]))
    monkeypatch.setenv("XDG_CONFIG_DIRS", "/etc/xdg")
    for name in ("old", "new"):
        (tmp_path / name).mkdir()
    xfce.start_panel()
    assert started == [f"{tmp_path}/old:{tmp_path}/new:/etc/xdg"]


def test_windows_leave_the_room_of_new_bars_with_what_shows():
    """xfwm4 frames: the frame's top at the work area's edge. A window drawing its own frame (CaramOS Looks's, 55 px of
    invisible shadow above it) lands with its visible top there, not 55 px lower and its bottom off the screen."""
    none, csd = (0, 0, 0, 0), (61, 61, 55, 67)
    assert xfce.out_of_bars((200, 0), (0, 26), none, {"top"}) == (200, 26)
    assert xfce.out_of_bars((-61, -55), (0, 26), csd, {"top"}) == (-61, -29)
    assert xfce.out_of_bars((-61, -29), (0, 26), csd, {"top"}) == (-61, -29), "already clear: stays"
    assert xfce.out_of_bars((300, 100), (0, 26), csd, {"top"}) == (300, 100)
    assert xfce.out_of_bars((-61, 40), (64, 26), csd, {"top", "left"}) == (3, 40)
    assert xfce.out_of_bars((-61, -55), (64, 0), csd, {"left"}) == (3, -55), "only the edges that got a bar"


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
    # the bar, and its middle (Start and the apps) in a see-through panel of its own, in the middle of the screen
    assert xf.value("xfce4-panel", "/panels") == ["1", "2"]
    assert xf.value("xfce4-panel", "/panels/panel-1/plugin-ids") == ["100", "3", "5", "6", "15"]
    assert xf.value("xfce4-panel", "/panels/panel-2/plugin-ids") == ["1", "2"]
    assert xf.value("xfce4-panel", "/panels/panel-1/position") == "p=12;x=0;y=0"
    assert xf.value("xfce4-panel", "/panels/panel-1/length") == "100"
    assert (xf.value("xfce4-panel", "/plugins/plugin-100"), xf.value("xfce4-panel", "/plugins/plugin-100/expand")) == (
        "separator", "true")
    rc = xfce.read_rc(xfce.DOCKLIKE)
    # no marks of docklike's own: the bar's CSS draws Cinnamon's (acceptance B26)
    assert (rc["iconSize"], rc["indicatorStyle"], rc["showPreviews"]) == ("24", "5", "false")
    xf.restarts.clear()
    xfce.apply(look, orig)  # the same look again: the running panel takes it
    assert xf.restarts == []


def test_window_names_on_the_xfce_bar(xf, monkeypatch, tmp_path):
    """"Hiện tên cửa sổ" on Xfce: docklike shows no names, so xfce4-panel's window list takes its place, a button per
    window with its name, and the pins sit before it as launchers, one each (Quick Launch): the account's dock pins,
    or the look's. The CSS names each plugin (GTK 3 matches them by name only). Off, or CaramOS's own look, and they
    are gone; docklike keeps its pins all along."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    apps = tmp_path / "applications"
    apps.mkdir()
    for name in ("firefox.desktop", "nemo.desktop", "xfce-settings-manager.desktop"):
        (apps / name).write_text("")
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    p = engine.load_preset("win-light")
    orig = {"wallpapers": {}}

    def look(labels, pins):
        modules = json.loads(json.dumps(p["modules"]))
        modules["taskbar"]["apps_labels"] = labels  # the taskbar in blocks: the apps' own
        sel = engine.resolve(MODS, modules, "light")
        return engine.xfce_look(MODS, sel, "light", orig, engine.compose_xfce(MODS, sel, "light", None, pins), pins)

    named = look(True, None)  # caramos-app-center is not installed here: no launcher for it
    assert named["panels"][0]["plugins"] == [100, 1, 201, 202, 203, 200, 101, 3, 5, 6, 15]
    css = named["css"]
    # Every number a pin can have: refreshed at login after an app went, the CSS still names the panel's launchers.
    quick = "".join(f"#launcher-{i} button,\n" for i in range(201, 221))
    assert quick + "#tasklist-200 button {" in css and "#launcher-221" not in css
    assert "#launcher-220 button:hover,\n#tasklist-200 button:hover {" in css
    assert "#tasklist-200 button:checked {" in css
    xfce.apply(named, orig)
    assert xf.restarts == ["stop", "start"]
    assert xf.value("xfce4-panel", "/panels/panel-1/plugin-ids") == [
        "100", "1", "201", "202", "203", "200", "101", "3", "5", "6", "15"]
    assert xf.value("xfce4-panel", "/plugins/plugin-200") == "tasklist"
    assert (xf.value("xfce4-panel", "/plugins/plugin-200/show-labels"),
            xf.value("xfce4-panel", "/plugins/plugin-200/grouping")) == ("true", "0")
    assert [xf.value("xfce4-panel", f"/plugins/plugin-{i}/items") for i in (201, 202, 203)] == [
        [str(apps / "firefox.desktop")], [str(apps / "nemo.desktop")], [str(apps / "xfce-settings-manager.desktop")]]
    assert xf.value("xfce4-panel", "/plugins/plugin-101") == "separator"
    assert xfce.read_rc(xfce.DOCKLIKE)["pinned"] == "firefox;nemo;caramos-app-center;xfce-settings-manager;"

    # The look's own pins, one of them installed: one launcher, the others go.
    xf.restarts.clear()
    mine = look(True, ["nemo.desktop", "org.gnome.Calculator.desktop"])
    assert mine["panels"][0]["plugins"] == [100, 1, 201, 200, 101, 3, 5, 6, 15]
    assert mine["css"].count("#launcher-202 button") == 2  # named all the same (above)
    xfce.apply(mine, orig)
    assert xf.restarts == ["stop", "start"]
    assert xf.value("xfce4-panel", "/plugins/plugin-201/items") == [str(apps / "nemo.desktop")]
    assert xf.value("xfce4-panel", "/plugins/plugin-202") is None

    # Off: docklike again, the window list and its launchers gone.
    plain = look(False, None)
    assert plain["panels"][0]["plugins"] == [100, 3, 5, 6, 15] and "own" not in plain["panels"][0]
    assert plain["panels"][1]["plugins"] == [1, 2] and plain["panels"][1]["struts"] is False
    assert "tasklist-200" not in plain["css"]
    xfce.apply(plain, orig)
    assert [xf.value("xfce4-panel", f"/plugins/plugin-{i}") for i in (200, 201)] == [None, None]
    xfce.apply(named, orig)
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert not [k for k in xf.own if k[0] == "xfce4-panel" and k[1].startswith(("/plugins/plugin-20", "/panels"))]


def test_the_pointer_size_on_xfce(xf, monkeypatch):
    """Cỡ con trỏ goes into xsettings only when a size is picked (Chuột in Cài đặt writes the same property)."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert ("xsettings", "/Gtk/CursorThemeSize") not in xf.own
    xfce.apply({**look, "cursor-size": 48}, orig)
    assert xf.value("xsettings", "/Gtk/CursorThemeSize") == "48"


def test_the_font_picked_on_xfce(xf, monkeypatch):
    """"Phông chữ" and "Cỡ chữ": xsettings' font and xfwm4's window titles, which stay bold; none picked, neither."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    for title in (None, "Be Vietnam Pro 9.5"):  # "Chữ tiêu đề": Như CaramOS (bold, 10), Thường nhỏ
        xf.own.clear()
        look = {**look, "title": title}
        xfce.apply(look, orig)
        assert ("xsettings", "/Gtk/FontName") not in xf.own
        assert xf.value("xfwm4", "/general/title_font") == (title or "Be Vietnam Pro Bold 10")
        xfce.apply({**look, "font": {"family": "Noto Sans", "size": "12"}}, orig)
        assert xf.value("xsettings", "/Gtk/FontName") == "Noto Sans 12"
        assert xf.value("xfwm4", "/general/title_font") == ("Noto Sans 11.5" if title else "Noto Sans Bold 12")
        xfce.apply({**look, "font": {"size": "11"}}, orig)  # the family goes back to the account's
        assert xf.value("xsettings", "/Gtk/FontName") == "Be Vietnam Pro 11"
        assert xf.value("xfwm4", "/general/title_font") == ("Be Vietnam Pro 10.5" if title else "Be Vietnam Pro Bold 11")
        xfce.apply(look, orig)  # "Như trong cài đặt": the account's own again
        assert xf.value("xsettings", "/Gtk/FontName") == "Be Vietnam Pro 10" and not apply.FONT_MARK.exists()
        assert xf.value("xfwm4", "/general/title_font") == (title or "Be Vietnam Pro Bold 10")


def test_title_bar_buttons_and_the_monospace_font_on_xfce(xf, monkeypatch):
    """"Nút trên thanh tiêu đề": xfwm4's button layout without the buttons left out, and no window menu button
    (Cinnamon has none); "Phông chữ đều": xsettings' monospace font at the account's size, put back when none is
    picked."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    for side, which, want in (("right", None, "|HMC"), ("left", None, "CHM|"), ("right", "min_close", "|HC"),
                              ("left", "min_close", "CH|"), ("right", "close", "|C"), ("left", "close", "C|")):
        xfce.apply({**look, "buttons": side, **({"title-buttons": which} if which else {})}, orig)
        assert xf.value("xfwm4", "/general/button_layout") == want
    xfce.apply(look, orig)
    assert ("xsettings", "/Gtk/MonospaceFontName") not in xf.own
    xfce.put("xsettings", "/Gtk/MonospaceFontName", "string", "Monospace 11")
    gnome = ["'DejaVu Sans Mono 10'"]  # GNOME's key has its own value on Xfce
    monkeypatch.setattr(xfce, "gget", lambda s, k: gnome[0] if k == "monospace-font-name" else None)
    monkeypatch.setattr(xfce, "gset", lambda s, k, v: gnome.__setitem__(0, f"'{v}'") if k == "monospace-font-name"
                        else None)
    xfce.apply({**look, "mono-font": "Noto Sans Mono"}, orig)
    assert xf.value("xsettings", "/Gtk/MonospaceFontName") == "Noto Sans Mono 11"
    assert gnome[0] == "'Noto Sans Mono 11'"
    xfce.apply(look, orig)
    assert xf.value("xsettings", "/Gtk/MonospaceFontName") == "Monospace 11" and not apply.MONO_MARK.exists()
    assert gnome[0] == "'DejaVu Sans Mono 10'"  # exactly the one from before, not xsettings' Monospace 11


def test_wallpaper_position_and_desktop_icons_on_xfce(xf, monkeypatch):
    """"Cách đặt ảnh": image-style of every screen and workspace xfdesktop has; "Biểu tượng trên màn hình nền":
    /desktop-icons/style 0. The account's own again once nothing is picked."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    styles = [p.rsplit("/", 1)[0] + "/image-style" for p in xfce.props("xfce4-desktop", "/backdrop")
              if p.endswith("/last-image")]  # next to each picture xfdesktop shows
    assert styles
    xfce.put("xfce4-desktop", styles[0], "int", 4)  # one screen of its own: it gets it back
    before = {p: xf.value("xfce4-desktop", p) for p in styles}
    icons = xf.value("xfce4-desktop", "/desktop-icons/style")
    size = xf.value("xfce4-desktop", "/desktop-icons/icon-size")
    xfce.apply({**look, "fit": "centered", "desktop-icons": False, "desktop-icon-size": "large"}, orig)
    assert {xf.value("xfce4-desktop", p) for p in styles} == {"1"}
    assert xf.value("xfce4-desktop", "/desktop-icons/style") == "0"
    assert xf.value("xfce4-desktop", "/desktop-icons/icon-size") == "64"
    xfce.apply(look, orig)
    assert {p: xf.value("xfce4-desktop", p) for p in styles} == before
    assert xf.value("xfce4-desktop", "/desktop-icons/style") == icons
    assert xf.value("xfce4-desktop", "/desktop-icons/icon-size") == size


def test_scroll_bars_on_xfce(xf, monkeypatch):
    """"Thanh cuộn": xsettings' /Gtk/OverlayScrolling while picked; unset again after."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert xf.value("xsettings", "/Gtk/OverlayScrolling") is None
    xfce.apply({**look, "overlay-scrolling": False}, orig)
    assert xf.value("xsettings", "/Gtk/OverlayScrolling") == "false"
    xfce.apply({**look, "overlay-scrolling": True}, orig)
    assert xf.value("xsettings", "/Gtk/OverlayScrolling") == "true"
    xfce.apply(look, orig)
    assert xf.value("xsettings", "/Gtk/OverlayScrolling") is None


def test_what_the_desktop_shows_on_xfce(xf, monkeypatch):
    """"Mục trên màn hình nền": xfdesktop's show-home, show-trash, show-filesystem, show-removable while picked; the
    account's own after."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    at = "/desktop-icons/file-icons/"
    before = {k: xf.value("xfce4-desktop", at + k) for k in ("show-home", "show-trash", "show-filesystem",
                                                            "show-removable")}
    xfce.apply({**look, "desktop-items": {"home": True, "trash": False, "computer": False, "drives": True}}, orig)
    assert {k: xf.value("xfce4-desktop", at + k) for k in before} == \
        {"show-home": "true", "show-trash": "false", "show-filesystem": "false", "show-removable": "true"}
    xfce.apply(look, orig)
    assert {k: xf.value("xfce4-desktop", at + k) for k in before} == before


def test_where_notifications_appear_on_xfce(xf, monkeypatch):
    """"Thông báo hiện ở": xfce4-notifyd's /notify-location while picked; unset again (CaramOS's own) after."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert xf.value("xfce4-notifyd", "/notify-location") is None
    xfce.apply({**look, "notify-place": "top"}, orig)
    assert xf.value("xfce4-notifyd", "/notify-location") == "top-right"
    xfce.apply({**look, "notify-place": "bottom"}, orig)
    assert xf.value("xfce4-notifyd", "/notify-location") == "bottom-right"
    xfce.apply(look, orig)
    assert xf.value("xfce4-notifyd", "/notify-location") is None


def test_slideshow_on_xfce(xf, monkeypatch):
    """"Tự đổi sang ảnh khác trong cùng thư mục": xfdesktop's backdrop-cycle-* on every screen and workspace (every N minutes),
    each as it was once nothing is picked."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    screens = [p.rsplit("/", 1)[0] for p in xfce.props("xfce4-desktop", "/backdrop") if p.endswith("/last-image")]
    assert screens
    xfce.put("xfce4-desktop", screens[0] + "/backdrop-cycle-timer", "uint", 30)  # one screen's own, from before
    xfce.apply({**look, "slideshow": 15}, orig)
    for s in screens:
        assert [xf.value("xfce4-desktop", f"{s}/backdrop-cycle-{k}") for k in ("enable", "period", "timer")] == \
            ["true", "1", "15"]
    xfce.apply(look, orig)
    assert xf.value("xfce4-desktop", screens[0] + "/backdrop-cycle-timer") == "30"
    assert not any(("xfce4-desktop", f"{s}/backdrop-cycle-enable") in xf.own for s in screens)
    xfce.apply({**look, "slideshow": 5}, orig)
    xfce.put("xfce4-desktop", screens[0] + "/backdrop-cycle-timer", "uint", 1)  # by hand meanwhile: it stays
    xfce.apply(look, orig)
    assert xf.value("xfce4-desktop", screens[0] + "/backdrop-cycle-timer") == "1"
    assert not any(("xfce4-desktop", f"{s}/backdrop-cycle-enable") in xf.own for s in screens)  # still goes off


def test_window_frame_on_xfce(xf, monkeypatch, frame_themes, tmp_path):
    """Cửa sổ's frame on Xfce: a copy of the xfwm4 frames redrawn. "Viền cửa sổ": the sides and bottom N px in the
    border's colour, the top rows of the title bar and the buttons too; "Góc cửa sổ": the title bar's top corners
    round (see-through pixels: xfwm4 shapes the frame with them) or square; "Thanh tiêu đề" Thấp: its pictures lower.
    The frames as they are again once nothing is picked."""
    from PIL import Image
    import frames
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    theme = look["theme"]
    src = frame_themes / theme / "xfwm4"
    src.mkdir(parents=True)
    (src / "themerc").write_text("button_offset=6\n")
    for focus in ("active", "inactive"):
        Image.new("RGBA", (8, 30), (200, 200, 200, 255)).save(src / f"left-{focus}.png")
        Image.new("RGBA", (30, 8), (200, 200, 200, 255)).save(src / f"bottom-{focus}.png")
        corner = Image.new("RGBA", (6, 30), (200, 200, 200, 255))
        corner.putpixel((0, 0), (0, 0, 0, 0))
        corner.save(src / f"top-left-{focus}.png")
        Image.new("RGBA", (30, 30), (220, 220, 220, 255)).save(src / f"close-{focus}.png")
        Image.new("RGBA", (4, 30), (210, 210, 210, 255)).save(src / f"title-1-{focus}.png")
    monkeypatch.setattr(xfce, "has_frames", lambda t: t == theme)
    spec = {"width": 2, "active": "#2b6a44", "inactive": "#a3a3a3", "corner": None, "titlebar": "on", "close": False}
    xfce.apply({**look, "frame": spec}, orig)
    drawn = xf.value("xfwm4", "/general/theme")
    assert drawn.startswith(theme + "-CaramOS-Looks-")
    d = frame_themes / drawn / "xfwm4"
    assert Image.open(d / "left-active.png").size == (2, 30)
    assert Image.open(d / "left-active.png").getpixel((0, 0)) == (0x2b, 0x6a, 0x44, 255)
    assert Image.open(d / "bottom-inactive.png").getpixel((5, 1)) == (0xa3, 0xa3, 0xa3, 255)
    top = Image.open(d / "top-left-active.png")
    assert top.getpixel((0, 0))[3] == 0 and top.getpixel((1, 10))[:3] == (0x2b, 0x6a, 0x44)  # the theme's corner
    assert top.getpixel((4, 5))[:3] == (200, 200, 200)
    assert Image.open(d / "close-inactive.png").getpixel((10, 1))[:3] == (0xa3, 0xa3, 0xa3)
    assert Image.open(d / "close-inactive.png").getpixel((10, 2))[:3] == (220, 220, 220)
    # Round corners 12 px and a low title bar: the other name, so xfwm4 reads the theme again.
    xfce.apply({**look, "frame": {**spec, "corner": 12, "titlebar": "thin"}}, orig)
    drawn2 = xf.value("xfwm4", "/general/theme")
    assert drawn2.startswith(theme + "-CaramOS-Looks-") and drawn2 != drawn and not (frame_themes / drawn).exists()
    d = frame_themes / drawn2 / "xfwm4"
    top = Image.open(d / "top-left-active.png")
    assert top.size == (12, frames.THIN_XFWM4)  # widened for the round
    assert top.getpixel((0, 0))[3] == 0 and top.getpixel((11, 11))[3] == 255  # round outside, solid inside
    assert top.getpixel((0, 15))[:3] == (0x2b, 0x6a, 0x44)  # the border follows the side
    assert Image.open(d / "title-1-active.png").size == (4, frames.THIN_XFWM4)
    assert Image.open(d / "close-active.png").size == (30, frames.THIN_XFWM4)
    xfce.apply({**look, "frame": {**spec, "width": 0, "corner": 0}}, orig)  # square: no see-through pixel
    d = frame_themes / xf.value("xfwm4", "/general/theme") / "xfwm4"
    assert Image.open(d / "top-left-inactive.png").getpixel((0, 0)) == (200, 200, 200, 255)
    xfce.apply(look, orig)
    assert xf.value("xfwm4", "/general/theme") == theme and not list(frame_themes.glob("*CaramOS-Looks*"))


def test_xfce_terminal_takes_the_monospace_font_while_one_is_picked(xf, monkeypatch, tmp_path):
    """Xfce's Terminal keeps its own font unless "Dùng phông chữ hệ thống" is on (VM 16/12: JetBrains Mono picked, the
    Terminal stayed Monospace 10). On while "Phông chữ đều" picks a font, then as it was."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply({**look, "mono-font": "JetBrains Mono"}, orig)
    assert xf.value("xfce4-terminal", "/font-use-system") == "true"
    xfce.apply({**look, "mono-font": "IBM Plex Mono"}, orig)
    xfce.apply(look, orig)
    assert ("xfce4-terminal", "/font-use-system") not in xf.own  # unset before, unset again
    xfce.put("xfce4-terminal", "/font-use-system", "bool", False)  # the account's own choice
    xfce.apply({**look, "mono-font": "JetBrains Mono"}, orig)
    xfce.apply(look, orig)
    assert xf.value("xfce4-terminal", "/font-use-system") == "false"
    xfce.apply({**look, "mono-font": "JetBrains Mono"}, orig)
    xfce.put("xfce4-terminal", "/font-use-system", "bool", False)  # turned off by hand meanwhile: stays off
    xfce.apply(look, orig)
    assert xf.value("xfce4-terminal", "/font-use-system") == "false"
    assert not (apply.STATE / xfce.TERMINAL_MARK).exists()


def test_a_wallpaper_changed_by_hand_stays_on_xfce(xf, monkeypatch):
    """engine.by_hand on Xfce: the wallpapers read as one picture, and a look applied over one changed by hand
    leaves it (keep-bg), where a look without a picture of its own would put back the one from before the first."""
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "XFCE")
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert engine.live_parts()["wallpaper"] == look["bg"] == engine.look_parts(look)["wallpaper"]
    xfce.set_wallpaper("/srv/ảnh/mèo.jpg")
    assert engine.live_parts()["wallpaper"] == "/srv/ảnh/mèo.jpg"
    xfce.apply(engine.keep_by_hand({**look, "bg": None}, {"wallpaper": "/srv/ảnh/mèo.jpg"}), orig)
    assert set(xfce.wallpapers().values()) == {"/srv/ảnh/mèo.jpg"}


def test_the_motion_level_holds_on_a_look_s_new_bars(xf, monkeypatch):
    """Nhẹ and Tắt show autohidden bars at once (popdown-speed 0, motion.py); a look's new bars kept that, and
    motion.json knows them instead of the bars that are gone."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    panel_key = "xfconf xfce4-panel /panels/panel-{}/popdown-speed uint".format
    others = {"xfconf xsettings /Gtk/EnableAnimations bool": "false"}
    motion.save({"choice": "auto", "level": "off", "keys": {**others, panel_key(1): "0", panel_key(3): "0"}})
    xfce.apply(*look_for("mac-light"))
    panels = xf.value("xfce4-panel", "/panels")
    assert len(panels) == 2  # the top bar and the dock
    assert [xf.value("xfce4-panel", f"/panels/panel-{n}/popdown-speed") for n in panels] == ["0", "0"]
    assert motion.load()["keys"] == {**others, **{panel_key(n): "0" for n in panels}}
    motion.save({"choice": "full", "level": "full", "keys": {}})
    xfce.apply(*look_for("win-light"))
    assert xf.value("xfce4-panel", "/panels/panel-1/popdown-speed") is None  # Đầy đủ: the panel's own speed
    assert motion.load()["keys"] == {}


def test_the_lock_of_machine_look_sees_a_change_on_xfce(xf, monkeypatch):
    """Mọi tài khoản (design 7.18) compares these at each login while locked: on Xfce they are xfconf's, not Cinnamon's."""
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "XFCE")
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    xfce.apply(*look_for("win-light"))
    before = engine.live_keys()
    assert set(before) == {"xfce4-panel bars", "xsettings /Net/ThemeName", "xsettings /Net/IconThemeName",
                           "xsettings /Gtk/CursorThemeName", "xfwm4 /general/theme", "xfce4-desktop wallpapers"}
    assert json.loads(before["xfce4-panel bars"]) == {"1": [100, 3, 5, 6, 15], "2": [1, 2]}
    assert engine.live_keys() == before  # nothing changed: the next login applies nothing
    xfce.put("xsettings", "/Net/IconThemeName", "string", "Papirus")
    assert engine.live_keys() != before


def test_caramos_look_puts_caramos_panels_back_with_the_favourites_and_pins(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    apps = xf.system.parent / "applications"
    apps.mkdir()
    for name in ("nemo.desktop", "firefox.desktop", "caramos-app-center.desktop"):
        (apps / name).write_text("")
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    xf.own[("xfce4-panel", "/plugins/plugin-1/favorites")] = ["firefox.desktop", "my.desktop"]
    xfce.write_rc(xfce.DOCKLIKE, {**xfce.docklike_defaults(), "pinned": "mine;firefox;"})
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
        assert 1 in ids and (2 in ids or pid.startswith("hypr-")), f"{pid}: no Start menu or dock"  # Hyprland: none
        assert set(ids) <= {1, 2, 3, 5, 6, 15, engine.XFCE_TRASH, engine.XFCE_CLOCK, engine.XFCE_PAGER} | \
            set(range(100, 200)), pid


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
    assert "#whiskermenu-1 button, #caramos-launcher-1 button {\n  margin-top: 26px;" in css
    # The Unity top bar is opaque: the Control Center's clock takes its colour (#3c3b37).
    assert "background-color: rgba(60, 59, 55, 1);" in css
    p = engine.load_preset("mac-light")
    css = engine.compose_xfce(MODS, engine.resolve(MODS, p["modules"], "light"), "light")
    assert "margin-top: 26px" not in css and "Control Center: the colour" not in css  # see-through top bar


def test_the_windows_11_look_draws_list_rows_solid_in_xfce_settings():
    """Fluent's selected row in a list is see-through, alpha(currentColor, 0.1): Xfce's Appearance settings drew the
    theme in use as a black bar. The layer gives the same colour, solid."""
    for variant, colour in (("light", "#e9e9e9"), ("dark", "#404040")):
        sel = engine.resolve(MODS, engine.load_preset(f"win-{variant}")["modules"], variant)
        css = engine.compose_xfce(MODS, sel, variant)
        assert f"\ntreeview.view:selected {{\n  background-color: {colour};" in css


def test_bars_are_broken_without_a_bar_a_start_a_dock_or_an_installed_plugin(xf):
    assert xfce.bars_broken() == (None, {"panels": {"1": [1], "2": [2], "3": [3, 5, 6, 15]}})
    xf.own[("xfce4-panel", "/panels/panel-1/plugin-ids")] = ["3"]
    xf.own[("xfce4-panel", "/panels/panel-3/plugin-ids")] = ["5", "6", "15"]
    assert xfce.bars_broken()[0] == "no Start"
    del xf.own[("xfce4-panel", "/panels/panel-1/plugin-ids")]
    xf.own[("xfce4-panel", "/panels/panel-2/plugin-ids")] = ["1"]
    assert xfce.bars_broken()[0] == "no dock"
    xfce.NO_TASKS.touch()  # "Ứng dụng trên thanh" off: the look has no dock
    assert xfce.bars_broken()[0] is None
    xfce.NO_TASKS.unlink()
    xf.own[("xfce4-panel", "/panels/panel-2/plugin-ids")] = ["2", "40"]  # plugin-40 has no type
    assert xfce.bars_broken()[0] == "a plugin that is not installed"
    xf.own[("xfce4-panel", "/plugins/plugin-40")] = "weather"  # no weather.desktop
    assert xfce.bars_broken()[0] == "a plugin that is not installed"
    xf.own[("xfce4-panel", "/panels")] = []
    reason, before = xfce.bars_broken()
    assert reason == "no bar" and before == {"panels": {}}


def test_hoan_tac_of_a_repair_puts_the_broken_bars_back(xf):
    before = {"panels": {"1": [3], "2": [2]}}
    assert xfce.put_bars_back(before)
    assert xf.restarts == ["stop", "start"]
    assert xf.value("xfce4-panel", "/panels") == ["1", "2"]
    assert xf.value("xfce4-panel", "/panels/panel-1/plugin-ids") == ["3"]
    assert not xfce.put_bars_back({"panels": None})


def test_a_session_on_xfce_undoes_a_change_left_waiting_or_repairs(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(engine, "PENDING", tmp_path / "pending")
    monkeypatch.setattr(engine, "LOCK", tmp_path / "lock")
    monkeypatch.setattr(engine, "CONF", tmp_path)
    monkeypatch.setattr(engine, "undo", lambda pending=False, quiet=False: calls.append(("undo", pending)))
    monkeypatch.setattr(engine, "repair", lambda: calls.append(("repair",)))
    engine.session()
    (tmp_path / "pending").write_text("{}")
    engine.session()
    assert calls == [("repair",), ("undo", True)]


def test_refresh_writes_the_layer_in_use_again_under_its_own_name(xf, monkeypatch, tmp_path):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    name = xf.value("xsettings", "/Net/ThemeName")
    css = xfce.THEMES / name / "gtk-3.0" / "gtk.css"
    css.write_text("old")
    # Refresh runs before the session (Xsession.d), so it reads xfconf's files: an xfconfd it started then would lack
    # the session's XDG_CONFIG_DIRS, with CaramOS's panel defaults in it, and the panel starting next would drop every
    # plugin it found without a type.
    home = tmp_path / "config"
    (home / "xfce4/xfconf/xfce-perchannel-xml").mkdir(parents=True)
    (home / "xfce4/xfconf/xfce-perchannel-xml/xsettings.xml").write_text(
        '<channel name="xsettings" version="1.0"><property name="Net" type="empty">'
        f'<property name="ThemeName" type="string" value="{name}"/></property></channel>')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_DIRS", str(tmp_path / "none"))
    xf.calls.clear()
    p = engine.load_preset("win-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    engine.refresh_layer(MODS, sel, {"variant": "light", "pins": p.get("pins")})
    assert xf.calls == []  # nothing asked of xfconfd
    assert xf.value("xsettings", "/Net/ThemeName") == name and "XfcePanelWindow" in css.read_text()
    assert not (xfce.THEMES / [n for n in xfce.LAYERS if n != name][0]).exists()


PANEL_XML_SYSTEM = """<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <value type="int" value="2"/>
    <property name="panel-1" type="empty">
      <property name="position" type="string" value="p=8;x=0;y=0"/>
      <property name="plugin-ids" type="array"><value type="int" value="1"/></property>
    </property>
    <property name="panel-2" type="empty">
      <property name="plugin-ids" type="array"><value type="int" value="2"/></property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="whiskermenu"/>
    <property name="plugin-2" type="string" value="docklike"/>
    <property name="plugin-3" type="string" value="systray"/>
  </property>
</channel>
"""


def test_the_login_step_reads_the_bars_from_xfconf_files(xf, monkeypatch, tmp_path):
    system, home = tmp_path / "etc-xdg", tmp_path / "config"
    for d in (system, home):
        (d / "xfce4/xfconf/xfce-perchannel-xml").mkdir(parents=True)
    (system / "xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").write_text(PANEL_XML_SYSTEM)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_DIRS", f"{system}:{tmp_path / 'none'}")
    values = xfce.xml_channel("xfce4-panel")
    assert values["/panels"] == ["1", "2"] and values["/panels/panel-1/position"] == "p=8;x=0;y=0"
    assert xfce.bars_broken(values) == (None, {"panels": {"1": [1], "2": [2]}})
    # The account's own file wins, property by property: its panel 2 holds the tray only, so there is no dock.
    (home / "xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").write_text(
        '<channel name="xfce4-panel" version="1.0"><property name="panels" type="array"><value type="int" value="1"/>'
        '<value type="int" value="2"/><property name="panel-2" type="empty"><property name="plugin-ids" type="array">'
        '<value type="int" value="3"/></property></property></property></channel>')
    assert xfce.bars_broken(xfce.xml_channel("xfce4-panel"))[0] == "no dock"
    assert xf.calls == []  # nothing asked of xfconfd


def test_the_login_step_knows_the_engine_s_files():
    import session
    assert session.CONF == engine.CONF
    assert {session.CONF / n for n in ("pending", "active.json", "repair-off")} == {
        engine.PENDING, engine.ACTIVE, engine.REPAIR_OFF}


def test_a_finder_look_hides_nemo_s_bars_and_caramos_gives_them_back(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    gs = {f"{s} {k}": "true" for s, k in xfce.NEMO_KEYS}
    monkeypatch.setattr(xfce, "gget", lambda s, k: gs.get(f"{s} {k}"))
    monkeypatch.setattr(xfce, "gset", lambda s, k, v: gs.__setitem__(f"{s} {k}", v))
    orig = xfce.save_orig()
    look, _ = look_for("mac-light")
    nemo = [f"{s} {k}" for s, k in xfce.NEMO_KEYS]
    xfce.apply(look, orig)
    assert {gs[k] for k in nemo} == {"false"}
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert {gs[k] for k in nemo} == {"true"}


def test_every_look_gives_nemo_cinnamon_s_bars_and_caramos_gives_them_back(xf, monkeypatch):
    """Nemo as under a look on Cinnamon (apply.NEMO_LOOK): no menu bar, the places in the side pane (round 3, 20/12:
    Xfce had the menu bar and the folder tree). CaramOS's own look gives the account's own back, also to an account
    whose first look came before these settings were kept."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    gs = {"org.nemo.preferences disable-menu-warning": "false", "org.nemo.window-state start-with-menu-bar": "true",
          "org.nemo.window-state side-pane-view": "'tree'"}
    own = dict(gs)
    monkeypatch.setattr(xfce, "gget", lambda s, k: gs.get(f"{s} {k}"))
    monkeypatch.setattr(xfce, "gset", lambda s, k, v: gs.__setitem__(f"{s} {k}", v))
    xfce.ORIG.parent.mkdir(parents=True, exist_ok=True)
    xfce.ORIG.write_text(json.dumps({"wallpapers": {}, "pins": None, "nemo": {}, "lotus-icons": None}))
    orig = xfce.save_orig()
    assert orig["nemo-look"] == own
    for preset in ("win-light", "caramos", "mac-dark"):
        look, _ = look_for(preset)
        xfce.apply(look, orig)
        assert {k: gs[k] for k in own} == {f"{s} {k}": v for s, k, v in apply.NEMO_LOOK}
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert {k: gs[k] for k in own} == own


def test_nemo_keys_are_apply_s():
    assert set(xfce.NEMO_KEYS) == set(apply.MAC_NEMO)


def test_a_theme_without_window_frames_gets_caramos_s_not_the_last_look_s(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    xf.own[("xfwm4", "/general/theme")] = "MacTahoe-Light"
    look, orig = look_for("win-light")
    frames = xfce.theme_path(look["theme"]) / "xfwm4" / "themerc"
    frames.unlink(missing_ok=True)
    xfce.apply(look, orig)
    assert xf.value("xfwm4", "/general/theme") == "Cinnamon-Delight"
    xfce.apply({**look, "own-theme": "Cinnamon-Delight-Dark"}, orig)  # a dark look: CaramOS's dark frames
    assert xf.value("xfwm4", "/general/theme") == "Cinnamon-Delight-Dark"
    xfce.apply({**look, "own-theme": "no-such-theme"}, orig)  # none at all: Xfce's default
    assert ("xfwm4", "/general/theme") not in xf.own


def test_the_desktop_labels_read_on_the_wallpaper():
    p = engine.load_preset("win-light")
    sel = engine.resolve(MODS, p["modules"], "light")
    # Owner 19/12 ("làm như macOS"): white names over a light picture as well as a dark one.
    assert "color: #1d1d1f;" not in engine.compose_xfce(MODS, sel, "light", "light")
    assert "color: #ffffff;" in engine.compose_xfce(MODS, sel, "light", "light")
    assert "color: #ffffff;" in engine.compose_xfce(MODS, sel, "light", "dark")
    assert "color: #ffffff;" in engine.compose_xfce(MODS, sel, "dark")


def test_caramos_s_own_look_in_dark_has_caramos_s_dark_wallpaper(xf, monkeypatch, tmp_path):
    light, dark = tmp_path / "sage.jpg", tmp_path / "indigo.jpg"
    light.write_bytes(b"x"), dark.write_bytes(b"x")
    monkeypatch.setattr(xfce, "LIGHT_WALLPAPERS", (str(light),))
    monkeypatch.setattr(xfce, "DARK_WALLPAPER", str(dark))
    prop = "/backdrop/screen0/monitorVirtual-1/workspace0/last-image"
    orig = {"wallpapers": {prop: str(light)}}
    xfce.apply(xfce.caramos_look(engine.own_set(True), True), orig)
    assert xf.value("xfce4-desktop", prop) == str(dark)
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert xf.value("xfce4-desktop", prop) == str(light)
    orig = {"wallpapers": {prop: "/srv/ảnh/nhà.jpg"}}  # the user's own picture stays in both halves
    xfce.apply(xfce.caramos_look(engine.own_set(True), True), orig)
    assert xf.value("xfce4-desktop", prop) == "/srv/ảnh/nhà.jpg"


def test_the_caramos_look_in_dark_has_indigo_night_on_xfce_too(xf, monkeypatch, tmp_path):
    """The dark CaramOS look, the default of a new account, kept Sage Mist on Xfce with the dark half's white labels
    (VM, 16/12): only CaramOS cổ điển swapped the picture. Now every look that keeps the account's wallpaper does,
    as on Cinnamon (engine.own_half_uri); a picture of the user's own and a look's own picture stay as they are."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    light, dark = tmp_path / "sage.jpg", tmp_path / "indigo.jpg"
    light.write_bytes(b"x"), dark.write_bytes(b"x")
    monkeypatch.setattr(xfce, "LIGHT_WALLPAPERS", (str(light),))
    monkeypatch.setattr(xfce, "DARK_WALLPAPER", str(dark))
    prop = "/backdrop/screen0/monitorVirtual-1/workspace0/last-image"
    for preset, picture in (("caramos-dark", dark), ("caramos", light), ("caramos-dark", dark), ("caramos", light)):
        look, orig = look_for(preset, css=True)
        assert look["bg"] is None and look["css"]
        orig = {"wallpapers": {prop: str(light)}}
        xfce.apply(look, orig)
        assert xf.value("xfce4-desktop", prop) == str(picture), preset
    look, _ = look_for("caramos-dark", css=True)
    xfce.apply(look, {"wallpapers": {prop: "/srv/ảnh/nhà.jpg"}})
    assert xf.value("xfce4-desktop", prop) == "/srv/ảnh/nhà.jpg"
    look, orig = look_for("win-light")
    xfce.apply(look, orig)
    assert xf.value("xfce4-desktop", prop).endswith("Hoa khế sáng.jpg")


def test_windows_move_out_from_under_a_new_top_or_left_bar(xf, monkeypatch):
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    for preset, edges in (("mac-light", [["top"]]), ("unity-light", [["left", "top"]]), ("win-light", [])):
        xf.cleared.clear()
        look, orig = look_for(preset)
        xfce.apply(look, orig)
        assert xf.cleared == edges, preset  # the Dock hides itself, and the Windows bar is at the bottom


def test_shelf_on_xfce_is_one_bar_or_three_islands():
    """The shelf on Xfce: "Một thanh liền" is one panel along the bottom, the theme layer paints it; "Ba cụm" is CaramOS's
    three panels with the islands imported (the shelf's CSS gives them the new colours). The marks under running
    apps: Cinnamon's on "Một thanh liền", drawn by the shelf's CSS; on the islands docklike's, a short orange bar under the
    focused app and a dot under the others."""
    p = engine.load_preset("win-light")
    for style in ("shelf", "islands"):
        for v in ("light", "dark"):
            modules = json.loads(json.dumps(p["modules"]))
            modules["taskbar"] = {"use": "shelf", "style": style}
            modules["windows"] = {"use": "chromeos"}
            sel = engine.resolve(MODS, modules, v)
            css = engine.compose_xfce(MODS, sel, v)
            look = engine.xfce_look(MODS, sel, v, {"wallpapers": {}}, css)
            panels = look["panels"]
            if style == "shelf":
                assert [(q["position"], q["length"], q["size"], q["background"]) for q in panels] == [
                    (12, 100, 48, "theme"), (10, 1, 48, [0.0, 0.0, 0.0, 0.0])]  # its apps in the middle, over it
                # See-through as on Cinnamon (owner, 15/12): xfwm4's compositor is on by default in CaramOS.
                glass = "rgba(238, 243, 239, 0.82)" if v == "light" else "rgba(22, 26, 23, 0.78)"
                assert look["islands"] is None
                assert f"#XfcePanelWindow,\n#XfcePanelWindowWrapper {{\n  background-color: {glass};" in css
            else:
                assert [(q["position"], q["length"]) for q in panels] == [(8, 1), (10, 1), (4, 1)]
                assert all(q["fill"][3] == 0 for q in panels)
                assert look["islands"] == v and "@define-color caramos_island " in css
            assert 15 not in [i for q in panels for i in q["plugins"]]  # no Show desktop
            # "Một thanh liền": Cinnamon's marks, drawn by the shelf's CSS (acceptance B26); the islands: docklike's
            assert (look["dock"]["indicator"], look["dock"]["inactive_indicator"], look["dock"]["color"]) == (
                ("none", "none") if style == "shelf" else ("pill", "dot")) + ("#f9a825",)
            assert ("#docklike-plugin button.open_group,\n" in css) is (style == "shelf")
    rc = xfce.docklike_values({"icon": 32, "indicator": "pill", "inactive_indicator": "dot", "color": "#f9a825"})
    assert (rc["indicatorStyle"], rc["inactiveIndicatorStyle"], rc["indicatorColor"]) == ("2", "1", "rgb(249,168,37)")


def test_no_box_behind_the_control_center_on_a_bar_the_layer_paints():
    """The owner (15/12): a square box behind the clock and the status on the dark shelf. The layer's CSS paints the
    shelf (and the Windows bar) see-through; a fill of the bar's colour behind the Control Center painted it twice.
    Only a bar xfce4-panel paints itself (Unity's) gives the Control Center its colour."""
    for preset, style, fill in (("caramos-dark", None, False), ("caramos", None, False), ("caramos-dark", "islands", False),
                                ("caramos", "islands", False), ("win-dark", None, False), ("unity-dark", None, True)):
        p = engine.load_preset(preset)
        mods = before_glass(preset, p["modules"])
        if style:
            mods["taskbar"] = {"use": "shelf", "style": style}  # a look from before the blocks: the shelf's "Ba cụm"
        variant = p.get("variant", "light")
        sel = engine.resolve(MODS, mods, variant)
        css = engine.compose_xfce(MODS, sel, variant)
        assert ("Control Center: the colour of its panel" in css) is fill, (preset, style)
        if engine.legacy_sel(MODS, sel, variant)["taskbar"]["use"] == "shelf" and not style:
            # The shapes on "Một thanh liền" are its round pills only ("Ba cụm": the islands of panel-islands.css).
            pills = css[css.index("#caramos-cc-indicator > box,"):]
            assert "border-radius: 16px;" in pills.split("}")[0]


def test_the_khe_is_36_px_on_the_xfce_shelf_as_on_cinnamon():
    """The owner (15/12): the round khế looked smaller than the apps. Whisker draws its picture at the bar's icon size;
    the shelf draws it bigger, to 36 px, the start-button size the new look gives Cinnamon's menu button."""
    p = engine.load_preset("caramos-dark")
    assert p["modules"]["start-button"]["size"] == 36
    for icon, scale in ((32, "1.125"), (24, "1.5")):
        mods = {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "apps_icon": icon}}
        sel = engine.resolve(MODS, mods, "dark")
        css = engine.compose_xfce(MODS, sel, "dark")
        rule = css[css.index("#caramos-launcher-1 button image {"):]
        assert f"-gtk-icon-transform: scale({scale});" in rule.split("}")[0]


def test_the_python_control_center_takes_the_shelfs_colour():
    """CaramOS up to 1.5.4.x runs the Python Control Center in a see-through window of its own (window.caramos-cc-plug):
    under the shelf, which the layer paints, it was a hole from the date to the status. That window takes the bar's
    colour, as see-through as the bar; the Control Center's own widgets get nothing (the C Control Center of
    xfce4-caramos-plugin 2.0 sits in the panel's wrapper, which the layer paints already)."""
    for preset, style, plug in (("caramos-dark", None, "rgba(22, 26, 23, 0.78)"), ("caramos", None, "rgba(238, 243, 239, 0.82)"),
                                ("win-dark", None, "rgba(32, 32, 32, 0.94)"), ("caramos", "islands", None), ("unity-dark", None, None)):
        p = engine.load_preset(preset)
        mods = before_glass(preset, p["modules"])
        if style:
            mods["taskbar"] = {"use": "shelf", "style": style}  # a look from before the blocks: the shelf's "Ba cụm"
        variant = p.get("variant", "light")
        sel = engine.resolve(MODS, mods, variant)
        css = engine.compose_xfce(MODS, sel, variant)
        if plug:
            rule = css[css.index("window.caramos-cc-plug > box {"):]
            assert f"background-color: {plug};" in rule.split("}")[0], (preset, style)
            assert "Control Center: the colour of its panel" not in css
        else:
            assert "window.caramos-cc-plug" not in css, (preset, style)


def test_the_launcher_s_button_has_cinnamon_s_ring():
    """The owner (15/12): a square patch, up to the screen's edge, on the khế while the launcher was open. On the shelf
    (Kệ liền and 3 đảo) the launcher's button draws nothing but a 4 px ring round the 36 px plate when pointed at and
    open, as Cinnamon's khế: round the picture's 32 px box (icon 32), so 6 px beyond it. In the colour of every other
    patch on the bar, HOVER, as Cinnamon's circle (20/12: PILL_HOVER, lighter than the shelf where the rest darkened
    it)."""
    for style in ("shelf", "islands"):
        for variant, hover in (("dark", "rgba(255, 255, 255, 0.06)"), ("light", "rgba(0, 0, 0, 0.05)")):
            p = engine.load_preset("caramos-dark")
            mods = {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "style": style}}
            sel = engine.resolve(MODS, mods, variant)
            css = engine.compose_xfce(MODS, sel, variant)
            ring = css[css.index("#caramos-launcher-1 button:hover image,"):].split("}")[0]
            assert f"box-shadow: 0 0 0 6px {hover};" in ring and "#caramos-launcher-1 button:checked image" in ring
            box = css[css.index("#caramos-launcher-1 button image {\n  margin"):].split("}")[0]
            assert "margin: 7px 8px 7px 5px;" in box and "border-radius: 999px;" in box  # the khế 9 px from the end
            # caramos-launcher's own patch (its text colour, faint) is see-through: the ring is all that shows.
            assert "#caramos-launcher-1 button {\n  color: transparent;\n}" in css
            calm = css[css.index("#whiskermenu-1 button:hover,"):].split("}")[0]
            assert "#caramos-launcher-1 button:checked" in calm and "background-color: transparent;" in calm


def test_gtk_css_is_written_before_the_panel_starts_again(monkeypatch, tmp_path):
    """xfce.apply() starts the panel again and the new panel reads ~/.config/gtk-3.0/gtk.css once: written after it, the
    Control Center's card kept the dark mode's colours after dark to light (xfce4-caramos-plugin 2.2.0 tests, #201).
    A gtk.css of the person's own still stops the look, after the rest of it is in place."""
    import engine
    order = []
    monkeypatch.setattr(apply, "USER_GTK", tmp_path / "gtk.css")
    monkeypatch.setattr(xfce, "apply", lambda look, orig: order.append(("panel", (tmp_path / "gtk.css").read_text()
                                                                         if (tmp_path / "gtk.css").exists() else None)))
    engine.apply_xfce({}, {}, apply.MARK + "\nlight")
    assert order == [("panel", apply.MARK + "\nlight")]
    (tmp_path / "gtk.css").write_text("mine")
    order.clear()
    with pytest.raises(SystemExit):
        engine.apply_xfce({}, {}, apply.MARK + "\ndark")
    assert order == [("panel", "mine")]


def test_a_new_gtk_css_starts_the_panel_again_when_the_look_did_not(monkeypatch, tmp_path):
    """Re-check 21/12: CaramOS to CaramOS tối (or the Control Center's Chế độ tối) keeps the panels, so xfce.apply()
    did not start the panel again, and the panel reads ~/.config/gtk-3.0/gtk.css only when it starts (GTK 3 loads it
    once): the Control Center stayed light on a dark desktop until the next login. A look that started the panel
    again, or the same gtk.css, needs no second start."""
    import engine
    monkeypatch.setattr(apply, "USER_GTK", tmp_path / "gtk.css")
    monkeypatch.setattr(xfce, "live", lambda: True)
    pids, events = ["1"], []
    monkeypatch.setattr(xfce, "panel_pid", lambda: pids[0])
    monkeypatch.setattr(xfce, "stop_panel", lambda: events.append("stop"))
    monkeypatch.setattr(xfce, "start_panel", lambda: events.append("start"))
    monkeypatch.setattr(xfce, "apply", lambda look, orig: events.append("apply"))
    engine.apply_xfce({}, {}, apply.MARK + "\nlight")
    assert events == ["apply", "stop", "start"]
    events.clear()
    engine.apply_xfce({}, {}, apply.MARK + "\nlight")  # the same text
    assert events == ["apply"]
    events.clear()

    def restarted(look, orig):
        events.append("apply")
        pids[0] = "2"
    monkeypatch.setattr(xfce, "apply", restarted)
    engine.apply_xfce({}, {}, apply.MARK + "\ndark")
    assert events == ["apply"]


def test_a_choice_can_be_cinnamon_only():
    """A choice marked "xfce": false: customize.py does not show it on Xfce (engine.xfce_option) and the engine takes
    the option's default there when a look picked it (engine.xfce_options), as for a whole option so marked. Made for
    the Thanh trên's "Một thanh nổi", which Xfce cannot draw; any module may mark a choice so."""
    opt = {"key": "style", "type": "choice", "default": "strip",
           "choices": [{"value": "strip"}, {"value": "islands"}, {"value": "floating", "xfce": False}]}
    m = {"options": [opt, {"key": "float", "type": "int", "default": 4, "min": 0, "max": 12}]}
    assert [c["value"] for c in engine.xfce_option(opt)["choices"]] == ["strip", "islands"]
    assert engine.xfce_option(m["options"][1]) is m["options"][1]
    assert engine.xfce_options(m, {"style": "floating", "float": 8}) == {"style": "strip", "float": 8}
    assert engine.xfce_options(m, {"style": "islands", "float": 8}) == {"style": "islands", "float": 8}
    customize = (pathlib.Path(engine.__file__).parent / "customize.py").read_text(encoding="utf-8")
    assert "engine.xfce_option(o) if XFCE else o" in customize
    # A default is never a choice Xfce does not show.
    for slot, mods in engine.load_modules().items():
        for mod in mods.values():
            for o in mod.get("options", []):
                off = [c["value"] for c in o.get("choices", []) if c.get("xfce") is False]
                assert engine.by_variant(o["default"], "light") not in off and \
                    engine.by_variant(o["default"], "dark") not in off, (slot, mod["id"], o["key"])


def test_the_dock_fits_between_its_corners(monkeypatch):
    """The dock with no top bar (engine.xfce_layout: a panel in each corner): its icons as big as the look says, smaller
    on a screen too narrow for them and the corners, never under 24 px; unknown width, as the look says."""
    assert xfce.dock_fit(60, 1920, 13, 380, 16) == 60
    assert xfce.dock_fit(60, 1600, 13, 380, 16) == 44  # (1600 - 760 - 53) // 13 - 16: an app every icon + gap px
    assert xfce.dock_fit(60, 2560, 13, 380, 16) == 60
    assert xfce.dock_fit(60, 1366, 13, 380, 16) == 26
    assert xfce.dock_fit(60, 1024, 13, 380, 16) == 24
    assert xfce.dock_fit(60, 1366, 9, 220, 16) == 60
    assert xfce.dock_fit(60, None, 13, 380, 16) == 60
    panels = [{"slot": "taskbar", "size": 84, "plugins": [1]}, {"slot": "taskbar", "size": 84, "plugins": [2], "fit": 420},
              {"slot": "taskbar", "size": 84, "plugins": [3, 5, 6]}]
    dock = {"icon": 60, "pins": ["a.desktop"] * 8, "gap": 16}
    icon = xfce.dock_fit(60, xfce.screen_width(), 8 + xfce.DOCK_OPEN, 420, 16)
    out, fit = xfce.fitted(panels, dock)
    assert fit["icon"] == icon and [p["size"] for p in out] == [84 - (60 - icon)] * 3
    assert xfce.fitted(panels[:1], dock) == (panels[:1], dock)
    # 1366 px with "Thùng rác": one more icon in the middle, the launcher at the dock's icon size.
    monkeypatch.setattr(xfce, "screen_width", lambda: 1366)
    panels[1] = {**panels[1], "icon": 60, "plugins": [2, engine.XFCE_TRASH]}
    out, fit = xfce.fitted(panels, dock)
    icon = xfce.dock_fit(60, 1366, 8 + xfce.DOCK_OPEN + 1, 420, 16)
    assert icon < 60 and fit["icon"] == icon and out[1]["icon"] == icon and "icon" not in out[0]
def test_the_start_button_takes_its_size_on_xfce():
    """"Cỡ" of the Start button "Khế" on Xfce as on Cinnamon (owner 16/12: both editions alike): Whisker draws the
    picture at the icon size of its panel, the look scales it to the size picked. CaramOS classic has no Khế: as it
    was."""
    def start_css(pid, **changes):
        p = engine.load_preset(pid)
        modules = json.loads(json.dumps(p["modules"]))
        modules["start-button"].update(changes)
        sel = engine.resolve(MODS, modules, p["variant"])
        engine.compose(MODS, sel, p["variant"], build=False)
        css = engine.compose_xfce(MODS, sel, p["variant"])
        return css[css.index("start-button: khe"):] if "start-button: khe" in css else ""
    assert "-gtk-icon-transform: scale(1.125);" in start_css("mac-light")  # 18 px on the top bar's 16
    # Among the apps as big as their icons, as on Cinnamon (build_look; QA 20/12: 32 px on Xfce, 48 on Cinnamon)
    assert "-gtk-icon-transform: scale(1);" in start_css("unity-light")
    assert "-gtk-icon-transform: scale(1.5);" in start_css("mac-light", size=24)
    assert start_css("caramos-classic") == ""
    assert "xfce" not in {o["key"]: o for o in MODS["start-button"]["khe"]["options"]}["size"]


def test_the_dock_has_its_trash_on_xfce(xf):
    """"Thùng rác" of the dock and of Unity on Xfce as on Cinnamon: a launcher after the apps that opens Thunar's
    trash, the file written by the look; the dock's shelf goes on round it."""
    for pid, slot in (("mac-light", "taskbar"), ("unity-light", "taskbar")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        panels = engine.xfce_layout(MODS, sel)
        bar = next(p for p in panels if p["slot"] == slot and engine.XFCE_ITEMS["tasks"] in p["plugins"])
        assert bar["plugins"][-1] == engine.XFCE_TRASH, pid
        xfce.write_own(panels)
        assert xf.own[("xfce4-panel", f"/plugins/plugin-{engine.XFCE_TRASH}")] == "launcher"
        assert xf.own[("xfce4-panel", f"/plugins/plugin-{engine.XFCE_TRASH}/items")] == [str(engine.XFCE_TRASH_FILE)]
        assert "Exec=thunar trash:///" in engine.XFCE_TRASH_FILE.read_text()
        engine.compose(MODS, sel, "light", build=False)
        css = engine.compose_xfce(MODS, sel, "light")
        assert "#launcher-230 button" in css  # Unity's: right after the apps, lit as Cinnamon's (QA 20/12)
    sel = engine.resolve(MODS, {**engine.load_preset("mac-light")["modules"],
                                "taskbar": {**engine.load_preset("mac-light")["modules"]["taskbar"], "apps_trash": False}},
                         "light")
    assert all(engine.XFCE_TRASH not in p["plugins"] for p in engine.xfce_layout(MODS, sel))


def box_sides(css, selector):
    """The left and right margin, border and padding of a selector in CSS, as GTK takes them: its rules in order, a
    longhand or a shorthand (one to four values) after another wins."""
    sides = {"margin": [0, 0], "border": [0, 0], "padding": [0, 0]}
    for body in re.findall(r"(?m)^" + re.escape(selector) + r" \{\n(.*?)^\}", css, re.S):
        for prop, value in re.findall(r"(?m)^\s*([a-z-]+):\s*([^;]+);", body):
            words = [w for w in value.split() if re.fullmatch(r"-?\d+(px)?", w)]
            nums = [int(w.removesuffix("px")) for w in words]
            if prop in ("margin", "padding") and nums:
                lr = {1: (0, 0), 2: (1, 1), 3: (1, 1), 4: (3, 1)}[len(nums)]
                sides[prop] = [nums[lr[0]], nums[lr[1]]]
            elif prop == "border" and nums:
                sides["border"] = [nums[0], nums[0]]
            elif prop == "border-width" and nums:
                lr = {1: (0, 0), 2: (1, 1), 3: (1, 1), 4: (3, 1)}[len(nums)]
                sides["border"] = [nums[lr[0]], nums[lr[1]]]
            for side, i in (("left", 0), ("right", 1)):
                for kind in ("margin", "padding"):
                    if prop == f"{kind}-{side}":
                        sides[kind][i] = nums[0]
                if prop == f"border-{side}-width":
                    sides["border"][i] = nums[0]
    return sides


def test_the_dock_is_laid_out_as_on_cinnamon():
    """QA 20/12, round 2, the macOS look at 1280 x 800: on Xfce each app 80 px after the one before it, 76 on Cinnamon
    (docklike puts its 84 px panel's size / 10 between two buttons), so the ninth was 32 px off; the line 21 px after the
    last app, 18 on Cinnamon; the trash's icon lit up when pointed at. Cinnamon itself: the trash 26 px after the
    line, 18 before it, and 24 px from the shelf's end, 16 at the start (the theme's 8 px round the trash's applet).
    Now on both: the first icon gap / 2 + 8 px from the shelf's edge, an app every icon + gap, the line gap / 2 + 10 px
    from the last app and from the trash, the trash gap / 2 + 8 px from the end. The CaramOS shelf: 49 px beside 48."""
    for pid in ("mac-light", "mac-dark"):
        p = engine.load_preset(pid)
        for gap in (16, 24, 6):
            sel = engine.resolve(MODS, {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "apps_gap": gap}},
                                 p["variant"])
            cin = engine.compose(MODS, sel, p["variant"], build=False)[0]
            assert ".panel-bottom .applet-box.panel-launchers-cinnamon-org-applet {\n  padding: 0;" in cin
            icon = int(p["modules"]["taskbar"]["apps_icon"])
            spacing = next(q["size"] for q in engine.xfce_layout(MODS, engine.legacy_sel(MODS, sel, p["variant"]))
                           if engine.XFCE_ITEMS["tasks"] in q["plugins"]) // 10
            css = engine.compose_xfce(MODS, sel, p["variant"])
            dock = css[css.index("===== taskbar: dock"):]
            b = box_sides(dock, "#docklike-plugin button")
            d = box_sides(dock, "#docklike-plugin")
            t = box_sides(dock, "#launcher-230 button")
            assert sum(b["margin"]) + sum(b["border"]) + sum(b["padding"]) + icon + spacing == icon + gap, (pid, gap)
            first = d["border"][0] + d["padding"][0] + b["margin"][0] + b["border"][0] + b["padding"][0]
            assert first == gap // 2 + 8, (pid, gap, first)
            # The trash: a square as wide as the panel is high (square), its padding xfce4-panel's own (0), its icon in
            # the middle of its box less its borders. The shelf is the dock plugin's box, to the panel's end.
            square = icon + 18 + int(p["modules"]["taskbar"].get("float", 6))
            last = b["margin"][1] + b["border"][1] + b["padding"][1]  # from the last app's icon to its button's end
            to_square = last + d["padding"][1] + d["border"][1] + d["margin"][1]
            line = to_square + t["margin"][0]  # the line: the left of the trash's box
            assert line == gap // 2 + 10 and d["margin"][1] == -square, (pid, gap, line, d)
            box = square - t["margin"][0] - t["margin"][1]
            trash = line + t["border"][0] + (box - t["border"][0] - t["border"][1] - icon) // 2  # its icon's start
            assert (box - t["border"][0] - t["border"][1] - icon) % 2 == 0, (pid, gap)  # no half pixel
            assert trash - line - 1 == gap // 2 + 10, (pid, gap, trash - line)
            assert box - (trash - line) - icon == gap // 2 + 8, (pid, gap)  # the trash to the shelf's end
            assert "#launcher-230 button:hover image" in dock  # no brighter trash when pointed at
    for pid in ("caramos", "caramos-dark"):
        p = engine.load_preset(pid)
        sel = engine.resolve(MODS, p["modules"], p["variant"])
        css = engine.compose_xfce(MODS, sel, p["variant"])
        b = box_sides(css[css.index("===== taskbar: shelf"):], "#docklike-plugin button")
        assert sum(b["margin"]) + sum(b["border"]) + sum(b["padding"]) + 32 + 56 // 10 == 32 + 16, (pid, b)


def test_an_app_every_icon_and_gap_px_on_every_xfce_bar():
    """"Khoảng cách giữa icon" on Xfce as on Cinnamon (-caramos-gap: a button icon + gap px wide, the buttons touching):
    docklike puts its panel's size / 10 between two buttons, which the bar's CSS takes off each button, whatever the
    panel's size. QA 20/12: the macOS Dock 80 px from one app to the next beside 76, the CaramOS shelf 49 beside 48; the
    Windows bar on top 44 beside 40, with bigger icons 49 beside 48, its blocks apart 46 beside 40."""
    cases = [("win-light", {}), ("win-light", {"position": "top"}), ("win-light", {"apps_icon": 32}),
             ("win-light", {"apps_icon": 32, "position": "top"}), ("win-light", {"float": 6}),
             ("win-light", {"joined": False}), ("caramos", {}), ("caramos", {"position": "top"}),
             ("caramos", {"float": 0}), ("mac-light", {}), ("mac-light", {"position": "top"}),
             ("mac-light", {"apps_icon": 48})]
    for pid, change in cases:
        for gap in (16, 8, 24):
            p = engine.load_preset(pid)
            modules = json.loads(json.dumps(p["modules"]))
            modules["taskbar"].update(change, apps_gap=gap)
            sel = engine.resolve(MODS, modules, p["variant"])
            tasks = next(q for q in engine.xfce_layout(MODS, engine.legacy_sel(MODS, sel, p["variant"]))
                         if engine.XFCE_ITEMS["tasks"] in q["plugins"])
            engine.compose(MODS, sel, p["variant"], build=False)
            b = box_sides(engine.compose_xfce(MODS, sel, p["variant"]), "#docklike-plugin button")
            icon = int(sel["taskbar"]["apps_icon"])
            pitch = sum(b["margin"]) + sum(b["border"]) + sum(b["padding"]) + icon + tasks["size"] // 10
            assert pitch == icon + gap, (pid, change, gap, pitch, b)


def test_a_fitted_dock_keeps_its_shelf(monkeypatch):
    """The dock with no top bar on a screen too narrow for it: xfce.write_panels() makes its icons and its panel
    smaller (xfce.fitted). The CSS takes the trash's square and docklike's room between two apps from the panel as it
    is written: the shelf, drawn on under the trash, ends at the panel's end, not cut off past it."""
    monkeypatch.setattr(xfce, "screen_width", lambda: 1366)
    p = engine.load_preset("mac-light")
    sel = engine.resolve(MODS, {**p["modules"], "topbar": {"use": "none"}}, "light")
    legacy = engine.legacy_sel(MODS, sel, "light")
    middle = next(q for q in engine.xfce_fitted(engine.xfce_layout(MODS, legacy), legacy, None)
                  if engine.XFCE_TRASH in q["plugins"])
    assert middle["size"] < 84
    engine.compose(MODS, sel, "light", build=False)
    css = engine.compose_xfce(MODS, sel, "light")
    assert f"margin-right: -{middle['size']}px;" in css
    assert f"margin-right: -84px;" not in css
    monkeypatch.setattr(xfce, "screen_width", lambda: None)  # no screen known: the panel as the look says
    assert "margin-right: -84px;" in engine.compose_xfce(MODS, sel, "light")


def cinnamon_mark(sel, variant, picture):
    """The mark under a running app in Cinnamon's drawing of an app (taskbar/blocks/<picture>.svg.in): its element,
    the last one (after the tile and the plate)."""
    m = MODS["taskbar"]["blocks"]
    lay = [lay for _s, b, _o, lay in engine.bars(MODS, sel) if b["slot"] == "taskbar"][0]
    palette = MODS["windows"][sel["windows"]["use"]]["palette"][variant]
    vars_ = engine.by_variant(m["vars"], variant)
    env = {**palette, **vars_, "VARIANT": variant, **sel["taskbar"],
           **engine.blocks_env(sel["taskbar"], lay, palette, vars_, variant)}
    return engine.render((m["dir"] / f"{picture}.svg.in").read_text(encoding="utf-8"), env, picture)


def mark_shape(svg):
    """A mark's shape, size and colour, wherever it is drawn: (width, height, corner, radius, colour) of its rect or
    circle, the box of its path."""
    a = dict(re.findall(r'(\w+)="([^"]*)"', re.findall(r"<(?:rect|circle|path)[^>]*>", svg)[-1]))
    if "d" in a:
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", a["d"])]
        return "path", max(nums[0::2]) - min(nums[0::2]), max(nums[1::2]) - min(nums[1::2]), a["fill"]
    return tuple(a.get(k) for k in ("width", "height", "rx", "r", "fill"))


def xfce_marks_of(css):
    """The marks under running apps the Xfce CSS draws: (where, the open app's drawing, the app in use's)."""
    both = css.split("#docklike-plugin button.open_group,\n#docklike-plugin button.active_group {\n")[1].split("}")[0]
    active = css.split('\n#docklike-plugin button.active_group {\n  background-image: url("file://')[-1].split('"')[0]
    where = both.split("background-position: ")[1].split(";")[0]
    return where, pathlib.Path(both.split('url("file://')[1].split('"')[0]).read_text(), pathlib.Path(active).read_text()


def test_the_marks_under_running_apps_are_cinnamon_s():
    """Acceptance B26: the marks under running apps on Xfce are Cinnamon's (taskbar/blocks/h-r.svg, h-f.svg): the same
    shape, size and colour, as far from the screen's bottom. QA 20/12 with two apps open, docklike drawing its own:
    the Windows bar's 8 x 3 px for the app in use as for the others, 4 px lower than Cinnamon's 16 x 3 and 6 x 3; a
    grey and a blue half dot under the Dock's apps beside Cinnamon's black dots; the CaramOS shelf's (the strip's
    own) 14 and 4 px wide, 3 px higher. The places: measured on Cinnamon, from the Xfce panel's top (the button's)."""
    where = {"win-light": "41px", "win-dark": "41px", "caramos": "44px", "caramos-dark": "44px",
             "mac-light": "bottom", "mac-dark": "bottom"}
    for pid, y in where.items():
        p = engine.load_preset(pid)
        for variant in ("light", "dark"):
            sel = engine.resolve(MODS, p["modules"], variant)
            css = engine.compose_xfce(MODS, sel, variant)
            at, opened, active = xfce_marks_of(css)
            assert at == f"center {y}, center", (pid, variant)
            sizes = re.findall(r"background-size: (\d+)px (\d+)px, auto;", css)
            assert sizes == [re.findall(r'<svg [^>]*width="(\d+)" height="(\d+)"', d)[0] for d in (opened, active)]
            assert mark_shape(opened) == mark_shape(cinnamon_mark(sel, variant, "h-r")), (pid, variant)
            assert mark_shape(active) == mark_shape(cinnamon_mark(sel, variant, "h-f")), (pid, variant)
            look = engine.xfce_look(MODS, sel, variant, {}, css)
            assert look["dock"]["indicator"] == look["dock"]["inactive_indicator"] == "none", (pid, variant)
            assert "background-size: 14px 3px;" not in css  # not the strip's own as well (xfce_dock_marks)

    def bar(pid="win-light", **opts):
        p = engine.load_preset(pid)
        sel = engine.resolve(MODS, {**p["modules"], "taskbar": {**p["modules"]["taskbar"], **opts}}, "light")
        return sel, engine.compose_xfce(MODS, sel, "light")

    for mark in ("dot", "arrow"):  # "Dấu ứng dụng đang mở"
        sel, css = bar(apps_indicator=mark)
        at, opened, active = xfce_marks_of(css)
        assert at == ("center 39px, center" if mark == "dot" else "center 40px, center"), mark  # ends where the pill's
        assert mark_shape(opened) == mark_shape(cinnamon_mark(sel, "light", "h-r")), mark
        assert mark_shape(active) == mark_shape(cinnamon_mark(sel, "light", "h-f")), mark
    sel, css = bar(apps_indicator="none")
    assert "button.open_group,\n" not in css and engine.xfce_look(MODS, sel, "light", {}, css)["dock"]["indicator"] == "none"
    sel, css = bar(apps_mark_color="#3fae6a")
    assert 'fill="#3fae6a"' in xfce_marks_of(css)[2] and mark_shape(xfce_marks_of(css)[2]) == mark_shape(
        cinnamon_mark(sel, "light", "h-f"))
    # The CaramOS shelf on the screen's edge: its marks 4 px higher with the 4 px under it gone
    assert xfce_marks_of(bar("caramos", float=0)[1])[0] == "center 40px, center"
    # Floating: Xfce's panel is the bar and float px above and below it, the marks that much further down
    sel, css = bar(float=8, bar_radius=12)
    assert xfce_marks_of(css)[0] == "center 49px, center"
    assert "background-size: 14px 3px;" not in css
    assert engine.xfce_look(MODS, sel, "light", {}, css)["dock"]["indicator"] == "none"


def test_the_clock_comes_to_xfce_with_the_plugin(xf):
    """"Đồng hồ" on Xfce once xfce4-caramos-plugin has clock-1 (docs/xfce-plugin-spec-clock.md): the page shows, the
    look's format goes to the plugin's clock. CaramOS's own clock and the date pill of "Ngày và âm lịch" stay the
    plugin's own; without clock-1 nothing changes."""
    def clock(pid, **changes):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["clock"].update(changes)
        return engine.xfce_clock(engine.resolve(MODS, modules, "light"))
    assert "clock" in engine.xfce_slots_off() and clock("mac-light") is None
    engine.PLUGIN_FEATURES.write_text("status-1\nclock-1\n")
    assert "clock" not in engine.xfce_slots_off() and "today" in engine.xfce_slots_off()
    assert clock("mac-light") == {"clock-format": ("string", "%a %e thg %m  %H:%M"), "clock-seconds": ("bool", False),
                                  "clock-lunar": ("string", "none")}
    assert clock("win-light", hours="12", seconds=True)["clock-format"] == ("string", "%-I:%M:%S %p")
    assert clock("win-light", seconds=True)["clock-seconds"] == ("bool", True)
    assert clock("win-light", format="custom", custom="%A %H:%M")["clock-format"] == ("string", "%A %H:%M")
    assert clock("caramos") is None and clock("caramos-classic") is None
    # The dock with no top bar: the corners take less room with the short clock.
    sel = engine.resolve(MODS, {**engine.load_preset("mac-light")["modules"], "topbar": {"use": "none"}}, "light")
    assert [p.get("fit") for p in engine.xfce_layout(MODS, sel)][1] == engine.XFCE_DOCK_SIDE_SHORT
    at = "/plugins/plugin-5"
    xfce.write_clock(clock("mac-light"))
    assert xf.own[("xfce4-panel", f"{at}/clock-format")] == "%a %e thg %m  %H:%M"
    assert xf.own[("xfce4-panel", f"{at}/clock-seconds")] == "false"
    xfce.write_clock(None)
    assert not [k for k in xf.own if k[1].startswith(f"{at}/clock-")]
    sel = engine.resolve(MODS, {**engine.load_preset("win-light")["modules"], "clock": {"use": "clock", "seconds": True}},
                         "light")
    engine.compose(MODS, sel, "light", build=False)
    assert 'font-feature-settings: "tnum";' in engine.compose_xfce(MODS, sel, "light")


def test_the_app_name_comes_to_xfce_with_the_plugin(xf):
    """"Tên ứng dụng đang dùng" and "Tên ứng dụng chữ đậm" of the top bar on Xfce once xfce4-caramos-plugin has
    appname-1: its caramos-appname (engine.XFCE_APPNAME) after the Start button, "bold" from the option, the colour
    the bar's. Without appname-1 neither option shows and the bar is as before."""
    menubar = MODS["topbar"]["menubar"]
    shown = lambda: [o["key"] for o in menubar["options"] if not engine.xfce_off(o)]
    def top(**changes):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"].update(changes)
        sel = engine.resolve(MODS, modules, "light")
        return sel, next(p for p in engine.xfce_layout(MODS, sel) if p["slot"] == "topbar")
    sel, panel = top()
    assert "appname" not in shown() and "bold" not in shown() and engine.XFCE_APPNAME not in panel["plugins"]
    assert "#caramos-appname" not in engine.compose_xfce(MODS, sel, "light")
    engine.PLUGIN_FEATURES.write_text("clock-1\nappname-1\n")
    assert "appname" in shown() and "bold" in shown()
    sel, panel = top(bold=False)
    start = panel["plugins"].index(engine.XFCE_ITEMS["start"])
    assert panel["plugins"][start + 1] == engine.XFCE_APPNAME
    assert [engine.XFCE_APPNAME, "caramos-appname", {"bold": ["bool", False]}] in panel["own"]
    assert "#caramos-appname label {\n  margin: 0;\n  color: #1d1d1f;\n  font-weight: normal;" \
        in engine.compose_xfce(MODS, sel, "light")
    sel, panel = top(appname=False)
    assert engine.XFCE_APPNAME not in panel["plugins"] and "#caramos-appname" not in engine.compose_xfce(MODS, sel, "light")


def test_the_launcher_options_come_to_xfce_with_the_plugin(xf):
    """The launcher's options (Menu Start of the CaramOS look) on Xfce once xfce4-caramos-plugin has launcher-1
    (docs/xfce-plugin-spec-launcher.md): the page shows them, and they go on the Start plugin while it is
    caramos-launcher, those at their default unset. Whisker, or a plugin without launcher-1, gets none."""
    menu = MODS["start-menu"]["launcher"]
    shown = lambda: [o["key"] for o in menu["options"] if not engine.xfce_off(o)]
    assert shown() == []
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\n")
    # "Mục đang chọn", "Viền bảng", "Phông chữ" wait for launcher-2 (CSS cannot reach the plugin's launcher.css).
    assert shown() == [o["key"] for o in menu["options"] if o["key"] not in ("select", "border", "font", "frame", "pinned")]
    p = engine.load_preset("caramos-dark")
    modules = before_glass("caramos-dark", p["modules"])
    modules["start-menu"].update(columns=4, place="center", transparency=10, recent=False)
    sel = engine.resolve(MODS, modules, "dark")
    look = engine.xfce_look(MODS, sel, "dark", {}, "")
    assert look["launcher-options"] == {"columns": 4, "place": "center", "opacity": 90, "show-recent": False}
    assert "launcher-options" not in look_for("caramos-dark")[0]
    w = "/plugins/plugin-1"
    xfce.write_launcher(look["launcher-options"], xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/columns")] == "4" and xf.own[("xfce4-panel", f"{w}/opacity")] == "90"
    assert xf.own[("xfce4-panel", f"{w}/place")] == "center" and xf.own[("xfce4-panel", f"{w}/show-recent")] == "false"
    assert ("xfce4-panel", f"{w}/view") not in xf.own
    xfce.write_launcher({"columns": 6}, xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/columns")] == "6"
    assert not [k for k in xf.own if k[1] in (f"{w}/place", f"{w}/opacity", f"{w}/show-recent")]
    xfce.write_launcher({"columns": 6}, "whiskermenu")
    assert not [k for k in xf.own if k[1].startswith(f"{w}/") and k[1][len(w) + 1:] in xfce.LAUNCHER_PROPS]
    engine.PLUGIN_FEATURES.write_text("clock-1\n")
    xfce.write_launcher({"columns": 6}, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{w}/columns") not in xf.own


def test_launchpad_comes_to_xfce_with_launchpad_1(xf, monkeypatch, tmp_path):
    """Launchpad on Xfce once xfce4-caramos-plugin has launchpad-1 (2.15.0): the Start button is caramos-launcher with
    layout=launchpad, "Số cột" and "Số hàng" as pad-columns and pad-rows (only when not 7 x 5, inside the plugin's 5-9
    and 3-6), "Bỏ nhóm" groups=flat, and pad-background the wallpaper blurred and dimmed (wallimg.launchpad). Older
    plugins: Whisker's grid, as before, and its words say so."""
    pytest.importorskip("PIL")
    from PIL import Image
    monkeypatch.setattr(engine, "BUILD", tmp_path / "build")
    lp = MODS["start-menu"]["launchpad"]

    def look(**changes):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["start-menu"] = {"use": "launchpad", **changes}
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert look()["launcher"] is False and "launcher-options" not in look()
    assert engine.xfce_description(lp)["vi"].startswith("Menu Whisker")
    assert all(engine.xfce_off(o) for o in lp["options"])
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\n")
    assert engine.xfce_description(lp) is None and not any(engine.xfce_off(o) for o in lp["options"])
    assert look()["launcher"] is True and look()["launcher-options"] == {"layout": "launchpad"}
    assert look(columns=8, rows=4, flat=True)["launcher-options"] == {"layout": "launchpad", "pad-columns": 8,
                                                                      "pad-rows": 4, "groups": "flat"}
    assert look(columns=10, rows=7)["launcher-options"] == {"layout": "launchpad", "pad-columns": 9, "pad-rows": 6}
    pic = tmp_path / "sáng.jpg"
    Image.new("RGB", (320, 180), (240, 240, 235)).save(pic)
    sel = engine.resolve(MODS, {"start-menu": {"use": "launchpad"}}, "light")
    bg = pathlib.Path(engine.launchpad_xfce(sel, pic)["pad-background"])
    assert bg.parent == tmp_path / "build" / "wall" and bg.name.startswith("pad-")
    with Image.open(bg) as im:
        assert im.height == 720 * 180 // 320 or im.height <= 720
        r, g, b = im.getpixel((5, 5))
        assert 240 * 0.40 < r < 240 * 0.50  # a light picture: 55 % darker, as launchpad.js
    assert engine.launchpad_xfce(sel, None) == {"layout": "launchpad"}  # CaramOS's own: the plugin finds its copy
    w = "/plugins/plugin-1"
    xfce.write_launcher({"layout": "launchpad", "pad-rows": 4, "groups": "flat", "pad-background": str(bg)},
                        xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/layout")] == "launchpad" and xf.own[("xfce4-panel", f"{w}/pad-rows")] == "4"
    assert xf.own[("xfce4-panel", f"{w}/groups")] == "flat"
    assert xf.own[("xfce4-panel", f"{w}/pad-background")] == str(bg)
    xfce.write_launcher({}, xfce.LAUNCHER)  # the CaramOS launcher again: the panel layout
    assert not [k for k in xf.own if k[1].startswith(f"{w}/") and k[1][len(w) + 1:] in xfce.LAUNCHPAD_PROPS]
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\n")
    xfce.write_launcher({"layout": "launchpad"}, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{w}/layout") not in xf.own


def test_the_launcher_s_select_border_and_font_come_with_launcher_2(xf):
    """"Mục đang chọn", "Viền bảng", "Phông chữ" of the launcher on Xfce once the plugin has launcher-2 (2.12.0): on
    the Start plugin's select, border, select-color (CaramOS green for a green outline or border) and font, only
    those not at the plugin's defaults; without launcher-2 none of them, even with launcher-1."""
    menu = MODS["start-menu"]["launcher"]
    shown = lambda: [o["key"] for o in menu["options"] if not engine.xfce_off(o)]
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\nlauncher-2\n")
    assert shown() == [o["key"] for o in menu["options"] if o["key"] not in ("frame", "pinned")]  # launcher-4, launcher-6

    def look(variant="dark", **changes):
        modules = before_glass("caramos-dark", engine.load_preset("caramos-dark")["modules"])
        modules["start-menu"].update(changes)
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, variant), variant, {}, "")
    assert "launcher-options" not in look() and "launcher-options" not in look(select="fill", border="hairline")
    mark = MODS["start-menu"]["launcher"]["vars"]
    assert look(select="outline")["launcher-options"] == {"select": "outline", "select-color": mark["dark"]["LNMARK"]}
    assert look("light", border="accent", font="Noto Sans")["launcher-options"] == \
        {"border": "accent", "select-color": mark["light"]["LNMARK"], "font": "Noto Sans"}
    assert look(border="none")["launcher-options"] == {"border": "none"}
    w = "/plugins/plugin-1"
    xfce.write_launcher({"select": "outline", "select-color": "#4f9a6c", "columns": 4}, xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/select")] == "outline"
    assert xf.own[("xfce4-panel", f"{w}/select-color")] == "#4f9a6c"
    xfce.write_launcher({"columns": 4}, xfce.LAUNCHER)
    assert not [k for k in xf.own if k[1] in (f"{w}/select", f"{w}/select-color")]
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\n")
    assert "launcher-options" not in look(select="outline")
    xfce.write_launcher({"select": "outline", "columns": 4}, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{w}/select") not in xf.own and xf.own[("xfce4-panel", f"{w}/columns")] == "4"


def test_the_hyprland_menu_is_square_on_xfce_with_launcher_4(xf):
    """Owner 20/12: the Hyprland look's Start menu on Xfce as on Cinnamon ("Khung bảng: Vuông, viền tím"): with the
    plugin's launcher-4, caramos-launcher gets frame = square and frame-colors (ground, line, search line, words,
    faint words, search icon, pointed tile: the look's HY* colours of the variant). Without launcher-4 the option stays
    Cinnamon's only and nothing is written."""
    menu = MODS["start-menu"]["launcher"]
    frame = next(o for o in menu["options"] if o["key"] == "frame")
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\nlauncher-2\nlauncher-3\n")
    assert engine.xfce_off(frame)
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\nlauncher-2\nlauncher-3\nlauncher-4\n")
    assert not engine.xfce_off(frame)

    def opts(name, variant):
        modules = engine.load_preset(name)["modules"]
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, variant), variant, {}, "").get(
            "launcher-options", {})
    hy = menu["vars"]
    for name, variant in (("hypr-light", "light"), ("hypr-dark", "dark")):
        o = opts(name, variant)
        v = hy[variant]
        assert o["frame"] == "square"
        assert o["frame-colors"] == ",".join(v[k] for k in ("HYBG", "HYLINE", "HYSEARCH", "HYTEXT", "HYSUB", "HYICON",
                                                              "HYHOVER"))
    assert "frame" not in opts("win-light", "light") and "frame-colors" not in opts("win-light", "light")
    w = "/plugins/plugin-1"
    xfce.write_launcher({"frame": "square", "frame-colors": "#eff1f5,#7287fd,#8c7ae6,#4c4f69,#6c6f85,#d20f39,#e6e9ef"},
                        xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/frame")] == "square"
    xfce.write_launcher({}, xfce.LAUNCHER)
    assert not [k for k in xf.own if k[1] in (f"{w}/frame", f"{w}/frame-colors")]
    engine.PLUGIN_FEATURES.write_text("clock-1\nlauncher-1\nlauncher-2\nlauncher-3\n")
    assert "frame" not in opts("hypr-light", "light")
    xfce.write_launcher({"frame": "square"}, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{w}/frame") not in xf.own


def test_the_today_options_come_to_xfce_with_the_plugin(xf):
    """"Hôm nay" on Xfce once xfce4-caramos-plugin has today-1 (2.11.0): the page shows, and caramos-today (its id
    engine.XFCE_TODAY) gets "lunar" and "weekday" only when they differ from its defaults; back to them, another look
    or a plugin without today-1: unset (the plugin's own). Its two lines take the look's text colours."""
    assert "today" in engine.xfce_slots_off()
    engine.PLUGIN_FEATURES.write_text("clock-1\ntoday-1\n")
    assert "today" not in engine.xfce_slots_off()

    def look(**changes):
        modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
        modules["today"].update(changes)
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "today-options" not in look() and "today-options" not in look(use="none", weekday="short")
    assert look(weekday="short", lunar=False)["today-options"] == {"weekday": "short", "lunar": False}
    at = lambda k: ("xfce4-panel", f"/plugins/plugin-{engine.XFCE_TODAY}/{k}")
    xfce.write_today({"weekday": "short", "lunar": False})
    assert xf.own[at("weekday")] == "short" and xf.own[at("lunar")] == "false"
    xfce.write_today({"weekday": "short"})
    assert xf.own[at("weekday")] == "short" and at("lunar") not in xf.own
    xfce.write_today({"moon": False})  # "Hình trăng" needs today-2 (2.13.0)
    assert at("moon") not in xf.own
    engine.PLUGIN_FEATURES.write_text("clock-1\ntoday-1\ntoday-2\n")
    assert look(moon=False)["today-options"] == {"moon": False} and "today-options" not in look(moon=True)
    xfce.write_today({"moon": False})
    assert xf.own[at("moon")] == "false"
    xfce.write_today({})
    assert at("moon") not in xf.own
    engine.PLUGIN_FEATURES.write_text("clock-1\n")
    xfce.write_today({"weekday": "short", "moon": False})
    assert at("weekday") not in xf.own and at("moon") not in xf.own
    css = engine.compose_xfce(MODS, engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light"),
                              "light")
    assert "#caramos-today-day {" in css and "#caramos-today-lunar {" in css


def test_the_control_center_page_on_xfce_names_its_tiles(monkeypatch):
    """The Control Center's line in the sidebar on Xfce: as everywhere (owner 17/12, one rule for the sidebar), the
    style's name, " (đã chỉnh)" after it from _part_line when the tiles are not the look's."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    me = type("W", (), {"mods": MODS})()
    tiles = next(o for o in MODS["control-center"]["quick"]["options"] if o["key"] == "tiles")["default"]
    summary = lambda chosen: customize.Window._summary(me, "control-center", chosen)
    monkeypatch.setattr(customize, "XFCE", True)
    name = customize.pick(MODS["control-center"]["quick"]["name"])
    assert summary({"use": "quick", "tiles": tiles}) == name
    assert summary({"use": "quick", "tiles": ["wifi", "dnd"]}) == name
    monkeypatch.setattr(customize, "XFCE", False)
    assert summary({"use": "quick", "tiles": ["wifi"]}) == customize.pick(MODS["control-center"]["quick"]["name"])


def test_the_sidebar_names_each_part_by_what_is_picked(monkeypatch):
    """Round 3 of the checks (gap doc 15.1): the top bar by its style (not where its clock sits); on Xfce Launchpad and
    Windows 11 Start say they are Whisker's grid there. Owner (17/12), one rule for the sidebar: a part by its module's
    name, Hôm nay and Khay và trạng thái too, " (đã chỉnh)" after it from _part_line when it is not the look's."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("no GTK 4 or libadwaita")
    me = type("W", (), {"mods": MODS})()
    summary = lambda slot, chosen: customize.Window._summary(me, slot, chosen)
    for variant in ("light", "dark"):
        for preset in ("mac-light", "unity-light"):
            sel = engine.resolve(MODS, engine.load_preset(preset)["modules"], variant)
            style = next(o for o in MODS["topbar"]["menubar"]["options"] if o["key"] == "style")
            want = next(c for c in style["choices"] if c["value"] == sel["topbar"].get("style", style["default"]))
            assert summary("topbar", sel["topbar"]) == customize.pick(want["label"])
    assert summary("topbar", {"use": "menubar", "style": "islands", "clock_place": "center"}) == \
        customize.pick(next(c for c in style["choices"] if c["value"] == "islands")["label"])
    assert summary("today", {"use": "today", "lunar": False}) == customize.pick(MODS["today"]["today"]["name"])
    assert summary("today", {"use": "none"}) == customize.pick(MODS["today"]["none"]["name"])
    status = {o["key"]: o["default"] for o in MODS["status"]["caramos"]["options"]}
    assert summary("status", {"use": "caramos", **status}) == customize.pick(MODS["status"]["caramos"]["name"])
    assert summary("status", {"use": "caramos"}) == customize.pick(MODS["status"]["caramos"]["name"])
    assert summary("status", {"use": "caramos", **status, "battery_charging": "bolt"}) == \
        customize.pick(MODS["status"]["caramos"]["name"])
    for mid in ("launchpad", "win11"):
        assert MODS["start-menu"][mid]["description_xfce"]["vi"].startswith("Menu Whisker xếp lưới")


def test_the_control_center_tiles_come_to_xfce_with_the_plugin(xf, monkeypatch):
    """"Ô trong bảng" on Xfce once xfce4-caramos-plugin has cc-tiles: the page shows it, and the Control Center gets
    the tiles shown as its "tiles" (in the plugin's order; [] for none, the sliders stay). Every tile on, another look
    or a plugin without cc-tiles: the property goes (the plugin's own: all)."""
    opt = next(o for o in MODS["control-center"]["caramos"]["options"] if o["key"] == "tiles")
    assert engine.xfce_off(opt) and "control-center" in engine.xfce_slots_off()
    engine.PLUGIN_FEATURES.write_text("clock-1\ncc-tiles\n")
    assert not engine.xfce_off(opt) and "control-center" not in engine.xfce_slots_off()
    # Owner 20/12 ("xfce PHẢI GIỐNG CINNAMON"): the page has the styles as on Cinnamon. The plugin follows the style in
    # use (active.json, cc-look.c: the quick layout), each style's gtk.css draws it (tahoe's glass: G2, X15).
    assert "control-center" not in engine.XFCE_NO_STYLES
    assert all(m.get("gtk") for m in MODS["control-center"].values())
    assert all([o["key"] for o in m["options"] if not engine.xfce_off(o)] == ["tiles"]
               for m in MODS["control-center"].values())

    def look(tiles):
        modules = json.loads(json.dumps(engine.load_preset("caramos-dark")["modules"]))
        modules["control-center"]["tiles"] = tiles
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "dark"), "dark", {}, "")
    assert "cc-tiles" not in look(opt["default"]) and "cc-tiles" not in look_for("caramos-dark")[0]
    assert look(["vpn", "wifi", "dnd"])["cc-tiles"] == ["wifi", "vpn", "dnd"]
    assert look([])["cc-tiles"] == []
    at = ("xfce4-panel", "/plugins/plugin-5/tiles")
    xfce.write_cc_tiles(["wifi", "vpn", "dnd"])
    assert xf.own[at] == ["wifi", "vpn", "dnd"]
    empty = []
    monkeypatch.setattr(xfce, "put_empty", lambda channel, prop: empty.append((channel, prop)))
    xfce.write_cc_tiles([])
    assert empty == [at]
    xfce.write_cc_tiles(None)
    assert at not in xf.own
    xf.own[at] = ["wifi"]
    engine.PLUGIN_FEATURES.write_text("clock-1\n")
    xfce.write_cc_tiles(["wifi"])
    assert at not in xf.own


def test_files_view_options_on_xfce(xf, tmp_path, monkeypatch):
    """Tệp on Xfce: Nemo opens folders (apply.set_files) and Thunar is the panel's file manager, so a pick goes to
    Thunar's last-* settings too, only while picked; the account's own after, unless changed by hand meanwhile."""
    nemo = []
    monkeypatch.setattr(apply, "set_files", lambda files: nemo.append(files))
    xfce.set_files({"view": "compact", "icon_size": "small", "sidebar": "hide", "path": "entry"})
    th = lambda p: xf.own.get(("thunar", p))
    assert [th(p) for p in ("/last-view", "/last-icon-view-zoom-level", "/last-details-view-zoom-level",
                            "/last-compact-view-zoom-level", "/last-side-pane", "/last-location-bar")] == [
        "ThunarCompactView", "THUNAR_ZOOM_LEVEL_75_PERCENT", "THUNAR_ZOOM_LEVEL_25_PERCENT",
        "THUNAR_ZOOM_LEVEL_25_PERCENT", "void", "ThunarLocationEntry"]
    assert nemo == [{"view": "compact", "icon_size": "small", "sidebar": "hide", "path": "entry"}]
    xf.own[("thunar", "/last-view")] = "ThunarDetailsView"  # Thunar's View menu since: stays so
    xfce.set_files({"sidebar": "hide"})
    assert th("/last-side-pane") == "void" and th("/last-view") == "ThunarDetailsView"
    assert th("/last-location-bar") is None and th("/last-icon-view-zoom-level") is None
    xfce.set_files(None)
    assert th("/last-side-pane") is None and th("/last-view") == "ThunarDetailsView" and nemo[-1] is None


def test_menu_caramos_options_on_xfce(xf):
    """Menu CaramOS on Xfce is Whisker: "Cỡ biểu tượng" and "Cỡ menu" are its own settings, only while picked; the
    account's own after, unless changed in Whisker's settings meanwhile ("Kiểu menu" is the look's view)."""
    wk = lambda k: xf.own.get(("xfce4-panel", f"/plugins/plugin-1/{k}"))
    xf.own[("xfce4-panel", "/plugins/plugin-1/menu-width")] = "500"
    xfce.set_menu_options({"icon_size": "large", "size": "large"})
    assert [wk(k) for k in ("launcher-icon-size", "menu-width", "menu-height")] == ["3", "560", "620"]
    xf.own[("xfce4-panel", "/plugins/plugin-1/menu-height")] = "600"  # Whisker's settings since: stays so
    xfce.set_menu_options({"icon_size": "small"})
    assert [wk(k) for k in ("launcher-icon-size", "menu-width", "menu-height")] == ["1", "500", "600"]
    xfce.set_menu_options(None)
    assert [wk(k) for k in ("launcher-icon-size", "menu-width", "menu-height")] == [None, "500", "600"]
    assert not apply.LOOK_SET.exists()


def test_menu_caramos_is_the_caramos_launcher_with_launcher_3(xf):
    """"Menu CaramOS" on Xfce once xfce4-caramos-plugin has launcher-3 (2.16.0): caramos-launcher set out like Cinnamenu
    (groups in a column with their icons, "Tất cả ứng dụng" first, 4 columns, power buttons), its options as the
    launcher's, "Gần đây" and "Bỏ nhóm" shown. CaramOS cổ điển keeps Whisker (its hidden xfce_menu): its look is the
    same with launcher-3 as without, what Xfce has today. Older plugins: Whisker for every look."""
    cm = {o["key"]: o for o in MODS["start-menu"]["cinnamenu"]["options"]}

    def look(preset="win-light", **changes):
        modules = json.loads(json.dumps(engine.load_preset(preset)["modules"]))
        if preset != "caramos-classic":
            modules["start-menu"] = {"use": "cinnamenu"}
        modules["start-menu"].update(changes)
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\n")
    classic_before = look("caramos-classic")
    assert look()["launcher"] is False and look(size="large")["menu-options"] == {"size": "large"}
    assert engine.xfce_off(cm["recent"]) and engine.xfce_off(cm["flat"]) and cm["xfce_menu"]["hidden"]
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\nlauncher-3\n")
    assert not engine.xfce_off(cm["recent"]) and not engine.xfce_off(cm["flat"])
    made = look()
    assert made["launcher"] is True and made["launcher-options"] == engine.XFCE_CM_LAUNCHER == {
        "groups": "sidebar", "columns": 4, "group-icons": True, "start-group": "all", "power-buttons": True}
    assert look(view="list", icon_size="small", size="large", recent="hide", flat=True)["launcher-options"] == {
        "groups": "flat", "view": "list", "group-icons": True, "start-group": "all", "power-buttons": True,
        "icon-size": 16, "size": "large", "show-recent": False}
    assert look(icon_size="large")["launcher-options"]["icon-size"] == 64
    assert "menu-options" not in look(size="large")  # Whisker's sizes: not under the launcher
    # CaramOS cổ điển: Whisker, byte for byte what it was without launcher-3.
    assert engine.load_preset("caramos-classic")["modules"]["start-menu"]["xfce_menu"] == "whisker"
    classic = look("caramos-classic")
    assert classic["launcher"] is False and "launcher-options" not in classic
    assert json.dumps(classic, sort_keys=True, default=str) == json.dumps(classic_before, sort_keys=True, default=str)
    w = "/plugins/plugin-1"
    xfce.write_launcher(made["launcher-options"], xfce.LAUNCHER)
    assert [xf.own.get(("xfce4-panel", f"{w}/{k}")) for k in ("groups", "columns", "group-icons", "start-group",
                                                              "power-buttons")] == ["sidebar", "4", "true", "all", "true"]
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\n")
    xfce.write_launcher(made["launcher-options"], xfce.LAUNCHER)
    assert not [k for k in xf.own if k[1][len(w) + 1:] in xfce.LAUNCHER3_PROPS]


def test_the_workspaces_have_numbers_on_xfce(xf):
    """"Không gian làm việc: Số" on Xfce: the pager shows the workspaces' names, so the look names them "1", "2"...
    (as many as there are) and gives the account's own names back with "Chấm", another look or CaramOS's own."""
    def look(kind, place="left"):
        modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
        # the taskbar in blocks: the switcher's place and its style
        modules["taskbar"].update(workspaces=engine.WORKSPACES_PLACE[place], workspaces_style=kind)
        return engine.resolve(MODS, modules, "light")
    numbers = lambda sel: engine.xfce_look(MODS, sel, "light", {}, "")["workspace-numbers"]
    assert numbers(look("numbers")) and not numbers(look("dots")) and not numbers(look("numbers", "none"))
    names = ("xfwm4", "/general/workspace_names")
    xf.own[("xfwm4", "/general/workspace_count")] = "3"
    xf.own[names] = ["Làm việc", "Học", "Chơi"]
    xfce.write_workspace_names(True)
    assert xf.own[names] == ["1", "2", "3"]
    xfce.write_workspace_names(True)  # again: the account's names stay those kept the first time
    xfce.write_workspace_names(False)
    assert xf.own[names] == ["Làm việc", "Học", "Chơi"] and not xfce.WS_NAMES.exists()
    del xf.own[names]
    xfce.write_workspace_names(True)
    xfce.write_workspace_names(False)
    assert names not in xf.own
    css = engine.compose_xfce(MODS, look("numbers"), "light")
    assert "#pager-250 button:checked label" in css and "font-size: 1px;" not in css


def test_the_workspaces_are_caramos_workspaces_with_the_plugin(xf):
    """"Không gian làm việc" on Xfce once xfce4-caramos-plugin has workspaces-1: caramos-workspaces in the pager's place
    (engine.XFCE_PAGER) with its style, drawn as Cinnamon's switcher: the dot in use longer, empty workspaces as dark
    as the others (Cinnamon's cannot tell them, QA 20/12); "Số" names no workspace (it draws its numbers). The pager,
    with its CSS and names, with an older plugin."""
    def look(kind, place="left", pid="win-light", slot="taskbar"):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        if slot == "taskbar":  # the taskbar in blocks: the switcher's place and its style
            modules[slot].update(workspaces=engine.WORKSPACES_PLACE[place], workspaces_style=kind)
        else:
            modules[slot].update(workspaces_place=place, workspaces=kind)
        return engine.resolve(MODS, modules, "light")
    own = lambda sel: [o for p in engine.xfce_look(MODS, sel, "light", {}, "")["panels"] for o in p.get("own", [])
                       if o[0] == engine.XFCE_PAGER]
    assert own(look("dots"))[0][1] == "pager"
    engine.PLUGIN_FEATURES.write_text("workspaces-1\n")
    for kind in ("dots", "numbers"):
        sel = look(kind)
        assert own(sel) == [[engine.XFCE_PAGER, "caramos-workspaces", {"style": ["string", kind]}]]
        assert engine.xfce_look(MODS, sel, "light", {}, "")["workspace-numbers"] is False
        css = engine.compose_xfce(MODS, sel, "light")
        # The class on the button whatever its node: button before the plugin 2.17.0, caramos-ws-button since.
        assert "#pager-250" not in css and "#caramos-workspaces .caramos-ws-mark {" in css
        assert ".caramos-ws-empty:not(:checked)" not in css and ".caramos-ws-empty .caramos-ws-mark" not in css
        # The plugin draws the marks from their colour: the look gives the bar's text colour, never a see-through
        # one (the dots would be gone).
        assert "color: transparent" not in css.split("#caramos-workspaces .caramos-ws-mark {")[1].split("}")[0]
        assert ".caramos-ws:checked" not in css  # the plugin's application-priority look: the look can't fill it
    # Below the theme (css-fallback), the number in use is filled with the bar's text colour as on Cinnamon; the dot in
    # use is already (currentColor).
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\n")
    css = engine.compose_xfce(MODS, look("numbers"), "light")
    pill = css.split("#caramos-workspaces .caramos-ws:checked .caramos-ws-mark {")[1].split("}")[0]
    fg = css.split("#caramos-workspaces .caramos-ws-mark {")[1].split("}")[0].split("color: ")[1].split(";")[0]
    assert f"background-color: {fg};" in pill and "color: #" in pill
    assert ".caramos-ws:checked" not in engine.compose_xfce(MODS, look("dots"), "light")
    # caramos-clock's time as heavy as Cinnamon's clock, whatever the theme (its font is below the theme now): the date
    # of "Ngày và âm lịch" bold, the time alone as the bar's labels; the lunar date after it stays normal (the later
    # rule, as specific).
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\nclock-2\n")
    modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
    modules["taskbar"]["tray_clock"] = "center"
    css = engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light")
    assert css.index("#caramos-clock-240 .caramos-cc-clock-label {") < css.index(
        "#caramos-clock-240 .caramos-cc-clock-lunar {")
    # owner 19/12: every look's tray words regular, the lunar date lighter only
    assert "#caramos-clock-240 .caramos-cc-clock-label {\n  font-weight: normal;" in css
    modules["clock"]["format"] = "%H:%M"
    css = engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light")
    assert "#caramos-clock-240 .caramos-cc-clock-label {\n  font-weight: normal;" in css  # owner 19/12: regular
    engine.PLUGIN_FEATURES.write_text("workspaces-1\n")
    for pid, slot in (("caramos", "taskbar"), ("caramos-classic", "taskbar"), ("mac-light", "topbar")):
        css = engine.compose_xfce(MODS, look("dots", pid=pid, slot=slot), "light")
        assert "#caramos-workspaces .caramos-ws-mark {" in css and "#pager-250" not in css, pid
    assert not own(look("dots", "none"))


def test_a_plugin_of_the_look_that_changes_kind_restarts_the_panel(xf, monkeypatch):
    """The pager and caramos-workspaces share their id: xfce4-panel makes its plugins only when it starts, so a new
    kind under an id restarts it; the same kind does not."""
    stops = []
    monkeypatch.setattr(xfce, "live", lambda: True)
    monkeypatch.setattr(xfce, "stop_panel", lambda: stops.append("stop"))
    monkeypatch.setattr(xfce, "start_panel", lambda: stops.append("start"))
    monkeypatch.setattr(xfce, "clear_of_bars", lambda edges: None)
    modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
    modules["taskbar"].update(workspaces="after-start")
    look = engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    xfce.write_panels(look["panels"], look["dock"])
    stops.clear()
    xfce.write_panels(look["panels"], look["dock"])
    assert stops == []
    engine.PLUGIN_FEATURES.write_text("workspaces-1\n")
    look = engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    xfce.write_panels(look["panels"], look["dock"])
    assert stops == ["stop", "start"] and xf.own[("xfce4-panel", "/plugins/plugin-250")] == "caramos-workspaces"


def test_the_middle_clock_is_caramos_clock_with_the_plugin(xf):
    """"Đồng hồ ở giữa thanh" on Xfce: caramos-clock once xfce4-caramos-plugin has clock-2 (the Control Center's clock
    with its lunar date and calendar), as Cinnamon has it; Xfce's clock with an older plugin."""
    def middle(pid, **clock):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["taskbar"]["tray_clock"] = "center"
        modules["clock"].update(clock)
        sel = engine.resolve(MODS, modules, "light")
        engine.compose(MODS, sel, "light", build=False)
        own = [x for p in engine.xfce_layout(MODS, sel) for x in p.get("own", []) if x[0] == engine.XFCE_CLOCK]
        return own[0][1:], engine.compose_xfce(MODS, sel, "light")
    (kind, _), css = middle("win-light")
    assert kind == "clock" and "#clock-240 button" in css and "caramos-clock" not in css
    engine.PLUGIN_FEATURES.write_text("clock-1\nclock-2\n")
    (kind, props), css = middle("caramos")
    assert kind == "caramos-clock" and props == {"clock-format": ["string", "%H:%M  %-d/%-m"], "clock-seconds": ["bool", False],
                                                 "clock-lunar": ["string", "short"]}
    assert "#caramos-clock-240 #clock-button" in css and "#clock-240 button" not in css
    (kind, props), _ = middle("caramos-classic")
    assert props["clock-format"] == ["string", "%A %H:%M, %-d tháng %-m"] and props["clock-lunar"] == ["string", "none"]
    (kind, props), _ = middle("win-light", seconds=True)
    assert props["clock-seconds"] == ["bool", True] and props["clock-format"][1].endswith(":%S")
    # status-2: the time stays in the status pill ("status-time" keep), the middle has the date and the lunar one.
    def status_time(pid, place="center"):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["taskbar"]["tray_clock"] = "center" if place == "center" else "here"
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")["status-time"]
    assert status_time("caramos") is None
    engine.PLUGIN_FEATURES.write_text("clock-1\nclock-2\nstatus-1\nstatus-2\n")
    (kind, props), _ = middle("caramos")
    assert props["clock-format"] == ["string", "%-d/%-m"] and props["clock-lunar"] == ["string", "short"]
    assert status_time("caramos") == "keep"
    assert status_time("caramos", "right") is None and status_time("caramos-classic") is None
    assert status_time("win-light") is None  # its own format: the plugin takes the time out of the pill
    at = ("xfce4-panel", "/plugins/plugin-5/status-time")
    xfce.write_status_time("keep")
    assert xf.own[at] == "keep"
    xfce.write_status_time(None)
    assert at not in xf.own


def test_the_control_centers_time_is_bold_as_on_cinnamon(xf):
    """cc-clock-bold: the plugin's time is bold above the theme; "clock-bold" false where Cinnamon's is not (the bar,
    the shelf, the top bar: their xfce.css gives the weight). CaramOS cổ điển keeps the bold. Nothing without the
    feature."""
    def bold(pid):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        return engine.xfce_look(MODS, sel, "light", {}, "")["clock-bold"]
    assert all(bold(p) is None for p in ("win-light", "caramos", "mac-light", "caramos-classic"))
    engine.PLUGIN_FEATURES.write_text("cc-clock-bold\n")
    assert bold("win-light") is bold("caramos") is bold("mac-light") is False and bold("caramos-classic") is None
    css = engine.compose_xfce(MODS, engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light"), "light")
    assert any("font-weight: normal;" in rule.split("}")[0] for rule in css.split("#clock-button label {")[1:])
    at = ("xfce4-panel", "/plugins/plugin-5/clock-bold")
    xfce.write_clock_bold(False)
    assert xf.own[at] in (False, "false")
    xfce.write_clock_bold(None)
    assert at not in xf.own


def test_the_date_without_the_lunar_one_keeps_the_time_on_xfce(xf):
    """Owner's check (18/12): "Ngày" with "Ngày âm lịch" off on CaramOS's look. Cinnamon: the date pill "18/12" and the
    time "00:42" in the status pill; Xfce had "18/12" and no time (only the date pill of "Ngày và âm lịch" brings the
    time to the status pill by itself). The Control Center keeps the time there ("status-time" keep), with the date
    in its clock; "Ngày và âm lịch" stays the plugin's own date pill."""
    def look(**clock):
        modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
        modules["clock"] = {"use": "clock", **clock}
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert look(format="date", lunar=False)["status-time"] is None  # an older plugin: as before
    engine.PLUGIN_FEATURES.write_text("clock-1\nstatus-1\nstatus-2\n")
    plain = look(format="date", lunar=False)
    assert plain["status-time"] == "keep" and plain["clock"]["clock-format"] == ("string", "%-d/%-m")
    pill = look(format="date", lunar=True)
    assert pill["clock"] is None and pill["status-time"] is None


def test_the_clock_comes_after_the_control_center_where_cinnamon_has_it(xf):
    """On Xfce the clock is the Control Center's own (plugin-5), which packed the time before the status icons:
    "23:59 mạng loa" where Cinnamon shows "mạng loa 23:59" (the Windows bar, the Dock's and Unity's top bar).
    "clock-last" (clock-last, xfce4-caramos-plugin) packs it after them where the look's zone has the clock after the
    Control Center; CaramOS's own looks keep the time first. Nothing without the feature."""
    def last(pid):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        return engine.xfce_look(MODS, sel, "light", {}, "")["clock-last"]
    pids = ("win-light", "mac-light", "unity-light", "caramos", "caramos-classic")
    assert all(last(p) is None for p in pids)
    engine.PLUGIN_FEATURES.write_text("clock-last\n")
    assert [last(p) for p in pids] == [True, True, True, None, None]
    at = ("xfce4-panel", "/plugins/plugin-5/clock-last")
    xfce.write_clock_last(True)
    assert xf.own[at] in (True, "true")
    xfce.write_clock_last(None)
    assert at not in xf.own


def test_caramos_classic_gets_back_the_accounts_dock_pins(xf, monkeypatch):
    """CaramOS cổ điển has no pins of its own: the dock gets the account's from before the first look (orig "pins"),
    never those the look before left (seen 16/12: mac, then classic kept mac's nine pins). The same from every look."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    apps = xf.system.parent / "applications"
    apps.mkdir()
    for name in ("nemo.desktop", "firefox.desktop", "caramos-app-center.desktop", "xfce-settings-manager.desktop",
                 "org.x.editor.desktop", "org.gnome.Calculator.desktop", "xfce4-terminal.desktop"):
        (apps / name).write_text("")
    monkeypatch.setattr(engine, "APP_DIRS", (apps,))
    own = "firefox;nemo;caramos-app-center;xfce-settings-manager;"
    xfce.write_rc(xfce.DOCKLIKE, {**xfce.docklike_defaults(), "pinned": own})
    orig = xfce.save_orig()
    assert engine.xfce_own_pins(orig) == ["firefox.desktop", "nemo.desktop", "caramos-app-center.desktop",
                                          "xfce-settings-manager.desktop"]
    classic = engine.load_preset("caramos-classic")
    for before in ("mac-light", "win-light", "unity-light", "caramos"):
        p = engine.load_preset(before)
        sel = engine.resolve(MODS, p["modules"], p.get("variant", "light"))
        xfce.apply(engine.xfce_look(MODS, sel, "light", orig, "/* modules */\n", p.get("pins")), orig)
        sel = engine.resolve(MODS, classic["modules"], "light")
        xfce.apply(engine.xfce_look(MODS, sel, "light", orig, "/* modules */\n", classic.get("pins")), orig)
        assert xfce.read_rc(xfce.DOCKLIKE)["pinned"] == own, before


def test_the_status_icons_come_to_xfce_with_the_plugin(xf):
    """"Khay và trạng thái" on Xfce once xfce4-caramos-plugin has status-1: the page shows, and the Control Center's
    plugin gets the properties of the choices that are not CaramOS's (docs/xfce-plugin-spec-status.md); the others
    are unset, so the button is as before. Without status-1 the page is hidden and nothing is written."""
    assert "status" in engine.xfce_slots_off()

    def look(**o):
        modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
        modules["status"] = {"use": "caramos", **o}
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "cc-status" not in look(battery_percent="never")
    engine.PLUGIN_FEATURES.write_text("clock-1\nstatus-1\n")
    assert "status" not in engine.xfce_slots_off()
    assert "cc-status" not in look() and "cc-status" not in look_for("caramos")[0]
    got = look(icons=["volume"], volume_percent=True, battery_percent="low", battery_charging="bolt",
               battery_low="red", battery_low_at=30)["cc-status"]
    assert got == {"show-network": ("bool", False), "show-volume": ("bool", True), "show-vpn": ("string", "never"),
                   "show-mic": ("string", "never"), "volume-percent": ("bool", True),
                   "battery-percent": ("string", "low"), "battery-charging": ("string", "bolt"),
                   "battery-low": ("string", "red"), "battery-low-at": ("uint", 30)}
    at = "/plugins/plugin-5"
    xfce.write_status(got)
    assert str(xf.own[("xfce4-panel", f"{at}/battery-low-at")]) == "30" and xf.own[("xfce4-panel", f"{at}/show-network")] == "false"
    xfce.write_status({"volume-percent": ("bool", True)})
    assert xf.own[("xfce4-panel", f"{at}/volume-percent")] == "true"
    assert ("xfce4-panel", f"{at}/battery-low-at") not in xf.own and ("xfce4-panel", f"{at}/show-network") not in xf.own
    xfce.write_status(None)
    assert not [k for k in xf.own if k[1].startswith(f"{at}/") and k[1].split("/")[-1] in engine.XFCE_STATUS_PROPS]
    css = engine.compose_xfce(MODS, engine.resolve(MODS, {**engine.load_preset("caramos")["modules"],
                                                           "status": {"use": "caramos", "battery_low": "red"}},
                                                    "light"), "light")
    assert "#caramos-cc-indicator .caramos-cc-battery-critical label" in css and "#e5484d" in css


def test_the_start_button_words_come_to_xfce_with_launcher_2(xf):
    """"Chữ trên nút" on Xfce once xfce4-caramos-plugin has launcher-2: caramos-launcher gets button-title and
    button-style icon-text, Whisker button-title and show-button-title; none unsets them (the plugin's own)."""
    def look(pid, label):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["start-button"]["label"] = label
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "start-label" not in look("win-light", "start")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\n")
    assert look("win-light", "start")["start-label"] == "Bắt đầu" and "start-label" not in look("win-light", "none")
    at = "/plugins/plugin-1"
    assert xfce.write_start_label("Ứng dụng", xfce.LAUNCHER) is False  # caramos-launcher follows its words live
    assert xf.own[("xfce4-panel", f"{at}/button-title")] == "Ứng dụng"
    assert xf.own[("xfce4-panel", f"{at}/button-style")] == "icon-text"
    assert xfce.write_start_label("Bắt đầu", "whiskermenu") is True  # Whisker reads new words only when it loads
    assert ("xfce4-panel", f"{at}/button-style") not in xf.own
    assert str(xf.own[("xfce4-panel", f"{at}/show-button-title")]).lower() == "true"
    assert xfce.write_start_label("Bắt đầu", "whiskermenu") is False
    xfce.write_start_label(None, "whiskermenu")
    assert not [k for k in xf.own if k[1] in (f"{at}/button-title", f"{at}/show-button-title", f"{at}/button-style")]



def test_the_start_button_hides_on_xfce_with_start_hidden_1(xf):
    """"Nút Start: Ẩn" on Xfce once xfce4-caramos-plugin has start-hidden-1: caramos-launcher's button-hidden, so the
    Super key still opens the launcher; Whisker keeps its button; shown again it is unset."""
    def look(pid, button):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["start-button"]["button"] = button
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "start-hidden" not in look("mac-light", "hidden")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlaunchpad-1\nstart-hidden-1\n")
    assert look("mac-light", "hidden")["start-hidden"] is True and "start-hidden" not in look("mac-light", "shown")
    at = "/plugins/plugin-1"
    xfce.write_start_hidden(True, xfce.LAUNCHER)
    assert str(xf.own[("xfce4-panel", f"{at}/button-hidden")]).lower() == "true"
    xfce.write_start_hidden(True, "whiskermenu")
    assert ("xfce4-panel", f"{at}/button-hidden") not in xf.own
    xfce.write_start_hidden(True, xfce.LAUNCHER)
    xfce.write_start_hidden(None, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{at}/button-hidden") not in xf.own


def test_the_start_button_words_show_on_the_shelf_and_the_islands(xf):
    """"Chữ trên nút" on Xfce: the shelf's launcher button has a see-through text colour (its patch), the islands' a
    theme colour that is white on CaramOS's dark panel theme. With words the label gets the bar's or the islands' text
    colour; without, the CSS is as before."""
    def css(pid, label):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["start-button"]["label"] = label
        return engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\n")
    for pid in ("caramos", "caramos-classic"):
        assert "#caramos-launcher-1 button label" not in css(pid, "none")
        assert "#caramos-launcher-1 button label" in css(pid, "start")
    assert "@caramos_island_fg" in css("caramos-classic", "apps").split("#whiskermenu-1 button label")[1][:120]
    engine.PLUGIN_FEATURES.write_text("launcher-1\n")
    assert "#caramos-launcher-1 button label" not in css("caramos", "start")


def test_the_right_side_pills_come_to_xfce_with_status_2(xf):
    """"Nền bo tròn ở góc phải" on Xfce once xfce4-caramos-plugin has status-2: the Control Center's "chunks", and the CSS of
    its pills and of the tray's and Feedback & Help's; nothing without status-2."""
    def look(split):
        modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
        modules["taskbar"]["tray_split"] = split
        sel = engine.resolve(MODS, modules, "light")
        return engine.xfce_look(MODS, sel, "light", {}, ""), engine.compose_xfce(MODS, sel, "light")
    got, css = look("each")
    assert "cc-status" not in got and "caramos-cc-chunk" not in css
    engine.PLUGIN_FEATURES.write_text("status-1\nstatus-2\n")
    got, css = look("each")
    assert got["cc-status"] == {"chunks": ("string", "each")}
    assert "#caramos-cc-indicator.caramos-cc-chunks-each > box" in css and "#launcher-6 button" in css
    # The tray's StatusNotifier buttons, each a pill as Cinnamon's tray icons, in both modes.
    for split in ("each", "groups"):
        assert "#systray-3 button {\n  min-width: 36px;" in look(split)[1]
    got, css = look("one")
    # In one piece: no pills; the tray's buttons only as wide as Cinnamon's patch (test_the_right_end_lights_as_on_cinnamon_on_xfce)
    assert "cc-status" not in got and "caramos-cc-chunk" not in css and "#systray-3 button {\n  min-width: 36px" not in css
    xfce.write_status({"chunks": ("string", "groups")})
    assert xf.own[("xfce4-panel", "/plugins/plugin-5/chunks")] == "groups"
    xfce.write_status(None)
    assert ("xfce4-panel", "/plugins/plugin-5/chunks") not in xf.own


def test_today_starts_the_windows_bar_with_the_plugin(xf):
    """"Hôm nay" on Xfce once xfce4-caramos-plugin has today-1: its caramos-today (engine.XFCE_TODAY) at the start of
    the Windows bar, before Start and the apps, as on Cinnamon; with "Căn trái" at the start of the right side. Without
    today-1, or with "Không có", the bar is as before."""
    def bar(preset="win-light", today="today", **changes):
        modules = json.loads(json.dumps(engine.load_preset(preset)["modules"]))
        modules["taskbar"].update(changes)
        modules["today"] = {"use": today}
        sel = engine.resolve(MODS, modules, "light")
        # the bar and its middle (a panel of its own over it) as one
        held = [p for p in engine.xfce_layout(MODS, sel) if p["slot"] == "taskbar"]
        return sel, {"plugins": [i for p in held for i in p["plugins"]], "own": [x for p in held for x in p.get("own", [])]}
    sel, panel = bar()
    assert engine.XFCE_TODAY not in panel["plugins"]
    assert engine.XFCE_TODAY not in [i for i, _, _ in panel.get("own", [])]
    engine.PLUGIN_FEATURES.write_text("clock-1\ntoday-1\n")
    sel, panel = bar()
    assert panel["plugins"][0] == engine.XFCE_TODAY
    assert panel["plugins"].index(engine.XFCE_TODAY) < panel["plugins"].index(engine.XFCE_ITEMS["start"])
    assert [engine.XFCE_TODAY, "caramos-today", {}] in panel["own"]
    sel, panel = bar(apps_place="left", start_place="left", today_place="tray")
    right = panel["plugins"][panel["plugins"].index(engine.XFCE_TODAY):]
    assert engine.XFCE_ITEMS["tray"] in right and engine.XFCE_ITEMS["start"] not in right
    sel, panel = bar(today="none")
    assert engine.XFCE_TODAY not in panel["plugins"]
    sel, panel = bar("caramos")  # CaramOS's look: after Start, as Cinnamon has it (owner's check 18/12)
    assert panel["plugins"][:2] == [engine.XFCE_ITEMS["start"], engine.XFCE_TODAY]
    xfce.write_own([{"own": [[engine.XFCE_TODAY, "caramos-today", {}]]}])
    assert xf.own[("xfce4-panel", "/plugins/plugin-270")] == "caramos-today"


def test_new_notifications_come_to_xfce_with_the_plugin(xf):
    """"Thông báo mới trên thanh" on Xfce: "Như CaramOS" is the plugin's own (no count, CaramOS Xfce as it is, every
    preset); the others go to the Control Center's "notify-count" and turn xfce4-notifyd's log on, which the count
    reads; back to "Như CaramOS" unsets the count, the log stays."""
    def look(count=None):
        modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
        if count:
            modules.setdefault("status", {"use": "caramos"})["notify_count"] = count
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    engine.PLUGIN_FEATURES.write_text("status-1\n")
    for pid in sorted(p.stem for p in engine.PRESETS.glob("*.json")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        assert "notify-count" not in engine.xfce_look(MODS, sel, "light", {}, "").get("cc-status", {}), pid
    assert look("number")["cc-status"] == {"notify-count": ("string", "number")}
    got = look("pill")
    assert got["cc-status"] == {"notify-count": ("string", "pill")}
    def css(count):
        modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
        modules.setdefault("status", {"use": "caramos"})["notify_count"] = count
        return engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light")
    assert ".caramos-cc-notify-pill {" in css("pill") and ".caramos-cc-notify-pill" not in css("bell")
    xfce.write_status(got["cc-status"])
    xfce.write_notify(got["cc-status"])
    assert xf.own[("xfce4-panel", "/plugins/plugin-5/notify-count")] == "pill"
    assert xf.own[("xfce4-notifyd", "/notification-log")] == "true"
    assert xf.own[("xfce4-notifyd", "/log-level")] == "always"
    xfce.write_status(look().get("cc-status"))
    xfce.write_notify(look().get("cc-status"))
    assert ("xfce4-panel", "/plugins/plugin-5/notify-count") not in xf.own
    assert xf.own[("xfce4-notifyd", "/notification-log")] == "true"



def test_maximised_windows_lose_their_title_bar_with_the_plugin(xf):
    """"Ẩn thanh tiêu đề khi phóng to" on Xfce: xfwm4's titleless_maximize, with the window's buttons in caramos-appname
    (appname-2), on the left as on Cinnamon; without appname-2 nothing; off unsets xfwm4's again."""
    def look(on):
        modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
        modules["topbar"]["max_titleless"] = on
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")

    def appname(got):
        return next(o[2] for panel in got["panels"] for o in panel.get("own", []) if o[1] == "caramos-appname")
    engine.PLUGIN_FEATURES.write_text("appname-1\n")
    got = look(True)
    assert "titleless" not in got and "buttons" not in appname(got)
    engine.PLUGIN_FEATURES.write_text("appname-1\nappname-2\n")
    got = look(True)
    assert got["titleless"] is True
    assert {k: v for k, v in appname(got).items() if k.startswith("buttons")} == {
        "buttons": ["string", "all"], "buttons-when": ["string", "maximised"], "buttons-side": ["string", "left"]}
    xfce.set_titleless(got.get("titleless"))
    assert str(xf.own[("xfwm4", "/general/titleless_maximize")]).lower() == "true"
    modules = json.loads(json.dumps(engine.load_preset("mac-light")["modules"]))
    modules["topbar"]["max_titleless"] = True
    css = engine.compose_xfce(MODS, engine.resolve(MODS, modules, "light"), "light")
    assert "#caramos-appname .caramos-appname-btn {" in css and "#caramos-appname .caramos-appname-close:hover {" in css
    assert "button.caramos-appname" not in css  # caramos-appname-button nodes
    got = look(False)
    assert "titleless" not in got and appname(got)["buttons"] == ["string", "none"]
    xfce.set_titleless(got.get("titleless"))
    assert ("xfwm4", "/general/titleless_maximize") not in xf.own


def test_the_new_notifications_card_comes_to_xfce_with_the_plugin(xf):
    """"Thẻ nhỏ báo thông báo mới" on Xfce: the plugin's notify-summary (status-1), which reads xfce4-notifyd's log
    too, so the log is turned on; off unsets it."""
    def look(on):
        modules = json.loads(json.dumps(engine.load_preset("win-light")["modules"]))
        modules.setdefault("status", {"use": "caramos"})["notify_summary"] = on
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "cc-status" not in look(True)
    engine.PLUGIN_FEATURES.write_text("status-1\n")
    got = look(True)
    assert got["cc-status"] == {"notify-summary": ("bool", True)}
    xfce.write_status(got["cc-status"])
    xfce.write_notify(got["cc-status"])
    assert str(xf.own[("xfce4-panel", "/plugins/plugin-5/notify-summary")]).lower() == "true"
    assert xf.own[("xfce4-notifyd", "/notification-log")] == "true"
    assert "cc-status" not in look(False)
    xfce.write_status(None)
    assert ("xfce4-panel", "/plugins/plugin-5/notify-summary") not in xf.own


def test_the_screen_width_is_asked_of_xrandr(monkeypatch):
    """The strips' width: the primary monitor's, from xrandr, never GDK 3 in this process (it kept GTK 4 from loading in
    the same run of the tests: 8 skipped)."""
    import subprocess
    out = ("Screen 0: minimum 8 x 8, current 3286 x 1080, maximum 32767 x 32767\n"
           "HDMI-1 connected 1366x768+1920+0 (normal left inverted right x axis y axis) 410mm x 230mm\n"
           "eDP-1 connected primary 1920x1080+0+0 (normal) 340mm x 190mm\n   1920x1080     60.00*+\nDP-1 disconnected\n")
    monkeypatch.setenv("DISPLAY", ":9")
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, out, ""))
    assert xfce.screen_width() == 1920
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, out.replace(" primary", ""), ""))
    assert xfce.screen_width() == 1366
    monkeypatch.delenv("DISPLAY")
    assert xfce.screen_width() is None


def test_a_floating_bar_is_a_picture_xfce4_panel_paints(xf, monkeypatch):
    """"Cách mép màn hình", "Nhấn góc" and "Một thanh nổi" on Xfce: Cinnamon draws the bar's strip with its drawing cut in
    nine, which xfce4-panel does not draw. xfce4-panel paints a picture under the panel instead (background-style 2):
    the same drawing stretched to the screen's width. The plugins in a window of their own (the tray, the dock, Whisker)
    get the panel's picture from their own left edge: the look's gtk.css takes it away, and its theme layer paints the
    strip under them, the middle repeated, or the end at an end of the bar."""
    Image = pytest.importorskip("PIL.Image")
    if not draws_svg():
        pytest.skip("no SVG loader for GdkPixbuf")
    monkeypatch.setattr(xfce, "screen_width", lambda: 1366)

    def look(slot, **changes):
        modules = json.loads(json.dumps(engine.load_preset("win-light" if slot == "taskbar" else "mac-light")["modules"]))
        modules[slot].update(changes)
        sel = engine.resolve(MODS, modules, "light")
        return engine.xfce_look(MODS, sel, "light", {}, engine.compose_xfce(MODS, sel, "light"))

    plain = look("taskbar")
    assert not plain["strips"] and all(not isinstance(p["background"], dict) for p in plain["panels"])
    assert engine.XFCE_WRAPPER_PLAIN not in engine.xfce_user_gtk("", plain)
    floating = look("taskbar", float=8, bar_radius=12)
    bar = next(p for p in floating["panels"] if p["slot"] == "taskbar")
    picture = Image.open(bar["background"]["image"])
    assert floating["strips"] and picture.size == (1366, bar["size"]) == (1366, 64)
    assert picture.getpixel((0, 32))[3] == 0 and picture.getpixel((683, 32))[3] > 200  # off the edge, then the strip
    assert engine.xfce_user_gtk("", floating).endswith(engine.XFCE_WRAPPER_PLAIN)
    css = floating["css"]
    # Start (Whisker) and the apps sit in the middle, in a see-through panel of their own over the strip (owner 17/12:
    # the bar's middle was off the screen's middle): nothing paints the strip under them there.
    assert "#whiskermenu-1 button {\n  margin: 0;" not in css and "#docklike-2 > * {" not in css
    assert [p["plugins"] for p in floating["panels"] if p.get("struts") is False] == [[1, 2]]
    assert "#docklike-plugin button.active_group {\n  background-image: url(" in css  # its marks, inside the strip
    assert floating["dock"]["indicator"] == floating["dock"]["inactive_indicator"] == "none"
    assert plain["dock"]["indicator"] == "none"  # the bar's CSS draws the marks, as on Cinnamon (B26)
    assert "background-size: 14px 3px;" not in css  # and not the strip's own
    assert "#XfcePanelWindowWrapper {" not in css.split("taskbar: bar")[1].split("/* =====")[0]
    assert look("taskbar", bar_glass="soft")["strips"]  # "Nhấn góc" alone: the strip at the screen's edges
    engine.PLUGIN_FEATURES.write_text("today-1\n")  # "Hôm nay" first, at the bar's start; Whisker in the middle panel
    assert "#whiskermenu-1 button {\n  margin: 0;" not in look("taskbar", float=8)["css"]
    engine.PLUGIN_FEATURES.write_text("")
    assert look("topbar", style="floating")["strips"] and not look("topbar", style="islands")["strips"]

    monkeypatch.setattr(xfce, "compositing", lambda: False)  # no see-through edges: the bar as without the options
    flat = look("taskbar", float=8, bar_radius=12)
    assert not flat["strips"] and "#docklike-2 > *" not in flat["css"] and flat["dock"]["indicator"] == "none"
    assert "#docklike-plugin button.open_group,\n" in flat["css"]
    monkeypatch.setattr(xfce, "compositing", lambda: True)

    xfce.write_panels(floating["panels"], floating["dock"])
    n = next(n for n, p in enumerate(floating["panels"], start=1) if p["slot"] == "taskbar")
    assert xf.own[("xfce4-panel", f"/panels/panel-{n}/background-style")] == "2"
    assert xf.own[("xfce4-panel", f"/panels/panel-{n}/background-image")] == bar["background"]["image"]
    xfce.write_panels(plain["panels"], plain["dock"])
    assert xf.own[("xfce4-panel", f"/panels/panel-{n}/background-style")] == "0"


def test_the_trays_icons_are_as_big_as_cinnamons_on_the_same_bar():
    """Owner (17/12, the macOS look on Xfce): "icon phía trên dày cộm sát". The systray kept CaramOS Xfce's own 20 px
    icons, Cinnamon's are 16 on the top bar and at the dock's end (the bar's right zone, symbolic). The panel holding the tray says its size, the
    plugin takes it, and CaramOS's own panels give it back."""
    import xfce
    assert xfce.TRAY == engine.XFCE_ITEMS["tray"]
    for preset in ("mac-dark", "caramos-dark", "win-light"):
        sel = engine.resolve(MODS, engine.load_preset(preset)["modules"], "dark")
        held = [p for p in engine.xfce_layout(MODS, sel) if xfce.TRAY in p["plugins"]]
        sel = engine.legacy_sel(MODS, sel, "dark")  # Xfce's bars: the style the taskbar in blocks is nearest
        sizes = {m: engine.panel_expr(MODS[s][m]["panel"]["zones"], sel[s])[5] for s in ("taskbar", "topbar")
                 for m in [sel[s]["use"]] if "zones" in MODS[s][m].get("panel", {})}
        assert held and all(p["tray"] == sizes[p["module"]] <= 18 for p in held), preset
    src = (LOOK / "xfce.py").read_text(encoding="utf-8")
    assert 'put(PANEL, f"/plugins/plugin-{TRAY}/icon-size", "uint", p.get("tray", 16))' in src
    assert 'reset(PANEL, f"/plugins/plugin-{TRAY}/icon-size")' in src


@pytest.mark.parametrize("preset, scheme", [("win-dark", "prefer-dark"), ("mac-dark", "prefer-dark"),
                                            ("caramos-dark", "prefer-dark"), ("win-light", "default")])
def test_the_dark_mode_is_said_where_lotus_and_gtk4_read_it(xf, monkeypatch, preset, scheme):
    """A dark look on Xfce said so only to the portal (org.x.apps.portal): Lotus's "Auto" V reads
    org.gnome.desktop.interface color-scheme, as GTK 4 and libadwaita apps do, and drew its black V on the dark
    bar of win-dark and mac-dark (VM, 18/12). Both keys say the same, as on Cinnamon."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    said = []
    monkeypatch.setattr(xfce, "gset", lambda *a: said.append(a))
    look, orig = look_for(preset)
    xfce.apply(look, orig)
    assert ("org.gnome.desktop.interface", "color-scheme", scheme) in said
    assert ("org.x.apps.portal", "color-scheme", scheme) in said


def test_the_windows_start_menu_is_the_caramos_launcher_in_the_middle_with_launcher_3(xf):
    """Owner 19/12 ("windows cũng khác"): "Start kiểu Windows 11" on Xfce was Whisker, unlike Cinnamon's. With
    launcher-3 it is caramos-launcher as Windows 11 sets its menu out: in the middle of the screen, every app in one
    grid of 6 columns (no groups), the recent apps above it, the power buttons at the bottom. Older plugins: Whisker."""
    def look():
        modules = json.loads(json.dumps(engine.load_preset("win-dark")["modules"]))
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "dark"), "dark", {}, "")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\n")
    assert look()["launcher"] is False and "launcher-options" not in look()
    assert engine.xfce_description(MODS["start-menu"]["win11"])["vi"].startswith("Menu Whisker")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\nlauncher-3\n")
    made = look()
    assert made["launcher"] is True and made["launcher-options"] == engine.XFCE_WIN11_LAUNCHER == {
        "place": "center", "view": "grid", "columns": 6, "groups": "flat", "show-recent": True, "power-buttons": True}
    assert engine.xfce_description(MODS["start-menu"]["win11"]) is None


def test_the_windows_11_start_s_shadows_are_as_wide_as_on_cinnamon():
    """24/12: on Xfce the shadow ended in a faint straight edge 32 px from the menu. GTK 3 blurs twice as wide as CSS
    and St do for the same number, so xfce.css has half of style.css's."""
    shadow = re.compile(r"box-shadow: (\d+)(?:px)? (\d+)px (\d+)px (rgba\([^;]*);")
    cinnamon, xfce = (shadow.findall((ROOT / "look/modules/start-menu/win11" / name).read_text(encoding="utf-8"))
                      for name in ("style.css", "xfce.css"))
    assert len(cinnamon) == 2
    assert [(x, y, 2 * int(blur), colour) for x, y, blur, colour in xfce] == \
        [(x, y, int(blur), colour) for x, y, blur, colour in cinnamon]


def test_the_windows_11_start_is_cinnamon_s_with_launcher_5(xf):
    """Owner 20/12 ("xfce PHẢI GIỐNG CINNAMON"): with launcher-5 (xfce4-caramos-plugin 2.20.0) caramos-launcher draws
    winstart.js's Windows 11 Start (layout=win11): the same pins, "Số hàng ứng dụng ghim" and "Đề xuất" as Cinnamon,
    the options shown as there (the 7 it cannot do greyed with why, never hidden), the look's colours in its CSS."""
    win11 = MODS["start-menu"]["win11"]

    def look(**changes):
        modules = json.loads(json.dumps(engine.load_preset("win-dark")["modules"]))
        modules["start-menu"] = {**modules["start-menu"], **changes}
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "dark"), "dark", {}, "")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\nlauncher-3\nlauncher-4\n")
    assert look()["launcher-options"] == engine.XFCE_WIN11_LAUNCHER  # an older plugin: the grid, as before
    assert [o["key"] for o in win11["options"] if engine.xfce_off(o)] == ["pin_rows", "recommended"]
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\nlauncher-3\nlauncher-4\nlauncher-5\n")
    assert "launcher-5" in engine.XFCE_FEATURES
    assert not [o for o in win11["options"] if engine.xfce_off(o)]
    shown = engine.module_options(win11)
    assert [o["key"] for o in shown if o.get("cannot")] == win11["cannot"]
    made = look()
    assert made["launcher"] is True
    assert made["launcher-options"] == {"layout": "win11", "pins": ",".join(engine.WIN11_PINS)}
    assert look(pin_rows=2, recommended="0")["launcher-options"] == {
        "layout": "win11", "pins": ",".join(engine.WIN11_PINS), "pin-rows": 2, "recommended": 0}
    # The pins are winstart.js's, in its order, each with the apps Xfce has instead after a bar.
    js = (LOOK / "winstart.js").read_text(encoding="utf-8")
    pins = re.search(r"const PINS = \[(.*?)\];", js, re.S).group(1)
    assert re.findall(r"'([^']+)'", pins) == [p.split("|")[0] for p in engine.WIN11_PINS]
    assert all(re.fullmatch(r"[\w.-]+\.desktop(\|[\w.-]+\.desktop)*", p) for p in engine.WIN11_PINS)
    # The look's colours, in the panel's CSS: Windows 11's dark menu.
    sel = engine.resolve(MODS, engine.load_preset("win-dark")["modules"], "dark")
    css = engine.compose_xfce(MODS, sel, "dark")
    menu = MODS["windows"][sel["windows"]["use"]]["palette"]["dark"]["MENUBG"]
    assert ".caramos-ws-window .caramos-ws {\n  background-color: " + menu in css
    assert "@" not in css[css.index("===== start-menu: win11"):].split("=====")[1]
    # Written on the Start plugin with launcher-5 only; another menu unsets them.
    w = "/plugins/plugin-1"
    xfce.write_launcher(made["launcher-options"] | {"pin-rows": 2, "recommended": 0}, xfce.LAUNCHER)
    assert xf.own[("xfce4-panel", f"{w}/layout")] == "win11"
    assert xf.own[("xfce4-panel", f"{w}/pin-rows")] == "2" and xf.own[("xfce4-panel", f"{w}/recommended")] == "0"
    assert xf.own[("xfce4-panel", f"{w}/pins")] == ",".join(engine.WIN11_PINS)
    xfce.write_launcher({}, xfce.LAUNCHER)
    assert not [k for k in xf.own if k[1].startswith(f"{w}/") and k[1][len(w) + 1:] in xfce.LAUNCHER5_PROPS]
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlauncher-2\nlaunchpad-1\nlauncher-3\n")
    xfce.write_launcher({"pins": "firefox.desktop"}, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{w}/pins") not in xf.own


def test_the_right_end_lights_as_on_cinnamon_on_xfce():
    """Owner 19/12 ("khoảng cách các icon thì lại lệch nhau") and 20/12 (the Windows look on Xfce: the Control Center's
    patch had room on its left only, Lotus lit none round it; "xfce PHẢI GIỐNG CINNAMON"): at the bar's right end every
    item's patch is 8 px wider than what it shows on either side, as Cinnamon's (blocks/style.css), the Control
    Center's icons 16 px apart as Cinnamon's spacing, the tray's StatusNotifier buttons as wide as Cinnamon's patch
    (min-width: sn-button.c's own "padding: 0" is above this layer), every patch as tall as Cinnamon's under the bar's
    1 px line; the tray words regular."""
    for pid, variant in (("win-light", "light"), ("win-dark", "dark")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        css = engine.compose_xfce(MODS, sel, variant)
        cin = engine.compose(MODS, sel, variant, build=False)[0]
        assert ".panel-bottom .caramos-cc-indicator {\n  spacing: 16px;" in cin
        assert "margin: 4px 1px;\n  padding: 0 8px;" in cin  # the tray zone's .applet-box (TRAY_MARGIN 4)
        even = css[css.index("khoảng cách các icon"):]
        assert "#systray-3 button {\n  min-width: 32px;\n  padding: 0;" in even  # 16 px icons, 8 px either side
        assert "#systray-3 button:first-child {\n  margin-left: 8px;" in even
        # 4 + 4 px either side of each part: 8 px to the patch's edges, 8 (cc-indicator.c) + 4 + 4 between two icons
        assert "#caramos-cc-indicator > box {\n  padding: 0 4px;" in even
        assert "#caramos-cc-indicator > box > * {\n  margin: 0 4px;" in even
        assert "padding: 0 0 0 8px" not in css and "padding-right: 0" not in css
        assert "#clock-button label {\n  margin: 5px 0 4px;  /* as the tray's */\n  padding: 0 8px;" in css
        assert "#systray-3 button {\n  color:" in css and "margin: 5px 1px 4px;" in css
        assert "font-weight: bold" not in css[css.index("#caramos-cc-indicator image,"):].split("}")[0]
    # The top bar of the macOS and Unity looks: the same patches; Feedback & Help's patch Cinnamon's 34 px (the icon's
    # 8 px margins in the launcher's square), 8 px off the screen's edge (test_the_top_bar_is_drawn_as_on_cinnamon).
    for pid in ("mac-light", "unity-dark"):
        variant = engine.load_preset(pid)["variant"]
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        css = engine.compose_xfce(MODS, sel, variant)
        cin = engine.compose(MODS, sel, variant, build=False)[0]
        assert ".panel-top .caramos-cc-indicator {\n  spacing: 16px;" in cin
        assert ".panel-top .applet-box {\n  border-radius: 6px;\n  padding: 0 8px;" in cin
        even = css[css.index("khoảng cách các icon"):]
        for rule in ("#systray-3 button {\n  min-width: 32px;\n  padding: 0;", "#caramos-cc-indicator > box {\n  padding: 0 4px;",
                     "#caramos-cc-indicator > box > * {\n  margin: 0 4px;", "#clock-button label {\n  padding: 0 8px;",
                     "#launcher-6 button {\n  padding: 0 1px;\n  margin-left: 1px;\n  margin-right: 8px;"):
            assert rule in even, (pid, rule)
        assert "padding: 0 0 0 8px" not in css


def test_the_right_pills_draw_no_island_round_the_tray_on_xfce():
    """Owner 19/12 (Hyprland on Xfce): with "Nền bo tròn ở góc phải" in pills, panel-islands.css's island piece of the tray
    ended square where the pills began; the tray paints nothing round its pills."""
    engine.PLUGIN_FEATURES.write_text("status-2\n")
    css = engine.compose_xfce(MODS, engine.resolve(MODS, engine.load_preset("hypr-dark")["modules"], "dark"), "dark")
    assert "#systray-3 > box {\n  background: none;\n}" in css


def test_the_middle_panel_stays_over_the_bar(monkeypatch):
    """Owner 19/12 (the Windows look on Xfce): the apps in the middle went pale once the tray was clicked. They are a
    see-through panel of their own over the bar (xfce_layout), and xfwm4 raised the bar's panel over them on the click.
    The panels that lie over a bar are kept above (_NET_WM_STATE_ABOVE), each time xfce4-panel starts, by a waiter of
    its own (the panel's windows come a little later). By the bar, not by the screen: with two monitors a bar is as wide
    as one of them."""
    for x in (0, 1920):  # the bar on the first monitor, on the second one
        wins = [(1, x, 1032, 1920, 48), (2, x + 800, 1032, 320, 48), (3, x + 800, 0, 320, 48), (4, 3840, 1032, 100, 48)]
        assert xfce.middle_docks(wins) == [2]
    islands = [(1, 0, 1032, 100, 48), (2, 800, 1032, 320, 48), (3, 1820, 1032, 100, 48)]
    assert xfce.middle_docks(islands) == [] and xfce.middle_docks([(1, 0, 1032, 1920, 48)]) == []
    runs = []
    monkeypatch.setattr(xfce.subprocess, "Popen", lambda cmd, **kw: runs.append((cmd, kw.get("start_new_session"))))
    xfce.start_panel()
    assert runs[0][0] == [xfce.PANEL]
    assert runs[1][0][-1] == "panel-above" and runs[1][0][-2].endswith("engine.py") and runs[1][1]
    src = (LOOK / "engine.py").read_text(encoding="utf-8")
    assert 'elif cmd == "panel-above":' in src and "xfce.keep_middle_above()" in src
    session = src[src.index("\ndef session("):src.index("\ndef ", src.index("\ndef session(") + 5)]
    assert "xfce.panel_above_soon()" in session


def panel_values(panels):
    """xfce.xml_channel("xfce4-panel") for engine.xfce_layout()'s panels."""
    out = {"/panels": [str(n) for n in range(1, len(panels) + 1)]}
    for n, p in enumerate(panels, start=1):
        out[f"/panels/panel-{n}/position"] = f"p={p['position']};x=0;y=0"
        out[f"/panels/panel-{n}/plugin-ids"] = [str(i) for i in p["plugins"]]
    return out


def test_the_login_step_counts_the_panels_over_a_bar():
    """What the login step reads from the panels is what xfce_layout marks with "struts": False, for every look."""
    seen = {}
    for f in sorted(engine.PRESETS.glob("*.json")):
        p = engine.load_preset(f.stem)
        if p.get("restore"):
            continue
        for change in ([], ["--use", "topbar=menubar", "--set", "topbar.clock_place=center"],
                       ["--set", "taskbar.position=top"], ["--set", "taskbar.apps_place=left"]):
            for variant in ("light", "dark"):
                chosen = engine.parse_changes(change, json.loads(json.dumps(p["modules"])))
                panels = engine.xfce_layout(MODS, engine.resolve(MODS, chosen, variant), p.get("pins"))
                over = sum(q.get("struts") is False for q in panels)
                assert xfce.over_bars(panel_values(panels).get) == over, (f.stem, variant, change)
                seen.setdefault(over, set()).add(f.stem)
    assert {"caramos", "caramos-dark", "win-light", "win-dark"} <= seen[1] and seen[0] and seen[2]


def test_every_login_puts_the_panel_over_a_bar_above(tmp_path):
    """23/12: at a normal login nothing did (session.py had something to do only for a change without "Giữ" and for
    broken bars), and the first click on the start button brought the bar over the apps. The real session.py, with stubs
    beside it that write their names down: "gi" is the wait for the panel's windows, "session" the engine's session
    step."""
    look, conf, ran = tmp_path / "look", tmp_path / ".config/caramos/look", tmp_path / "ran"
    for d in (look, conf, tmp_path / "plugins", tmp_path / "xfce4/xfconf/xfce-perchannel-xml"):
        d.mkdir(parents=True)
    for kind in ("whiskermenu", "docklike"):
        (tmp_path / "plugins" / f"{kind}.desktop").touch()
    (look / "session.py").write_bytes((LOOK / "session.py").read_bytes())
    code = (LOOK / "xfce.py").read_text(encoding="utf-8")
    assert code.count('"/usr/share/xfce4/panel/plugins"') == 1
    (look / "xfce.py").write_text(code.replace('"/usr/share/xfce4/panel/plugins"', repr(str(tmp_path / "plugins"))),
                                  encoding="utf-8")
    (look / "motion.py").write_text("")
    log = f"import sys\nopen({str(ran)!r}, 'a').write({{}} + '\\n')\n"
    (look / "apply.py").write_text("SKIP_SAME = False\n")
    (look / "engine.py").write_text(log.format("sys.argv[-1]"))
    (look / "gi.py").write_text(log.format("'gi'") + "raise ImportError('no GTK here')\n")

    def login(places, *marks, held=(1, 2), live=None):
        """places: the snap positions of the panels in xfconf's files; live: those xfconfd has, when it is asked."""
        for f in conf.iterdir():
            f.unlink()
        for mark in marks:
            (conf / mark).write_text("{}")
        ran.unlink(missing_ok=True)
        panels = "".join(
            f'<property name="panel-{n}" type="empty">'
            f'<property name="position" type="string" value="p={place};x=0;y=0"/>'
            f'<property name="plugin-ids" type="array"><value type="int" value="{i}"/></property></property>'
            for n, (place, i) in enumerate(zip(places, held), start=1))
        (tmp_path / "xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml").write_text(
            '<channel name="xfce4-panel" version="1.0">'
            '<property name="panels" type="array"><value type="int" value="1"/>'
            f'<value type="int" value="2"/>{panels}</property><property name="plugins" type="empty">'
            '<property name="plugin-1" type="string" value="whiskermenu"/>'
            '<property name="plugin-2" type="string" value="docklike"/></property></channel>')
        asked = tmp_path / "bin/xfconf-query"
        asked.parent.mkdir(exist_ok=True)
        answers = {f"/panels/panel-{n}/position": f"p={place};x=0;y=0" for n, place in enumerate(live or (), start=1)}
        answers["/panels"] = "Value is an array with 2 items:\n\n1\n2"
        asked.write_text(f"#!{sys.executable}\nimport sys\nprint({answers!r}[sys.argv[4]])\n")
        asked.chmod(0o755)
        done = subprocess.run([sys.executable, "-I", str(look / "session.py")], capture_output=True, text=True, env={
            "HOME": str(tmp_path), "PATH": f"{asked.parent}:/usr/bin:/bin", "XDG_CONFIG_HOME": str(tmp_path),
            "XDG_CONFIG_DIRS": str(tmp_path / "none")})
        assert (done.returncode, done.stderr) == (0, "")
        return ran.read_text().splitlines() if ran.exists() else []

    bar, top, islands = (12, 10), (11, 9), (8, 10)
    assert login(bar, "active.json") == login(top, "active.json") == ["gi"]  # once; and no GTK is no error
    assert login(islands, "active.json") == login((11, 10), "active.json") == []  # islands; macOS: bar and dock apart
    assert login(bar) == [], "no look"
    assert login(bar, "active.json", "pending") == ["session"], "the engine's session step does it too"
    assert login(bar, "active.json", held=(1, 1)) == ["session"], "broken bars: no dock"
    assert login(bar, "active.json", "repair-off", held=(1, 1)) == ["gi"], "repair-off is for the repair only"
    # A new account's first session: xfconfd has the look's bars, its files (written 5 s later) still the old ones.
    assert login(islands, "active.json", "first-look", live=bar) == ["gi"]
    # "Góc nóng": its program at every login too, before the wait; the engine's session step starts it itself.
    corner, kept = tmp_path / "bin/caramos-hot-corner", tmp_path / ".local/share/caramos/look/hot-corner"
    corner.write_text(f'#!/bin/sh\necho "corner $*" >> {ran}\n')
    corner.chmod(0o755)
    kept.parent.mkdir(parents=True)
    kept.write_text("top-left scale\n")
    with (look / "xfce.py").open("a", encoding="utf-8") as f:
        f.write("\n\nstart_detached = subprocess.check_call\n")  # waited for here, so that what it writes is there
    runs = "corner --place top-left --action scale"
    assert login(islands, "active.json") == login(bar, "active.json", "repair-off", held=(1, 1))[:1] == [runs]
    assert login(bar, "active.json") == [runs, "gi"]
    assert login(bar, "active.json", "pending") == ["session"] and login(bar) == []
    kept.unlink()
    assert login(islands, "active.json") == []


def test_the_wait_for_the_panels_over_a_bar(monkeypatch):
    """keep_middle_above() on a desktop whose clock runs only while it sleeps: windows that come late (a slow disk), one
    pair after the other, an xfwm4 that does not hear the first asks; two minutes at most, and nothing without bars."""
    from types import ModuleType, SimpleNamespace
    now, windows = [0.0], []
    monkeypatch.setattr(xfce, "time", SimpleNamespace(monotonic=lambda: now[0],
                                                      sleep=lambda s: now.__setitem__(0, now[0] + s)))

    def window(since, i, geometry, deaf=0):
        asked = []
        w = SimpleNamespace(get_xid=lambda: i, get_geometry=lambda: geometry, get_window_type=lambda: "dock",
                            get_class_instance_name=lambda: "xfce4-panel", make_above=lambda: asked.append(1),
                            is_above=lambda: len(asked) > deaf, asked=asked)
        windows.append((since, w))
        return w

    versions, gi, repository = {}, ModuleType("gi"), ModuleType("gi.repository")
    gi.require_version = versions.__setitem__
    screen = SimpleNamespace(force_update=lambda: None, get_windows=lambda: [w for t, w in windows if t <= now[0]])
    repository.Gdk = SimpleNamespace(Display=SimpleNamespace(get_default=lambda: "a display"))
    repository.Gtk = SimpleNamespace(events_pending=lambda: False)
    repository.Wnck = SimpleNamespace(Screen=SimpleNamespace(get_default=lambda: screen),
                                      WindowType=SimpleNamespace(DOCK="dock"))
    monkeypatch.setitem(sys.modules, "gi", gi)
    monkeypatch.setitem(sys.modules, "gi.repository", repository)
    assert xfce.keep_middle_above(0) == 0 and not versions and now == [0.0]
    assert xfce.keep_middle_above(1) == 0 and 60 <= now[0] <= 150
    # Gdk without a version would be 4.0, where Gtk 3 does not load any more
    assert versions == {"Gdk": "3.0", "Gtk": "3.0", "Wnck": "3.0"}
    now[0] = 0.0
    bar, apps = window(0, 1, (0, 1032, 1920, 48)), window(0, 2, (800, 1032, 320, 48), deaf=2)
    top, clock = window(50, 3, (0, 0, 1920, 48)), window(50, 4, (900, 0, 120, 48))
    assert xfce.keep_middle_above(2) == 2 and 50 <= now[0] < 53
    assert apps.is_above() and clock.is_above() and not bar.asked and not top.asked
    # A panel along the side only touches the bar's end (Unity's launcher beside the top bar and its clock, or a panel of
    # the person's own beside the bar below): above, it would cover the Start button there.
    for y, height in ((0, 26), (1032, 48)):
        now[0] = 0.0
        windows.clear()
        side, whole = window(0, 5, (0, 0, 64, 1080)), window(0, 6, (0, y, 1920, height))
        middle = window(3, 7, (900, y, 120, height))
        assert xfce.keep_middle_above(1) == 1
        assert middle.is_above() and not side.asked and not whole.asked
    monkeypatch.setitem(sys.modules, "gi", None)
    assert xfce.keep_middle_above(2) == 0, "no Wnck"


def test_the_windows_bar_is_drawn_as_on_cinnamon_on_xfce():
    """Owner 20/12 ("xfce PHẢI GIỐNG CINNAMON"), the Windows look's bar on Xfce, as VM screenshots showed it:
    - each app lit on a 38 x 40 px tile with 10 px corners, Cinnamon's 32 x 34 px with 6 px ones (blocks/h-h.svg);
    - the Start button a round patch, as its plugin draws it, where Cinnamon lights an app's tile;
    - the bar's line xfce4-panel's own, in the bar's colour shaded by 0.7: darker than the bar in the dark look too,
      where Cinnamon's is lighter;
    - Feedback & Help's and the Control Center's icons 8 px from the patch's edge, Cinnamon's 9 (a 16 px icon in an
      18 px box).
    Now as on Cinnamon. ~/.config/gtk-3.0/gtk.css (over the plugins' own CSS) is read once, when the panel starts: the
    same in both modes, the colours named in the theme."""
    parts = []
    for pid, variant, line in (("win-light", "light", "rgba(222, 222, 222, 0.945)"),
                               ("win-dark", "dark", "rgba(51, 51, 51, 0.945)")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        css = engine.compose_xfce(MODS, sel, variant)
        gtk = engine.compose(MODS, sel, variant, build=False)[1]
        o = sel["taskbar"]
        palette = MODS["windows"][sel["windows"]["use"]]["palette"][variant]
        env = engine.blocks_env(o, {"left": ["today"], "center": ["start", "tasks"], "right": ["tray"]}, palette,
                                engine.by_variant(MODS["taskbar"]["blocks"].get("vars", {}), variant), variant)
        assert (int(o["apps_icon"]) + 8, env["T"] - 6, env["PLATE_R"], env["START_WITH_APPS"]) == (32, 33, 6, True)
        dock = css[css.index("/* The tile as Cinnamon's"):].split("}")[0]
        assert "padding: 0 4px;" in dock  # 24 + 4 + 4 = 32
        assert "border-width: 8px 2px 7px;" in dock  # 48 - 8 - 7 = 33; 32 + 2 + 2 + docklike's 4 = 40 a step
        assert "border-radius: 8px / 14px 14px 13px 13px;" in dock  # 6 px once the border is off each corner
        start = css[css.index("#caramos-launcher-1 #caramos-launcher-button > box {"):].split("}")[0]
        assert "margin: 8px 0 7px 4px;" in start and "padding: 0 4px;" in start and "border-radius: 6px;" in start
        assert f"@define-color caramos_bar_line {line};" in css  # Cinnamon's line over its bar, as the screen shows it
        assert "border-top: 1px" not in css[css.index("#XfcePanelWindow {"):].split("}")[0]
        assert "#caramos-cc-indicator > box > image {\n  margin: 0 5px;" in css
        assert "#caramos-cc-indicator > box > box > image {\n  margin: 0 1px;" in css
        assert "#launcher-6 button {\n  padding: 0;\n  margin-left: 7px;\n  margin-right: 7px;" in css
        own = gtk[gtk.index("/* Xfce, at the user's level"):]
        own = own[:own.index("background-color: transparent;\n}") + 33]
        assert "#XfcePanelWindow {\n  border-top-color: @caramos_bar_line;" in own
        assert "#caramos-launcher-1 #caramos-launcher-button:checked {\n  padding: 0;\n  background-color: transparent;" in own
        parts.append(own)
    assert parts[0] == parts[1] and "rgba(" not in parts[0]


def test_the_caramos_shelf_is_drawn_as_on_cinnamon_on_both():
    """Owner 20/12 ("xfce PHẢI GIỐNG CINNAMON"; Cinnamon checked against docs/design-system.md first), the CaramOS look
    on the VMs at 1280x800:
    - Xfce: the pills at the right 40 px tall, Cinnamon's 32 (their margin left out the 4 px of "Cách mép màn hình"
      above and below the shelf, in xfce4-panel's panel); the app tiles 40 x 40, Cinnamon's 40 x 34 with room for the
      mark under them, an app every 53 px, Cinnamon's 48; the khế's ring lighter than every other patch; Feedback &
      Help's pill 46 px wide, Cinnamon's 40; the status icons in 16 px boxes, Cinnamon's 20; the Control Center's
      pills 12 px apart, the others 4; all of the right side 2 px to the left of Cinnamon's, Feedback & Help 1 px to
      its right;
    - Cinnamon: the khế lit as a 52 x 48 square tab (owner 15/12: no square patch), now a 44 px circle as on Xfce; the
      time's pill 10 px from its left and 16 from its right; the pills touching (the zone's spacing did not reach
      them) where Xfce's are 4 px apart."""
    engine.PLUGIN_FEATURES.write_text("status-1\nstatus-2\nclock-1\nlauncher-1\nlauncher-2\nworkspaces-1\ncss-fallback\n")
    for pid, variant in (("caramos", "light"), ("caramos-dark", "dark")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        css = engine.compose_xfce(MODS, sel, variant)
        right = css[css.index("/* ===== right_split: groups ===== */"):]
        assert "  margin: 12px 2px;\n  padding: 0 10px;" in right  # (56 - 32) / 2: the panel is the shelf and 4 + 4
        assert "#caramos-cc-indicator .caramos-cc-chunk .caramos-cc-panel-icon {\n  margin: 0 2px;" in right
        # Feedback & Help 1228-1268 and the Control Center's pills ending 1224 on both at 1280 px (seen on the VMs)
        assert "#launcher-6 button {\n  border-style: solid;\n  border-color: transparent;\n  border-width: 0 4px 0 2px;" in right
        assert "> box > .caramos-cc-chunk:last-child {\n  margin-right: 0;" in right
        dock = css[css.index('/* "Kệ liền": the tile behind an app'):].split("}")[0]
        assert "padding: 0 4px;" in dock and "border-width: 11px 2px 12px;" in dock  # 56 - 11 - 12 = 33, 4 + 4 of float
        assert "border-radius: 14px / 23px 23px 24px 24px;" in dock  # 12 px once the border is off each corner
        hover = css[css.index("#docklike-plugin button:hover {"):].split("}")[0].split("background-color: ")[1]
        ring = css[css.index("#caramos-launcher-1 button:checked image {"):].split("}")[0]
        assert f"box-shadow: 0 0 0 6px {hover.strip().rstrip(';')};" in ring  # the apps' colour, not a lighter one
        cin = engine.compose(MODS, sel, variant, build=False)[0]
        start = cin[cin.index(".applet-box.menu-cinnamon-org-applet {\n  margin: 2px"):].split("}")[0]
        assert "margin: 2px 4px;" in start and "padding: 0 4px;" in start and "border-radius: 999px;" in start
        assert "#caramos-cc-indicator > box > .caramos-cc-chunk + .caramos-cc-chunk {\n  margin-left: -6px;" in right
        assert ".caramos-cc-chunk .caramos-cc-panel-time {\n  padding-right: 0;" in cin
        assert ".panelRight .applet-box.caramos-pill {\n  margin: 8px 2px;" in cin  # 4 px between any two pills
    win = engine.resolve(MODS, engine.load_preset("win-light")["modules"], "light")
    assert "margin: 2px 4px;\n  padding: 0 4px;  /* the khế" not in engine.compose(MODS, win, "light", build=False)[0]
    # The lunar date of "Đồng hồ ở giữa thanh" (caramos-clock) 62 % as everywhere else (Cinnamon's Pango alpha, the
    # Control Center's date pill); it was 0.7.
    for f in ("taskbar/shelf", "taskbar/bar", "taskbar/islands", "topbar/menubar"):
        text = (pathlib.Path(engine.__file__).parent / "modules" / f / "xfce.css").read_text()
        rule = text[text.index("#caramos-clock-240 .caramos-cc-clock-lunar {"):].split("}")[0]
        assert "opacity: 0.62;" in rule, f


def test_the_hyprland_islands_are_drawn_as_on_cinnamon():
    """QA 20/12 ("xfce PHẢI GIỐNG CINNAMON"), the Hyprland look, measured on both VMs at 1280 x 800:
    - Cinnamon: the Control Center's and Feedback & Help's pills fully round beside the tray's 10 px corners, the tray's
      icons round until pointed at; 8 px between the tray and the Control Center (its own time, hidden by CSS only,
      still took the pills' spacing); the clock lit over its island's whole height, 42 px beside the tray's 30;
    - Xfce: the islands CaramOS's cream, not the look's #eff1f5; the pills fully round, 32 px tall and 2 px low; the
      clock's island 134 px and round, lit whole; no island round the workspaces, the dots 8 px and dark, not "Chấm
      to"'s 16 px with the one in use a 28 px pill in the mark colour; Feedback & Help 47 px at the screen's edge, its
      icon at the left; empty workspaces half as dark as on Cinnamon.
    Now the same on both: each island where Cinnamon's is, every lit patch 30 px with 10 px corners."""
    import apply
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\nstatus-2\nclock-2\n")
    for v, island, mark in (("light", "239, 241, 245", "#7287fd"), ("dark", "30, 30, 46", "#b4befe")):
        sel = engine.resolve(MODS, engine.load_preset(f"hypr-{v}")["modules"], v)
        cin = engine.compose(MODS, sel, v, build=False)
        # Cinnamon: every pill as round as the tray's block, the clock lit as the tray's items
        assert "border-radius: 999px" not in engine.right_split_css(MODS, sel, v)
        assert engine.right_split_css(MODS, sel, v).count("border-radius: 10px;") == 2
        mid = cin[0].split(".panel-bottom .panelCenter .applet-box.calendar-cinnamon-org-applet {")[1].split("}")[0]
        assert "margin: 6px 2px;" in mid and "padding: 0 8px;" in mid
        look = engine.build_look(MODS, sel, v, {"menu": {}, "pins": [], "calendar": {}, "gs": {}}, None)
        assert look["cc-status"]["notime"] is True
        # Xfce: the islands' colour the look's, each island and pill where Cinnamon's is
        css = engine.compose_xfce(MODS, sel, v)
        assert f"@define-color caramos_island rgba({island}, 1);" in css
        clock = css.split("#caramos-clock-240 #clock-button {")[1].split("}")[0]
        assert "margin: 0px 0 6px;" in clock and "padding: 0 4px;" in clock and "border-radius: 10px;" in clock
        lit = css.split("#caramos-clock-240 #clock-button > box {")[1].split("}")[0]
        assert "margin: 6px 2px;" in lit and "border-radius: 10px;" in lit
        assert "#caramos-clock-240 #clock-button:hover > box," in css
        ws = css.split("#caramos-workspaces > box {")[1].split("}")[0]
        assert "margin: 0px 0 6px 6px;" in ws and "padding: 0 10px;" in ws and "border-radius: 10px;" in ws
        dot = css.split("#caramos-workspaces.caramos-ws-dots .caramos-ws:checked .caramos-ws-mark {")[1].split("}")[0]
        assert "min-width: 28px;" in dot and f"background-color: {mark};" in dot
        pills = css.split("#launcher-6 button,\n#systray-3 button {")[1].split("}")[0]
        assert "margin: 6px 2px 12px;" in pills and "border-radius: 10px;" in pills
        help_ = css.split("Feedback & Help 40 px, 18 px from the screen's edge")[1]
        assert "margin: 6px 18px 12px 4px;" in help_.split("}")[0] and "margin: 0 7px;" in help_.split("}")[1]
        # the dots 8 px apart: the plugin's padding is at the application's priority, under the person's gtk.css
        assert "#caramos-workspaces .caramos-ws {\n  padding: 0 4px;\n}" in cin[1]
    # the Control Center's copy: its own time hidden, no empty pill for it
    js = (LOOK / "apply.py").read_text(encoding="utf-8")
    assert "if (s.notime && this._caramosTime) off(this._caramosTime);" in js
    assert "if (this._caramosTime && this._caramosTime.visible) wrap([this._caramosTime], 'time');" in js
    # any other look: the pills as before
    sel = engine.resolve(MODS, {**engine.load_preset("caramos")["modules"]}, "light")
    assert engine.island_geometry(MODS, sel, "light", engine.xfce_layout(MODS, sel, None, [])) == {}


def blocks_apart(preset, variant, **taskbar):
    """A preset's look with its taskbar's options changed, resolved."""
    chosen = json.loads(json.dumps(engine.load_preset(preset)["modules"]))
    chosen["taskbar"].update(taskbar)
    return engine.resolve(MODS, chosen, variant)


def last_rule(css, selector):
    """The body of the last rule in css for that selector."""
    return css.split(selector + " {\n")[-1].split("}")[0]


def test_each_block_apart_has_its_own_island_on_xfce():
    """G6 (owner 21/12): Xfce drew the blocks apart ("Tách rời") with one look for every island, the apps' block's or
    the first block's with a colour (style_from_blocks): Start's, the apps' and the tray's own colour, "Độ trong
    suốt", "Bo góc" and "Viền" did nothing there, or changed the others. Now each zone's island in its first block's
    look, as Cinnamon's block.css draws it (blocks_zones), each plugin of the zone a piece of it."""
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\nstatus-2\nclock-2\nstart-hidden-1\nfeedback-1\n")
    sel = blocks_apart("hypr-light", "light", tasks=True, apps_color="#cdd6f4", apps_transparency=20,
                       apps_radius="pill", apps_border="hairline", tray_color="#f5a3c7", tray_radius=4,
                       tray_border="accent", tray_split="one", tray_clock="here")
    sel["start-button"]["button"] = "shown"
    panels = engine.xfce_layout(MODS, sel)
    css = engine.compose_xfce(MODS, sel, "light")
    accent = MODS["windows"][sel["windows"]["use"]]["palette"]["light"]["ACCENT"]
    # Start and the workspaces: one island in Start's colour, 10 px corners, from 6 px off the screen's edge (the
    # launcher's box made as wide as its button by padding: it stays centred whatever its margins)
    start = last_rule(css, "#caramos-launcher-1 #caramos-launcher-button > box")
    icon = next(p["icon"] for p in panels if 1 in p["plugins"])
    gap = (48 - icon) // 2
    assert f"padding: 0 {gap}px 0 {gap - 6}px;" in start and "margin: 0px 0px 6px 6px;" in start
    assert "border-radius: 10px 0px 0px 10px;" in start and "rgba(239, 241, 245, 1)" in start
    ws = last_rule(css, "#caramos-workspaces > box")
    assert "border-radius: 0px 10px 10px 0px;" in ws and "rgba(239, 241, 245, 1)" in ws and "margin: 0px 0px 6px 0px;" in ws
    # the apps: their own colour 20 % see-through, round, a hairline
    apps = last_rule(css, "#docklike-plugin")
    assert "rgba(205, 214, 244, 0.8)" in apps and "border-radius: 21px 21px 21px 21px;" in apps
    assert "inset 1px 0 rgba(0, 0, 0, 0.08)" in apps
    # the tray: its pieces in pink, 4 px corners at its two ends, the accent's line
    tray, cc, help_ = (last_rule(css, s) for s in ("#systray-3 > box", "#caramos-control-center", "#caramos-feedback-6 button"))
    assert all("rgba(245, 163, 199, 1)" in x for x in (tray, cc, help_))
    assert "border-radius: 4px 0px 0px 4px;" in tray and "border-radius: 0px 4px 4px 0px;" in help_
    assert f"inset 1px 0 {accent}" in tray and f"inset -1px 0 {accent}" in help_ and f"inset 1px 0 {accent}" not in cc
    assert "margin: 0px 6px 6px 0px;" in help_  # 6 px off the screen's edge, as Cinnamon's panel padding
    # the tray's icons in the middle of the island, lit 4 px off its edges as Cinnamon's TRAY_MARGIN
    assert "margin-top: 4px;\n  margin-bottom: 10px;" in last_rule(css, "#systray-3 button")
    # no colour: no island (the apps' block of the Hyprland look)
    sel2 = blocks_apart("hypr-light", "light", tasks=True, tray_split="one", tray_clock="here")
    assert "background-color: transparent;" in last_rule(engine.compose_xfce(MODS, sel2, "light"), "#docklike-plugin")


def test_the_pills_of_blocks_apart_take_the_trays_colour():
    """G6: "Nền bo tròn ở góc phải" of blocks apart in the tray's own colour and "Độ trong suốt", as on Cinnamon
    (pill_tones of the taskbar in blocks), not the first block's (Start's in the Hyprland look); no island round them."""
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\nstatus-2\nclock-2\nstart-hidden-1\nfeedback-1\n")
    sel = blocks_apart("hypr-light", "light", tray_color="#f5a3c7", tray_transparency=0)
    css = engine.compose_xfce(MODS, sel, "light")
    right = css.split("/* ===== right_split")[1].split("engine.xfce_block_islands")[0]
    assert "background-color: rgba(245, 163, 199, 1);" in right and "rgba(239, 241, 245, 1)" not in right
    assert "#systray-3 > box {\n  margin" not in css.split("engine.xfce_block_islands")[-1]
    assert "rgba(245, 163, 199, 1)" in last_rule(css, "#caramos-clock-240 #clock-button:checked")  # the clock: the tray's block


def test_the_presets_look_on_xfce_as_before_blocks_apart():
    """G6: only the Hyprland looks are blocks apart drawn by xfce_block_islands; their islands as before (one colour,
    10 px corners, where Cinnamon's are). Every other preset's Xfce CSS has none of it."""
    engine.PLUGIN_FEATURES.write_text("workspaces-1\ncss-fallback\nstatus-2\nclock-2\nstart-hidden-1\nfeedback-1\n")
    for pid in ("caramos", "caramos-dark", "win-light", "win-dark", "mac-light", "mac-dark", "unity-light",
                "unity-dark"):
        for v in ("light", "dark"):
            sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], v)
            assert engine.xfce_block_islands(MODS, sel, v, engine.xfce_layout(MODS, sel)) == "", (pid, v)
    for v, island in (("light", "239, 241, 245"), ("dark", "30, 30, 46")):
        sel = engine.resolve(MODS, engine.load_preset(f"hypr-{v}")["modules"], v)
        css = engine.xfce_block_islands(MODS, sel, v, engine.xfce_layout(MODS, sel))
        ws, clock = last_rule(css, "#caramos-workspaces > box"), last_rule(css, "#caramos-clock-240 #clock-button:checked")
        assert "margin: 0px 0px 6px 6px;" in ws and "padding: 0 10px 0 10px;" in ws
        assert "margin: 0px 0px 6px 0px;" in clock and "padding: 0 4px 0 4px;" in clock
        assert all(f"rgba({island}, 1)" in x and "border-radius: 10px 10px 10px 10px;" in x for x in (ws, clock))
        assert "#systray-3" not in css  # the tray in pills: no island


def test_the_top_bar_is_drawn_as_on_cinnamon():
    """QA 20/12 ("xfce PHẢI GIỐNG CINNAMON"), the macOS and Unity looks' top bar, measured on both VMs at 1280 x 800:
    - Cinnamon, Unity: every patch 20 px at 6-26, cut off at the bar's bottom: CaramOS's own theme (its windows) puts
      its islands' 4 px margins on the bar's zones; the macOS look's are 22 px at 2-24. The tray's icons lit in that
      theme's round white pills, the Control Center and the clock in the palette's hover colour, black 5 %, unseen on
      the dark bar: now the bar's text colour at 10 %, 6 px corners, as on Xfce;
    - Xfce: the Control Center and the clock lit a faint 70 x 26 px square round their 22 px patch (the base theme's
      patch on the whole button); the Start button a 16 px circle (caramos-launcher's own, at the application's
      priority) where Cinnamon lights 34 x 22 px; Feedback & Help 22 px, 3 px from the screen's edge, Cinnamon's 34 px
      8 px from it.
    Now as on Cinnamon."""
    engine.PLUGIN_FEATURES.write_text("css-fallback\nstatus-2\nclock-2\nlauncher-2\n")
    for pid in ("mac-light", "unity-light"):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        cin, gtk = engine.compose(MODS, sel, "light", build=False)[:2]
        zones = cin.split(".panel-top .panelRight {\n  margin: 0;\n  padding: 0;\n}")
        assert len(zones) == 2, pid
        lit = cin.split(".panel-top .panelRight > .systray .applet-box:checked {")[1].split("}")[0]
        fg = engine.derived(MODS["topbar"]["menubar"], sel["topbar"])["fg"]
        assert f"background-color: {engine.Expr.rgba(fg, 0.1)};" in lit and "border-radius: 6px;" in lit
        css = engine.compose_xfce(MODS, sel, "light")
        hover = css.split("#clock-button:checked {\n  background-color: transparent;")
        assert len(hover) == 2 and "#caramos-cc-indicator:hover," in hover[0].split("/*")[-1]
        help_ = css.split("#launcher-6 button {\n  padding: 0 1px;\n  margin-left: 1px;\n  margin-right: 8px;\n}")
        assert len(help_) == 2 and help_[1].startswith("\n#launcher-6 button image {\n  margin: 0 8px;")
        start = "#caramos-launcher-1 #caramos-launcher-button > box {\n  margin: 2px 1px 2px 9px;\n  padding: 0 9px;"
        if pid == "mac-light":  # the Start button on the top bar: the box lit, the plugin's patch off at the user's level
            assert start in css and "#caramos-launcher-1 #caramos-launcher-button:hover > box," in css
            assert "#caramos-launcher-1 #caramos-launcher-button:checked {\n  padding: 0;\n  background-color: transparent;" in gtk
        else:  # Unity's Start is on the left bar, with the apps: its reset is taskbar/blocks/gtk.css's
            assert gtk.count("#caramos-launcher-1 #caramos-launcher-button:checked {") == 1


def test_the_middle_group_is_in_the_middle_of_the_screen():
    """QA 20/12, round 2, the Windows look at 1280 x 800: the Start button and the apps lit from 522 to 754 px on
    Cinnamon (2 px left of the screen's middle) and from 528 to 760 px on Xfce (4 px right of it). Each app's button
    has (gap - 8) / 2 px round its tile, the Start button had none before it on Cinnamon; on Xfce the Start button is
    a square as high as the panel with its tile in its middle, 10 px of room before the tile and 2 px after the last
    app's. Now as much room before the first tile as after the last one, on both (acceptance B24)."""
    for pid in ("win-light", "win-dark"):
        p = engine.load_preset(pid)
        for gap in (16, 24, 8):
            sel = engine.resolve(MODS, {**p["modules"], "taskbar": {**p["modules"]["taskbar"], "apps_gap": gap}},
                                 p["variant"])
            cin = engine.compose(MODS, sel, p["variant"], build=False)[0]
            start = cin.split(".applet-box.menu-cinnamon-org-applet {\n  margin: ")[1].split(";")[0].split()
            assert int(start[3].removesuffix("px")) == (gap - 8) // 2, (pid, gap)  # before it, as after the last tile
            xcss = engine.compose_xfce(MODS, sel, p["variant"])
            box = xcss.split("#caramos-launcher-1 #caramos-launcher-button > box {\n")[1].split("}")[0]
            ml = int(re.search(r"margin: \S+ \S+ \S+ (\d+)px;", box).group(1))
            tile = int(p["modules"]["taskbar"]["apps_icon"]) + 8
            side = max(0, (gap - 12) // 2)  # the apps' buttons' see-through sides round their tiles
            after = int(re.search(r"#docklike-plugin \{\n  margin-right: (\d+)px;", xcss).group(1))
            before = (48 - tile - ml) // 2 + ml  # the Start button: 48 px, its box and margin in its middle
            assert before == side + after, (pid, gap, before, side, after)


def test_the_unity_launcher_is_drawn_as_on_cinnamon():
    """QA 20/12 ("xfce PHẢI GIỐNG CINNAMON"), the Unity look's left bar at 1280 x 800 on both VMs. Xfce had: flat
    tiles without Cinnamon's glass rim, 60 px from one to the next (58 on Cinnamon); a 32 px khế lit in a round patch
    (48 px and 63 x 54 px on Cinnamon); the trash at the bottom of the screen, no line before it (after the apps on
    Cinnamon). Cinnamon itself lit the Start button and the trash in black 6 % on the dark bar of the light look.
    Now the tiles are the same drawings, at the same places; measured 0 px apart on the two VMs. Round 2: the Start
    button and the trash lit 63 px wide from the screen's edge (B6), 6 and 14 px round beside the tiles' 11 (B1, B3),
    on both: now in the tile's shape, 54 x 54 px, 5 px off the edge."""
    for pid in ("unity-light", "unity-dark"):
        variant = engine.load_preset(pid)["variant"]
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
        cin = engine.compose(MODS, sel, variant, build=False)[0]
        hover = cin.split(".panel-left .systray .applet-box:checked {\n  background-color: ")[1].split(";")[0]
        assert hover == "rgba(255, 255, 255, 0.08)", pid  # on the dark bar in both looks
        panels = engine.xfce_layout(MODS, engine.legacy_sel(MODS, sel, variant), None, engine.xfce_trays(MODS, sel))
        bar = next(p for p in panels if p["slot"] == "taskbar")
        assert bar["plugins"] == [1, engine.XFCE_ITEMS["tasks"], engine.XFCE_TRASH], pid  # no separator: trash next
        css = engine.compose_xfce(MODS, sel, variant)
        unity = css[css.index("===== taskbar: unity"):]
        for state, svg in (("", "n"), (":hover", "h"), (".open_group", "r"), (".open_group:hover", "rh"),
                           (".active_group", "f"), (".active_group:hover", "fh")):
            rule = unity.split(f"#docklike-plugin button{state} {{")[1].split("}")[0]
            assert f'/{svg}.svg")' in rule, (pid, state)
        # 64 px panel: docklike's 6 px between buttons taken off, 58 px a button as Cinnamon's (48 + 10)
        assert "margin: -3px 0 -3px;\n  padding: 6px 0 4px 2px;" in unity
        assert "background-size: 64px 58px;" in unity
        assert "padding-top: 5px;\n  padding-bottom: 14px;" in unity  # the line 10 px below the last button
        assert "#launcher-230 button {\n  margin: 17px 5px 0 5px;\n  border: 2px solid transparent;\n  border-radius: 11px;" in unity
        assert "#caramos-launcher-1 #caramos-launcher-button > box {\n  margin: 4px 5px 6px 5px;" in unity
        assert "padding: 3px 3px 3px 3px;\n  border-radius: 11px;" in unity  # 54 x 54 round the 48 px khế
        tile = ("margin-left: 5px;\n  margin-right: 4px;\n  padding: 3px 0;\n  border-radius: 11px;",
                "margin: 2px 4px 2px 5px;\n  padding: 3px 0;\n  border-radius: 11px;")
        assert all(t in cin for t in tile), pid  # Cinnamon: the Start button's applet and the trash's launcher
        assert "background-color: rgba(255, 255, 255, 0.08);" in unity.split("#caramos-launcher-1 #caramos-launcher-button:checked > box {")[1]
        assert "-gtk-icon-transform: scale(1);" in css  # the khế 48 px, as the apps
        dock = engine.xfce_marks(MODS["taskbar"]["unity"], {})
        assert dock == {"indicator": "none", "inactive_indicator": "none"}  # the arrows are in the drawings


def test_the_calendars_today_is_the_looks_accent_on_both_editions():
    """Lead's re-check (20/12, docs/acceptance.md C5 "hôm nay tô màu nhấn"): today in the calendar was a faint grey
    square on Cinnamon in Unity (Cinnamon-Delight has no filled today) and the Control Center's own accent on Xfce
    (#f59f22 in Unity, #3584e4 in Windows), each look's theme on Cinnamon. Both editions: the look's accent, the
    look's text on it; the Control Center's "Màu nhấn" colours the rest of its card."""
    for preset in ("caramos", "caramos-dark", "unity-light", "unity-dark", "win-light", "win-dark", "mac-light",
                   "hypr-dark"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        variant = "dark" if preset.endswith("dark") else "light"
        css = engine.compose(MODS, sel, variant)[0]
        xfce = engine.compose(MODS, sel, variant)[1]  # the user's gtk.css: over the plugin's own CSS
        today = css.split(".calendar-today,\n", 1)[1].split("}", 1)[0]
        accent = today.split("background-color: ", 1)[1].split(";", 1)[0]
        text = today.split(" color: ", 1)[1].split(";", 1)[0]
        assert accent.startswith("#") and text.startswith("#"), preset
        day = xfce.split(".caramos-cc-cal-today,\n.caramos-cc-cal-today:hover {", 1)[1].split("}", 1)[0]
        assert f"background-color: {accent};" in day, preset
        words = xfce.split(".caramos-cc-cal-today .caramos-cc-cal-day-lunar {", 1)[1].split("}", 1)[0]
        assert f"color: {text};" in words, preset


def at(css, selector):
    """Where the first rule whose selector list starts with `selector` begins (Cinnamon's rules under .caramos-look)."""
    found = [i for i in (css.find("\n" + selector), css.find("\n.caramos-look " + selector)) if i >= 0]
    assert found, selector
    return min(found)


def rule(css, selector):
    """The declarations of that rule."""
    return css[at(css, selector):].split("{", 1)[1].split("}", 1)[0]


def test_the_calendar_is_laid_out_alike_on_both_editions():
    """Lead's re-check (20/12, "xfce PHẢI GIỐNG CINNAMON"): Xfce's calendar was 296 px wide with 38 px days and a
    12 px radius today, Cinnamon's 260 px with 28 px round days; Xfce's numbers were all semi-bold and its header black,
    a line over "Cài đặt Ngày và Giờ"; Cinnamon-Delight (Unity) had square days. Measured alike after (260 px, today
    28 x 37, every row at the same place from the card's top, the footer 19 px in): the rules that make it so."""
    for preset in ("caramos", "caramos-dark", "unity-light", "unity-dark", "win-light", "win-dark", "mac-light",
                   "hypr-dark"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        variant = "dark" if preset.endswith("dark") else "light"
        css, xfce = engine.compose(MODS, sel, variant)[:2]
        day = rule(css, ".calendar-day-base {")
        for want in ("min-width: 28px;", "margin: 2px;", "padding: 0;", "border-radius: 9999px;"):
            assert want in day, (preset, want)
        cell = rule(xfce, ".caramos-cc-cal-day {")
        for want in ("min-width: 28px;", "min-height: 37px;", "margin: 2px;", "padding: 0;",
                     "border-radius: 9999px;", "font-weight: normal;"):
            assert want in cell, (preset, want)
        card = rule(xfce, ".caramos-cc-calendar {")
        assert "min-width: 0;" in card and "padding-left: 17px;" in card and "padding-right: 17px;" in card, preset
        # The same colours: weekdays in the secondary colour, weekends in the text colour and bold, other months 32 %.
        weekday = rule(css, ".calendar-day {")
        weekend = rule(css, ".calendar-nonwork-day {")
        sub = weekday.split("color: ", 1)[1].split(";", 1)[0]
        ink = weekend.split("color: ", 1)[1].split(";", 1)[0]
        assert "font-weight: normal;" in weekday and "font-weight: bold;" in weekend, preset
        assert f"color: {sub};" in rule(xfce, ".caramos-cc-cal-day-number {"), preset
        assert f"color: {ink};" in rule(xfce, ".caramos-cc-cal-weekend .caramos-cc-cal-day-number {"), preset
        dim = "rgba(255, 255, 255, 0.32)" if variant == "dark" else "rgba(0, 0, 0, 0.32)"
        assert f"color: {dim};" in rule(css, ".calendar-other-month-day {"), preset
        assert f"color: {dim};" in rule(xfce, ".caramos-cc-cal-other-month .caramos-cc-cal-day-number {"), preset
        # Today last, over the weekend's and the other months' colours, on both.
        assert at(css, ".calendar-today,\n") > at(css, ".calendar-other-month-day {"), preset
        assert at(xfce, ".caramos-cc-cal-today,\n") > at(xfce, ".caramos-cc-cal-other-month "), preset
        # The rows: the days of the week 24 px under the month, the footer 51 px under the last week, no line over it,
        # in every look on Cinnamon too (each look's menus drew the separator: 38 px of space, or a line).
        assert "height: 0;" in rule(css, ".calendar-background .popup-separator-menu-item {"), preset
        assert "padding: 10px 0;" in rule(css, ".calendar-background .popup-menu-item StLabel {"), preset
        assert "padding: 0 0 12px 0;" in rule(xfce, ".caramos-cc-cal-heading {"), preset
        assert "margin-top: -3px;" in rule(xfce, ".caramos-cc-cal-heading {"), preset
        line = rule(xfce, ".caramos-cc-calendar .caramos-cc-expand-separator {")
        assert "margin: 0;" in line and "opacity: 0;" in line, preset
        foot = rule(xfce, ".caramos-cc-calendar .caramos-cc-cal-footer {")
        assert "margin: -3px -11px 0 -11px;" in foot and "padding: 10px 13px;" in foot, preset
        # Under the pointer as a line of Cinnamon's menus (engine.SOFT_HOVER: a soft glow, 10 px round), not the
        # plugin's pill.
        assert "border-radius: 10px;" in foot and "border-radius: 10px;" in engine.SOFT_HOVER, preset
        glow = rule(xfce, ".caramos-cc-calendar .caramos-cc-cal-footer:hover {")
        assert f"background-color: {engine.GLOW[variant]};" in glow, preset
    # As round as the Control Center beside it (24 px in the CaramOS and Hyprland looks), as on Xfce, where the calendar
    # is a page of the Control Center's card.
    for preset in ("caramos", "hypr-dark"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        css = engine.compose(MODS, sel, "light")[0]
        assert "border-radius: 24px;" in rule(css, ".menu.calendar-background .popup-menu-content {"), preset


def test_the_calendar_of_the_macos_and_unity_looks_is_alike_on_both_editions():
    """Lead's re-check, round 2 (20/12): in the macOS look Cinnamon's calendar was 296 px wide (the theme's .calendar
    padding 1.75em and its menu's 6 px) with a line over "Cài đặt Ngày và Giờ" (the theme draws it as the separator's
    border), in the Unity look 269 px (Cinnamon-Delight's .calendar-main-box margin .8em) with thin arrows. On Xfce the
    calendar is a page of the Control Center's card, the plugin's grey card 28 px round in both looks. The same months
    now: the reference theme's spacing in every look (caramos-light: main box 0 6px, calendar 6px 12px), the separator
    with no border, and on Xfce the card as the look's menu on Cinnamon (macOS: #f5f5f5, 12 px round, a 1 px edge;
    Unity: Cinnamon-Delight's lilac menu, 12 px round)."""
    for preset in ("caramos", "win-light", "mac-light", "mac-dark", "unity-light", "unity-dark"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        variant = "dark" if preset.endswith("dark") else "light"
        css, xfce = engine.compose(MODS, sel, variant)[:2]
        assert "margin: 0 6px;" in rule(css, ".calendar-main-box {"), preset
        assert "padding: 6px 12px;" in rule(css, ".calendar {"), preset
        assert "border: none;" in rule(css, ".calendar-background .popup-separator-menu-item {"), preset
        day = rule(css, ".calendar-day-base {")
        assert "width: 28px;" in day and "height: 28px;" in day, preset  # Cinnamon-Delight: 2.2em
        heading = rule(css, ".calendar-day-heading {")
        assert "font-size: 1em;" in heading and "margin" not in heading, preset  # Cinnamon-Delight: 1.05em; the gap:
        # .calendar-day-base's margin (2 px) since #328, every theme's 1em off; a 1em here put the days 11 px lower.
        assert "padding: 2px;" in rule(css, ".calendar-month-label {"), preset  # Cinnamon-Delight: 8px 0
        assert "margin: 6px 0;" in rule(css, ".calendar-today-home-button-enabled {"), preset
        if preset.startswith("mac"):
            # The theme's frame is the menu's border-image, its edge on the content's: 1 px in, as the other looks.
            content = rule(css, ".menu.calendar-background .popup-menu-content {")
            assert "padding-left: 1px;" in content and "padding-right: 1px;" in content, preset
            card = rule(xfce, ".dark .caramos-cc-card {")
            assert "border-radius: 12px;" in card, preset
            assert ("#f5f5f5" if variant == "light" else "background-color:") in card, preset
        if preset.startswith("unity"):
            content = rule(css, ".menu.calendar-background .popup-menu-content {")
            assert "padding-top: 7px;" in content and "padding-bottom: 6px;" in content, preset
            card = rule(xfce, ".dark .caramos-cc-card.caramos-cc-calendar {")
            assert "border-radius: 12px;" in card and "border: 1px solid" in card, preset
            back = rule(css, ".calendar-change-month-back {")
            assert 'url("file://' in back and "arrow-left.svg" in back, preset


def css_rule(css, selector):
    """The declarations of the first rule whose selector list ends with `selector` (Cinnamon's carry `.caramos-look `
    in front), "" when there is none."""
    import re
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        if any(s.strip().endswith(selector) for s in m.group(1).split(",")):
            return m.group(2)
    return ""


def test_the_show_desktop_strip_is_lit_and_as_wide_on_both_editions():
    """Acceptance B15 (QA round 2, 20/12): "Hiện màn hình nền" is a thin strip at the bar's end, lit when pointed at,
    a thin line at its left. Xfce's was (an 11 px strip, lit, its line the strip's height); Cinnamon's corner bar
    showed only its own 1 px line, 23 px tall in the middle of an 8 px box, nothing lit. Now Cinnamon's lights the
    box in the tray's hover colour with the line at its left edge, as tall as the box, and Xfce's is 8 px as
    Cinnamon's (7 and the 1 px line). Cinnamon's rules must beat caramos-help's stylesheet (`.panel-bottom .panelRight >
    .applet-cornerbar-box`, padding 12px 4px 12px 3px, the line grey on hover): one class more, `.caramos-look`."""
    for preset in ("win-light", "win-dark"):
        p = engine.load_preset(preset)
        sel = engine.resolve(MODS, before_glass(preset, p["modules"]), p["variant"])
        cin, _gtk = engine.compose(MODS, sel, p["variant"], build=False)
        xf = engine.compose_xfce(MODS, sel, p["variant"])
        hover = css_rule(cin, ".panel-bottom .applet-box:hover")
        tray_hover = [d.split(":", 1)[1].strip(" ;") for d in hover.split(";") if "background-color" in d][0]
        # caramos-help's stylesheet (caramos-ota) has the same rules as .panel-bottom .panelRight > ...: these win
        box = css_rule(cin, ".caramos-look .panel-bottom .panelRight > .applet-cornerbar-box")
        assert "padding: 0 7px 0 0;" in box, preset  # the 1 px line at the box's left edge, the box's full height
        lit = css_rule(cin, ".caramos-look .panel-bottom .panelRight > .applet-cornerbar-box:hover")
        assert f"background-color: {tray_hover};" in lit, preset
        line = css_rule(cin, ".caramos-look .panel-bottom .panelRight > .applet-cornerbar-box:hover > .applet-cornerbar")
        strip_hover = css_rule(xf, "#caramos-show-desktop:hover")
        line_colour = strip_hover.split("border-left-color:", 1)[1].split(";", 1)[0].strip()
        assert f"background-color: {line_colour};" in line, preset
        assert f"background-color: {tray_hover};" in strip_hover, preset
        strip = css_rule(xf, "#caramos-show-desktop")
        assert "min-width: 7px;" in strip and "border-left: 1px solid transparent;" in strip, preset


def test_the_macos_glass_control_center_is_drawn_on_xfce():
    """Owner 20/12 (Xfce "Kiểu macOS" showed the plain card where Cinnamon shows glass blocks): the plugin lays the
    popup out as Tahoe (2.20.0, cc-tahoe: .caramos-cc-tahoe on the popup, the badge, the modules, the round buttons
    last) and the module's gtk.css draws the glass, in the colours of the Cinnamon copy (tools/build.py TAHOE)."""
    import engine
    mods = engine.load_modules()
    for variant, colours in (("light", ("#1d1d1f", "#0088ff")), ("dark", ("#ffffff", "#0088ff"))):
        preset = engine.load_preset("mac-" + variant)
        sel = engine.resolve(mods, preset["modules"], variant)
        assert sel["control-center"]["use"] == "tahoe"
        _, gtk = engine.compose(mods, sel, variant, build=False)
        for selector in (".caramos-cc-tahoe .caramos-cc-card", ".caramos-cc-tahoe .caramos-cc-tile-badge",
                         ".caramos-cc-tahoe .caramos-cc-tile-toggle", ".caramos-cc-tahoe .caramos-cc-module",
                         ".caramos-cc-tahoe .caramos-cc-round-button", ".caramos-cc-tahoe.caramos-cc-solid .caramos-cc-card"):
            assert selector in gtk, (variant, selector)
        card = gtk[gtk.index(".caramos-cc-tahoe .caramos-cc-card,"):]
        card = card[:card.index("}")]
        assert "background-color: transparent;" in card and "border: none;" in card
        for c in colours:
            assert c in gtk, (variant, c)


def test_the_macos_glass_control_center_has_cinnamons_sizes_on_xfce(xf):
    """Owner 21/12 (a crop of "Kính kiểu macOS"): on Xfce every tile's round icon sat on the tile's left edge, the
    sliders' rows were 40 px high, the popup 4 px off the screen's edge. GTK counts a border in a widget's size, St
    does not count a border picture: so Xfce's sizes are Cinnamon's (look/cc-tahoe/tahoe.css.in) less the 1 px
    border. The icons are drawn at Cinnamon's sizes by the plugin (18 and 22 px), not scaled here."""
    import re
    cin = (ROOT / "look" / "cc-tahoe" / "tahoe.css.in").read_text()

    def px(css, selector, prop):
        rule = css[css.index(selector):]
        rule = rule[rule.index("{") + 1:rule.index("}")]
        return [int(v) for v in re.search(rf"(?:^|[{{;\s]){prop}:\s*([^;]+);", rule).group(1).replace("px", "").split()]

    capsule = px(cin, ".caramos-cc-grid-row .caramos-cc-simple-tile.caramos-cc-tile-active {\n  min-height", "min-height")[0]
    inset = px(cin, ".caramos-cc-grid-row .caramos-cc-simple-tile.caramos-cc-tile-active {\n  width", "padding")[3]
    module = px(cin, "@X@ .caramos-cc-module {", "padding")
    circle = px(cin, "@X@ .caramos-cc-round-button,", "min-width")[0]
    src = (ROOT / "look" / "cc-tahoe" / "glass.py").read_text()
    glass = eval(src[src.index("VARIANTS = ") + len("VARIANTS = "):src.index("\n}\n") + 2], {"dict": dict})
    mods = engine.load_modules()
    for variant in ("light", "dark"):
        sel = engine.resolve(mods, engine.load_preset("mac-" + variant)["modules"], variant)
        _, gtk = engine.compose(mods, sel, variant, build=False)
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-tile-badge,", "min-height") == [capsule - 2]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-tile-toggle", "margin") == [0, 10, 0, inset - 1]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-module {", "padding") == [v - 1 for v in module]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-module .caramos-cc-slider-row", "min-height") == [28]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-round-button,", "min-width") == [circle - 2]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-round-button,", "min-height") == [circle - 2]
        assert px(gtk, ".caramos-cc-tahoe .caramos-cc-header", "margin-top") == [12]
        # the icons: the plugin draws them at Cinnamon's sizes (cc-icons-1); an older plugin's are scaled
        assert "-gtk-icon-transform: scale(1.125)" in gtk and "-gtk-icon-transform: scale(1.4667)" in gtk
        engine.PLUGIN_FEATURES.write_text("cc-tiles\ncc-tahoe\ncc-icons-1\n")
        _, gtk = engine.compose(mods, sel, variant, build=False)
        assert "-gtk-icon-transform" not in gtk[gtk.index(".caramos-cc-tahoe .caramos-cc-round-icon"):][:200]
        assert ".caramos-cc-tahoe .caramos-cc-tile-icon {" not in gtk
        engine.PLUGIN_FEATURES.unlink()
        # the glass: the layers of the Cinnamon copy's pictures (glass.py), not a grey of its own (dark was darker)
        g = glass[variant]
        layers = [f"rgba(255, 255, 255, {g['top']})", f"rgba(255, 255, 255, {g['bottom']})",
                  f"rgba(255, 255, 255, {g['glow']}))"]
        if "under" in g:
            layers.append(f"rgba({g['under'].replace(',', ', ')}, {g['under_a']})")
        for selector in (".caramos-cc-tahoe .caramos-cc-tile-badge,", ".caramos-cc-tahoe .caramos-cc-module {",
                         ".caramos-cc-tahoe .caramos-cc-round-button,"):
            rule = gtk[gtk.index(selector):]
            rule = rule[:rule.index("}")]
            assert all(layer in rule for layer in layers), (variant, selector, layers)
        slot = gtk[gtk.index(".caramos-cc-tahoe .caramos-cc-tile-icon-slot {"):]
        assert "background-clip: border-box;" in slot[:slot.index("}")]  # the blue badge is 36 px wide, as St


def test_the_quick_settings_icons_are_drawn_at_20_px_by_the_plugin_on_xfce(xf):
    """cc-icons-1: the plugin draws the quick settings' tile icons at Cinnamon's 20 px (quick/style.css), in the middle
    of their slot; the look scales them only for an older plugin (16 px, at the slot's left)."""
    mods = engine.load_modules()
    sel = engine.resolve(mods, engine.load_preset("caramos")["modules"], "light")
    assert sel["control-center"]["use"] == "quick"
    _, gtk = engine.compose(mods, sel, "light", build=False)
    assert "-gtk-icon-transform: scale(1.25);\n  margin-left: 3px;" in gtk
    engine.PLUGIN_FEATURES.write_text("cc-tiles\ncc-icons-1\n")
    _, gtk = engine.compose(mods, sel, "light", build=False)
    assert "scale(1.25)" not in gtk
    tile = gtk[gtk.index(".caramos-cc-card .caramos-cc-simple-tile {\n  padding"):]
    assert "padding: 0 8px 0 10px;" in tile[:tile.index("}")]  # Cinnamon's slot 10 px in


def test_the_launcher_has_the_moon_of_its_power_menu(xf):
    """caramos-launcher shows "Ngủ" with ~/.local/share/caramos/look/ws-sleep-symbolic.svg, as launcher.js does; until
    24/12 only Cinnamon's Start copies put it there, and Xfce showed another moon."""
    moon = apply.STATE / "ws-sleep-symbolic.svg"
    xfce.write_launcher({}, "whiskermenu")
    assert not moon.exists()
    xfce.write_launcher({}, xfce.LAUNCHER)
    assert moon.read_bytes() == (LOOK / "ws-sleep-symbolic.svg").read_bytes()


def test_the_star_fruit_turns_on_xfce_with_start_spin_1(xf):
    """"Khế động" on Xfce once xfce4-caramos-plugin has start-spin-1 (owner 20/12: it never turned there):
    caramos-launcher's button-spin, the plugin turns the star fruit as the Cinnamon extension does. Whisker cannot:
    nothing written for it; another logo: unset."""
    def look(pid, icon):
        modules = json.loads(json.dumps(engine.load_preset(pid)["modules"]))
        modules["start-button"]["icon"] = icon
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    assert "start-spin" not in look("caramos", "khe-spin")
    engine.PLUGIN_FEATURES.write_text("launcher-1\nlaunchpad-1\nstart-spin-1\n")
    assert look("caramos", "khe-spin")["start-spin"] is True
    assert "start-spin" not in look("caramos", "khe-color")
    assert look("caramos", "caramos")["start-spin"] is True  # the launcher's own logo is CaramOS's star fruit
    at = "/plugins/plugin-1"
    xfce.write_start_spin(True, xfce.LAUNCHER)
    assert str(xf.own[("xfce4-panel", f"{at}/button-spin")]).lower() == "true"
    xfce.write_start_spin(True, "whiskermenu")
    assert ("xfce4-panel", f"{at}/button-spin") not in xf.own
    xfce.write_start_spin(True, xfce.LAUNCHER)
    xfce.write_start_spin(None, xfce.LAUNCHER)
    assert ("xfce4-panel", f"{at}/button-spin") not in xf.own
    assert "start-spin-1" in engine.XFCE_FEATURES


def test_the_control_center_button_stays_lit_while_its_popup_is_open_on_xfce():
    """Cinnamon lights the Control Center's applet while its menu is open; the plugin keeps its button :checked then
    (CaramOS #271), and every bar that lights it when pointed at lights it the same while it is open (owner 21/12: Xfce
    must look like Cinnamon; seen on the Windows and macOS looks: nothing lit while the popup was open)."""
    engine.PLUGIN_FEATURES.write_text("css-fallback\nstatus-2\nclock-2\nlauncher-2\n")
    seen = 0
    for pid in sorted(p.stem for p in (ROOT / "look/presets").glob("*.json")):
        for variant in ("light", "dark"):
            sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
            css = engine.compose_xfce(MODS, sel, variant)
            for rule in re.findall(r"((?:[^{}]*,\n)*#caramos-cc-indicator:hover > box,\n[^{}]*)\{", css):
                seen += 1
                assert "#caramos-cc-indicator:checked > box" in rule, (pid, variant, rule)
                # and nothing over the whole button: the base theme's button:checked painted the bar's whole height
                # round the patch (the Windows look, 21/12)
                whole = re.findall(r"(?:^|\n)((?:[^{}\n]*,\n)*#caramos-cc-indicator:checked(?:,\n[^{}]*)?) \{([^}]*)\}", css)
                assert any("background-color: transparent;" in body and "background-image: none;" in body
                           for _, body in whole), (pid, variant)
    assert seen >= 4


def test_no_icon_on_the_bars_lights_up_when_pointed_at_on_xfce():
    """Cinnamon draws an applet's icon as it is when pointed at; the GTK theme under the look's layer makes a button's
    icon brighter then (button:hover { -gtk-icon-effect: highlight }): on Xfce the Unity launcher's apps and the
    other bars' buttons lit up (21/12, the calculator's white went from 222 to 247). Every look turns it off for the
    panel's own buttons and for the plugins in a window of their own (docklike)."""
    for pid in sorted(p.stem for p in (ROOT / "look/presets").glob("*.json")):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        css = engine.compose_xfce(MODS, sel, "light")
        rules = re.findall(r"((?:[^{}\n]*,\n)*[^{}\n]*) \{([^}]*)\}", css)
        off = [sel_ for sel_, body in rules if "-gtk-icon-effect: none;" in body]
        for state in ("hover", "active", "checked"):
            for scope in (".xfce4-panel", "#XfcePanelWindowWrapper"):
                assert any(f"{scope} button:{state}" in s for s in off), (pid, scope, state)


def test_the_app_name_is_a_patch_as_on_cinnamon_on_xfce(xf):
    """Cinnamon's app name is an applet like the others (.panel-top .applet-box): 8 px either side of the name, 9 px off
    the screen's edge when it starts the bar (.panelLeft's 8 and the patch's 1; Unity), 1 px after Start's patch
    (macOS), lit when pointed at. On Xfce its label had 6 px either side and nothing lit (21/12: Unity's name 11 px
    nearer the edge). xfce4-caramos-plugin gives the name's box :hover (an_patch_follow_pointer); the box is the patch."""
    engine.PLUGIN_FEATURES.write_text("clock-1\nappname-1\nappname-2\n")
    for pid, left in (("mac-light", 1), ("mac-dark", 1), ("unity-light", 9), ("unity-dark", 9)):
        for variant in ("light", "dark"):
            sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], variant)
            css = engine.compose_xfce(MODS, sel, variant)
            box = re.search(r"\n#caramos-appname \{([^}]*)\}", css)
            assert box, pid
            assert "padding: 0 8px;" in box.group(1) and "border-radius: 6px;" in box.group(1), (pid, box.group(1))
            assert re.search(rf"margin: \d+px 1px \d+px {left}px;", box.group(1)), (pid, box.group(1))
            assert re.search(r"\n#caramos-appname:hover \{\s*background-color: rgba\([^)]*, 0\.1\);", css), pid
            label = re.search(r"\n#caramos-appname label \{([^}]*)\}", css).group(1)
            assert "margin: 0;" in label, (pid, label)


def test_the_top_bars_left_patches_stand_2_px_apart_on_cinnamon():
    """docs/design-system.md patch.gap: 2 px between two patches (1 px each side). The theme gives Cinnamon's
    .panelLeft 4 px between its applets: on the macOS top bar Start's patch and the app name's stood 6 px apart, 2 on
    Xfce (21/12). The top bar's left zone has no spacing."""
    for pid in ("mac-light", "unity-light"):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        css = engine.compose(MODS, sel, "light", build=False)[0]
        assert re.search(r"\.panel-top #panelLeft \{\s*spacing: 0;", css), pid  # the theme's is on the id


def test_the_status_icons_xfces_packages_put_in_hicolor_give_way_to_caramos_own_under_a_pack(xf):
    """An icon pack inherits hicolor before Tela-circle (tools/packs.py INHERITS). Cinnamon's hicolor has no microphone,
    battery or volume symbols, so a pack without its own shows Tela's; xfce4-pulseaudio-plugin, xfce4-power-manager
    and xfce4-notifyd put theirs in hicolor, and Xfce showed those instead (the macOS look's Control Center, 21/12).
    Under a CaramOS pack the account's hicolor has Tela's for those names, as Cinnamon shows; gone under any other set."""
    sys_h, tela, user = xfce.SYSTEM_HICOLOR, xfce.TELA, xfce.USER_HICOLOR
    for rel in ("scalable/status/microphone-sensitivity-high-symbolic.svg", "16x16/status/battery-good-symbolic.png",
                "scalable/status/blueman-symbolic.svg"):  # Tela has no blueman: hicolor's stays
        (sys_h / rel).parent.mkdir(parents=True, exist_ok=True)
        (sys_h / rel).write_text("xfce")
    for name in ("microphone-sensitivity-high-symbolic", "battery-good-symbolic", "audio-volume-high-symbolic"):
        (tela / "symbolic" / "status").mkdir(parents=True, exist_ok=True)
        (tela / "symbolic" / "status" / f"{name}.svg").write_text("tela")
    (user / "scalable" / "status").mkdir(parents=True)
    bolt = user / "scalable" / "status" / "caramos-cc-bolt-symbolic.svg"  # the account's own: never touched
    bolt.write_text("bolt")
    own = user / "scalable" / "status" / "audio-volume-muted-symbolic.svg"  # one the account drew itself
    (sys_h / "scalable" / "status" / own.name).write_text("xfce")
    (tela / "symbolic" / "status" / own.name).write_text("tela")
    own.write_text("mine")
    xfce.status_icons_like_cinnamon("caramos-mactahoe-light")
    assert own.read_text() == "mine" and not own.is_symlink()
    mic = user / "scalable" / "status" / "microphone-sensitivity-high-symbolic.svg"
    bat = user / "16x16" / "status" / "battery-good-symbolic.svg"
    assert mic.read_text() == "tela" and bat.read_text() == "tela"
    assert not (user / "scalable" / "status" / "audio-volume-high-symbolic.svg").exists()  # not shadowed: Tela's
    assert not (user / "scalable" / "status" / "blueman-symbolic.svg").exists()
    xfce.status_icons_like_cinnamon("caramos-mactahoe-light")  # again: the same
    assert mic.read_text() == "tela"
    xfce.status_icons_like_cinnamon("Tela-circle-light")  # CaramOS's own set: Tela comes first anyway
    assert not mic.exists() and not mic.is_symlink() and not bat.is_symlink()
    assert bolt.read_text() == "bolt"


def test_the_windows_11_control_centers_track_ends_where_cinnamons_does_on_xfce():
    """xfce4-caramos-plugin 2.20.0 sets the sliders' value 4 px further from the arrow (10 px, as Cinnamon's): the
    Windows 11 track keeps its end at Cinnamon's (1162 at 1280x800, 21/12) with 4 px less padding on its right."""
    css = (LOOK / "modules" / "control-center" / "win11" / "gtk.css").read_text(encoding="utf-8")
    scale = css[css.index(".caramos-cc-card scale {"):]
    assert "padding: 0 14px 0 19px;" in scale[:scale.index("}")]


def test_the_unity_control_center_is_grey_as_on_cinnamon_and_only_its_calendar_lilac():
    """Re-check 21/12 (Unity light, 1280x800): Cinnamon's Control Center is the applet's own grey card (240,238,237,
    28 px round: its stylesheet's .menu.caramos-cc-popup ranks over Cinnamon-Delight's lilac .menu), Xfce's was lilac
    (203,191,202 over the wallpaper) and 12 px round. Only the calendar is the theme's lilac menu on Cinnamon."""
    for preset in ("unity-light", "unity-dark", "caramos-classic"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        variant = "dark" if preset.endswith("dark") else "light"
        xfce = engine.compose(MODS, sel, variant)[1]
        for match in re.finditer(r"([^{}]*)\{([^}]*)\}", xfce):
            selectors = [part.strip() for part in match.group(1).split("*/")[-1].split(",")]
            for selector in selectors:
                if selector.endswith(".caramos-cc-card"):
                    assert "background" not in match.group(2) and "border-radius" not in match.group(2), (preset,
                                                                                                         selector)


def test_the_unity_sliders_track_is_cinnamon_delights_on_xfce():
    """Re-check 21/12 (Unity light): Cinnamon's track is Cinnamon-Delight's #a39394 (163,147,148). On Xfce the look's
    GTK theme is a layer (caramos-look-a) over Cinnamon-Delight, which the plugin does not know as Delight: it drew
    its neutral rgba(0,0,0,0.16) (201,199,198 on the card)."""
    for preset in ("unity-light", "unity-dark"):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        xfce = engine.compose(MODS, sel, "dark" if preset.endswith("dark") else "light")[1]
        assert "background-color: #a39394;" in rule(xfce, ".caramos-cc-card scale trough {"), preset


def test_the_quick_settings_half_tiles_stay_in_their_column():
    """Re-check 21/12 (CaramOS look, 1280x800): a simple tile is the only child of its box, so it was :first-child and
    :last-child at once and took both -1 px margins: Dark mode ran 860-1050 where Cinnamon's runs 861-1050, Night
    Light 1059-1249 where Cinnamon's ends at 1248, the icons of the left column 1 px left."""
    sel = engine.resolve(MODS, json.loads((LOOK / "presets" / "caramos.json").read_text())["modules"], "light")
    xfce = engine.compose(MODS, sel, "light")[1]
    left = rule(xfce, ".caramos-cc-card box:first-child > .caramos-cc-simple-tile {")
    right = rule(xfce, ".caramos-cc-card box:last-child > .caramos-cc-simple-tile {")
    assert "margin-left: 0;" in left and "margin-right: -1px;" in left
    assert "margin-left: -1px;" in right and "margin-right: 0;" in right
def test_the_tahoe_sound_rows_arrow_is_in_the_text_colour_as_on_cinnamon():
    """Re-check 21/12 (macOS light, 1280x800): the arrow of the Sound row's round button is #1d1d1f on Cinnamon
    (tahoe.css.in: .caramos-cc-audio-disclosure-icon, @FG@; darkest pixel 30), the plugin's grey arrow colour on Xfce
    (darkest pixel 102)."""
    for preset, colour in (("mac-light", "#1d1d1f"), ("mac-dark", "#ffffff")):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        xfce = engine.compose(MODS, sel, "dark" if preset.endswith("dark") else "light")[1]
        arrow = rule(xfce, ".caramos-cc-tahoe .caramos-cc-module .caramos-cc-audio-disclosure .caramos-cc-arrow-icon {")
        assert f"color: {colour};" in arrow, preset


def test_the_tahoe_glass_rim_has_cinnamons_sides_and_thickness():
    """Re-check 21/12 (macOS dark, 1280x800, the Wi-Fi capsule): Cinnamon's glass (glass.py) has a 1.5 px rim that is
    dim on the sides (0.14) and a 2.5 px "lens" inside it, light at the top and shaded at the bottom. Xfce drew only
    the top and bottom of the rim: the top edge 203,121,48,48 where Cinnamon's is 199,142,81,72, no light on the sides
    (52 against 68,55). GTK draws the last inset shadow on top: the lens first, the rim last."""
    for preset, parts in (("mac-dark", ("inset 0 3.75px rgba(255, 255, 255, 0.16)", "inset 0 -3.75px rgba(0, 0, 0, 0.12)",
                                        "inset 2px 0 rgba(255, 255, 255, 0.075)", "inset 0 1.5px rgba(255, 255, 255, 0.68)")),
                          ("mac-light", ("inset 0 3.75px rgba(255, 255, 255, 0.45)", "inset 0 -3.75px rgba(0, 0, 0, 0.07)",
                                         "inset 2px 0 rgba(255, 255, 255, 0.19)", "inset 0 1.5px #ffffff"))):
        sel = engine.resolve(MODS, json.loads((LOOK / "presets" / f"{preset}.json").read_text())["modules"], "light")
        xfce = engine.compose(MODS, sel, "dark" if preset.endswith("dark") else "light")[1]
        for block in (".caramos-cc-tahoe .caramos-cc-tile-badge,", ".caramos-cc-tahoe .caramos-cc-module {",
                      ".caramos-cc-tahoe .caramos-cc-round-button,"):
            shadow = rule(xfce, block).split("box-shadow:", 1)[1].split(";", 1)[0]
            assert all(p in shadow for p in parts), (preset, block)
            assert shadow.index(parts[0]) < shadow.index(parts[3]), (preset, block)  # the rim on top


def test_feedback_and_help_is_the_plugins_button_with_feedback_1(xf):
    """Owner 20/12 ("xfce PHẢI GIỐNG CINNAMON"), X8: xfce4-panel's launcher is never narrower than a square as wide as
    the panel is high, and opens the Feedback & Help window where Cinnamon's applet opens a menu. With feedback-1
    (xfce4-caramos-plugin 2.20.0) Feedback & Help is the plugin's caramos-feedback in the launcher's place, and every
    rule the looks wrote for the launcher's button is the plugin's; an older plugin keeps the launcher."""
    help_id = engine.XFCE_ITEMS["help"]
    for pid in ("caramos", "win-light", "mac-light", "hypr-light", "unity-light", "caramos-classic"):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        # The islands carry their bar's own plugins on each panel: one kind per id (xfce.write_panels).
        own = lambda: list({json.dumps(o): o for p in engine.xfce_look(MODS, sel, "light", {}, "")["panels"]
                            for o in p.get("own", []) if o[0] == help_id}.values())
        holds = any(help_id in p["plugins"] for p in engine.xfce_look(MODS, sel, "light", {}, "")["panels"])
        engine.PLUGIN_FEATURES.write_text("workspaces-1\n")
        assert own() == [], pid
        css = engine.compose_xfce(MODS, sel, "light")
        assert "caramos-feedback-6" not in css, pid
        engine.PLUGIN_FEATURES.write_text("workspaces-1\nfeedback-1\n")
        assert "feedback-1" in engine.XFCE_FEATURES
        assert [o[:2] for o in own()] == ([[help_id, "caramos-feedback"]] if holds else []), pid
        css = engine.compose_xfce(MODS, sel, "light")
        assert "#launcher-6" not in css, pid
        # The icon at the size the launcher's was scaled down to, drawn at it: no scaling left for it.
        assert not re.search(r"#caramos-feedback-6 button image \{\s*-gtk-icon-transform", css), pid
        # The looks with rules of their own for it; CaramOS cổ điển's islands are caramos-ota's panel-islands.css.
        if pid in ("caramos", "win-light", "mac-light", "hypr-light"):
            assert "#caramos-feedback-6 button" in css, pid
    # Cinnamon's help icon on each bar (QA 21/12): 18 px on the shelf and the islands apart, 16 on the Windows bar, the
    # top bar and CaramOS cổ điển's islands. The plugin's is that size.
    for pid, size in (("caramos", 18), ("win-light", 16), ("mac-light", 16), ("hypr-light", 18),
                      ("caramos-classic", 16)):
        sel = engine.resolve(MODS, engine.load_preset(pid)["modules"], "light")
        sizes = {o[2]["icon-size"][1] for p in engine.xfce_look(MODS, sel, "light", {}, "")["panels"]
                 for o in p.get("own", []) if o[0] == help_id}
        assert sizes == {size}, pid


def test_caramos_own_look_puts_feedback_and_help_as_the_plugin_or_back_as_the_system_has_it(xf, monkeypatch):
    """CaramOS cổ điển (CaramOS's own look, xfce.caramos_panels) gives the panels back to the system's defaults but
    not /plugins: a look before it left Feedback & Help as caramos-feedback, its icon at that look's size (QA 21/12: an
    18 px icon on the classic islands, where Cinnamon's is 16). With feedback-1 it is the plugin at CaramOS's size;
    without it, the system's launcher."""
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/walls"))
    (xfce.PLUGINS / "caramos-feedback.desktop").write_text("")
    help_id = engine.XFCE_ITEMS["help"]
    engine.PLUGIN_FEATURES.write_text("feedback-1\n")
    look, orig = look_for("caramos")
    orig = {**xfce.save_orig(), **orig}
    xfce.apply(look, orig)
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}") == "caramos-feedback"
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}/icon-size") == "18"
    own = engine.caramos_own_help()
    assert own == ["caramos-feedback", {"icon-size": ["uint", 16]}]
    xfce.apply({**xfce.caramos_look(engine.own_set(False), False), "help": own}, orig)
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}") == "caramos-feedback"
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}/icon-size") == "16"
    engine.PLUGIN_FEATURES.write_text("")
    assert engine.caramos_own_help() is None
    xf.restarts.clear()
    xfce.apply(xfce.caramos_look(engine.own_set(False), False), orig)
    assert xf.restarts == ["stop", "start"]
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}") == "launcher"
    assert xf.value("xfce4-panel", f"/plugins/plugin-{help_id}/icon-size") is None


def test_the_hot_corner_on_xfce_is_the_plugins_caramos_hot_corner(xf, monkeypatch):
    """"Góc nóng" (Cửa sổ) on Xfce once xfce4-caramos-plugin has hot-corner-1 (owner 21/12: "Đủ cả, thêm xfdashboard"):
    xfwm4 has none, caramos-hot-corner watches the pointer. The corner picked and what it does go to it; "Mặc định của
    máy" and "Tắt" run nothing (Xfce has no corner of its own). It runs again at the next login (xfce.session_start)."""
    def look(**changes):
        modules = json.loads(json.dumps(engine.load_preset("caramos")["modules"]))
        modules["windows"].update(changes)
        return engine.xfce_look(MODS, engine.resolve(MODS, modules, "light"), "light", {}, "")
    w = engine.load_preset("caramos")["modules"]["windows"]["use"]
    options = {o["key"]: o for o in MODS["windows"][w]["options"]}
    assert engine.xfce_off(options["hot_corner"]) and engine.xfce_off(options["hot_corner_place"])
    assert look(hot_corner="scale").get("hot-corner") is None
    engine.PLUGIN_FEATURES.write_text("hot-corner-1\n")
    assert not engine.xfce_off(options["hot_corner"]) and not engine.xfce_off(options["hot_corner_place"])
    assert "hot-corner-1" in engine.XFCE_FEATURES
    assert look(hot_corner="scale", hot_corner_place="bottom-right")["hot-corner"] == ["bottom-right", "scale"]
    assert look(hot_corner="desktop")["hot-corner"] == ["top-left", "desktop"]
    assert look(hot_corner="system")["hot-corner"] is None
    assert look(hot_corner="none")["hot-corner"] is None
    assert xfce.caramos_look(engine.own_set(False), False)["hot-corner"] is None

    runs = []
    monkeypatch.setattr(xfce.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(xfce, "start_detached", lambda argv: runs.append(argv))
    monkeypatch.setattr(xfce.subprocess, "run", lambda argv, **kw: runs.append(argv))
    xfce.write_hot_corner(["bottom-right", "scale"])
    assert runs == [["/usr/bin/caramos-hot-corner", "--place", "bottom-right", "--action", "scale"]]
    runs.clear()
    xfce.session_start()  # engine.session() after it put the look on again: one is running, two would both stay
    assert runs == []
    monkeypatch.setattr(xfce, "HOT_CORNER_RUNS", False)
    xfce.session_start()  # the next login: the same corner again
    assert runs == [["/usr/bin/caramos-hot-corner", "--place", "bottom-right", "--action", "scale"]]
    runs.clear()
    xfce.write_hot_corner(None)
    assert runs == [["/usr/bin/caramos-hot-corner", "--stop"]]
    runs.clear()
    xfce.write_hot_corner(None)  # nothing ran: nothing to stop
    xfce.session_start()
    assert runs == []
    monkeypatch.setattr(xfce.shutil, "which", lambda name: None)  # a plugin without it
    xfce.write_hot_corner(["top-left", "desktop"])
    assert runs == []


def test_stop_panel_does_not_ask_a_panel_that_is_not_there_and_does_not_wait_for_ever(monkeypatch):
    # 1.7.0 Xfce, 24/12: a change killed halfway left no panel; the next change hung for 15 minutes in
    # "xfce4-panel --quit", holding the engine's lock.
    calls = []

    def run(cmd, **kw):
        calls.append((cmd, kw))
        if cmd[:2] == [xfce.PANEL, "--quit"]:
            raise subprocess.TimeoutExpired(cmd, kw.get("timeout"))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(xfce.subprocess, "run", run)
    monkeypatch.setattr(xfce.time, "sleep", lambda s: None)
    monkeypatch.setattr(xfce, "panel_running", lambda: False)
    xfce.stop_panel()
    assert calls == []
    states = iter([True, False])
    monkeypatch.setattr(xfce, "panel_running", lambda: next(states, False))
    xfce.stop_panel()
    assert calls == [([xfce.PANEL, "--quit"], {"capture_output": True, "timeout": xfce.QUIT_WAIT})]


def test_no_panel_is_left_whatever_it_answers(monkeypatch):
    # A panel that hangs outlives --quit and SIGTERM, and the new panel took itself for a second one and ended.
    for ends_with in ("--quit", "pkill", "pkill -KILL"):
        steps = []

        def run(args, **options):
            steps.append(" ".join(a for a in args if a in ("--quit", "pkill", "-KILL")))
            if args[1] == "--quit" and ends_with != "--quit":
                raise subprocess.TimeoutExpired(args, options["timeout"])
            return subprocess.CompletedProcess(args, 0)

        monkeypatch.setattr(xfce.subprocess, "run", run)
        monkeypatch.setattr(xfce.time, "sleep", lambda s: None)
        monkeypatch.setattr(xfce, "panel_running", lambda: ends_with not in steps)
        xfce.stop_panel()
        assert steps == ["--quit", "pkill", "pkill -KILL"][:steps.index(ends_with) + 1]
