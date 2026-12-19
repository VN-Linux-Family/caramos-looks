#!/bin/bash
# bars.sh: the screen and the bars along its edges, one line each: "screen W H", then "bar EDGE THICKNESS".
# Xfce: the panels in xfconf (snap position p, size); Cinnamon: panels-enabled and panels-height.
export DISPLAY=:0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$(id -u)/bus
xdpyinfo | awk '/dimensions:/ {split($2, d, "x"); print "screen", d[1], d[2]}'
if pgrep -x xfce4-panel >/dev/null; then
  for p in $(xfconf-query -c xfce4-panel -p /panels | tail -n +3); do
    pos=$(xfconf-query -c xfce4-panel -p /panels/panel-$p/position | sed -n 's/.*p=\([0-9]*\).*/\1/p')
    size=$(xfconf-query -c xfce4-panel -p /panels/panel-$p/size)
    ids=$(xfconf-query -c xfce4-panel -p /panels/panel-$p/plugin-ids 2>/dev/null | tail -n +3 | wc -l)
    [ "$ids" -gt 0 ] || continue
    case $pos in 12|8|10|4) edge=bottom ;; 11|6|9|2) edge=top ;; 5|1|7) edge=left ;; *) edge=other ;; esac
    echo "bar $edge $size"
  done | sort -u -k2,2 -k3,3nr | sort -u -k2,2
else
  heights=$(gsettings get org.cinnamon panels-height)
  for e in $(gsettings get org.cinnamon panels-enabled | tr -d "[]' " | tr ',' ' '); do
    id=${e%%:*}; edge=${e##*:}
    h=$(echo "$heights" | tr -d "[]' " | tr ',' '\n' | awk -F: -v id="$id" '$1 == id {print $2}')
    echo "bar $edge ${h:-40}"
  done
fi
