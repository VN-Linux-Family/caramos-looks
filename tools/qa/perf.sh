#!/bin/bash
# tools/qa/perf.sh OUT EDITION PRESET...: RAM and idle CPU of each look named, as docs/acceptance.md (H1-H3) reads
# them, on one VM. For each PRESET: apply it (vm/apply.sh), then RUNS times (QA_RUNS, default 3): restart the VM,
# wait for the session, let it settle 180 s after it started, take the CPU over 60 s and the memory
# (vm/ram.sh). Writes OUT/perf/EDITION-PRESET-N.txt (one RAMJSON line each); tools/qa/perf.py OUT tells the
# result against caramos-classic.
#
# Same VM, same screen size, same RAM for every look; nothing else running on the host (a busy host makes the VM
# boot late, not use more RAM, but the CPU numbers drift). Put caramos-classic in the list: it is the yardstick.
#   QA_RUN    runs a local script in the VM as the test user, e.g. "vm-dev.sh run" (as tools/qa/run.sh)
#   QA_RUNS   restarts per look (3: the median is reported)
#   QA_NOAPPLY=1  measure the look in use as it is
#   QA_SWITCH=1   then, after one more restart, apply every PRESET in turn in that one session (as a person trying
#                 looks), back to the first, and measure that session: EDITION-switched-FIRST-1.txt (H3)
# The VM logs in by itself after a restart (autologin): a login screen would stop the session from starting.
set -u
OUT=$1 ED=$2; shift 2
: "${QA_RUN:?QA_RUN: the command that runs a script in the VM}"
HERE=$(cd "$(dirname "$0")" && pwd)
RUNS=${QA_RUNS:-3}
D="$OUT/perf"
mkdir -p "$D"

vmrun() { timeout "$1" $QA_RUN "$HERE/vm/$2" "${@:3}" 2>/dev/null | grep -v '^\[' ; }
session_up() {  # the VM back from a restart, its desktop session running (up to 5 min)
  local n
  for n in $(seq 60); do
    vmrun 30 ram.sh --up >/dev/null && return 0
    sleep 5
  done
  return 1
}

for preset in "$@"; do
  [ -z "${QA_NOAPPLY:-}" ] && vmrun 1300 apply.sh "$preset" | head -1
  for n in $(seq "$RUNS"); do
    vmrun 60 ram.sh --reboot >/dev/null
    sleep 25
    session_up || { echo "$preset: the VM did not come back" >&2; exit 1; }
    vmrun 600 ram.sh "$ED-$preset-$n" > "$D/$ED-$preset-$n.txt"
    grep -m1 -v RAMJSON "$D/$ED-$preset-$n.txt"
  done
done

if [ -n "${QA_SWITCH:-}" ]; then
  vmrun 60 ram.sh --reboot >/dev/null
  sleep 25
  session_up || { echo "switch: the VM did not come back" >&2; exit 1; }
  sleep 120
  for preset in "$@" "$1"; do
    vmrun 1300 apply.sh "$preset" | head -1
    sleep 40
  done
  vmrun 600 ram.sh "$ED-switched-$1-1" 60 0 > "$D/$ED-switched-$1-1.txt"
  grep -m1 -v RAMJSON "$D/$ED-switched-$1-1.txt"
fi
