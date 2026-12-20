"""tools/qa/perf.py: the RAM and CPU table of tools/qa/perf.sh's runs, told against the budget (docs/acceptance.md H)."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PERF = ROOT / "tools" / "qa" / "perf.py"


def run(label, used, cpu, cinnamon=180.0, busy=0.0):
    procs = [{"comm": "cinnamon", "pss": cinnamon, "rss": 250.0, "anon": 100.0, "cpu": busy},
             {"comm": "Xorg", "pss": 73.0, "rss": 115.0, "anon": 36.0, "cpu": 0.2}]
    return "RAMJSON " + json.dumps({"label": label, "used_mib": used, "cpu_total": cpu, "procs": procs}) + "\n"


def table(tmp_path, runs, *args):
    d = tmp_path / "perf"
    d.mkdir()
    for name, text in runs.items():
        (d / f"{name}.txt").write_text("host loadavg 1 1 1\n" + text, encoding="utf-8")
    return subprocess.run([sys.executable, str(PERF), str(tmp_path), *args], capture_output=True, text=True)


def test_the_median_of_the_runs_is_told_against_caramos_classic(tmp_path):
    runs = {f"cin-caramos-classic-{n}": run(f"cin-caramos-classic-{n}", u, 0.2) for n, u in ((1, 844), (2, 862), (3, 850))}
    runs.update({f"cin-hypr-dark-{n}": run(f"cin-hypr-dark-{n}", u, c, busy=b)
                 for n, u, c, b in ((1, 897, 18.75, 72.8), (2, 903, 0.3, 0.4), (3, 890, 19.0, 70.0))})
    runs.update({f"cin-caramos-{n}": run(f"cin-caramos-{n}", u, 0.3) for n, u in ((1, 920), (2, 913), (3, 917))})
    r = table(tmp_path, runs, "--ram", "60", "--cpu", "2")
    assert r.returncode == 1, r.stderr
    rows = {line.split("|")[1].strip(): line for line in r.stdout.splitlines() if line.startswith("| ")}
    assert "| 844/862/850 | 850 | +0 |" in rows["caramos-classic"] and rows["caramos-classic"].endswith("| ok |")
    assert "| 897/903/890 | 897 | +47 |" in rows["hypr-dark"] and "FAIL CPU 18.8 > 2.0" in rows["hypr-dark"]
    assert "| 920/913/917 | 917 | +67 |" in rows["caramos"] and "FAIL RAM +67 > +60" in rows["caramos"]
    assert "busy at rest: cinnamon 70 %" in r.stdout  # the last run's busy programs, to start looking
    assert r.stdout.splitlines()[-2:] == ["FAIL cin caramos: RAM +67 > +60", "FAIL cin hypr-dark: CPU 18.8 > 2.0"]
    other = tmp_path / "other"
    other.mkdir()
    r = table(other, runs, "--ram", "80", "--cpu", "20")
    assert r.returncode == 0 and "FAIL" not in r.stdout


def test_without_runs_it_says_so(tmp_path):
    r = table(tmp_path, {})
    assert r.returncode == 1 and "no runs in" in r.stderr


def test_a_session_that_tried_every_look_is_told_against_its_look_after_a_restart(tmp_path):
    runs = {f"xfce-caramos-classic-{n}": run(f"xfce-caramos-classic-{n}", 546, 0.2) for n in (1, 2, 3)}
    runs.update({f"xfce-win-dark-{n}": run(f"xfce-win-dark-{n}", u, 0.2) for n, u in ((1, 563), (2, 549), (3, 557))})
    runs["xfce-switched-win-dark-1"] = run("xfce-switched-win-dark-1", 678, 0.3)
    r = table(tmp_path, runs, "--switch", "40")
    rows = {line.split("|")[1].strip(): line for line in r.stdout.splitlines() if line.startswith("| ")}
    assert "| 678 | 678 | +121 |" in rows["switched-win-dark"] and "FAIL RAM +121 > +40" in rows["switched-win-dark"]
    assert rows["win-dark"].endswith("| ok |")  # +11 over caramos-classic
    assert r.returncode == 1 and r.stdout.splitlines()[-1] == "FAIL xfce switched-win-dark: RAM +121 > +40"
