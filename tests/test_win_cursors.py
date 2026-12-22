"""The Windows look's pointers (tools/win_cursors.py)."""

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "look"), str(ROOT / "tools")]
import win_cursors  # noqa: E402


def test_the_arrow_is_small_sharp_and_white_with_a_black_edge():
    """Owner, 22/12/2026: Windows 11's pointer is small and pointed; Fluent's was big and round at the bottom."""
    (image, spot, _delay), = win_cursors.drawn("default")[24]
    left, top, right, bottom = image.getbbox()
    assert spot == (2, 2) and abs(left - 2) <= 1 and abs(top - 2) <= 1
    assert 11 <= right - left <= 14 and 18 <= bottom - top <= 21
    assert image.getpixel((5, 10)) == (255, 255, 255, 255)      # white inside
    r, g, b, a = image.getpixel((2, 10))
    assert r == g == b and r < 40 and a > 230                   # black along its left side
    assert image.getpixel((12, 20))[3] == 0                     # nothing beside the tail: no round foot


def test_every_shape_at_every_size_keeps_its_hot_spot_inside():
    for name in win_cursors.SHAPES:
        pictures = win_cursors.drawn(name)
        assert sorted(pictures) == sorted(win_cursors.SIZES)
        for size, ((image, (x, y), _delay),) in pictures.items():
            assert image.getbbox() and 0 <= x < image.width and 0 <= y < image.height, (name, size)


def test_a_pointer_file_reads_back(tmp_path):
    pictures = {s: f for s, f in win_cursors.drawn("pointer").items() if s in (24, 48)}
    win_cursors.write(tmp_path / "pointer", pictures)
    back = win_cursors.read(tmp_path / "pointer")
    assert sorted(back) == [24, 48]
    (image, spot, delay), = back[24]
    assert (image.size, spot, delay) == ((32, 32), pictures[24][0][1], 50)
    assert image.getchannel("A").tobytes() == pictures[24][0][0].getchannel("A").tobytes()


def test_a_missing_shape_stops_the_build(tmp_path):
    (tmp_path / "cursors").mkdir()
    win_cursors.write(tmp_path / "cursors/wait", win_cursors.drawn("not-allowed"))
    with pytest.raises(SystemExit):
        win_cursors.build(tmp_path)
