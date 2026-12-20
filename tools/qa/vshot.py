#!/usr/bin/env python3
"""Point at a pixel of a libvirt VM's screen and take the screenshot, in one go.

    vshot.py URI DOMAIN W H OUT.png [X Y [SECONDS [REST.png B0 B1 AXIS]]]
        the VM's virtual tablet pointer to the screen's pixel X,Y (screen W x H), SECONDS later (default 0.3) the
        screen as OUT.png. Without X Y: the screen only. With REST.png and the bar's band (B0 B1, across the bar; AXIS
        h for a bar along the top or the bottom, v for one down the side): a shot with a tooltip is taken again.

`virsh screenshot` takes about 0.8 s to connect and copy the screen, so a shot taken right after pointing showed the
screen about a second later: GTK had shown the tooltip by then (500 ms), and on Xfce a tooltip covers the bar.
Here the connection is open before the pointer moves, so the shot shows the screen SECONDS after pointing.

A busy host (QA 20/12: an antivirus scan at 100 % of a core) still delayed some shots past 500 ms, and an Xfce
tooltip covers the bar. A shot with one over the bar (edge_changed) is taken again (up to TRIES times), after the
pointer is off the bar for 1 s (GTK shows the next tooltip at once while one was shown in the last 500 ms), the wait
shorter each time; the cleanest shot is kept.
"""
import io
import sys
import time

import libvirt
import libvirt_qemu
from PIL import Image, ImageChops


TRIES = 4
OFF_BAR = 1.0  # s off the bar before pointing again
NEAR = 220  # px along the bar either side of the pointer where a tooltip shows
CHANGED = 60  # pixels changed in the band's edge there: a tooltip over the bar


def edge_changed(rest, shot, x, y, band, axis):
    """Pixels near the pointer that differ between the two screens in the band's last rows (columns) towards the
    screen's middle. A tooltip over the bar crosses them (Xfce puts one over the panel's top, QA 20/12); no lit patch
    reaches them (on a bottom bar the patches stand 4 px or more inside the band, on a top bar 2, on a bar down the
    side 5). A tooltip that stays off the bar (Cinnamon's) leaves them, and the measure."""
    w, h = rest.size
    b0, b1 = band
    if axis == "v":
        box = (b1 - 2, max(0, y - NEAR), b1, min(h, y + NEAR))
    elif b0 == 0:
        box = (max(0, x - NEAR), b1 - 2, min(w, x + NEAR), b1)
    else:
        box = (max(0, x - NEAR), b0, min(w, x + NEAR), b0 + 3)
    diff = ImageChops.difference(rest.crop(box), shot.crop(box)).convert("L")
    return diff.point(lambda v: 255 if v > 13 else 0).histogram()[255]  # about 40 in the three channels' sum


def point(dom, w, h, x, y):
    move = ('{"execute":"input-send-event","arguments":{"events":['
            f'{{"type":"abs","data":{{"axis":"x","value":{x * 32767 // (w - 1)}}}}},'
            f'{{"type":"abs","data":{{"axis":"y","value":{y * 32767 // (h - 1)}}}}}]}}}}')
    libvirt_qemu.qemuMonitorCommand(dom, move, 0)


def screen(conn, dom):
    stream = conn.newStream(0)
    dom.screenshot(stream, 0, 0)
    data = bytearray()
    while True:
        part = stream.recv(1 << 20)
        if not part:
            break
        data.extend(part)
    stream.finish()
    return Image.open(io.BytesIO(bytes(data))).convert("RGB")


def main(argv):
    uri, domain, w, h, out = argv[1], argv[2], int(argv[3]), int(argv[4]), argv[5]
    conn = libvirt.open(uri)
    dom = conn.lookupByName(domain)
    if len(argv) <= 7:
        screen(conn, dom).save(out)
        conn.close()
        return
    x, y = int(argv[6]), int(argv[7])
    wait = float(argv[8]) if len(argv) > 8 else 0.3
    rest = Image.open(argv[9]).convert("RGB") if len(argv) > 12 else None
    band, axis = ((int(argv[10]), int(argv[11])), argv[12]) if rest else (None, None)
    best = None
    for n in range(TRIES if rest else 1):
        if n:
            point(dom, w, h, w // 2, h // 3)
            time.sleep(OFF_BAR)
        point(dom, w, h, x, y)
        time.sleep(max(0.12, wait - 0.06 * n))
        shot = screen(conn, dom)
        if rest is None:
            best = shot
            break
        changed = edge_changed(rest, shot, x, y, band, axis)
        if best is None or changed < best[0]:
            best = (changed, shot)
        if changed <= CHANGED:
            break
    else:
        print(f"vshot: a tooltip over the bar in every shot of {out} ({best[0]} pixels)", file=sys.stderr)
    (best if rest is None else best[1]).save(out)
    conn.close()


if __name__ == "__main__":
    main(sys.argv)
