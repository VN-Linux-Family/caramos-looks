"""Xfce: the look comes back when CaramOS comes back after a purge.

The purge of CaramOS's Xfce settings (caramos-settings-xfce) renames an account's xfce4-panel.xml that needs CaramOS's
files to xfce4-panel.xml.caramos-removed, and the look's theme layer goes with it. Installed again, the account has
CaramOS's default bars, which are not broken; the login step (session.py) must still build the look's bars again, and
the engine must put on every part of the look, also those it leaves alone when somebody changed them by hand: Mint's theme
and icons are not a person's choice.

Between the two the account may have logged in on Mint's bars. xfce4-panel then writes a panel file by itself
(data/xfconfd/mint-first-login.xml: xfconfd 4.18 over the defaults of mint-artwork 1.9.3, in a container). That file is
nobody's choice and the look comes back over it; a file with anything a person changed stays as it is.

When the packages come back between two sessions, engine.refresh gives the files of the purge their names back before
xfconfd and the panel start (xfce.put_back_set_aside). Built again in the session instead, the bars came without the
Control Center, or with Mint's plugins under CaramOS's numbers."""
import os
import pathlib
import runpy
import subprocess
import sys
import time
from unittest import mock

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK_DIR = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK_DIR / "xfce.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK_DIR))
import apply  # noqa: E402
import engine  # noqa: E402
import xfce  # noqa: E402

CHANNELS = "xfce4/xfconf/xfce-perchannel-xml"
FIRST_LOGIN = (pathlib.Path(__file__).parent / "data/xfconfd/mint-first-login.xml").read_text(encoding="utf-8")
# Mint's bar, as far as it counts here: the plugins and their order, and the three launchers' programs.
MINT_IDS = (1, 2, 14, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)
MINT_PLUGINS = {1: "whiskermenu", 2: "showdesktop", 3: "launcher", 4: "launcher", 5: "launcher", 6: "tasklist",
                7: "separator", 8: "systray", 9: "notification-plugin", 10: "xapp-status-plugin",
                11: "power-manager-plugin", 12: "pulseaudio", 13: "clock", 14: "separator"}
MINT_LAUNCHERS = {3: "firefox", 4: "xfce4-terminal", 5: "thunar"}
# The favourites of Mint's menu (mint-artwork 1.9.3, xfce4/panel/whiskermenu-1.rc), and those that CaramOS has: without
# Thunderbird and Rhythmbox (scripts/packages.sh), xed under that name, and with the Software Manager hidden.
MINT_FAVOURITES = ("firefox", "thunderbird", "pix", "org.gnome.Rhythmbox3", "org.gnome.Calculator", "xed", "mintinstall",
                   "xfce4-taskmanager")
SHOWN_FAVOURITES = ("firefox", "pix", "org.gnome.Calculator", "xfce4-taskmanager")
MENU = '<property name="plugin-1" type="empty"/>'


def ids(numbers):
    return "".join(f'<value type="int" value="{n}"/>' for n in numbers)


def favourites(names):
    """The change of the panel file when Whisker has written its favourites."""
    values = "".join(f'<value type="string" value="{name}.desktop"/>' for name in names)
    return MENU, (f'<property name="plugin-1" type="empty"><property name="favorites" type="array">{values}</property>'
                  "</property>")


def mint_panel():
    plugins = "".join(
        f'<property name="plugin-{n}" type="string" value="{kind}">' + (
            f'<property name="items" type="array"><value type="string" value="{MINT_LAUNCHERS[n]}.desktop"/></property>'
            if n in MINT_LAUNCHERS else "") + "</property>" for n, kind in MINT_PLUGINS.items())
    return (f'<channel name="xfce4-panel" version="1.0"><property name="panels" type="array">{ids([1])}'
            f'<property name="panel-1" type="empty"><property name="size" type="uint" value="32"/>'
            f'<property name="plugin-ids" type="array">{ids(MINT_IDS)}</property></property></property>'
            f'<property name="plugins" type="empty">{plugins}</property></channel>')


# CaramOS's default bars as the system folder has them: a Start menu and a dock, nothing broken.
DEFAULT_PANEL = """<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-panel" version="1.0">
  <property name="panels" type="array">
    <value type="int" value="1"/>
    <property name="panel-1" type="empty">
      <property name="size" type="uint" value="48"/>
      <property name="plugin-ids" type="array">
        <value type="int" value="1"/>
        <value type="int" value="2"/>
      </property>
    </property>
  </property>
  <property name="plugins" type="empty">
    <property name="plugin-1" type="string" value="whiskermenu"/>
    <property name="plugin-2" type="string" value="docklike"/>
  </property>
</channel>
"""
# The look's bars: the same with a plugin of CaramOS's.
LOOK = DEFAULT_PANEL.replace("whiskermenu", "caramos-launcher")
SETTINGS = """<?xml version="1.0" encoding="UTF-8"?>

<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="string" value="caramos-look-a"/>
    <property name="IconThemeName" type="string" value="Tela-circle-dark"/>
  </property>
  <property name="Gtk" type="empty">
    <property name="CursorThemeName" type="string" value="Bibata-Modern-Classic"/>
    <property name="FontName" type="string" value="Noto Sans 12"/>
  </property>
</channel>
"""


class Account:
    """An account with a look, on a computer with CaramOS's Xfce settings and Mint's in folders of the test's."""

    def __init__(self, tmp):
        self.tmp, self.home, self.system, self.mint = tmp, tmp / "home", tmp / "xdg", tmp / "mint"
        self.config, self.active = self.home / ".config", self.home / ".config/caramos/look/active.json"
        self.plugins, self.apps, self.hiding = tmp / "plugins", tmp / "share/applications", tmp / "hides/applications"
        for folder in (self.system / CHANNELS, self.mint / CHANNELS, self.mint / "xfce4/panel", self.config / CHANNELS,
                       self.active.parent, self.plugins, self.apps, self.hiding):
            folder.mkdir(parents=True)
        (self.system / CHANNELS / "xfce4-panel.xml").write_text(DEFAULT_PANEL, encoding="utf-8")
        (self.mint / CHANNELS / "xfce4-panel.xml").write_text(mint_panel(), encoding="utf-8")
        (self.mint / "xfce4/panel/whiskermenu-1.rc").write_text(
            "item-icon-size=2\nfavorites=" + ",".join(f"{name}.desktop" for name in MINT_FAVOURITES) + "\n",
            encoding="utf-8")
        for name in {"docklike", *MINT_PLUGINS.values()}:
            (self.plugins / f"{name}.desktop").write_text("[Xfce Panel]\n", encoding="utf-8")
        for name in {*MINT_LAUNCHERS.values(), *SHOWN_FAVOURITES, "mintinstall"}:
            (self.apps / f"{name}.desktop").write_text("[Desktop Entry]\n", encoding="utf-8")
        (self.hiding / "mintinstall.desktop").write_text("[Desktop Entry]\nNoDisplay=true\n", encoding="utf-8")
        self.active.write_text('{"modules": {}, "variant": "dark"}\n', encoding="utf-8")

    def set_aside(self, name="xfce4-panel.xml.caramos-removed"):
        """What the purge did: the account's file renamed, after the look was put on."""
        own = self.config / CHANNELS / "xfce4-panel.xml"
        own.write_text(LOOK, encoding="utf-8")
        past = time.time() - 60
        os.utime(self.active, (past, past))
        own.rename(own.with_name(name))

    def panel(self, text):
        (self.config / CHANNELS / "xfce4-panel.xml").write_text(text, encoding="utf-8")

    def mint_login(self, *changes):
        """What a login on Mint's bars wrote: the panel file, and the launchers' copies of their programs' entries."""
        text = FIRST_LOGIN
        for old, new in changes:
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        self.panel(text)
        for n, name in ((3, "17980150811"), (4, "17980150812"), (5, "17980150813")):
            folder = self.config / f"xfce4/panel/launcher-{n}"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{name}.desktop").write_text(
                "[Desktop Entry]\nExec=true\n"
                f"X-XFCE-Source=file:///usr/share/applications/{MINT_LAUNCHERS[n]}.desktop\n", encoding="utf-8")

    def reason(self):
        return xfce.bars_broken(xfce.xml_channel(xfce.PANEL))[0]


@pytest.fixture
def account(tmp_path, monkeypatch):
    made = Account(tmp_path)
    for name, value in (("HOME", made.home), ("PLUGINS", made.plugins), ("APPS", made.apps),
                        ("MINT_XDG", str(made.mint)), ("CARAMOS_XDG", (str(tmp_path / "none"), str(made.system)))):
        monkeypatch.setattr(xfce, name, value)
    for name, value in (("HOME", made.home), ("XDG_CONFIG_DIRS", f"{made.system}:{made.mint}"),
                        ("XDG_DATA_DIRS", f"{made.hiding.parent}:{made.apps.parent}")):
        monkeypatch.setenv(name, str(value))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    return made


def test_bars_set_aside_are_broken(account):
    assert account.reason() is None  # the default bars alone
    account.set_aside()
    assert account.reason() == xfce.SET_ASIDE


def test_a_later_copy_counts_too(account):
    account.set_aside("xfce4-panel.xml.caramos-removed.2")
    assert account.reason() == xfce.SET_ASIDE


def test_once_the_look_is_back(account):
    account.set_aside()
    account.active.write_text('{"modules": {}, "variant": "light"}\n', encoding="utf-8")  # engine.run wrote it
    os.utime(account.active, (time.time() + 5, time.time() + 5))
    assert account.reason() is None


def test_after_a_login_on_mints_bars(account):
    account.set_aside()
    account.mint_login()
    assert account.reason() == xfce.SET_ASIDE
    account.active.write_text('{"modules": {}, "variant": "light"}\n', encoding="utf-8")  # the look is on again
    os.utime(account.active, (time.time() + 5, time.time() + 5))
    assert account.reason() is None


def test_what_the_panel_writes_by_itself(account):
    """The tray's list of icons it saw, the players, the programs opened last, a plugin or a program that is not
    installed, a value equal to Mint's default, or to CaramOS's: that one changes nothing on CaramOS's bars."""
    tray = '<property name="show-frame" type="empty"/>'
    ids_empty = '<property name="plugin-ids" type="empty"/>'
    (account.plugins / "xapp-status-plugin.desktop").unlink()
    without = [n for n in MINT_IDS if n != 10]
    for name, change in (
        ("tray", (tray, tray + '<property name="known-legacy-items" type="array">'
                               '<value type="string" value="networkmanager applet"/></property>')),
        ("menu", (MENU, '<property name="plugin-1" type="empty"><property name="recent" type="array">'
                        '<value type="string" value="nemo.desktop"/></property></property>')),
        ("plugin gone", (ids_empty, f'<property name="plugin-ids" type="array">{ids(without)}</property>')),
        ("same size", ('<property name="size" type="empty"/>', '<property name="size" type="uint" value="32"/>')),
        ("CaramOS's size", ('<property name="size" type="empty"/>', '<property name="size" type="uint" value="48"/>')),
    ):
        account.set_aside()
        account.mint_login(change)
        assert account.reason() == xfce.SET_ASIDE, name
    # A program that is gone.
    account.set_aside()
    account.mint_login(('<value type="string" value="17980150811.desktop"/>', ""))
    (account.apps / "firefox.desktop").unlink()
    assert account.reason() == xfce.SET_ASIDE
    # A program that CaramOS hides again.
    account.mint_login()
    (account.apps / "thunar.desktop").unlink()
    assert account.reason() == xfce.SET_ASIDE


def test_a_click_on_mints_start_button(account):
    """Whisker then writes Mint's favourites without those it cannot show: not installed, or hidden by CaramOS."""
    account.set_aside()
    account.mint_login(favourites(SHOWN_FAVOURITES))
    assert account.reason() == xfce.SET_ASIDE
    # Hidden since CaramOS is back: Mint's menu still had the Software Manager.
    account.mint_login(favourites([name for name in MINT_FAVOURITES if name in {*SHOWN_FAVOURITES, "mintinstall"}]))
    assert account.reason() == xfce.SET_ASIDE
    with mock.patch.object(xfce, "reset") as reset:
        xfce.drop_favourites()
    reset.assert_called_once_with(xfce.PANEL, "/plugins/plugin-1/favorites")
    # The Software Manager can be shown, and is not there: somebody took it out.
    (account.hiding / "mintinstall.desktop").unlink()
    account.mint_login(favourites(SHOWN_FAVOURITES))
    assert account.reason() is None
    (account.home / ".local/share/applications").mkdir(parents=True)  # hidden by the person: Whisker drops it too
    (account.home / ".local/share/applications/mintinstall.desktop").write_text("[Desktop Entry]\nHidden = true\n",
                                                                                encoding="utf-8")
    assert account.reason() == xfce.SET_ASIDE
    (account.mint / "xfce4/panel/whiskermenu-1.rc").unlink()  # nothing to compare with
    assert account.reason() is None


def test_what_the_panel_writes_on_caramos_bars(account):
    """xfconfd writes five seconds after a change, so on a slow computer the login step may find what the panel
    wrote on CaramOS's default bars: its copy of the Feedback & Help button's entry (seen in a container)."""
    entry = account.tmp / "caramos-help-panel.desktop"
    entry.write_text("[Desktop Entry]\n", encoding="utf-8")
    system = account.system / CHANNELS / "xfce4-panel.xml"
    system.write_text(DEFAULT_PANEL.replace(
        '    <property name="plugin-2"', f'''    <property name="plugin-6" type="string" value="launcher">
      <property name="items" type="array"><value type="string" value="{entry}"/></property>
    </property>
    <property name="plugin-2"'''), encoding="utf-8")
    account.set_aside()
    account.mint_login(('<property name="plugin-14" type="empty"/>',
                        '<property name="plugin-14" type="empty"/><property name="plugin-6" type="empty">'
                        '<property name="items" type="array"><value type="string" value="17980162131.desktop"/>'
                        '</property></property>'))
    copy = account.config / "xfce4/panel/launcher-6/17980162131.desktop"
    copy.parent.mkdir(parents=True)
    copy.write_text(f"[Desktop Entry]\nX-XFCE-Source=file://{entry}\n", encoding="utf-8")
    assert account.reason() == xfce.SET_ASIDE
    copy.write_text("[Desktop Entry]\nX-XFCE-Source=file:///usr/share/applications/gimp.desktop\n", encoding="utf-8")
    assert account.reason() is None


def test_a_persons_own_bars_stay(account):
    """Anything a person changed on Mint's bar, or that may be a person's: no part of the panel is touched."""
    ids_empty = '<property name="plugin-ids" type="empty"/>'
    order = [2, 1, *MINT_IDS[2:]]
    own = '<property name="plugin-15" type="string" value="clock"/>'
    for name, *changes in (
        ("height", ('<property name="size" type="empty"/>', '<property name="size" type="uint" value="40"/>')),
        ("a plugin taken out", (ids_empty, f'<property name="plugin-ids" type="array">{ids(MINT_IDS[:-1])}</property>')),
        ("another order", (ids_empty, f'<property name="plugin-ids" type="array">{ids(order)}</property>')),
        ("a plugin added", (ids_empty, f'<property name="plugin-ids" type="array">{ids([*MINT_IDS, 15])}</property>'),
         ('<property name="plugin-14" type="empty"/>', f'<property name="plugin-14" type="empty"/>{own}')),
        ("pinned in the menu", favourites([*SHOWN_FAVOURITES, "nemo"])),
        ("taken out of the menu", favourites([name for name in SHOWN_FAVOURITES if name != "pix"])),
        ("another order in the menu", favourites(reversed(SHOWN_FAVOURITES))),
        ("fewer last programs in the menu",
         (MENU, '<property name="plugin-1" type="empty"><property name="recent-items-max" type="int" value="3"/>'
                "</property>")),
        ("a launcher emptied", ('<value type="string" value="17980150811.desktop"/>', "")),
        ("a launcher of another program", ("17980150811", "17980150812")),
    ):
        account.set_aside()
        account.mint_login(*changes)
        assert account.reason() is None, name


def test_a_persons_bar_that_cannot_work_is_repaired(account):
    """Mint's numbers mean other plugins once CaramOS is back, so a bar with another list can come out without a
    Start button. That is mended as at any other time, with a notice and Hoàn tác."""
    for name, numbers, reason in (("no Start", MINT_IDS[1:], "no Start"),
                                  ("nobody knows 99", [*MINT_IDS, 99], "a plugin that is not installed")):
        account.set_aside()
        account.mint_login(('<property name="plugin-ids" type="empty"/>',
                            f'<property name="plugin-ids" type="array">{ids(numbers)}</property>'))
        assert account.reason() == reason, name


def test_bars_that_cannot_be_told_apart_stay(account):
    account.set_aside()
    account.panel("<channel")  # half a file
    assert account.reason() is None
    account.mint_login()
    mint = account.mint / CHANNELS / "xfce4-panel.xml"
    mint.unlink()  # another edition of Mint's defaults, or none: nothing to compare with
    assert account.reason() is None
    mint.write_text(mint_panel(), encoding="utf-8")
    assert account.reason() == xfce.SET_ASIDE
    file = account.config / CHANNELS / "xfce4-panel.xml"
    file.rename(account.home / "panel.xml")
    file.symlink_to(account.home / "panel.xml")  # kept elsewhere by the person
    assert account.reason() is None


def test_no_bar_at_all_is_still_broken(account):
    account.set_aside()
    account.panel('<channel name="xfce4-panel" version="1.0"><property name="panels" type="array"></property></channel>')
    assert account.reason() == "no bar"


def test_the_looks_bars_written_at_the_logout_stay(account):
    """Purged and installed again in one session: xfconfd writes the look's own bars again when it ends."""
    account.set_aside()
    account.panel(LOOK)
    (account.plugins / "caramos-launcher.desktop").write_text("[Xfce Panel]\n", encoding="utf-8")
    assert account.reason() is None


def test_without_a_look(account):
    """No active.json: nothing says which bars the account had; it gets CaramOS's, the copy stays."""
    account.set_aside()
    account.active.unlink()
    assert account.reason() is None
    assert (account.config / CHANNELS / "xfce4-panel.xml.caramos-removed").exists()


@pytest.mark.parametrize("login_between", (False, True))
def test_the_login_builds_the_bars_again(account, monkeypatch, login_between):
    class Ran(Exception):
        pass

    account.set_aside()
    if login_between:
        account.mint_login()
    execv = mock.Mock(side_effect=Ran)
    monkeypatch.setattr(os, "execv", execv)
    with pytest.raises(Ran):
        runpy.run_path(str(LOOK_DIR / "session.py"), run_name="__main__")
    assert execv.call_args.args[1][-2:] == [str(LOOK_DIR / "engine.py"), "session"]


def test_the_engine_puts_on_every_part(account, monkeypatch):
    calls = []
    for name, value in (("ACTIVE", account.active), ("REPAIR_OFF", account.tmp / "repair-off"),
                        ("REPAIRED", account.tmp / "repaired.json"), ("desktop", lambda: "xfce"),
                        ("run", lambda *a, **kw: calls.append(kw["hand"]))):
        monkeypatch.setattr(engine, name, value)
    monkeypatch.setattr(engine.subprocess, "Popen", lambda *a, **kw: None)
    monkeypatch.setattr(xfce, "reset", lambda *a: calls.append(a))

    def repair(reason):
        """What engine.repair() asks for: xfconfd's first answer is the login's, the second the one after the repair."""
        calls.clear()
        answers = [(reason, {}), (None, {})]
        monkeypatch.setattr(xfce, "bars_broken", lambda: answers.pop(0))
        assert engine.repair()
        return list(calls)

    account.set_aside()
    # The wallpaper was not set aside: another one now is somebody's choice.
    assert repair(xfce.SET_ASIDE) == [("wallpaper",)]
    # Whisker's list of Mint's favourites goes first, so the look's menu has CaramOS's.
    account.mint_login(favourites(SHOWN_FAVOURITES))
    assert repair(xfce.SET_ASIDE) == [(xfce.PANEL, "/plugins/plugin-1/favorites"), ("wallpaper",)]
    # Icons picked on Mint's desktop since the removal: the account's file has them.
    (account.config / CHANNELS / "xsettings.xml").write_text(
        '<channel name="xsettings" version="1.0"><property name="Net" type="empty">'
        '<property name="IconThemeName" type="string" value="Papirus"/></property>'
        '<property name="Gtk" type="empty"><property name="CursorThemeName" type="empty"/></property></channel>',
        encoding="utf-8")
    assert repair(xfce.SET_ASIDE)[-1] == ("wallpaper", "icons")
    # A person's bar that cannot work, on Mint's list of favourites: the list stays, the look's pointer comes back.
    assert repair("no Start") == [("wallpaper", "icons")]
    # Bars that broke with the look in use: everything that somebody changed by hand stays.
    os.utime(account.active, (time.time() + 5, time.time() + 5))
    assert repair("no Start") == [engine.HAND]


@pytest.fixture
def purged(account, monkeypatch):
    """The three files, as the purge leaves them; the function makes them again. purged.asked: what is asked of the
    session's processes; purged.xfconfd: pgrep's answers, 1 (none) when there are no more."""
    def make():
        account.set_aside()
        settings = account.config / CHANNELS / "xsettings.xml"
        settings.with_name("xsettings.xml.caramos-removed").write_text(SETTINGS, encoding="utf-8")
        settings.write_text("".join(line for line in SETTINGS.splitlines(keepends=True) if "ThemeName" not in line),
                            encoding="utf-8")
        css = account.config / "gtk-3.0/gtk.css.caramos-removed"
        css.parent.mkdir(exist_ok=True)
        css.write_text("/* the look's */\n", encoding="utf-8")

    def run(args, **_options):
        make.asked.append(args)
        code = make.xfconfd.pop(0) if args[0] == "pgrep" and make.xfconfd else 1
        return subprocess.CompletedProcess(args, code, "", "")

    make.asked, make.xfconfd = [], []
    monkeypatch.setattr(xfce.subprocess, "run", run)
    make()
    return make


def text(account, name):
    return (account.config / name).read_text(encoding="utf-8")


def files(account):
    return {path: path.read_bytes() for path in account.config.rglob("*") if path.is_file()}


@pytest.mark.parametrize("login_between", (False, True))
def test_the_account_is_as_before_the_purge(account, purged, login_between):
    if login_between:
        account.mint_login()
    assert xfce.put_back_set_aside()
    assert text(account, f"{CHANNELS}/xfce4-panel.xml") == LOOK
    assert text(account, f"{CHANNELS}/xsettings.xml") == SETTINGS
    assert text(account, "gtk-3.0/gtk.css") == "/* the look's */\n"
    assert [path.name for path in account.config.rglob("*.caramos-*")] == ["xsettings.xml.caramos-removed"]
    # Nothing is left to build in the session, and nothing says that the bars were broken.
    (account.plugins / "caramos-launcher.desktop").write_text("[Xfce Panel]\n", encoding="utf-8")
    assert account.reason() is None
    assert not xfce.put_back_set_aside()


def test_the_newest_copy(account, purged):
    """The purge set one aside at once and another at the logout."""
    time.sleep(0.02)
    account.panel(LOOK + "<!-- at the logout -->\n")
    file = account.config / CHANNELS / "xfce4-panel.xml"
    file.rename(file.with_name("xfce4-panel.xml.caramos-removed.1"))
    assert xfce.put_back_set_aside()
    assert text(account, f"{CHANNELS}/xfce4-panel.xml") == LOOK + "<!-- at the logout -->\n"
    # The one before stays where it is, also when Mint's bars are there again one day.
    assert not xfce.set_aside_at_removal()
    file.unlink()
    assert not xfce.put_back_set_aside()
    assert file.with_name("xfce4-panel.xml.caramos-removed").exists()


def test_what_a_person_has_picked_since_stays(account, purged):
    # As xfconfd writes it on Mint: its own defaults without a value, and the icons somebody picked.
    (account.config / CHANNELS / "xsettings.xml").write_text("""<?xml version="1.0" encoding="UTF-8"?>

<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="empty"/>
    <property name="IconThemeName" type="string" value="Papirus"/>
  </property>
  <property name="Gtk" type="empty"/>
</channel>
""", encoding="utf-8")
    (account.config / "gtk-3.0/gtk.css").write_text("/* mine */\n", encoding="utf-8")
    assert xfce.put_back_set_aside()
    assert text(account, f"{CHANNELS}/xsettings.xml") == """<?xml version="1.0" encoding="UTF-8"?>

<channel name="xsettings" version="1.0">
  <property name="Net" type="empty">
    <property name="ThemeName" type="string" value="caramos-look-a"/>
    <property name="IconThemeName" type="string" value="Papirus"/>
  </property>
  <property name="Gtk" type="empty">
    <property name="CursorThemeName" type="string" value="Bibata-Modern-Classic"/>
  </property>
</channel>
"""
    assert text(account, "gtk-3.0/gtk.css") == "/* mine */\n"


def test_bars_that_somebody_changed_are_not_written_over(account, purged):
    account.mint_login(('<property name="size" type="empty"/>', '<property name="size" type="uint" value="40"/>'))
    before = files(account)
    assert not xfce.put_back_set_aside()
    assert files(account) == before


def test_an_xfconfd_that_outlived_the_logout_ends_first(account, purged, monkeypatch):
    purged.xfconfd += [0, 0, 1]
    waits = []
    with monkeypatch.context() as m:
        m.setattr(xfce.time, "sleep", waits.append)
        assert xfce.put_back_set_aside()
    who = ["-u", str(os.getuid()), "-x", "xfconfd"]
    assert purged.asked == [["pkill", *who], *([["pgrep", *who]] * 3)]
    assert len(waits) == 2


def test_only_when_caramos_is_back(account, purged, monkeypatch):
    """Somebody purged caramos-settings-xfce and kept caramos-ota: Mint's bars stay, and no login builds CaramOS's
    again with "Thanh tác vụ bị hỏng"."""
    account.mint_login()
    ours = account.system / CHANNELS / "xfce4-panel.xml"
    ours.rename(ours.with_suffix(".away"))
    monkeypatch.setenv("XDG_CONFIG_DIRS", xfce.MINT_XDG)
    assert account.reason() is None
    assert not xfce.put_back_set_aside()
    assert purged.asked == []


def test_the_login_step_does_it_first(account, purged, monkeypatch):
    """engine.refresh, which CaramOS runs before the desktop after the packages came."""
    monkeypatch.setattr(engine, "desktop", lambda: "xfce")
    monkeypatch.setattr(engine, "ACTIVE", account.tmp / "no-look")
    monkeypatch.setattr(engine, "extension_files", lambda: False)
    monkeypatch.setattr(apply, "refresh_copies", lambda: [])
    for name in ("drop_mac_app_tiles", "mac_solid_tray", "round_app_icons"):  # never the icons of who runs the tests
        monkeypatch.setattr(apply, name, lambda *a: None)
    monkeypatch.setattr(apply, "STATE", account.tmp / "state")
    monkeypatch.setattr(apply, "REFRESHED", account.tmp / "state/refreshed")
    engine.refresh()
    assert text(account, f"{CHANNELS}/xfce4-panel.xml") == LOOK
