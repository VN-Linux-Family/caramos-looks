"""Sáng hay tối: "Tự động" (look/autodark.py, auto-dark.sh, engine.py auto-dark)."""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = ROOT / "dist/look"  # what is installed (make test builds it), as the other tests
sys.path.insert(0, str(LOOK))
import autodark  # noqa: E402
import engine  # noqa: E402

HCM = (10.75, 106.6667)  # zone1970.tab: Asia/Ho_Chi_Minh +1045+10640


@pytest.fixture(autouse=True)
def vietnam_time():
    was = os.environ.get("TZ")
    os.environ["TZ"] = "Asia/Ho_Chi_Minh"
    time.tzset()
    yield
    if was is None:
        os.environ.pop("TZ", None)
    else:
        os.environ["TZ"] = was
    time.tzset()


def at(day, hm):
    h, m = (int(x) for x in hm.split(":"))
    return datetime.datetime(*day, h, m).timestamp()


def hhmm(t):
    return datetime.datetime.fromtimestamp(t).strftime("%H:%M")


def test_the_sun_rises_and_sets_as_tables_say():
    """Sài Gòn on 16/12: sunrise 06:03, sunset 17:33 (timeanddate.com); NOAA's equations within a few minutes."""
    rise, down = autodark.sun(datetime.date(2026, 12, 16), *HCM)
    assert abs(rise - at((2026, 12, 16), "06:03")) < 300 and abs(down - at((2026, 12, 16), "17:33")) < 300
    # Hà Nội's coordinates, in June: later sunset, earlier sunrise.
    rise, down = autodark.sun(datetime.date(2026, 6, 21), 21.03, 105.85)
    assert abs(rise - at((2026, 6, 21), "05:12")) < 300 and abs(down - at((2026, 6, 21), "18:42")) < 300
    assert autodark.sun(datetime.date(2026, 12, 16), 78.2, 15.6) is None  # Svalbard's polar night


def test_time_zone_coordinates_follow_tzdata_links(tmp_path, monkeypatch):
    zones = tmp_path / "zone1970.tab"
    zones.write_text("# comment\nVN\t+1045+10640\tAsia/Ho_Chi_Minh\nUS\t+404251-0740023\tAmerica/New_York\n")
    links = tmp_path / "tzdata.zi"
    links.write_text("Z Asia/Ho_Chi_Minh 7:6:40 - LMT 1906 Jul\nL Asia/Ho_Chi_Minh Asia/Saigon\n")
    monkeypatch.setattr(autodark, "ZONES", zones)
    monkeypatch.setattr(autodark, "TZDATA", links)
    lat, lon = autodark.coordinates("Asia/Saigon")
    assert round(lat, 3) == 10.75 and round(lon, 3) == 106.667
    lat, lon = autodark.coordinates("America/New_York")
    assert round(lat, 3) == 40.714 and round(lon, 3) == -74.006
    assert autodark.coordinates("Europe/Nowhere") is None
    monkeypatch.setenv("TZ", ":Asia/Saigon")
    assert autodark.zone_name() == "Asia/Saigon"


def test_light_and_dark_by_the_hours_picked():
    picked = {"dark": "19:00", "light": "07:00"}
    day = (2026, 12, 16)
    assert autodark.now_and_next(picked, at(day, "12:00"), None) == ("light", at(day, "19:00"))
    assert autodark.now_and_next(picked, at(day, "19:00"), None) == ("dark", at((2026, 12, 17), "07:00"))
    assert autodark.now_and_next(picked, at(day, "03:00"), None) == ("dark", at(day, "07:00"))
    assert autodark.now_and_next(picked, at(day, "07:00"), None) == ("light", at(day, "19:00"))


def test_light_and_dark_by_the_sun_and_without_it():
    day = (2026, 12, 16)
    want, when = autodark.now_and_next(autodark.DEFAULT, at(day, "17:00"), HCM)
    assert want == "light" and "17:28" <= hhmm(when) <= "17:38"
    want, when = autodark.now_and_next(autodark.DEFAULT, at(day, "18:00"), HCM)
    assert want == "dark" and "05:58" <= hhmm(when) <= "06:08"
    assert autodark.today(autodark.DEFAULT, at(day, "12:00"), HCM)[1] == hhmm(autodark.sun(datetime.date(*day), *HCM)[1])
    # No coordinates (a zone not in the table), or a polar night: 18:00 and 06:00.
    assert autodark.now_and_next(autodark.DEFAULT, at(day, "17:00"), None) == ("light", at(day, "18:00"))
    assert autodark.today(autodark.DEFAULT, at(day, "12:00"), (78.2, 15.6)) == ("06:00", "18:00")
    # The sun for one, an hour for the other.
    assert autodark.today({"dark": "21:00", "light": autodark.SUN}, at(day, "12:00"), HCM)[1] == "21:00"


def test_only_hours_offered_are_kept():
    assert autodark.clean({"dark": "19:00", "light": "sun"}) == {"dark": "19:00", "light": "sun"}
    assert autodark.clean({}) == autodark.DEFAULT
    for bad in (None, True, "sun", {"dark": "03:00"}, {"light": "19:00"}):
        assert autodark.clean(bad) is None


def test_on_writes_the_timer_once_and_off_leaves_nothing(tmp_path, auto_dark_units):
    calls, conf = auto_dark_units, tmp_path / "conf"
    autodark.off(conf)
    assert calls == []  # it was off: no systemctl
    autodark.on(conf, {"dark": "19:00", "light": "07:00"}, now=at((2026, 12, 16), "12:00"))
    assert json.loads((conf / "auto-dark.json").read_text()) == {"dark": "19:00", "light": "07:00"}
    assert (conf / "auto-dark.next").read_text() == f"{int(at((2026, 12, 16), '19:00'))}\n"
    timer = (autodark.UNITS / "caramos-look-auto-dark.timer").read_text()
    assert "OnCalendar=*:0/5\n" in timer and "AccuracySec=1min\n" in timer and "Persistent=true\n" in timer
    service = (autodark.UNITS / "caramos-look-auto-dark.service").read_text()
    assert f"ExecStart=/bin/sh {LOOK / 'auto-dark.sh'}\n" in service and "Type=oneshot" in service
    assert calls == [("daemon-reload",), ("enable", "--now", "caramos-look-auto-dark.timer")]
    (autodark.UNITS / "timers.target.wants").mkdir()
    (autodark.UNITS / "timers.target.wants" / "caramos-look-auto-dark.timer").touch()  # what enable does
    calls.clear()
    autodark.on(conf, {"dark": "sun", "light": "sun"})
    assert calls == []  # the same timer, enabled: only the settings and the next time change
    autodark.off(conf)
    assert calls == [("disable", "--now", "caramos-look-auto-dark.timer"), ("daemon-reload",)]
    assert not [p for p in autodark.UNITS.glob("caramos-look-auto-dark*")] and not list(conf.glob("auto-dark*"))


@pytest.fixture
def auto_conf(tmp_path, monkeypatch):
    conf = tmp_path / "conf"
    conf.mkdir()
    monkeypatch.setattr(engine, "CONF", conf)
    monkeypatch.setattr(engine, "ACTIVE", conf / "active.json")
    monkeypatch.setattr(engine, "LOCK", conf / "lock")
    (conf / "active.json").write_text(json.dumps({"preset": "mac-light", "variant": "light", "modules": {}}))
    switched = []
    monkeypatch.setattr(engine, "switch_variant", lambda v: switched.append(v) or True)
    return conf, switched


def test_the_switch_when_due(auto_conf, monkeypatch):
    conf, switched = auto_conf
    autodark.on(conf, {"dark": "19:00", "light": "07:00"})
    autodark.write_next(conf, time.time() + 600)
    engine.auto_dark_now()
    assert switched == []  # not due yet (the login check and the timer at once)
    autodark.write_next(conf, time.time() - 1)
    monkeypatch.setattr(autodark, "now_and_next", lambda picked: ("dark", 2000000000))
    engine.auto_dark_now()
    assert switched == ["dark"] and (conf / "auto-dark.next").read_text() == "2000000000\n"


def test_no_switch_while_a_look_is_being_applied(auto_conf):
    import fcntl
    conf, switched = auto_conf
    autodark.on(conf, autodark.DEFAULT)
    autodark.write_next(conf, time.time() - 1)
    with open(engine.LOCK, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)  # CaramOS Looks applying (engine.locked)
        engine.auto_dark_now()
    assert switched == [] and autodark.due(conf)  # the next check, 5 minutes later, switches
    engine.auto_dark_now()
    assert len(switched) == 1 and not autodark.due(conf)


def test_a_failed_switch_waits_an_hour(auto_conf, monkeypatch):
    conf, _ = auto_conf
    autodark.on(conf, autodark.DEFAULT)
    autodark.write_next(conf, time.time() - 1)

    def broken(v):
        raise RuntimeError("gsettings")
    monkeypatch.setattr(engine, "switch_variant", broken)
    with pytest.raises(RuntimeError):
        engine.auto_dark_now()
    assert abs(int((conf / "auto-dark.next").read_text()) - (time.time() + 3600)) < 5


def test_caramos_own_look_takes_auto_away(auto_conf, monkeypatch):
    conf, _ = auto_conf
    autodark.on(conf, autodark.DEFAULT)
    autodark.write_next(conf, time.time() - 1)
    monkeypatch.setattr(engine, "switch_variant", lambda v: False)
    engine.auto_dark_now()
    assert not list(conf.glob("auto-dark*")) and not list(autodark.UNITS.glob("caramos-look-auto-dark*"))


def test_apply_turns_auto_on_and_off(auto_conf, monkeypatch):
    conf, _ = auto_conf
    ran = []
    monkeypatch.setattr(engine, "run", lambda modules, variant, pins, restore, **kw: ran.append((variant, restore)))
    monkeypatch.setattr(autodark, "now_and_next", lambda picked, now=None: ("dark", time.time() + 99))
    monkeypatch.setattr(engine, "with_variant", lambda mods, a, v: {**a, "variant": v})
    look = {"preset": "mac-light", "variant": "light", "modules": {}}
    engine.apply_look({**look, "auto": {"dark": "sun", "light": "sun"}}, hand=())
    assert ran[-1] == ("dark", False)  # the hour turned while CaramOS Looks was open: dark now
    assert autodark.settings(conf) == autodark.DEFAULT
    engine.apply_look(look, hand=())  # an older record, without "auto": as it was
    assert autodark.settings(conf) == autodark.DEFAULT and ran[-1] == ("light", False)
    engine.apply_look({**look, "auto": None}, hand=())  # Sáng or Tối picked
    assert autodark.settings(conf) is None and not (conf / "auto-dark.next").exists()
    engine.apply_look({**look, "auto": {"dark": "19:00"}}, hand=())
    engine.apply_look({**look, "restore": True, "auto": {"dark": "19:00"}}, hand=())  # CaramOS cổ điển
    assert autodark.settings(conf) is None and not list(autodark.UNITS.glob("caramos-look-auto-dark*"))


def script_run(tmp_path, next_text, display=":0", invocation=None):
    home = tmp_path / "home"
    conf = home / ".config/caramos/look"
    conf.mkdir(parents=True, exist_ok=True)
    if next_text is not None:
        (conf / "auto-dark.next").write_text(next_text)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "python-ran"
    log.unlink(missing_ok=True)
    (bin_dir / "python3").write_text(f"#!/bin/sh\necho \"$@\" > {log}\n")
    (bin_dir / "python3").chmod(0o755)
    (bin_dir / "systemd-run").write_text(f"#!/bin/sh\necho systemd-run \"$@\" > {log}\n")
    (bin_dir / "systemd-run").chmod(0o755)
    env = {"HOME": str(home), "PATH": f"{bin_dir}:/usr/bin:/bin", **({"DISPLAY": display} if display else {}),
           **({"INVOCATION_ID": invocation} if invocation else {})}
    subprocess.run(["/bin/sh", str(LOOK / "auto-dark.sh")], env=env, check=True)
    return log.read_text().split() if log.exists() else None


def test_the_five_minute_check_starts_python_only_when_due(tmp_path):
    assert script_run(tmp_path, None) is None
    assert script_run(tmp_path, f"{int(time.time()) + 300}\n") is None
    assert script_run(tmp_path, "soon\n") is None
    assert script_run(tmp_path, f"{int(time.time()) - 1}\n", display=None) is None  # no desktop yet
    assert script_run(tmp_path, f"{int(time.time()) - 1}\n") == ["-I", str(LOOK / "engine.py"), "auto-dark"]
    # From the timer (a oneshot service): in a scope of its own, or systemd would end the nemo-desktop it restarts.
    assert script_run(tmp_path, f"{int(time.time()) - 1}\n", invocation="abc") == [
        "systemd-run", "--user", "--scope", "--collect", "--quiet", "python3", "-I", str(LOOK / "engine.py"), "auto-dark"]


def test_the_session_checks_at_login():
    js = (LOOK / "extension/caramos-look@caramos/extension.js").read_text()
    assert "autoDark();" in js and "'auto-dark.sh'" in js and "'auto-dark.next'" in js
    session = (LOOK / "session.py").read_text()
    assert 'HERE / "auto-dark.sh"' in session and "    auto_dark()\n" in session
    assert autodark.NEXT == "auto-dark.next" and autodark.SCRIPT == LOOK / "auto-dark.sh"
