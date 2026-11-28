"""Background-aware colour evidence: anti-aliasing, blur, JPEG and print shifts.

A stroke pixel is modelled as a blend p = bg + alpha * (c - bg) of the paper
colour bg and the series colour c. Alpha is the visible ink coverage; the
residual off the bg->c segment measures how badly the blend explains p. Blurred,
thin or compressed strokes keep a small residual while their alpha falls, so they
remain evidence where a fixed RGB radius rejects them. Declared series compete:
a pixel better explained by another series is never target evidence.

Nothing here edits the source. Derived score maps and the refined colour are
reported so the reviewer can inspect what was accepted.
"""
import numpy as np


def hex_rgb(colour):
    value = colour.strip().lstrip("#")
    return np.array([int(value[i:i+2], 16) for i in (0, 2, 4)], dtype=float)


def rgb_hex(rgb):
    return "#" + "".join(f"{int(round(min(255, max(0, v)))):02x}" for v in rgb)


def paper_colour(rgb, bounds):
    """Median of the bright majority inside the plot: the local paper tint."""
    l, t, r, b = bounds
    roi = rgb[t:b+1, l:r+1].reshape(-1, 3).astype(float)
    lum = roi.mean(axis=1)
    return np.median(roi[lum >= np.percentile(lum, 50)], axis=0)


def unmix(rgb, colour, bg):
    """Return (alpha, explain_error) of each pixel as a bg->colour blend.

    explain_error is the perpendicular residual plus any alpha overshoot outside
    [0, 1], both in RGB units, so a darker ink or a different hue cannot pass.
    """
    d = np.asarray(colour, float) - bg
    n = float(np.linalg.norm(d))
    if n < 1:
        raise ValueError("Series colour is indistinguishable from the paper colour.")
    v = rgb.astype(np.float32) - bg.astype(np.float32)
    alpha = v @ (d / n**2).astype(np.float32)
    residual = np.linalg.norm(v - alpha[..., None] * d.astype(np.float32), axis=2)
    overshoot = (np.maximum(alpha - 1, 0) + np.maximum(-alpha, 0)) * n
    return alpha, residual + overshoot, n


def refine_colour(rgb, colour, bg, roi, competitors=(), angles=(12.0, 20.0, 28.0), min_pixels=25):
    """Snap a nominal (legend-typed) colour to the observed stroke cores.

    Candidates point from paper towards the nominal colour within an angle and
    are closer in angle to it than to any other declared series. The angle widens
    until the candidate count stops growing, so a cluster just outside it (print
    desaturation shifts ink ~13 deg) is not represented by its anti-aliased rim.
    The strongest tenth (stroke cores, not edges or translucent bands) gives the
    median ink. Returns (refined_rgb, evidence dict); nominal kept on failure.
    """
    d = np.asarray(colour, float) - bg
    v = rgb[roi].astype(float) - bg
    norm = np.linalg.norm(v, axis=1) + 1e-6
    cos = (v @ d) / (norm * np.linalg.norm(d))
    base = (norm >= .45 * np.linalg.norm(d)) & (norm <= 1.8 * np.linalg.norm(d))
    for other in competitors:
        od = np.asarray(other, float) - bg
        base &= cos >= (v @ od) / (norm * np.linalg.norm(od))
    # Axes, ticks, text and gridlines are neutral ink in every figure. An angle
    # test cannot separate them from print-desaturated colour (both drift toward
    # grey), but chroma can: neutral ink has none, printed ink keeps about half.
    base &= np.ptp(rgb[roi].astype(float), axis=1) >= .25 * np.ptp(np.asarray(colour, float))
    counts = [int((base & (cos >= np.cos(np.radians(a)))).sum()) for a in angles]
    chosen = None
    for i, (angle, count) in enumerate(zip(angles, counts)):
        if count >= min_pixels and (i + 1 == len(angles) or counts[i + 1] < 1.5 * count):
            chosen = angle
            break
    if chosen is None:
        return np.asarray(colour, float), dict(status="nominal_kept", candidates=counts)
    keep = base & (cos >= np.cos(np.radians(chosen)))
    strength = norm[keep]
    cores = v[keep][strength >= np.percentile(strength, 90)]
    refined = bg + np.median(cores, axis=0)
    if np.linalg.norm(refined - bg) < .6 * np.linalg.norm(d):
        # No solid core (heavy blur, hairline): unmixing already models the faded
        # ink as low alpha, while snapping to faint crossings would mislabel it.
        return np.asarray(colour, float), dict(status="nominal_kept_no_solid_core", candidates_by_angle=counts,
                                               weak_refinement=rgb_hex(refined))
    return np.clip(refined, 0, 255), dict(status="refined", candidates=int(keep.sum()), candidates_by_angle=counts,
                                          core_pixels=len(cores), max_angle_deg=chosen, nominal=rgb_hex(colour), refined=rgb_hex(refined))


def score_map(rgb, colour, bounds, *, competitors=(), exclusion=None, refine=True, residual_sigma=None,
              competition_margin=0.0, bg=None):
    """Soft target evidence in [0, 1] = alpha * residual likelihood, with competition.

    Each pixel belongs to the declared series that explains it best (margin 0).
    A positive margin also keeps pixels another series explains slightly better,
    which helps heavily overlapping series but admits more hidden-span captures.
    """
    rgb = np.asarray(rgb)
    bg = paper_colour(rgb, bounds) if bg is None else np.asarray(bg, float)
    l, t, r, b = bounds
    roi = np.zeros(rgb.shape[:2], bool); roi[t:b+1, l:r+1] = True
    if exclusion is not None:
        roi &= ~exclusion
    # Refinement never samples the frame: spines sit on the inclusive bounds.
    inner = np.zeros_like(roi); inner[t+3:b-2, l+3:r-2] = True
    target = hex_rgb(colour) if isinstance(colour, str) else np.asarray(colour, float)
    others = [hex_rgb(c) if isinstance(c, str) else np.asarray(c, float) for c in competitors]
    evidence = dict(paper=rgb_hex(bg), nominal=rgb_hex(target))
    if refine:
        target, info = refine_colour(rgb, target, bg, roi & inner, others)
        evidence["refinement"] = info
        others = [refine_colour(rgb, o, bg, roi & inner, [target] + [p for p in others if p is not o])[0] for o in others]
    alpha, error, n = unmix(rgb, target, bg)
    sigma = residual_sigma if residual_sigma is not None else 8 + .10 * n
    score = np.clip(alpha, 0, 1) * np.exp(-.5 * np.square(error / sigma))
    lost = np.zeros(score.shape, bool)
    for other in others:
        _, other_error, _ = unmix(rgb, other, bg)
        lost |= other_error + competition_margin < error
    # Axes, ticks, gridlines and text lie on the paper->black line. For a chromatic
    # target, ink that black explains better is never evidence; printed colour
    # keeps its hue residual off that line, so it still wins.
    neutral = np.zeros(score.shape, bool)
    if np.ptp(hex_rgb(colour) if isinstance(colour, str) else np.asarray(colour, float)) >= 40:
        _, neutral_error, _ = unmix(rgb, np.zeros(3), bg)
        neutral = neutral_error + competition_margin < error
    score[lost | neutral] = 0
    score[~roi] = 0
    evidence.update(colour=rgb_hex(target), residual_sigma=round(float(sigma), 3),
                    competitor_rejected_pixels=int((lost & roi).sum()), neutral_rejected_pixels=int((neutral & roi & ~lost).sum()))
    return score.astype(np.float32), evidence


def normalised_image(score, colour):
    """Re-express evidence as a clean white/target image for colour-mask routes.

    RGB distance to the target becomes (1 - score) * |white - target|, so the
    unchanged THU marker routes threshold evidence rather than raw pixels.
    """
    target = hex_rgb(colour)
    white = np.array([255., 255., 255.])
    out = white + score[..., None] * (target - white)
    return np.clip(np.rint(out), 0, 255).astype(np.uint8)


def score_tolerance(colour, score_threshold):
    """RGB tolerance in a normalised image equivalent to a score threshold."""
    return float((1 - score_threshold) * np.linalg.norm(np.array([255., 255., 255.]) - hex_rgb(colour)))
