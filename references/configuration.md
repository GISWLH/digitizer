# Configuration and evidence

`digitizer inspect` writes a draft config and a mask overlay. Paths in a config
are relative to that config, not the shell's working directory. Original raster
pixels start at the top left. Bounds are inclusive. Image identity and visual
review are mandatory even when there is no legend.

```json
{
  "schema_version": 1,
  "image": "input.png",
  "image_sha256": "actual SHA-256 emitted by inspect",
  "image_size": [1024, 768],
  "reviewed": true,
  "review_note": "Verified x ticks 0/120, y ticks 0/100 and blue target; excluded two legend rows.",
  "kind": "line",
  "plot_bounds": [123, 77, 963, 660],
  "axes": {
    "x": {"anchors": [[123, 0], [963, 120]], "scale": "linear"},
    "y": {"anchors": [[660, 0], [77, 100]], "scale": "linear"}
  },
  "series": [{"name": "target", "color": "#2468b4"}],
  "exclusions": [
    {"type": "rectangle", "bounds": [760, 88, 955, 120], "verified": true, "reason": "Legend row"},
    {"type": "polygon", "points": [[760,130],[890,130],[910,159],[760,159]], "series": ["target"], "verified": true, "reason": "Irregular annotation"}
  ]
}
```

Use `log10` for a logarithmic axis whose anchors contain the actual positive
values. `displayed_log10` treats printed log values as coordinates. Never feed
actual values and printed logarithms interchangeably. More than two anchors
use THU's robust fit; inspect residuals for mistakes.

Line series accept `parameters`: `sigma`, `tolerance`, `score_threshold`,
`edge_margin`, `smoothness`, `gap_penalty`, `max_step`, `suppress_horizontal`,
`min_chroma_fraction`. Defaults retain THU tracing except that long horizontal
data are preserved and colourful targets reject near-neutral pixels. The
reviewed JPEG fixture uses sigma 85, tolerance 120, threshold .20. These are
fixture settings, not universal recommendations.

Scatter `marker` selects `filled` (THU distance peaks), `hollow` (closed ring
holes) or `isolated` (compact cores with outlines). Filled accepts THU radius,
colour and residual-audit parameters. Hollow accepts `color_tolerance`,
`min_radius`, `max_radius`; isolated accepts `color_tolerance`, `min_diameter`,
`max_diameter`. Declare the grammar from visible evidence, never an expected count.

## Degradation-robust options (opt-in)

Defaults reproduce the frozen benchmark. These options target figures that are
blurred, compressed, low-resolution, printed, scanned or rotated; see
[robustness](robustness.md) for the stress protocol and evidence.

- `"colour_model": "unmix"` (top level or per series `parameters`): each pixel
  is unmixed as paper + alpha × ink. Anti-aliased, blurred and JPEG strokes keep
  a small residual while their alpha falls, so they remain evidence where a
  fixed RGB radius rejects them. The nominal colour is snapped to observed
  stroke cores (`refine_colour`, default true); the other declared series
  compete, so a pixel better explained by another series is never target
  evidence. `report.json` records paper, nominal and refined colours, and
  `evidence-{series}.png` is the score map the routes measured. RGB-tuned
  `sigma`/`tolerance`/`color_tolerance` values do not transfer; drop them.
- Frame anchors `[x_pixel, y_pixel, value]` on both axes (click each tick on
  its axis line) fit a rotation- and shear-aware axis frame without resampling
  the source. Two-element anchors keep the separable model. Do not mix forms.
- `"audit_policy": "per_point"` (filled scatter): a residual found by the
  relaxed audit withholds only itself, as a `residual_review_required` row
  with pixel coordinates and no value, instead of the whole series. An empty
  detection or a Pearson mismatch still withholds the series.
- `vertex_step` (line, unmix only): the reviewer declares regular sampling
  (1 for daily data on a day axis). One y per sample is fitted so that the
  rendered thick polyline explains the visible ink; columns covered by other
  series are neutral, and a sample whose own column has no target ink stays
  `vertex_hidden`. `vertex_grid: "endpoints"` derives the grid from the
  stroke's visible ends and selects the count and sub-pixel phase by fit cost,
  shared by every series with the same step, which absorbs ~1% anchor scale
  error. `vertex_origin` and `stroke_width` override the defaults. Use it for
  dense, kinked series only; smooth or gappy curves keep the column route.

## Tracking plausibility and same-colour curves (1.1)

- `trace_sanity` (top level, optional): `{"enforce": true}` withholds a line
  series that fails, as rows with `status: "withheld_trace_sanity"` and no value.
  Limits default to `min_coverage` 0.25, `min_span_coverage` 0.5,
  `max_candidates_median` 3, `max_ambiguous_ratio` 0.15, `max_coincident_ratio`
  0.15; any override is recorded with the verdict. Without `enforce` the
  verdict is still computed and reported per series.
- `style` (per series, line): `solid`, `dashed` or `dotted`. Evidence keeps
  only ink pieces of that elongation class (length²/area), so same-colour curves
  of different dash patterns stop competing. Works with both colour models.
- `split_by: "continuity"` (top level, line): all series are traced jointly
  (at most three); each needs `seed`: `[x_pixel, y_pixel]` on the curve, or a
  list of such points. Runs are shared only by splitting support, so where curves
  overlap one of them goes missing rather than riding on the other. Touches
  whose entry and exit lines do not clearly pick an assignment are reported in
  `touches`; from such a touch until the curve's next seed its columns count as
  ambiguous. `joint_parameters` overrides `threshold`, `smoothness`,
  `momentum`, `gap_penalty`, `max_step`, `share_penalty`, `jump_penalty`.

`report.json` now carries `engine_version`, `engine_git_sha` and
`extraction_method` (`digitizer_core/<version>[+<short sha>[.dirty]]`).

For helpers that write their own long tables, `digitizer_core.engine.trace_line`
and `joint_traces` trace with the engine's defaults, `masks.mask_record` /
`load_mask` bind a standalone exclusions file to the decoded pixels and plot
bounds (`MaskMismatch.code == "mask_image_mismatch"` otherwise), and
`timeaxis.day_number` / `iso_day` calibrate daily axes in day numbers.

For bars, a `bar` object supplies THU's `plot_bounds`, `value_axis`
`[pixel0,value0,pixel1,value1]`, `orientation`, `layout`, `series_colors` and
`categories` `[[label,centre_pixel], ...]`. For heatmaps, `heatmap` supplies
`grid_bounds`, ordered `row_labels`, `column_labels`, `colorbar_bounds`,
`colorbar_top_value` and `colorbar_bottom_value`. See the retained engine's
function signatures for optional parameters. Bars currently accept only global
rectangle exclusions; heatmaps conservatively omit any masked cell.

Every run emits:

| File | Meaning |
|---|---|
| `original.png` | Unmodified decoded source image |
| `data.csv` | Values, missing states, pixel coordinates, uncertainty, provenance |
| `exclusion-mask.png` | Exact binary detector mask |
| `legend-overlay.png` | Pink mask visualization |
| `overlay.png` | Extraction positions on the source |
| `recreated.png` | Replot from extracted records, never reference values |
| `comparison.png` | Original and recreation side by side |
| `report.json` | Input/config/CSV hashes, parameters, traces and confidence gates |

For lines, each plot column is retained even when `y` is empty. Do not drop gaps
before drawing a connected line. Heatmap `clipped_high`/`clipped_low` values are
bounds with interval columns. A filled-scatter `candidate_not_authorized` row
is diagnostic evidence, not an accepted observation. The scientific station
long table is a downstream mapping, not a fabricated property of arbitrary charts.
