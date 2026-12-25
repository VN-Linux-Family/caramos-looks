"""The files of the home folder come into a search one folder at a time (homesearch.js), while the apps are on the
screen already. Drawing all of it again for each lost the tile under the pointer between the press and the release of the
button: the click started nothing, the choice made with the arrows went back to the first app, the small menu of the
right button closed (1.6.0, VM 24/12: 12 times a second for 2 s). Only the files are drawn again, as on Xfce."""
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "look"
sys.path.insert(0, str(LOOK))   # conftest.py's fixtures import the engine

RUN = r"""
const fs = require('fs');
let idles = [], n = 0;
class Widget {
    constructor(p = {}) { this.kids = []; this.marks = new Set(); this.id = ++n; Object.assign(this, p); }
    add(k) { this.kids.push(k); k.up = this; }
    add_child(k) { this.add(k); }
    add_actor(k) { this.add(k); }
    set_child(k) { this.add(k); }
    get_children() { return this.kids.slice(); }
    destroy() { if (this.gone) throw new Error('destroyed twice'); this.gone = true; this.destroy_all_children();
                if (this.up) this.up.kids = this.up.kids.filter(k => k !== this); }
    destroy_all_children() { this.kids.slice().forEach(k => k.destroy()); }
    live() { if (this.gone) throw new Error('used after destroy'); }
    add_style_pseudo_class(c) { this.live(); this.marks.add(c); }
    remove_style_pseudo_class(c) { this.live(); this.marks.delete(c); }
    get_vscroll_bar() { return null; }
    set_clip_to_allocation(on) { this.clipped = on; }
    get_preferred_width() { return [0, 0]; }
    connect() {} ease() {} set_position() {} set_width() {} set_policy() {} ensure_style() {} hide() {} show() {}
    get clutter_text() { return {set_line_alignment: () => {}}; }
}
const any = () => new Proxy(function () {}, {get: (t, k) => k === Symbol.toPrimitive ? () => 1 : any(),
                                              apply: () => any(), construct: () => ({})});
const GLib = {PRIORITY_DEFAULT: 0, SOURCE_REMOVE: false, SOURCE_CONTINUE: true, get_language_names: () => ['vi'],
              idle_add: (p, fn) => { idles.push([++n, fn]); return n; },
              source_remove: id => { idles = idles.filter(i => i[0] !== id); },
              build_filenamev: a => a.join('/'), get_user_config_dir: () => '/none', get_home_dir: () => '/none',
              file_get_contents: () => { throw new Error('no file'); }};
const St = new Proxy({}, {get: (t, k) => /^(Widget|Button|BoxLayout|Bin|Label|Icon|ScrollView)$/.test(k) ? Widget : any()});
const gi = new Proxy({GLib, St, Clutter: new Proxy({Actor: Widget}, {get: (t, k) => t[k] || (/^KEY_/.test(k) ? k : any())})}, {get: (t, k) => t[k] || any()});
const item = (name, uri) => ({get_name: () => name, get_id: () => name, get_app_info: () => null, uri,
                              caramosFile: !!uri, create_icon_texture: () => new Widget(), activate: () => {}});
const apps = Array.from({length: 60}, (x, i) => item('app ' + i));
const homesearch = require(process.argv[2]);
const search = {fold: s => s, entryFor: app => ({app}), rank: (q, all) => (q === 'none' ? [] : all).map(entry => ({entry, score: 9})),
                appCenterApps: () => [], appCenterTitle: () => '', WEAK_APP: 0, STRONG_SUGGESTION: 1};
const told = [];
let stopped = 0;
class HomeSearch {
    constructor(onFound) { this.found = []; told.push(uris => { this.found = uris.map(u => item(u, u)); onFound(); }); }
    search() {}
    stop() { stopped++; }
}
const need = name => name.endsWith('homesearch') ? {...homesearch, recentItems: () => [], HomeSearch}
    : name.endsWith('caramosSearch') ? search : any();
const [file, , name] = process.argv.slice(1);
const Menu = new Function('imports', 'require', 'global', fs.readFileSync(file, 'utf8') + `\nreturn ${name};`)(
    {gi, ui: any(), misc: any(), byteArray: any()}, need, any());
const m = Object.create(Menu.prototype);
Object.defineProperty(m, 'isOpen', {value: true});
let text = 'app';
Object.assign(m, {view: 'home', _preedit: '', search: {get_text: () => text}, rows: [], _fit: [], selected: -1, cols: 5,
                  body: new Widget(), scroll: new Widget(), _files: {search: () => {}, found: []}, _recentFiles: [],
                  pool: apps.map(app => ({app, name: app.get_name(), settings: false, hay: ''})), allApps: apps, root: [],
                  pages: new Widget(), dots: new Widget(), mon: {width: 1280, height: 800}, gridX: 0, gridY: 0, page: 0,
                  _fitLabels: () => {}, _closeFlyout: () => {}});
const tiles = () => m.items || m.rows;
const names = () => (m.items ? m.shown : tiles()).map(t => t.uri || t._uri || (t._app && t._app.uri) || 'app');
const picked = () => tiles().map((t, i) => t.marks.has('selected') ? i : -1).filter(i => i >= 0);
const found = (...uris) => { m._files.found = uris.map(u => item(u, u)); m._drawFiles(); };
const walk = w => [w].concat(...w.kids.map(walk));
const shown = () => {       // file tiles, "Tệp" titles and "nothing found" lines on the screen
    const all = walk(m.items ? m.pages : m.body);
    const files = m.items ? m.items.slice(m._found.length).filter(i => all.includes(i)).length
        : all.filter(w => w._uri || (w._app && w._app.uri)).length;
    return [files, all.filter(w => w.text === 'Tệp').length,
            all.filter(w => /^Không tìm thấy/.test(w.text || '') && w.visible !== false).length];
};
const settle = () => { while (idles.length) { const [id, fn] = idles[0]; if (!fn()) idles = idles.filter(i => i[0] !== id); } };
const out = {};
m._onSearch();
const count = file.endsWith('winstart.js') ? 10 : 60;      // the Windows 11 Start shows ten apps
const first = tiles()[0], second = tiles()[1];
m._select(1);
found('a');                                                // before the last rows of apps are there
settle();
out.apps = tiles().length === count + 1 && tiles()[0] === first && !first.gone && !second.gone;
out.last = names().slice(count - 1);
out.choice = picked();
found('b', 'a');
out.more = names().slice(count - 1);
out.screen = shown();
m._select(count);
m._onKey({get_key_symbol: () => file.endsWith('winstart.js') ? 'KEY_Down' : 'KEY_Right'});     // to the file "a"
found('c', 'b', 'a');
out.file = picked().map(i => names()[i]);
found('c', 'b');
out.lost = picked();                                       // no longer among those shown: the first
text = 'none'; m._files.found = []; m._onSearch();
out.none = [tiles().length, picked(), shown()];
found('z');
out.only = [names(), picked(), shown()];
found('y', 'z');                                           // nobody chose "z": the best match is chosen, as on Xfce
out.best = picked().map(i => names()[i]);
text = ''; m._home = () => { m.view = 'home'; }; m._onSearch();
if (process.argv[4]) {      // "Cột nhóm bên trái": a group of the column opened while the files are still being found
    text = 'app'; m._files = null; m._onSearch();
    m._entries = [{name: 'Nhóm', apps: apps.slice(0, 3)}];
    m._showGroup(0);
    told[told.length - 1](['a']);
    settle();
    out.group = [tiles().length, shown(), stopped];
}
console.log(JSON.stringify(out));
"""


@pytest.mark.parametrize("file, name", [("launcher.js", "Launcher"), ("winstart.js", "WinStart"), ("launchpad.js", "Launchpad")])
def test_only_the_files_are_drawn_again(file, name):
    if not shutil.which("node"):
        pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", RUN, str(LOOK / file), str(LOOK / "homesearch.js"), name], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    titles = 0 if name == "Launchpad" else 1    # the macOS one has the files right after the apps
    assert json.loads(r.stdout) == {
        "apps": True, "last": ["app", "a"], "choice": [1], "more": ["app", "b", "a"], "file": ["a"], "lost": [0],
        "screen": [2, titles, 0], "none": [0, [], [0, 0, 1]], "only": [["z"], [0], [1, titles, 0]], "best": ["y"]}


def test_a_group_opened_while_searching_shows_its_apps_alone():
    if not shutil.which("node"):
        pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", RUN, str(LOOK / "launcher.js"), str(LOOK / "homesearch.js"), "Launcher", "group"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["group"] == [3, [0, 0, 0], 1]


WALK = r"""
// The home folder's walk with a fake Gio: one folder of files a turn, told to the menu as homesearch.js does.
const fs = require('fs');
let timers = [], n = 0, pressed = false;
const turns = [];
const GLib = {PRIORITY_DEFAULT: 0, PRIORITY_LOW: 300, SOURCE_REMOVE: false, SOURCE_CONTINUE: true, get_home_dir: () => '/h',
              timeout_add: (p, ms, fn) => { timers.push([++n, fn]); return n; },
              source_remove: id => { timers = timers.filter(t => t[0] !== id); }};
const DIR = 2, tree = {'/h': [['d1', DIR, 0], ['d2', DIR, 0], ['ap one', 1, 10]], '/h/d1': [['ap two', 1, 20]], '/h/d2': [['x', 1, 30]]};
const file = path => ({
    get_uri: () => path, get_child: name => file(path + '/' + name),
    query_info_async: (a, f, p, c, cb) => turns.push(() => cb(file(path), null)),
    query_info_finish: () => ({get_attribute_uint32: () => 1}),
    enumerate_children_async(a, f, p, c, cb) { turns.push(() => cb(this, null)); },
    enumerate_children_finish: () => {
        let left = tree[path].map(([name, type, when]) => ({
            get_display_name: () => name, get_name: () => name, get_is_hidden: () => false, get_is_backup: () => false,
            get_file_type: () => type, get_attribute_uint32: () => 1, get_attribute_string: () => 'text/plain',
            get_modification_date_time: () => ({to_unix: () => when})}));
        return {next_files_async(b, p, c, cb) { turns.push(() => cb(this, null)); },
                next_files_finish: () => { const now = left; left = []; return now; }, close_async: () => {}};
    }});
class Cancellable { cancel() { this.off = true; } is_cancelled() { return !!this.off; } }
const Gio = {Cancellable, File: {new_for_path: file}, FileQueryInfoFlags: {}, FileType: {DIRECTORY: DIR}};
const imports = {gi: {Gio, GLib, St: {}, Clutter: {ModifierType: {BUTTON1_MASK: 256}}}, misc: {util: {}}};
const module = {};
new Function('imports', 'require', 'module', 'global', fs.readFileSync(process.argv[1], 'utf8'))(
    imports, () => ({fold: s => s}), module, {get_pointer: () => [0, 0, pressed ? 256 : 0]});
const tick = () => timers.slice().forEach(([id, fn]) => { if (!fn()) timers = timers.filter(t => t[0] !== id); });
const run = () => { while (turns.length) turns.shift()(); };
const told = [], search = new module.exports.HomeSearch(items => told.push(items.map(i => i.get_name())));
const out = {};
search.search('ap'); tick(); run();
out.quiet = told.splice(0);         // the folder d2 has nothing that matches: not told again
search.stop(); pressed = true;
search.search('ap'); tick(); run(); tick(); tick();
out.held = told.splice(0);          // the button is down on a file
pressed = false; tick();
out.released = told.splice(0);      // the release may still be on its way to the button
tick();
out.after = told.splice(0);
tick();
out.once = [told.splice(0), timers.length];
search.stop(); pressed = true;
search.search('ap'); tick(); run(); search.stop(); pressed = false; tick(); tick();
out.closed = [told.splice(0), timers.length];
console.log(JSON.stringify(out));
"""


def test_the_files_wait_for_the_mouse_button():
    """A file's tile drawn again between the press and the release of the button lost the click: what comes in the
    meantime is shown after the release, once, and not at all when the click closed the menu."""
    if not shutil.which("node"):
        pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", WALK, str(LOOK / "homesearch.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {
        "quiet": [["ap one"], ["ap two", "ap one"]], "held": [], "released": [], "after": [["ap two", "ap one"]],
        "once": [[], 0], "closed": [[], 0]}


def test_the_menu_is_told_only_when_the_files_shown_change():
    check = """const h = require(process.argv[1]), f = (...u) => u.map(uri => ({uri}));
console.log(JSON.stringify([h.sameFiles(f(), f()), h.sameFiles(f('a', 'b'), f('a', 'b')), h.sameFiles(f('a'), f('a', 'b')),
                            h.sameFiles(f('a', 'b'), f('b', 'a'))]));"""
    if not shutil.which("node"):
        pytest.skip("node not installed")
    r = subprocess.run(["node", "-e", check, str(LOOK / "homesearch.js")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [True, True, False, False]
    for name in ("launcher.js", "winstart.js", "launchpad.js"):
        menu = (LOOK / name).read_text(encoding="utf-8")
        call = menu[menu.index("new homesearch.HomeSearch("):]
        assert "this._drawFiles();" in call[:call.index("});")], name
