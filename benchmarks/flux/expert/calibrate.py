"""Independent axis calibration for Mayen et al. (2024) Fig. 5.

Finds sub-pixel centres of tick marks (outside the frames) and of the major/minor
gridlines (inside each panel) and fits linear pixel->value maps per panel and axis.
"""
import os
import json
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
a = np.array(Image.open(os.path.join(HERE, "..", "context", "mayen-figure5.png")).convert("RGB")).astype(float)
g = a.mean(2)
sat = a.max(2) - a.min(2)
dark = (255 - g) * (sat < 12)  # neutral-gray darkness only (ignores band/lines)


def centroid_1d(profile, lo, hi):
    """Weighted centroid of a darkness profile on [lo, hi] after removing baseline."""
    seg = profile[lo:hi + 1].astype(float)
    seg = seg - seg.min()
    idx = np.arange(lo, hi + 1)
    return float((seg * idx).sum() / seg.sum())


def vline_centre(x_guess, rows, half=4):
    prof = dark[rows[0]:rows[1], :].mean(0)
    return centroid_1d(prof, int(round(x_guess)) - half, int(round(x_guess)) + half)


def hline_centre(y_guess, cols, half=4):
    prof = dark[:, cols[0]:cols[1]].mean(1)
    return centroid_1d(prof, int(round(y_guess)) - half, int(round(y_guess)) + half)


def fit(pix, val):
    pix = np.asarray(pix); val = np.asarray(val)
    A = np.vstack([pix, np.ones_like(pix)]).T
    (m, c), *_ = np.linalg.lstsq(A, val, rcond=None)
    pred = m * pix + c
    res_val = val - pred
    res_px = res_val / m
    return dict(slope_value_per_px=float(m), intercept_value=float(c),
                px_per_unit=float(1 / m),
                residuals_value=[round(float(r), 5) for r in res_val],
                residuals_px=[round(float(r), 3) for r in res_px],
                max_abs_residual_px=round(float(np.abs(res_px).max()), 3),
                rms_residual_px=round(float(np.sqrt((res_px ** 2).mean())), 3))


# --- clean pixel windows per panel (rows free of band/lines for vertical gridlines;
#     columns free of data for horizontal gridlines). Determined by inspection.
panels = {
    "f05": dict(frame_x=(127.5, 1083.5), frame_y=(72, 642.5),
                vrows=(76, 150), hcols=[(130, 165), (1050, 1080)], row="upper", col="left"),
    "f06": dict(frame_x=(1107.5, 2063.5), frame_y=(72, 642.5),
                vrows=(76, 110), hcols=[(1112, 1145), (2025, 2060)], row="upper", col="right"),
    "f07": dict(frame_x=(127.5, 1083.5), frame_y=(737, 1308.5),
                vrows=(739, 756), hcols=[(130, 165), (1050, 1080)], row="lower", col="left"),
    "f08": dict(frame_x=(1107.5, 2063.5), frame_y=(737, 1308.5),
                vrows=(738, 800), hcols=[(1112, 1145), (2025, 2060)], row="lower", col="right"),
}
# second clean row window for vertical gridlines (averaged with the first)
vrows2 = {"f05": (90, 150), "f06": (612, 640), "f07": (1280, 1305), "f08": (1185, 1240)}

# approximate gridline positions (from coarse profiles)
x_major_guess = {"left": [243, 389, 535.5, 681.5, 828, 974],
                 "right": [1223, 1369.5, 1515.5, 1662, 1808, 1954.5]}
x_major_hours = [2, 6, 10, 14, 18, 22]
x_minor_guess = {"left": [170, 316, 462.5, 608.5, 755, 901, 1047],
                 "right": [1150, 1296, 1442, 1588.5, 1735, 1881, 2027]}
x_minor_hours = [0, 4, 8, 12, 16, 20, 24]
y_major_guess = {"upper": [83, 225, 367.5, 510.3], "lower": [748.5, 890.6, 1033, 1175.4]}
y_major_vals = [4, 0, -4, -8]
y_minor_guess = {"upper": [154, 296.6, 438.7, 581], "lower": [819.4, 961.6, 1104.5, 1246.7]}
y_minor_vals = [2, -2, -6, -10]

out = {"image": "benchmarks/flux/context/mayen-figure5.png", "image_size": [2066, 1356],
       "method": ("Sub-pixel centroid of neutral-gray darkness (255-mean RGB, saturation<12) "
                  "over a +/-4 px window, baseline-subtracted. Gridlines measured inside each panel in "
                  "band-free rows/columns; tick marks measured outside the frames (y ticks x=115-125 "
                  "for both rows; x ticks y=1311-1319 under the lower panels). Linear least-squares fit."),
       "panels": {}}

# tick marks
ytick_cols = (115, 126)
xtick_rows = (1311, 1320)
yticks = {
    "upper": [hline_centre(y, ytick_cols) for y in y_major_guess["upper"]],
    "lower": [hline_centre(y, ytick_cols) for y in y_major_guess["lower"]],
}
xticks = {
    "left": [vline_centre(x, xtick_rows) for x in x_major_guess["left"]],
    "right": [vline_centre(x, xtick_rows) for x in x_major_guess["right"]],
}

for pid, p in panels.items():
    side = p["col"]; row = p["row"]
    vmaj = [(vline_centre(x, p["vrows"]) + vline_centre(x, vrows2[pid])) / 2 for x in x_major_guess[side]]
    vmin = [(vline_centre(x, p["vrows"]) + vline_centre(x, vrows2[pid])) / 2 for x in x_minor_guess[side]]
    hmaj = [np.mean([hline_centre(y, c) for c in p["hcols"]]) for y in y_major_guess[row]]
    hmin = [np.mean([hline_centre(y, c) for c in p["hcols"]]) for y in y_minor_guess[row]]

    # X map: major gridlines + minor gridlines (+ ticks for lower panels)
    xpix = vmaj + vmin
    xval = x_major_hours + x_minor_hours
    xsrc = ["major_gridline"] * 6 + ["minor_gridline"] * 7
    if row == "lower":
        xpix = xpix + xticks[side]; xval = xval + x_major_hours; xsrc += ["tick_mark"] * 6
    ypix = hmaj + hmin
    yval = y_major_vals + y_minor_vals
    ysrc = ["major_gridline"] * 4 + ["minor_gridline"] * 4
    if side == "left":
        ypix = ypix + yticks[row]; yval = yval + y_major_vals; ysrc += ["tick_mark"] * 4

    fx = fit(xpix, xval); fy = fit(ypix, yval)
    out["panels"][pid] = {
        "season": {"f05": "winter (a)", "f06": "spring (b)", "f07": "summer (c)", "f08": "fall (d)"}[pid],
        "x_axis": {"unit": "hour of day",
                   "points": [{"pixel_x": round(px, 3), "hour": v, "source": s} for px, v, s in zip(xpix, xval, xsrc)],
                   "map": "hour = slope*pixel_x + intercept", **fx},
        "y_axis": {"unit": "umol CO2 m-2 s-1",
                   "points": [{"pixel_y": round(py, 3), "flux": v, "source": s} for py, v, s in zip(ypix, yval, ysrc)],
                   "map": "flux = slope*pixel_y + intercept", **fy},
    }
    # tick vs gridline consistency
    if row == "lower":
        out["panels"][pid]["x_axis"]["tick_minus_gridline_px"] = [round(t - gl, 3) for t, gl in zip(xticks[side], vmaj)]
    if side == "left":
        out["panels"][pid]["y_axis"]["tick_minus_gridline_px"] = [round(t - gl, 3) for t, gl in zip(yticks[row], hmaj)]

json.dump(out, open(f"{HERE}/calibration.json", "w"), indent=1)
for pid, d in out["panels"].items():
    print(pid, "x: px/h=%.4f max|res|=%.3f px rms=%.3f" % (1 / d["x_axis"]["slope_value_per_px"], d["x_axis"]["max_abs_residual_px"], d["x_axis"]["rms_residual_px"]),
          "| y: px/unit=%.4f max|res|=%.3f px rms=%.3f" % (d["y_axis"]["px_per_unit"], d["y_axis"]["max_abs_residual_px"], d["y_axis"]["rms_residual_px"]))
    print("   x pts", [(q["hour"], q["pixel_x"]) for q in d["x_axis"]["points"]])
    print("   y pts", [(q["flux"], q["pixel_y"]) for q in d["y_axis"]["points"]])
    for k in ("x_axis", "y_axis"):
        if "tick_minus_gridline_px" in d[k]:
            print("   ", k, "tick-gridline", d[k]["tick_minus_gridline_px"])
