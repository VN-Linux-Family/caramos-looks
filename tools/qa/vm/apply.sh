#!/bin/bash
# apply.sh PRESET: put the Looks build copied to ~/deb-push in place (once, with sudo), then apply PRESET in the
# desktop session (Cinnamon or Xfce), as CaramOS Looks' "Áp dụng" does. Prints "PRESET rc=N".
export DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
pgrep -x xfce4-panel >/dev/null && export XDG_CURRENT_DESKTOP=XFCE
C=/usr/share/caramos-ota/customize
if [ -f ~/deb-push/engine.py ]; then
  sudo -n rsync -a --exclude SOURCE --exclude __pycache__ ~/deb-push/ $C/ && rm -rf ~/deb-push
fi
cd $C && timeout 1200 python3 engine.py preset "$1" > /tmp/qa-apply-$1.log 2>&1
echo "$1 rc=$?"
tail -2 /tmp/qa-apply-$1.log
