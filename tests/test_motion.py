"""Hiệu ứng chuyển động (look/motion.py, design 7.21): the level from the machine, the keys of each level, and what
Tự động leaves alone. gsettings and xfconf-query are a dictionary here."""
import json
import os
import pathlib
import subprocess
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "motion.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import motion  # noqa: E402

REAL_ASK = motion.ask  # the tests put a fake in its place (fixture home)

GIB = 1024 * 1024  # KiB
EFFECTS = "gsettings org.cinnamon desktop-effects"
STARTUP = "gsettings org.cinnamon startup-animation"
SWITCH = "gsettings org.cinnamon desktop-effects-workspace"
GTK = "gsettings org.cinnamon.desktop.interface enable-animations"


class Store:
    """gsettings and xfconf-query over a dictionary {key: value}; a key missing from it is at its default."""

    def __init__(self, values=None, panels=(1,), defaults=None):
        self.values = dict(values or {})
        self.panels = panels
        self.defaults = defaults if defaults is not None else {k: d for k, (d, _) in motion.CINNAMON.items()}
        self.calls = []
        self.waits = []  # the timeout of each notify-send

    def __call__(self, argv, timeout=None):
        self.calls.append(argv)
        if argv[0] == "notify-send":
            self.waits.append(timeout)
        out, code = "", 0
        if argv[0] == "gsettings":
            key = f"gsettings {argv[2]} {argv[3]}"
            if key not in self.defaults:
                code = 1
            elif argv[1] == "get":
                out = self.values.get(key, self.defaults[key])
            elif argv[1] == "set":
                self.values[key] = argv[4]
            elif argv[1] == "reset":
                self.values.pop(key, None)
        elif argv[0] == "xfconf-query":
            channel, prop = argv[2], argv[4]
            if prop == "/panels":
                out = f"Value is an array with {len(self.panels)} items:\n\n" + "\n".join(map(str, self.panels))
            else:
                key = next((k for k in [*self.values, *motion.XFCE, *(motion.XFCE_PANEL.format(n) for n in self.panels)]
                            if k.split(" ")[1:3] == [channel, prop]), None)
                if "-s" in argv:
                    self.values[key] = argv[argv.index("-s") + 1]
                elif "-r" in argv:
                    self.values.pop(key, None)
                elif key in self.values:
                    out = self.values[key]
                else:
                    code = 1  # a property never set
        elif argv[0] == "notify-send":
            out = self.answer
        return types.SimpleNamespace(returncode=code, stdout=out + "\n", stderr="")

    answer = ""

    def changed(self):
        return {k: v for k, v in self.values.items()}


def notices_running():
    """The `motion.py notice` processes of this checkout still running (the notice runs in its own session)."""
    out = []
    for proc in pathlib.Path("/proc").iterdir():
        try:
            argv = (proc / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if str(LOOK / "motion.py").encode() in argv and b"notice" in argv:
            out.append(int(proc.name))
    return out


@pytest.fixture(scope="module", autouse=True)
def no_notice_left():
    """A test that reaches ask() for real started a notice that waited for good when nobody answered: on 11/12 about
    80 of them were left from `make test`, ~910 MB. ask() is a fake below; this checks that none got through."""
    before = set(notices_running())
    yield
    assert set(notices_running()) <= before


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(motion, "ask", lambda level: None)  # never a real notice from a test: see no_notice_left
    conf = tmp_path / "conf"
    monkeypatch.setattr(motion, "CONF", conf)
    monkeypatch.setattr(motion, "STATE", conf / "motion.json")
    monkeypatch.setattr(motion, "MACHINE_MARK", conf / "motion-machine")
    monkeypatch.setattr(motion, "FIRST_RUN", conf / "first-run")
    monkeypatch.setattr(motion, "SYSTEM_LOOK", tmp_path / "etc/system.json")
    monkeypatch.setattr(motion, "LAB_STATE", tmp_path / "lab/state.json")
    monkeypatch.setattr(motion, "DRIVER_CHECK", tmp_path / "caramos-driver-check")
    return conf


@pytest.fixture
def store(monkeypatch):
    s = Store()
    monkeypatch.setattr(motion, "run", s)
    return s


def on(monkeypatch, drivers=("i915",), memory=8 * GIB, threads=4):
    monkeypatch.setattr(motion, "machine", lambda: {"drivers": list(drivers), "memory": memory, "threads": threads})


def card(drm, name, driver):
    dev = drm.parent / "devices" / name
    (drm.parent / "drivers" / driver).mkdir(parents=True, exist_ok=True)
    dev.mkdir(parents=True)
    (dev / "driver").symlink_to(drm.parent / "drivers" / driver)
    drm.mkdir(exist_ok=True)
    (drm / name).mkdir()
    (drm / name / "device").symlink_to(dev)


def test_the_machine_is_read_from_sysfs_and_meminfo(tmp_path):
    drm = tmp_path / "sys/class/drm"
    card(drm, "card0", "i915")
    card(drm, "card1", "nvidia")
    (drm / "card0-HDMI-A-1").mkdir()      # an output of card0, not a card
    (drm / "renderD128").mkdir()
    (drm / "card2").mkdir()               # a card without a driver
    meminfo = tmp_path / "meminfo"
    meminfo.write_text("MemTotal:        3915536 kB\nMemFree:  1 kB\n", encoding="ascii")
    m = motion.machine(drm, meminfo)
    assert m["drivers"] == ["i915", "nvidia"] and m["memory"] == 3915536 and m["threads"] >= 1
    assert motion.machine(tmp_path / "none", tmp_path / "none")["memory"] is None


@pytest.mark.parametrize("drivers, memory, threads, level, reason", [
    ([], 16 * GIB, 8, "off", "driver"),                  # the CPU draws the desktop (llvmpipe)
    (["virtio-pci"], 16 * GIB, 8, "off", "driver"),      # a virtual machine
    (["i915"], 16 * GIB, 2, "light", "threads"),
    (["amdgpu"], 3915536, 4, "light", "memory"),         # "4 GB": a little less than 4 GiB
    (["amdgpu"], 4 * GIB, 4, "light", "memory"),
    (["nvidia"], 4 * GIB + 1, 4, "full", None),
    (["i915"], None, 4, "full", None),                   # memory unknown: not weak for that
    (["xe", "nouveau"], 8 * GIB, 3, "full", None),
])
def test_tu_dong_picks_the_level_from_the_machine(drivers, memory, threads, level, reason):
    m = {"drivers": drivers, "memory": memory, "threads": threads}
    assert motion.auto_level(m) == (level, reason)


def test_the_reason_under_tu_dong():
    assert motion.why("off", "driver", {}) == "Máy này hợp với mức Tắt, vì chưa chạy driver card đồ hoạ"
    assert motion.why("light", "threads", {"threads": 2}) == "Máy này hợp với mức Nhẹ, vì CPU chỉ có 2 luồng"
    assert motion.why("light", "memory", {"memory": 3915536}) == "Máy này hợp với mức Nhẹ, vì máy có 4 GB RAM"
    assert motion.why("light", "memory", {"memory": 1983000}) == "Máy này hợp với mức Nhẹ, vì máy có 2 GB RAM"
    assert motion.why("full", None, {}) == "Máy này đủ khoẻ để chạy mọi hiệu ứng"
    assert motion.why("light", "threads", {"threads": 1}) == "Máy này hợp với mức Nhẹ, vì CPU chỉ có một luồng"


def test_the_reason_in_english(monkeypatch):
    """One thread, 2 threads; and the motion level is not "Light", the light half of a look."""
    import words
    monkeypatch.setattr(words, "LANG", "en")
    monkeypatch.setitem(motion.NAMES, "light", words.tr("Nhẹ"))
    assert motion.why("light", "threads", {"threads": 1}) == "Reduced for this computer: its CPU has only one thread"
    assert motion.why("light", "threads", {"threads": 2}) == "Reduced for this computer: its CPU has only 2 threads"
    assert words.tr("Nhẹ") != words.tr("Sáng")


def test_each_level_on_cinnamon(store):
    motion.choose("light", "cinnamon")
    assert store.changed() == {EFFECTS: "false", STARTUP: "false"}
    motion.choose("off", "cinnamon")  # Cinnamon's own switch covers the window effects: those go back
    assert store.changed() == {STARTUP: "false", SWITCH: "false", GTK: "false"}
    assert motion.load() == {"choice": "off", "level": "off", "keys": store.changed()}
    motion.choose("full", "cinnamon")
    assert store.changed() == {} and motion.load()["keys"] == {}


def test_tu_dong_leaves_what_the_user_changed(store, monkeypatch):
    store.values[GTK] = "false"  # changed before this feature
    on(monkeypatch, drivers=[])
    motion.login("m1", "cinnamon")
    assert store.changed() == {STARTUP: "false", SWITCH: "false", GTK: "false"}
    assert GTK not in motion.load()["keys"]  # not set here: never reset here either
    store.values[SWITCH] = "true"  # the user turned the animations back on in Cinnamon's settings
    on(monkeypatch, drivers=["i915"], threads=2)  # a new graphics card: Nhẹ
    motion.login("m2", "cinnamon")
    assert store.changed() == {SWITCH: "true", EFFECTS: "false", STARTUP: "false", GTK: "false"}
    on(monkeypatch, drivers=["i915"], threads=8)  # Đầy đủ: only what was set here goes back
    motion.login("m3", "cinnamon")
    assert store.changed() == {SWITCH: "true", GTK: "false"}
    assert motion.load() == {"choice": "auto", "level": "full", "keys": {}}


def test_the_users_choice_sets_every_key_and_stays(store, monkeypatch):
    store.values[SWITCH] = "false"  # the user's own, from before
    motion.choose("full", "cinnamon")  # picked in CaramOS Looks: every key as Đầy đủ has it
    assert store.changed() == {}
    on(monkeypatch, drivers=[])
    motion.login("m", "cinnamon")  # a level the user picked wins over the machine
    assert store.changed() == {} and motion.load()["choice"] == "full"
    assert motion.MACHINE_MARK.read_text(encoding="utf-8") == "m"
    motion.choose("auto", "cinnamon")  # Tự động picked again: its level, every key
    assert motion.load() == {"choice": "auto", "level": "off", "keys": store.changed()}
    assert store.changed() == {STARTUP: "false", SWITCH: "false", GTK: "false"}


def test_xfce_panels_and_notifications(monkeypatch):
    s = Store(panels=(1, 2), defaults={})
    s.values["xfconf xsettings /Gtk/EnableAnimations bool"] = "true"
    monkeypatch.setattr(motion, "run", s)
    motion.choose("light", "xfce")
    assert s.changed() == {"xfconf xfce4-notifyd /do-fadeout bool": "false",
                           "xfconf xsettings /Gtk/EnableAnimations bool": "true",
                           "xfconf xfce4-panel /panels/panel-1/popdown-speed uint": "0",
                           "xfconf xfce4-panel /panels/panel-2/popdown-speed uint": "0"}
    assert ["xfconf-query", "-c", "xfce4-panel", "-p", "/panels/panel-2/popdown-speed", "-n", "-t", "uint", "-s",
            "0"] in s.calls
    motion.choose("off", "xfce")
    assert s.changed()["xfconf xsettings /Gtk/EnableAnimations bool"] == "false"
    motion.choose("full", "xfce")  # xfconf-query -r: back to the default (the system's, or the program's)
    assert s.changed() == {}
    assert motion.keys(None) == {}  # another desktop: nothing


def test_one_notice_for_an_older_account_when_the_level_drops(store, monkeypatch, tmp_path):
    asked = []
    monkeypatch.setattr(motion, "ask", asked.append)
    on(monkeypatch, drivers=["i915"], threads=2)
    motion.login("m1", "cinnamon")
    assert asked == ["light"]
    on(monkeypatch, drivers=[])
    motion.login("m2", "cinnamon")  # once: the first time only
    assert asked == ["light"]


@pytest.mark.parametrize("case", ["new account", "full", "xfce", "lab look", "computer lab"])
def test_no_notice(store, monkeypatch, tmp_path, case):
    asked = []
    monkeypatch.setattr(motion, "ask", asked.append)
    on(monkeypatch, drivers=[])
    where = "cinnamon"
    if case == "new account":
        motion.FIRST_RUN.parent.mkdir(parents=True)
        motion.FIRST_RUN.touch()
    elif case == "full":
        on(monkeypatch)
    elif case == "xfce":
        where = "xfce"
    elif case == "lab look":
        motion.SYSTEM_LOOK.parent.mkdir(parents=True)
        motion.SYSTEM_LOOK.write_text("{}")
    else:
        motion.LAB_STATE.parent.mkdir(parents=True)
        motion.LAB_STATE.write_text(json.dumps({"role": "student", "backend": "veyon"}))
    motion.login("m", where)
    assert asked == [] and motion.load()["choice"] == "auto"


@pytest.mark.parametrize("answer", ["full", "driver", "keep", ""])
def test_the_notice_buttons(store, monkeypatch, answer):
    store.values.update({STARTUP: "false", SWITCH: "false", GTK: "false"})
    motion.save({"choice": "auto", "level": "off", "keys": dict(store.values)})
    motion.DRIVER_CHECK.touch()
    started = []
    monkeypatch.setattr(motion.subprocess, "Popen", lambda argv, **kw: started.append(argv))
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "X-Cinnamon")
    store.answer = answer
    motion.notice("off")
    note = next(c for c in store.calls if c[0] == "notify-send")
    assert "--action=full=Bật lại hiệu ứng" in note and "--action=driver=Kiểm tra driver" in note
    if answer == "full":  # Bật lại hiệu ứng: Đầy đủ, as if picked in CaramOS Looks
        assert store.changed() == {} and motion.load()["choice"] == "full"
    else:
        assert store.changed() == {STARTUP: "false", SWITCH: "false", GTK: "false"}
    assert started == ([[str(motion.DRIVER_CHECK)]] if answer == "driver" else [])


def test_the_notice_runs_in_its_own_process(monkeypatch):
    started = []
    monkeypatch.setattr(motion.subprocess, "Popen", lambda argv, **kw: started.append((argv, kw)))
    REAL_ASK("off")
    argv, kw = started[0]
    assert argv[2:] == [str(motion.HERE / "motion.py"), "notice", "off"] and kw["start_new_session"]


def test_the_notice_waits_for_a_button_only_so_long(store):
    store.answer = "full"
    motion.notice("off")
    assert store.waits == [motion.NOTICE_WAIT] and 0 < motion.NOTICE_WAIT <= 900


@pytest.mark.parametrize("notify_send", ["sleeps", "missing"])
def test_a_notice_nobody_answers_ends_on_its_own(store, monkeypatch, tmp_path, notify_send):
    """The leak of 11/12: with nobody to answer (no notification daemon, or a notice kept for good), notify-send
    --action waits for ever, and the notice with it. Now the notice gives up, stops notify-send, and changes nothing."""
    import time
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pid_file = tmp_path / "notify-send.pid"
    if notify_send == "sleeps":
        fake = bin_dir / "notify-send"
        fake.write_text(f"#!/bin/sh\necho $$ > '{pid_file}'\nexec sleep 60\n")
        fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(bin_dir))
    monkeypatch.setattr(motion, "run", lambda argv, timeout=None: subprocess.run(argv, capture_output=True, text=True,
                                                                                  timeout=timeout))
    monkeypatch.setattr(motion, "NOTICE_WAIT", 1)
    motion.save({"choice": "auto", "level": "off", "keys": {}})
    t = time.monotonic()
    motion.notice("off")
    assert time.monotonic() - t < 10
    assert motion.load()["choice"] == "auto" and store.calls == []
    if notify_send == "sleeps":
        assert not pathlib.Path("/proc", pid_file.read_text().strip()).exists()


def test_the_light_notice_says_why(store):
    motion.notice("light")
    note = next(c for c in store.calls if c[0] == "notify-send")
    assert "--action=keep=Để vậy" in note and note[-1].startswith("Máy này hơi yếu nên CaramOS đã bỏ bớt hiệu ứng")


def test_a_broken_state_file_counts_as_tu_dong(store, monkeypatch):
    motion.CONF.mkdir(parents=True)
    motion.STATE.write_text("[1, 2]")
    on(monkeypatch, drivers=[])
    monkeypatch.setattr(motion, "ask", lambda level: None)
    motion.login("m", "cinnamon")
    assert motion.load()["level"] == "off"


def test_the_command_line(store, monkeypatch, capsys):
    on(monkeypatch, drivers=[])
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", "X-Cinnamon")
    motion.main(["set", "light"])
    assert store.changed() == {EFFECTS: "false", STARTUP: "false"}
    motion.main(["show"])
    shown = json.loads(capsys.readouterr().out)
    assert shown["choice"] == "light" and shown["auto"] == "off" and shown["why"].endswith("driver card đồ hoạ")
    for bad in ([], ["set", "max"], ["notice", "full"], ["login"], ["login", "a", "b"]):
        with pytest.raises(SystemExit):
            motion.main(bad)


def test_the_weak_machine_rule_is_caramos_own():
    """The same drivers and memory as caramos_ota/gtk_renderer.py (CaramOS's tests compare the two)."""
    assert motion.GPU_DRIVERS == {"i915", "xe", "amdgpu", "radeon", "nouveau", "nvidia"}
    assert motion.LOW_MEMORY_KIB == 4 * 1024 * 1024
