"""Print per-column pixel-class strings around the blue line for given hours.
Usage: prof.py pid h1 [h2 ...]   classes: B blue core, b blue AA edge, m blue/red mix,
r red, R red core, K black, G green, . band, ' ' white/gray, ? other"""
import os
import json
import sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
a = np.array(Image.open(os.path.join(HERE, "..", "context", "mayen-figure5.png")).convert("RGB")).astype(int)
cal = json.load(open(f"{HERE}/calibration.json"))


def cls(p):
    r, g, b = p
    if b > 170 and r < 60 and g < 60:
        return "B"
    if b > 170 and (b - max(r, g)) > 90 and abs(r - g) < 25:
        return "b"
    if r > 200 and g < 60 and b < 60:
        return "R"
    if max(r, g, b) < 90 and max(r, g, b) - min(r, g, b) < 50:
        return "K"
    if g > r + 25 and g > b + 15:
        return "G"
    if r > 80 and b > 80 and g < 0.6 * min(r, b):
        return "m"
    if r > 150 and r - g > 60 and r - b > 40:
        return "r"
    if b > 240 and 190 <= r <= 215 and abs(r - g) < 6:
        return "."
    if abs(r - g) < 8 and abs(g - b) < 8 and r > 150:
        return " "
    if b > 200 and r > 215 and g > 215:
        return ","  # band edge / light
    return "?"


pid = sys.argv[1]
p = cal["panels"][pid]
mx, cx = p["x_axis"]["slope_value_per_px"], p["x_axis"]["intercept_value"]
cols = {int(k): v for k, v in json.load(open(f"{HERE}/columns_{pid}.json")).items()}
for hs in sys.argv[2:]:
    h = float(hs)
    xf = (h - cx) / mx
    x0 = int(np.floor(xf))
    ref = None
    for xx in (x0, x0 + 1):
        if xx in cols:
            ref = cols[xx]["y"]
    if ref is None:
        # nearest tracked col
        near = min(cols, key=lambda k: abs(k - xf))
        ref = cols[near]["y"]
    y0 = int(ref) - 14
    print(f"h={h} xf={xf:.2f} rows {y0}..{y0 + 28}")
    for xx in range(x0 - 3, x0 + 5):
        s = "".join(cls(a[y, xx]) for y in range(y0, y0 + 29))
        c = cols.get(xx)
        info = f"y={c['y']:.2f} eff={c['eff']:.1f} run={c['ya']}-{c['yb']}" if c else "-"
        mark = "*" if xx in (x0, x0 + 1) else " "
        print(f" {mark}x={xx} |{s}| {info}")
