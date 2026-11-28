# Changelog

## 1.0.0 — 2026-11-28

- Add an opt-in background-unmixing colour model with stroke-core colour
  refinement and competition between declared series.
- Add rotation/shear-aware frame calibration from `[x_pixel, y_pixel, value]` anchors.
- Add an opt-in per-point scatter audit policy with `residual_review_required` rows.
- Add an opt-in vertex fit for dense regularly sampled series, with a shared,
  fit-selected sampling grid and evidence rectification for rotated frames.
- Add hysteresis seeding, an implicit neutral-ink competitor and a
  frame-aware region so hidden spans are not refilled from fringes or spines.
- Add a synthetic stress benchmark (17 figure types × 13 degradations) with
  held-out seeds: 28.3% → 87.1% mean with the options. Defaults and the frozen
  regression score (98.20%) are unchanged.
- Retire the script-era `thu-digitizer-main` and standalone
  `paper-figure-csv-ai` copies; this package is the only maintained engine.

## 0.3.0 — 2026-10-13

- Integrate the paper-figure-csv-ai skill and optional GPT / Nano Banana colour-selection routes.
- Add versioned cleanup prompts, reviewed registration, original-pixel support and original-shape scatter validation.
- Add deterministic fixed-x sampling and calibrated heatmap-cell CSV grids.
- Publish three live AI cases, a same-input prompt A/B, full process boards and offline replay.
- Report 96.77% marker F1 and 97.51% FLUX single-curve score alongside equal THU baselines; retain an unscored FLUX case and two failed historical-model requests.
- Expand all three READMEs and the gallery with AI process evidence. No image API calls run in CI.

## 0.2.0 — 2026-10-13

- Add eight real FLUX paper panels and twelve curves, with calibration, source
  hashes, licenses and explicit measured/estimated semantics.
- Validate four panels against independent PDF vector geometry; retain three
  difficult daily-series cases below 90%. Leave four raster-only panels unscored.
- Recreate scientific plots from extracted CSV with readable axes and series keys.
- Replace four simple public examples with real-paper evidence; retain the
  underlying regression fixtures. The public gallery now contains sixteen cards.
- Add full Chinese, English and Japanese READMEs, contribution templates,
  software citation, roadmap and this changelog.
- Replace the banner and logo with editable Excalidraw artwork and SVG/PNG exports.

## 0.1.0 — 2026-10-13

Initial release: THU-based legend-aware CLI and agent skill, eleven regression
cases, separate author-data heatmap validation and the public evidence gallery.
