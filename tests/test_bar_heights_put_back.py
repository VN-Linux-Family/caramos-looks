"""Cinnamon: an account whose second bar got Cinnamon's height from CaramOS 1.6.0 gets the look's back, once.

engine.refresh does it at the first login after the update, before Cinnamon starts (engine.heights_again);
test_bar_heights.py has the fault itself. Everything else stays as it is: what a person set by hand, another desktop, an
account without a look. The dconf here is the real one, on a D-Bus of its own."""
import ast
import json
import os
import shutil
import subprocess
import sys

import pytest

from test_bar_heights import LOOK, MODS, ONE_BAR, Cinnamon, bars_of, engine

pytestmark = pytest.mark.skipif(not (shutil.which("dconf") and shutil.which("dbus-run-session")),
                                reason="no dconf or no dbus-run-session")

KEYS = ("panels-height", "panels-autohide", "panels-enabled")
PRESETS = sorted(p.stem for p in engine.PRESETS.glob("*.json"))
TWO_BARS = ["mac-dark", "mac-light", "unity-dark", "unity-light"]
# The engine's own refresh, without the parts that need a Cinnamon or make pictures.
RUN = """
import pathlib, sys
from unittest import mock
sys.path.insert(0, sys.argv[1])
import apply, engine
apply.APPLETS = (apply.APPLETS[0], pathlib.Path(sys.argv[3]))
with mock.patch.object(engine, "desktop", return_value=sys.argv[2]), mock.patch.object(engine, "extension_files"), \\
        mock.patch.object(engine, "refresh_glass"), mock.patch.object(engine, "refresh_layer"), \\
        mock.patch("xfce.parts_here", return_value=True), \\
        mock.patch.multiple(apply, refresh_copies=lambda: [], drop_mac_app_tiles=mock.DEFAULT,
                            mac_solid_tray=mock.DEFAULT, round_app_icons=mock.DEFAULT):
    engine.refresh()
"""
# The engine's own run() back to CaramOS's look, without what it changes on a desktop.
CHOOSE = """
import sys
from unittest import mock
sys.path.insert(0, sys.argv[1])
import apply, engine
with mock.patch.object(engine, "desktop", return_value=sys.argv[2]), mock.patch("autodark.off"), \\
        mock.patch("xfce.save_orig", return_value={}), mock.patch("xfce.caramos_look", return_value={}), \\
        mock.patch("download.prune"), mock.patch.multiple(engine, compose=lambda *a, **k: ("", ""),
            wallpaper_path=lambda *a: None, apply_xfce=mock.DEFAULT, ensure_extension=mock.DEFAULT, write_css=mock.DEFAULT), \\
        mock.patch.multiple(apply, save_orig=lambda: {}, caramos=mock.DEFAULT, apply=mock.DEFAULT):
    engine.run({}, "light", restore=True)
"""


def look_of(preset, **options):
    """The look as active.json and history have it; options: of its taskbar."""
    p = engine.load_preset(preset)
    return {"schema": 1, "preset": preset, "restore": False, "variant": p["variant"],
            "modules": {**p["modules"], "taskbar": {**p["modules"]["taskbar"], **options}}}


def bars(look):
    out = engine.layout(MODS, engine.resolve(MODS, look["modules"], look["variant"]))
    return {key: out[key] for key in KEYS}


def crooked(look, before=ONE_BAR):
    """What Cinnamon left when 1.6.0 set the look on a desktop with the bars `before`."""
    cinnamon = Cinnamon(before)
    for key in ("panels-enabled", "panels-height", "panels-autohide"):
        cinnamon.gset("org.cinnamon", key, bars(look)[key])
    return cinnamon.rest()


MAC = look_of("mac-dark")
RIGHT, CROOKED = bars(MAC), crooked(MAC)


class Account:
    def __init__(self, tmp):
        self.home, self.keys, self.applets = tmp / "home", tmp / "keys", tmp / "cinnamon/applets"
        self.conf = self.home / ".config/caramos/look"
        self.state = self.home / ".local/share/caramos/look"
        self.path = os.environ["PATH"]
        for folder in (self.conf / "history", self.home / ".config/dconf", self.keys, self.applets / "Cinnamenu@json"):
            folder.mkdir(parents=True)

    def use(self, look):
        text = look if isinstance(look, str) else json.dumps(look)
        (self.conf / "active.json").write_text(text, encoding="utf-8")

    def had(self, *looks):
        for n, look in enumerate(looks, start=1):
            (self.conf / f"history/{n:06d}.json").write_text(json.dumps(look), encoding="utf-8")

    def session(self, *command):
        return subprocess.run(["dbus-run-session", "--", *map(str, command)], check=True, capture_output=True, text=True,
                              timeout=60, env={"PATH": self.path, "HOME": str(self.home), "LC_ALL": "C.UTF-8"})

    def login(self, values=None, desktop="cinnamon"):
        """The bars after the login, when they were `values` before it. What refresh() said is in self.said."""
        if values is not None:
            text = "[org/cinnamon]\n" + "".join(f"{k}={v}\n" for k, v in values.items())
            (self.keys / "user").write_text(text, encoding="utf-8")
            subprocess.run(["dconf", "compile", self.home / ".config/dconf/user", self.keys], check=True)
        refreshed = self.state / "refreshed"
        refreshed.unlink(missing_ok=True)
        said = self.session(sys.executable, "-IB", "-c", RUN, LOOK, desktop, self.applets).stderr
        self.said = "".join(line + "\n" for line in said.splitlines() if not line.startswith("dbus-daemon["))
        assert refreshed.exists(), "the next login would try again"
        lines = self.session("dconf", "dump", "/org/cinnamon/").stdout.splitlines()
        return {k: ast.literal_eval(v) for k, _, v in (line.partition("=") for line in lines) if k in KEYS}


@pytest.fixture
def account(tmp_path):
    return Account(tmp_path)


def test_the_machines_own_values(account):
    """As a virtual machine with 1.6.0 had them."""
    account.use(MAC)
    assert CROOKED == {"panels-height": ["1:56", "2:40"], "panels-autohide": ["1:false", "2:false"],
                       "panels-enabled": ["1:0:bottom", "2:0:top"]}
    assert account.login(CROOKED) == {"panels-height": ["1:84", "2:26"], "panels-autohide": ["1:intel", "2:false"],
                                      "panels-enabled": ["1:0:bottom", "2:0:top"]}
    assert account.said == ""


def test_the_looks_with_two_bars():
    assert [p for p in PRESETS if len(bars_of(p)["panels-enabled"]) == 2] == TWO_BARS


@pytest.mark.parametrize("new", TWO_BARS)
def test_every_look_that_brings_a_bar_from_every_look_with_one(new):
    """Without a login each: which pairs of lists the engine takes for Cinnamon's."""
    look = bars_of(new)
    for old in PRESETS:
        now = bars_of(old) if old in TWO_BARS else crooked(look_of(new), bars_of(old))
        assert engine.cinnamon_wrote(MODS, look, now) == (old not in TWO_BARS), old


def test_from_a_look_of_the_persons_own(account):
    """A bar with a height and a hiding no look of CaramOS has: the history knows it."""
    mac, own = look_of("mac-light"), look_of("caramos", pad=15, autohide="true")
    assert (bars(own)["panels-height"], bars(own)["panels-autohide"]) == (["1:70"], ["1:true"])
    now = crooked(mac, bars(own))
    assert (now["panels-height"], now["panels-autohide"]) == (["1:70", "2:40"], ["1:true", "2:false"])
    account.use(mac)
    account.had(own)
    assert account.login(now) == bars(mac)


def test_a_broken_record_in_the_history(account):
    """Those before the one that explains the bars: CaramOS's own looks do not (they are looked at first)."""
    own = look_of("caramos", pad=15)
    account.use(MAC)
    account.had({"modules": 5, "variant": "light"}, [], {"restore": True}, own)
    assert account.login(crooked(MAC, bars(own))) == RIGHT


def test_a_write_that_fails_is_tried_again_after_the_next_update(account, tmp_path, monkeypatch):
    account.use(MAC)
    shim = tmp_path / "bin/dconf"
    shim.parent.mkdir()
    shim.write_text(f'#!/bin/sh\n[ "$1" != load ] || exit 1\nexec {shutil.which("dconf")} "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    with monkeypatch.context() as m:
        m.setattr(account, "path", f"{shim.parent}:{account.path}")
        assert account.login(CROOKED) == CROOKED
    assert "the heights of the look's bars stay as they are" in account.said
    assert account.login() == RIGHT


def test_bars_that_a_purge_set_aside(account):
    """Looked at once they are back (apply.put_back_set_aside), not at a login on Mint's desktop in between."""
    account.use(MAC)
    aside = account.home / ".config/dconf/user.caramos-removed"
    aside.write_text("[org/cinnamon]\n" + "".join(f"{k}={v}\n" for k, v in CROOKED.items()), encoding="utf-8")
    (account.applets / "Cinnamenu@json").rmdir()
    assert account.login({"panels-height": ["1:40"]}) == {"panels-height": ["1:40"]}
    (account.applets / "Cinnamenu@json").mkdir()
    assert account.login() == RIGHT


@pytest.mark.parametrize("values", [
    pytest.param(RIGHT, id="nothing wrong"),
    pytest.param({**RIGHT, "panels-height": ["1:72", "2:26"]}, id="a Dock of another height"),
    pytest.param({**RIGHT, "panels-height": ["1:84", "2:40"]}, id="a top bar of 40"),
    pytest.param({**RIGHT, "panels-height": ["1:56", "2:40"]}, id="both heights, the Dock hides as in the look"),
    pytest.param({**RIGHT, "panels-autohide": ["1:false", "2:false"]}, id="a Dock that stays"),
    pytest.param({**CROOKED, "panels-height": ["1:60", "2:40"]}, id="a height no look has"),
    pytest.param({**CROOKED, "panels-height": ["1:56", "2:44"]}, id="the top bar made higher"),
    pytest.param({**CROOKED, "panels-autohide": ["1:true", "2:false"]}, id="the Dock set to hide"),
    pytest.param({"panels-height": ["1:56", "2:40", "3:40"], "panels-autohide": ["1:false", "2:false", "3:false"],
                  "panels-enabled": [*RIGHT["panels-enabled"], "3:0:left"]}, id="a third bar"),
    pytest.param({**CROOKED, "panels-enabled": ["1:0:bottom"]}, id="a bar taken away"),
    pytest.param({**CROOKED, "panels-enabled": ["1:0:left", "2:0:top"]}, id="the bars at other edges"),
])
def test_the_persons_own_stay(values, account):
    account.use(MAC)
    account.had(engine.OWN)
    assert account.login(values) == values
    assert account.said == ""


@pytest.mark.parametrize("look", [
    pytest.param(None, id="no look"),
    pytest.param(engine.OWN, id="CaramOS's own"),
    pytest.param(look_of("caramos-dark"), id="one bar"),
])
def test_who_has_no_such_look(look, account):
    if look:
        account.use(look)
    assert account.login(CROOKED) == CROOKED
    assert account.said == ""


def test_not_on_xfce(account):
    """Nothing is written there, the mark neither: a later refresh on Cinnamon still puts the heights right."""
    account.use(MAC)
    assert account.login(CROOKED, "xfce") == CROOKED
    assert account.login() == RIGHT


def test_once(account):
    """Whoever sets the very same values afterwards keeps them, through every later update."""
    account.use(MAC)
    assert account.login(CROOKED) == RIGHT
    assert account.login() == RIGHT
    assert account.login(CROOKED) == CROOKED


def test_a_look_chosen_since_needs_no_look_at_its_heights(account):
    """apply.set_bars() writes them right: what stands there later is the person's. A look on Xfce says nothing."""
    for desktop, seen in (("xfce", False), ("cinnamon", True)):
        account.session(sys.executable, "-IB", "-c", CHOOSE, LOOK, desktop)
        assert (account.state / "refreshed").exists()
        assert (account.state / "bar-heights-seen").exists() == seen, desktop
    account.use(MAC)
    assert account.login(CROOKED) == CROOKED


@pytest.mark.parametrize("text", ["{", '{"restore": false}', '{"modules": 5, "variant": "dark"}'])
def test_a_broken_record_of_the_look_does_not_stop_the_login(text, account):
    account.use(text)
    assert account.login(CROOKED) == CROOKED
    assert "the heights of the look's bars stay as they are" in account.said
    account.use(MAC)  # mended since: the next update's refresh looks again
    assert account.login() == RIGHT
