"""Cinnamon must live through its calendar applet being put away. The applet makes its UPowerGlib.Client with `new`, which
leaves it without its connection to UPower, and libupower-glib 1.90 reads that connection when the client is freed. Once
the Calendar app had been opened, Cinnamon freed the applet at every change of look and crashed (CaramOS 1.6.0, VM
24/12)."""

import pathlib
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
    monkeypatch.setattr(apply, "cinnamon_eval", lambda js: asked.append("init" if "_upClient.init(null)" in js else js))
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
