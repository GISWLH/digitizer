"""Sample the tracked blue line at h = 0.25..23.75, apply expert overrides,
write reference CSVs and zoomed crosshair verification images."""
import os
import csv
import json
import math
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from extract import S, W, occ, red, black, green  # noqa: E402
from overrides import OVERRIDES, LINE_RANGE  # noqa: E402

img = Image.open(os.path.join(HERE, "..", "context", "mayen-figure5.png")).convert("RGB")
cal = json.load(open(f"{HERE}/calibration.json"))
HOURS = [0.25 * k for k in range(1, 96)]
LINE_HALF = 2.4  # half of measured flat-line thickness (eff ~4.8 px)


def maps(pid):
    p = cal["panels"][pid]
    mx, cx = p["x_axis"]["slope_value_per_px"], p["x_axis"]["intercept_value"]
    my, cy = p["y_axis"]["slope_value_per_px"], p["y_axis"]["intercept_value"]
    return (lambda h: (h - cx) / mx), (lambda py: my * py + cy), my


def load_cols(pid):
    c = json.load(open(f"{HERE}/columns_{pid}.json"))
    return {int(k): v for k, v in c.items()}


PERP_T = 4.7  # measured perpendicular thickness of the clean blue line (px)
A = np.array(img).astype(int)


def edge_clean(x, y):
    """True if pixel (x,y) is band, white/gray, or blue anti-alias (no occluder colour)."""
    r, g, b = A[y, x]
    if abs(r - g) <= 15 and b >= 200:  # band / blue AA / gridline-under-band
        return True
    if max(r, g, b) - min(r, g, b) <= 15 and r >= 150:  # white / gray gridline
        return True
    return False


def local_slope(cols, x):
    clean = [(xx, cols[xx]["y"]) for xx in range(x - 4, x + 5) if xx in cols and xx != x
             and not (cols[xx]["occ_above"] or cols[xx]["occ_below"] or cols[xx]["occ_inside"])]
    pts = clean if len(clean) >= 3 else [(xx, cols[xx]["y"]) for xx in range(x - 3, x + 4) if xx in cols]
    if len(pts) < 2:
        return 0.0
    xx, yy = np.array(pts).T
    return float(np.polyfit(xx, yy, 1)[0])


def occluder_name(x0, x1, yc):
    """Name the dashed line(s) overlapping the blue line near (x, yc)."""
    names = []
    lo, hi = int(yc) - 7, int(yc) + 8
    for arr, nm in ((red, "red NEE_marsh dash"), (black, "black Reco dash"), (green, "green GPP dash")):
        if arr[lo:hi, x0:x1 + 1].sum() >= 3:
            names.append(nm)
    return " and ".join(names) if names else "dashed line"


def col_state(cols, x):
    """Returns (state, unc_px, reason). state in clean/touch/covered/none/thin."""
    if x not in cols:
        return "none", None, "no blue pixels in column"
    c = cols[x]
    k = local_slope(cols, x)
    E = PERP_T * math.sqrt(1 + k * k)
    ratio = c["eff"] / E
    half = E / 2
    top_ok = edge_clean(x, c["ya"] - 1) and edge_clean(x, c["ya"] - 2)
    bot_ok = edge_clean(x, c["yb"] + 1) and edge_clean(x, c["yb"] + 2)
    if c["occ_inside"]:
        return "covered", None, "occluder inside blue run"
    if top_ok and bot_ok:
        if ratio >= 0.75:
            return "clean", half, ""
        return "thin", half, f"thin without occluder (eff {c['eff']:.1f}/{E:.1f})"
    side = "top" if not top_ok else "bottom"
    if not top_ok and not bot_ok:
        side = "both"
    if (E - c["eff"]) <= max(1.0, 0.12 * E) and side != "both":
        yy = c["ya"] - 3 if side == "top" else c["yb"] + 3
        return "touch", half + max(0.0, E - c["eff"]) / 2 + 0.3, (
            f"visible; {side} edge touches {occluder_name(x, x, yy)}, edge AA partly lost "
            f"(eff {c['eff']:.1f}/{E:.1f} px), uncertainty widened")
    return "covered", None, f"{side} partly covered (eff {c['eff']:.1f}/{E:.1f})"


def merge_notes(r0, r1, x0, x1):
    """Merge per-column touch notes into one readable note."""
    import re
    parts = [(x, r) for x, r in ((x0, r0), (x1, r1)) if r]
    if not parts:
        return ""
    heads = {re.sub(r" \(eff.*?\)", "", r).replace(", uncertainty widened", "") for _, r in parts}
    effs = ", ".join(f"col {x}: " + re.search(r"eff ([0-9.]+/[0-9.]+) px", r).group(1) for x, r in parts)
    return f"{' / '.join(sorted(heads))} (visible/expected thickness {effs} px); uncertainty widened"


def build(pid):
    x_of_h, flux_of_y, my = maps(pid)
    cols = load_cols(pid)
    rows = []
    h_start, h_end = LINE_RANGE[pid]
    for h in HOURS:
        xf = x_of_h(h)
        x0 = int(math.floor(xf)); f = xf - x0; x1 = x0 + 1
        ov = OVERRIDES.get(pid, {}).get(h)
        row = dict(hour=h, pixel_x=round(xf, 2))
        if h < h_start or h > h_end:
            row.update(visible="outside", note="beyond line end")
            rows.append(row); continue
        st0, u0, r0 = col_state(cols, x0)
        st1, u1, r1 = col_state(cols, x1)
        good = ("clean", "touch")
        auto_note = ""
        unc_px = None
        if st0 in good and st1 in good:
            py = cols[x0]["y"] * (1 - f) + cols[x1]["y"] * f
            unc_px = u0 * (1 - f) + u1 * f
            auto = "visible"
            if "touch" in (st0, st1):
                auto_note = merge_notes(r0, r1, x0, x1)
                auto = "touch"
        elif (st0 in good and f <= 0.5) or (st1 in good and f > 0.5):
            xn, un, rn = (x0, u0, r0) if f <= 0.5 else (x1, u1, r1)
            py = cols[xn]["y"]; unc_px = un + 0.2
            auto = "visible" if (st0 == "clean" if f <= 0.5 else st1 == "clean") else "touch"
            auto_note = f"nearest column only (other: {r1 if xn == x0 else r0})" + (f"; {rn}" if rn else "")
        else:
            py = None
            auto = "covered" if ("covered" in (st0, st1) or "none" in (st0, st1)) else "suspect"
            auto_note = f"auto: {r0} | {r1}"
            yc_guess = None
            for xx in (x0, x1):
                if xx in cols:
                    yc_guess = cols[xx]["y"]
            if yc_guess is None:
                near = min(cols, key=lambda k: abs(k - xf))
                yc_guess = cols[near]["y"]
            occn = occluder_name(x0, x1, yc_guess)
            if "none" in (st0, st1) and st0 == st1:
                auto_note = f"hidden: blue line fully under {occn}"
            else:
                auto_note = f"hidden: blue line partly under {occn}, centre not determinable ({r0 or 'ok'} | {r1 or 'ok'})"
            cand = [xx for xx in (x0, x1) if xx in cols]
            if cand:
                if len(cand) == 2:
                    row["cand_y"] = round(cols[x0]["y"] * (1 - f) + cols[x1]["y"] * f, 2)
                else:
                    row["cand_y"] = round(cols[cand[0]]["y"], 2)
        note = auto_note
        if ov is not None:
            kind = ov[0]
            if kind == "hidden":
                auto, py, note = "hidden", None, ov[1]
            elif kind == "outside":
                auto, py, note = "outside", None, ov[1]
            elif kind == "y":
                auto, py, note = "visible", ov[1], ov[2]
                if len(ov) > 3:
                    unc_px = ov[3]
            elif kind == "ok":  # confirm a suspect/auto pick after visual check
                if py is None:  # use the two-column interpolation of the measured centroids
                    py = row["cand_y"]
                auto, note = "visible", ov[1]
                if len(ov) > 2:
                    unc_px = ov[2]
            elif kind == "unc":
                unc_px = ov[1]; note = ov[2]
        row["state"] = auto  # review state: visible/touch/covered/suspect/hidden/outside
        row["visible"] = {"touch": "visible", "covered": "hidden"}.get(auto, auto)
        if auto in ("visible", "touch"):
            row["pixel_y"] = round(py, 2)
            row["flux_umol_m2_s"] = round(flux_of_y(py), 4)
            row["uncertainty_umol"] = round(abs(my) * unc_px, 4)
            row["unc_px"] = round(unc_px, 2)
        row["note"] = note
        rows.append(row)
    return rows


def write_csv(pid, rows):
    with open(f"{HERE}/{pid}_expert_reference.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["hour", "flux_umol_m2_s", "visible", "pixel_x", "pixel_y", "uncertainty_umol", "note"])
        for r in rows:
            vis = r["visible"]
            if vis == "suspect":
                raise SystemExit(f"{pid} h={r['hour']} still 'suspect' - needs expert decision")
            w.writerow([f"{r['hour']:.2f}",
                        f"{r['flux_umol_m2_s']:.4f}" if vis == "visible" else "",
                        vis, f"{r['pixel_x']:.2f}",
                        f"{r['pixel_y']:.2f}" if vis == "visible" else "",
                        f"{r['uncertainty_umol']:.4f}" if vis == "visible" else "",
                        r["note"]])


def render(pid, rows, tag, zoom=8, span_h=2.0):
    """Zoomed strips with crosshairs. Magenta = visible pick, orange = suspect, cyan ticks = hidden/outside."""
    x_of_h, _, _ = maps(pid)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 18)
    except Exception:
        font = ImageFont.load_default()
    paths = []
    for s in np.arange(0, 24, span_h):
        sel = [r for r in rows if s < r["hour"] <= s + span_h + 1e-9]
        if not sel:
            continue
        xl = int(x_of_h(s)) - 6
        xr = int(x_of_h(s + span_h)) + 8
        ys = [r.get("pixel_y", r.get("cand_y")) for r in sel if "pixel_y" in r or "cand_y" in r]
        cols = load_cols(pid)
        ys += [cols[x]["y"] for x in range(xl, xr) if x in cols]
        if not ys:
            continue
        yt = int(min(ys)) - 22
        yb = int(max(ys)) + 22
        crop = img.crop((xl, yt, xr, yb))
        big = crop.resize(((xr - xl) * zoom, (yb - yt) * zoom), Image.NEAREST)
        # add header band for labels
        canvas = Image.new("RGB", (big.width, big.height + 40), (255, 255, 255))
        canvas.paste(big, (0, 40))
        d = ImageDraw.Draw(canvas)
        for r in sel:
            X = (r["pixel_x"] - xl + 0.5) * zoom
            d.line([(X, 26), (X, 40)], fill=(0, 160, 160), width=1)
            d.text((X - 14, 2), f"{r['hour']:.2f}".rstrip("0").rstrip("."), fill=(0, 0, 0), font=font)
            if "pixel_y" in r or "cand_y" in r:
                Y = (r.get("pixel_y", r.get("cand_y")) - yt + 0.5) * zoom + 40
                if "pixel_y" not in r:  # hidden/covered: draw a vertical marker too
                    d.line([(X, 40), (X, canvas.height)], fill=(0, 200, 255), width=1)
                    d.text((X + 3, 42), r["state"][:3], fill=(0, 140, 200), font=font)
                col = {"visible": (255, 255, 0), "touch": (0, 255, 120)}.get(r["state"], (255, 120, 0))
                # crosshair with small gap at the centre
                d.line([(X - 22, Y), (X - 4, Y)], fill=col, width=2)
                d.line([(X + 4, Y), (X + 22, Y)], fill=col, width=2)
                d.line([(X, Y - 22), (X, Y - 4)], fill=col, width=2)
                d.line([(X, Y + 4), (X, Y + 22)], fill=col, width=2)
                d.point([(X, Y)], fill=col)
                # uncertainty bar to the right
                if "unc_px" in r:
                    U = r["unc_px"] * zoom
                    d.line([(X + 26, Y - U), (X + 26, Y + U)], fill=(255, 255, 255), width=2)
                    d.line([(X + 23, Y - U), (X + 29, Y - U)], fill=(255, 255, 255), width=2)
                    d.line([(X + 23, Y + U), (X + 29, Y + U)], fill=(255, 255, 255), width=2)
            else:
                mark = (0, 200, 255) if r["visible"] in ("hidden", "suspect") else (150, 150, 150)
                d.line([(X, 40), (X, canvas.height)], fill=mark, width=1)
                d.text((X + 3, 42), r["state"][:3], fill=mark, font=font)
            if "cand_y" in r and "pixel_y" not in r:
                pass
        path = f"{HERE}/verification/{pid}_{tag}_h{s:04.1f}-{s + span_h:04.1f}.png"
        canvas.save(path)
        paths.append(path)
    return paths


if __name__ == "__main__":
    tag = sys.argv[1] if len(sys.argv) > 1 else "review"
    pids = sys.argv[2:] or ["f05", "f06", "f07", "f08"]
    for pid in pids:
        rows = build(pid)
        json.dump(rows, open(f"{HERE}/rows_{pid}.json", "w"), indent=0)
        n = {k: sum(1 for r in rows if r["state"] == k) for k in ("visible", "touch", "covered", "suspect", "hidden", "outside")}
        print(pid, n)
        for r in rows:
            if r["state"] != "visible" or r["note"]:
                print("   ", r["hour"], r["state"], r.get("pixel_y", r.get("cand_y")), r.get("unc_px"), r["note"])
        if tag != "none":
            render(pid, rows, tag)
        if tag == "final":
            write_csv(pid, rows)
