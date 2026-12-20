#!/bin/bash
# ram.sh LABEL [CPU_SECONDS] [SETTLE_SECONDS] | --up | --reboot: the desktop session's RAM and idle CPU, as the owner
# reads them (tools/qa/perf.sh; docs/acceptance.md H1-H3). In the VM, as the test user (sudo -n for the other users'
# processes).
#   --up      exit 0 when the session (cinnamon or xfce4-panel) runs
#   --reboot  restart the VM in 2 s
#   LABEL     wait until the session has run SETTLE_SECONDS (180), take the CPU over CPU_SECONDS (60), then print one
#             line "RAMJSON {...}" and a short summary:
#               used_mib   MemTotal - MemAvailable: what Task Manager shows, the number to compare. The sum of the
#                          programs' PSS is beside it, never instead: shared libraries make it lie about savings
#               procs      the 30 biggest programs by PSS (MiB): pss, rss, anon, cpu (% of one CPU over CPU_SECONDS)
#               cpu_total  the whole machine busy, % of all CPUs
case ${1:-} in
  --up) pgrep -x cinnamon >/dev/null || pgrep -x xfce4-panel >/dev/null; exit ;;
  --reboot) (sudo -n systemd-run --on-active=2 systemctl reboot >/dev/null 2>&1 || (sleep 2; sudo -n systemctl reboot)) &
            echo rebooting; exit 0 ;;
esac
LABEL=${1:-run} CPU_S=${2:-60} SETTLE=${3:-180}
exec sudo -n python3 - "$LABEL" "$CPU_S" "$SETTLE" <<'PY'
import os, sys, time, json
label, cpu_s, settle = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
HZ = os.sysconf("SC_CLK_TCK")

def uptime():
    return float(open("/proc/uptime").read().split()[0])

def pids():
    return [int(p) for p in os.listdir("/proc") if p.isdigit()]

def stat(pid):
    try:
        s = open(f"/proc/{pid}/stat").read()
    except OSError:
        return None
    comm = s[s.index("(") + 1:s.rindex(")")]
    f = s[s.rindex(")") + 2:].split()
    return comm, int(f[11]) + int(f[12]), int(f[19])  # comm, utime+stime, starttime

# 1. wait for the session to settle
session = None
for _ in range(600):
    for p in pids():
        st = stat(p)
        if st and st[0] in ("cinnamon", "xfce4-panel"):
            session = (p, st)
            break
    if session:
        break
    time.sleep(1)
if session:
    age = uptime() - session[1][2] / HZ
    if age < settle:
        time.sleep(settle - age)

def meminfo():
    m = {}
    for line in open("/proc/meminfo"):
        k, v = line.split(":")
        m[k] = int(v.split()[0])
    return m

def rollup(pid):
    r = {}
    try:
        for line in open(f"/proc/{pid}/smaps_rollup"):
            parts = line.split()
            if len(parts) >= 3 and parts[2] == "kB":
                r[parts[0].rstrip(":")] = int(parts[1])
    except OSError:
        return None
    return r

def cpu_all():
    f = open("/proc/stat").readline().split()[1:]
    v = list(map(int, f))
    return sum(v), v[3] + v[4]

# 2. CPU over cpu_s seconds
t0 = {p: stat(p) for p in pids()}
a0 = cpu_all()
time.sleep(cpu_s)
t1 = {p: stat(p) for p in pids()}
a1 = cpu_all()
busy = 100.0 * (1 - (a1[1] - a0[1]) / max(1, a1[0] - a0[0]))

# 3. memory
m = meminfo()
used = (m["MemTotal"] - m["MemAvailable"]) / 1024
rows = []
for p, st in t1.items():
    if not st:
        continue
    r = rollup(p)
    if not r or "Pss" not in r:
        continue
    cpu = 0.0
    if t0.get(p) and t0[p][2] == st[2]:
        cpu = 100.0 * (st[1] - t0[p][1]) / HZ / cpu_s
    try:
        cmd = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace").strip()
    except OSError:
        cmd = ""
    rows.append(dict(pid=p, comm=st[0], pss=r["Pss"] / 1024, rss=r.get("Rss", 0) / 1024,
                     anon=r.get("Pss_Anon", 0) / 1024, file=r.get("Pss_File", 0) / 1024,
                     shmem=r.get("Pss_Shmem", 0) / 1024, cpu=cpu, cmd=cmd[:90]))
rows.sort(key=lambda r: -r["pss"])
out = dict(label=label, used_mib=round(used, 1), total_mib=round(m["MemTotal"] / 1024), cpu_total=round(busy, 2),
           shmem_mib=round(m["Shmem"] / 1024, 1), cached_mib=round(m["Cached"] / 1024, 1),
           pss_sum=round(sum(r["pss"] for r in rows), 1),
           session_age=round(uptime() - session[1][2] / HZ) if session else None,
           procs=[{k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()} for r in rows[:30]],
           cpu_top=[{"comm": r["comm"], "cpu": round(r["cpu"], 2)} for r in sorted(rows, key=lambda r: -r["cpu"])[:8]])
print("RAMJSON " + json.dumps(out))
print(f"{label}: used {used:.0f} MiB, cpu {busy:.2f} %")
for r in rows[:15]:
    print(f"  {r['comm']:<22} pss {r['pss']:6.1f}  rss {r['rss']:6.1f}  anon {r['anon']:6.1f}  cpu {r['cpu']:5.2f}")
PY
