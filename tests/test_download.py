"""look/download.py: sets come only from a release signed with the right key, whole, and stay in their folder."""
import hashlib
import io
import json
import lzma
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))  # the built look, as in test_looks.py
if not (LOOK / "engine.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
sys.path.insert(0, str(ROOT / "tools"))
import download  # noqa: E402
import engine  # noqa: E402
import release  # noqa: E402
PRUNE = download.prune  # the real one: conftest.py turns it off for every test

pytestmark = pytest.mark.skipif(not shutil.which("gpg") or not shutil.which("gpgv"), reason="no gpg")


class Signer:
    """A throwaway signing key: its public half as a keyring for gpgv, and sign() for detached signatures."""

    def __init__(self, uid):
        self.home = tempfile.mkdtemp(prefix="g", dir="/tmp")  # short: gpg-agent's socket lives here
        self.env = dict(os.environ, GNUPGHOME=self.home)
        self.gpg("--batch", "--pinentry-mode", "loopback", "--passphrase", "", "--quick-generate-key", uid, "ed25519",
                 "sign", "never")
        self.keyring = pathlib.Path(self.home) / "pub.gpg"
        self.keyring.write_bytes(self.gpg("--export"))

    def gpg(self, *args, data=None):
        return subprocess.run(["gpg", *args], env=self.env, input=data, capture_output=True, check=True).stdout

    def sign(self, data):
        return self.gpg("--batch", "--detach-sign", "--output", "-", data=data)

    def close(self):
        subprocess.run(["gpgconf", "--kill", "gpg-agent"], env=self.env, capture_output=True)
        shutil.rmtree(self.home, ignore_errors=True)


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    """Never the manifest cache of the account running the tests."""
    monkeypatch.setattr(download, "CACHE", tmp_path / "cache")
    return tmp_path / "cache"


@pytest.fixture(scope="module")
def keys():
    good, other = Signer("CaramOS Looks test <t@example.org>"), Signer("Someone else <s@example.org>")
    yield good, other
    good.close()
    other.close()


def icon_set(root, name, files):
    for f in files:
        p = root / name / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<svg>{name}/{f}</svg>")
    return root / name


def xz_tar(entries):
    """A tar.xz with members (name, kind, content-or-link-target)."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as t:
        for name, kind, value in entries:
            info = tarfile.TarInfo(name)
            if kind == "dir":
                info.type, info.mode = tarfile.DIRTYPE, 0o755
                t.addfile(info)
            elif kind == "link":
                info.type, info.linkname = tarfile.SYMTYPE, value
                t.addfile(info)
            elif kind == "hardlink":
                info.type, info.linkname = tarfile.LNKTYPE, value
                t.addfile(info)
            elif kind in ("device", "fifo"):
                info.type = tarfile.CHRTYPE if kind == "device" else tarfile.FIFOTYPE
                info.devmajor, info.devminor = (1, 3) if kind == "device" else (0, 0)
                t.addfile(info)
            else:
                data = value.encode()
                info.size, info.mode = len(data), 0o644
                t.addfile(info, io.BytesIO(data))
    return lzma.compress(raw.getvalue())


class Release:
    """A release folder served over file://, like the GitHub one."""

    def __init__(self, root, signer):
        self.dir = root / "release"
        self.dir.mkdir()
        self.signer = signer
        self.sets = {}

    def add(self, key, data, needs=()):
        folder, name = key.split("/")
        file = f"{folder}-{name}.tar.xz"
        (self.dir / file).write_bytes(data)
        self.sets[key] = {"name": name, "folder": folder, "file": file, "sha256": hashlib.sha256(data).hexdigest(),
                          "size": len(data), "needs": list(needs)}

    def publish(self, signer=None):
        m = json.dumps({"schema": 1, "version": "0.1.0", "sets": self.sets}).encode()
        (self.dir / "manifest.json").write_bytes(m)
        (self.dir / "manifest.json.sig").write_bytes((signer or self.signer).sign(m))
        return self


@pytest.fixture
def home(tmp_path, monkeypatch, keys):
    good, _ = keys
    folders = {"icons": tmp_path / "home/icons", "themes": tmp_path / "home/themes"}
    monkeypatch.setattr(download, "FOLDERS", folders)
    monkeypatch.setattr(download, "KEY", good.keyring)
    rel = Release(tmp_path, good)
    monkeypatch.setattr(download, "URL", rel.dir.as_uri() + "/")
    packs = tmp_path / "packs"
    base = icon_set(packs / "icons", "caramos-x", ["index.theme", "apps/scalable/a.svg"])
    light = icon_set(packs / "icons", "caramos-x-light", ["index.theme"])
    os.symlink("../caramos-x/apps", light / "apps")
    rel.add("icons/caramos-x", release.archive(base)[0])
    rel.add("icons/caramos-x-light", release.archive(light, [base])[0], ["icons/caramos-x"])
    return folders, rel


def leftovers(folders):
    return [p for f in folders.values() if f.is_dir() for p in f.iterdir() if p.name.startswith(".caramos-download")]


def test_a_set_comes_with_the_set_it_needs(home):
    folders, rel = home
    rel.publish()
    seen = []
    assert download.ensure(["icons/caramos-x-light"], lambda d, t: seen.append((d, t))) == [
        "icons/caramos-x", "icons/caramos-x-light"]
    light = folders["icons"] / "caramos-x-light"
    assert (light / "apps/scalable/a.svg").read_text() == "<svg>caramos-x/apps/scalable/a.svg</svg>"
    assert (light / download.MARK).read_text().strip() == rel.sets["icons/caramos-x-light"]["sha256"]
    total = sum(s["size"] for s in rel.sets.values())
    assert seen[-1] == (total, total)
    assert not leftovers(folders)


def test_a_set_for_every_account_goes_where_every_account_finds_it(home, tmp_path, monkeypatch):
    folders, rel = home
    system = {"icons": tmp_path / "usr/icons", "themes": tmp_path / "usr/themes"}
    monkeypatch.setattr(download, "SYSTEM_FOLDERS", system)
    rel.publish()
    (folders["icons"] / "caramos-x").mkdir(parents=True)  # the admin's own copy does not count
    assert download.ensure(["icons/caramos-x-light"], system=True) == ["icons/caramos-x", "icons/caramos-x-light"]
    light = system["icons"] / "caramos-x-light"
    assert (light / "apps/scalable/a.svg").is_file() and not (folders["icons"] / "caramos-x-light").exists()
    for p in [light, *light.rglob("*")]:
        if not p.is_symlink():
            assert p.stat().st_mode & 0o777 == (0o755 if p.is_dir() else 0o644), p
    assert download.here("icons/caramos-x-light")  # an account finds it there: no download of its own
    assert download.ensure(["icons/caramos-x-light"]) == []
    assert not leftovers(system)


def test_nothing_is_downloaded_when_the_sets_are_here(home, monkeypatch):
    folders, rel = home
    (folders["icons"] / "caramos-x-light").mkdir(parents=True)
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    assert download.ensure(["icons/caramos-x-light"]) == []


def test_a_manifest_signed_by_another_key_is_refused(home, keys):
    folders, rel = home
    rel.publish(signer=keys[1])
    with pytest.raises(download.DownloadError, match="chữ ký"):
        download.ensure(["icons/caramos-x-light"])
    assert not folders["icons"].exists()


def test_an_archive_that_does_not_match_the_manifest_is_refused(home):
    folders, rel = home
    rel.publish()
    f = rel.dir / rel.sets["icons/caramos-x"]["file"]
    data = bytearray(f.read_bytes())
    data[-20] ^= 1
    f.write_bytes(bytes(data))
    with pytest.raises(download.DownloadError, match="hỏng"):
        download.ensure(["icons/caramos-x-light"])
    assert not (folders["icons"] / "caramos-x").exists() and not leftovers(folders)


@pytest.mark.parametrize("entries", [
    [("caramos-y", "dir", ""), ("caramos-y/../../evil", "file", "x")],
    [("caramos-y", "dir", ""), ("other/index.theme", "file", "x")],
    [("caramos-y", "dir", ""), ("caramos-y/a", "link", "/etc/passwd")],
    [("caramos-y", "dir", ""), ("caramos-y/a", "link", "../Adwaita/index.theme")],
    [("caramos-y", "dir", ""), ("caramos-y/a", "link", "../../../.bashrc")],
    [("caramos-y", "dir", ""), ("/caramos-y/a", "file", "x")],
    [("caramos-y", "dir", ""), ("caramos-y/a", "hardlink", "/etc/passwd")],
    [("caramos-y", "dir", ""), ("caramos-y/a", "hardlink", "caramos-y/b"), ("caramos-y/b", "file", "x")],
    [("caramos-y", "dir", ""), ("caramos-y/null", "device", "")],
    [("caramos-y", "dir", ""), ("caramos-y/pipe", "fifo", "")],
])
def test_even_a_signed_archive_stays_in_its_folder(home, entries):
    folders, rel = home
    rel.add("icons/caramos-y", xz_tar(entries))
    rel.publish()
    with pytest.raises(download.DownloadError, match="hỏng"):
        download.ensure(["icons/caramos-y"])
    assert not (folders["icons"] / "caramos-y").exists() and not leftovers(folders)
    assert not (folders["icons"].parent / "evil").exists()


@pytest.mark.parametrize("limit,value", [("UNPACKED_MAX", 100), ("MEMBERS_MAX", 3)])
def test_an_archive_too_big_once_unpacked_is_refused(home, monkeypatch, limit, value):
    # A few small members stand for a bomb: the limits are lowered, the checks are the same.
    folders, rel = home
    monkeypatch.setattr(download, limit, value)
    rel.add("icons/caramos-y", xz_tar([("caramos-y", "dir", "")] + [(f"caramos-y/{n}", "file", "x" * 60)
                                                                      for n in "abc"]))
    rel.publish()
    with pytest.raises(download.DownloadError, match="hỏng"):
        download.ensure(["icons/caramos-y"])
    assert not (folders["icons"] / "caramos-y").exists() and not leftovers(folders)


def test_a_manifest_changed_after_it_was_signed_is_refused(home):
    folders, rel = home
    rel.publish()
    m = rel.dir / "manifest.json"
    m.write_bytes(m.read_bytes().replace(b'"version": "0.1.0"', b'"version": "0.1.1"'))
    with pytest.raises(download.DownloadError, match="chữ ký"):
        download.ensure(["icons/caramos-x-light"])
    assert not folders["icons"].exists()


def test_no_network_says_so(home, monkeypatch):
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    with pytest.raises(download.DownloadError, match="mạng"):
        download.ensure(["icons/caramos-x-light"])


def test_a_set_missing_from_the_release_is_named(home):
    home[1].publish()
    with pytest.raises(download.DownloadError, match="caramos-z"):
        download.ensure(["icons/caramos-z"])


def test_the_looks_want_their_own_sets_in_both_variants():
    mods = engine.load_modules()

    def want(pid):
        p = engine.load_preset(pid)
        return download.wanted(mods, engine.resolve(mods, p["modules"], p["variant"]))
    assert want("mac-light") == want("mac-dark") == [
        "icons/caramos-mactahoe-cursors", "icons/caramos-mactahoe-dark", "icons/caramos-mactahoe-light",
        "themes/caramos-mactahoe-dark", "themes/caramos-mactahoe-light", "wallpapers/caramos-wallpapers"]
    assert want(engine.CLASSIC) == []
    # The new CaramOS look wants its window theme and the Windows look's pointer (owner 20/12) until caramos-ota
    # ships them (docs/caramos-side-todo.md).
    assert want("caramos") == want("caramos-dark") == ["icons/caramos-windows-cursors", "themes/caramos-dark",
                                                       "themes/caramos-light"]
    built = {f"{'themes' if e['kind'] == 'themes' else 'icons'}/{n}" for e in release.catalog() for n in e["provides"]}
    built.add(f"wallpapers/{release.WALLPAPERS}")
    for p in sorted((ROOT / "look/presets").glob("*.json")):
        assert set(want(p.stem)) <= built, p.stem


def test_engine_stops_before_changing_anything_when_a_set_cannot_come(home, monkeypatch, capsys, tmp_path):
    import apply
    monkeypatch.setattr(engine, "LOCK", tmp_path / "lock")  # not the lock of the account running the tests
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    monkeypatch.setattr(apply, "save_orig", lambda: pytest.fail("the desktop was touched"))
    with pytest.raises(SystemExit) as e:
        engine.main(["preset", "mac-light"])
    assert e.value.code == engine.DOWNLOAD_FAILED
    assert "download-error Không tải được" in capsys.readouterr().err


def test_the_shipped_key_is_the_release_key():
    shipped = subprocess.run(["gpg", "--show-keys", "--with-colons", str(ROOT / "keys/caramos-looks-release.gpg")],
                             capture_output=True, text=True).stdout
    armored = subprocess.run(["gpg", "--show-keys", "--with-colons", str(ROOT / "keys/caramos-looks-release.asc")],
                             capture_output=True, text=True).stdout
    fpr = [ln.split(":")[9] for ln in shipped.splitlines() if ln.startswith("fpr")]
    assert fpr == [ln.split(":")[9] for ln in armored.splitlines() if ln.startswith("fpr")]
    assert fpr == ["1DDC6F35C3303CA826E5CD7D4AC2F8D289108178"]
    assert download.KEY == LOOK / "caramos-looks-release.gpg" and download.KEY.read_bytes() == (
        ROOT / "keys/caramos-looks-release.gpg").read_bytes()


def test_the_wallpapers_come_only_with_a_look_wallpaper():
    mods = engine.load_modules()
    p = engine.load_preset("win-light")
    sel = engine.resolve(mods, p["modules"], p["variant"])
    assert "wallpapers/caramos-wallpapers" in download.wanted(mods, sel)
    sel["wallpaper"]["file"] = "caramos"  # the user's own picture stays
    assert not any(k.startswith("wallpapers/") for k in download.wanted(mods, sel))
    sel["wallpaper"]["file"] = "Không có.jpg"
    assert not any(k.startswith("wallpapers/") for k in download.wanted(mods, sel))


def test_fonts_go_where_fontconfig_looks_without_sudo():
    assert download.FOLDERS["fonts"] == download.HOME / ".local/share/fonts"
    assert download.SYSTEM_FOLDERS["fonts"] == pathlib.Path("/usr/local/share/fonts")  # a lab's, for every account
    assert download.place("fonts/caramos-jetbrains-mono") == (download.FOLDERS["fonts"], "caramos-jetbrains-mono")


def test_a_font_picked_in_cua_so_is_downloaded_for_the_account(home, tmp_path, monkeypatch):
    """JetBrains Mono, IBM Plex Mono ("Phông chữ", "Phông chữ đều"): a set of fonts/ in ~/.local/share/fonts, no sudo,
    and fc-cache at once so the apps started next find it; nothing when the account's own font stays."""
    mods = engine.load_modules()
    sel = engine.resolve(mods, engine.load_preset("caramos-dark")["modules"], "dark")
    assert download.wanted_by_part(mods, sel).get("fonts") is None
    sel["fonts"].update(font="JetBrains Mono", mono_font="IBM Plex Mono")
    assert download.font_sets(mods, sel) == {"font": "fonts/caramos-jetbrains-mono",
                                             "mono_font": "fonts/caramos-ibm-plex-mono"}
    assert download.wanted_by_part(mods, sel)["fonts"] == ["fonts/caramos-ibm-plex-mono", "fonts/caramos-jetbrains-mono"]
    folders, rel = home
    folders["fonts"] = tmp_path / "home/fonts"
    font = icon_set(tmp_path / "f", "caramos-jetbrains-mono", ["JetBrainsMono-Regular.ttf", "COPYING", "CREDITS"])
    rel.add("fonts/caramos-jetbrains-mono", release.archive(font)[0])
    rel.publish()
    ran = []
    monkeypatch.setattr(download.shutil, "which", lambda name: f"/usr/bin/{name}")
    real = subprocess.run
    monkeypatch.setattr(download.subprocess, "run",
                        lambda cmd, **kw: ran.append(cmd) if cmd[0] == "fc-cache" else real(cmd, **kw))
    assert download.ensure(["fonts/caramos-jetbrains-mono"]) == ["fonts/caramos-jetbrains-mono"]
    got = folders["fonts"] / "caramos-jetbrains-mono"
    assert (got / "JetBrainsMono-Regular.ttf").is_file()
    assert ["fc-cache", "-f", str(got)] in ran


def test_the_wallpapers_are_unpacked_where_the_look_reads_them(tmp_path, monkeypatch):
    import apply
    assert download.FOLDERS["wallpapers"] / "caramos-wallpapers" == apply.WALLPAPERS
    assert download.SYSTEM_FOLDERS["wallpapers"] / "caramos-wallpapers" == apply.SYSTEM_WALLPAPERS
    assert download.WALLS == apply.WALLS
    monkeypatch.setattr(apply, "WALLPAPERS", tmp_path / "home/caramos-wallpapers")
    monkeypatch.setattr(apply, "SYSTEM_WALLPAPERS", tmp_path / "usr/caramos-wallpapers")
    assert apply.wallpapers() == apply.WALLPAPERS  # none yet: the account's own folder, where it would land
    (apply.SYSTEM_WALLPAPERS / apply.WALLS).mkdir(parents=True)
    assert apply.wallpapers() == apply.SYSTEM_WALLPAPERS  # a computer lab's
    (apply.WALLPAPERS / apply.WALLS).mkdir(parents=True)
    assert apply.wallpapers() == apply.WALLPAPERS  # the account's own download first


def test_the_wallpapers_come_whole(home, tmp_path):
    folders, rel = home
    folders["wallpapers"] = tmp_path / "home/look"
    walls = icon_set(tmp_path / "w", "caramos-wallpapers", ["Hình nền giao diện/Sóng sáng.jpg", "blur/Sóng sáng.jpg"])
    rel.add("wallpapers/caramos-wallpapers", release.archive(walls)[0])
    rel.publish()
    assert download.ensure(["wallpapers/caramos-wallpapers"]) == ["wallpapers/caramos-wallpapers"]
    got = folders["wallpapers"] / "caramos-wallpapers"
    assert (got / "Hình nền giao diện/Sóng sáng.jpg").is_file() and (got / "blur/Sóng sáng.jpg").is_file()
    assert not leftovers(folders)


def test_the_last_manifest_stays_for_the_sizes_offline(home, cache, monkeypatch):
    """CaramOS Looks shows "Tải N MB" before a look downloads anything (design 7.8): from the manifest, or offline from the
    last one that checked out, checked again."""
    folders, rel = home
    rel.publish()
    assert download.cached_manifest() is None
    m = download.manifest()
    assert download.cached_manifest() == m and not list(cache.glob(".*.new"))
    sets = m["sets"]
    sizes = {k: s["size"] for k, s in sets.items()}
    assert download.to_download(["icons/caramos-x-light"], sets) == sizes["icons/caramos-x"] + sizes["icons/caramos-x-light"]
    (folders["icons"] / "caramos-x").mkdir(parents=True)
    assert download.to_download(["icons/caramos-x-light"], sets) == sizes["icons/caramos-x-light"]
    assert download.to_download(["icons/caramos-y"], sets) is None  # not in this release
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    assert download.cached_manifest() == m  # no network: still there
    (cache / "manifest.json").write_bytes((cache / "manifest.json").read_bytes().replace(b'"size": ', b'"size": 1'))
    assert download.cached_manifest() is None  # changed after it was checked
    (cache / "manifest.json").write_bytes(b"x" * (download.MANIFEST_MAX + 1))
    assert download.cached_manifest() is None


def test_each_module_names_the_sets_it_uses():
    mods = engine.load_modules()
    assert download.module_sets("icons", mods["icons"]["mactahoe"]) == ["icons/caramos-mactahoe-dark",
                                                                       "icons/caramos-mactahoe-light"]
    assert download.module_sets("windows", mods["windows"]["fluent"]) == ["themes/caramos-fluent-round-dark",
                                                                         "themes/caramos-fluent-round-light"]
    assert download.module_sets("icons", mods["icons"]["caramos"]) == []  # Tela circle is on every CaramOS
    assert download.module_sets("cursor", mods["cursor"]["bibata"]) == []


def test_a_set_with_a_new_release_is_downloaded_again(home):
    """Design 7.8: a downloaded set whose archive changed in the release is "Có bản mới"; updating it replaces it in
    one rename, and the sets it needs first."""
    folders, rel = home
    rel.publish()
    download.ensure(["icons/caramos-x-light"])
    sets = download.manifest()["sets"]
    assert download.installed() == {k: s["sha256"] for k, s in sets.items()}
    assert download.outdated(sets) == []
    base = icon_set(tmp_packs := folders["icons"].parent / "packs2" / "icons", "caramos-x", ["index.theme", "apps/b.svg"])
    rel.add("icons/caramos-x", release.archive(base)[0])
    rel.publish()
    sets = download.manifest()["sets"]
    assert download.outdated(sets) == ["icons/caramos-x"]
    seen = []
    assert download.update(download.outdated(sets), sets, lambda d, t: seen.append((d, t))) == ["icons/caramos-x"]
    assert (folders["icons"] / "caramos-x" / "apps/b.svg").is_file()
    assert not (folders["icons"] / "caramos-x" / "apps/scalable/a.svg").exists()
    assert download.outdated(sets) == [] and seen[-1][0] == seen[-1][1] == sets["icons/caramos-x"]["size"]
    (folders["icons"] / "caramos-x-light" / download.MARK).unlink()  # from before the mark: always "Có bản mới"
    assert download.outdated(sets) == ["icons/caramos-x-light"]
    (folders["icons"] / "caramos-x-light" / download.MARK).write_text(download.PACKAGED + "\n")  # a package's copy
    assert download.outdated(sets) == []
    assert not leftovers(folders) and tmp_packs.is_dir()


def test_a_downloaded_set_can_be_deleted(home, tmp_path):
    folders, rel = home
    rel.publish()
    download.ensure(["icons/caramos-x-light"])
    assert download.remove("icons/caramos-x-light")
    assert not (folders["icons"] / "caramos-x-light").exists() and not leftovers(folders)
    assert list(download.installed()) == ["icons/caramos-x"]
    assert not download.remove("icons/caramos-x-light")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "keep").write_text("x")
    (folders["icons"] / "caramos-y").symlink_to(elsewhere)
    assert not download.remove("icons/caramos-y")  # a link is not a downloaded set: never followed
    assert (elsewhere / "keep").exists() and "icons/caramos-y" not in download.installed()


def test_the_sets_for_every_account_update_with_the_daily_check(home, tmp_path, monkeypatch, capsys):
    """Design 7.8: caramos-ota's daily check runs `engine.py system sets` as root: the computer's caramos-* sets with
    a new release are downloaded again; the accounts' own copies and CaramOS's own sets are left alone."""
    folders, rel = home
    system = {"icons": tmp_path / "usr/icons", "themes": tmp_path / "usr/themes"}
    monkeypatch.setattr(download, "SYSTEM_FOLDERS", system)
    monkeypatch.setattr(engine.os, "geteuid", lambda: 0)
    url = download.URL
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    assert engine.system_sets() == []  # none installed: not even the manifest is fetched
    monkeypatch.setattr(download, "URL", url)
    rel.publish()
    download.ensure(["icons/caramos-x-light"], system=True)
    own = folders["icons"] / "caramos-x" / download.MARK  # an account's own copy, from before Mọi tài khoản
    own.parent.mkdir(parents=True)
    own.write_text("old\n")
    (system["icons"] / "Tela-circle-light").mkdir()  # CaramOS's own
    before = own.read_text()
    engine.main(["system", "sets"])
    assert capsys.readouterr().out == ""
    base = icon_set(tmp_path / "packs3" / "icons", "caramos-x", ["index.theme", "apps/c.svg"])
    rel.add("icons/caramos-x", release.archive(base)[0])
    rel.publish()
    engine.main(["system", "sets"])
    assert capsys.readouterr().out == "icons/caramos-x\n"
    assert (system["icons"] / "caramos-x" / "apps/c.svg").is_file() and own.read_text() == before
    assert sorted(p.name for p in system["icons"].iterdir()) == ["Tela-circle-light", "caramos-x", "caramos-x-light"]
    monkeypatch.setattr(download, "URL", "file:///nonexistent/")
    with pytest.raises(SystemExit) as e:
        engine.main(["system", "sets"])
    assert e.value.code == engine.DOWNLOAD_FAILED


def test_going_back_to_caramos_deletes_only_the_downloaded_sets(home, tmp_path, monkeypatch):
    """Owner (17/12): back to CaramOS's own look, the macOS look's themes and icons (about 140 MB) stayed. prune()
    deletes the account's downloaded sets; a caramos-* folder without the download's mark, a link, a package's copy,
    a set in keep and the sets for every account stay."""
    folders, rel = home
    rel.publish()
    download.ensure(["icons/caramos-x-light"])
    assert set(download.installed()) == {"icons/caramos-x", "icons/caramos-x-light"}
    mine = folders["icons"] / "caramos-mine"  # made by hand: no mark
    mine.mkdir(parents=True)
    (mine / "index.theme").write_text("x")
    packaged = folders["icons"] / "caramos-pk"
    packaged.mkdir()
    (packaged / download.MARK).write_text(download.PACKAGED + "\n")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / download.MARK).write_text("abc\n")
    (folders["icons"] / "caramos-link").symlink_to(elsewhere)
    system = {"icons": tmp_path / "sys/icons", "themes": tmp_path / "sys/themes"}
    monkeypatch.setattr(download, "SYSTEM_FOLDERS", system)
    shared = system["icons"] / "caramos-x"
    shared.mkdir(parents=True)
    (shared / download.MARK).write_text("abc\n")
    assert PRUNE(keep={"icons/caramos-x"}) == ["icons/caramos-x-light"]
    assert PRUNE() == ["icons/caramos-x"]
    assert set(download.installed()) == {"icons/caramos-mine", "icons/caramos-pk"}
    assert (mine / "index.theme").exists() and (elsewhere / download.MARK).exists() and shared.is_dir()
    assert not leftovers(folders) and PRUNE() == []


def test_a_set_here_but_not_in_the_release_does_not_stop_the_others(home, cache):
    """Owner 19/12 (Hyprland on Xfce): CaramOS's own caramos-dark windows (PACKAGED, in /usr/share/themes, never in the
    release) with a set that still has to come down. The one here is left out: before, the release's lack of it stopped
    the whole look with "Bản phát hành mới nhất chưa có bộ caramos-dark"."""
    folders, rel = home
    rel.publish()
    (folders["themes"] / "caramos-dark").mkdir(parents=True)
    keys = ["icons/caramos-x-light", "themes/caramos-dark"]
    sets = download.manifest()["sets"]
    assert download.to_download(keys, sets) == sum(s["size"] for s in rel.sets.values())
    assert download.ensure(keys) == ["icons/caramos-x", "icons/caramos-x-light"]
    assert download.to_download(["themes/caramos-y"], sets) is None  # not here and not in the release: still refused


def test_a_downloaded_pointer_set_is_where_x_looks(tmp_path, monkeypatch):
    """Ubuntu 24.04's libXcursor reads ~/.icons and /usr/share/icons, not ~/.local/share/icons, where the sets are."""
    monkeypatch.setattr(download, "SYSTEM_FOLDERS", {"icons": tmp_path / "usr"})
    name = "caramos-windows-cursors"
    link, own = tmp_path / ".icons" / name, tmp_path / ".local/share/icons" / name
    download.reach_cursor(name, tmp_path)
    assert not link.is_symlink()  # no such set here
    (own / "cursors").mkdir(parents=True)
    (own / "cursors/default").write_text("x")
    for _twice in range(2):
        download.reach_cursor(name, tmp_path)
        assert link.is_symlink() and (link / "cursors/default").read_text() == "x"
    link.unlink()
    link.symlink_to("nowhere")
    download.reach_cursor(name, tmp_path)
    assert (link / "cursors").is_dir()
    link.unlink()
    (tmp_path / "usr" / name / "cursors").mkdir(parents=True)  # a package's: found there
    download.reach_cursor(name, tmp_path)
    assert not link.is_symlink()
    for other in (None, "Bibata-Modern-Ice", "../../etc"):
        download.reach_cursor(other, tmp_path)
    for f in ("apply.py", "xfce.py"):
        assert "download.reach_cursor(" in (ROOT / "look" / f).read_text(encoding="utf-8")
