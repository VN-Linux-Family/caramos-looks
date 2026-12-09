"""tools/release.py: the archives and manifest.json of a packs release."""
import hashlib
import io
import json
import lzma
import os
import pathlib
import subprocess
import sys
import tarfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import release  # noqa: E402


def icon_set(root, name, files=("apps/scalable/a.svg",)):
    for f in files:
        p = root / name / f
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<svg>{name}/{f}</svg>")
    return root / name


def members(data):
    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(data))) as t:
        return t.getmembers()


def test_archives_are_the_same_every_time(tmp_path):
    s = icon_set(tmp_path / "icons", "caramos-x", ("index.theme", "apps/scalable/a.svg"))
    os.symlink("a.svg", s / "apps/scalable/b.svg")
    first = release.archive(s)[0]
    os.utime(s / "index.theme", (1, 1))  # another checkout, another time
    (s / "index.theme").chmod(0o600)
    assert release.archive(s)[0] == first


def test_archive_has_one_top_folder_owned_by_root(tmp_path):
    s = icon_set(tmp_path / "icons", "caramos-x", ("index.theme", "apps/scalable/a.svg"))
    os.symlink("a.svg", s / "apps/scalable/b.svg")
    data, size, count, needs = release.archive(s)
    got = {m.name: m for m in members(data)}
    assert all(n == "caramos-x" or n.startswith("caramos-x/") for n in got)
    assert {(m.uid, m.gid, m.uname, m.mtime) for m in got.values()} == {(0, 0, "root", 0)}
    assert got["caramos-x/apps/scalable/b.svg"].issym() and got["caramos-x/apps/scalable/b.svg"].linkname == "a.svg"
    assert got["caramos-x/index.theme"].mode == 0o644 and got["caramos-x/apps"].mode == 0o755
    assert count == 3 and needs == []
    assert size == sum(len(f"<svg>caramos-x/{f}</svg>") for f in ("index.theme", "apps/scalable/a.svg"))


@pytest.mark.parametrize("target", ["/usr/share/icons/hicolor/a.svg", "../../../caramos-y/apps/scalable/a.svg",
                                    "../../../../../etc/passwd"])
def test_a_link_out_of_the_set_stops_the_release(tmp_path, target):
    s = icon_set(tmp_path / "icons", "caramos-x")
    icon_set(tmp_path / "icons", "caramos-y")
    os.symlink(target, s / "apps/scalable/b.svg")
    with pytest.raises(SystemExit, match="must stay inside"):
        release.archive(s)


def test_a_variant_needs_the_set_it_links_to(tmp_path):
    base = icon_set(tmp_path / "icons", "caramos-x")
    light = icon_set(tmp_path / "icons", "caramos-x-light", ("index.theme",))
    os.symlink("../caramos-x/apps", light / "apps")
    assert release.archive(light, [base])[3] == ["caramos-x"]


def test_manifest_lists_every_set_with_its_checksum(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog"
    catalog.mkdir()
    entry = {"schema": 1, "id": "x-icons", "kind": "icons", "name": "X", "author": "someone", "license": "GPL-3.0",
             "upstream": "https://example.org/x", "fork": "VN-Linux-Family/x", "commit": "0" * 40, "recipe": "x",
             "provides": ["caramos-x", "caramos-x-light", "caramos-x-cursors"]}
    (catalog / "x-icons.json").write_text(json.dumps(entry))
    theme = dict(entry, id="x-gtk", kind="themes", provides=["caramos-x-light"])
    (catalog / "x-gtk.json").write_text(json.dumps(theme))
    monkeypatch.setattr(release, "CATALOG", catalog)
    packs = tmp_path / "packs"
    base = icon_set(packs / "icons", "caramos-x")
    os.symlink("../caramos-x/apps", icon_set(packs / "icons", "caramos-x-light", ("index.theme",)) / "apps")
    icon_set(packs / "icons", "caramos-x-cursors", ("cursors/left_ptr",))
    icon_set(packs / "themes", "caramos-x-light", ("gtk-3.0/gtk.css",))
    assert base.is_dir()
    walls = tmp_path / "wallpapers"
    icon_set(walls, release.WALLPAPERS, ("Hình nền giao diện/Sóng sáng.jpg", "blur/Sóng sáng.jpg"))
    out = tmp_path / "out"
    m = release.release("0.1.0", packs, out, walls)
    assert json.loads((out / "manifest.json").read_text()) == m
    assert m["version"] == "0.1.0"
    assert sorted(m["sets"]) == ["icons/caramos-x", "icons/caramos-x-cursors", "icons/caramos-x-light",
                                 "themes/caramos-x-light", "wallpapers/caramos-wallpapers"]
    w = m["sets"]["wallpapers/caramos-wallpapers"]
    assert (w["kind"], w["folder"], w["file"], w["files"]) == ("wallpapers", "wallpapers",
                                                               "wallpapers-caramos-wallpapers.tar.xz", 2)
    assert "caramos-wallpapers/Hình nền giao diện/Sóng sáng.jpg" in [
        m.name for m in members((out / w["file"]).read_bytes())]
    assert "Hình nền" in release.notes(m)
    for key, s in m["sets"].items():
        data = (out / s["file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == s["sha256"] and len(data) == s["size"]
        assert key == f"{s['folder']}/{s['name']}"
    assert m["sets"]["icons/caramos-x-light"]["needs"] == ["icons/caramos-x"]
    assert m["sets"]["icons/caramos-x-cursors"]["kind"] == "cursors"
    assert m["sets"]["themes/caramos-x-light"]["folder"] == "themes"
    assert "caramos-x-light" in release.notes(m)
    with pytest.raises(SystemExit):
        release.release("1.0", packs, out, walls)
    with pytest.raises(SystemExit, match="make build"):
        release.release("0.1.0", packs, out, tmp_path / "none")


def test_the_release_key_is_the_one_in_the_notes():
    key = ROOT / "keys" / "caramos-looks-release.asc"
    r = subprocess.run(["gpg", "--show-keys", "--with-colons", str(key)], capture_output=True, text=True)
    if r.returncode:
        pytest.skip("no gpg")
    fpr = next(line.split(":")[9] for line in r.stdout.splitlines() if line.startswith("fpr"))
    shown = " ".join(fpr[i:i + 4] for i in range(0, 40, 4))
    assert shown in release.notes({"version": "0.1.0", "sets": {}})
