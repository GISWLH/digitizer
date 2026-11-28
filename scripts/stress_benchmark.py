"""Stress benchmark: synthetic figures x degradations x engine configurations.

Each matplotlib figure has exact truth and calibration from its transforms (a
perfect reviewer), so failures isolate the extractor rather than calibration
clicks. Degradations (blur, JPEG, low resolution, noise, rotation, print colour
shift, a combined scan) transform the calibration a reviewer would click.
Scoring follows references/benchmark.md: 401 samples within 1% of the y range
with missing = miss, or one-to-one F1 at 1% for scatter. Columns where the
series is covered by another artist are excluded and reported as hidden.

    python scripts/stress_benchmark.py --seeds 3 4 --out runs/stress

Synthetic and development-tuned on seeds 1-2. Not a real-paper accuracy claim.
"""
import argparse, json, sys, time, traceback, os
from pathlib import Path
from multiprocessing import Pool
import numpy as np
from PIL import Image
from scipy.optimize import linear_sum_assignment

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(Path(__file__).parent))
from stress_figures import scenario, degrade, DEGRADATIONS, SCENARIOS
from digitizer_core.masks import sha256
from digitizer_core._thu.raster_digitizer_core import AxisCalibration

OUT = REPO / "runs" / "stress"


def baseline(cfg_path, out, meta):
    """Reviewed config as a reviewer writes it today: RGB colour, [pixel, value] anchors."""
    from digitizer_core.engine import run
    return run(cfg_path, out)[0]


def robust(cfg_path, out, meta):
    """Unmixed colour, frame anchors, per-point audit; daily vertex fit where declared."""
    from digitizer_core.engine import run
    cfg = json.loads(Path(cfg_path).read_text())
    cfg.update(colour_model="unmix", audit_policy="per_point", image="../input.png")
    cfg["axes"]["x"]["anchors"] = meta["x_anchors3"]; cfg["axes"]["y"]["anchors"] = meta["y_anchors3"]
    if meta["name"] == "dense_daily":
        for s in cfg["series"]:
            s["parameters"] = dict(vertex_step=1, vertex_grid="endpoints")
    out.mkdir(parents=True, exist_ok=True); (out / "config.json").write_text(json.dumps(cfg))
    return run(out / "config.json", out)[0]


METHODS = dict(baseline=baseline, robust=robust)


def write_case(folder, img, meta):
    folder.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(folder / "input.png")
    lscale = "log10" if meta["yscale"] == "log" else "linear"
    excl = []
    if meta.get("legend_box"):
        W, H = img.shape[1], img.shape[0]; l, t, r, b = meta["legend_box"]
        excl.append(dict(type="rectangle", bounds=[max(0, l), max(0, t), min(W - 1, r), min(H - 1, b)], verified=True, reason="legend"))
    cfg = dict(schema_version=1, image="input.png", image_sha256=sha256(folder / "input.png"), image_size=[img.shape[1], img.shape[0]],
               reviewed=True, review_note="stress synthetic: exact transform calibration", kind=meta["kind"], plot_bounds=meta["bounds"],
               axes={"x": {"anchors": meta["x_anchors"], "scale": "linear"}, "y": {"anchors": meta["y_anchors"], "scale": lscale}},
               series=[dict(name=s["name"], color=s["color"], **({"marker": s["marker"]} if meta["kind"] == "scatter" else {})) for s in meta["series"]],
               exclusions=excl)
    (folder / "config.json").write_text(json.dumps(cfg))
    return folder / "config.json", cfg


def score_line(meta, cfg, rows, truth, vis):
    xa = AxisCalibration.fit(cfg["axes"]["x"]["anchors"], scale="linear")
    ya_scale = cfg["axes"]["y"]["scale"]
    ylo, yhi = meta["ylim"]
    yr = (np.log10(yhi) - np.log10(ylo)) if ya_scale == "log10" else (yhi - ylo)
    out = []
    for s in meta["series"]:
        t = truth[s["name"]]; m = vis[s["name"]]
        grid = np.linspace(max(t[:, 0].min(), meta["xlim"][0]), min(t[:, 0].max(), meta["xlim"][1]), 401)
        if s.get("step"):
            idx = np.clip(np.searchsorted(t[:, 0], grid, side="right") - 1, 0, len(t) - 1); target = t[idx, 1]
            near = np.min(np.abs(grid[:, None] - t[:, 0]), axis=1) / np.ptp(meta["xlim"]) * (meta["bounds"][2] - meta["bounds"][0]) < 2
            target = np.where(near, np.nan, target)
        else:
            target = np.interp(grid, t[:, 0], t[:, 1])
        cols = np.rint([xa.pixel_at_value(v) for v in grid]).astype(int)
        l, tp, r, b = cfg["plot_bounds"]
        visible = np.array([0 <= c < m.shape[1] and m[max(0, tp - 3):b + 4, max(0, c - 2):c + 3].any() for c in cols]) & np.isfinite(target)
        vrows = [row for row in rows if row["series"] == s["name"] and str(row["status"]).startswith("vertex")]
        vertex_acc = None
        if vrows:
            vx = np.array([row["x"] for row in vrows]); vy = np.array([np.nan if row["y"] is None else row["y"] for row in vrows])
            tv = np.interp(vx, t[:, 0], t[:, 1]); vc = np.rint([xa.pixel_at_value(v) for v in vx]).astype(int)
            vvis = np.array([m[max(0, cfg["plot_bounds"][1] - 3):cfg["plot_bounds"][3] + 4, max(0, c - 1):c + 2].any() for c in vc])
            vertex_acc = float(((np.abs(vy - tv) / yr <= .01) & vvis).sum() / max(vvis.sum(), 1))
            # Polyline evaluation only inside one sampling interval between two fitted vertices.
            k = np.searchsorted(vx, grid, side="right") - 1
            ok = (k >= 0) & (k < len(vx) - 1)
            kk = np.clip(k, 0, len(vx) - 2)
            f = (grid - vx[kk]) / (vx[kk + 1] - vx[kk])
            poly = vy[kk] * (1 - f) + vy[kk + 1] * f
            pred_v = np.where(ok, poly, np.nan)
        # Match each sample to the nearest emitted x within half a pixel: method-agnostic.
        recs = sorted((row["x"], row["y"]) for row in rows if row["series"] == s["name"] and row["y"] is not None
                      and row["status"] not in {"candidate_not_authorized", "low_confidence"})
        rx = np.array([q[0] for q in recs]); ry = np.array([q[1] for q in recs])
        half = 0.5 * abs(xa.value_at_pixel(1) - xa.value_at_pixel(0)) + 1e-9
        pred = np.full(len(grid), np.nan)
        if len(rx):
            j = np.clip(np.searchsorted(rx, grid), 1, len(rx) - 1) if len(rx) > 1 else np.zeros(len(grid), int)
            jj = np.where(np.abs(rx[j - 1 if len(rx) > 1 else j] - grid) < np.abs(rx[j] - grid), j - 1, j) if len(rx) > 1 else j
            ok = np.abs(rx[jj] - grid) <= half
            pred[ok] = ry[jj[ok]]
        if vrows:
            pred = pred_v
        if ya_scale == "log10":
            with np.errstate(all="ignore"):
                err = np.abs(np.log10(pred) - np.log10(target)) / yr
        else:
            err = np.abs(pred - target) / yr
        present = np.isfinite(pred)
        hits = visible & present & (err <= 0.01)
        out.append(dict(series=s["name"], expected=int(visible.sum()), hits=int(hits.sum()),
                        coverage=float((visible & present).sum() / max(visible.sum(), 1)),
                        acc=float(hits.sum() / max(visible.sum(), 1)),
                        nmae=float(np.nanmean(np.where(visible & present, err, np.nan))) if (visible & present).any() else None,
                        hidden_emitted=int((~visible & present & np.isfinite(target)).sum()),
                        gross=int((visible & present & (err > 0.05)).sum()), vertex_acc=vertex_acc))
    return out


def score_scatter(meta, rows, truth, gated=True):
    out = []
    xlo, xhi = meta["xlim"]; ylo, yhi = meta["ylim"]
    for s in meta["series"]:
        t = truth[s["name"]]
        p = np.array([[r["x"], r["y"]] for r in rows if r["series"] == s["name"] and r["y"] is not None
                      and (not gated or r["status"] not in {"candidate_not_authorized", "low_confidence"})], float).reshape(-1, 2)
        nt = (t - [xlo, ylo]) / [xhi - xlo, yhi - ylo]; npd = (p - [xlo, ylo]) / [xhi - xlo, yhi - ylo]
        matched = 0
        if len(p):
            d = np.linalg.norm(nt[:, None] - npd[None], axis=2)
            i, j = linear_sum_assignment(np.where(d <= .01, d, 1000 + d)); matched = int((d[i, j] <= .01).sum())
        out.append(dict(series=s["name"], expected=len(t), extracted=len(p), hits=matched,
                        acc=2 * matched / max(len(t) + len(p), 1), recall=matched / max(len(t), 1), precision=matched / max(len(p), 1)))
    return out


def task(args):
    scen, seed, methods, degs, out = args
    global OUT
    OUT = out
    try:
        img, meta, truth, masks = scenario(scen, seed)
    except Exception:
        return [dict(scenario=scen, seed=seed, error=traceback.format_exc())]
    # Visible-stroke masks: isolated render AND composite still shows that colour.
    vis0 = {}
    for s in meta["series"]:
        c = np.array([int(s["color"][i:i + 2], 16) for i in (1, 3, 5)])
        vis0[s["name"]] = masks[s["name"]] & (np.linalg.norm(img.astype(float) - c, axis=2) < 70)
    results = []
    for dname in degs:
        dimg, dmeta, dvis = degrade(img, meta, vis0, DEGRADATIONS[dname], seed=seed)
        folder = OUT / "cases" / f"{scen}_{seed}_{dname}"
        cfg_path, cfg = write_case(folder, dimg, dmeta)
        for mname in methods:
            t0 = time.time()
            try:
                rows = METHODS[mname](cfg_path, folder / mname, dmeta)
                sc = score_line(dmeta, cfg, rows, truth, dvis) if meta["kind"] == "line" else score_scatter(dmeta, rows, truth)
                acc = float(np.mean([s["acc"] for s in sc]))
                if meta["kind"] == "scatter":
                    ung = score_scatter(dmeta, rows, truth, gated=False)
                    for a_, b_ in zip(sc, ung): a_["acc_ungated"] = b_["acc"]
                results.append(dict(scenario=scen, seed=seed, degradation=dname, method=mname, kind=meta["kind"], acc=acc,
                                    series=sc, seconds=time.time() - t0))
            except Exception:
                results.append(dict(scenario=scen, seed=seed, degradation=dname, method=mname, error=traceback.format_exc()[-1500:]))
    return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--scenarios", nargs="*", default=SCENARIOS); p.add_argument("--degradations", nargs="*", default=list(DEGRADATIONS))
    p.add_argument("--seeds", type=int, nargs="*", default=[3, 4]); p.add_argument("--methods", nargs="*", default=list(METHODS), choices=list(METHODS))
    p.add_argument("--jobs", type=int, default=os.cpu_count() or 4); p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args()
    jobs = [(s, seed, a.methods, a.degradations, a.out) for s in a.scenarios for seed in a.seeds]
    allres = []
    with Pool(a.jobs) as pool:
        for res in pool.imap_unordered(task, jobs):
            allres.extend(res)
            for r in res:
                print(r.get("scenario"), r.get("seed"), r.get("degradation"), r.get("method"),
                      f"{100*r['acc']:.1f}" if "acc" in r else "ERROR " + r.get("error", "")[-300:], flush=True)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "results.json").write_text(json.dumps(allres, indent=1))
    summary(allres, a.methods)


def summary(results, methods):
    """Mean accuracy per scenario x degradation, then per degradation and overall."""
    degs = [d for d in DEGRADATIONS if any(r.get("degradation") == d for r in results)]
    for m in methods:
        rows = [r for r in results if r.get("method") == m and "acc" in r]
        print(f"\n== {m}: mean accuracy %")
        print(f"{'':15s}" + "".join(f"{d[:8]:>9s}" for d in degs) + f"{'MEAN':>8s}")
        for s in SCENARIOS:
            vals = [np.mean([r["acc"] for r in rows if r["scenario"] == s and r["degradation"] == d] or [np.nan]) for d in degs]
            if not np.all(np.isnan(vals)):
                print(f"{s:15s}" + "".join(f"{100*v:9.1f}" for v in vals) + f"{100*np.nanmean(vals):8.1f}")
        print(f"overall {100*np.mean([r['acc'] for r in rows]):.2f}%; >=90%: {sum(r['acc'] >= .9 for r in rows)}/{len(rows)}")


if __name__ == "__main__":
    main()
