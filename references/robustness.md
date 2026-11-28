# Degradation robustness

The frozen benchmark measures clean renders with reviewed calibration. Figures
mined from literature are rarely clean: PDF rasterisation at low DPI, JPEG
figures, scanned and printed pages, small rotations and hairline strokes. This
protocol measures that gap and the opt-in options that close it
([configuration](configuration.md#degradation-robust-options-opt-in)).

## Protocol

`scripts/stress_benchmark.py` renders 17 matplotlib figure types with exact
truth: smooth, four crossing series with a legend, gridlines with a legend, a
dense two-series daily record, markers on a line, log y, dashed, three similar
blues, a translucent band, black data with a black zero line, 0.6 pt hairlines,
near-square waves, steps, and filled, dense, hollow and error-barred scatter.
Plot bounds and tick anchors come from matplotlib transforms, so failures
isolate the extractor rather than calibration clicks.

Thirteen degradations transform both the image and the calibration a reviewer
would click: none; Gaussian blur σ 0.8/1.5/2.5; JPEG q60/q25; 50% and 33%
resolution; noise σ 10; rotation 0.5°/1.5°; print (desaturation, gamma, paper
tint); and scan (print, 0.4° rotation, blur, noise and JPEG together).

Scoring follows the [accuracy protocol](benchmark.md): 401 samples within 1% of
the y range with missing = miss, or one-to-one F1 at 1% for scatter. Columns
where a series is covered by another artist are excluded from the denominator.
Thresholds were chosen on seeds 1–2; **seeds 3–4 are held out** and reported.

| Configuration | Mean | Cases ≥90% |
|---|---:|---:|
| Current reviewed config (RGB colour, `[pixel, value]` anchors) | 28.3% | 72/442 |
| `colour_model: unmix`, frame anchors, `audit_policy: per_point`, daily `vertex_step` | **87.1%** | **344/442** |

| Degradation | Current | Robust |
|---|---:|---:|
| none | 90.9% | 96.2% |
| blur σ 0.8 / 1.5 / 2.5 | 26.7 / 11.8 / 0.9% | 93.9 / 83.7 / 75.0% |
| JPEG q60 / q25 | 20.6 / 10.5% | 90.5 / 87.0% |
| 50% / 33% resolution | 57.1 / 3.5% | 78.0 / 68.7% |
| noise σ 10 | 73.5% | 96.1% |
| rotation 0.5° / 1.5° | 50.7 / 15.5% | 95.4 / 94.2% |
| print | 6.4% | 92.3% |
| scan | 0.3% | 81.7% |

The same options on the frozen 11-case suite, after deleting every RGB-tuned
`sigma`/`tolerance`/`color_tolerance`, score 98.49% macro, 11/11 ≥90%, versus
98.20% for the tuned RGB configs. Defaults are unchanged.

## What failed and why

1. **Colour acceptance, not geometry.** Where the current engine emits a value,
   its normalised error is about 0.1%. It loses coverage because acceptance is
   a fixed RGB radius around the legend colour; blur, anti-aliasing, JPEG chroma
   subsampling and print shift move stroke pixels outside it. After σ 0.8 blur
   three pixels of a 1.5 pt line remained within reach. Unmixing each pixel as
   paper + alpha × ink keeps them as low-alpha evidence.
2. **Separable calibration.** `[pixel, value]` anchors assume a horizontal
   x axis; 0.5° over 800 px moves y by 7 px, beyond 1% of a 480 px plot.
3. **All-or-nothing scatter gate.** A few partly covered markers withheld a
   whole series. Ungated detector F1 with unmixing was 78–100% on most
   degradations; gated F1 was often 0–50%.
4. **Per-column centroids on dense series.** At 2–3 px per day a polyline moves
   tens of pixels inside one column; any column estimate is ill-posed.

## Safeguards and their evidence

- Each pixel belongs to the declared series that explains it best; neutral ink
  (axes, text, gridlines) competes with every chromatic target.
- Colour refinement snaps to solid stroke cores only, never to anti-aliased
  rims, translucent bands, spines or faint crossings, and records its evidence.
- Hysteresis: weak evidence may continue a stroke but cannot start one after a
  hidden span, so chroma fringes of neighbouring series are not traced.
- Under a frame calibration, pixels outside the rotated frame are not evidence.
- A fitted vertex inside a reviewed exclusion becomes `excluded`.

Line gross errors (>5% of range) fall from 6.25% to 3.32% of emitted values
(while 2.4× more values are emitted), and scatter precision rises from 75.9% to
99.9%. Values emitted far from truth where the target is genuinely hidden: 117
of 223,593 line values (0.05%), against 1 of 93,282 for the current engine.
Without hysteresis, neutral competition and the frame mask this was 342.

## Real FLUX panels: daily vertices

f01–f03 are daily eddy-covariance series with independent PDF vector paths.
Their per-column score is ill-conditioned: reference vertices carry ±0.2 px of
PDF x quantisation, which on 40 px-per-pixel segments alone moves the column
truth by about 8 px. Scoring each reference daily vertex within 1% of range:

| Panel | Repo tracer (Oukoop / Stein) | `vertex_step: 1`, `vertex_grid: endpoints` |
|---|---:|---:|
| f01 daily NEE | 28.3 / 33.3% | 42.9 / 68.6% |
| f02 respiration | 45.2 / 52.7% | 51.5 / **95.9%** |
| f03 gross photosynthesis | 29.3 / 35.6% | 64.4 / **92.9%** |
| f04 cumulative NEE (smooth control) | **97.8 / 99.6%** | 69.7 / 74.4% |

Oukoop lies under Stein for much of each panel; hidden days stay missing. f04 is
smooth with missing days, so the column route is correct there. The declared
grid needs no calibration precision: the stroke's visible ends and the fit cost
choose 365 samples and a sub-pixel phase, shared by both series.

## Limitations

- Similar hues (blue, navy, sky) under heavy JPEG, print or scan: 17–53%.
- Hairlines (0.6 pt) under σ ≥1.5 blur or full scan carry no solid core: ~0%.
- Scatter below about 2.8 px marker radius needs a smaller `min_radius`
  (at 33% resolution F1 rose from 0% to ~50–60% with `min_radius: 1.5`).
- The dense synthetic record (2.3 px per day, heavy overlap) reaches 65% of
  vertices on clean images and degrades with blur; rendered-blur modelling of
  the stroke is not implemented.
- The vertex grid search takes about one minute per panel.
- Wrong values where the target is genuinely hidden are rare but not zero; they
  concentrate where two close hues meet under heavy JPEG beneath a legend.
  Review overlays at legends and crossings.

```bash
python scripts/stress_benchmark.py --seeds 3 4      # or: make stress
```

Synthetic figures are a stress test of the extractor, not an accuracy claim for
arbitrary papers.
