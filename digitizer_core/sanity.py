"""Tracking plausibility: is the traced path the curve that was asked for?

Calibration R² says the axes map correctly, nothing about which ink was
followed. A trace can have R² = 1.0 and still sit on the wrong curve, on two
curves alternately, or on text. These checks turn that into a refusal:

- coverage: share of plot columns with a value (a wrong colour sees little);
- span_coverage: the same between the first and last value, so a curve drawn
  over part of the axis passes while scattered fragments fail;
- candidates_per_column_median: separate runs per column (clutter, hatching);
- ambiguous_column_ratio: columns where another run or curve was as plausible;
- coincident_column_ratio: columns where two declared curves share one y;
- reference: caller-supplied aggregates (a table's monthly means) reproduced.

Limits are defaults for literature figures, not universal truths; any change is
recorded with the result.
"""
import numpy as np

LIMITS = dict(min_coverage=.25, min_span_coverage=.5, max_candidates_median=3.0, max_ambiguous_ratio=.15, max_coincident_ratio=.15,
              reference_tolerance=.15)


def coincidence(path_a, path_b, px=1.5):
    """(coincident ratio, min distance) over columns where both paths have y."""
    a = {int(p["x_pixel"]): p["y_pixel"] for p in path_a if p.get("y_pixel") is not None}
    d = np.array([a[int(p["x_pixel"])] - p["y_pixel"] for p in path_b
                  if p.get("y_pixel") is not None and int(p["x_pixel"]) in a])
    if not len(d):
        return 0.0, None
    return round(float(np.mean(np.abs(d) <= px)), 4), round(float(np.abs(d).min()), 3)


def span_coverage(path):
    xs = [i for i, p in enumerate(path) if p.get("y_pixel") is not None]
    return round(len(xs) / (xs[-1] - xs[0] + 1), 4) if xs else 0.0


def reference_check(groups, references, tolerance, aggregate="mean"):
    """Compare extracted aggregates with reference values, key by key.

    groups: {key: [values]} from the extraction; references: {key: value}.
    Relative error uses max(|reference|, 1e-9); a key with no values fails.
    """
    rows = []
    for key, ref in references.items():
        values = groups.get(key, [])
        got = (float(np.sum(values)) if aggregate == "sum" else float(np.mean(values))) if values else None
        err = None if got is None else abs(got - ref) / max(abs(ref), 1e-9)
        rows.append(dict(key=key, reference=ref, extracted=None if got is None else round(got, 6), n=len(values),
                         relative_error=None if err is None else round(err, 4), ok=err is not None and err <= tolerance))
    return rows


def trace_sanity(trace, *, others=(), reference=None, limits=None):
    """Checks for one traced series.

    trace: a THU column trace (with `diagnostics`) or a joint track
    (`coverage`, `ambiguous_column_ratio`). others: [(name, path)] of the other
    curves traced on the same figure. reference: output of reference_check.
    """
    lim = dict(LIMITS, **(limits or {}))
    diag = trace.get("diagnostics", {})
    checks = [dict(name="coverage", value=trace.get("coverage", 0.0), limit=lim["min_coverage"],
                   ok=trace.get("coverage", 0.0) >= lim["min_coverage"])]
    span = span_coverage(trace["path"])
    checks.append(dict(name="span_coverage", value=span, limit=lim["min_span_coverage"], ok=span >= lim["min_span_coverage"]))
    if "candidates_per_column_median" in diag:
        v = diag["candidates_per_column_median"]
        checks.append(dict(name="candidates_per_column_median", value=v, limit=lim["max_candidates_median"],
                           ok=v <= lim["max_candidates_median"]))
    amb = trace.get("ambiguous_column_ratio", diag.get("ambiguous_column_ratio"))
    if amb is not None:
        checks.append(dict(name="ambiguous_column_ratio", value=amb, limit=lim["max_ambiguous_ratio"],
                           ok=amb <= lim["max_ambiguous_ratio"]))
    for name, path in others:
        ratio, nearest = coincidence(trace["path"], path)
        checks.append(dict(name="coincident_column_ratio", other=name, value=ratio, min_inter_curve_distance_px=nearest,
                           limit=lim["max_coincident_ratio"], ok=ratio <= lim["max_coincident_ratio"]))
    if reference:
        bad = [r for r in reference if not r["ok"]]
        checks.append(dict(name="reference_check", value=len(reference) - len(bad), of=len(reference),
                           limit=lim["reference_tolerance"], rows=reference, ok=not bad))
    for c in checks:
        c["ok"] = bool(c["ok"])
    failed = [c["name"] for c in checks if not c["ok"]]
    return dict(ok=not failed, failed=failed, checks=checks, limits=lim)
