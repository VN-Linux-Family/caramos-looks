#!/usr/bin/env python3
"""schema/look-1.json: the JSON Schema of look.json, the one file in a .caramos-look (design 7.2), made from the
modules and presets in look/.

    tools/schema.py            write schema/look-1.json
    tools/schema.py --check    exit 1 when schema/look-1.json is not what the modules make (the tests run this)

The schema says what a good file holds: every part (slot) with a module this repo has, every option with a value its
module allows. CaramOS Looks reads files more loosely (engine.read_look_json): a part it lacks falls back to the look's
own and is named to the person, an unknown field is left out and logged, a number out of range is brought into it.
Version 1 stays as it is once released; a field that changes meaning takes schema 2, which the engine must read
next to 1. VNLF's contest checks entries against this file (design 7.17).
"""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOK = ROOT / "look"
OUT = ROOT / "schema" / "look-1.json"
PIN = r"^[A-Za-z0-9][A-Za-z0-9._+-]*\.desktop$"  # engine.PIN_RE
PICTURE = r"^[^/.][^/]*$"  # a picture's file name in its folder, or "caramos"; never a path
PRIZES = ["first", "second", "third", "most-voted"]


def option(o):
    t = o["type"]
    if t == "int":
        number = {"type": "integer", "minimum": o["min"], "maximum": o["max"]}
        return {"anyOf": [number, {"const": "pill"}]} if o.get("pill") else number  # "pill": round ends (engine.PILL)
    if t == "switch":
        return {"type": "boolean"}
    if t in ("choice", "image"):
        # "was": a value before (a switch's true, now "show"), still good in a file made then
        was = [w for c in o["choices"] for w in c.get("was", ())] if t == "choice" else []
        return {"enum": [c["value"] for c in o["choices"]] + o.get("retired", []) + was}
    if t == "color":
        if o.get("auto") and o.get("none"):  # "none": a block with no background of its own (engine.NONE)
            return {"type": "string", "pattern": "^(#[0-9a-fA-F]{6}|auto|none)$"}
        if o.get("auto"):  # "auto": the look picks the colour (engine.AUTO)
            return {"type": "string", "pattern": "^(#[0-9a-fA-F]{6}|auto)$"}
        return {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$"}
    if t == "set":  # the choices switched on (the Control Center's tiles)
        return {"type": "array", "uniqueItems": True, "items": {"enum": [c["value"] for c in o["choices"]]}}
    if t == "text":  # one line; "check": "strftime" (engine.STRFTIME) is checked by CaramOS Looks itself
        return {"type": "string", "minLength": 0 if o.get("empty") else 1, "maxLength": o.get("max", 80),
                "pattern": "^[^\\u0000-\\u001f]*$"}
    if t == "file":
        pic = {"type": "string", "maxLength": 255, "pattern": PICTURE}
        return {"anyOf": [pic, {"const": ""}]} if o.get("same") else pic  # "": "Như ảnh trên"
    raise SystemExit(f"{o['key']}: no schema for option type {t}")


def schema():
    slots = {}
    mods = [json.loads(f.read_text(encoding="utf-8")) for f in sorted(LOOK.glob("modules/*/*/module.json"))]
    for m in mods:
        props = {"use": {"const": m["id"]}, **{o["key"]: option(o) for o in m.get("options", [])}}
        # "moved": an option that went to another part (Cửa sổ's fonts to Phông chữ) stays good in a file made before
        for key, to in m.get("moved", {}).items():
            props[key] = next(option(o) for x in mods if x["slot"] == to for o in x.get("options", []) if o["key"] == key)
        slots.setdefault(m["slot"], []).append({"type": "object", "required": ["use"], "additionalProperties": False,
                                                "properties": props})
        # "replaces": a module no longer there whose place it took (the Start button's "caramos"): a file made with it
        for was in m.get("replaces", {}):
            slots[m["slot"]].append({"type": "object", "required": ["use"], "additionalProperties": False,
                                     "properties": {**props, "use": {"const": was}}})
    presets = sorted(p.stem for p in LOOK.glob("presets/*.json"))
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://raw.githubusercontent.com/VN-Linux-Family/caramos-looks/main/schema/look-1.json",
        "title": "CaramOS look file, version 1",
        "description": "look.json, the only file in a .caramos-look zip (CaramOS Looks, caramos-looks). Made by "
                       "tools/schema.py from the modules; do not edit by hand.",
        "type": "object",
        "required": ["schema", "kind"],
        "additionalProperties": False,
        "properties": {
            "schema": {"const": 1},
            "kind": {"const": "caramos-look"},
            "restore": {"type": "boolean", "description": "true: CaramOS's own look; the other fields are not read"},
            "preset": {"anyOf": [{"enum": presets}, {"type": "null"}],
                       "description": "the look it was made from; parts the file leaves out come from it"},
            "variant": {"enum": ["light", "dark"]},
            "modules": {"type": "object", "additionalProperties": False,
                        "properties": {slot: {"oneOf": slots[slot]} for slot in sorted(slots)}},
            "pins": {"type": "array", "maxItems": 30, "items": {"type": "string", "pattern": PIN},
                     "description": "apps pinned to the taskbar, by their .desktop file name"},
            "award": {"type": "object", "required": ["contest", "prize"], "additionalProperties": False,
                      "description": "contest and prize of a winning look; trusted only in the signed official list",
                      "properties": {"contest": {"type": "string", "pattern": "^[0-9]{4}-[0-9]+$"},
                                     "prize": {"enum": PRIZES}}},
        },
    }


def text():
    return json.dumps(schema(), ensure_ascii=False, indent=1) + "\n"


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text():
            sys.exit(f"{OUT.relative_to(ROOT)} is not what the modules make: run tools/schema.py")
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_text(text(), encoding="utf-8")
