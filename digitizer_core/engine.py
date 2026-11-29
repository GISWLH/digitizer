"""THU engines with source-locked masks, gap preservation and shared evidence."""
from pathlib import Path
import csv
import json
import math
import shutil
import numpy as np
import cv2
from PIL import Image, ImageDraw
from .masks import read_config, region_mask, mask_overlay, sha256
from .calibration import calibration, separable_anchors
from .colour import score_map, normalised_image, score_tolerance
from . import vertex
from .joint import trace_joint
from .provenance import provenance
from .sanity import trace_sanity
from .style import style_evidence
from ._thu.raster_digitizer_core import AxisCalibration, trace_colour_path, colour_score, _as_rgb
from ._thu.candidate_digitize_scatter import extract_scatter_points
from ._thu.candidate_digitize_bar_chart import extract_bar_chart
from ._thu.candidate_digitize_heatmap import extract_heatmap


FIELDS = ["series", "x", "y", "x_pixel", "y_pixel", "status", "data_type", "extraction_error", "x_error", "source_file", "source_sha256", "source_doi", "figure_or_table", "unit", "category", "value_status", "interval_low", "interval_high", "bar_left_pixel", "bar_top_pixel", "bar_right_pixel", "bar_bottom_pixel", "start_value", "end_value"]


def save_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False)+"\n", encoding="utf-8")


def axes(config):
    result = []
    for name, anchors in zip(("x", "y"), separable_anchors(config)):
        c = config["axes"][name]
        pairs = np.asarray(anchors, dtype=float)
        if pairs.ndim != 2 or pairs.shape[1] != 2 or not np.isfinite(pairs).all():
            raise ValueError("Axis anchors must be finite [pixel, value] pairs.")
        result.append(AxisCalibration.fit(pairs, scale=c.get("scale", "linear")))
    return result


def hollow_points(rgb, mask, bounds, color, tolerance, min_radius=2, max_radius=18):
    """Measure complete visible ring interiors; no repair or invented centres.

    Child contours describe ring holes, so touching rings can still have separate
    centres. Ellipse/circularity evidence rejects labels and open arc fragments.
    """
    target = np.array([int(color[i:i+2], 16) for i in (1,3,5)])
    binary = (np.linalg.norm(rgb.astype(float)-target, axis=2) <= tolerance).astype(np.uint8)
    l,t,r,b = bounds
    roi = np.zeros(binary.shape, bool); roi[t:b+1,l:r+1] = True
    binary[~roi | mask] = 0
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    points = []
    if hierarchy is None:
        return points
    for contour, relation in zip(contours, hierarchy[0]):
        if relation[3] < 0 or len(contour) < 8:
            continue
        (x,y),(w,h),_ = cv2.fitEllipse(contour)
        perimeter = cv2.arcLength(contour,True); area = cv2.contourArea(contour)
        radius = (w+h)/4
        if not (min_radius <= radius <= max_radius and .65 <= w/h <= 1.54 and 4*math.pi*area/max(perimeter**2,1) > .55):
            continue
        # A masked hole cannot become an observation.
        x0,x1 = max(0,int(x-radius-2)), min(mask.shape[1],int(x+radius+3))
        y0,y1 = max(0,int(y-radius-2)), min(mask.shape[0],int(y+radius+3))
        if mask[y0:y1,x0:x1].any():
            continue
        points.append(dict(x_pixel=float(x), y_pixel=float(y), uncertainty_px=.75))
    return points


def isolated_points(rgb, mask, bounds, color, color_tolerance=36, min_diameter=4, max_diameter=18):
    """Measure isolated compact coloured cores separated by an outline.

    Useful for marker + same-colour curve composites: long curve components
    cannot qualify as isolated marks. Partial edge cores stay visibly flagged.
    This route cannot split fused markers; use THU distance peaks for those.
    """
    target=np.array([int(color[i:i+2],16) for i in (1,3,5)])
    foreground=np.linalg.norm(rgb.astype(float)-target,axis=2)<=color_tolerance
    l,t,r,b=bounds;roi=np.zeros(mask.shape,bool);roi[t:b+1,l:r+1]=True
    foreground[~roi|mask]=False
    _,labels,stats,centres=cv2.connectedComponentsWithStats(foreground.astype(np.uint8),8)
    points=[]
    for (x,y,w,h,area),(cx,cy) in zip(stats[1:],centres[1:]):
        if not (min_diameter<=w<=max_diameter and min_diameter<=h<=max_diameter and .5<=w/h<=2 and .5<=area/(w*h)<=.94):continue
        if mask[max(0,y-1):y+h+1,max(0,x-1):x+w+1].any():continue
        partial=(x<=l or x+w-1>=r or y<=t or y+h-1>=b or min(w,h)/max(w,h)<.75)
        points.append(dict(x_pixel=float(cx),y_pixel=float(cy),uncertainty_px=max(w,h)/4 if partial else .75,
                           status="partial_visible_marker" if partial else "visible"))
    return points


def hysteresis(trace, threshold, seed_score=None):
    """Weak evidence continues a stroke but cannot start one.

    After a hidden span the path would otherwise restart on faint chroma
    fringes of neighbouring series. The seed is relative to this stroke's own
    peaks, so a uniformly blurred line still seeds.
    """
    path, unseeded, start = trace["path"], 0, 0
    peaks = [p["peak_score"] for p in path if p["y_pixel"] is not None]
    if seed_score is None:
        seed_score = max(threshold + .05, .5 * float(np.median(peaks))) if peaks else 1.0
    trace["seed_score"] = seed_score
    for end in range(len(path) + 1):
        if end == len(path) or path[end]["y_pixel"] is None:
            run_ = path[start:end]
            if run_ and max(p["peak_score"] for p in run_) < seed_score:
                for p in run_:
                    p.update(y_pixel=None, status="weak_unseeded", uncertainty_px=None)
                unseeded += len(run_)
            start = end + 1
    trace["unseeded_columns"] = unseeded
    observed = sum(p["y_pixel"] is not None for p in path)
    trace["coverage"] = round(observed / max(1, len(path)), 4)
    return trace


def trace_line(rgb, color, bounds, mask, options=None, score=None):
    """THU column trace of one series with diagnostics; `score` is unmixed evidence.

    Shared by run() and by subproject helpers that write their own long tables,
    so both trace with the same defaults.
    """
    options = dict(options or {})
    # A long horizontal stroke can be valid scientific data.
    # Axes/grid lines need explicit geometry; occupancy is not proof.
    options.setdefault("suppress_horizontal", False)
    options.setdefault("min_chroma_fraction", .12)
    if score is not None:
        options.setdefault("score_threshold", .30)
        options["score_override"] = score
    seed_score = options.pop("seed_score", None)
    trace = trace_colour_path(rgb, target=color, plot_bounds=bounds, exclusion_bitmap=mask, **options)
    if score is not None:
        hysteresis(trace, options["score_threshold"], seed_score)
    return trace


def rgb_evidence(rgb, color, sigma=24.0, tolerance=48.0, min_chroma_fraction=.12):
    """The RGB-radius score trace_colour_path uses, for routes that need the map itself."""
    score, _ = colour_score(rgb, color, sigma=sigma, tolerance=tolerance)
    neutral = np.ptp(rgb.astype(float), axis=2) < float(np.ptp(_as_rgb(color))) * min_chroma_fraction
    score[neutral] = 0
    return score


def joint_traces(evidence, masks, bounds, seeds, options=None, unmixed=True):
    """Trace seeded curves together; returns {name: trace} with hysteresis on unmixed evidence."""
    names = list(evidence)
    options = dict(options or {})
    options.setdefault("threshold", .30)
    union = np.zeros(next(iter(masks.values())).shape, bool)
    for m in masks.values():
        union |= m
    scores = []
    for name in names:
        s = np.array(evidence[name], dtype=np.float32); s[masks[name]] = 0; scores.append(s)
    result = trace_joint(scores, bounds, [seeds[n] for n in names], exclusion=union, **options)
    traces = {}
    for name, track in zip(names, result["tracks"]):
        k = names.index(name)
        trace = dict(track, route="joint_continuity", stroke_width_px=result["stroke_width_px"],
                     pairs=[dict(p, curves=[names[i] for i in p["curves"]]) for p in result["pairs"] if k in p["curves"]],
                     touches=[dict(e, curves=[names[i] for i in e["curves"]]) for e in result["events"] if k in e["curves"]],
                     parameters=result["parameters"])
        if unmixed:
            hysteresis(trace, options["threshold"])
        traces[name] = trace
    return traces


def run(config_path, output_dir, *, ignore_exclusions=False):
    config_path, output_dir = Path(config_path), Path(output_dir)
    config, image_path = read_config(config_path)
    output_dir.mkdir(parents=True, exist_ok=True)
    source_name = 'source' + image_path.suffix.lower()
    if image_path.resolve() != (output_dir/source_name).resolve():
        shutil.copyfile(image_path, output_dir/source_name)
    image = Image.open(image_path).convert("RGB"); rgb = np.asarray(image)
    kind = config["kind"]
    if kind not in {"line", "scatter", "bar", "heatmap"}:
        raise ValueError("Supported kinds: line, scatter, bar, heatmap.")
    exclusions = [] if ignore_exclusions else config.get("exclusions", [])
    all_mask = region_mask(image.size, exclusions)
    mask_overlay(image, all_mask).save(output_dir/"legend-overlay.png")
    Image.fromarray(all_mask.astype(np.uint8)*255).save(output_dir/"exclusion-mask.png")
    image.save(output_dir/"original.png")
    records, details = [], {}
    if kind in {"line", "scatter"}:
        xaxis, yaxis = axes(config)
        cal = calibration(config)
        details["calibration"] = cal.report()
        x_anchors, y_anchors = separable_anchors(config)
        bounds = tuple(config["plot_bounds"])
        names = [s["name"] for s in config["series"]]
        if not names or len(names) != len(set(names)):
            raise ValueError("Provide unique, nonempty series names.")
        def series_score(other):
            """(score, mask) of another series, for a grid shared across series."""
            other_mask = region_mask(image.size, exclusions, other["name"])
            sc, _ = score_map(rgb, other["color"], bounds, competitors=[s["color"] for s in config["series"] if s["name"] != other["name"]],
                exclusion=other_mask | outside_frame, refine=other.get("parameters", {}).get("refine_colour", True))
            return sc, other_mask
        vertex_grids = {}
        # A rotated frame lets spines cross the axis-aligned bounds; outside the
        # frame is never evidence. Top/bottom shrink by the 3 px edge margin; curves
        # legitimately end on the left/right limits. Statuses still use the masks.
        outside_frame = np.zeros(rgb.shape[:2], bool)
        if hasattr(cal, "rectifier"):
            _, rect, back, _ = cal.rectifier(bounds)
            corners = [back(x, y) for x, y in ((rect[0], rect[1]+3), (rect[2], rect[1]+3), (rect[2], rect[3]-3), (rect[0], rect[3]-3))]
            frame = Image.new("1", image.size, 0); ImageDraw.Draw(frame).polygon([tuple(map(float, c)) for c in corners], fill=1)
            outside_frame = ~np.asarray(frame, dtype=bool)
        unmixed, joint = {}, {}
        if kind == "line" and config.get("split_by") == "continuity":
            # Curves colour cannot separate are traced together from reviewed seeds.
            if any("seed" not in s for s in config["series"]):
                raise ValueError("split_by continuity needs a reviewed [x_pixel, y_pixel] seed on every series.")
            evidence, masks = {}, {}
            for s in config["series"]:
                opts = s.get("parameters", {})
                masks[s["name"]] = region_mask(image.size, exclusions, s["name"]) | outside_frame
                if opts.get("colour_model", config.get("colour_model", "rgb")) == "unmix":
                    unmixed[s["name"]] = score_map(rgb, s["color"], bounds, competitors=[o["color"] for o in config["series"] if o["name"] != s["name"]],
                        exclusion=masks[s["name"]], refine=opts.get("refine_colour", True), residual_sigma=opts.get("residual_sigma"),
                        competition_margin=opts.get("competition_margin", 0.0))
                    evidence[s["name"]] = unmixed[s["name"]][0]
                else:
                    evidence[s["name"]] = rgb_evidence(rgb, s["color"], **{k: opts[k] for k in ("sigma", "tolerance", "min_chroma_fraction") if k in opts})
                if s.get("style"):
                    evidence[s["name"]], details[f"style:{s['name']}"] = style_evidence(evidence[s["name"]], bounds, s["style"])
            joint = joint_traces(evidence, masks, bounds, {s["name"]: s["seed"] for s in config["series"]},
                                 config.get("joint_parameters"), unmixed=len(unmixed) == len(evidence))
        for series in config["series"]:
            name, color = series["name"], series["color"]
            if series.get("marker", "filled") not in {"filled", "hollow", "isolated"}:
                raise ValueError("Unknown marker route: use filled, hollow, or isolated.")
            mask = region_mask(image.size, exclusions, name)
            options = dict(series.get("parameters", {}))
            model = options.pop("colour_model", config.get("colour_model", "rgb"))
            unmix_options = {k: options.pop(k) for k in ("refine_colour", "residual_sigma", "competition_margin") if k in options}
            audit_policy = options.pop("audit_policy", config.get("audit_policy", "series"))
            if audit_policy not in {"series", "per_point"}:
                raise ValueError("audit_policy must be series or per_point.")
            source_rgb, source_path = rgb, image_path
            if model == "unmix":
                # Background-unmixed evidence; competitors are the other declared series.
                score, evidence = unmixed.get(name) or score_map(rgb, color, bounds, competitors=[s["color"] for s in config["series"] if s["name"] != name],
                    exclusion=mask | outside_frame, refine=unmix_options.get("refine_colour", True),
                    residual_sigma=unmix_options.get("residual_sigma"), competition_margin=unmix_options.get("competition_margin", 0.0))
                details[f"colour:{name}"] = evidence
                source_rgb = normalised_image(score, color)
                source_path = output_dir/f"evidence-{name}.png"
                Image.fromarray(source_rgb).save(source_path)
            elif model != "rgb":
                raise ValueError("colour_model must be rgb or unmix.")
            vertex_step = options.pop("vertex_step", None)
            vertex_origin = options.pop("vertex_origin", None)
            vertex_grid = options.pop("vertex_grid", "calibrated")
            if kind == "line" and vertex_step is not None:
                # Declared regular sampling: one fitted y per sample, never per column.
                if model != "unmix":
                    raise ValueError("vertex_step requires colour_model unmix.")
                threshold = options.get("score_threshold", .30)
                fit = dict(width=options.get("stroke_width"), edge_margin=options.get("edge_margin", 3))
                prep = vertex.prepare(rgb, score, mask, bounds, cal, xaxis, vertex_step, vertex_origin)
                if vertex_grid == "endpoints":
                    shared_key = ("endpoints", vertex_step)
                    if shared_key not in vertex_grids:
                        # Every endpoints series with this step shares one grid.
                        group = [s for s in config["series"] if s.get("parameters", {}).get("vertex_grid") == "endpoints"
                                 and s["parameters"].get("vertex_step") == vertex_step]
                        preps = [prep if s["name"] == name else vertex.prepare(rgb, *series_score(s), bounds, cal, xaxis, vertex_step, vertex_origin)
                                 for s in group]
                        columns, grid, fits = vertex.shared_grid(preps, threshold, **fit)
                        vertex_grids[shared_key] = (columns, grid, dict(zip([s["name"] for s in group], fits)))
                    columns, grid, fits = vertex_grids[shared_key]
                    vertices, info = fits[name]
                    info = dict(info, grid=grid)
                    back = prep["back"]
                    xs = np.array([xaxis.value_at_pixel(c) if back is None else cal.to_data(*back(c, prep["bounds"][3]))[0] for c in columns])
                elif vertex_grid == "calibrated":
                    vertices, info = vertex.fit_vertices(prep["evidence"], prep["paper"], prep["bounds"], prep["columns"], threshold=threshold, **fit)
                    xs = prep["xs"]
                else:
                    raise ValueError("vertex_grid must be calibrated or endpoints.")
                if prep["back"] is not None:
                    for v in vertices:
                        if v["y_pixel"] is not None:
                            v["x_pixel"], v["y_pixel"] = map(float, prep["back"](v["x_pixel"], v["y_pixel"]))
                    info["rectified"] = True
                for v in vertices:
                    # A fit pulled into a reviewed exclusion would be a hidden value.
                    if v["y_pixel"] is not None and mask[int(round(v["y_pixel"])), int(round(v["x_pixel"]))]:
                        v.update(y_pixel=None, uncertainty_px=None, status="excluded")
                details[name] = dict(route="vertex_fit", vertex_step=vertex_step, origin=prep["origin"], **info)
                points = [dict(v, x_value=float(x)) for v, x in zip(vertices, xs)]
            elif kind == "line":
                evidence_map = score if model == "unmix" else None
                if series.get("style") and not joint:
                    # Dash pattern separates same-colour curves; RGB evidence is the THU score.
                    base = evidence_map if evidence_map is not None else rgb_evidence(rgb, color, **{k: options[k] for k in ("sigma", "tolerance", "min_chroma_fraction") if k in options})
                    evidence_map, details[f"style:{name}"] = style_evidence(base, bounds, series["style"])
                    for k in ("sigma", "tolerance", "min_chroma_fraction"):
                        options.pop(k, None)
                trace = joint[name] if joint else trace_line(rgb, color, bounds, mask, options, evidence_map)
                details[name] = trace
                points = [dict(x_pixel=p["x_pixel"], y_pixel=p["y_pixel"], status=p["status"], uncertainty_px=p.get("uncertainty_px")) for p in trace["path"]]
            elif series.get("marker", "filled") == "hollow":
                tolerance = options.pop("color_tolerance", score_tolerance(color, .4) if model == "unmix" else 36)
                points = hollow_points(source_rgb, mask, bounds, color, **dict(tolerance=tolerance, **options))
                details[name] = {"route": "visible_ring_interiors", "status": "candidate", "count": len(points)}
            elif series.get("marker") == "isolated":
                if model == "unmix":
                    # Negative space separates cores from same-colour curves: anti-aliased
                    # outline pixels must not bridge it, so only near-solid ink counts.
                    options.setdefault("color_tolerance", score_tolerance(color, .8))
                points = isolated_points(source_rgb, mask, bounds, color, **options)
                details[name] = {"route": "isolated_compact_cores", "status": "candidate", "count": len(points),
                    "limitations": "Fused or fully occluded cores are not recoverable. Partial cores have increased uncertainty."}
            else:
                if model == "unmix":
                    options.setdefault("color_tolerance", score_tolerance(color, .4))
                report = extract_scatter_points(source_path, plot_bounds=bounds,
                    x_anchors=x_anchors, y_anchors=y_anchors,
                    x_scale=xaxis.scale, y_scale=yaxis.scale, marker_mode="color", marker_color=color,
                    exclusion_bitmap=mask, **options)
                details[name] = report
                residuals = report.get("residual_audit", {}).get("candidates", [])
                # per_point: a residual blocks only itself. Only the audit may have failed;
                # an empty detection or a Pearson mismatch still withholds the series.
                only_audit = report["reason"] == "relaxed negative-space audit found unresolved marker-like residuals"
                accepted = report["numeric_output_authorized"] or (audit_policy == "per_point" and only_audit)
                points = [dict(x_pixel=p["pixel_x"],y_pixel=p["pixel_y"],uncertainty_px=.75,
                               status="visible" if accepted else "candidate_not_authorized") for p in report["points"]]
                if audit_policy == "per_point" and only_audit:
                    report["audit_policy"] = "per_point"
                    points += [dict(x_pixel=r["pixel_x"],y_pixel=None,residual_y_pixel=r["pixel_y"],status="residual_review_required") for r in residuals]
            for p in points:
                px, py = p["x_pixel"], p["y_pixel"]
                if py is not None and mask[int(round(py)), int(round(px))]:
                    raise RuntimeError("Extractor emitted a value inside an exclusion.")
                status = p.get("status", "visible")
                if "x_value" in p:
                    # Vertex rows carry the declared sample x; y is measured.
                    x_value, x_error = p["x_value"], 0.0
                    y_value = cal.to_data(px, py)[1] if py is not None else None
                    y_error = cal.errors(px, py, pixel_sigma=p.get("uncertainty_px") or .75)[1] if py is not None else None
                elif py is None:
                    # A gap has no row, so the column keeps the bottom-axis x of a frame.
                    x_value, y_value = xaxis.value_at_pixel(px), None
                    x_error, y_error = xaxis.uncertainty_at_pixel(px, pixel_sigma=.75), None
                else:
                    x_value, y_value = cal.to_data(px, py)
                    x_error, y_error = cal.errors(px, py, pixel_sigma=p.get("uncertainty_px") or .75)
                records.append(dict(series=name,x=x_value,y=y_value,x_pixel=px,y_pixel=py if py is not None else p.get("residual_y_pixel"),status=status,
                    extraction_error=y_error,x_error=x_error))
        # Calibration R² cannot tell whether the right curve was followed.
        sanity = dict(config.get("trace_sanity", {}))
        enforce = sanity.pop("enforce", False)
        traced = {n: details[n]["path"] for n in names if isinstance(details.get(n), dict) and "path" in details[n]}
        for name, path in traced.items():
            verdict = trace_sanity(details[name], others=[(o, p) for o, p in traced.items() if o != name], limits=sanity)
            details[name]["trace_sanity"] = verdict
            if enforce and not verdict["ok"]:
                for row in records:
                    if row["series"] == name and row["y"] is not None:
                        row.update(y=None, extraction_error=None, status="withheld_trace_sanity")
        if traced:
            details["trace_sanity_ok"] = all(details[n]["trace_sanity"]["ok"] for n in traced)
    elif kind == "bar":
        if any(r.get("type", "rectangle") != "rectangle" or r.get("series") for r in exclusions):
            raise ValueError("Bar route currently supports global rectangles only.")
        native = extract_bar_chart(image_path, exclude_regions=[tuple(r["bounds"]) for r in exclusions], **config["bar"])
        details["bar"] = native
        for p in native["marks"]:
            comp=p.get("component", {})
            records.append(dict(series=p["series"],category=p["category"],x=p["category"],y=p.get("value"),
                x_pixel=comp.get("category_pixel") if config['bar']['orientation']=='vertical' else p.get("end_pixel"),
                y_pixel=p.get("end_pixel") if config['bar']['orientation']=='vertical' else comp.get("category_pixel"),status=p["status"],
                bar_left_pixel=comp.get('left_pixel'),bar_right_pixel=comp.get('right_pixel'),
                bar_top_pixel=comp.get('top_pixel'),bar_bottom_pixel=comp.get('bottom_pixel'),
                start_value=p.get('start_value'),end_value=p.get('end_value'),
                extraction_error=abs((config["bar"]["value_axis"][3]-config["bar"]["value_axis"][1])/(config["bar"]["value_axis"][2]-config["bar"]["value_axis"][0]))))
    else:
        native = extract_heatmap(image_path, **config["heatmap"])
        details["heatmap"] = native
        for p in native["cells"]:
            bounds = p.get("cell_bounds_pixel")
            masked = bounds is not None and all_mask[bounds[1]:bounds[3]+1,bounds[0]:bounds[2]+1].any()
            interval = p.get("value_interval") or [None,None]
            records.append(dict(series=p["row_label"],category=p["column_label"],x=p["column_index"],y=None if masked else p.get("value"),
                x_pixel=(bounds[0]+bounds[2])/2 if bounds else None,y_pixel=(bounds[1]+bounds[3])/2 if bounds else None,
                status="excluded" if masked else p.get("status", "candidate"),value_status=p.get("value_status"),
                interval_low=interval[0],interval_high=interval[1],
                extraction_error=abs(config["heatmap"]["colorbar_top_value"]-config["heatmap"]["colorbar_bottom_value"])/(config["heatmap"]["colorbar_bounds"][3]-config["heatmap"]["colorbar_bounds"][1])))
    for row in records:
        row.update(data_type="digitized_approximation",source_file=source_name,source_sha256=config["image_sha256"],
            source_doi=config.get("source_doi", ""),figure_or_table=config.get("figure", ""),unit=config.get("unit", ""))
    with (output_dir/"data.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS);writer.writeheader();writer.writerows(records)
    present=sum(row["y"] is not None for row in records)
    report=dict(schema_version=1,engine="THU Digitizer + GISWLH legend-aware extensions",
        **{k: v for k, v in provenance().items() if k in ("engine_version", "engine_git_sha", "extraction_method")},kind=kind,
        image_sha256=config["image_sha256"],config_sha256=sha256(config_path),csv_sha256=sha256(output_dir/"data.csv"),
        rows=len(records),numeric_rows=present,excluded_pixels=int(all_mask.sum()),
        ablation_ignore_exclusions=ignore_exclusions,config=config,details=details,
        note="Pixel uncertainty is an estimate, not measured accuracy. Compare separate reference data for accuracy.")
    save_json(output_dir/"report.json",report)
    render(image, config, records, output_dir, all_mask)
    return records, report


def render(image, config, records, out, mask):
    """Original-size extraction overlay and recreation, from CSV records only."""
    overlay = mask_overlay(image, mask); draw = ImageDraw.Draw(overlay)
    for p in records:
        x,y=p.get("x_pixel"),p.get("y_pixel")
        if p.get("y") is not None and x is not None and y is not None:
            draw.ellipse((x-2,y-2,x+2,y+2),outline="#0089de",width=1)
    overlay.save(out/"overlay.png")
    recreated = Image.new("RGB",image.size,"white"); d=ImageDraw.Draw(recreated)
    if config["kind"] in {"line","scatter"}:
        l,t,r,b=config["plot_bounds"];d.rectangle((l,t,r,b),outline="#475569",width=1)
        xa,ya=axes(config)
        for axis,cal in [("x",xa),("y",ya)]:
            for px,val in cal.anchors:
                if axis=="x":d.text((px,b+8),f"{val:g}",fill="#475569")
                else:d.text((max(0,l-40),px),f"{val:g}",fill="#475569")
        for series in config["series"]:
            previous=None
            for p in (p for p in records if p["series"]==series["name"]):
                x,y=p["x_pixel"],p["y_pixel"]
                if p["y"] is None:previous=None;continue
                if config["kind"]=="line":
                    # Adjacent fitted vertices are joined; a hidden vertex already reset the path.
                    if previous is not None and (x-previous[0]<=1.5 or p["status"]=="vertex_fit"):d.line([previous,(x,y)],fill=series["color"],width=3)
                    previous=(x,y)
                else:d.ellipse((x-4,y-4,x+4,y+4),fill=series["color"])
    elif config["kind"]=="heatmap":
        hc=config["heatmap"];l,t,r,b=hc["grid_bounds"]
        source=np.asarray(image);bl,bt,br,bb=hc["colorbar_bounds"]
        for p in records:
            if p["y"] is None:continue
            i=hc["row_labels"].index(p["series"]);j=hc["column_labels"].index(p["category"])
            # Palette comes from the visible colour bar, values only from extracted rows.
            k=int(round(bt+(p["y"]-hc["colorbar_top_value"])/(hc["colorbar_bottom_value"]-hc["colorbar_top_value"])*(bb-bt)))
            color=tuple(map(int,np.median(source[np.clip(k,bt,bb),bl:br+1],axis=0)))
            w=(r-l)/len(hc["column_labels"]);h=(b-t)/len(hc["row_labels"])
            d.rectangle((l+j*w,t+i*h,l+(j+1)*w,t+(i+1)*h),fill=color)
    else:
        bc=config["bar"];l,t,r,b=bc["plot_bounds"];d.rectangle((l,t,r,b),outline="#475569")
        for p in records:
            if p["y"] is None:continue
            d.rectangle((p['bar_left_pixel'],p['bar_top_pixel'],p['bar_right_pixel'],p['bar_bottom_pixel']),fill=bc["series_colors"][p["series"]])
    recreated.save(out/"recreated.png")
    pair=Image.new("RGB",(image.width*2,image.height+48),"#f8fafc")
    pair.paste(image,(0,48));pair.paste(recreated,(image.width,48))
    draw=ImageDraw.Draw(pair);draw.text((20,17),"ORIGINAL",fill="#0f172a");draw.text((image.width+20,17),"RECREATED FROM CSV",fill="#0f172a")
    pair.save(out/"comparison.png")
