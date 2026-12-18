"""The "Sóng xanh" wallpapers of the macOS looks: layered see-through waves, drawn from code (no picture of anyone's),
so CaramOS may ship them. Needs numpy and Pillow: python3 tools/wave.py light|dark OUT [W H] (2560x1440)."""
import sys
import numpy as np
from PIL import Image, ImageFilter

mode, out = sys.argv[1], sys.argv[2]
W, H = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (2560, 1440)
x = np.linspace(0, 1, W)[None, :]
y = np.linspace(0, 1, H)[:, None]


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float) / 255


LIGHT = dict(sky=("#dcebff", "#f7fbff", "#bcd8ff"), alpha=0.82, gloss=0.38, layers=[
    # base at x=0, tilt (rise to the right), amplitude, frequency, phase, colour at the crest, colour deep down
    (0.62, -0.26, 0.09, 0.55, 0.4, "#a9d3ff", "#4f97ff"),
    (0.74, -0.30, 0.08, 0.70, 2.2, "#6cb3ff", "#1f6ff0"),
    (0.86, -0.28, 0.07, 0.62, 4.1, "#4aa0ff", "#0f4fd6"),
    (0.98, -0.24, 0.06, 0.80, 1.3, "#2f86f5", "#0a3aa8"),
])
DARK = dict(sky=("#04081a", "#0b1640", "#13245e"), alpha=0.80, gloss=0.30, layers=[
    (0.62, -0.26, 0.09, 0.55, 0.4, "#3d63d8", "#101c5c"),
    (0.74, -0.30, 0.08, 0.70, 2.2, "#3a52c9", "#0c1450"),
    (0.86, -0.28, 0.07, 0.62, 4.1, "#2f74e0", "#0a2266"),
    (0.98, -0.24, 0.06, 0.80, 1.3, "#5a48d6", "#160f58"),
])
p = LIGHT if mode == "light" else DARK

top, bottom, glow_c = (hexc(c) for c in p["sky"])
img = top * (1 - y[..., None]) + bottom * y[..., None]
img = np.broadcast_to(img, (H, W, 3)).copy()
glow = np.exp(-(((x - 0.78) / 0.40) ** 2 + ((y - 0.30) / 0.40) ** 2))[..., None]
img = img * (1 - 0.5 * glow) + glow_c * 0.5 * glow

for base, tilt, amp, freq, phase, crest_c, deep_c in p["layers"]:
    edge = base + tilt * x + amp * np.sin(2 * np.pi * freq * x + phase) \
        + amp * 0.25 * np.sin(2 * np.pi * freq * 2.1 * x + phase * 1.9)
    d = y - edge
    inside = 1 / (1 + np.exp(np.clip(-d * H / 1.6, -60, 60)))
    t = np.clip(d / 0.45, 0, 1) ** 0.8
    col = hexc(crest_c) * (1 - t[..., None]) + hexc(deep_c) * t[..., None]
    sheen = np.exp(-((d - 0.006) / 0.010) ** 2) * (0.55 + 0.45 * np.sin(2 * np.pi * x * 0.6 + phase))
    col = col + p["gloss"] * sheen[..., None]
    a = (p["alpha"] * inside)[..., None]
    img = img * (1 - a) + col * a

img = np.clip(img, 0, 1)
pic = Image.fromarray((img * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(W / 2560 * 1.5))
arr = np.asarray(pic).astype(float) + np.random.default_rng(7).normal(0, 1.0, (H, W, 3))
Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(out, quality=90)
