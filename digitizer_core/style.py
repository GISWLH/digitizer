"""Line-style evidence: solid, dashed and dotted strokes of one colour.

Black-and-white figures separate series by dash pattern alone, so colour gives
every curve the same evidence and continuity cannot decide identity where two
curves meet at a vertex. Connected ink pieces carry the pattern. A piece's
elongation length² / area (length = longer bounding-box side) is ~1.3 for a
round dot, about length/width for a dash and hundreds for a solid curve, with
no stroke-width estimate needed. Each style's evidence keeps only pieces of its
own class. Where curves touch, pieces merge and take the longer class; the
joint tracker reports such spans as ambiguous rather than reassigning them.
"""
import cv2
import numpy as np

STYLES = ("solid", "dashed", "dotted")
# Elongation ranges; the overlaps keep merged dots and broken solid strokes.
CLASSES = dict(dotted=(0.0, 2.4), dashed=(2.2, 30.0), solid=(20.0, np.inf))


def elongation(ink):
    """Per-pixel length² / area of the 8-connected piece it belongs to."""
    n, labels, stats, _ = cv2.connectedComponentsWithStats(ink.astype(np.uint8), connectivity=8)
    length = np.maximum(stats[:, cv2.CC_STAT_WIDTH], stats[:, cv2.CC_STAT_HEIGHT]).astype(float)
    value = length ** 2 / np.maximum(stats[:, cv2.CC_STAT_AREA], 1)
    value[0] = 0
    return value[labels]


def style_evidence(score, bounds, style, *, threshold=.30, classes=None):
    """score restricted to ink pieces of one style; returns (evidence, info)."""
    if style not in STYLES:
        raise ValueError(f"style must be one of {STYLES}.")
    lo, hi = dict(CLASSES, **(classes or {}))[style]
    l, t, r, b = bounds
    ink = np.zeros(score.shape, bool)
    ink[t:b+1, l:r+1] = score[t:b+1, l:r+1] >= threshold
    e = elongation(ink)
    keep = ink & (e > lo) & (e <= hi)
    out = np.where(keep, score, 0).astype(np.float32)
    return out, dict(style=style, elongation_range=[lo, None if np.isinf(hi) else hi],
                     kept_pixels=int(keep.sum()), ink_pixels=int(ink.sum()))
