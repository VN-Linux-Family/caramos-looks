"""Xfce must look and behave like Cinnamon (owner, 20/12: "xfce PHẢI GIỐNG CINNAMON"). Every place where CaramOS
Looks lets Xfce differ (an option or a choice hidden there, a style chooser hidden, a summary of its own, a row of
docs/system-design.md section 5) is an open gap with a work item (OPEN_GAPS, docs/system-design.md section 5), or an
exception the owner approved (APPROVED, docs/acceptance.md "Ngoại lệ đã duyệt"). A new one fails here: make Xfce do
it, never hide it. A gap fixed fails here as well until its line goes."""
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = pathlib.Path(os.environ.get("LOOK_DIR", ROOT / "dist" / "look"))
if not (LOOK / "engine.py").exists():
    subprocess.run([sys.executable, str(ROOT / "tools" / "build.py")], check=True)
sys.path.insert(0, str(LOOK))
import engine  # noqa: E402

DOCS = ROOT / "docs"

# Every place where Xfce still differs from Cinnamon: {place: work item of docs/system-design.md section 5}. Fix a gap,
# then take its lines out here and in the docs. Never add a line to hide something new on Xfce: do it on Xfce.
OPEN_GAPS = {
    # G1: Start kiểu Windows 11
    "option start-menu/win11 pin_rows": "G1",
    "option start-menu/win11 recommended": "G1",
    "option start-menu/win11 view": "G1",
    "option start-menu/win11 columns": "G1",
    "option start-menu/win11 icon_size": "G1",
    "option start-menu/win11 size": "G1",
    "option start-menu/win11 recent": "G1",
    "option start-menu/win11 transparency": "G1",
    "option start-menu/win11 flat": "G1",
    "row X5": "G1",
    # G2: Control Center styles
    "styles control-center": "G2",
    "row X15": "G2",
    # G3: Góp ý và hỗ trợ
    "row X8": "G3",
    # G4: lock screen
    "option clock/clock lock_clock": "G4",
    "option clock/clock lock_still": "G4",
    "option clock/clock lock_message": "G4",
    # G5: hot corners
    "option windows/caramos hot_corner": "G5",
    "option windows/caramos hot_corner_place": "G5",
    "option windows/chromeos hot_corner": "G5",
    "option windows/chromeos hot_corner_place": "G5",
    "option windows/fluent hot_corner": "G5",
    "option windows/fluent hot_corner_place": "G5",
    "option windows/mactahoe hot_corner": "G5",
    "option windows/mactahoe hot_corner_place": "G5",
    # G6: the taskbar's options
    "option taskbar/blocks bar_border_color": "G6",
    "option taskbar/blocks bar_glass": "G6",
    "option taskbar/blocks start_transparency": "G6",
    "option taskbar/blocks start_radius": "G6",
    "option taskbar/blocks start_icon": "G6",
    "option taskbar/blocks start_border": "G6",
    "option taskbar/blocks start_border_color": "G6",
    "option taskbar/blocks start_glass": "G6",
    "option taskbar/blocks apps_border_color": "G6",
    "option taskbar/blocks apps_glass": "G6",
    "choice taskbar/blocks workspaces_style=big": "G6",
    "option taskbar/blocks tray_place": "G6",
    "option taskbar/blocks tray_transparency": "G6",
    "option taskbar/blocks tray_radius": "G6",
    "option taskbar/blocks tray_border": "G6",
    "option taskbar/blocks tray_border_color": "G6",
    "option taskbar/blocks tray_glass": "G6",
    "option taskbar/blocks today_place": "G6",
    "option taskbar/bar start_place": "G6",
    "option taskbar/dock start_place": "G6",
    "option taskbar/islands start_place": "G6",
    "option taskbar/shelf start_place": "G6",
    "option taskbar/dock glass": "G6",
    "option taskbar/unity glass": "G6",
    # G7: the other rows of docs/system-design.md section 5, each to check by crops on both editions
    "row X1": "G7",
    "row X2": "G7",
    "row X3": "G7",
    "row X4": "G7",
    "row X6": "G7",
    "row X7": "G7",
    "row X9": "G7",
    "row X10": "G7",
    "row X11": "G7",
    "row X12": "G7",
    "row X13": "G7",
    "row X14": "G7",
    "row X16": "G7",
    "row X17": "G7",
    "row X18": "G7",
    "row X19": "G7",
    # G8: words and choices of Xfce's own
    "summary caramos": "G8",
    "summary caramos-dark": "G8",
    "summary win-light": "G8",
    "summary win-dark": "G8",
    "summary mac-light": "G8",
    "summary mac-dark": "G8",
    "summary hypr-light": "G8",
    "summary hypr-dark": "G8",
    "spin start-button/khe icon=khe-spin": "G8",
    "grey topbar/menubar corners": "G8",
    "applies start-menu/cinnamenu recent": "G8",
    "applies start-menu/cinnamenu flat": "G8",
}

# Differences the owner approved, by name and date: {place: "owner, dd/mm: why"}. Also listed in docs/acceptance.md,
# "Ngoại lệ đã duyệt". Only the owner adds a line here.
APPROVED = {}

# The plugin features CaramOS's xfce4-caramos-plugin carries (its data/features): an option marked with one of them
# comes to Xfce with the plugin, so it does not differ.
PLUGIN_HAS = set(engine.XFCE_FEATURES) | set(engine.XFCE_SLOT_FEATURES.values())


def module_files():
    for mj in sorted((LOOK / "modules").glob("*/*/module.json")):
        yield f"{mj.parent.parent.name}/{mj.parent.name}", json.loads(mj.read_text(encoding="utf-8"))


def section5_rows():
    text = (DOCS / "system-design.md").read_text(encoding="utf-8")
    part = text.split("\n## 5.", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^\| (X\d+) \|", part, re.M)


def xfce_differences():
    """Every place CaramOS Looks makes or lets Xfce differ from Cinnamon, as a set of names (OPEN_GAPS's keys)."""
    out = set()
    for mid, m in module_files():
        if m.get("description_xfce") and m["description_xfce"].get("until") not in PLUGIN_HAS:
            out.add(f"description {mid}")
        for o in m.get("options", []):
            if engine.xfce_off(o, PLUGIN_HAS):
                out.add(f"option {mid} {o['key']}")
            if o.get("xfce_grey"):
                out.add(f"grey {mid} {o['key']}")
            if o.get("xfce_applies"):
                out.add(f"applies {mid} {o['key']}")
            for c in o.get("choices", []):
                if engine.xfce_off(c, PLUGIN_HAS):
                    out.add(f"choice {mid} {o['key']}={c['value']}")
                if c.get("spin"):
                    out.add(f"spin {mid} {o['key']}={c['value']}")
    out |= {f"styles {slot}" for slot in engine.XFCE_NO_STYLES}
    out |= {f"slot {slot}" for slot in engine.XFCE_SLOTS_OFF if engine.XFCE_SLOT_FEATURES.get(slot) not in PLUGIN_HAS}
    for p in sorted(engine.PRESETS.glob("*.json")):
        preset = json.loads(p.read_text(encoding="utf-8"))
        if preset.get("summary_xfce") and preset["summary_xfce"] != preset.get("summary"):
            out.add(f"summary {p.stem}")
    out |= {f"row {x}" for x in section5_rows()}
    return out


def test_every_place_xfce_differs_is_an_open_gap_or_approved():
    """Owner (20/12): Xfce must be like Cinnamon. A new option hidden on Xfce, a new style chooser hidden, a new row
    in docs/system-design.md section 5 fails: do it on Xfce. A gap fixed fails too, until its line is taken out."""
    found = xfce_differences()
    known = set(OPEN_GAPS) | set(APPROVED)
    new = sorted(found - known)
    gone = sorted(known - found)
    assert not new, ("Xfce khác Cinnamon ở chỗ mới (làm cho Xfce giống, đừng ẩn; chỉ chủ dự án duyệt ngoại lệ): "
                     + ", ".join(new))
    assert not gone, ("Hết khác, xoá dòng trong OPEN_GAPS và trong docs/system-design.md mục 5: " + ", ".join(gone))
    assert not set(OPEN_GAPS) & set(APPROVED)


def test_every_open_gap_has_a_work_item_in_the_docs():
    """The work items of docs/system-design.md section 5 (G1, G2...) and OPEN_GAPS name the same gaps: no gap without
    a work item, no work item left after its gap is closed."""
    text = (DOCS / "system-design.md").read_text(encoding="utf-8")
    part = text.split("\n## 5.", 1)[1].split("\n## ", 1)[0]
    items = set(re.findall(r"^\| (G\d+) \|", part, re.M))
    pinned = set(OPEN_GAPS.values())
    assert pinned <= items, f"no work item in the docs for {sorted(pinned - items)}"
    # A work item may stand without a code entry (the date pill, the QA run's FAILs), but every code-named one is pinned
    for g in sorted(items - pinned):
        row = re.search(rf"^\| {g} \|.*$", part, re.M).group(0)
        assert "`" not in row.split("|")[2], f"{g} names a place in the code but pins nothing in OPEN_GAPS"


def test_approved_exceptions_are_the_docs_list():
    """docs/acceptance.md's "Ngoại lệ đã duyệt" lists exactly APPROVED (empty until the owner approves one)."""
    text = (DOCS / "acceptance.md").read_text(encoding="utf-8")
    part = text.split("## Ngoại lệ đã duyệt", 1)[1].split("\n## ", 1)[0]
    listed = set(re.findall(r"^\| `([^`]+)` \|", part, re.M))
    assert listed == set(APPROVED)


def test_the_collector_sees_a_hidden_option():
    """The check is not blind: an option marked "xfce": false is found, as is one whose plugin feature is unknown."""
    assert engine.xfce_off({"xfce": False}, PLUGIN_HAS)
    assert engine.xfce_off({"xfce": "launcher-99"}, PLUGIN_HAS)
    assert not engine.xfce_off({"xfce": "launcher-4"}, PLUGIN_HAS)
