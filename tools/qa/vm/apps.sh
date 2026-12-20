#!/bin/bash
# apps.sh open|close: two apps running, for the marks under running apps (acceptance B26): the text editor, then the
# calculator in front of it (the app in use). Where xdotool is (Xfce), the editor is minimised and the pointer goes
# to the middle of the screen; Cinnamon has no xdotool: the editor stays behind the calculator, the pointer where it
# was (move it from the host, docs/qa.md).
set -u
export DISPLAY=${DISPLAY:-:0} DBUS_SESSION_BUS_ADDRESS=${DBUS_SESSION_BUS_ADDRESS:-unix:path=/run/user/$(id -u)/bus}
has() { command -v "$1" >/dev/null 2>&1; }
if [ "${1:-}" = open ]; then
  setsid xed >/dev/null 2>&1 < /dev/null &
  sleep 3
  if has xdotool; then
    w=$(xdotool search --onlyvisible --class xed 2>/dev/null | head -n 1)
    [ -n "$w" ] && xdotool windowminimize "$w"
  fi
  setsid gnome-calculator >/dev/null 2>&1 < /dev/null &
  sleep 3
  if has xdotool; then
    c=$(xdotool search --onlyvisible --class gnome-calculator 2>/dev/null | head -n 1)
    [ -n "$c" ] && xdotool windowactivate "$c" 2>/dev/null
    xdotool mousemove 640 300
  fi
  sleep 1
  echo "open: $(pgrep -c -x xed) editor, $(pgrep -c -f gnome-calculator) calculator"
elif [ "${1:-}" = close ]; then
  pkill -x xed; pkill -f gnome-calculator; echo closed
else
  echo "usage: apps.sh open|close" >&2; exit 2
fi
