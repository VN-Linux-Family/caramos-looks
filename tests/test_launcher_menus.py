"""The launcher's two small menus (launcher.js): a right click on an app (pin, desktop, uninstall) and the power button."""
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "look"
sys.path.insert(0, str(LOOK))   # conftest.py's fixtures import the engine

FAKES = r"""
const fs = require('fs');
let ran = [], lang = 'vi', programs = ['cinnamon-remove-application'], files = {}, desktop = '/h/a/Desktop', errors = [];
const GLib = {build_filenamev: a => a.join('/'), get_user_config_dir: () => '/h/a/.config', get_home_dir: () => '/h/a',
    get_language_names: () => [lang], path_get_basename: p => p.split('/').pop(), UserDirectory: {DIRECTORY_DESKTOP: 0},
    get_user_special_dir: () => desktop, find_program_in_path: p => (programs.includes(p) ? '/usr/bin/' + p : null),
    file_get_contents: () => { throw new Error('no file'); }};
const file = p => ({query_exists: () => p in files, get_path: () => p,
    copy: (to) => { if (!(p in files)) throw new Error('no such file'); if (to.get_path() in files) throw new Error('exists');
                    files[to.get_path()] = {of: p, mode: 0o644}; },
    set_attribute_uint32: (name, value) => { if (name === 'unix::mode') files[p].mode = value; }});
const Gio = {File: {new_for_path: file}, FileCopyFlags: {NONE: 0}, FileQueryInfoFlags: {NONE: 0}};
const app = {get_id: () => 'org.x.Zoom.desktop', get_nodisplay: () => false,
             get_app_info: () => ({get_filename: () => '/usr/share/applications/org.x.Zoom.desktop'})};
const known = {'org.x.Zoom.desktop': app};
files['/usr/share/applications/org.x.Zoom.desktop'] = {};
const imports = {gi: {GLib, Gio, Clutter: {}, GdkPixbuf: {}, Pango: {}, St: {},
                      Cinnamon: {AppSystem: {get_default: () => ({lookup_app: id => known[id] || null})}}},
                 ui: {main: {}}, misc: {util: {spawn: argv => ran.push(argv)}}};
const recent = require(require('path').join(require('path').dirname(process.argv[1]), 'recent.js'));
const make = () => {
    const L = new Function('imports', 'require', 'global', fs.readFileSync(process.argv[1], 'utf8') + '\nreturn Launcher;')(
        imports, name => (name === './recent' ? recent : {}), {logError: e => errors.push(String(e))});
    const menu = Object.create(L.prototype);
    Object.assign(menu, {o: {pins: 'nemo.desktop'}, cols: 5, close: () => ran.push('close'), _pinned: () => [],
                         _togglePin: id => ran.push(['pin', id])});
    return menu;
};
const labels = items => items.map(i => i.label);
const out = {};
"""


@pytest.fixture
def run():
    if not shutil.which("node"):
        pytest.skip("node not installed")

    def go(steps):
        r = subprocess.run(["node", "-e", FAKES + steps + "\nconsole.log(JSON.stringify(out));", str(LOOK / "launcher.js")],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    return go


def test_a_right_click_offers_pin_desktop_and_uninstall(run):
    """H-1290, H-1291: the classic menu had "Gỡ" and "Đưa ra màn hình nền", the CaramOS look's menu only the pin."""
    out = run("""
out.vi = labels(make()._appItems(app));
lang = 'en_US'; out.en = labels(make()._appItems(app));
const pinned = make(); pinned._pinned = () => [app]; out.pinned = labels(pinned._appItems(app))[0];
""")
    assert out == {"vi": ["Ghim lên đầu menu", "Đưa ra màn hình nền", "Gỡ cài đặt"],
                   "en": ["Pin to the top", "Add to the desktop", "Uninstall"], "pinned": "Unpin"}


def test_uninstall_goes_through_cinnamons_program(run):
    """cinnamon-remove-application ends in CaramOS's guard (caramos-ota, remove-application): the input method stays."""
    out = run("""
make()._appItems(app)[2].run(); out.ran = ran;
programs = []; out.without = labels(make()._appItems(app));
""")
    assert out["ran"] == ["close", ["cinnamon-remove-application", "/usr/share/applications/org.x.Zoom.desktop"]]
    assert out["without"] == ["Ghim lên đầu menu", "Đưa ra màn hình nền"]


def test_an_icon_on_the_desktop_runs_and_is_offered_once(run):
    """Nemo asks before it runs a launcher without the x bit. With the icon there the entry goes, as it would fail."""
    out = run("""
const menu = make(); menu._appItems(app)[1].run(); out.icon = files['/h/a/Desktop/org.x.Zoom.desktop'];
out.again = labels(menu._appItems(app)); out.errors = errors;
desktop = '/h/a'; delete files['/h/a/Desktop/org.x.Zoom.desktop']; out.homeIsDesktop = labels(menu._appItems(app));
desktop = null; out.noDesktop = labels(menu._appItems(app));
""")
    assert out["icon"] == {"of": "/usr/share/applications/org.x.Zoom.desktop", "mode": 0o755}
    two = ["Ghim lên đầu menu", "Gỡ cài đặt"]
    assert out["again"] == two and out["errors"] == []
    assert out["homeIsDesktop"] == two and out["noDesktop"] == two


def test_no_pin_where_the_look_has_no_pins(run):
    out = run("const menu = make(); menu.o = {}; out.items = labels(menu._appItems(app)); out.none = menu._appItems({});")
    assert out == {"items": ["Đưa ra màn hình nền", "Gỡ cài đặt"], "none": []}


def test_the_power_button_asks_before_it_ends_the_session(run):
    """H-1290: nobody found where to shut down. Cinnamon's own dialog asks, as from the Control Center (no --no-prompt)."""
    out = run("""
const items = make()._powerItems(); out.labels = labels(items); items.forEach(i => i.run()); out.ran = ran;
""")
    assert out["labels"] == ["Ngủ", "Khởi động lại", "Tắt máy", "Đăng xuất"]
    assert [r for r in out["ran"] if r != "close"] == [
        ["systemctl", "suspend"], ["cinnamon-session-quit", "--reboot"], ["cinnamon-session-quit", "--power-off"],
        ["cinnamon-session-quit", "--logout"]]
    assert out["ran"].count("close") == 4


def test_every_launcher_but_the_square_one_has_the_power_button():
    """The Hyprland look's launcher is a search box over the apps, nothing beside it; its bar has the Control Center."""
    import engine
    mods = engine.load_modules()
    for name, power in (("caramos", None), ("caramos-dark", None), ("hypr-dark", False)):
        look = engine.load_preset(name)
        assert engine.launcher_js_options(engine.resolve(mods, look["modules"], look["variant"])).get("power") is power


def test_the_small_menu_is_of_the_square_frame_and_of_the_font_chosen():
    """In the Hyprland look a right click opened the CaramOS look's round green box in the system's font (VM 24/12)."""
    import engine
    mods = engine.load_modules()

    def css(name):
        look = engine.load_preset(name)
        return engine.compose(mods, engine.resolve(mods, look["modules"], look["variant"]), look["variant"], build=False)[0]
    square = css("hypr-dark")
    menu = square[square.rindex(".caramos-ln-menu {"):]
    assert "border: 2px solid #b4befe;" in menu[:140] and "border-radius: 0;" in menu[:140]
    assert '.caramos-ln-menu { font-family: "Noto Sans Mono"; }' in square
    assert css("caramos-dark").count(".caramos-ln-menu {") == 1


@pytest.mark.parametrize("name", ["launcher.js", "winstart.js"])
def test_a_row_scrolled_away_takes_no_click(name):
    """24/12: a click below the open menu (the Start button, the bar) started an app of the list that was scrolled out
    of its box: St does not paint such a row but still finds it under the pointer. Each scrolled box clips its rows."""
    lines = (LOOK / name).read_text(encoding="utf-8").splitlines()
    made = [(n, line.split("=")[0].split()[-1]) for n, line in enumerate(lines) if "new St.ScrollView(" in line]
    assert made
    for n, box in made:
        assert lines[n + 1].strip().startswith(f"{box}.set_clip_to_allocation(true);"), f"{name}:{n + 1}"
