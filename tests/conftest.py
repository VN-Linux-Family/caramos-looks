"""The tests read CaramOS Looks's Vietnamese words, as a CaramOS Cinnamon session shows them (look/words.py picks the
language once, when it is imported); test_words.py checks the English ones."""

import os

import pytest

for name in ("LC_ALL", "LC_MESSAGES"):
    os.environ.pop(name, None)
os.environ.update(LANG="vi_VN.UTF-8", LANGUAGE="vi")


@pytest.fixture(autouse=True)
def no_caramos_plugin(tmp_path, monkeypatch):
    """No xfce4-caramos-plugin features (as with the plugin 1.x), never those of the computer running the tests; a test
    writes the file it wants at engine.PLUGIN_FEATURES."""
    import engine
    monkeypatch.setattr(engine, "PLUGIN_FEATURES", tmp_path / "plugin-features")


@pytest.fixture(autouse=True)
def apply_as_on_its_own(monkeypatch):
    """apply.SKIP_SAME off, as for code calling apply.py on its own: engine.main() turns it on for the rest of the
    process, and a test calling it must not change the next tests. A test wanting engine.py's runs sets it itself."""
    import apply
    monkeypatch.setattr(apply, "SKIP_SAME", False)
    monkeypatch.setattr(apply, "BEFORE_THEMES", None)


@pytest.fixture(autouse=True)
def bar_heights_seen(tmp_path, monkeypatch):
    """The mark of engine.heights_again() in a folder of the test's, and there already: a test's refresh() neither reads
    nor writes the bars of the account running the tests. test_bar_heights_put_back.py has accounts of its own."""
    import apply
    seen = tmp_path / "bar-heights-seen"
    seen.touch()
    monkeypatch.setattr(apply, "HEIGHTS_SEEN", seen)


@pytest.fixture(autouse=True)
def frame_themes(tmp_path, monkeypatch):
    """frames.py makes and deletes themes in a folder of the test's, never in the account's ~/.local/share/themes."""
    import frames
    themes = tmp_path / "frame-themes"
    monkeypatch.setattr(frames, "THEMES", themes)
    monkeypatch.setattr(frames, "BASES", (themes, tmp_path / "frame-system-themes"))
    return themes


@pytest.fixture(autouse=True)
def launcher_options_file(tmp_path, monkeypatch):
    """apply.LN_OPTIONS (launcher.js's options) in a folder of the test's, never the account's ~/.config."""
    import apply
    monkeypatch.setattr(apply, "LN_OPTIONS", tmp_path / "launcher.json")
    monkeypatch.setattr(apply, "LP_OPTIONS", tmp_path / "launchpad.json")
    monkeypatch.setattr(apply, "WS_OPTIONS", tmp_path / "winstart.json")
    monkeypatch.setattr(apply, "TODAY_OPTIONS", tmp_path / "today.json")  # "Hôm nay"'s, as well


@pytest.fixture(autouse=True)
def no_set_pruning(monkeypatch):
    """Going back to CaramOS's own look deletes the account's downloaded sets (download.prune): never those of the
    account running the tests. test_download.py tests the real one (its PRUNE, taken before this)."""
    import download
    monkeypatch.setattr(download, "prune", lambda keep=(): [])


@pytest.fixture(autouse=True)
def auto_dark_units(tmp_path, monkeypatch):
    """autodark.py's timer in a folder of the test's, never the account's ~/.config/systemd/user; its systemctl calls
    are only recorded (the list returned)."""
    import autodark
    calls = []
    monkeypatch.setattr(autodark, "UNITS", tmp_path / "systemd-user")
    monkeypatch.setattr(autodark, "systemctl", lambda *a: calls.append(a))
    return calls


@pytest.fixture(autouse=True)
def wall_cache(tmp_path, monkeypatch):
    """wallimg.py's pictures (the wallpapers made, the bars' strips on Xfce) in a folder of the test's."""
    import wallimg
    monkeypatch.setattr(wallimg, "CACHE", tmp_path / "wall")
    return tmp_path / "wall"


@pytest.fixture(autouse=True)
def xfwm4_compositing(monkeypatch):
    """xfwm4's compositor on, as CaramOS has it, never the setting of the computer running the tests."""
    import xfce
    monkeypatch.setattr(xfce, "compositing", lambda: True)


def draws_svg():
    """Whether GdkPixbuf draws SVG here (python3-gi and librsvg): the bars' strips on Xfce need it. CI has neither."""
    import wallimg
    return wallimg._svg_image('<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>') is not None
