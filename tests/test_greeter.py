"""Xfce's lock screen options (look/greeter.py): the login screen's clock and the lock screen message drawn on its
picture, written as root through engine.py system greeter (owner, 21/12: "In lên hình nền khoá")."""
import json
import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "greeter.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import engine  # noqa: E402
import greeter  # noqa: E402

CONF = """[Greeter]
background=/usr/share/backgrounds/caramos/default.png
draw-user-backgrounds=false
theme-name=Cinnamon-Delight
cursor-theme-name=Bibata-Modern-Classic-CaramOS
font-name=Be Vietnam Pro 11
"""


def good(**kw):
    return {"show-clock": None, "clock-format": None, "message": "", "width": 1920, "height": 1080, **kw}


def raw(d):
    return json.dumps(d).encode()


# ---------------------------------------------------------------- what the helper takes

def test_the_helper_takes_only_its_keys_with_checked_values():
    assert greeter.check(raw(good(message="  Gọi 0901 234 567  ")))["message"] == "Gọi 0901 234 567"
    assert greeter.check(raw(good(**{"show-clock": True, "clock-format": "%-I:%M:%S %p"})))["show-clock"] is True
    bad = [
        {**good(), "background": "/etc/shadow"},  # no path from the account
        {k: v for k, v in good().items() if k != "width"},
        good(**{"clock-format": "%H:%M; rm -rf /"}),  # only the formats Đồng hồ gives
        good(**{"clock-format": "%H"}),
        good(**{"show-clock": "yes"}),
        good(message="x" * 81),
        good(message="hai\ndòng"),
        good(message="a\x00b"),
        good(message=7),
        good(width=True),
        good(width=100),
        good(height=10 ** 6),
        good(width="1920"),
    ]
    for d in bad:
        with pytest.raises(greeter.Invalid):
            greeter.check(raw(d))
    for junk in (b"[]", b"not json", b"{" + b" " * 5000 + b"}", "\udcff".encode("utf-8", "surrogatepass")):
        with pytest.raises(greeter.Invalid):
            greeter.check(junk)


def test_every_bar_clock_format_is_one_the_helper_takes():
    for hours in ("12", "24"):
        for seconds in (False, True):
            fmt = engine.lock_time_format({"hours": hours, "seconds": seconds})
            assert fmt in greeter.CLOCK_FORMATS


def test_dong_ho_asks_the_login_screen_for_its_clock_and_message():
    sel = {"clock": {"lock_clock": "bar", "hours": "12", "seconds": True, "lock_message": "Máy phòng Kế toán"}}
    assert engine.lock_screen_greeter(sel) == {"show-clock": True, "clock-format": "%-I:%M:%S %p",
                                               "message": "Máy phòng Kế toán"}
    assert engine.lock_screen_greeter({"clock": {"lock_clock": "system"}}) == \
        {"show-clock": None, "clock-format": None, "message": ""}
    # as on Cinnamon: no clock, no message (cinnamon-screensaver's clock.py builds neither)
    assert engine.lock_screen_greeter({"clock": {"lock_clock": "hide", "lock_message": "x"}}) == \
        {"show-clock": False, "clock-format": None, "message": ""}


def test_the_lock_options_are_on_xfce():
    clock = json.loads((LOOK / "modules" / "clock" / "clock" / "module.json").read_text(encoding="utf-8"))
    opts = {o["key"]: o for o in clock["options"]}
    assert not engine.xfce_off(opts["lock_clock"]) and not engine.xfce_off(opts["lock_message"])
    assert opts["lock_message"]["max"] == greeter.MESSAGE_MAX


# ---------------------------------------------------------------- slick-greeter.conf

def test_the_conf_keeps_its_other_lines(tmp_path):
    conf = tmp_path / "slick-greeter.conf"
    conf.write_text("# CaramOS\n" + CONF + "\n[Other]\nshow-clock=keep\n", encoding="utf-8")
    greeter.write_conf({"show-clock": "false", "clock-format": "%H:%M", "background": "/x.png"}, conf)
    text = conf.read_text(encoding="utf-8")
    assert text.startswith("# CaramOS\n[Greeter]\nbackground=/x.png\n")
    for line in CONF.splitlines()[2:]:
        assert line in text
    assert greeter.read_conf(conf)["show-clock"] == "false"
    assert text.endswith("[Other]\nshow-clock=keep\n")
    greeter.write_conf({"show-clock": None, "clock-format": None}, conf)
    assert "clock" not in "".join(k for k in greeter.read_conf(conf))
    assert "show-clock=keep" in conf.read_text(encoding="utf-8")
    assert oct(conf.stat().st_mode & 0o777) == "0o644"
    empty = tmp_path / "none.conf"
    greeter.write_conf({"show-clock": "true"}, empty)
    assert empty.read_text(encoding="utf-8") == "[Greeter]\nshow-clock=true\n"


def picture(path, w=400, h=225):
    import cairo
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    c = cairo.Context(s)
    c.set_source_rgb(0.96, 0.94, 0.86)  # CaramOS's light misty picture
    c.paint()
    s.write_to_png(str(path))
    return path


@pytest.fixture
def box(tmp_path):
    base = picture(tmp_path / "default.png")
    conf = tmp_path / "slick-greeter.conf"
    conf.write_text(CONF.replace("/usr/share/backgrounds/caramos/default.png", str(base)), encoding="utf-8")
    passwd = tmp_path / "passwd"
    passwd.write_text("root:x:0:0::/root:/bin/bash\ncaram:x:1000:1000::/srv/caram:/bin/bash\n"
                      "nobody:x:65534:65534::/:/usr/sbin/nologin\n", encoding="utf-8")
    paths = {"conf_path": conf, "picture": tmp_path / "look" / "login-message.png",
             "state_path": tmp_path / "look" / "login-message.json", "passwd": passwd}
    return base, paths


def test_the_message_goes_on_the_login_screens_picture_and_comes_off_again(box):
    import cairo
    base, p = box
    greeter.apply(greeter.check(raw(good(message="Máy phòng Kế toán", width=1280, height=800))), **p)
    conf = greeter.read_conf(p["conf_path"])
    assert conf["background"] == str(p["picture"])
    img = cairo.ImageSurface.create_from_png(str(p["picture"]))
    assert (img.get_width(), img.get_height()) == (1280, 800)
    assert oct(p["picture"].stat().st_mode & 0o777) == "0o644"
    state = greeter.read_state(p["state_path"])
    assert state == {"base": str(base), "message": "Máy phòng Kế toán", "width": 1280, "height": 800}
    assert "show-clock" not in conf  # "Mặc định của máy": slick-greeter's own clock
    # another message: drawn again on the first picture, not on the one with the old message
    greeter.apply(greeter.check(raw(good(message="Khác", width=1280, height=800))), **p)
    assert greeter.read_state(p["state_path"])["base"] == str(base)
    greeter.apply(greeter.check(raw(good())), **p)
    assert greeter.read_conf(p["conf_path"])["background"] == str(base)
    assert not p["picture"].exists() and not p["state_path"].exists()


def test_the_clock_keys_go_when_back_on_the_machines_default_and_a_hand_set_one_stays(box):
    _, p = box
    greeter.apply(greeter.check(raw(good(**{"show-clock": True, "clock-format": "%H:%M:%S"}))), **p)
    conf = greeter.read_conf(p["conf_path"])
    assert (conf["show-clock"], conf["clock-format"]) == ("true", "%H:%M:%S")
    assert greeter.read_state(p["state_path"]) == {"clock": True}
    greeter.apply(greeter.check(raw(good())), **p)
    conf = greeter.read_conf(p["conf_path"])
    assert "show-clock" not in conf and "clock-format" not in conf
    greeter.write_conf({"show-clock": "false"}, p["conf_path"])  # an admin's own
    greeter.apply(greeter.check(raw(good())), **p)
    assert greeter.read_conf(p["conf_path"])["show-clock"] == "false"


def test_nothing_is_asked_when_the_login_screen_has_it(box):
    _, p = box
    want = {"show-clock": False, "clock-format": None, "message": "Gọi 0901"}
    conf, state = greeter.read_conf(p["conf_path"]), greeter.read_state(p["state_path"])
    assert greeter.differs(want, (1280, 800), conf, state)
    greeter.apply(greeter.check(greeter.request(want, (1280, 800)).encode()), **p)
    conf, state, pic = greeter.read_conf(p["conf_path"]), greeter.read_state(p["state_path"]), p["picture"]
    assert not greeter.differs(want, (1280, 800), conf, state, pic)
    assert greeter.differs(want, (1920, 1080), conf, state, pic)  # another screen: drawn again for it
    assert greeter.differs({**want, "message": "khác"}, (1280, 800), conf, state, pic)
    # slick-greeter's own clock, or one set by hand, is "Mặc định của máy": nothing to ask for it
    assert not greeter.differs({"show-clock": None, "clock-format": None, "message": ""}, (1280, 800),
                               {"show-clock": "false"}, {}, pic)


# ---------------------------------------------------------------- the place of the message

def test_the_message_is_where_cinnamon_puts_it_clear_of_the_login_box():
    import cairo
    ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_RGB24, 10, 10))
    # slick-greeter's box on the screens measured (VM shots, 21/12): 324-436 at 800 px high, 484-596 at 1080
    assert (greeter.box_bottom(800), greeter.box_bottom(1080)) == (436, 596)
    for w, h in ((1920, 1080), (1280, 800), (1366, 768)):
        lo, cx, cy = greeter.cinnamon_place(ctx, w, h, "Máy phòng Kế toán")
        ink = lo.get_pixel_extents()[0]
        assert abs(cx + ink.x + ink.width / 2 - w / 6) <= 2  # the middle of the left third (stage.py)
        assert h / 2 < cy < h / 2 + h / 6  # under the clock, which is in the middle (stage.py: CENTER)
        for rows in (0, 3):
            _, x, y = greeter.layout(ctx, w, h, "Máy phòng Kế toán", rows)
            assert x == cx and y >= cy
            backing_top = y + ink.y - greeter.BACKING_PAD[0]
            assert backing_top >= greeter.box_bottom(h) + rows * greeter.GRID + greeter.BACKING_GAP
            if rows == 0 and h in (800, 1080):  # the screens measured: Cinnamon's is 3 and 6 px under the box
                assert y - cy <= 16
    # the account's text is text: no markup in it is read
    lo, _, _ = greeter.layout(ctx, 1920, 1080, "<b>a</b> & b", 0)
    assert lo.get_text() == "<b>a</b> & b"


def test_the_fonts_are_cinnamons_and_smaller_on_a_low_screen():
    t, d, m = greeter.fonts(1080)
    assert (t.get_size(), d.get_size(), m.get_size()) == (64 * 1024, 24 * 1024, 14 * 1024)
    assert greeter.fonts(800)[2].get_size() == int(14 * 1024 * .66)
    assert greeter.fonts(999)[0].get_size() < greeter.fonts(1000)[0].get_size()


def test_accounts_are_counted_as_slick_greeter_lists_them(tmp_path):
    f = tmp_path / "passwd"
    f.write_text("root:x:0:0::/root:/bin/bash\na:x:1000:1000::/h:/bin/bash\nb:x:1001:1001::/h:/usr/bin/zsh\n"
                 "c:x:1002:1002::/h:/usr/sbin/nologin\nd:x:999:999::/h:/bin/bash\nbad line\n", encoding="utf-8")
    assert greeter.accounts(f) == 2
    assert greeter.accounts(tmp_path / "none") == 1


def test_engine_system_greeter_needs_root_and_takes_no_arguments():
    r = subprocess.run([sys.executable, "-I", str(LOOK / "engine.py"), "system", "greeter", "x"],
                       capture_output=True, text=True)
    assert r.returncode != 0 and "greeter" in r.stderr
    if os.geteuid() != 0:
        r = subprocess.run([sys.executable, "-I", str(LOOK / "engine.py"), "system", "greeter"],
                           capture_output=True, text=True, input="{}")
        assert r.returncode == engine.NOT_ROOT
