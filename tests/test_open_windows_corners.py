"""After "Góc cửa sổ" (or another theme) the windows that are open get the new corners at once (extension.js).

Muffin makes the mask that cuts a window's corners only when the window's size changes, so the extension calls its
handler of size-changed, a moment after the GTK theme has changed (computer, 23/12: too early, and the mask is the old
one)."""
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "look"
sys.path.insert(0, str(LOOK))   # conftest.py's fixtures import the engine
EXTENSION = LOOK / "extension/caramos-look@caramos/extension.js"

FAKES = r"""
const fs = require('fs');
let timers = [], nextId = 1, seen = [];
const GLib = {PRIORITY_DEFAULT: 0, SOURCE_REMOVE: false, SOURCE_CONTINUE: true, build_filenamev: a => a.join('/'),
    get_user_config_dir: () => '/none', get_user_data_dir: () => '/none', get_home_dir: () => '/none',
    get_user_cache_dir: () => '/none', get_language_names: () => ['vi'],
    timeout_add: (p, ms, fn) => { timers.push({id: nextId, ms, fn}); return nextId++; },
    source_remove: id => { const n = timers.length; timers = timers.filter(t => t.id !== id);
                           if (timers.length === n) throw new Error('no source ' + id); }};
class Surface { constructor(win) { this.win = win; } emit(name) { seen.push(this.win + ' ' + name); } }
Surface.$gtype = 'surface';
class Other { emit() { throw new Error('not a surface'); } }
Other.$gtype = 'other';
const GObject = {signal_lookup: (name, type) => name === 'size-changed' && type === 'surface' ? 542 : 0};
const win = (name, decorated) => ({meta_window: {decorated}, get_children: () => [new Other(), new Surface(name)]});
const global = {get_window_actors: () => [win('files', true), win('desktop', false), {meta_window: null, get_children: () => []},
                                          win('editor', true)]};
const any = new Proxy(function () {}, {get: () => any});
const gi = new Proxy({GLib, GObject}, {get: (o, k) => o[k] || any});
const ext = new Function('imports', 'global', fs.readFileSync(process.argv[1], 'utf8') +
    '\nreturn {cornersLater, cornersStop, left: () => cornerTimers.length};')({gi, ui: any, misc: any}, global);
const fire = () => { const t = timers.shift(); if (t.fn() !== false) throw new Error('runs again'); return t.ms; };
const out = {};
"""


@pytest.fixture
def run():
    if not shutil.which("node"):
        pytest.skip("node not installed")

    def go(steps):
        r = subprocess.run(["node", "-e", FAKES + steps + "\nconsole.log(JSON.stringify(out));", str(EXTENSION)],
                           capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout)
    return go


def test_every_window_with_a_frame_gets_its_corners_again(run):
    out = run("""
ext.cornersLater(); out.atOnce = [...seen];
out.times = [fire()]; out.seen = [...seen];
out.times.push(fire(), fire()); out.left = [timers.length, ext.left()];
""")
    assert out["atOnce"] == [] and out["seen"] == ["files size-changed", "editor size-changed"]
    assert out["times"][0] >= 300 and out["times"] == sorted(out["times"])  # not before the frames have the theme
    assert out["left"] == [0, 0]


def test_a_second_theme_and_the_extension_going_leave_no_timer_twice(run):
    out = run("""
ext.cornersLater(); fire(); ext.cornersLater(); out.again = timers.length;
ext.cornersStop(); out.stopped = timers.length;
""")
    assert out == {"again": 3, "stopped": 0}


def test_it_follows_the_gtk_theme_that_the_frames_have():
    js = EXTENSION.read_text(encoding="utf-8")
    assert "gtkSettings.connect('notify::gtk-theme-name', cornersLater)" in js
    off = js[js.index("\nfunction disable()"):]
    assert "gtkSettings.disconnect(gtkSettingsId)" in off and "cornersStop();" in off
