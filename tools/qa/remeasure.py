#!/usr/bin/env python3
"""Measure the shots of a QA run again with the measure.py next to this file, without the VM: after measure.py changed.

    remeasure.py RUN_DIR [LOOK ...]   (RUN_DIR/<look>/<edition>/m.jsonl is written again from rest.png and h-*.png)
"""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent


def again(d):
    lines = []
    for line in (d / "m.jsonl").read_text().splitlines():
        j = json.loads(line)
        shot = d / f"h-{j['edge']}-{j['n']}.png"
        if shot.exists():
            axis = "v" if j["edge"] == "left" else "h"  # as run.sh
            out = subprocess.run([sys.executable, str(HERE / "measure.py"), "patch", str(d / "rest.png"), str(shot),
                                  str(j["x"]), str(j["y"]), str(j["band"][0]), str(j["band"][1]), axis],
                                 capture_output=True, text=True, check=True).stdout
            j["m"] = json.loads(out)
        lines.append(json.dumps(j))
    (d / "m.jsonl").write_text("\n".join(lines) + "\n")


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    run = pathlib.Path(argv[1])
    looks = argv[2:] or sorted(p.name for p in run.iterdir() if p.is_dir() and p.name != "tools")
    for look in looks:
        for d in sorted((run / look).glob("*/m.jsonl")):
            again(d.parent)
            print(d.parent)


if __name__ == "__main__":
    main(sys.argv)
