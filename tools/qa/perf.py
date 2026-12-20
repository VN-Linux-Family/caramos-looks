#!/usr/bin/python3
"""tools/qa/perf.py OUT [--ram MIB] [--cpu PERCENT] [--switch MIB]: the table of tools/qa/perf.sh's runs, told against the budget.

Reads OUT/perf/EDITION-PRESET-N.txt (one RAMJSON line each, tools/qa/vm/ram.sh). For each edition and look: the
median of the runs of used RAM (MemTotal - MemAvailable), its distance from caramos-classic on the same edition, the
PSS of the desktop's own programs, and the CPU of the whole machine at rest (% of all CPUs over 60 s).

The budget (docs/acceptance.md H1-H3, waiting for the owner's numbers): a look may use at most --ram MiB more than
caramos-classic on the same edition, and the machine at rest at most --cpu % of its CPUs. A look over either line is
marked FAIL and the exit status is 1. Without caramos-classic in OUT only the CPU line is checked. A session that
tried every look (perf.sh QA_SWITCH=1, row "switched-LOOK") may use at most --switch MiB more than LOOK after a
restart.
"""
import argparse
import collections
import glob
import json
import os
import re
import statistics
import sys

WATCH = ["cinnamon", "Xorg", "nemo-desktop", "xfce4-panel", "xfwm4", "xfdesktop", "wrapper-2.0"]
CLASSIC = "caramos-classic"


def load(out):
    runs = collections.defaultdict(list)
    for path in sorted(glob.glob(os.path.join(out, "perf", "*.txt"))):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("RAMJSON "):
                    run = json.loads(line[8:])
                    m = re.match(r"(.+?)-(.+)-(\d+)$", run["label"])
                    if m:
                        runs[(m.group(1), m.group(2))].append(run)
    return runs


def pss(runs, comm):
    return statistics.median(sum(p["pss"] for p in r["procs"] if p["comm"] == comm) for r in runs)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("out")
    ap.add_argument("--ram", type=float, default=60, help="MiB over caramos-classic (default 60)")
    ap.add_argument("--cpu", type=float, default=1, help="%% of all CPUs at rest (default 1)")
    ap.add_argument("--switch", type=float, default=40, help="MiB a session that tried every look keeps (default 40)")
    a = ap.parse_args()
    runs = load(a.out)
    if not runs:
        sys.exit(f"no runs in {a.out}/perf")
    failed = []
    for ed in sorted({e for e, _ in runs}):
        looks = sorted((l for e, l in runs if e == ed), key=lambda l: (l != CLASSIC, l))
        base = statistics.median(r["used_mib"] for r in runs[(ed, CLASSIC)]) if (ed, CLASSIC) in runs else None
        cols = [c for c in WATCH if any(p["comm"] == c for l in looks for r in runs[(ed, l)] for p in r["procs"])]
        print(f"\n### {ed}\n")
        print("| look | runs | used MiB | vs classic (switched: vs the look after a restart) | " + " | ".join(f"{c} PSS" for c in cols) +
              " | CPU at rest % | budget |")
        print("|" + "---|" * (6 + len(cols)))
        for look in looks:
            rs = runs[(ed, look)]
            used = statistics.median(r["used_mib"] for r in rs)
            cpu = statistics.median(r["cpu_total"] for r in rs)
            fresh, limit = base, a.ram
            if look.startswith("switched-"):
                first = runs.get((ed, look[len("switched-"):]))
                fresh = statistics.median(r["used_mib"] for r in first) if first else None
                limit = a.switch
            delta = used - fresh if fresh is not None else None
            bad = []
            if delta is not None and delta > limit:
                bad.append(f"RAM +{delta:.0f} > +{limit:.0f}")
            if cpu > a.cpu:
                bad.append(f"CPU {cpu:.1f} > {a.cpu:.1f}")
            if bad:
                failed.append(f"{ed} {look}: " + ", ".join(bad))
            print(f"| {look} | {'/'.join(str(round(r['used_mib'])) for r in rs)} | {used:.0f} | " +
                  (f"{delta:+.0f}" if delta is not None else "") + " | " +
                  " | ".join(f"{pss(rs, c):.1f}" for c in cols) + f" | {cpu:.2f} | " +
                  ("FAIL " + "; ".join(bad) if bad else "ok") + " |")
            hot = sorted(((p["cpu"], p["comm"]) for r in rs[-1:] for p in r["procs"] if p["cpu"] >= 1), reverse=True)
            if hot:
                print(f"|  | busy at rest: " + ", ".join(f"{c} {v:.0f} %" for v, c in hot[:3]) + " |")
    print()
    for line in failed:
        print("FAIL", line)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
