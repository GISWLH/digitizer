"""Preflight: is this image a one-dimensional series worth digitizing?

Runs before any calibration, in well under a second, from pixels and optional
OCR boxes. It sets aside what the line route cannot use (scatter clouds, maps,
heatmaps, diagrams, photos, text) so nobody spends minutes calibrating them.

The verdict is asymmetric on purpose. `reject` needs clear evidence, because a
wrong reject loses data; `digitize` needs a recognisable series; everything
else is `manual`, which only costs a look. Confidence is a heuristic margin,
not a probability. Without OCR, time axes and scatter/map wording are unknown,
so more images fall to `manual`.
"""
import re
import cv2
import numpy as np
from PIL import Image
from .ocr import normalise

MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?"
# An axis title naming time, not a rate unit such as mm/day.
TIME_TITLE = re.compile(r"^\s*(time|years?|dates?|days?|months?|doy|julian\s*days?|day\s*of\s*(the\s*)?year|hours?|seasons?|weeks?|年份?|月份?|日期|时间|時間)\b", re.I)
YEAR = re.compile(r"(?<![\d.])(?:18|19|20)\d{2}(?![\d.])")
DATE = re.compile(rf"^(\d{{1,2}}[\s\-/.]?{MONTH}|{MONTH}[\s\-/.']?\d{{0,4}}|\d{{4}}[-/]\d{{1,2}}([-/]\d{{1,2}})?|\d{{1,2}}/\d{{4}})$", re.I)
MONTH_LETTERS = re.compile(r"J\s*F\s*M\s*A\s*M\s*J|J\s*A\s*S\s*O\s*N\s*D")
NUMBER = re.compile(r"^[−\-+]?\d+(?:[.,]\d+)?%?$")
# Model-vs-observation evidence: fit statistics are strong, variable roles weak.
FIT_WORDS = re.compile(r"\b1\s*:\s*1\b|\bR\s*[²2'’]?\s*=|\br\s*=|RMSE|NSE\s*=|\by\s*=\s*[−\-]?\d*\.?\d*\s*x", re.I)
ROLE_WORDS = re.compile(r"observed|measured|estimated|predicted|computed|simulated|calculated|modell?ed", re.I)
MAP_WORDS = re.compile(r"\d+\s*°\s*[NSEW]\b|°\s*[NSEW]\b|\b(latitude|longitude|kilomet(er|re)s?|km)\b|\d+°\d+'", re.I)


def _aligned(items):
    """Largest number of labels sharing one baseline: tick labels, not scattered words."""
    if not items:
        return 0
    rows = sorted((i["y1"], i["y1"] - i["y0"]) for i in items)
    best = 0
    for y, h in rows:
        best = max(best, sum(abs(y2 - y) <= max(8.0, h) for y2, _ in rows))
    return best


def _ocr_cues(items, size):
    width, height = size
    texts = [i["text"] for i in items]
    years = [i for i in items if len(i["text"]) <= 12 and YEAR.search(i["text"])]
    dates = [i for i in items if DATE.match(i["text"].strip())]
    month_rows = sum(bool(MONTH_LETTERS.search(t)) for t in texts)
    numbers = [i for i in items if NUMBER.match(i["text"].replace(" ", ""))]
    long_lines = [t for t in texts if len(t) >= 40]
    area = sum((i["x1"] - i["x0"]) * (i["y1"] - i["y0"]) for i in items) / float(width * height)
    return dict(
        year_labels=_aligned(years), date_labels=_aligned(dates) + 3 * month_rows, time_words=sum(bool(TIME_TITLE.match(t)) for t in texts if len(t) <= 30),
        fit_words=sum(bool(FIT_WORDS.search(t)) for t in texts), role_words=sum(bool(ROLE_WORDS.search(t)) for t in texts), map_words=sum(bool(MAP_WORDS.search(t)) for t in texts),
        numeric_labels=len(numbers), long_text_lines=len(long_lines), text_area_fraction=round(area, 4),
        table_caption=any(re.match(r"^\s*table\s*\d", t, re.I) for t in texts))


def _long_lines(ink, frac):
    h, w = ink.shape
    u8 = ink.astype(np.uint8)
    horiz = cv2.morphologyEx(u8, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(15, int(w * frac)), 1)))
    vert = cv2.morphologyEx(u8, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(15, int(h * frac)))))
    return horiz.astype(bool), vert.astype(bool)


def features(image, plot_bounds=None, ocr_items=None, max_side=1200):
    """Pixel (and OCR) measurements behind the verdict; all fractions are of the region."""
    im = Image.open(image) if isinstance(image, (str, bytes)) or hasattr(image, "__fspath__") else image
    im = im.convert("RGB")
    full = im.size
    items = normalise(ocr_items, full) if ocr_items is not None else None
    if plot_bounds is not None:
        l, t, r, b = (int(v) for v in plot_bounds)
        im = im.crop((l, t, r + 1, b + 1))
        if items is not None:
            items = [dict(i, x0=i["x0"] - l, x1=i["x1"] - l, y0=i["y0"] - t, y1=i["y1"] - t) for i in items]
    scale = min(1.0, max_side / max(im.size))
    if scale < 1:
        im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))), Image.LANCZOS)
    rgb = np.asarray(im).astype(np.float32)
    H, W = rgb.shape[:2]
    lum = rgb.mean(axis=2)
    paper = np.median(rgb.reshape(-1, 3)[lum.ravel() >= np.percentile(lum, 50)], axis=0)
    diff = np.linalg.norm(rgb - paper, axis=2)
    chroma = np.ptp(rgb, axis=2)
    ink = diff > 50
    fill = (diff > 18) & ~ink
    text = np.zeros_like(ink)
    if items is not None:
        for i in items:
            x0, y0, x1, y1 = (int(round(v * scale)) for v in (i["x0"], i["y0"], i["x1"], i["y1"]))
            text[max(0, y0 - 1):max(0, y1 + 2), max(0, x0 - 1):max(0, x1 + 2)] = True
    horiz, vert = _long_lines(ink & ~text, .2)
    straight = cv2.dilate((horiz | vert).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    data = ink & ~straight & ~text
    n, labels, stats, _ = cv2.connectedComponentsWithStats(data.astype(np.uint8), connectivity=8)
    cw, ch, area = stats[1:, 2].astype(float), stats[1:, 3].astype(float), stats[1:, 4].astype(float)
    side = np.maximum(cw, ch)
    small = max(4.0, .035 * min(W, H))
    markers = (side <= small) & (area >= 4) & (cw / np.maximum(ch, 1) <= 2.5) & (ch / np.maximum(cw, 1) <= 2.5)
    curves = (cw >= .2 * W) & (area / np.maximum(cw * ch, 1) < .3)
    # A data polyline bends but keeps about one run per column; a 1:1, regression
    # or frame line does not bend, and a merged marker cloud has many runs.
    wiggly = 0.0
    for k in np.flatnonzero(curves):
        x, y = stats[k + 1, 0], stats[k + 1, 1]
        piece = labels[y:y + int(ch[k]), x:x + int(cw[k])] == k + 1
        piece_runs = np.count_nonzero(np.diff(piece.astype(np.int8), axis=0) == 1, axis=0) + piece[0]
        if np.median(piece_runs[piece_runs > 0]) > 2:
            continue
        ys, xs = np.nonzero(piece)
        pts = np.column_stack([xs, ys]).astype(np.float32)
        vx, vy, x0, y0 = cv2.fitLine(pts, cv2.DIST_L2, 0, .01, .01).ravel()
        dev = np.abs((pts[:, 0] - x0) * vy - (pts[:, 1] - y0) * vx)
        if np.percentile(dev, 90) > max(3.0, .02 * max(cw[k], ch[k])):
            wiggly += area[k]
    blobs = (area >= .004 * W * H) & (area / np.maximum(cw * ch, 1) >= .35)
    # A long straight ascending diagonal is a 1:1 or regression line: model-vs-observation.
    diagonal = False
    segs = cv2.HoughLinesP(data.astype(np.uint8) * 255, 1, np.pi / 180, 80, minLineLength=int(.35 * min(W, H)), maxLineGap=4)
    for x0, y0, x1, y1 in ([] if segs is None else segs.reshape(-1, 4)):
        angle = np.degrees(np.arctan2(abs(y1 - y0), abs(x1 - x0)))
        if 25 <= angle <= 65 and (x1 - x0) * (y1 - y0) < 0:
            diagonal = True
            break
    # Separate ink runs per column: a series has about one per curve, a cloud many.
    runs = np.count_nonzero(np.diff(data.astype(np.int8), axis=0) == 1, axis=0) + data[0]
    inked = runs > 0
    hue = None
    chromatic = data & (chroma > 45)
    if chromatic.sum() > 50:
        hsv = cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2HSV)
        hist = np.bincount((hsv[..., 0][chromatic] // 15).astype(int), minlength=12)
        hue = int(np.count_nonzero(hist > .08 * hist.sum()))
    fill_colour = fill & (chroma > 25)
    feats = dict(
        size=list(full), region=list(plot_bounds) if plot_bounds is not None else None,
        ink_fraction=round(float(ink.mean()), 4), data_ink_fraction=round(float(data.mean()), 4),
        light_fill_fraction=round(float(fill.mean()), 4), colour_fill_fraction=round(float(fill_colour.mean()), 4),
        chromatic_ink_share=round(float(chromatic.sum() / max(data.sum(), 1)), 4), hue_clusters=hue,
        long_horizontal_rows=int(np.count_nonzero(horiz.any(axis=1))), long_vertical_cols=int(np.count_nonzero(vert.any(axis=0))),
        frame=bool(horiz.any() and vert.any()), diagonal_line=diagonal,
        components=int(n - 1), markers=int(markers.sum()), curves=int(curves.sum()),
        curve_ink_share=round(float(area[curves].sum() / max(data.sum(), 1)), 4),
        wiggly_curve_share=round(float(wiggly / max(data.sum(), 1)), 4),
        blob_area_fraction=round(float(area[blobs].sum() / (W * H)), 4),
        column_occupancy=round(float(inked.mean()), 4),
        runs_per_column_median=float(np.median(runs[inked])) if inked.any() else 0.0,
        runs_per_column_p90=float(np.percentile(runs[inked], 90)) if inked.any() else 0.0,
        multi_valued_columns=round(float(np.mean(runs[inked] >= 5)) if inked.any() else 0.0, 4),
        ocr=None if items is None else _ocr_cues(items, im.size if scale == 1 else (W / scale, H / scale)),
    )
    return feats


def classify(f):
    """(figure_type, verdict, confidence, has_time_axis, n_series_est, reasons) from features."""
    o = f["ocr"]
    reasons = []
    time_axis = None
    if o is not None:
        time_axis = bool(o["year_labels"] >= 3 or o["date_labels"] >= 3 or o["time_words"])
    has_axes = f["frame"] or (o is not None and o["numeric_labels"] >= 4)
    series = max(1, min(6, int(round(f["runs_per_column_median"])))) if f["curves"] else None

    if o is not None and o["long_text_lines"] >= 6 and o["text_area_fraction"] > .12 and f["curves"] == 0 and f["markers"] < 20:
        return "text", "reject", .9, time_axis, None, ["mostly running text, no curve"]
    if o is not None and o["long_text_lines"] >= 10 and not time_axis and f["wiggly_curve_share"] < .3:
        return "page", "reject", .7, time_axis, None, [f"a page of {o['long_text_lines']} text lines with no time axis or "
                                                      "data polyline; crop the figure first if one is there"]
    if o is not None and o["table_caption"] and f["curves"] == 0:
        return "table", "reject", .8, time_axis, None, ["table caption and no curve; read the table instead"]
    if o is not None and o["map_words"] >= 2 and not time_axis:
        return "map", "reject", .85, time_axis, None, [f"{o['map_words']} latitude/longitude labels"]
    if f["colour_fill_fraction"] + f["blob_area_fraction"] > .3 and not f["curves"] and not time_axis:
        return "heatmap", "reject", .75, time_axis, None, ["large colour-filled areas (map, heatmap or photo)"]
    if not has_axes and not f["curves"]:
        return "flowchart", "reject" if o is not None else "manual", .7, time_axis, None, ["no axes, ticks or curves"]

    # Geometry alone cannot tell dense daily dots from a cloud; rejecting needs the
    # axes' meaning too (model-vs-observation wording or a 1:1 line) and no time axis.
    scattered = (f["multi_valued_columns"] > .12 or (f["markers"] >= 60 and f["curve_ink_share"] < .5)) \
        and f["wiggly_curve_share"] < .35
    worded = o is not None and (o["fit_words"] >= 1 or o["role_words"] >= 2)
    if scattered and (worded or f["diagonal_line"]) and not time_axis:
        why = [f"{f['multi_valued_columns']:.0%} of columns hold 5+ separate marks, {f['markers']} marker-sized marks"]
        why += [f"model-vs-observation labels: {o['fit_words']} fit statistics, {o['role_words']} observed/estimated"] if worded else []
        why += ["a long ascending diagonal (1:1 or regression line)"] if f["diagonal_line"] else []
        if o is None:
            return "scatter", "manual", .5, None, None, why + ["time axis unknown without OCR"]
        return "scatter", "reject", .85 if worded and f["diagonal_line"] else .7, False, None, why + ["not a sequence: x is not time"]
    if scattered and not time_axis:
        return "scatter", "manual", .4, time_axis, None, [f"{f['multi_valued_columns']:.0%} of columns hold 5+ separate marks; "
                                                         "no time axis read, but no model-vs-observation evidence either"]
    if f["curves"]:
        if time_axis:
            return "line", "digitize", .85, True, series, ["continuous curve(s) on a time axis"]
        if time_axis is None:
            return "line", "digitize", .6, None, series, ["continuous curve(s); time axis unknown without OCR"]
        return "line", "manual", .6, False, series, ["curve(s) on a non-time axis: profile or relation, decide by hand"]
    if time_axis and f["markers"] >= 5:
        return "line", "digitize", .6, True, series, ["markers along a time axis"]
    reasons.append("no clear series, cloud, map or diagram signature")
    return "unknown", "manual", .3, time_axis, series, reasons


def preflight(image, plot_bounds=None, ocr_items=None):
    f = features(image, plot_bounds, ocr_items)
    figure_type, verdict, confidence, time_axis, series, reasons = classify(f)
    return dict(figure_type=figure_type, has_time_axis=time_axis, n_series_est=series, verdict=verdict,
                confidence=confidence, reasons=reasons, features=f)
