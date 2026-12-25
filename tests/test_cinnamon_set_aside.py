"""Cinnamon: the look comes back when CaramOS comes back after a purge.

The purge of CaramOS's Cinnamon settings (caramos-settings-cinnamon) takes the values that name something of CaramOS's
out of an account's dconf database and keeps them in ~/.config/dconf/user.caramos-removed, so that Cinnamon starts from
Linux Mint's desktop. When the packages come back, engine.refresh puts them back before the next session
(apply.put_back_set_aside), but for what the person has set since. The dconf here is the real one, on a D-Bus of its
own."""
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "apply.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))  # for conftest.py, when this file runs alone

pytestmark = pytest.mark.skipif(not (shutil.which("dconf") and shutil.which("dbus-run-session")),
                                reason="no dconf or no dbus-run-session")

REMOVED = """\
[org/cinnamon]
enabled-applets=['panel1:left:0:Cinnamenu@json:0']
enabled-extensions=['mine@me', 'caramos-look@caramos', 'gone@away']
panels-height=['1:52']
[org/cinnamon/desktop/interface]
gtk-theme='caramos-dark'
icon-theme='Tela-circle-dark'
"""
# Prints what is then in the database. The engine's own refresh, without the parts that need a Cinnamon.
RUN = """
import pathlib, subprocess, sys
from unittest import mock
sys.path.insert(0, sys.argv[1])
import apply, engine
apply.APPLETS = (apply.APPLETS[0], pathlib.Path(sys.argv[2]))
apply.CINNAMON_SCHEMA = pathlib.Path(sys.argv[2]).parents[1] / "schema"
with mock.patch.object(engine, "desktop", return_value="cinnamon"), mock.patch.object(engine, "extension_files"), \\
        mock.patch.multiple(apply, refresh_copies=lambda: [], drop_mac_app_tiles=mock.DEFAULT,
                            mac_solid_tray=mock.DEFAULT, round_app_icons=mock.DEFAULT):
    engine.refresh()
print(subprocess.run(["dconf", "dump", "/"], capture_output=True, text=True, check=True).stdout, end="")
"""


class Account:
    def __init__(self, tmp):
        self.tmp, self.home, self.system = tmp, tmp / "home", tmp / "cinnamon"
        self.removed = self.home / ".config/dconf/user.caramos-removed"
        self.removed.parent.mkdir(parents=True)
        self.removed.write_text(REMOVED, encoding="utf-8")
        for name in ("applets/Cinnamenu@json", "extensions/caramos-look@caramos"):
            (self.system / name).mkdir(parents=True)

    def login(self, since=""):
        """The values after the login, when the person had set `since` on Mint's desktop."""
        if since:
            (self.tmp / "keys").mkdir()
            (self.tmp / "keys/user").write_text(since, encoding="utf-8")
            subprocess.run(["dconf", "compile", self.home / ".config/dconf/user", self.tmp / "keys"], check=True)
        done = subprocess.run(["dbus-run-session", "--", sys.executable, "-IB", "-c", RUN, LOOK, self.system / "applets"],
                              check=True, capture_output=True, text=True, timeout=60,
                              env={"PATH": os.environ["PATH"], "HOME": str(self.home), "LC_ALL": "C.UTF-8"})
        assert "stays there" not in done.stderr
        return "".join(line + "\n" for line in done.stdout.splitlines() if line)


@pytest.fixture
def account(tmp_path):
    return Account(tmp_path)


def test_all_of_it_comes_back_once(account):
    assert account.login() == REMOVED
    assert not account.removed.exists()


def test_what_the_person_set_since_stays(account):
    """A theme of their own; bars of their own, with their height; CaramOS's extension joins theirs."""
    assert account.login("""\
[org/cinnamon]
enabled-applets=['panel1:left:0:menu@cinnamon.org:0']
enabled-extensions=['new@me']
[org/cinnamon/desktop/interface]
gtk-theme='Mint-Y-Dark'
""") == """\
[org/cinnamon]
enabled-applets=['panel1:left:0:menu@cinnamon.org:0']
enabled-extensions=['new@me', 'caramos-look@caramos']
[org/cinnamon/desktop/interface]
gtk-theme='Mint-Y-Dark'
icon-theme='Tela-circle-dark'
"""


def test_what_cinnamon_wrote_by_itself_is_not_the_persons(account):
    """The first login on Mint's desktop leaves its bars, with numbers, and copies of its themes for GNOME's programs
    (seen on a machine). They give way; a theme that the person picked then has both keys, and stays."""
    bars = ["panel1:left:0:menu@cinnamon.org", "panel1:right:10:calendar@cinnamon.org"]
    (account.tmp / "schema").write_text('<key name="next-applet-id" type="i"><default>0</default></key>\n'
                                        f'<key name="enabled-applets" type="as">\n<default>{bars}</default></key>\n',
                                        encoding="utf-8")
    gnome = "[org/gnome/desktop/interface]\nfont-name='Be Vietnam Pro 10'\nicon-theme='Tela-circle-dark'\n"
    account.removed.write_text(REMOVED + gnome, encoding="utf-8")
    assert account.login("""\
[org/cinnamon]
enabled-applets=['panel1:left:0:menu@cinnamon.org:25', 'panel1:right:10:calendar@cinnamon.org:26']
next-applet-id=27
[org/cinnamon/desktop/interface]
icon-theme='Mint-Y'
[org/gnome/desktop/interface]
font-name='Ubuntu 10'
icon-theme='Mint-Y'
""") == """\
[org/cinnamon]
enabled-applets=['panel1:left:0:Cinnamenu@json:0']
enabled-extensions=['mine@me', 'caramos-look@caramos', 'gone@away']
next-applet-id=27
panels-height=['1:52']
[org/cinnamon/desktop/interface]
gtk-theme='caramos-dark'
icon-theme='Mint-Y'
[org/gnome/desktop/interface]
font-name='Be Vietnam Pro 10'
icon-theme='Mint-Y'
"""


def test_the_looks_files(account):
    applets = account.home / ".local/share/cinnamon/applets"
    aside = applets.with_name("applets.caramos-removed")
    for name in ("calendar@cinnamon.org", "calendar@cinnamon.org.~1~", "Cinnamenu@json"):
        (aside / name).mkdir(parents=True)
    (applets / "Cinnamenu@json").mkdir(parents=True)  # one that the person got since
    css = account.home / ".config/gtk-3.0/gtk.css"
    css.parent.mkdir()
    css.with_name("gtk.css.caramos-removed").write_text("x", encoding="utf-8")
    account.login()
    assert sorted(path.name for path in applets.iterdir()) == ["Cinnamenu@json", "calendar@cinnamon.org"]
    assert sorted(path.name for path in aside.iterdir()) == ["Cinnamenu@json", "calendar@cinnamon.org.~1~"]
    assert css.read_text(encoding="utf-8") == "x"


def test_not_while_the_settings_are_away(account):
    (account.system / "applets/Cinnamenu@json").rmdir()
    assert account.login() == ""
    assert account.removed.exists()
