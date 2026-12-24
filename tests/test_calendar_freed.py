"""Cinnamon must live through its calendar applet being put away. The applet makes its UPowerGlib.Client with `new`, which
leaves it without its connection to UPower, and libupower-glib 1.90 reads that connection when the client is freed. Once
the Calendar app had been opened, Cinnamon freed the applet at every change of look and crashed (CaramOS 1.6.0, VM
24/12)."""

import json
import pathlib
import shutil
import subprocess
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "dist" / "look"
sys.path.insert(0, str(LOOK))

import apply  # noqa: E402
import engine  # noqa: E402

BAR = ["panel1:right:0:calendar@cinnamon.org:7"]


@pytest.fixture
def cinnamon(monkeypatch):
    """What Cinnamon is asked to do, in order."""
    asked = []
    monkeypatch.setattr(apply, "LIVE", True)
    monkeypatch.setattr(apply, "gs_same", lambda *a: False)
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: asked.append("init" if ".init(null)" in js else js))
    monkeypatch.setattr(apply, "cinnamon_call", lambda method, sig, args: asked.append((method, args[0])))
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: asked.append(tuple(cmd[2:4])))
    return asked


@pytest.mark.parametrize("key, value", [("enabled-applets", BAR), ("panels-enabled", ["1:0:bottom"])])
def test_the_calendar_is_made_whole_before_the_bars_change(cinnamon, key, value):
    apply.gset("org.cinnamon", key, value)
    assert cinnamon == ["init", ("org.cinnamon", key)]


def test_the_calendar_is_made_whole_before_it_loads_again(cinnamon):
    apply.dbus("ReloadXlet", "(ss)", ("calendar@cinnamon.org", "APPLET"))
    assert cinnamon == ["init", ("ReloadXlet", "calendar@cinnamon.org")]


@pytest.mark.skipif(not shutil.which("node"), reason="node is unavailable")
def test_a_client_is_made_whole_once(monkeypatch):
    """A second init() makes a second connection and loses the first, which still knows the client after it is freed:
    Cinnamon crashed at the next word from UPower, the charger pulled out (VM, 24/12)."""
    asked = []
    monkeypatch.setattr(apply, "LIVE", True)
    monkeypatch.setattr(apply, "cinnamon_eval", asked.append)
    apply.calendar_can_go()
    script = """const times = [];
class Client {
    constructor(n) { this.n = n; }
    init() { times[this.n] = (times[this.n] || 0) + 1; if (this.n === 1) throw new Error('no UPower'); }
    static new(n) { return new Client(n); }
}
const UPowerGlib = {Client};
class Stock { constructor(n) { this._upClient = new UPowerGlib.Client(n); } }
class Mended { constructor(n) { this._upClient = UPowerGlib.Client.new(n); } }
const running = [new Stock(0), new Stock(1), new Mended(2), {}];
const found = uuid => uuid === 'calendar@cinnamon.org' ? running : [];
const imports = {ui: {appletManager: {getRunningInstancesForUuid: found}}};
const js = %s;
eval(js); eval(js); running.push(new Stock(3)); eval(js);
console.log(JSON.stringify(times));""" % json.dumps(asked[0])
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [1, 1, None, 1]


def test_other_settings_and_applets_ask_nothing_more(cinnamon):
    apply.gset("org.cinnamon", "panels-height", ["1:48"])
    apply.dbus("ReloadXlet", "(ss)", ("notifications@cinnamon.org", "APPLET"))
    assert "init" not in cinnamon


def test_undoing_a_repair_does_it_too(cinnamon, monkeypatch, tmp_path):
    monkeypatch.setattr(engine, "CONF", tmp_path)
    monkeypatch.setattr(engine, "REPAIR_OFF", tmp_path / "off")
    monkeypatch.setattr(engine, "REPAIRED", tmp_path / "repaired")
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    engine.REPAIRED.write_text('{"enabled-applets": "[]"}', encoding="utf-8")
    assert engine.repair_undo()
    assert cinnamon == ["init", ("org.cinnamon", "enabled-applets")]


def test_undoing_a_repair_does_it_before_each_write(cinnamon, monkeypatch, tmp_path):
    """The first write can build the calendar anew, and the next one take that one off."""
    monkeypatch.setattr(engine, "CONF", tmp_path)
    monkeypatch.setattr(engine, "REPAIR_OFF", tmp_path / "off")
    monkeypatch.setattr(engine, "REPAIRED", tmp_path / "repaired")
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    engine.REPAIRED.write_text('{"enabled-applets": "[]", "panels-enabled": "[]"}', encoding="utf-8")
    assert engine.repair_undo()
    assert cinnamon[::2] == ["init", "init"]
    assert {c[1] for c in cinnamon[1::2]} == {"enabled-applets", "panels-enabled"}


def test_a_cinnamon_that_does_not_answer_stops_nothing(cinnamon, monkeypatch):
    def gone(js):
        raise RuntimeError("no Cinnamon")
    monkeypatch.setattr(apply, "cinnamon_eval", gone)
    apply.gset("org.cinnamon", "enabled-applets", BAR)
    assert cinnamon == [("org.cinnamon", "enabled-applets")]


def test_outside_a_session_cinnamon_is_not_asked(cinnamon, monkeypatch):
    monkeypatch.setattr(apply, "LIVE", False)
    apply.gset("org.cinnamon", "enabled-applets", BAR)
    assert "init" not in cinnamon
