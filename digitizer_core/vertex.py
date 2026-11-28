"""Vertex fitting for dense regularly sampled series (daily, monthly, annual).

When consecutive samples are a few pixels apart, a polyline changes by tens of
pixels inside one raster column and a per-column centroid is ill-posed. If the
reviewer declares the sampling step, the unknowns become one y per sample. This
module solves for the polyline whose rendered thick stroke best explains the
visible ink: every column must cover its target ink and must not paint over
clear paper. Pixels of other series or exclusions are neutral (possibly hidden).

A vertex whose own column shows no target ink stays missing; it is never
inferred from the neighbours, and no column touching it is scored.
"""
import math
import cv2
import numpy as np


def stroke_width(ink, bounds):
    """Drawn line width from the distance transform along the stroke ridge.

    Vertical runs overstate width wherever the line is steep, so the width is
    measured perpendicular to the stroke: twice the ridge distance, minus one.
    """
    l, t, r, b = bounds
    roi = np.ascontiguousarray(ink[t:b+1, l:r+1]).astype(np.uint8)
    if roi.sum() < 20:
        return 2.0
    dt = cv2.distanceTransform(roi, cv2.DIST_L2, 5)
    ridge = (dt >= cv2.dilate(dt, np.ones((3, 3), np.uint8)) - 1e-6) & (roi > 0)
    return float(max(1.0, 2 * np.median(dt[ridge]) - 1))


def capsule(j, px, py, qx, qy, h):
    """Rows where the vertical line x=j meets a thick segment: end discs plus band.

    py/qy may be arrays of candidate heights. A steep segment of width 2h also
    spreads h horizontally, so it inks neighbouring columns; a column-range
    model that ignores this predicts runs that are too short. Requires qx > px.
    """
    py = np.asarray(py, float); qy = np.asarray(qy, float)
    shape = np.broadcast(py, qy).shape
    lo = np.full(shape, np.inf); hi = np.full(shape, -np.inf)
    for ex, ey in ((px, py), (qx, qy)):
        d = j - ex
        if abs(d) <= h:
            rr = math.sqrt(h * h - d * d)
            lo = np.minimum(lo, ey - rr); hi = np.maximum(hi, ey + rr)
    dx = qx - px; dy = qy - py; L = np.sqrt(dx * dx + dy * dy)
    band_lo = py + ((j - px) * dy - h * L) / dx
    band_hi = py + ((j - px) * dy + h * L) / dx
    with np.errstate(divide="ignore", invalid="ignore"):
        t0 = py - (j - px) * dx / dy
        t1 = py + (L * L - (j - px) * dx) / dy
    proj_lo = np.where(dy > 0, t0, np.where(dy < 0, t1, -np.inf))
    proj_hi = np.where(dy > 0, t1, np.where(dy < 0, t0, np.inf))
    ok = ((dy != 0) | ((j >= px) & (j <= qx)))
    seg_lo = np.maximum(band_lo, proj_lo); seg_hi = np.minimum(band_hi, proj_hi)
    ok = ok & (seg_lo <= seg_hi)
    return np.where(ok, np.minimum(lo, seg_lo), lo), np.where(ok, np.maximum(hi, seg_hi), hi)


def fit_vertices(score, paper, bounds, columns, *, threshold=.30, width=None, sweeps=4, false_weight=1.0, edge_margin=3):
    """Return per-vertex dicts: x_pixel, y_pixel (None if hidden), uncertainty_px, cost.

    score is soft target evidence (0 where excluded); paper is soft evidence of
    clear background. Both are integrated with fractional interval ends so the
    cost is continuous and a kink inside a monotone run stays observable.
    """
    l, t, r, b = bounds
    top, bottom = t + edge_margin, b - edge_margin
    score = np.array(score, dtype=float); score[:top] = 0; score[bottom+1:] = 0
    paper = np.array(paper, dtype=float); paper[:top] = 0; paper[bottom+1:] = 0
    ink = score >= threshold
    width = stroke_width(ink, bounds) if width is None else float(width)
    half = width / 2
    H = ink.shape[0]
    cum_ink = np.vstack([np.zeros((1, ink.shape[1])), np.cumsum(score, axis=0)])
    cum_clear = np.vstack([np.zeros((1, ink.shape[1])), np.cumsum(paper, axis=0)])
    cx = np.asarray(columns, float)
    K = len(cx)
    own = np.clip(np.rint(cx).astype(int), l, r)

    # Initialise from the run in each vertex column nearest the previous vertex.
    ys = np.full(K, np.nan)
    previous = None
    for k in range(K):
        rows = np.flatnonzero(ink[:, own[k]])
        if len(rows) == 0:
            previous = None
            continue
        groups = np.split(rows, np.where(np.diff(rows) > 1)[0] + 1)
        centres = [g.mean() for g in groups]
        pick = int(np.argmin([abs(c - previous) for c in centres])) if previous is not None else int(np.argmax([len(g) for g in groups]))
        ys[k] = centres[pick]; previous = ys[k]
    visible = np.isfinite(ys)

    def integral(cum, j, y):
        # Pixel i spans [i - .5, i + .5]; linear inside a pixel.
        e = np.clip(y + .5, 0, H)
        i = np.minimum(np.floor(e).astype(int), H - 1)
        return cum[i, j] + (e - i) * (cum[i + 1, j] - cum[i, j])

    def column_cost(j, lo, hi):
        hi = np.maximum(hi, lo)
        inside_ink = integral(cum_ink, j, hi) - integral(cum_ink, j, lo)
        inside_clear = integral(cum_clear, j, hi) - integral(cum_clear, j, lo)
        return (cum_ink[H, j] - inside_ink) + false_weight * inside_clear

    def segments_at(j):
        """Segments (i, i+1) whose capsule can reach pixel column j, or None if any is hidden."""
        first = max(int(np.searchsorted(cx, j - half, side="right")) - 1, 0)
        last = min(int(np.searchsorted(cx, j + half, side="left")), K - 1)
        segs = list(range(first, last))
        if not segs or any(not (visible[i] and visible[i + 1]) for i in segs):
            return None
        return segs

    def interval(j, segs, k=None, candidates=None):
        """Model ink rows at pixel centre x=j: union of segment capsules (radius w/2)."""
        lo = hi = None
        for i in segs:
            py = candidates if i == k else ys[i]
            qy = candidates if i + 1 == k else ys[i + 1]
            a, z = capsule(j, cx[i], py, cx[i + 1], qy, half)
            lo = a if lo is None else np.minimum(lo, a)
            hi = z if hi is None else np.maximum(hi, z)
        empty = ~np.isfinite(lo)
        return np.where(empty, -1.0, lo), np.where(empty, -1.0, hi)

    def evaluate(k, candidates):
        """Cost of every candidate y_k over columns whose stroke depends on it."""
        cost = np.zeros(len(candidates))
        a = cx[max(k - 1, 0)] - half; z = cx[min(k + 1, K - 1)] + half
        for j in range(max(l, int(math.ceil(a))), min(r, int(math.floor(z))) + 1):
            segs = segments_at(j)
            if segs is None or not any(i == k or i + 1 == k for i in segs):
                continue
            lo, hi = interval(j, segs, k, candidates)
            cost += column_cost(j, lo, hi)
        return cost

    for sweep in range(sweeps):
        order = range(K) if sweep % 2 == 0 else range(K - 1, -1, -1)
        for k in order:
            if not visible[k]:
                continue
            rows = np.flatnonzero(ink[:, max(l, own[k]-1):min(r, own[k]+1)+1].any(axis=1))
            candidates = np.arange(rows.min() - half, rows.max() + half + .01, .5)
            cost = evaluate(k, candidates)
            # Centre of the near-optimal plateau, not its first (topmost) element.
            ys[k] = float(np.median(candidates[cost <= cost.min() + .25]))
    # Total cost over every column, each counted once: comparable across grids.
    total = 0.0
    for j in range(l, r + 1):
        segs = segments_at(j)
        if segs is not None:
            lo, hi = interval(j, segs)
            total += float(column_cost(j, np.atleast_1d(lo), np.atleast_1d(hi))[0])
    out = []
    for k in range(K):
        if not visible[k]:
            out.append(dict(x_pixel=float(cx[k]), y_pixel=None, uncertainty_px=None, status="vertex_hidden"))
            continue
        rows = np.flatnonzero(ink[:, max(l, own[k]-1):min(r, own[k]+1)+1].any(axis=1))
        candidates = np.arange(rows.min() - half, rows.max() + half + .01, .5)
        cost = evaluate(k, candidates)
        near = candidates[cost <= cost.min() + .5]
        out.append(dict(x_pixel=float(cx[k]), y_pixel=float(ys[k]), uncertainty_px=float(max(.5, np.ptp(near) / 2)),
                        status="vertex_fit", cost=float(cost.min())))
    return out, dict(stroke_width_px=width, vertices=K, visible=int(visible.sum()), total_cost=round(total, 3))


def prepare(rgb, score, mask, bounds, cal, xaxis, step, origin=None):
    """Evidence maps and the calibrated vertex grid for one series.

    A rotated/sheared frame is fitted in a rectified copy of the evidence maps;
    `back` maps rectified coordinates to untouched original pixels.
    """
    from .colour import paper_colour
    from ._thu.raster_digitizer_core import _transform_value
    if xaxis.scale != "linear" or step <= 0:
        raise ValueError("vertex_step needs a positive step on a linear x axis.")
    lo_x, hi_x = sorted((xaxis.value_at_pixel(bounds[0]), xaxis.value_at_pixel(bounds[2])))
    origin = origin if origin is not None else math.ceil(lo_x / step) * step
    start = origin + math.ceil((lo_x - origin) / step - 1e-9) * step
    xs = np.arange(start, hi_x + 1e-9 * step, step)
    # Soft paper evidence: 1 on clear background, 0 beyond 40 RGB units of ink.
    paper = np.clip(1 - np.linalg.norm(rgb.astype(float) - paper_colour(rgb, bounds), axis=2) / 40, 0, 1)
    paper[mask] = 0
    evidence = np.where(mask, 0, score).astype(np.float32)
    fit_bounds, columns, back = list(bounds), [xaxis.pixel_at_value(v) for v in xs], None
    if hasattr(cal, "rectifier"):
        matrix, fit_bounds, back, (X0, su) = cal.rectifier(bounds)
        size = (rgb.shape[1], rgb.shape[0])
        warp = lambda m: cv2.warpAffine(m.astype(np.float32), matrix, size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        evidence, paper = warp(evidence), warp(paper)
        columns = [X0 + _transform_value(v, xaxis.scale) * su for v in xs]
    return dict(evidence=evidence, paper=paper, bounds=fit_bounds, columns=columns, xs=xs, back=back, origin=float(origin))


def endpoints(prep, threshold):
    """First/last visible ink column of the stroke, shrunk by a quarter width for caps."""
    l, t, r, b = prep["bounds"]
    ink = prep["evidence"] >= threshold
    cols = np.flatnonzero(ink[t:b+1, l:r+1].any(axis=0)) + l
    if len(cols) < 2:
        return None
    cap = stroke_width(ink, prep["bounds"]) / 4
    return float(cols[0] + cap), float(cols[-1] - cap)


def shared_grid(preps, threshold, phases=(-1, -.5, 0, .5, 1), **fit):
    """One sampling grid for series plotted on the same dates.

    The declared step gives only an estimate of the count; anchors can be ~1%
    off in scale, and one extra vertex misaligns every kink. The grid is chosen
    on the series with the most visible ink (the least occluded), by total cost
    over counts within 1.5% and sub-pixel phase shifts; every series is then
    fitted on that grid, so an occluded series borrows the visible one's timing.
    """
    ref_index = int(np.argmax([float(p["evidence"].sum()) for p in preps]))
    reference = preps[ref_index]
    ends = endpoints(reference, threshold)
    if ends is None:
        raise ValueError("No visible stroke for the vertex grid.")
    first, last = ends
    step_px = abs(reference["columns"][1] - reference["columns"][0])
    estimate = int(round((last - first) / step_px)) + 1
    spread = max(1, int(round(.015 * estimate)))
    costs = {}
    for count in range(max(2, estimate - spread), estimate + spread + 1):
        for shift in phases:
            columns = list(np.linspace(first + shift, last + shift, count))
            costs[(count, shift)] = fit_vertices(reference["evidence"], reference["paper"], reference["bounds"], columns,
                                                 threshold=threshold, sweeps=2, **fit)[1]["total_cost"]
    count, shift = min(costs, key=costs.get)
    columns = list(np.linspace(first + shift, last + shift, count))
    fits = [fit_vertices(p["evidence"], p["paper"], p["bounds"], columns, threshold=threshold, **fit) for p in preps]
    grid = dict(mode="endpoints_shared", first_px=first + shift, last_px=last + shift, calibrated_estimate=estimate,
                chosen_count=count, phase_shift_px=shift, reference_series_index=ref_index,
                cost_by_count={str(n): min(c for (m, _), c in costs.items() if m == n) for n in sorted({m for m, _ in costs})})
    return columns, grid, fits
