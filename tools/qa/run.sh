#!/bin/bash
# tools/qa/run.sh OUT EDITION PRESET...: the bar part of docs/qa.md, on one VM, for each look named.
#
# For each PRESET: apply it in the VM (vm/apply.sh), take the screen at rest, find what is drawn on each bar
# (measure.py items), point at each thing in turn, take the screen again and measure the lit patch (measure.py patch).
# Then press Super, take the Start menu, press Escape. Writes OUT/PRESET/EDITION/: rest.png, h-EDGE-N.png,
# menu.png, bars.txt, m.jsonl (one JSON line per thing pointed at).
#
# The pointer and the keys go through the VM's virtual USB tablet and keyboard (QMP input-send-event, virsh
# send-key), as a person's would: nothing to install in the VM. The VM is reached through two settings:
#   QA_RUN     runs a local script in the VM as the test user, e.g. "vm-dev.sh run" (vm/apply.sh, vm/bars.sh)
#   QA_DOMAIN  the libvirt domain: `virsh screenshot` (what the screen shows, compositor included), the tablet
# Put the build in the VM first (dist/look copied to ~/deb-push: vm/apply.sh moves it in place once).
# QA_NOAPPLY=1 measures the look in use as it is. QA_RESTART=1 (Xfce): xfce4-panel started again once, after the
# first look is applied, as a login would: it reads ~/.config/gtk-3.0/gtk.css only when it starts (a new build's
# rules there reach the panel then); the looks after it are applied as a person switches, the panel running on.
set -u
OUT=$1 ED=$2; shift 2
: "${QA_RUN:?QA_RUN: the command that runs a script in the VM}" "${QA_DOMAIN:?QA_DOMAIN: the libvirt domain}"
HERE=$(cd "$(dirname "$0")" && pwd)
VIRSH_URI=${VIRSH_URI:-qemu:///system}

vmrun() { timeout 1300 $QA_RUN "$HERE/vm/$1" "${@:2}" 2>/dev/null | grep -v '^\[' ; }
point() {  # point X Y [SECONDS]: the tablet's pointer to the screen's pixel X,Y (screen W x H), then wait
  virsh -c "$VIRSH_URI" qemu-monitor-command "$QA_DOMAIN" "{\"execute\":\"input-send-event\",\"arguments\":{\"events\":[{\"type\":\"abs\",\"data\":{\"axis\":\"x\",\"value\":$(($1 * 32767 / (W - 1)))}},{\"type\":\"abs\",\"data\":{\"axis\":\"y\",\"value\":$(($2 * 32767 / (H - 1)))}}]}}" >/dev/null
  sleep "${3:-0.9}"
}
key() {  # key NAME [SECONDS]: one key of the virtual keyboard (KEY_LEFTMETA, KEY_ESC), then wait
  virsh -c "$VIRSH_URI" send-key "$QA_DOMAIN" "$1" >/dev/null
  sleep "${2:-1.5}"
}
shot() {  # shot FILE.png: the VM's screen (virsh gives PPM)
  virsh -c "$VIRSH_URI" screenshot "$QA_DOMAIN" "${1%.png}.ppm" >/dev/null 2>&1 &&
    python3 -c "import sys; from PIL import Image; Image.open(sys.argv[1]).save(sys.argv[2])" "${1%.png}.ppm" "$1" &&
    rm -f "${1%.png}.ppm"
}

vmrun awake.sh  # a suspended USB tablet drops the pointer events: nothing would light

for preset in "$@"; do
  D="$OUT/$preset/$ED"
  mkdir -p "$D"
  : > "$D/m.jsonl"
  if [ -z "${QA_NOAPPLY:-}" ]; then  # QA_NOAPPLY=1: measure the look in use again, without applying it
    vmrun apply.sh "$preset" | tail -2 > "$D/apply.txt"
    if [ -n "${QA_RESTART:-}" ]; then
      vmrun panel.sh >> "$D/apply.txt"
      QA_RESTART=
    fi
    sleep 6  # the bars are built again after an apply; Cinnamon fades them in
  else
    echo "$preset not applied (QA_NOAPPLY)" > "$D/apply.txt"
  fi
  vmrun bars.sh > "$D/bars.txt"
  read -r _ W H < <(grep '^screen' "$D/bars.txt")
  # Twice, a few pixels apart: a motion event the new bars see, and time for a tooltip of the last item to fade.
  point $((W / 2)) $((H / 3)) 0.3
  point $((W / 2 + 7)) $((H / 3 + 5)) 1.5
  shot "$D/rest.png"
  while read -r _ edge thick; do
    case $edge in
      bottom) band="$((H - thick)) $H" ;;
      top) band="0 $thick" ;;
      left) band="0 $thick" ;;
      *) continue ;;
    esac
    axis=$([ "$edge" = left ] && echo v || echo h)
    n=0
    for mid in $(python3 "$HERE/measure.py" items "$D/rest.png" $band $axis | awk '{print $3}'); do
      n=$((n + 1))
      read -r b0 b1 <<< "$band"
      across=$(( (b0 + b1) / 2 ))
      if [ "$axis" = v ]; then x=$across y=$mid; else x=$mid y=$across; fi
      # Off the bar first, 1 s: GTK shows the next tooltip at once while one was shown in the last 500 ms. Then the shot
      # 0.3 s after pointing, before the tooltip shows (GTK waits 500 ms): on Xfce it covers the bar.
      point $((W / 2)) $((H / 3)) 1.0
      python3 "$HERE/vshot.py" "$VIRSH_URI" "$QA_DOMAIN" $W $H "$D/h-$edge-$n.png" $x $y 0.3 "$D/rest.png" $band $axis
      m=$(python3 "$HERE/measure.py" patch "$D/rest.png" "$D/h-$edge-$n.png" $x $y $band $axis)
      echo "{\"edge\": \"$edge\", \"n\": $n, \"x\": $x, \"y\": $y, \"band\": [${band// /, }], \"m\": ${m:-null}}" >> "$D/m.jsonl"
    done
  done < <(grep '^bar' "$D/bars.txt")
  point $((W / 2)) $((H / 3)) 0.3
  key KEY_LEFTMETA 2
  shot "$D/menu.png"
  key KEY_ESC 1
  echo "$preset $ED: $(wc -l < "$D/m.jsonl") things pointed at, $(cat "$D/apply.txt" | head -1)"
done
