#!/usr/bin/python3
"""Find (and with --apply, remove) Apple and Windows logos in an icon theme's source tree.

Usage: strip_logos.py ROOT [--apply]

ROOT is a checkout of one of the icon theme forks (branch caramos) laid out like vinceliuice's themes: icons in
src/, symbolic links in links/, merged into one folder when installed (links/ wins). Run it after every merge from
upstream. Without --apply it only lists what it finds and exits 1 if anything is left, so it doubles as a check.

What goes:
- files named like a logo (start-here, distributor-logo-mac/-windows, safari, appstore, itunes, com.apple.*);
- any drawing that contains the Apple glyph;
- the Finder face (file-manager.svg and its copies) becomes the pack's own folder icon;
- the App Store "A" (system-software-install.svg and its copies) goes, the icon falls back to the inherited theme;
- the Templates folder carries the Applications "A": it becomes the plain folder;
- the Apple logo GNOME Disks draws with a path of its own;
- links the removals leave pointing at nothing.
"""
import hashlib
import os
import pathlib
import re
import sys

BANNED_NAME = re.compile(
    r"^(start-here|distributor-logo-windows|distributor-logo-window-7|distributor-logo-mac|"
    r"safari|appstore|apple-music|itunes|com\.apple\.)", re.I)
APPLE_GLYPH = "m10.356 286.57"
DISKS_APPLE = re.compile(r'<path[^>]*0\.43657-0\.75838[^>]*/>', re.S)
LAYERS = ("src", "links")


class Tree:
    """The installed view: relative path -> the source file or link behind it (links/ wins over src/)."""

    def __init__(self, root):
        self.root = root
        self.map = {}
        for layer in LAYERS:
            base = root / layer
            if not base.is_dir():
                continue
            for p in sorted(base.rglob("*")):
                if p.is_symlink() or p.is_file():
                    self.map[p.relative_to(base).as_posix()] = p

    def resolve(self, rel, depth=0):
        """The real file an installed path ends at, or None."""
        p = self.map.get(rel)
        if p is None or depth > 20:
            return None
        if not p.is_symlink():
            return p
        target = os.path.normpath((pathlib.PurePosixPath(rel).parent / os.readlink(p)).as_posix())
        return self.resolve(target, depth + 1)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def plan(root):
    """-> list of (action, path, detail): action is remove, replace (bytes) or link (target)."""
    t = Tree(root)
    acts, gone = [], set()

    def remove(rel, why):
        if rel not in gone:
            gone.add(rel)
            acts.append(("remove", t.map[rel], why))

    for rel, p in t.map.items():
        if BANNED_NAME.match(p.name):
            remove(rel, "logo name")
        elif not p.is_symlink() and p.suffix == ".svg" and APPLE_GLYPH in p.read_text(errors="replace"):
            remove(rel, "Apple glyph")

    finder, store = t.resolve("apps/scalable/file-manager.svg"), t.resolve("apps/scalable/system-software-install.svg")
    folder = t.resolve("places/scalable/folder.svg")
    bad = {}
    if finder is not None and folder is not None and sha(finder) != sha(folder):
        bad[sha(finder)] = "finder"
    if store is not None:
        bad[sha(store)] = "store"
    for rel, p in t.map.items():
        if rel in gone or p.is_symlink() or p.suffix != ".svg":
            continue
        kind = bad.get(sha(p))
        if kind == "finder":
            acts.append(("replace", p, folder.read_bytes()))
        elif kind == "store":
            remove(rel, "App Store icon")

    for size in ("scalable", "16", "22", "24"):
        for name, plain in (("folder-templates.svg", "folder.svg"), ("folder-templates-open.svg", "folder-open.svg")):
            rel = f"places/{size}/{name}"
            if rel in t.map and f"places/{size}/{plain}" in t.map and not t.map[rel].is_symlink():
                acts.append(("link", t.map[rel], plain))
    rel = "mimes/24/folder-templates.svg"
    if rel in t.map and not t.map[rel].is_symlink() and "places/24/folder.svg" in t.map:
        acts.append(("link", t.map[rel], "../../places/24/folder.svg"))

    disks = t.map.get("apps/scalable/gnome-disks.svg")
    if disks is not None and not disks.is_symlink():
        text = disks.read_text()
        if DISKS_APPLE.search(text):
            acts.append(("replace", disks, DISKS_APPLE.sub("", text).encode()))

    # Links the removals leave pointing at nothing once installed. Links upstream already left dangling stay, so the
    # branch differs from upstream only where it must.
    left = {rel: p for rel, p in t.map.items() if rel not in gone}
    view = Tree.__new__(Tree)
    view.root, view.map = root, left
    for rel, p in left.items():
        if p.is_symlink() and view.resolve(rel) is None and t.resolve(rel) is not None:
            acts.append(("remove", p, "dangling link"))
    return acts


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    root = pathlib.Path(argv[0]).resolve()
    acts = plan(root)
    for action, p, detail in acts:
        rel = p.relative_to(root)
        print(f"{action:8} {rel}" + (f"  ({detail})" if isinstance(detail, str) else ""))
        if "--apply" not in argv:
            continue
        if action == "remove":
            p.unlink()
        elif action == "replace":
            p.write_bytes(detail)
        elif action == "link":
            p.unlink()
            p.symlink_to(detail)
    print(f"{len(acts)} change(s)" + ("" if "--apply" in argv or not acts else ", not applied"))
    return 1 if acts and "--apply" not in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
