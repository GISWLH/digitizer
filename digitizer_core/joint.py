"""Joint continuity tracking of curves that colour cannot separate.

Same-colour curves (black solid/dashed/dotted, grey scans) share every candidate
run, so a single-curve trace follows whichever run is strongest and can hop to
another curve at a crossing or a dash gap. Here up to three reviewer-seeded
curves are traced together: one Viterbi pass over joint states (a run or a gap
for each curve in each column). A slope-continuing prediction keeps identities
through X crossings. Sharing a run costs more than a gap, so where curves
overlap one of them goes missing rather than riding on the other. A step
beyond max_step is not forbidden but heavily penalised, so a seed can always be
reached; such a jump is an identity correction and counts as ambiguous, like
columns on a shared or nearly touching run.

Every touch between curves whose evidence fits both is an identity decision.
It is resolved only when the curves' entry and exit lines clearly favour the
chosen assignment over the swap (an X crossing); a touch at a vertex is not.
From an unresolved touch onward a curve's identity is uncertain until one of
its seeds re-anchors it, and those columns count as ambiguous. Seeds may be
lists of points, so a reviewer can re-anchor a curve after each touch.

Each curve has its own evidence map, so differently coloured curves still
compete by colour; identical maps reduce to geometry alone.
"""
import itertools
import math
import numpy as np


def _runs(column, threshold, lo, hi):
    """(start, stop) row runs of evidence >= threshold within [lo, hi]."""
    active = np.r_[False, column[lo:hi+1] >= threshold, False]
    edges = np.flatnonzero(np.diff(active.astype(np.int8)))
    return [(lo + a, lo + b) for a, b in zip(edges[::2], edges[1::2])]


def trace_joint(scores, bounds, seeds, *, exclusion=None, threshold=.30, edge_margin=3, smoothness=.10,
                momentum=1.0, gap_penalty=.85, max_step=14.0, share_penalty=1.5, jump_penalty=25.0, max_candidates=None,
                seed_tolerance=None, near_px=None):
    """Trace len(seeds) curves jointly; scores[k] is curve k's evidence in [0, 1].

    seeds[k] is an original-image (x_pixel, y_pixel) point clicked on curve k,
    or a list of such points. Returns dict(tracks=[{path, coverage,
    ambiguous_column_ratio, ...}], pairs=[...], events=[...]).
    """
    K = len(seeds)
    if not 1 <= K <= 3 or len(scores) != K:
        raise ValueError("Joint tracking takes one evidence map per seed, for 1 to 3 curves.")
    l, t, r, b = (int(v) for v in bounds)
    stack = np.stack([np.asarray(s, dtype=np.float32) for s in scores])
    if exclusion is not None:
        stack[:, exclusion] = 0
    union = stack.max(axis=0)
    lo, hi = t + edge_margin, b - edge_margin
    n_max = max_candidates or (6 if K <= 2 else 5)

    columns = []
    for x in range(l, r + 1):
        runs = _runs(union[:, x], threshold, lo, hi)
        cands = []
        for a, z in runs:
            w = union[a:z, x].astype(float)
            cands.append(dict(y=float(np.average(np.arange(a, z), weights=w)), width=float(z - a),
                              support=[float(stack[k, a:z, x].sum()) for k in range(K)],
                              peak=[float(stack[k, a:z, x].max()) for k in range(K)]))
        cands.sort(key=lambda c: -max(c["support"]))
        columns.append(cands[:n_max])
    widths = [c["width"] for col in columns for c in col]
    # Steep segments make long vertical runs; flat ones show the stroke itself.
    stroke = float(np.percentile(widths, 25)) if widths else 2.0
    near = near_px if near_px is not None else max(3.0, 2 * stroke)
    tol = seed_tolerance if seed_tolerance is not None else max(4.0, 1.5 * stroke)

    pinned = {}
    seeds = [[tuple(map(float, s))] if np.ndim(s) == 1 else [tuple(map(float, p)) for p in s] for s in seeds]
    for k, points in enumerate(seeds):
        for sx, sy in points:
            i = int(round(sx)) - l
            if not 0 <= i < len(columns):
                raise ValueError(f"Seed {k} x={sx} lies outside the plot bounds.")
            dist = [abs(c["y"] - sy) for c in columns[i]]
            if not dist or min(dist) > tol:
                raise ValueError(f"Seed {k} ({sx}, {sy}) is not on evidence within {tol:.1f} px.")
            pinned.setdefault(i, {})[k] = int(np.argmin(dist))

    # Joint states: per curve a candidate index or n (= gap), enumerated per column.
    def states(n):
        return np.array(list(itertools.product(range(n + 1), repeat=K)), dtype=int).reshape(-1, K)

    cost = None
    back, all_states = [], []
    for i, cands in enumerate(columns):
        n = len(cands)
        S = states(n)
        if i in pinned:
            keep = np.all([S[:, k] == c for k, c in pinned[i].items()], axis=0)
            S = S[keep]
        cy = np.array([c["y"] for c in cands] + [np.nan])
        sup = np.array([[c["support"][k] for c in cands] + [0.0] for k in range(K)])
        Y = cy[S]                                   # (ns, K), nan where gap
        obs = S < n
        share = np.zeros(len(S))
        emission = np.zeros(len(S))
        for k in range(K):
            m = sum((S[:, j] == S[:, k]) & obs[:, j] for j in range(K))
            emission -= np.where(obs[:, k], sup[k, S[:, k]] / np.maximum(m, 1), 0.0)
            for j in range(k + 1, K):
                share += (S[:, j] == S[:, k]) & obs[:, k]
        emission += share_penalty * share
        if cost is None:
            cost = emission + gap_penalty * (~obs).sum(axis=1)
            last = np.where(obs, Y, np.nan); slope = np.zeros_like(Y); gap = np.where(obs, 0, 1)
            back.append(None)
        else:
            trans = np.zeros((len(cost), len(S)))
            for k in range(K):
                ly, sl, g = last[:, k][:, None], slope[:, k][:, None], gap[:, k][:, None]
                y = Y[:, k][None, :]
                jump = np.abs(y - ly)
                dev = np.abs(y - (ly + momentum * sl * (g + 1)))
                limit = max_step * np.minimum(1 + g, 3)
                observed = ~np.isnan(y)
                fresh = observed & np.isnan(ly)
                cont = observed & ~np.isnan(ly)
                tk = np.where(~observed | fresh, gap_penalty, 0.0) + np.where(cont, smoothness * dev + np.where(g > 0, gap_penalty, 0.0), 0.0)
                tk = tk + np.where(cont & (jump > limit), jump_penalty, 0.0)
                trans += tk
            total = cost[:, None] + trans
            bp = np.argmin(total, axis=0)
            cost = total[bp, np.arange(len(S))] + emission
            prev_last, prev_slope, prev_gap = last[bp], slope[bp], gap[bp]
            step = (Y - prev_last) / (prev_gap + 1)
            slope = np.where(obs & ~np.isnan(prev_last), .5 * prev_slope + .5 * step, np.where(obs, 0.0, prev_slope))
            last = np.where(obs, Y, prev_last)
            gap = np.where(obs, 0, prev_gap + 1)
            back.append(bp)
        all_states.append(S)
        if not np.isfinite(cost).any():
            raise ValueError(f"No joint path reaches column {l + i}; check seeds and max_step.")

    chosen = [None] * len(columns)
    s = int(np.argmin(cost))
    for i in range(len(columns) - 1, -1, -1):
        chosen[i] = all_states[i][s]
        if back[i] is not None:
            s = int(back[i][s])

    excluded_cols = exclusion[t:b+1, l:r+1].any(axis=0) if exclusion is not None else np.zeros(r - l + 1, bool)
    ys = np.full((K, len(columns)), np.nan)
    for i, (cands, state) in enumerate(zip(columns, chosen)):
        for k in range(K):
            if state[k] < len(cands):
                ys[k, i] = cands[state[k]]["y"]
    ratio = np.zeros((K, K, len(columns)))      # support[j] / support[k] on curve k's run
    for i, (cands, state) in enumerate(zip(columns, chosen)):
        for k in range(K):
            if state[k] < len(cands):
                sup = cands[state[k]]["support"]
                ratio[k, :, i] = [sup[j] / max(sup[k], 1e-9) for j in range(K)]
    events = []
    for a, c in itertools.combinations(range(K), 2):
        touch = np.zeros(len(columns), bool)
        for i in range(len(columns)):
            for p, q in ((a, c), (c, a)):
                if not np.isnan(ys[p, i]) and np.nanmin(np.abs(ys[q, max(0, i-3):i+4] - ys[p, i]), initial=np.inf) <= near:
                    touch[i] = True
        for s0, e0 in _spans(touch, join=4):
            fits = np.r_[ratio[a, c, s0:e0+1][~np.isnan(ys[a, s0:e0+1])], ratio[c, a, s0:e0+1][~np.isnan(ys[c, s0:e0+1])]]
            if not len(fits) or np.median(fits) < .5:
                continue                         # colour or style tells them apart here
            keep, swap = _continuation(ys[a], ys[c], s0, e0, max(8, int(round(3 * stroke))))
            events.append(dict(curves=[a, c], start_x=int(l + s0), end_x=int(l + e0), keep_cost_px=keep, swap_cost_px=swap,
                               resolved=bool(keep is not None and swap >= 2 * keep + 2)))
    tracks = []
    for k in range(K):
        # Identity is certain only on stretches that a seed of this curve anchors.
        cuts = sorted((e["start_x"] - l, e["end_x"] - l) for e in events if k in e["curves"] and not e["resolved"])
        uncertain = np.zeros(len(columns), bool)
        anchors = sorted(i for i, pins in pinned.items() if k in pins)
        edges = [-1] + [v for s0, e0 in cuts for v in (s0, e0)] + [len(columns)]
        for s0, e0 in cuts:
            uncertain[s0:e0+1] = True
        for lo_, hi_ in zip(edges[::2], edges[1::2]):
            if not any(lo_ < i < hi_ for i in anchors):
                uncertain[lo_+1:hi_] = True
        path, ambiguous, jumps, last_y, gap_run = [], 0, 0, None, 0
        for i, (cands, state) in enumerate(zip(columns, chosen)):
            c = state[k]
            if c >= len(cands):
                path.append(dict(x_pixel=l + i, y_pixel=None, support=0.0, uncertainty_px=None,
                                 status="excluded" if excluded_cols[i] else "gap"))
                gap_run += 1
                continue
            cand = cands[c]
            shared = any(state[j] == c for j in range(K) if j != k)
            # Another curve here, or vanished into this run within 3 columns, whose
            # colour this run also matches: the evidence cannot tell them apart.
            close = any(np.nanmin(np.abs(ys[j, max(0, i-3):i+4] - cand["y"]), initial=np.inf) <= near
                        and cand["support"][j] >= .5 * cand["support"][k] for j in range(K) if j != k)
            jumped = last_y is not None and abs(cand["y"] - last_y) > max_step * min(1 + gap_run, 3)
            last_y, gap_run = cand["y"], 0
            jumps += jumped
            ambiguous += bool(shared or close or jumped or uncertain[i])
            support = cand["support"][k]
            path.append(dict(x_pixel=l + i, y_pixel=round(cand["y"], 4), status="observed", support=round(support, 4),
                             peak_score=round(cand["peak"][k], 4), run_width_px=cand["width"],
                             uncertainty_px=round(max(.35, 1.2 / math.sqrt(max(support, 1e-6))), 4),
                             shared=bool(shared), near_other=bool(close), identity_jump=bool(jumped),
                             identity_uncertain=bool(uncertain[i])))
        observed = sum(p["y_pixel"] is not None for p in path)
        tracks.append(dict(path=path, coverage=round(observed / max(1, len(path)), 4),
                           ambiguous_column_ratio=round(ambiguous / max(1, observed), 4), identity_jumps=jumps,
                           unresolved_touches=len(cuts)))
    pairs = []
    for a, c in itertools.combinations(range(K), 2):
        both = [(p["y_pixel"], q["y_pixel"]) for p, q in zip(tracks[a]["path"], tracks[c]["path"])
                if p["y_pixel"] is not None and q["y_pixel"] is not None]
        d = np.array([p - q for p, q in both])
        signs = np.sign(d[np.abs(d) > near]) if len(d) else d
        pairs.append(dict(curves=[a, c], common_columns=len(d),
                          min_inter_curve_distance_px=round(float(np.abs(d).min()), 3) if len(d) else None,
                          coincident_column_ratio=round(float(np.mean(np.abs(d) <= 1.5)), 4) if len(d) else 0.0,
                          crossings=int(np.count_nonzero(np.diff(signs))) if len(signs) > 1 else 0))
    return dict(route="joint_continuity", tracks=tracks, pairs=pairs, events=events, stroke_width_px=round(stroke, 3),
                parameters=dict(threshold=threshold, edge_margin=edge_margin, smoothness=smoothness, momentum=momentum,
                                gap_penalty=gap_penalty, max_step=max_step, share_penalty=share_penalty, jump_penalty=jump_penalty,
                                near_px=near, seed_tolerance=tol, seeds=[[list(p) for p in s] for s in seeds]))


def _spans(mask, join):
    """(start, end) of True runs, merging runs separated by fewer than `join` columns."""
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    breaks = np.flatnonzero(np.diff(idx) > join)
    return list(zip(idx[np.r_[0, breaks + 1]], idx[np.r_[breaks, len(idx) - 1]]))


def _continuation(ya, yb, s, e, w):
    """Mean px misfit of entry lines extended to the exits: (kept identities, swapped).

    None when either curve lacks three points on either side: then only a seed
    can decide which exit belongs to which entry.
    """
    def line(y, lo, hi):
        idx = np.arange(max(0, lo), min(len(y), hi)); ok = ~np.isnan(y[idx])
        return np.polyfit(idx[ok], y[idx][ok], 1) if ok.sum() >= 3 else None
    ins = [line(y, s - w, s) for y in (ya, yb)]
    outs = [line(y, e + 1, e + 1 + w) for y in (ya, yb)]
    if any(f is None for f in ins + outs):
        return None, None
    xin, xout = np.arange(s - w, s), np.arange(e + 1, e + 1 + w)
    def misfit(f, g):  # entry f against exit g, both ways
        return float(np.mean(np.abs(np.polyval(f, xout) - np.polyval(g, xout))) + np.mean(np.abs(np.polyval(g, xin) - np.polyval(f, xin)))) / 2
    keep = misfit(ins[0], outs[0]) + misfit(ins[1], outs[1])
    swap = misfit(ins[0], outs[1]) + misfit(ins[1], outs[0])
    return round(keep, 3), round(swap, 3)
