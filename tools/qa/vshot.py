#!/usr/bin/env python3
"""Point at a pixel of a libvirt VM's screen and take the screenshot, in one go.

    vshot.py URI DOMAIN W H OUT.png [X Y [SECONDS]]
        the VM's virtual tablet pointer to the screen's pixel X,Y (screen W x H), SECONDS later (default 0.3) the
        screen as OUT.png. Without X Y: the screen only.

`virsh screenshot` takes about 0.8 s to connect and copy the screen, so a shot taken right after pointing showed the
screen about a second later: GTK had shown the tooltip by then (500 ms), and on Xfce a tooltip covers the bar.
Here the connection is open before the pointer moves, so the shot shows the screen SECONDS after pointing.
"""
import io
import sys
import time

import libvirt
import libvirt_qemu
from PIL import Image


def main(argv):
    uri, domain, w, h, out = argv[1], argv[2], int(argv[3]), int(argv[4]), argv[5]
    conn = libvirt.open(uri)
    dom = conn.lookupByName(domain)
    if len(argv) > 7:
        x, y = int(argv[6]), int(argv[7])
        move = ('{"execute":"input-send-event","arguments":{"events":['
                f'{{"type":"abs","data":{{"axis":"x","value":{x * 32767 // (w - 1)}}}}},'
                f'{{"type":"abs","data":{{"axis":"y","value":{y * 32767 // (h - 1)}}}}}]}}}}')
        libvirt_qemu.qemuMonitorCommand(dom, move, 0)
        time.sleep(float(argv[8]) if len(argv) > 8 else 0.3)
    stream = conn.newStream(0)
    dom.screenshot(stream, 0, 0)
    data = bytearray()
    while True:
        part = stream.recv(1 << 20)
        if not part:
            break
        data.extend(part)
    stream.finish()
    Image.open(io.BytesIO(bytes(data))).convert("RGB").save(out)
    conn.close()


if __name__ == "__main__":
    main(sys.argv)
