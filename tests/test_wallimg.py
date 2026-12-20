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


STRIP = """<svg xmlns="http://www.w3.org/2000/svg" width="44" height="64">
  <rect x="8.5" y="8.5" width="27" height="47" rx="12" fill="#336699" stroke="#000000" stroke-width="1"/>
</svg>"""


def test_a_strip_is_its_drawing_stretched(cache):
    """A bar's strip on Xfce: the drawing Cinnamon cuts in nine, its ends kept, the middle stretched to the screen's
    width; its middle column and its two ends for the plugins in a window of their own. Made once."""
    pytest.importorskip("gi")
    made = wallimg.strip(STRIP, 1366, 20)
    if made is None:
        pytest.skip("no SVG loader for GdkPixbuf")
    full = Image.open(made["full"])
    assert full.size == (1366, 64) and Image.open(made["column"]).size == (1, 64)
    assert Image.open(made["left"]).size == Image.open(made["right"]).size == (wallimg.STRIP_END, 64)
    assert full.getpixel((2, 32))[3] == 0 and full.getpixel((1363, 32))[3] == 0  # off the screen's edges
    assert full.getpixel((683, 32))[:3] == (0x33, 0x66, 0x99)
    assert full.getpixel((683, 32)) == Image.open(made["column"]).getpixel((0, 32))
    assert full.crop((0, 0, 30, 64)).tobytes() == Image.open(made["left"]).crop((0, 0, 30, 64)).tobytes()
    mtime = made["full"].stat().st_mtime_ns
    assert wallimg.strip(STRIP, 1366, 20) == made and made["full"].stat().st_mtime_ns == mtime
    # Without a display: the pictures of the same drawing, the whole one as made last
    assert wallimg.strip(STRIP, None, 20) == made
    assert wallimg.strip("<svg", 1366, 20) is None


def bars(path, size=(1280, 720), width=60):
    """White and black columns 60 px wide: the menu's glass blurs their edges and keeps them."""
    img = Image.new("RGB", size, (0, 0, 0))
    for x in range(0, size[0], 2 * width):
        img.paste((255, 255, 255), (x, 0, x + width, size[1]))
    img.save(path)
    return path


def test_the_menu_s_glass_is_its_own_copy_blurred_a_little(tmp_path, cache):
    """wallimg.glass, the launcher's glass. Owner 20/12, "Mờ vừa": the wallpaper's shapes show through the menu. It
    lay on the release set's blur/ copies (Launchpad's, 36 px, colours 1.15), and the menu looked solid. Now always
    its own copy in CACHE under glass_name(): 720 high, blurred 8 px, in the picture's own colours; kept, made again
    when the picture is newer."""
    src = bars(tmp_path / "a.png", (2560, 1440), 120)
    out = wallimg.glass(src)
    assert out == cache / wallimg.glass_name(src)
    with Image.open(out) as im:
        assert im.size == (1280, 720)
        grey = im.convert("L")
        assert ImageStat.Stat(grey).stddev[0] > 60  # the columns still show (blurred 36 px: a grey of about 19)
        assert grey.getpixel((30, 360)) > 235 and grey.getpixel((90, 360)) < 20  # their middles as they were
        assert 20 < grey.getpixel((63, 360)) < 235  # their edges blurred
    flat = tmp_path / "flat.png"
    Image.new("RGB", (640, 360), (200, 100, 50)).save(flat)
    with Image.open(wallimg.glass(flat)) as im:
        assert all(abs(a - b) <= 3 for a, b in zip(im.getpixel((320, 180)), (200, 100, 50)))  # its own colours
    os.utime(out, (2_000_000_000, 2_000_000_000))
    assert wallimg.glass(src) == out and out.stat().st_mtime == 2_000_000_000  # kept
    os.utime(out, (1, 1))
    assert wallimg.glass(src) == out and out.stat().st_mtime > 1  # older than the picture: made again
    (tmp_path / "a-blur.jpg").write_bytes(b"x")  # Launchpad's copies: not the menu's
    assert wallimg.glass(src) == out
    walls = tmp_path / "caramos-wallpapers"
    (walls / "thuy-mac").mkdir(parents=True)
    nui = bars(walls / "thuy-mac" / "nui.jpg")
    (walls / "blur").mkdir()
    (walls / "blur" / "nui.jpg").write_bytes(b"x")
    assert wallimg.glass(nui) == cache / wallimg.glass_name(nui)
    assert wallimg.glass(tmp_path / "none.png") is None
