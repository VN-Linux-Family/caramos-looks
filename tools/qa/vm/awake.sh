#!/bin/bash
# awake.sh: keep the VM's USB tablet and its controller awake until the next boot. Suspended (USB autosuspend), the
# tablet drops the host's pointer events (QMP input-send-event) without a word: no hover, every patch unmeasured.
set -u
for d in /sys/bus/usb/devices/*; do
  [ -f "$d/product" ] || continue
  case "$(cat "$d/product")" in
    *Tablet*|*xHCI*|*EHCI*|*UHCI*) echo on | sudo -n tee "$d/power/control" >/dev/null 2>&1 || echo "awake: no sudo for $d" ;;
  esac
done
