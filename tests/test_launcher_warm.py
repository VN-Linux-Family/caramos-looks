"""The launcher's styles and icons are read before it is opened, and again after a look is put on (launcher.js).

St keeps this rule, which the fake below follows (Cinnamon 6.6.9, src/st/st-widget.c): a change of style reaches the
children of a widget only once the widget has read its own style again, and a widget that is not on the screen does so
only when asked (ensure_style). So a new look marks the closed menu's outermost widget and nothing under it."""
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
let look = 1, reads = 0, idles = [], nextId = 1;
class Widget {
    constructor(kids = []) { this.kids = kids; kids.forEach(k => { k.parent = this; }); this.dirty = true; this.style = 0;
                             this.mapped = false; this.handlers = new Map(); }
    get_children() { return this.kids; }
    get_stage() { return {}; }
    connect(name, fn) { this.handlers.set(nextId, [name, fn]); return nextId++; }
    disconnect(id) { if (!this.handlers.delete(id)) throw new Error('no handler ' + id); }
    styleChanged() { this.dirty = true; if (this.mapped) this.read(); }
    read() { this.style = look; this.dirty = false; reads++;
             [...this.handlers.values()].filter(h => h[0] === 'style-changed').forEach(h => h[1]());
             this.kids.forEach(k => k.styleChanged()); }
    ensure_style() { if (this.dirty) this.read(); }
    show() { const map = w => { w.mapped = true; w.kids.forEach(map); w.ensure_style(); }; map(this); }
    all() { return [this, ...this.kids.flatMap(k => k.all())]; }
}
const GLib = {PRIORITY_LOW: 300, SOURCE_REMOVE: false, SOURCE_CONTINUE: true, build_filenamev: a => a.join('/'),
    get_user_config_dir: () => '/none', get_home_dir: () => '/none', get_language_names: () => ['vi'],
    file_get_contents: () => { throw new Error('no file'); },
    idle_add: (p, fn) => { idles.push({id: nextId, fn}); return nextId++; },
    source_remove: id => { const n = idles.length; idles = idles.filter(i => i.id !== id);
                           if (idles.length === n) throw new Error('no source ' + id); }};
const turn = () => { const i = idles[0]; if (i && !i.fn()) idles = idles.filter(x => x !== i); return idles.length; };
const settle = () => { for (let n = 0; turn(); n++) if (n > 500) throw new Error('never done'); };
const uiGroup = new Widget();
const apps = {connect: () => 7, disconnect: () => {}};
const imports = {gi: {GLib, Clutter: {}, Gio: {}, GdkPixbuf: {}, Pango: {}, St: {Widget, Button: class {}},
                      Cinnamon: {AppSystem: {get_default: () => apps}}}, ui: {main: {uiGroup}}, misc: {util: {}}};
const need = () => ({});
const Launcher = new Function('imports', 'require', 'global',
    fs.readFileSync(process.argv[1], 'utf8') + '\nreturn Launcher;')(imports, need, {});
const tile = () => new Widget([new Widget([new Widget(), new Widget()])]);
const bubble = new Widget([new Widget(), new Widget(), new Widget([new Widget(Array.from({length: 40}, tile))])]);
uiGroup.kids = [bubble];
uiGroup.mapped = true;
uiGroup.read();
Launcher.prototype._ready = function () { this.actor = this.bubble = bubble; this.panel = bubble.kids[2]; return true; };
Launcher.prototype._home = function () { this.view = 'home'; };
const putOn = () => { look++; uiGroup.styleChanged(); };
const old = () => bubble.all().filter(w => w.dirty || w.style !== look).length;
const menu = new Launcher({});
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


def test_a_new_look_is_read_before_the_menu_opens(run):
    """23/12: the first opening after a change of look read every style and icon again while it was drawn: a frame held
    for a long time, with icons that came later than the menu. Now nothing is left to read when it opens."""
    out = run("""
settle(); out.afterLogin = old();
putOn(); putOn(); settle(); out.afterLook = old();
reads = 0; bubble.show(); out.readWhileOpening = reads;
""")
    assert out == {"afterLogin": 0, "afterLook": 0, "readWhileOpening": 0}


def test_a_look_that_comes_while_the_menu_gets_ready_starts_it_again(run):
    """At login the look's stylesheet and the icon theme come while the menu is being made ready."""
    out = run("""
turn(); turn(); turn(); out.begun = old() < bubble.all().length;
putOn(); settle(); out.left = old();
""")
    assert out == {"begun": True, "left": 0}


def test_an_open_or_removed_menu_does_not_get_ready_again(run):
    """An open menu follows a new look by itself; a menu taken off its bar leaves nothing behind."""
    out = run("""
settle(); menu._open = true; putOn(); out.whileOpen = idles.length;
menu._open = false; menu.close = () => {}; bubble.destroy = () => {}; menu.destroy();
putOn(); out.removed = idles.length; out.handlers = uiGroup.handlers.size;
""")
    assert out == {"whileOpen": 0, "removed": 0, "handlers": 0}


def test_the_height_is_measured_in_the_new_look(run):
    """Opened before it was ready again: the panel's paddings and lines are the new look's when the bubble gets its
    height, or it came out short with a scroll bar."""
    out = run("""
settle(); idles = []; putOn(); idles = [];
Object.assign(menu, {_maxHeight: 600, _width: 600, o: {place: 'corner'}, _place: {x: 0, y: 0, bottom: 700, middle: 350},
                     _shade: bubble.kids[0], _glass: bubble.kids[1], _glassStyle: () => null, _atTop: () => false});
menu.panel.get_preferred_height = function () { out.panel = this.style === look; return [0, 400]; };
bubble.set_position = () => {};
menu._fitHeight();
""")
    assert out == {"panel": True}
