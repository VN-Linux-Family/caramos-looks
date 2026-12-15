"""The tests read CaramOS Looks's Vietnamese words, as a CaramOS Cinnamon session shows them (look/words.py picks the
language once, when it is imported); test_words.py checks the English ones."""

import os

for name in ("LC_ALL", "LC_MESSAGES"):
    os.environ.pop(name, None)
os.environ.update(LANG="vi_VN.UTF-8", LANGUAGE="vi")
