"""look/wallimg.py: blurred and dimmed wallpapers, and the blurred piece under a bar, made once and kept."""
import builtins
import os
import pathlib
import sys

import pytest

PIL = pytest.importorskip("PIL")
from PIL import Image, ImageStat  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "look"))
import wallimg  # noqa: E402


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setattr(wallimg, "CACHE", tmp_path / "cache")
    return tmp_path / "cache"


def stripes(path, size=(400, 200)):
    """Black and white columns 10 px wide: sharp edges a blur smooths."""
    img = Image.new("RGB", size, (0, 0, 0))
    for x in range(0, size[0], 20):
        img.paste((255, 255, 255), (x, 0, x + 10, size[1]))
    img.save(path)
    return path


def test_nothing_to_change_gives_the_picture_itself(tmp_path, cache):
    src = stripes(tmp_path / "a.png")
    assert wallimg.processed(src) == src
    assert not cache.exists()


def test_dim_and_blur(tmp_path):
    src = stripes(tmp_path / "a.png")
    mean = ImageStat.Stat(Image.open(src).convert("L")).mean[0]
    dim = wallimg.processed(src, dim=50)
    assert dim.suffix == ".jpg" and Image.open(dim).size == (400, 200)
    assert ImageStat.Stat(Image.open(dim).convert("L")).mean[0] == pytest.approx(mean / 2, abs=3)
    blur = wallimg.processed(src, blur=8)
    assert ImageStat.Stat(Image.open(blur).convert("L")).stddev[0] < ImageStat.Stat(Image.open(src).convert("L")).stddev[0] / 3


def test_made_once_and_again_when_the_source_changes(tmp_path, monkeypatch, cache):
    src = stripes(tmp_path / "a.png")
    first = wallimg.processed(src, blur=4, dim=20, size=(200, 100))
    assert Image.open(first).size == (200, 100)
    made = first.stat().st_mtime_ns
    real_import = builtins.__import__

    def no_pillow(name, *a, **kw):
        if name.startswith("PIL"):
            raise AssertionError("a warm cache loads no Pillow")
        return real_import(name, *a, **kw)
    monkeypatch.setattr(builtins, "__import__", no_pillow)
    assert wallimg.processed(src, blur=4, dim=20, size=(200, 100)) == first
    monkeypatch.setattr(builtins, "__import__", real_import)
    assert first.stat().st_mtime_ns == made
    stripes(src, (400, 300))  # a new picture under the same name
    os.utime(src, ns=(made + 10**9, made + 10**9))
    second = wallimg.processed(src, blur=4, dim=20, size=(200, 100))
    assert second != first and second.is_file()
    assert not first.exists()  # one picture per source: the old one goes
    assert [f.name for f in cache.iterdir()] == [second.name]


def test_no_picture_or_no_pillow_gives_none(tmp_path, monkeypatch):
    assert wallimg.processed(tmp_path / "none.jpg", dim=10) is None
    (tmp_path / "broken.jpg").write_text("not a picture")
    assert wallimg.processed(tmp_path / "broken.jpg", dim=10) is None
    src = stripes(tmp_path / "a.png")
    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda name, *a, **kw: (_ for _ in ()).throw(ImportError(name))
                        if name.startswith("PIL") else real_import(name, *a, **kw))
    assert wallimg.processed(src, dim=10) is None
    assert wallimg.region(src, (400, 200), (0, 0, 10, 10)) is None


def test_frame_as_the_desktop_shows_the_picture():
    img = Image.new("RGB", (400, 200), (255, 0, 0))
    img.paste((0, 0, 255), (0, 0, 100, 200))  # a blue left quarter
    zoom = wallimg.frame(img, (200, 200))  # crops the middle: the blue quarter is cut away
    assert zoom.size == (200, 200) and zoom.getpixel((5, 100)) == (255, 0, 0)
    scaled = wallimg.frame(img, (200, 200), "scaled")  # fits inside, black above and below
    assert scaled.getpixel((100, 10)) == (0, 0, 0) and scaled.getpixel((5, 100))[2] > 200
    centered = wallimg.frame(img, (600, 300), "centered")
    assert centered.getpixel((50, 150)) == (0, 0, 0) and centered.getpixel((150, 150))[2] > 200
    assert wallimg.frame(img, (100, 300), "stretched").size == (100, 300)


def test_region_is_the_blurred_piece_under_a_bar(tmp_path):
    """Xfce's glass bar: the piece of the screen's wallpaper under the bar, blurred, tinted."""
    src = stripes(tmp_path / "a.png", (800, 400))
    bar = wallimg.region(src, (1600, 800), (0, 752, 1600, 48), blur=6, tint=(20, 20, 30, 120))
    piece = Image.open(bar)
    assert bar.suffix == ".png" and piece.size == (1600, 48)
    assert ImageStat.Stat(piece.convert("L")).stddev[0] < 60  # sharp stripes: 127; blurred and tinted
    assert wallimg.region(src, (1600, 800), (0, 752, 1600, 48), blur=6, tint=(20, 20, 30, 120)) == bar
    other = wallimg.region(src, (1600, 800), (100, 0, 300, 40), blur=0)
    sharp = Image.open(other)
    assert sharp.size == (300, 40) and ImageStat.Stat(sharp.convert("L")).stddev[0] > 100  # not blurred
    wallimg.prune([bar])
    assert bar.exists() and not other.exists()
