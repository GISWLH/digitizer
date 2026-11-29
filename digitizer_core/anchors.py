"""Axis-anchor suggestions from OCR tick labels and visible tick marks.

Proposals for a reviewer, never accepted calibration. Each label around the
plot box gives a value and a position: the vertical centre of a y label, the
centre of an upright x label, or for a slanted x label the end nearest the axis
(the text ends at its tick). OCR often returns a row of labels as one item;
it is split with positions spread over the box. A position snaps to a nearby
tick mark or gridline when one is visible, which removes the label-to-tick
offset. A consensus line fit in pixels flags misread labels as outliers.

Slanted labels without tick marks are the weak case: OCR box padding and the
plotting program's alignment move the tick by up to about one character height
(measured: ~20 px, 1.5 days, on an Excel daily axis). For a daily series whose
first and last dates are known, calibrating x from the curve's own end
vertices is more accurate.
"""
import math
import re
import numpy as np
from PIL import Image
from .ocr import normalise
from .timeaxis import day_number, iso_day

_NUM = re.compile(r"^[−–\-+]?(\d{1,3}(,\d{3})+|\d+)([.,]\d+)?%?$")


def label_value(text, kind="numeric", year=None):
    """Numeric value of a tick label, a day number for date axes, else None."""
    t = text.strip().replace("−", "-").replace("–", "-").replace(" ", "").rstrip("%")
    if kind == "date_day":
        try:
            return day_number(t, year)
        except ValueError:
            return None
    if not _NUM.match(t):
        return None
    if re.match(r"^-?\d{1,3}(,\d{3})+", t):
        t = t.replace(",", "")
    return float(t.replace(",", "."))


def _axis_line(ink, lo, hi, span, horizontal):
    """(first, last) index of the densest line near a bound, or None."""
    lo, hi = max(0, lo), min(ink.shape[0 if horizontal else 1] - 1, hi)
    cover = [(ink[i, span[0]:span[1]] if horizontal else ink[span[0]:span[1], i]).mean() for i in range(lo, hi + 1)]
    if not cover or max(cover) < .6:
        return None
    hit = [lo + k for k, c in enumerate(cover) if c >= .6]
    return hit[0], hit[-1]


def _marks(strip, along, min_run, max_width):
    """Positions along a strip edge of short marks perpendicular to it (ticks)."""
    if strip.size == 0:
        return []
    strip = strip if along == 1 else strip.T          # rows run across the mark
    run = np.zeros(strip.shape[1], int); best = np.zeros(strip.shape[1], int)
    for row in strip:
        run = np.where(row, run + 1, 0); best = np.maximum(best, run)
    peaks = np.flatnonzero(best >= min_run)
    groups = np.split(peaks, np.flatnonzero(np.diff(peaks) > 1) + 1) if len(peaks) else []
    return [float(g.mean()) for g in groups if 0 < len(g) <= max_width]


def _split(item):
    """A row of labels returned as one OCR item, spread over its box by character offset."""
    tokens = item["text"].split()
    if len(tokens) < 2:
        return [item]
    width, n, out, at = item["x1"] - item["x0"], len(item["text"]), [], 0
    for tok in tokens:
        start = item["text"].index(tok, at); at = start + len(tok)
        out.append(dict(item, text=tok, x0=item["x0"] + width * start / n, x1=item["x0"] + width * at / n, split=True))
    return out


def _fit(points):
    """Consensus line in pixels; returns (residuals, R² of inliers, outlier indices) or None.

    Each point carries its own tolerance: tight for ticks and upright labels,
    wider for slanted labels that kept their label position.
    """
    if len(points) < 2:
        return None
    px = np.array([p["pixel"] for p in points], float); val = np.array([p["value"] for p in points], float)
    tolerance = np.array([p["tolerance_px"] for p in points], float)
    best = None
    for i in range(len(px)):
        for j in range(i + 1, len(px)):
            if val[i] == val[j]:
                continue
            slope = (px[j] - px[i]) / (val[j] - val[i])
            res = px - (px[i] + slope * (val - val[i]))
            score = (np.sum(np.abs(res) <= tolerance), -np.median(np.abs(res)))
            if best is None or score > best[0]:
                best = (score, np.abs(res) <= tolerance)
    if best is None:
        return None
    keep = best[1] if best[0][0] >= 2 else np.ones(len(px), bool)
    coef = np.polyfit(val[keep], px[keep], 1)
    res = px - np.polyval(coef, val)
    out = [k for k in range(len(px)) if not keep[k]]
    r2 = float(np.corrcoef(px[keep], val[keep])[0, 1] ** 2) if keep.sum() >= 2 and np.std(px[keep]) > 0 else None
    return res, r2, out


def suggest_anchors(image, plot_bounds, ocr_items, *, x_kind="numeric", year=None, tick_len=None):
    """Anchor proposals for the x axis, left y axis and right y axis (y2)."""
    im = Image.open(image).convert("RGB") if not isinstance(image, Image.Image) else image.convert("RGB")
    rgb = np.asarray(im).astype(float)
    l, t, r, b = (int(v) for v in plot_bounds)
    lum = rgb.mean(axis=2)
    ink = lum < min(160.0, float(np.percentile(lum, 50)) - 60)
    items = [part for i in normalise(ocr_items, im.size) for part in _split(i)]
    heights = [i["y1"] - i["y0"] for i in items if i["x1"] <= l + 2 and label_value(i["text"]) is not None]
    char_h = float(np.median(heights)) if heights else 12.0
    tick_len = tick_len or max(6, int(round(.8 * char_h)))
    min_run, max_width = max(3, int(round(.2 * char_h))), max(4, int(round(.3 * char_h)))

    # Ticks hang off a drawn axis line, outward or inward; without one, marks
    # near the bounds are as likely to be data, so no tick is trusted.
    x_ticks, y_ticks, y2_ticks = [], [], []
    line = _axis_line(ink, b - 8, b + 8, (l, r + 1), True)
    if line:
        for lo, hi in ((line[1] + 1, line[1] + 1 + tick_len), (line[0] - tick_len, line[0])):
            x_ticks += [l + v for v in _marks(ink[max(0, lo):hi, l:r + 1], 1, min_run, max_width)]
    for edge, acc in ((l, y_ticks), (r, y2_ticks)):
        line = _axis_line(ink, edge - 8, edge + 8, (t, b + 1), False)
        if line:
            for lo, hi in ((line[1] + 1, line[1] + 1 + tick_len), (line[0] - tick_len, line[0])):
                acc += [t + v for v in _marks(ink[t:b + 1, max(0, lo):hi], 0, min_run, max_width)]
    # Gridlines are ticks across the whole plot.
    rows = ink[t:b + 1, l:r + 1].mean(axis=1)
    dense = np.flatnonzero(rows > .5)
    grid = [t + float(g.mean()) for g in np.split(dense, np.flatnonzero(np.diff(dense) > 1) + 1) if 0 < len(g) <= max_width]
    y_ticks, y2_ticks, x_ticks = sorted(y_ticks + grid), sorted(y2_ticks + grid), sorted(x_ticks)

    def snap(pos, ticks, reach):
        if not ticks:
            return pos, "label"
        near = min(ticks, key=lambda v: abs(v - pos))
        return (near, "tick") if abs(near - pos) <= reach else (pos, "label")

    axes = {"x": [], "y": [], "y2": []}
    for i in items:
        cx, cy, w, h = (i["x0"] + i["x1"]) / 2, (i["y0"] + i["y1"]) / 2, i["x1"] - i["x0"], i["y1"] - i["y0"]
        if b - 2 <= i["y0"] <= b + 3 * char_h and l - 3 * char_h <= cx <= r + 3 * char_h:
            value = label_value(i["text"], x_kind, year)
            if value is None:
                continue
            slanted = abs(i["angle_deg"]) > 20 if i["angle_deg"] else h > 1.8 * char_h and w > 1.2 * char_h
            # A slanted label ends at its tick: the top corner nearest the axis.
            pos = (i["x1"] - .9 * char_h if i["angle_deg"] >= 0 else i["x0"] + .9 * char_h) if slanted else cx
            axes["x"].append(dict(label=i["text"], value=value, label_pixel=round(pos, 2), slanted=bool(slanted), split=i.get("split", False)))
        elif t - char_h <= cy <= b + char_h and (i["x1"] <= l + 2 or i["x0"] >= r - 2):
            value = label_value(i["text"])
            if value is not None:
                axes["y" if i["x1"] <= l + 2 else "y2"].append(dict(label=i["text"], value=value, label_pixel=round(cy, 2), slanted=False,
                                                                     split=i.get("split", False)))
    result = {}
    for name, ticks in (("x", x_ticks), ("y", y_ticks), ("y2", y2_ticks)):
        pts = sorted(axes[name], key=lambda p: p["label_pixel"])
        label_tol = lambda p: round(.5 * char_h if p["slanted"] else max(3.0, .15 * char_h), 2)
        for p in pts:
            # An upright label centre is within a pixel or two of its tick; a slanted one up to a character height.
            reach = 1.2 * char_h if p["slanted"] else max(3.0, .15 * char_h)
            p["pixel"], p["source"] = snap(p["label_pixel"], ticks, reach)
            p["pixel"] = round(float(p["pixel"]), 2)
            p["tolerance_px"] = 3.0 if p["source"] == "tick" else label_tol(p)
        # OCR may return a label row both whole and piecewise: keep the tick-snapped, else the unsplit one.
        best = {}
        for p in pts:
            rank = (p["source"] == "tick", not p["split"])
            if p["value"] not in best or rank > best[p["value"]][0]:
                best[p["value"]] = (rank, p)
        pts = sorted((p for _, p in best.values()), key=lambda p: p["pixel"])
        fit = _fit(pts)
        if fit is not None and fit[2]:
            # A mark that disagrees with the consensus was not this label's tick.
            for k in fit[2]:
                if pts[k]["source"] == "tick":
                    pts[k].update(pixel=pts[k]["label_pixel"], source="label", tolerance_px=label_tol(pts[k]))
            fit = _fit(pts)
        if fit is None:
            result[name] = dict(anchors=pts, status="too_few_labels")
            continue
        res, r2, out = fit
        for k, p in enumerate(pts):
            p["residual_px"] = round(float(res[k]), 2)
            p["outlier"] = k in out
        good = [p for p in pts if not p["outlier"]]
        fmt = (lambda v: iso_day(v)) if name == "x" and x_kind == "date_day" else (lambda v: f"{v:g}")
        result[name] = dict(anchors=pts, r2=None if r2 is None else round(r2, 6), outliers=len(out),
                            spec=",".join(f"{p['pixel']:g}:{fmt(p['value'])}" for p in good),
                            snapped_to_ticks=sum(p["source"] == "tick" for p in good),
                            slanted_unsnapped=sum(p["slanted"] and p["source"] != "tick" for p in good),
                            status="review" if len(good) >= 2 else "too_few_labels")
    result["note"] = ("Suggestions only: confirm every anchor against the figure. Slanted labels without tick "
                      "marks keep a small font-dependent offset.")
    result["tick_marks_found"] = dict(x=len(x_ticks), y=len(y_ticks), y2=len(y2_ticks))
    return result
