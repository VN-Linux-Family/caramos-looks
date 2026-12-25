"""A right click on an app in the Windows 11 Start and in Launchpad (appmenu.js): "Đưa ra màn hình nền", "Gỡ cài đặt".

A teacher asked on 24/12/2026 how to get an app onto the desktop in the Windows look: the classic menu had it, the
CaramOS look's launcher got it back that day (test_launcher_menus.py), these two menus had no right click at all."""
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "look"
sys.path.insert(0, str(LOOK))   # conftest.py's fixtures import the engine

FAKES = r"""
const fs = require('fs'), path = require('path');
let ran = [], lang = 'vi', programs = ['cinnamon-remove-application'], files = {}, desktop = '/h/a/Desktop', errors = [];
const GLib = {build_filenamev: a => a.join('/'), get_home_dir: () => '/h/a', get_language_names: () => [lang],
    path_get_basename: p => p.split('/').pop(), UserDirectory: {DIRECTORY_DESKTOP: 0}, get_user_special_dir: () => desktop,
    find_program_in_path: p => (programs.includes(p) ? '/usr/bin/' + p : null)};
const file = p => ({query_exists: () => p in files, get_path: () => p,
    copy: (to) => { if (!(p in files)) throw new Error('no such file'); if (to.get_path() in files) throw new Error('exists');
                    files[to.get_path()] = {of: p, mode: 0o644}; },
    set_attribute_uint32: (name, value) => { if (name === 'unix::mode') files[p].mode = value; }});
const Gio = {File: {new_for_path: file}, FileCopyFlags: {NONE: 0}, FileQueryInfoFlags: {NONE: 0}};
const ZOOM = '/usr/share/applications/org.x.Zoom.desktop';
const app = {get_id: () => 'org.x.Zoom.desktop', get_name: () => 'Zoom', get_app_info: () => ({get_filename: () => ZOOM}),
             activate: () => ran.push('activate')};
const known = {'org.x.Zoom.desktop': app};
files[ZOOM] = {};

// Actors: enough of St to click on them. Widths 170, heights 30 an entry.
class Actor {
    constructor(p = {}) { this.p = p; this.kids = []; this.on = {}; this.text = p.text; Object.assign(this, {width: 40, height: 20}); if (p.child) this.add(p.child); }
    add(c) { this.kids.push(c); } add_child(c) { this.kids.push(c); } set_child(c) { this.kids.push(c); }
    connect(name, f) { this.on[name] = f; }
    contains(a) { return a === this || this.kids.some(k => k.contains(a)); }
    set_position(x, y) { this.at = [x, y]; } get_transformed_position() { return [300, 200]; }
    get_preferred_width() { return [170, 170]; } get_preferred_height() { return [0, 30 * this.kids.length]; }
    get_children() { return this.kids; } emit(name, ...a) { this.on[name](this, ...a); }
    destroy() { this.gone = true; } destroy_all_children() { this.kids = []; } set_width() {}
    set_line_alignment() {} get clutter_text() { return new Actor(); }
    add_style_class_name() {} add_style_pseudo_class() {} remove_style_pseudo_class() {}
    texts() { return this.text ? [this.text] : [].concat(...this.kids.map(k => k.texts())); }
}
const St = {BoxLayout: Actor, Button: Actor, Label: Actor, Icon: Actor, Widget: Actor, Align: {}};
const Clutter = {EVENT_STOP: 'stop', EVENT_PROPAGATE: 'on', EventType: {BUTTON_PRESS: 1, SCROLL: 2, MOTION: 3},
                 KEY_Escape: 'Esc', KEY_Menu: 'Menu', KEY_Super_L: 'S', KEY_Super_R: 'R', KEY_Right: '>', KEY_Left: '<',
                 KEY_Down: 'v', KEY_Up: '^', KEY_Return: 'Enter', ActorAlign: {}};
const shell = {ui_scale: 1, logError: e => errors.push(String(e))};
const imports = {gi: {GLib, Gio, Clutter, St, GdkPixbuf: {}, Pango: {EllipsizeMode: {}, Alignment: {}}, Gtk: {},
                       Cinnamon: {AppSystem: {get_default: () => ({lookup_app: id => known[id] || null})}}},
                  ui: {main: {}}, misc: {util: {spawn: argv => ran.push(argv), spawnCommandLine: c => ran.push(c)}}};
const load = (name, what) => new Function('imports', 'require', 'global', 'module',
    fs.readFileSync(path.join(process.argv[1], name), 'utf8') + `\nreturn ${what};`)(
    imports, n => (n === './appmenu' ? appmenu : {}), shell, {});
const appmenu = load('appmenu.js', '{appItems, menuKey, place}');
const labels = items => items.map(i => i.label);
const press = (button, x = 100, y = 100, source = null) => ({get_button: () => button, get_coords: () => [x, y],
    type: () => Clutter.EventType.BUTTON_PRESS, get_source: () => source});
const key = sym => ({get_key_symbol: () => sym});
const menuOf = (name, cls) => {
    const m = Object.create(load(name, cls).prototype);
    Object.assign(m, {actor: new Actor(), mon: {x: 0, y: 0, width: 1920, height: 1080}, rows: [], shown: [app], items: [],
                      selected: -1, _fit: [], view: 'home', panel: {x: 50, y: 50, width: 640, height: 720}, cellW: 100, cellH: 100, iconSize: 64, search: {get_text: () => ''},
                      close: () => ran.push('close')});
    app.create_icon_texture = () => new Actor();
    return m;
};
const out = {};
"""


@pytest.fixture
def run():
    if not shutil.which("node"):
        pytest.skip("node not installed")

    def go(steps):
        r = subprocess.run(["node", "-e", FAKES + steps + "\nconsole.log(JSON.stringify(out));", str(LOOK)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    return go


def test_the_entries_are_the_launchers_without_the_pin(run):
    out = run("""
out.vi = labels(appmenu.appItems(app, () => {}));
appmenu.appItems(app, () => ran.push('close'))[1].run(); out.ran = ran;
out.others = [{apps: [app]}, {uri: 'file:///x'}, {get_id: () => 'not.installed.desktop'}, null].map(a => appmenu.appItems(a));
programs = []; out.noRemover = labels(appmenu.appItems(app, () => {}));
""")
    assert out["vi"] == ["Đưa ra màn hình nền", "Gỡ cài đặt"] and out["noRemover"] == ["Đưa ra màn hình nền"]
    # Cinnamon's own program, which ends in CaramOS's guard of the input method; the menu is closed before its window
    assert out["ran"] == ["close", ["cinnamon-remove-application", "/usr/share/applications/org.x.Zoom.desktop"]]
    assert out["others"] == [[], [], [], []]  # a folder, a file, an app still in the App Center: no menu


def test_an_icon_on_the_desktop_runs_and_is_offered_once(run):
    out = run("""
appmenu.appItems(app, () => {})[0].run(); out.icon = files['/h/a/Desktop/org.x.Zoom.desktop'];
out.again = labels(appmenu.appItems(app, () => {}));
delete files['/h/a/Desktop/org.x.Zoom.desktop'];
desktop = '/h/a'; out.homeIsDesktop = labels(appmenu.appItems(app, () => {}));
desktop = null; out.noDesktop = labels(appmenu.appItems(app, () => {})); out.errors = errors;
""")
    assert out["icon"] == {"of": "/usr/share/applications/org.x.Zoom.desktop", "mode": 0o755}  # Nemo asks without the x bit
    assert out["again"] == out["homeIsDesktop"] == out["noDesktop"] == ["Gỡ cài đặt"] and out["errors"] == []


def test_the_menu_stays_whole_in_its_frame(run):
    out = run("""
const start = {x: 640, y: 300, width: 640, height: 720}, screen = {x: 0, y: 0, width: 3840, height: 2160};
out.at = [[700, 400], [1270, 1010], [641, 301]].map(([x, y]) => appmenu.place(x, y, 170, 60, start, 1));
out.double = appmenu.place(3830, 2150, 340, 120, screen, 2);
""")
    assert out == {"at": [[700, 400], [1102, 952], [648, 308]], "double": [3484, 2024]}


# A right click opens the menu and leaves the Start open; another entry's click runs it and closes the small menu.
CLICKS = """
const small = () => m._fly || m._menu || null;
out.left = [button.on['button-press-event'](button, press(1)), !!small()];
out.right = [button.on['button-press-event'](button, press(3)), small().texts(), small().at];
small().kids[0].on.clicked(); out.added = ['/h/a/Desktop/org.x.Zoom.desktop' in files, small(), ran.slice()];
button.on['button-press-event'](button, press(3)); out.then = small().texts();
out.esc = [m._onKey(key('Esc')), small(), ran.slice()];
m.selected = 0; m._onKey(key('Menu')); out.key = small() && [small().texts(), small().at];
"""


@pytest.mark.parametrize("name, cls, make", [
    ("winstart.js", "WinStart", "const button = m._tile(app);"),
    ("winstart.js", "WinStart", "const button = m._appRow(app);"),
    ("launchpad.js", "Launchpad", "const button = m._item(app, 0); m.items = [button];")])
def test_a_right_click_and_the_menu_key_open_it(run, name, cls, make):
    out = run(f"const m = menuOf('{name}', '{cls}'); {make}" + CLICKS)
    assert out["left"] == ["on", False]  # a left click still starts the app
    assert out["right"] == ["stop", ["Đưa ra màn hình nền", "Gỡ cài đặt"], [100, 100]]
    assert out["added"] == [True, None, []]  # the Start stays open for the next one
    assert out["then"] == ["Gỡ cài đặt"]
    assert out["esc"] == ["stop", None, []]  # Esc closes the small menu alone
    assert out["key"] == [["Gỡ cài đặt"], [320, 210]]  # the middle of the tile


def test_a_launchpad_folder_has_no_menu(run):
    out = run("""
const m = menuOf('launchpad.js', 'Launchpad'); m._folderIcon = () => new Actor();
const button = m._item({apps: [app], name: 'Đồ họa'}, 0); m.items = [button]; m.shown = [{apps: [app]}]; m.selected = 0;
out.right = button.on['button-press-event'](button, press(3)); m._onKey(key('Menu')); out.menu = m._menu || null;
""")
    assert out == {"right": "on", "menu": None}


def test_the_power_menu_is_as_it_was(run):
    out = run("""
const m = menuOf('winstart.js', 'WinStart'), power = new Actor();
m._flyout(power, [[null, 'Khoá', 'cinnamon-screensaver-command --lock']], true);
out.at = m._fly.at; out.anchor = m._flyAnchor === power;
m._fly.kids[0].on.clicked(); out.ran = ran;
""")
    # its right side on the button's, 6 px over it (the anchor: 300, 200, 40 wide; the menu 170 x 30)
    assert out == {"at": [170, 164], "anchor": True, "ran": ["close", "cinnamon-screensaver-command --lock"]}


@pytest.mark.parametrize("name, cls, make", [
    ("winstart.js", "WinStart", "const button = m._tile(app);"),
    ("launchpad.js", "Launchpad", "const button = m._item(app, 0); m.items = [button];")])
def test_the_keys_act_in_the_open_menu(run, name, cls, make):
    # Down and Enter moved and started the apps behind it, as on Xfce before xfce4-caramos-plugin 2.23.0.
    out = run(f"const m = menuOf('{name}', '{cls}'); {make}" + """
const small = () => m._fly || m._menu || null;
m.selected = 0; m._onKey(key('Menu')); m._onKey(key('Enter')); out.closed = [small(), ran.slice()];
m._onKey(key('Menu')); m._onKey(key(0xffe1)); out.shift = !!small();
m._onKey(key('v')); m._onKey(key('v')); out.behind = m.selected; m._onKey(key('Enter')); out.ran = ran;
""")
    assert out["closed"] == [None, []] and out["shift"] and out["behind"] == 0
    assert out["ran"] == ["close", ["cinnamon-remove-application", "/usr/share/applications/org.x.Zoom.desktop"]]
