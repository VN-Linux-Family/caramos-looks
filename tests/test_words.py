"""CaramOS Looks in English (look/words.py): CaramOS Xfce installs in English, so every word a person sees has an English
counterpart, and a session's language picks between them."""

import ast
import json
import os
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = ROOT / "look"
sys.path.insert(0, str(LOOK))
import words  # noqa: E402

VI = re.compile(r"[À-ỹđĐ]")
PLACEHOLDER = re.compile(r"\{\w+\}")
EN = json.loads((LOOK / "en.json").read_text(encoding="utf-8"))
# Vietnamese that is not words on screen: the wallpapers' folder (a name on disk, shared by every language), the
# Pictures folder when user-dirs.dirs is missing, and the Trash entry's Name[vi].
NOT_WORDS = {"Hình nền giao diện", "Ảnh", "Việt Nam mỗi ngày", " sáng", " tối", "Hoa khế to",  # folder and file names
             "%A, ngày %-e tháng %-m năm %Y",  # date formats, picked by LC_TIME (words.TIME_LANG), not by tr
             "%A %H:%M, %-d tháng %-m", "%A, %-d tháng %-m"}
NOT_WORDS_FILES = {"xfce.py"}  # the generated theme's Name[vi]/Comment[vi] and a CSS comment, not shown through tr


@pytest.mark.parametrize("env, lang", [
    ({"LANG": "vi_VN.UTF-8"}, "vi"),
    ({"LANG": "vi_VN.UTF-8", "LANGUAGE": "vi:en"}, "vi"),
    ({"LANG": "en_US.UTF-8"}, "en"),
    ({"LANG": "en_US.UTF-8", "LANGUAGE": "en_US:en"}, "en"),
    ({"LANG": "en_US.UTF-8", "LANGUAGE": "vi"}, "vi"),
    ({"LANG": "vi_VN.UTF-8", "LANGUAGE": "en_US:en"}, "en"),
    ({"LANG": "en_US.UTF-8", "LC_ALL": "vi_VN.UTF-8"}, "vi"),
    ({"LANG": "en_US.UTF-8", "LC_MESSAGES": "vi_VN.UTF-8"}, "vi"),
    ({"LANG": "C.UTF-8", "LANGUAGE": "vi"}, "en"),  # gettext ignores LANGUAGE in the C locale
    ({"LANG": "vi_VN.UTF-8", "LANGUAGE": ""}, "vi"),
    ({}, "en"),
])
def test_the_session_language_is_picked_as_gettext_does(env, lang):
    assert words.language(env) == lang


def test_english_words(monkeypatch):
    monkeypatch.setattr(words, "LANG", "en")
    assert words.tr("Áp dụng") == "Apply"
    assert words.tr("Đã lưu {name}").format(name="a.caramos-look") == "Saved a.caramos-look"
    assert words.tr("a word en.json lacks") == "a word en.json lacks"
    assert words.pick({"vi": "Thanh liền", "en": "Solid bar"}) == "Solid bar"
    assert words.pick("CaramOS") == "CaramOS"
    assert words.megabytes(12_345_678) == "12.3"


def test_vietnamese_words(monkeypatch):
    monkeypatch.setattr(words, "LANG", "vi")
    assert words.tr("Áp dụng") == "Áp dụng"
    assert words.pick({"vi": "Thanh liền", "en": "Solid bar"}) == "Thanh liền"
    assert words.megabytes(12_345_678) == "12,3"


def test_a_name_loses_its_light_or_dark_in_both_languages():
    assert words.bare("Kiểu Windows sáng") == "Kiểu Windows"
    assert words.bare("Kiểu macOS tối") == "Kiểu macOS"
    assert words.bare("Windows style, light") == "Windows style"
    assert words.bare("Classic Unity, dark") == "Classic Unity"
    assert words.bare("CaramOS") == "CaramOS"


def tr_keys():
    """The constant arguments of every tr() call in look/*.py, and the calls whose argument is not a constant."""
    keys, other = set(), []
    for f in sorted(LOOK.glob("*.py")):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr":
                arg = node.args[0]
                if isinstance(arg, ast.Constant):
                    keys.add(arg.value)
                else:
                    other.append(f"{f.name}:{node.lineno}")
    return keys, other



@pytest.mark.parametrize("env, lang", [
    ({"LANG": "vi_VN.UTF-8"}, "vi"),
    ({"LANG": "vi_VN"}, "vi"),
    ({"LANG": "en_US.UTF-8", "LC_TIME": "vi_VN.UTF-8"}, "vi"),  # an English session with Vietnamese dates
    ({"LANG": "vi_VN.UTF-8", "LC_TIME": "en_GB.UTF-8"}, "en"),
    ({"LANG": "vi_VN.UTF-8", "LC_TIME": "en_GB.UTF-8", "LC_ALL": "vi_VN.UTF-8"}, "vi"),
    ({"LANG": "en_US.UTF-8", "LANGUAGE": "vi"}, "en"),  # LANGUAGE picks words, not dates
    ({}, "en"),
])
def test_dates_follow_lc_time(env, lang):
    import words
    assert words.time_language(env) == lang

def wallpaper_names():
    return {f.stem for f in (ROOT / "assets/wallpapers").glob("*.jpg")}


def test_every_vietnamese_word_in_the_code_goes_through_tr():
    loose = []
    for f in sorted(LOOK.glob("*.py")):
        if f.name in NOT_WORDS_FILES or f.name == "words.py":
            continue
        src = f.read_text(encoding="utf-8")
        tree = ast.parse(src)
        skip = set()
        for node in ast.walk(tree):
            body = getattr(node, "body", None)
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef)) and body and \
                    isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
                skip.add(id(body[0].value))  # docstrings
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "tr":
                skip.update(id(a) for a in node.args)
        for node in ast.walk(tree):
            if id(node) in skip or not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            text = node.value
            if len(text) > 300:  # the JavaScript patches: test_every_vietnamese_word_in_javascript_has_english
                continue
            if "Name[vi]=" in text:
                text = re.sub(r"Name\[vi\]=[^\n]*", "", text)
            if VI.search(text) and text not in NOT_WORDS:
                loose.append(f"{f.name}:{node.lineno}: {text[:60]!r}")
    assert loose == []


def test_every_word_in_the_code_has_its_english():
    keys, other = tr_keys()
    # tr(f.stem): the wallpapers' names, by their file name.
    assert len(other) == 2 and all(o.startswith("customize.py:") for o in other), other
    assert sorted(keys - EN.keys()) == []
    assert sorted(wallpaper_names() - EN.keys()) == []
    assert sorted(EN.keys() - keys - wallpaper_names()) == []  # nothing left over from words the code dropped


def test_the_english_is_english_and_keeps_the_placeholders():
    for vi, en in EN.items():
        assert en.strip() and not VI.search(en), (vi, en)
        assert sorted(PLACEHOLDER.findall(vi)) == sorted(PLACEHOLDER.findall(en)) or vi == "Chọn bộ {part}", vi


def pairs():
    found = []

    def walk(o, where):
        if isinstance(o, dict):
            if set(o) >= {"vi", "en"} and isinstance(o["vi"], str):
                found.append((where, o["vi"], o["en"]))
                return
            for v in o.values():
                walk(v, where)
        elif isinstance(o, list):
            for v in o:
                walk(v, where)
    for f in sorted(LOOK.rglob("*.json")):
        if f.name != "en.json":
            walk(json.loads(f.read_text(encoding="utf-8")), str(f.relative_to(LOOK)))
    return found


def test_every_look_file_says_it_in_english_too():
    found = pairs()
    assert len(found) > 200
    bad = [(w, vi, en) for w, vi, en in found if not en.strip() or VI.search(en)]
    assert bad == []


def test_the_presets_drop_light_and_dark_the_same_way_in_english():
    for f in sorted((LOOK / "presets").glob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        vi, en = p["name"]["vi"], p["name"]["en"]
        assert (words.bare(vi) == vi) == (words.bare(en) == en), f.name


JS = [LOOK / "launchpad.js", LOOK / "winstart.js", LOOK / "launcher.js", LOOK / "caramos-today/applet.js",
      *sorted((ROOT / "applets").glob("*/applet.js"))]
QUOTED_VI = re.compile(r"""(['`])((?:(?!\1).)*[À-ỹđĐ](?:(?!\1).)*)\1""")
# Vietnamese in JavaScript that is not words on screen: folding accents for search, the Đ group, and the lunar months'
# names, which an English session never reaches.
JS_NOT_WORDS = ("normalize('NFD')", "c === 'Đ'", "'Giêng'")


def js_sources():
    for f in JS:
        yield f.name, f.read_text(encoding="utf-8")
    src = (LOOK / "apply.py").read_text(encoding="utf-8")
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) > 300:
            yield f"apply.py:{node.lineno}", node.value


def test_every_vietnamese_word_in_javascript_has_english():
    loose = []
    for name, text in js_sources():
        for n, line in enumerate(text.splitlines(), 1):
            code = line.split("//")[0] if not line.lstrip().startswith("*") else ""
            if not QUOTED_VI.search(code) or any(s in code for s in JS_NOT_WORDS):
                continue
            if not re.search(r"\btr\(|\bVI \?|\bvi \?|startsWith\('vi'\)", code) and "? '" not in code:
                loose.append(f"{name}:{n}: {line.strip()[:80]}")
    assert loose == []
    for name, text in js_sources():
        for m in re.finditer(r"\btr\((['`])(.*?)\1,\s*(['`])(.*?)\3\)", text, re.S):
            assert not VI.search(m.group(4)), (name, m.group(2))


@pytest.mark.parametrize("lang, expected", [("en_US.UTF-8", "Automatic"), ("vi_VN.UTF-8", "Tự động")])
def test_words_made_when_a_module_loads_follow_the_session(lang, expected):
    env = {k: v for k, v in os.environ.items() if k not in ("LC_ALL", "LC_MESSAGES", "LANGUAGE")}
    env["LANG"] = lang
    out = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import motion; "
                          "print(motion.NAMES['auto'])", str(LOOK)], env=env, capture_output=True, text=True,
                         check=True)
    assert out.stdout.strip() == expected


# Words on screen without a Vietnamese letter ("Xong") pass the test above: whatever a widget shows goes through
# tr() too, except these, the same in both languages.
SAME_IN_BOTH = {"Menu"}
UI_KEYWORDS = {"label", "title", "subtitle", "description", "button_label", "tooltip_text", "placeholder_text", "body",
               "heading"}


def shown_constants(value):
    """The string constants that reach a widget as they are: through `a if b else c`, `a + b` and `a or b`, not
    through a call (tr, pick, a format) or a key (p["name"])."""
    if isinstance(value, ast.Constant) and isinstance(value.value, str):
        yield value
    elif isinstance(value, ast.IfExp):
        yield from shown_constants(value.body)
        yield from shown_constants(value.orelse)
    elif isinstance(value, ast.BinOp):
        yield from shown_constants(value.left)
        yield from shown_constants(value.right)
    elif isinstance(value, ast.BoolOp):
        for v in value.values:
            yield from shown_constants(v)


def test_every_word_a_widget_shows_goes_through_tr():
    loose = []
    for f in sorted(LOOK.glob("*.py")):
        for node in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call):
                continue
            shown = [k.value for k in node.keywords if k.arg in UI_KEYWORDS]
            if ast.unparse(node.func).endswith(("Toast", "set_label", "set_title", "set_subtitle", "set_tooltip_text",
                                                "set_button_label", "set_description")):
                shown += node.args
            for value in shown:
                for c in shown_constants(value):
                    if re.search(r"[A-Za-zÀ-ỹ]{2}", c.value) and c.value not in SAME_IN_BOTH:
                        loose.append(f"{f.name}:{c.lineno}: {c.value!r}")
    assert loose == []


# The login script runs motion.py with python3 -I (and download.py, engine.py, session.py run the same way): the
# script's own folder is then not on sys.path, so each puts it there before it imports words.py.
@pytest.mark.parametrize("name", ["motion.py", "download.py", "engine.py", "session.py"])
def test_a_module_run_as_a_script_finds_words_under_isolated_python(name, tmp_path):
    probe = ("import runpy, sys; runpy.run_path(sys.argv[1], run_name='probe')")
    run = subprocess.run([sys.executable, "-I", "-c", probe, str(LOOK / name)], cwd=tmp_path, capture_output=True,
                         text=True, env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8"})
    assert run.returncode == 0, run.stderr


# "Máy này" says nothing about what it holds (the owner, 11/12): a label names what is inside ("Mọi tài khoản"), and a
# sentence names what it is about. Banned in every word a person can see, in both languages.
BANNED = (re.compile(r"máy\s+này", re.I), re.compile(r"\bthis\s+(computer|machine)\b", re.I))


def strings_in(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from strings_in(k)
            yield from strings_in(v)
    elif isinstance(o, list):
        for v in o:
            yield from strings_in(v)


def every_shown_string():
    """(where, text) for every string that can reach a screen: en.json both ways, every JSON file of the app (module
    and preset names, applet and extension metadata), every string constant of the Python code but docstrings, and the
    JavaScript of the applets, the extension and the patches, comments left out."""
    for vi, en in EN.items():
        yield "en.json", vi
        yield "en.json", en
    for f in sorted([*LOOK.rglob("*.json"), *(ROOT / "applets").rglob("*.json")]):
        if f.name != "en.json":
            for s in strings_in(json.loads(f.read_text(encoding="utf-8"))):
                yield str(f.relative_to(ROOT)), s
    for f in sorted(LOOK.rglob("*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree)
                if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef)) and n.body
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                yield f"{f.relative_to(ROOT)}:{node.lineno}", node.value
    for f in sorted({*JS, *LOOK.rglob("*.js"), *(ROOT / "applets").rglob("*.js")}):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.lstrip().startswith(("//", "*", "/*")):
                yield f"{f.relative_to(ROOT)}:{n}", line


def test_no_may_nay_anywhere_a_person_sees():
    import unicodedata
    seen = list(every_shown_string())
    assert len(seen) > 1000
    bad = [(where, text[:80]) for where, text in seen
           if any(p.search(unicodedata.normalize("NFC", text)) for p in BANNED)]
    assert bad == []


@pytest.mark.parametrize("text", ["Máy này", "MÁY NÀY không có", "trên máy  này", "This computer", "on this machine"])
def test_the_ban_catches_every_spelling(text):
    import unicodedata
    assert any(p.search(unicodedata.normalize("NFC", text)) for p in BANNED)
    assert any(p.search(unicodedata.normalize("NFC", unicodedata.normalize("NFD", text))) for p in BANNED)
