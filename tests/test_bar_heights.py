"""Cinnamon: a look's bars keep the look's heights when the look brings a bar more.

The macOS look has two bars. Picked on a desktop with one, its Dock had a third of it below the edge of the screen, at
that login and at every later one (CaramOS 1.6.0 in a virtual machine, 24/12): the look wrote "panels-enabled" first and
"panels-height" right after it, and Cinnamon, building the second bar, found no height for it. It then takes its own
default and writes the whole list as it had read it (js/ui/panel.js, _getProperty), over the look's.

Cinnamon here is a few lines that do the same: at "panels-enabled" it reads both lists, and what it lacked is written
after everything the look writes without a pause."""
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "apply.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import apply  # noqa: E402
import engine  # noqa: E402

MODS = engine.load_modules()
DEFAULTS = {"panels-height": "40", "panels-autohide": "false"}  # panel.js, DEFAULT_PANEL_VALUES
ONE_BAR = {"panels-enabled": ["1:0:bottom"], "panels-height": ["1:56"], "panels-autohide": ["1:false"]}


class Cinnamon:
    """The three settings, and what Cinnamon does with them while it runs."""

    def __init__(self, settings):
        self.settings, self.late = {key: list(value) for key, value in settings.items()}, {}

    def gset(self, schema, key, value):
        assert schema == "org.cinnamon"
        old, self.settings[key] = self.settings[key], list(value)
        if key == "panels-enabled":
            for bar in {v.split(":")[0] for v in value} - {v.split(":")[0] for v in old}:
                for name, default in DEFAULTS.items():
                    now = self.late.get(name, self.settings[name])
                    if bar not in {v.split(":")[0] for v in now}:
                        self.late[name] = [*now, f"{bar}:{default}"]

    def rest(self):
        """The settings once Cinnamon has done its work."""
        self.settings.update(self.late)
        self.late = {}
        return self.settings


def bars_of(preset):
    p = engine.load_preset(preset)
    out = engine.layout(MODS, engine.resolve(MODS, p["modules"], p["variant"]))
    return {key: out[key] for key in ONE_BAR}


def after(look, before, monkeypatch):
    cinnamon = Cinnamon(before)
    monkeypatch.setattr(apply, "gset", cinnamon.gset)
    monkeypatch.setattr(apply, "gs_same", lambda schema, key, value: cinnamon.settings[key] == value)
    moved = apply.set_bars(look)
    assert moved == (look != before)
    return cinnamon.rest()


def test_the_cinnamon_here_takes_the_heights_back():
    """The fault itself, with the order the look had."""
    look, cinnamon = bars_of("mac-light"), Cinnamon(ONE_BAR)
    for key in ("panels-enabled", "panels-height", "panels-autohide"):
        cinnamon.gset("org.cinnamon", key, look[key])
    assert cinnamon.rest()["panels-height"] == ["1:56", "2:40"]  # as the virtual machine had it


@pytest.mark.parametrize("preset", ["mac-light", "mac-dark", "unity-dark"])
def test_a_look_with_a_bar_more_keeps_its_heights(preset, monkeypatch):
    look = bars_of(preset)
    assert len(look["panels-enabled"]) == 2
    assert after(look, ONE_BAR, monkeypatch) == look


def test_back_to_one_bar(monkeypatch):
    look = bars_of("caramos-dark")
    assert after(look, bars_of("mac-light"), monkeypatch) == look
    assert after(look, look, monkeypatch) == look


def test_the_bars_from_before_a_repair_go_back_the_same_way():
    keys = engine.PANEL_KEYS
    assert max(keys.index(name) for name in DEFAULTS) < keys.index("panels-enabled")
