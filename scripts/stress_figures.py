"""Synthetic stress figures with exact truth, calibration and per-series visibility.

Every scenario renders with matplotlib at a fixed axes position so plot bounds and
tick anchors come from matplotlib transforms (a perfect reviewer). Degradations
then transform the image *and* the calibration a human would click on it.
"""
from pathlib import Path
import io, json, math, hashlib
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import to_hex, to_rgb
from PIL import Image, ImageFilter, ImageEnhance

W_IN, H_IN, DPI = 8.0, 5.0, 120
AX_POS = [0.10, 0.12, 0.86, 0.80]


def _fig():
    fig = plt.figure(figsize=(W_IN, H_IN), dpi=DPI, facecolor="white")
    ax = fig.add_axes(AX_POS)
    return fig, ax


def _render(fig):
    buf = io.BytesIO(); fig.savefig(buf, format="png", dpi=DPI, facecolor="white"); buf.seek(0)
    return np.asarray(Image.open(buf).convert("RGB")).copy()


def _calib(fig, ax, xscale, yscale):
    fig.canvas.draw()
    H = fig.bbox.height
    bb = ax.get_window_extent()
    bounds = [int(round(bb.x0)), int(round(H - bb.y1)), int(round(bb.x1)), int(round(H - bb.y0))]
    xt = [t for t in ax.get_xticks() if ax.get_xlim()[0] <= t <= ax.get_xlim()[1]]
    yt = [t for t in ax.get_yticks() if min(ax.get_ylim()) <= t <= max(ax.get_ylim())]
    y0 = ax.get_ylim()[0]; x0 = ax.get_xlim()[0]
    xa = [[float(ax.transData.transform((v, y0 if yscale == "linear" else ax.get_ylim()[0]))[0]), float(v)] for v in xt]
    ya = [[float(H - ax.transData.transform((x0, v))[1]), float(v)] for v in yt]
    # Pixel centre convention: matplotlib display coords are pixel edges; image index = coord - 0.5
    xa = [[p - 0.5, v] for p, v in xa]; ya = [[p - 0.5, v] for p, v in ya]
    return bounds, xa, ya


def _isolate(fig, ax, keep):
    """Render only `keep` artists (for per-series stroke masks)."""
    saved = []
    for a in ax.get_children():
        if a is ax.patch: continue
        saved.append((a, a.get_visible())); a.set_visible(a in keep)
    img = _render(fig)
    for a, v in saved: a.set_visible(v)
    return img


PALETTE = ["#1f77b4", "#d62728", "#2ca02c", "#ff7f0e", "#9467bd", "#8c564b"]


def scenario(name, seed):
    rng = np.random.default_rng(seed)
    fig, ax = _fig()
    series = []  # dict(name,color,x,y,artist,kind,marker)
    kind = "line"; xscale = yscale = "linear"; legend = False; extra = {}
    x = np.linspace(0, 100, 600)

    def add(nm, xx, yy, color, **kw):
        art, = ax.plot(xx, yy, color=color, label=nm, **{"lw": 1.5, **kw})
        series.append(dict(name=nm, color=to_hex(color), x=np.asarray(xx, float), y=np.asarray(yy, float), artists=[art],
                           step=kw.get("drawstyle") == "steps-post"))
        return art

    if name == "smooth":
        add("a", x, 50 + 30 * np.sin(x / 12 + rng.uniform(0, 6)) + 0.1 * x, PALETTE[0])
    elif name == "multi4":
        for i in range(4):
            add(f"s{i}", x, 50 + 25 * np.sin(x / (8 + 4 * i) + rng.uniform(0, 6)) + rng.normal(0, 1, 1), PALETTE[i])
        legend = True
    elif name == "grid_legend":
        for i in range(2):
            add(f"s{i}", x, 40 + 20 * i + 15 * np.cos(x / 10 + rng.uniform(0, 6)), PALETTE[i])
        ax.grid(True, color="#bbbbbb", lw=0.8); legend = True
    elif name == "dense_daily":
        d = np.arange(365.0)
        base = 100 * np.sin(2 * np.pi * d / 365)
        for i, c in enumerate(["#ff0000", "#0000bf"]):
            y = base + np.cumsum(rng.normal(0, 25, 365)) * 0.3 + rng.normal(0, 60, 365)
            add(f"s{i}", d, y, c, lw=1.6)
        ax.axhline(0, color="black", lw=1)
        x = d
    elif name == "markers_line":
        xx = np.linspace(0, 100, 25)
        add("a", xx, 50 + 30 * np.sin(xx / 15 + rng.uniform(0, 6)), PALETTE[0], marker="o", ms=6)
    elif name == "log_y":
        yscale = "log"
        for i in range(2):
            add(f"s{i}", x, 10 ** (3 - x / (35 + 15 * i)) * (1 + .2 * np.sin(x / 5)), PALETTE[i])
        ax.set_yscale("log")
    elif name == "dashed":
        add("solid", x, 50 + 20 * np.sin(x / 10), PALETTE[0])
        add("dash", x, 50 + 20 * np.cos(x / 13 + rng.uniform(0, 6)), PALETTE[1], ls="--")
    elif name == "similar_hue":
        add("blue", x, 50 + 20 * np.sin(x / 10 + rng.uniform(0, 6)), "#1f77b4")
        add("navy", x, 50 + 20 * np.cos(x / 14 + rng.uniform(0, 6)), "#0b2e59")
        add("sky", x, 50 + 15 * np.sin(x / 7 + rng.uniform(0, 6)), "#6baed6")
    elif name == "band":
        y = 50 + 20 * np.sin(x / 11 + rng.uniform(0, 6))
        art = add("a", x, y, PALETTE[0])
        ax.fill_between(x, y - 8, y + 8, color=PALETTE[0], alpha=0.25, lw=0)
    elif name == "black_zero":
        add("k", x, 10 * np.sin(x / 9 + rng.uniform(0, 6)) + 2, "#000000")
        ax.axhline(0, color="black", lw=1)
    elif name == "thin":
        for i in range(2):
            add(f"s{i}", x, 50 + 25 * np.sin(x / (9 + 5 * i) + rng.uniform(0, 6)), PALETTE[i], lw=0.6)
    elif name == "steep":
        add("a", x, 50 + 40 * np.sign(np.sin(x / 6 + rng.uniform(0, 6))) * np.abs(np.sin(x / 6)) ** 0.2, PALETTE[0])
    elif name == "step":
        xx = np.sort(rng.uniform(0, 100, 15)); xx[0] = 0; yy = rng.uniform(15, 85, 15)
        xx = np.append(xx, 100); yy = np.append(yy, yy[-1])
        add("a", xx, yy, PALETTE[0], drawstyle="steps-post")
    elif name.startswith("scatter"):
        kind = "scatter"
        n = 150 if name == "scatter_dense" else 45
        for i in range(2):
            px = rng.uniform(5, 95, n); py = rng.uniform(5, 95, n) if name != "scatter_dense" else 50 + rng.normal(0, 14, n) + 0.2 * px
            hollow = name == "scatter_hollow"
            art = ax.scatter(px, py, s=40, label=f"p{i}", facecolors="none" if hollow else PALETTE[i],
                             edgecolors=PALETTE[i], linewidths=1.5 if hollow else 0)
            arts = [art]
            if name == "scatter_err":
                eb = ax.errorbar(px, py, yerr=rng.uniform(1, 5, n), fmt="none", ecolor=PALETTE[i], lw=1)
                arts += list(eb.lines[2])
            series.append(dict(name=f"p{i}", color=PALETTE[i], x=px, y=py, artists=arts, marker="hollow" if hollow else "filled"))
        ax.set_xlim(0, 100); ax.set_ylim(0, 100) if name != "scatter_dense" else ax.set_ylim(0, 130)
    else:
        raise KeyError(name)

    if kind == "line":
        ax.set_xlim(x.min(), x.max())
        if yscale == "linear":
            lo = min(s["y"].min() for s in series); hi = max(s["y"].max() for s in series); pad = 0.08 * (hi - lo)
            ax.set_ylim(lo - pad, hi + pad)
    leg_box = None
    if legend:
        lg = ax.legend(loc="upper right", framealpha=1.0)
    ax.set_xlabel("x"); ax.set_ylabel("y")
    bounds, xa, ya = _calib(fig, ax, xscale, yscale)
    if legend:
        b = lg.get_window_extent(); H = fig.bbox.height
        leg_box = [int(math.floor(b.x0)) - 2, int(math.floor(H - b.y1)) - 2, int(math.ceil(b.x1)) + 2, int(math.ceil(H - b.y0)) + 2]
    img = _render(fig)
    masks = {}
    for s in series:
        iso = _isolate(fig, ax, set(s["artists"]))
        masks[s["name"]] = (np.abs(iso.astype(int) - 255).sum(axis=2) > 60)
    ylim = list(ax.get_ylim()); xlim = list(ax.get_xlim())
    plt.close(fig)
    meta = dict(name=name, seed=seed, kind=kind, xscale=xscale, yscale=yscale, bounds=bounds, x_anchors=xa, y_anchors=ya,
                xlim=xlim, ylim=ylim, legend_box=leg_box,
                series=[dict(name=s["name"], color=s["color"], marker=s.get("marker", "filled"), step=s.get("step", False)) for s in series])
    truth = {s["name"]: np.column_stack([s["x"], s["y"]]) for s in series}
    return img, meta, truth, masks


# ---------------------------------------------------------------- degradations
def _affine_points(pts, M):
    pts = np.asarray(pts, float)
    return pts @ M[:, :2].T + M[:, 2]


def degrade(img, meta, masks, spec, seed=0):
    """Return degraded image, transformed calibration (as a reviewer would click), and masks."""
    rng = np.random.default_rng(seed)
    im = Image.fromarray(img); meta = json.loads(json.dumps(meta))
    M = np.array([[1, 0, 0], [0, 1, 0]], float)
    for op, val in spec:
        if op == "scale":
            w, h = im.size; nw, nh = int(round(w * val)), int(round(h * val))
            im = im.resize((nw, nh), Image.LANCZOS)
            S = np.array([[nw / w, 0, (nw / w - 1) * 0.5], [0, nh / h, (nh / h - 1) * 0.5]])
            M = S @ np.vstack([M, [0, 0, 1]])
        elif op == "rotate":
            w, h = im.size; c = (w / 2, h / 2)
            im = im.rotate(val, resample=Image.BICUBIC, center=c, fillcolor="white")
            a = math.radians(val)  # PIL rotates counter-clockwise on screen
            R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
            T = np.column_stack([R, np.array(c) - R @ np.array(c)])
            M = T @ np.vstack([M, [0, 0, 1]])
        elif op == "blur":
            im = im.filter(ImageFilter.GaussianBlur(val))
        elif op == "jpeg":
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=int(val)); buf.seek(0); im = Image.open(buf).convert("RGB")
        elif op == "noise":
            a = np.asarray(im).astype(float) + rng.normal(0, val, (im.size[1], im.size[0], 3))
            im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        elif op == "print":  # desaturate + gamma + warm paper tint, like CMYK print + scan
            im = ImageEnhance.Color(im).enhance(val)
            a = np.asarray(im).astype(float) / 255
            a = a ** 1.15 * np.array([0.98, 0.96, 0.90]) + np.array([0.01, 0.01, 0.0])
            im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
        else:
            raise KeyError(op)
    # Transform calibration: tick anchors are clicked on the (transformed) axis lines.
    b = meta["bounds"]
    def tx(p): return _affine_points([p], M)[0]
    meta["x_anchors3"] = [[*map(float, tx([p, b[3]])), v] for p, v in meta["x_anchors"]]
    meta["y_anchors3"] = [[*map(float, tx([b[0], p])), v] for p, v in meta["y_anchors"]]
    meta["x_anchors"] = [[a[0], a[2]] for a in meta["x_anchors3"]]
    meta["y_anchors"] = [[a[1], a[2]] for a in meta["y_anchors3"]]
    corners = _affine_points([[b[0], b[1]], [b[2], b[1]], [b[0], b[3]], [b[2], b[3]]], M)
    # A reviewer draws the axis-aligned frame they see: use the mean of each side.
    meta["bounds"] = [int(round((corners[0, 0] + corners[2, 0]) / 2)), int(round((corners[0, 1] + corners[1, 1]) / 2)),
                      int(round((corners[1, 0] + corners[3, 0]) / 2)), int(round((corners[2, 1] + corners[3, 1]) / 2))]
    if meta.get("legend_box"):
        lb = meta["legend_box"]; c = _affine_points([[lb[0], lb[1]], [lb[2], lb[3]], [lb[0], lb[3]], [lb[2], lb[1]]], M)
        meta["legend_box"] = [int(math.floor(c[:, 0].min())) - 1, int(math.floor(c[:, 1].min())) - 1,
                              int(math.ceil(c[:, 0].max())) + 1, int(math.ceil(c[:, 1].max())) + 1]
    W, H = im.size
    out_masks = {k: np.asarray(Image.fromarray(m.astype(np.uint8) * 255).transform(
        (W, H), Image.AFFINE, data=tuple(np.linalg.inv(np.vstack([M, [0, 0, 1]]))[:2].ravel()), resample=Image.NEAREST)) > 0
        for k, m in masks.items()}
    meta["affine"] = M.tolist()
    return np.asarray(im), meta, out_masks


DEGRADATIONS = {
    "clean": [],
    "blur0.8": [("blur", 0.8)],
    "blur1.5": [("blur", 1.5)],
    "blur2.5": [("blur", 2.5)],
    "jpeg60": [("jpeg", 60)],
    "jpeg25": [("jpeg", 25)],
    "lowres50": [("scale", 0.5)],
    "lowres33": [("scale", 0.33)],
    "noise10": [("noise", 10)],
    "rot0.5": [("rotate", 0.5)],
    "rot1.5": [("rotate", 1.5)],
    "print": [("print", 0.6)],
    "scan": [("print", 0.75), ("rotate", 0.4), ("blur", 0.9), ("noise", 6), ("jpeg", 55)],
}
SCENARIOS = ["smooth", "multi4", "grid_legend", "dense_daily", "markers_line", "log_y", "dashed", "similar_hue",
             "band", "black_zero", "thin", "steep", "step", "scatter", "scatter_dense", "scatter_hollow", "scatter_err"]
