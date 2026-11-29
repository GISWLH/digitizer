---
name: digitizer
description: Digitize scientific figure images or PDF panels into auditable CSV, using THU Digitizer with precise legend exclusion. Use for calibrated lines, visible scatter markers, bars, and heatmaps.
---

# Digitizer

Turn visible figure geometry into CSV plus original, legend mask, extraction
overlay, recreation and side-by-side comparison. The primary engines are
derived from [THU Digitizer](https://github.com/Rimagination/thu-digitizer) (MIT).
This skill adds precise legend masks and a reproducible evidence workflow.

## Run

From this skill's directory, install once in an isolated environment:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install '.[pdf]'
.venv/bin/python -m digitizer_core.cli inspect figure.png --plot-bounds 80,30,950,650 --out figure.json
.venv/bin/python -m digitizer_core.cli extract --config figure.json --out runs/figure
```

For a PDF, render the requested page before calibrating:

```bash
.venv/bin/python -m digitizer_core.cli render-pdf paper.pdf --page 4 --dpi 200 --out page4.png
```

Before calibrating anything, triage the image (≈1 s; OCR makes rejects possible):

```bash
.venv/bin/python -m digitizer_core.cli preflight figure.png --ocr-json figure.ocr.json
.venv/bin/python -m digitizer_core.cli suggest-anchors figure.png --plot-bounds 80,30,950,650 --ocr-json figure.ocr.json
```

`preflight` returns `digitize|manual|reject` with reasons. It rejects only on
clear evidence (fit statistics or a 1:1 line on a cloud, map coordinates, running
text) and never without OCR; read [preflight](references/preflight.md) for its
measured error rates. `suggest-anchors` proposes anchors from tick labels and
tick marks, with outliers flagged; confirm each against the figure.

Choose the panel and visible representation before measuring. Verify at least
two ticks on each numeric axis, linear versus log10 coordinates, target series
colours and plot bounds on the exact input image. Read
[configuration](references/configuration.md) for the JSON contract and routes.
Use the existing configs under `benchmarks/cases/` as runnable examples.

## Legends are measurement exclusions

- Inspect all corners and the interior, including multi-column legends,
  marker keys, text annotations and panel labels. Never assume a corner is empty.
- `inspect --ocr` (optional `pip install '.[ocr]'`) proposes OCR + swatch
  candidates. `--ocr-json` accepts local OCR output. Proposals are unreviewed.
- Check the overlay against the original. Use small rectangles or polygons for
  separated swatches and labels; keep genuinely visible data between them.
  Exclude the whole background of an opaque legend that covers data.
- Use `series: ["name"]` only when an exclusion applies to that series. Preserve
  the series-colour mapping before excluding legend pixels.
- The agent can complete visual review within the user's task: fill anchors,
  colours, `review_note`, `reviewed: true` and each region's `verified: true`.
  No separate user approval is required for routine calibration or reruns.
- Masks are bound to the image SHA-256 and dimensions. A resized, cropped or
  recoloured image needs fresh inspection. Never edit a hash to bypass review.
- Do not inpaint, interpolate or import source values into a hidden span. A
  legend-covered or inseparable observation stays missing.

## Choose the extraction route

- `line`: THU continuity trace. For low-resolution colour charts, inspect a
  wider colour tolerance/sigma with chroma rejection. A long horizontal stroke
  can be data; grid suppression is opt-in. Inspect gaps and same-colour crossings.
- `scatter`, marker `filled`: THU distance peaks for compact or partly touching
  markers. A failed residual audit blocks numeric authorization; preserve that
  status and refine visibly wrong calibration/masks before rerunning.
- `scatter`, marker `hollow`: visible closed ring interiors. Broken or fully
  occluded rings are unsupported.
- `scatter`, marker `isolated`: outlined compact coloured cores separated from
  same-colour fitted curves. Fused cores are unsupported; partial visible cores
  have larger uncertainty.
- `bar`: inherited THU grouped/stacked calibrated bars. Global rectangle
  exclusions only. Visible tops/bases and category centres must be established.
- `heatmap`: inherited THU grid and separate colour-bar calibration. Endpoint
  colours are interval bounds, never exact hidden magnitudes.

Do not force unsupported 3D charts, arbitrary colour mixtures or unreadable axes
through a convenient route. Explain the unresolved geometry and retain evidence.

## Degraded, scanned or dense figures

For blurred, JPEG, low-DPI, printed or rotated figures set `colour_model:
"unmix"` and drop RGB-tuned `sigma`/`tolerance`/`color_tolerance`. Click
ticks on their axis lines and write anchors as `[x_pixel, y_pixel, value]` when
the page is rotated. For filled scatter, `audit_policy: "per_point"` flags only
doubtful markers. For dense regularly sampled series (daily NEE), declare
`vertex_step` with `vertex_grid: "endpoints"`; keep the column route for smooth
or gappy curves. Inspect `evidence-{series}.png` and the refined colour in
`report.json`, and check overlays at legends and same-hue crossings. Read
[robustness](references/robustness.md) before quoting stress results.

## Same-colour curves and tracking plausibility

Calibration R² proves the axes, not that the right curve was followed. Every
line series gets `trace_sanity` in `report.json` (coverage, span coverage,
candidates per column, ambiguous columns, coincidence with other series); set
`trace_sanity: {"enforce": true}` to withhold a failing series. When colour cannot
separate curves: declare `style` (`solid`/`dashed`/`dotted`) per series, and for
curves that touch set `split_by: "continuity"` with a reviewed `seed` on every
series (a point or a list of points). Touches that geometry cannot resolve are
reported as ambiguous until a seed re-anchors the curve; add seeds, never
loosen limits. `report.json` and `extraction_method` name the engine version
and commit, so every CSV can be traced to the code that produced it.

## Deliver and validate

Open the original, mask overlay and extraction overlay. Check accepted marks,
false positives, edge points, empty outputs and gaps. Inspect `report.json` for
unauthorized candidates. The CSV marks values as `digitized_approximation` and
keeps pixel coordinates, source hash and estimated pixel/calibration uncertainty.
Uncertainty is not a measured accuracy score.

Recreations must use the extraction CSV only. If author data are available, keep
them in a separate validation step and report matching coverage, missing points,
tolerance and metric. Never replace extracted values with the reference. Read
[benchmark protocol](references/benchmark.md) before quoting a percentage.
The repository's >90% result applies to its declared assisted regression cases,
not arbitrary papers or autonomous legend detection.

When used inside a research subproject, retain its provenance, station rules,
unit conventions and required long-table schema in the downstream export.

## FLUX figures

For eddy-covariance figures, read [FLUX validation](references/flux-validation.md).
Distinguish measured NEE, gap-filled time series and partitioned Reco/GEP.
Preserve hour-of-day versus calendar-date or unwrapped Julian-day semantics.
The eight bundled real-paper panels include three difficult cases below 90% and
four without independent numerical references. Never transfer the original
regression suite's headline score to these cases or infer accuracy from appearance.
Run `python scripts/validate_flux.py` for the complete evidence. Reuse as a
scientific station dataset requires the subproject's baseline/admission workflow.

## Grid extraction

`digitizer grid --config figure.json --out runs/grid` exports deterministic
fixed-column line samples (`--columns 49` by default, nearest source column
without interpolating across gaps) or original-colour heatmap cells with row/
column labels and saturated interval bounds.
