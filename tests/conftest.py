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
