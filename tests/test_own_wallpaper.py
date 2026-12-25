"""The person's own wallpaper comes back after a look was tried: on Cinnamon and on Xfce (every monitor), after two looks in
a row, after a logout, by "Hoàn tác" and by picking the look from before again."""
import json
import pathlib
import sys

import pytest

LOOK = pathlib.Path(__file__).resolve().parent.parent / "dist" / "look"
sys.path.insert(0, str(LOOK))

import apply  # noqa: E402
import download  # noqa: E402
import engine  # noqa: E402

KEY = engine.OWN_WALLPAPER_KEY
LOOKS_PICTURE = "file:///w/H%C3%ACnh%20n%E1%BB%81n%20giao%20di%E1%BB%87n/"


@pytest.fixture
def desk(tmp_path, monkeypatch):
    """engine.run() on a Cinnamon that is only its wallpaper: what apply.apply() does with it, nothing else."""
    conf = tmp_path / "look"
    conf.mkdir()
    for name, value in (("CONF", conf), ("ACTIVE", conf / "active.json"), ("HISTORY", conf / "history"),
                        ("PENDING", conf / "pending"), ("LOCK", conf / "lock"), ("APPLYING", conf / "applying"),
                        ("ENGINE_MARK", conf / "engine"), ("REPAIR_OFF", conf / "repair-off"), ("SPIN", conf / "spin"),
                        ("NO_TASKS", conf / "no-tasks"), ("START_HIDDEN", conf / "start-hidden"),
                        ("NOTIFY_SUMMARY", conf / "summary"), ("TITLELESS", conf / "titleless"),
                        ("DAILY_DIR", tmp_path / "Việt Nam mỗi ngày"), ("BUILD", conf / "build"),
                        ("CSS_OUT", conf / "cinnamon.css")):
        monkeypatch.setattr(engine, name, value)
    monkeypatch.setattr(engine, "desktop", lambda: "cinnamon")
    for name in ("ensure_extension", "menu_glass", "write_css", "wallpaper_tone", "wallpaper_top_tone", "notify"):
        monkeypatch.setattr(engine, name, lambda *a, **kw: None)
    monkeypatch.setattr(download, "ensure", lambda *a, **kw: None)
    for name in ("drop_mac_app_tiles", "mac_solid_tray", "round_app_icons", "solid_flameshot_tray"):
        monkeypatch.setattr(apply, name, lambda *a, **kw: None)
    monkeypatch.setattr(apply, "STATE", tmp_path / "state")
    monkeypatch.setattr(apply, "REFRESHED", tmp_path / "state" / "refreshed")
    monkeypatch.setattr(apply, "ORIG", tmp_path / "orig.json")
    monkeypatch.setattr(apply, "wallpapers", lambda: pathlib.Path("/w"))
    monkeypatch.setattr(engine, "for_mode", lambda sel, variant: sel)  # the looks' pictures are not on this disk
    gs = {f"{s} {k}": "'x'" for s, k in apply.GS} | {KEY: "'file:///usr/share/backgrounds/caramos/default.png'"}
    apply.ORIG.write_text(json.dumps({"menu": {}, "pins": [], "calendar": {}, "shadows": {}, "lotus-icons": "Auto",
                                      "gwl": {}, "gs": gs}))
    monkeypatch.setattr(apply, "save_orig", lambda: json.loads(apply.ORIG.read_text()))

    class Desk:
        now = gs[KEY].strip("'")

        def look(self, pid, hand=()):
            p = engine.load_preset(pid)
            engine.run(json.loads(json.dumps(p["modules"])), p["variant"], p.get("pins"), p.get("restore", False),
                       preset_id=pid, hand=hand)
    d = Desk()

    def put(look):
        if look.get("keep-bg"):
            return
        d.now = look["gs"][KEY].strip("'") if "gs" in look else (apply.wallpapers() / look["bg"]).as_uri() \
            if look.get("bg") else look.get("own-bg") or apply.save_orig()["gs"][KEY].strip("'")
    monkeypatch.setattr(apply, "apply", put)
    monkeypatch.setattr(apply, "run", lambda *a, **kw: f"'{d.now}'" if a[-1] == "picture-uri" else "''")
    monkeypatch.setattr(engine, "live_parts", lambda: {"wallpaper": d.now})
    return d


MINE = "file:///h/a/%E1%BA%A3nh%20c%C6%B0%E1%BB%9Bi.png"


def test_my_picture_comes_back_after_a_look_was_tried(desk):
    desk.look("caramos-dark")
    desk.now = MINE  # chosen in Cài đặt > Hình nền
    desk.look("mac-light")
    assert desk.now.startswith(LOOKS_PICTURE)
    engine.undo()
    assert desk.now == MINE


def test_after_two_looks_in_a_row(desk):
    desk.look("caramos-dark")
    desk.now = MINE
    desk.look("mac-light")
    desk.look("win-dark")
    assert json.loads(apply.ORIG.read_text())["gs"][KEY] == f"'{MINE}'"  # on the disk: a logout in between loses nothing
    engine.undo()
    assert desk.now.startswith(LOOKS_PICTURE)
    engine.undo()
    assert desk.now == MINE
    desk.look("win-light")
    desk.look("caramos-dark")  # not by Hoàn tác, by picking the look from before again
    assert desk.now == MINE
    desk.look("mac-dark")
    desk.look(engine.CLASSIC)  # CaramOS cổ điển keeps the person's picture too
    assert desk.now == MINE


def test_a_picture_put_over_a_looks_own(desk):
    """Mine over the macOS look's picture, then the Windows look, then Hoàn tác: the macOS look with mine, as before."""
    desk.look("mac-light")
    desk.now = MINE
    desk.look("win-light")
    assert desk.now != MINE
    engine.undo()
    assert desk.now == MINE and json.loads(engine.ACTIVE.read_text())["preset"] == "mac-light"
    assert engine.by_hand() == {"wallpaper": MINE}  # still "Bạn tự đổi"
    desk.look("mac-light")  # the same look, its own picture wanted
    assert desk.now != MINE
    engine.undo()
    assert desk.now == MINE


def test_a_newer_picture_takes_the_place_of_the_older(desk):
    desk.look("mac-light")
    desk.now = MINE
    desk.look("win-light")
    desk.now = "file:///h/a/hai.png"
    desk.look("mac-dark")
    desk.look("caramos")
    assert desk.now == "file:///h/a/hai.png"


def test_what_looks_and_control_center_put_there_is_not_mine(desk, monkeypatch, tmp_path):
    own = tmp_path / "backgrounds" / "caramos"
    own.mkdir(parents=True)
    for name in ("default.png", "03-sage-mist-2k.jpg", "02-indigo-night-2k.jpg"):
        (own / name).write_bytes(b"x")
    monkeypatch.setattr(engine, "OWN_WALLPAPER_DIRS", (str(own),))
    day, night = (f"file://{own}/{n}" for n in ("default.png", "02-indigo-night-2k.jpg"))
    orig = {"gs": {KEY: f"'{day}'"}}
    own_now = lambda a, now: engine.own_wallpapers(a, orig, {KEY: now})  # noqa: E731
    classic = {"restore": True, "variant": "light"}
    assert own_now(None, f"'{day}'") == {}  # before any look: orig is of just now
    assert own_now(classic, f"'{night}'") == {} == own_now(classic, f"'{day}'")  # Control Center's dark mode
    assert own_now(classic, f"'{MINE}'") == {KEY: f"'{MINE}'"}
    theirs = LOOKS_PICTURE + "a.jpg"
    mac = {"set": {"wallpaper": theirs}, "modules": {}}
    assert own_now(mac, f"'{theirs}'") == {}
    assert own_now(mac, f"'{theirs.replace('/w/', '/usr/share/w/')}'") == {}  # the copy for every account
    assert own_now(mac, f"'{LOOKS_PICTURE}b.jpg'") == {KEY: f"'{LOOKS_PICTURE}b.jpg'"}  # one of them, chosen by hand
    slides = {**mac, "modules": {"wallpaper": {"slideshow": "10"}}}
    assert own_now(slides, f"'{LOOKS_PICTURE}b.jpg'") == {}
    daily = {**mac, "modules": {"wallpaper": {"file": engine.DAILY}}}
    assert own_now(daily, f"'{(engine.DAILY_DIR / '2026-12-24.jpg').as_uri()}'") == {}
    engine.APPLYING.write_text("1")  # a change of look died halfway: that picture is the look's before it
    assert own_now(mac, f"'{LOOKS_PICTURE}b.jpg'") == {}


def test_a_day_photo_that_is_gone_is_the_newest(desk):
    engine.DAILY_DIR.mkdir()
    old, new = (engine.DAILY_DIR / n for n in ("2026-12-01 a.jpg", "2026-12-24 b.jpg"))
    new.write_bytes(b"x")
    desk.look("caramos-dark")
    desk.now = old.as_uri()
    desk.look("mac-light")
    engine.undo()
    assert desk.now == new.as_uri()


def kept():
    return json.loads(apply.ORIG.read_text())["gs"][KEY].strip("'")


@pytest.mark.parametrize("died", [False, True])
@pytest.mark.parametrize("theirs", [None, "file:///h/blurred.jpg"])
def test_a_change_that_stops_halfway_does_not_make_the_looks_picture_mine(desk, monkeypatch, died, theirs):
    """The record names the new look before the desktop has it: the picture of the look before was taken for the
    person's own at the next change, over their real one. theirs: one outside the looks' folder (blurred, "Ảnh khác…")."""
    desk.look("caramos-dark")
    desk.now = MINE
    desk.look("mac-light")
    if theirs:
        a = json.loads(engine.ACTIVE.read_text())
        a["set"]["wallpaper"] = desk.now = theirs
        engine.ACTIVE.write_text(json.dumps(a))
    works = apply.apply

    def stops(look):
        raise RuntimeError("gsettings")
    for _ in range(2):  # twice in a row
        monkeypatch.setattr(apply, "apply", stops)
        with pytest.raises(RuntimeError):
            desk.look("win-dark")
        if died:
            engine.APPLYING.write_text("999999999")
    monkeypatch.setattr(apply, "apply", works)
    desk.look("win-light")
    assert kept() == MINE and not engine.unfinished().exists()
    desk.look("caramos-dark")
    assert desk.now == MINE


def test_a_full_disk_loses_nothing(desk, monkeypatch):
    desk.look("caramos-dark")
    desk.now = MINE
    desk.look("mac-light")
    desk.now = "file:///h/a/hai.png"
    before = apply.ORIG.read_text()

    def full(_fd):
        raise OSError(28, "No space left on device")
    with monkeypatch.context() as m:
        m.setattr(apply.os, "fsync", full)
        with pytest.raises(OSError):
            desk.look("win-dark")
    assert apply.ORIG.read_text() == before and desk.now == "file:///h/a/hai.png"
    assert [f.name for f in apply.ORIG.parent.glob("orig*")] == ["orig.json"]
    desk.look("win-dark")
    assert kept() == "file:///h/a/hai.png"


@pytest.mark.parametrize("record", [None, '{"schema": 1, "pre', "no set"])
def test_a_record_that_says_nothing_of_the_picture(desk, record):
    """No record, one written halfway, one from before looks kept what they set: a picture of the person's is kept,
    a look's is not taken for one."""
    desk.look("caramos-dark")
    desk.now = MINE
    desk.look("mac-light")
    looks = desk.now
    a = json.loads(engine.ACTIVE.read_text())
    del a["set"]
    for now, want in ((looks, MINE), ("file:///h/a/hai.png", "file:///h/a/hai.png")):
        desk.now = now
        if record is None:
            engine.ACTIVE.unlink()
        else:
            engine.ACTIVE.write_text(json.dumps(a) if record == "no set" else record)
        desk.look("win-light")
        assert kept() == want


def test_my_picture_through_light_and_dark_by_the_hour(desk):
    for start in ("mac-light", "caramos", "win-light"):
        desk.look(start)
        desk.now = MINE
        for v in ("dark", "light", "dark"):
            a = json.loads(engine.ACTIVE.read_text())
            engine.run(a["modules"], v, a.get("pins"), preset_id=a.get("preset"), css_late=True)
            assert desk.now == MINE == kept()


def test_every_monitor_of_xfce_gets_its_own_back(tmp_path, monkeypatch):
    import xfce
    at = "/backdrop/screen0/monitor"
    own = {f"{at}0/last-image": "/usr/share/backgrounds/CaramOS/02-indigo-night-2k.jpg",
           f"{at}HDMI-1/workspace0/last-image": "/usr/share/backgrounds/CaramOS/02-indigo-night-2k.jpg",
           f"{at}HDMI-1/workspace1/last-image": "/usr/share/backgrounds/CaramOS/02-indigo-night-2k.jpg"}
    monkeypatch.setattr(xfce, "ORIG", tmp_path / "orig-xfce.json")
    monkeypatch.setattr(engine, "ACTIVE", tmp_path / "active.json")
    monkeypatch.setattr(engine, "APPLYING", tmp_path / "applying")
    now = {**own, f"{at}HDMI-1/workspace0/last-image": "/h/a/một.png", f"{at}DP-2/workspace0/last-image": "/h/a/hai.png",
           f"{at}VGA-1/workspace0/last-image": "/usr/share/backgrounds/xfce/xfce-blue.jpg"}
    monkeypatch.setattr(xfce, "wallpapers", lambda: now)
    engine.ACTIVE.write_text(json.dumps({"restore": False, "set": {"wallpaper": None}, "modules": {}}))
    orig = engine.keep_own_wallpaper({"wallpapers": dict(own)})
    want = dict(now)  # the one plugged in since too: it showed the system's picture before the look, it does so after
    assert orig["wallpapers"] == want == json.loads(xfce.ORIG.read_text())["wallpapers"]
    assert xfce.shown_first(want) == "/h/a/một.png"  # what the desktop shows, not monitor0's
    # The macOS look puts its picture everywhere; one monitor is changed by hand after it.
    theirs = "/w/Hình nền giao diện/Sóng.jpg"
    # A workspace first shown under the look has the picture xfdesktop gives it: nobody chose that one.
    now = {p: theirs for p in now} | {f"{at}DP-2/workspace0/last-image": "/h/a/ba.png",
                                      f"{at}DP-2/workspace1/last-image": "/usr/share/backgrounds/xfce/xfce-blue.jpg"}
    monkeypatch.setattr(xfce, "wallpapers", lambda: now)
    engine.ACTIVE.write_text(json.dumps({"restore": False, "set": {"wallpaper": theirs}, "modules": {}}))
    orig = engine.keep_own_wallpaper(orig)
    assert orig["wallpapers"] == {**want, f"{at}DP-2/workspace0/last-image": "/h/a/ba.png"}


def test_undo_of_the_first_look_goes_back_to_the_dark_desktop(desk, monkeypatch):
    """An account that was dark in Control Center and never had a look: its first look, then Hoàn tác, is dark again."""
    monkeypatch.setattr(apply, "gs_now", lambda s, k: engine.own_set(True)["theme"])
    desk.look("mac-light")
    assert json.loads(engine.history()[-1].read_text())["variant"] == "dark"


def test_the_window_of_a_dark_account_without_a_look_shows_toi(desk, monkeypatch):
    """The same account in the window: before any look, and after Hoàn tác took the record away, it shows "Tối"."""
    gi = pytest.importorskip("gi")
    try:
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        import customize
    except (ValueError, ImportError):
        pytest.skip("GTK 4 not installed")
    monkeypatch.setattr(apply, "gs_now", lambda s, k: engine.own_set(True)["theme"])
    assert not engine.ACTIVE.exists()

    class Page:
        presets = {engine.CLASSIC: engine.load_preset(engine.CLASSIC)}
    assert customize.Window._active_record(Page())["variant"] == "dark"
    assert customize.Window._initial_state(Page())["variant"] == "dark"
