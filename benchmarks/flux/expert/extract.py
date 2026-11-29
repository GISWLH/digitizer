"""Candidate extraction of the solid blue NEE line (colour analysis only).

Per integer pixel column: find runs of 'blue-line' pixels, choose the run continuous
with the neighbouring columns, compute a coverage-weighted centroid, and flag columns
where an occluder (red/black/green dashed lines, legend) touches or covers the run.
Output: per-column table (columns_<pid>.json) used by sample.py; candidates are then
verified by eye and corrected via overrides in sample.py.
"""
import os
import json
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
a = np.array(Image.open(os.path.join(HERE, "..", "context", "mayen-figure5.png")).convert("RGB")).astype(float)
R, G, B = a[..., 0], a[..., 1], a[..., 2]
cal = json.load(open(f"{HERE}/calibration.json"))

# blue-line score: 1 for pure (0,0,255), 0.2 for band (204,204,255), 0 for white/gray
S = np.where(B > 170, (B - np.maximum(R, G)) / 255.0, 0.0)
W = np.clip((S - 0.2) / 0.8, 0, 1)  # coverage of blue line relative to band background
red = (R > 150) & (G < 140) & (B < 140) & (R - G > 80)
black = (np.maximum(np.maximum(R, G), B) < 110) & ((np.maximum(np.maximum(R, G), B) - np.minimum(np.minimum(R, G), B)) < 50)
green = (G > R + 25) & (G > B + 15) & (R < 150)
occ = red | black | green

FRAME = {"f05": (130, 1081, 74, 640), "f06": (1110, 2061, 74, 640),
         "f07": (130, 1081, 739, 1306), "f08": (1110, 2061, 739, 1306)}
# legend box in panel (a): exclude (found by inspection; legend keys/text at x~810-1045, y~450-630)
LEGEND = {"f05": (805, 1050, 445, 640)}
SEED = {"f05": 300, "f06": 1300, "f07": 280, "f08": 1260}  # clean, flat start columns


def runs_in_column(x, y0, y1, thr=0.40):
    col = S[y0:y1, x]
    on = col >= thr
    runs = []
    i = 0
    n = len(col)
    while i < n:
        if on[i]:
            j = i
            while j + 1 < n and on[j + 1]:
                j += 1
            runs.append((y0 + i, y0 + j))
            i = j + 1
        else:
            i += 1
    # merge runs separated by <=1 px gaps
    merged = []
    for r in runs:
        if merged and r[0] - merged[-1][1] <= 2:
            merged[-1] = (merged[-1][0], r[1])
        else:
            merged.append(r)
    return merged


def measure(x, run):
    ya, yb = run
    lo, hi = ya - 2, yb + 2
    ys = np.arange(lo, hi + 1)
    w = W[lo:hi + 1, x]
    cy = float((w * ys).sum() / w.sum())
    eff = float(w.sum())  # effective vertical thickness (px)
    # occluder adjacency: occluder pixels within 3 px of run ends, or inside run gaps
    above = occ[ya - 3:ya, x].any()
    below = occ[yb + 1:yb + 4, x].any()
    inside = occ[ya:yb + 1, x].any()
    return dict(x=x, y=cy, ya=int(ya), yb=int(yb), eff=eff, occ_above=bool(above),
                occ_below=bool(below), occ_inside=bool(inside))


def track(pid):
    x0, x1, y0, y1 = FRAME[pid]
    leg = LEGEND.get(pid)
    cols = {}
    seed = SEED[pid]

    def candidates(x):
        rs = runs_in_column(x, y0, y1)
        if leg and leg[0] <= x <= leg[1]:
            rs = [r for r in rs if r[1] < leg[2]]
        return rs

    # seed: the single run in the seed column
    rs = candidates(seed)
    assert len(rs) >= 1, (pid, seed, rs)
    best = max(rs, key=lambda r: W[r[0]:r[1] + 1, seed].sum())
    cols[seed] = measure(seed, best)
    for direction in (+1, -1):
        prev = cols[seed]["y"]
        x = seed + direction
        miss = 0
        while x0 <= x <= x1:
            rs = candidates(x)
            if rs:
                # choose the run whose centre is nearest the previous centre
                r = min(rs, key=lambda r: min(abs((r[0] + r[1]) / 2 - prev), abs(r[0] - prev), abs(r[1] - prev)))
                dist = min(abs((r[0] + r[1]) / 2 - prev), abs(r[0] - prev), abs(r[1] - prev))
                if dist < 25 + 10 * miss:
                    m = measure(x, r)
                    m["nruns"] = len(rs)
                    cols[x] = m
                    prev = m["y"]
                    miss = 0
                else:
                    miss += 1
            else:
                miss += 1
            if miss > 40:
                break
            x += direction
    return cols


if __name__ == "__main__":
    for pid in FRAME:
        cols = track(pid)
        xs = sorted(cols)
        print(pid, "tracked columns", len(xs), "x-range", xs[0], xs[-1])
        json.dump({str(k): v for k, v in sorted(cols.items())}, open(f"{HERE}/columns_{pid}.json", "w"))
