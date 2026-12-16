#!/usr/bin/env python3
"""The release assets of the packs: one tar.xz per built set, and manifest.json, which the release workflow signs.

    python3 tools/release.py VERSION [PACKS_DIR [OUT_DIR]]     (default dist/packs and dist/release)

The wallpapers are one more set, wallpapers/caramos-wallpapers, from dist/wallpapers (made by make build): the
wallpapers in "Hình nền giao diện" and Launchpad's blurred copies in "blur", unpacked into ~/.local/share/caramos/look.

CaramOS Looks downloads manifest.json and manifest.json.sig from the newest GitHub release, checks the signature against
the CaramOS Looks release key (keys/caramos-looks-release.asc, shipped with the look), then fetches only the sets a
module asks for, each checked against its sha256 here, and unpacks it into ~/.local/share/icons or themes.

The archives are reproducible: sorted members, owner root, modes 0644 and 0755, mtime 0. Members are "<name>/...", one
top folder named after the set. Links stay links: the packs link many icons to others in the same set, and a variant
(caramos-mactahoe-light, -dark) links most of its folders to its base set, which it then needs installed next to it:
manifest.json lists those in "needs". A link that is absolute, or leads anywhere else, stops the release: CaramOS Looks
would refuse that archive.
"""

import hashlib
import io
import json
import lzma
import pathlib
import re
import subprocess
import sys
import tarfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
VERSION = re.compile(r"^\d+\.\d+\.\d+$")
WALLPAPERS = "caramos-wallpapers"


def catalog():
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted(CATALOG.glob("*.json"))]


def folder_of(packs, entry, name):
    """Where tools/packs.py put a set: themes/<name>, or icons/<name> (icon sets and cursors)."""
    for kind in (entry["kind"], "icons"):
        if (packs / kind / name).is_dir():
            return packs / kind / name
    sys.exit(f"{name} ({entry['id']}) is not built in {packs}: run make packs")


def members(folder):
    """Every path under folder, sorted, as (path, arcname)."""
    paths = sorted([folder, *folder.rglob("*")], key=lambda p: p.relative_to(folder.parent).as_posix())
    return [(p, p.relative_to(folder.parent).as_posix()) for p in paths]


def archive(folder, siblings=()):
    """-> (tar.xz bytes, unpacked size in bytes, number of files and links, sets its links lead into).
    siblings: the other sets of the same catalog entry, built next to this one."""
    raw = io.BytesIO()
    size = count = 0
    needs = set()
    inside = {folder.name: folder.resolve(), **{s.name: s.resolve() for s in siblings}}
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.PAX_FORMAT) as tar:
        for path, arcname in members(folder):
            info = tar.gettarinfo(str(path), arcname)
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mtime = 0
            info.pax_headers = {}
            if info.isdir():
                info.mode = 0o755
                tar.addfile(info)
            elif info.issym():
                target = (path.parent / info.linkname).resolve()
                lands = [n for n, d in inside.items() if target == d or target.is_relative_to(d)]
                if info.linkname.startswith("/") or not lands:
                    sys.exit(f"{arcname} -> {info.linkname}: a link must stay inside its set or a set it needs")
                needs.update(n for n in lands if n != folder.name)
                info.mode = 0o777
                tar.addfile(info)
                count += 1
            elif info.isfile():
                info.mode = 0o644
                with path.open("rb") as f:
                    tar.addfile(info, f)
                size += info.size
                count += 1
            else:
                sys.exit(f"{arcname}: not a file, folder or link")
    return lzma.compress(raw.getvalue(), preset=9), size, count, sorted(needs)


def commit():
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True)
    return r.stdout.strip() or "unknown"


def release(version, packs, out, wallpapers=None):
    if not VERSION.match(version):
        sys.exit(f"version {version!r}: X.Y.Z")
    walls = (wallpapers or ROOT / "dist" / "wallpapers") / WALLPAPERS
    if not walls.is_dir():
        sys.exit(f"{walls} is missing: run make build")
    out.mkdir(parents=True, exist_ok=True)
    sets = {}
    for entry in catalog():
        folders = {name: folder_of(packs, entry, name) for name in entry["provides"]}
        for name in sorted(entry["provides"]):
            others = [f for n, f in folders.items() if n != name and f.parent == folders[name].parent]
            data, size, count, needs = archive(folders[name], others)
            folder = folders[name].parent.name  # icons or themes: MacTahoe has caramos-mactahoe-light in both
            key = f"{folder}/{name}"
            file_name = f"{folder}-{name}.tar.xz"
            if key in sets:
                sys.exit(f"{key} is built by two catalog entries")
            (out / file_name).write_bytes(data)
            sets[key] = {
                "name": name,
                "kind": "cursors" if name.endswith("-cursors") else entry["kind"],
                "folder": folder,
                "file": file_name,
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
                "unpacked_size": size,
                "files": count,
                "needs": [f"{folder}/{n}" for n in needs],
                "catalog": entry["id"],
                "title": entry["name"],
                **{k: entry[k] for k in ("author", "license", "upstream", "fork", "commit", "deb") if k in entry},
            }
            print(f"{file_name}: {len(data) / 1e6:.1f} MB, {size / 1e6:.0f} MB unpacked, {count} files"
                  + (f", needs {', '.join(needs)}" if needs else ""))
    data, size, count, _ = archive(walls)
    file_name = f"wallpapers-{WALLPAPERS}.tar.xz"
    (out / file_name).write_bytes(data)
    sets[f"wallpapers/{WALLPAPERS}"] = {
        "name": WALLPAPERS, "kind": "wallpapers", "folder": "wallpapers", "file": file_name,
        "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "unpacked_size": size, "files": count,
        "needs": [], "catalog": "wallpapers", "title": "Hình nền giao diện", "author": "CaramOS",
        "license": "GPL-3.0", "upstream": "https://github.com/VN-Linux-Family/caramos-looks",
        "fork": "VN-Linux-Family/caramos-looks", "commit": commit(),
    }
    print(f"{file_name}: {len(data) / 1e6:.1f} MB, {count} files")
    manifest = {"schema": 1, "version": version, "sets": sets}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                       encoding="utf-8")
    return manifest


def notes(manifest):
    lines = [f"Bộ icon, theme, con trỏ, phông chữ và hình nền cho CaramOS Looks, bản {manifest['version']}.", "",
             "| Bộ | Gốc | Giấy phép | Tải | Khi cài |", "|---|---|---|---|---|"]
    for name, s in sorted(manifest["sets"].items()):
        where = f"{s['fork']} @ {s['commit'][:8]}" if "fork" in s else f"gói Ubuntu {s['deb'].rsplit('/', 1)[1]}"
        lines.append(f"| `{name}` | {s['title']} của {s['author']} ({where}) | {s['license']} "
                     f"| {s['size'] / 1e6:.1f} MB | {s['unpacked_size'] / 1e6:.0f} MB |")
    lines += ["", "manifest.json được ký bằng khoá CaramOS Looks release "
              "(1DDC 6F35 C330 3CA8 26E5 CD7D 4AC2 F8D2 8910 8178), kiểm bằng `keys/caramos-looks-release.asc`."]
    return "\n".join(lines) + "\n"


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return
    packs = pathlib.Path(argv[1]) if len(argv) > 1 else ROOT / "dist" / "packs"
    out = pathlib.Path(argv[2]) if len(argv) > 2 else ROOT / "dist" / "release"
    manifest = release(argv[0], packs, out)
    (out.parent / "release-notes.md").write_text(notes(manifest), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
