"""Liquid Glass shapes for the macOS Tahoe Control Center, as 9-slice SVG border images.

St cannot blur what is behind a widget, so the glass is drawn: a thin tint, a specular rim that is bright along the
top and the bottom and dim on the sides (as in Apple's Control Center shots), a hairline outside it so the edge
holds on pale wallpapers, and a faint inner glow at the bottom. Each SVG is square; St stretches its middle.

usage: python3 -I glass.py <out dir>
"""
import pathlib
import sys

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)

# Per variant: tint top/bottom (rgba), outer hairline, rim alpha top/middle/bottom, bottom glow alpha.
VARIANTS = {
    "light": dict(base="255,255,255", top=0.62, bottom=0.44, line="0,0,0", line_a=0.07,
                  rim=(1.0, 0.35, 0.85), glow=0.18, lens=0.55, shade=0.06),
    "dark": dict(base="255,255,255", top=0.15, bottom=0.07, line="0,0,0", line_a=0.30,
                 rim=(0.75, 0.14, 0.45), glow=0.08, under="18,20,19", under_a=0.34, lens=0.16, shade=0.18),
}
# Shape: (size, corner radius). The slice in the CSS is the radius.
SHAPES = {"capsule": (64, 32), "module": (64, 22), "circle": (64, 32), "pill": (32, 16)}


def svg(v, size, r):
    rt, rm, rb = v["rim"]
    under = ""
    if "under" in v:
        under = (f'<rect x="1" y="1" width="{size - 2}" height="{size - 2}" rx="{r - 1}" '
                 f'fill="rgb({v["under"]})" fill-opacity="{v["under_a"]}"/>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">
  <defs>
    <linearGradient id="tint" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="rgb({v["base"]})" stop-opacity="{v["top"]}"/>
      <stop offset="1" stop-color="rgb({v["base"]})" stop-opacity="{v["bottom"]}"/>
    </linearGradient>
    <linearGradient id="rim" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="{rt}"/>
      <stop offset="0.28" stop-color="#fff" stop-opacity="{rm}"/>
      <stop offset="0.72" stop-color="#fff" stop-opacity="{rm}"/>
      <stop offset="1" stop-color="#fff" stop-opacity="{rb}"/>
    </linearGradient>
    <linearGradient id="lens" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#fff" stop-opacity="{v["lens"]}"/>
      <stop offset="0.35" stop-color="#fff" stop-opacity="0"/>
      <stop offset="0.75" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity="{v["shade"]}"/>
    </linearGradient>
    <linearGradient id="glow" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0.55" stop-color="#fff" stop-opacity="0"/>
      <stop offset="1" stop-color="#fff" stop-opacity="{v["glow"]}"/>
    </linearGradient>
  </defs>
  {under}
  <rect x="1" y="1" width="{size - 2}" height="{size - 2}" rx="{r - 1}" fill="url(#tint)"/>
  <rect x="1" y="1" width="{size - 2}" height="{size - 2}" rx="{r - 1}" fill="url(#glow)"/>
  <rect x="0.5" y="0.5" width="{size - 1}" height="{size - 1}" rx="{r - 0.5}" fill="none"
        stroke="rgb({v["line"]})" stroke-opacity="{v["line_a"]}" stroke-width="1"/>
  <rect x="1.75" y="1.75" width="{size - 3.5}" height="{size - 3.5}" rx="{r - 1.75}" fill="none"
        stroke="url(#rim)" stroke-width="1.5"/>
  <!-- The glass's thickness: a soft second edge inside, light at the top and shaded at the bottom. -->
  <rect x="3.5" y="3.5" width="{size - 7}" height="{size - 7}" rx="{r - 3.5}" fill="none"
        stroke="url(#lens)" stroke-width="2.5"/>
</svg>
'''


for variant, v in VARIANTS.items():
    # Hover: a touch more light in the glass.
    hover = dict(v, top=v["top"] + 0.08, bottom=v["bottom"] + 0.08)
    for shape, (size, r) in SHAPES.items():
        (OUT / f"{shape}-{variant}.svg").write_text(svg(v, size, r), encoding="utf-8")
        (OUT / f"{shape}-{variant}-hover.svg").write_text(svg(hover, size, r), encoding="utf-8")
print("glass", sorted(p.name for p in OUT.glob("*.svg")))
