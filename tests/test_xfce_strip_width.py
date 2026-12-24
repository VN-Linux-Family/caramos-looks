"""Xfce: a bar's strip follows the screen's width.

A bar with a strip ("Cách mép màn hình", "Một thanh nổi") has a picture as wide as the screen was when the look was put
on, full<width>-strip-<name>.png (engine.xfce_strips, wallimg.strip). After another resolution the bar had a gap with
two round ends at the old width. The login step (session.py) now makes the picture again at the screen's width
(xfce.strips_to_screen, wallimg.restretch), and the Control Center of xfce4-caramos-plugin runs the same step when the
screen changes in a session (`session.py strip-width`)."""
import os
import pathlib
import runpy
import subprocess
import sys

import pytest
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "xfce.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import wallimg  # noqa: E402
import xfce  # noqa: E402

NAME = "strip-0123456789ab-ba9876543210.png"
EDGE, HEIGHT = 18, 48


def strip_picture(width):
    """What wallimg.strip's stretched() makes: two ends with a pattern of their own, the middle column repeated."""
    pic = Image.new("RGBA", (width, HEIGHT), (20, 30, 40, 200))
    for x in range(EDGE):
        for y in range(HEIGHT):
            pic.putpixel((x, y), (x * 10, y * 4, 90, 255 if x > y // 3 else 0))
            pic.putpixel((width - 1 - x, y), (y * 5, x * 12, 60, 255 if x > y // 4 else 0))
    return pic


@pytest.fixture
def old(tmp_path):
    path = tmp_path / f"full1280-{NAME}"
    strip_picture(1280).save(path)
    return path


@pytest.fixture
def values(old):
    return {"/panels": ["1", "2"], "/panels/panel-1/background-style": "2",
            "/panels/panel-1/background-image": str(old), "/panels/panel-2/background-style": "1"}


@pytest.fixture
def put(monkeypatch):
    """What is written into xfconf; the screen is 1920 px wide."""
    written = []
    monkeypatch.setattr(xfce, "put", lambda *args: written.append(args))
    monkeypatch.setattr(xfce, "screen_width", lambda: 1920)
    return written


def new_picture(old):
    return [("xfce4-panel", "/panels/panel-1/background-image", "string", str(old.parent / f"full1920-{NAME}"))]


@pytest.mark.parametrize("width", [1920, 1366, 800])
def test_restretch_as_made_at_that_width(old, width):
    new = wallimg.restretch(old, width)
    assert new == old.parent / f"full{width}-{NAME}"
    with Image.open(new) as made:
        assert made.convert("RGBA").tobytes() == strip_picture(width).tobytes()


def test_restretch_what_cannot_be_made(old):
    assert wallimg.restretch(old, 2 * EDGE) is None  # no room for the middle
    assert wallimg.restretch(old.parent / f"full1280-{NAME}.missing", 1920) is None
    assert wallimg.restretch(old, None) is None


def test_another_width_gets_a_new_picture(old, values, put, monkeypatch):
    assert xfce.strips_to_screen(values) == [1]
    assert put == new_picture(old)
    put.clear()  # in a session it asks xfconfd
    monkeypatch.setattr(xfce, "get", lambda channel, prop: values.get(prop) if channel == "xfce4-panel" else None)
    assert xfce.strips_to_screen() == [1]
    assert put == new_picture(old)


def test_the_same_width_or_no_strip_changes_nothing(values, put, monkeypatch):
    for width in (1280, None):  # None: no display
        monkeypatch.setattr(xfce, "screen_width", lambda: width)
        assert xfce.strips_to_screen(values) == []
    asked = []
    monkeypatch.setattr(xfce, "screen_width", lambda: asked.append(1) or 1920)
    assert xfce.strips_to_screen({**values, "/panels/panel-1/background-style": "1"}) == []
    assert xfce.strips_to_screen({**values, "/panels/panel-1/background-image": "/usr/share/backgrounds/a.png"}) == []
    assert xfce.strips_to_screen({}) == []
    assert put == [] and asked == []


@pytest.mark.parametrize("args", [[], ["strip-width"]], ids=["login", "the screen changes"])
def test_the_session_step_does_it(old, values, put, monkeypatch, tmp_path, args):
    """The real session.py: at a login it reads the bars from xfconf's files, in a session it asks xfconfd."""
    home = tmp_path / "home"
    look, channel = home / ".config/caramos/look", home / ".config/xfce4/xfconf/xfce-perchannel-xml"
    look.mkdir(parents=True)
    channel.mkdir(parents=True)
    if args:
        monkeypatch.setattr(xfce, "get", lambda channel, prop: values.get(prop))
    else:
        (channel / "xfce4-panel.xml").write_text(
            '<channel name="xfce4-panel" version="1.0"><property name="panels" type="array"><value type="int" value="1"/>'
            '<property name="panel-1" type="empty"><property name="background-style" type="uint" value="2"/>'
            f'<property name="background-image" type="string" value="{old}"/></property></property></channel>')
    for name, value in (("HOME", home), ("XDG_CONFIG_DIRS", tmp_path / "none")):
        monkeypatch.setenv(name, str(value))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.setattr(xfce, "HOME", home)
    monkeypatch.setattr(xfce, "bars_broken", lambda values: (None, {}))
    monkeypatch.setattr(xfce, "keep_middle_above", lambda count: 0)
    monkeypatch.setattr(xfce, "session_start", lambda: None)
    monkeypatch.setattr(sys, "argv", ["session.py", *args])
    runpy.run_path(str(LOOK / "session.py"), run_name="__main__")
    assert put == [], "an account without a look"
    (look / "active.json").write_text("{}")
    runpy.run_path(str(LOOK / "session.py"), run_name="__main__")
    assert put == new_picture(old)
