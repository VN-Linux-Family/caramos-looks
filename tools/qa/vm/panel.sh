#!/bin/bash
# panel.sh: xfce4-panel started again, as at a login: it reads ~/.config/gtk-3.0/gtk.css only when it starts.
# Nothing on Cinnamon.
export DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus XDG_CURRENT_DESKTOP=XFCE
pgrep -x xfce4-panel >/dev/null || exit 0
(setsid xfce4-panel -r >/dev/null 2>&1 &)
sleep 6
echo "xfce4-panel started again"
