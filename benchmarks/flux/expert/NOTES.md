> **Record of the blind reviewer.** Written by an independent AI agent briefed as a figure-digitization
> expert, with no access to the extractor's configs, CSVs, overlays or scores. The canonical references are
> `benchmarks/flux/f0x/expert_reference.csv`, hash-pinned in each `provenance.json`. Only the four
> `verification/*_final_overview.png` images are committed. To regenerate every zoom strip and byte-identical
> CSVs and calibration in this folder, run `python calibrate.py && python extract.py && python sample.py final`.

# Blind expert reference: Mayen et al. (2024) Fig. 5, measured NEE (solid blue line)

Panels: f05 = (a) winter, f06 = (b) spring, f07 = (c) summer, f08 = (d) fall.
Source image: `benchmarks/flux/context/mayen-figure5.png` (2066x1356). The only other files read were
`benchmarks/flux/f05..f08/provenance.json`, for the crop boxes. No other tool's output was opened, listed or used.
The repo's `digitizer` CLI and `digitizer_core` were not used.

## Files

| file | content |
|---|---|
| `f05..f08_expert_reference.csv` | `hour,flux_umol_m2_s,visible,pixel_x,pixel_y,uncertainty_umol,note`, 95 rows each (h = 0.25..23.75) |
| `calibration.json` | tick and gridline pixel positions, fitted maps and residuals for each panel and axis |
| `verification/*_review_auto_*.png` | 8x zooms (2 h per strip) of the automatic candidates I reviewed (before the expert overrides) |
| `verification/*_final_*.png` | the same strips after the overrides, i.e. exactly what is in the CSVs |
| `verification/*_final_overview.png` | 2x overview of each panel with all final picks |
| `verification/*_ends_start/end.png` | 10x zooms of the line start and end (used to set the line extent) |
| `verification/superseded_r2_6x/` | first-round 6x review images (earlier rule version, kept for the record) |
| `calibrate.py`, `extract.py`, `sample.py`, `overrides.py`, `prof.py` | the scripts (numpy/Pillow only) |

**Pixel convention**: `pixel_x` and `pixel_y` are full-figure coordinates. Integer *i* is the **centre** of
pixel column or row *i*, so the pixel spans [i-0.5, i+0.5]. Gridline and tick positions in `calibration.json`
use the same convention. To get crop-local coordinates, subtract the crop origin, e.g. (1097, 661) for f08.

## Method

### 1. Calibration (independent for each panel)
- **Frames**: left panels x = 127-128 to 1083-1084 and right panels x = 1107-1108 to 2063-2064. Upper panels
  y = 72 to 642-643 and lower panels y = 737 to 1308-1309.
- **Centre finding**: a sub-pixel centroid of neutral-gray darkness (255 - mean RGB, saturation < 12) in a
  ±4 px window, after subtracting the baseline. This ignores the coloured band and lines.
  - Vertical gridlines were measured in rows free of band and lines inside each panel. For panel (a) only the
    rows above the band were used, because the legend contaminates the lower rows near 20 h and 22 h.
  - Horizontal gridlines were measured in columns left and right of the data.
  - Tick marks were measured outside the frames: y ticks at x = 115-125 for both rows, and x ticks at
    y = 1311-1319 under the lower panels.
- **Points used**:
  - x: 6 major gridlines (02-22 h) and 7 minor gridlines (00-24 h). The lower panels add 6 tick marks, giving
    13-19 points.
  - y: 4 major gridlines (4, 0, -4, -8) and 4 minor gridlines (2, -2, -6, -10). The left panels add 4 tick
    marks, giving 8-12 points.
  - All maps are linear least-squares fits.
- **Ticks and gridlines agree to within 0.03 px everywhere.**

| panel | x: px per hour | x max/rms residual (px) | y: px per unit | y max/rms residual (px) |
|---|---|---|---|---|
| f05 | 36.537 | 0.24 / 0.16 | -35.601 | 0.25 / 0.18 |
| f06 | 36.544 | 0.36 / 0.19 | -35.592 | 0.27 / 0.18 |
| f07 | 36.538 | 0.25 / 0.15 | -35.592 | 0.35 / 0.15 |
| f08 | 36.544 | 0.36 / 0.19 | -35.601 | 0.30 / 0.16 |

- The residuals are consistent with renderer pixel snapping of the 1-2 px gridlines.
- One pixel in y is 0.0281 µmol m⁻² s⁻¹. One pixel in x is 0.0274 h.
- The zero-flux gridline centroid is at y = 225.00 (upper panels) and y = 890.67 (lower panels). The fitted
  maps put zero flux at y = 225.15-225.19 and 890.62-890.64. h = 0 maps to x = 170.0 (left panels) and
  x = 1150.05-1150.09 (right panels).

### 2. Line detection
- **Colours**:
  - The data line is pure (0,0,255), about 4.7 px thick perpendicular to the line. This is the median over
    ~1700 clean columns, nearly independent of slope.
  - The SD band is (204,204,255).
  - The legend key line is a different blue, (47,85,151), and was excluded. Panel (a)'s legend box was also
    masked.
- **Layering**: the red NEE_marsh, black Reco and green GPP dashes are all drawn on top of the blue line, so
  wherever they overlap it the blue is hidden, not merely tinted.
- **Coverage weight**: blue score s = (B - max(R,G))/255, and weight w = clip((s-0.2)/0.8, 0, 1), which is
  the coverage relative to the band.
- **Run selection**: in each pixel column, runs with s ≥ 0.40 were found. The run continuous with the
  neighbouring columns was tracked outwards from a clean seed column.
- **Column centre**: the w-weighted centroid over the run ±2 px.
- **Sample position**: at each h, x = (h - c)/m was computed and the centres of the two nearest columns were
  linearly interpolated.
- **Split runs**: no visible pick sits in a column where the blue stroke is split into two runs.

### 3. Visibility rule (automatic proposal, then checked by eye)
For each column I measured the visible effective thickness `eff` (Σw) and the expected vertical thickness
E = 4.7·sqrt(1+k²), where k is the local slope from neighbouring clean columns. I also checked whether the
pixels just above and below the run are band or white (clean) or occluder colours.
- **clean**: both edges clean → visible. Uncertainty = E/2.
- **touch**: one edge abuts a dash, but at most max(1.0 px, 0.12·E) of the thickness is lost.
  - Status: visible.
  - Uncertainty = E/2 + (E - eff)/2 + 0.3 px. The middle term bounds the centroid shift from the lost edge.
- **covered**: more is lost, both edges are lost, or there is no blue at all → `hidden`.
- **mixed column pair**: if only one of the two columns is acceptable and it is the nearer one, it is used
  alone (with +0.2 px uncertainty) and noted ("nearest column only"). Otherwise the position is `hidden`.
- **Line extent**: all four lines start at h = 0 (at the band's left edge, partly under the first red dash)
  and end at h ≈ 23.83 (the band's right edge, under red or black dashes). See `verification/*_ends_*.png`.
  **No sampled position (0.25-23.75) lies outside a line, so `outside` = 0 in all panels.**

### 4. Expert verification
- Every strip of every panel (12 per panel, 8x zoom, crosshairs and uncertainty bars drawn) was viewed,
  together with the four 10x end zooms and the 2x overviews.
- Every `touch`, `covered` or borderline position was also checked with a per-column pixel-class profile
  (`prof.py`, which labels each pixel as blue core, blue anti-alias, red, red/blue mix, black, green or band).
- This included all steep morning and evening transitions and every peak and V in the noisy troughs.
- No visible pick was found off the line centre, on the band, on a dashed line or on the legend.
- The tracker never jumped to another line.
- The corrections are all visibility decisions where I overrode the automatic rule.

## Corrections (expert overrides of the automatic rule)

| panel | hour | auto | final | reason |
|---|---|---|---|---|
| f05 | 1.25 | hidden | visible (unc 3.0 px = 0.084) | The line is fully visible up to the left end of a red dash. The automatic rule rejected column 216 by 1.2 px only because its bottom anti-alias pixel mixes with the dash end-cap. The value is the interpolation of columns 215 and 216. |
| f05 | 4.00 | hidden | visible (unc 3.2 px = 0.090) | The 4 px blue core and a crisp top edge are fully visible. Only the bottom anti-alias fringe (~1 px) merges with the green GPP dash below, so the rule missed by 0.04 px. |
| f05 | 12.75 | visible | hidden | This is the apex of a small peak, and its top edge runs into the red dash. The peak maximum cannot be seen, and the slope-based E underestimates the thickness at an apex. |
| f06 | 11.75 | visible | hidden | Red pixels sit directly on the blue core at the top of the column run (columns 1579-1580). The visible thickness is ~1.5 px less than in the neighbouring columns, so the centroid would be biased low. |
| f07 | 12.75 | visible | hidden | The bottom of the column run goes straight into the red dash, and the V tip continues underneath it (blue reappears below the dash in columns 632-635). The centroid would be biased high. |

## Flagged positions (kept visible, with widened uncertainty)
At these positions one edge of the blue line touches a dashed line and its anti-alias fringe is partly lost.
Each was viewed in the zooms and pixel profiles, and the visible thickness was within ~1 px of the clean
thickness.

- f05: 1.75, 2, 4.25, 4.5, 4.75, 7.5\*, 10.5, 11.25, 14.5, 17.75, 20, 20.25, 21, 21.25\*, 21.5
- f06: 1.25, 1.5, 2, 2.75, 3, 5.5, 8, 8.5\*, 9, 13.25, 13.75, 14.5, 21.75, 22.25, 22.5, 22.75
- f07: 2.25, 6.5, 8.5, 9.25, 9.5, 12.25, 12.5, 17.5, 18.25, 21.25, 21.75, 23.25
- f08: 0.25, 0.5, 0.75, 7, 7.25, 9.75\*, 10.25, 11.25, 11.5, 13.5, 19, 20.25

(\* = only the nearer of the two columns was usable.)

The positions closest to my thresholds, where a different expert might decide the other way, are:
- **f05 6.5**: hidden, but the closest call. Red covers ~1.2 px of the top.
- **f08 20.25**: visible, though the top ~0.9 px is under red.
- **f05 21.25**: visible, using the nearer column only.
- **f08 9.75**: visible, using the nearer column only. The red dash slides over the bottom edge.
- **f06 9.0 and f07 18.25**: visible. These are steep columns touching a dash end.

## Counts

| panel | visible | hidden | outside | of which "touch" (widened unc.) |
|---|---|---|---|---|
| f05 winter | 64 | 31 | 0 | 15 |
| f06 spring | 74 | 21 | 0 | 16 |
| f07 summer | 75 | 20 | 0 | 12 |
| f08 fall | 71 | 24 | 0 | 12 |

Hidden spans:
- f05: 0.25-0.75, 1.5, 6.5-7.25, 7.75-8, 9.75-10.25, 12, 12.75, 13.75-14, 14.75, 17-17.25, 20.5-20.75, 21.75-23.75
- f06: 0.25-0.75, 5-5.25, 7.75, 9.75, 11.75, 12.25-12.5, 13, 13.5, 18-18.5, 19, 22, 23-23.75
- f07: 0.25-0.75, 1.5-2, 5.5, 6-6.25, 8.75, 12.75, 17.75-18, 21.5, 22.25-23, 23.5-23.75
- f08: 7.5-8, 9.25, 10, 11, 12-12.5, 16-16.25, 19.5-20, 21-21.75, 22.25-23, 23.5-23.75

Most hidden positions are on the night-time plateaus, where the blue line runs along the red NEE_marsh and
black Reco dashes, and at the points where the transitions cross red dashes. No hidden span was interpolated.

**Uncertainty** (1σ-like half-width, µmol m⁻² s⁻¹):

| | median | range |
|---|---|---|
| all panels | 0.080 (p90 0.141) | |
| f05 | 0.080 | 0.066-0.187 |
| f06 | 0.085 | 0.066-0.251 |
| f07 | 0.082 | 0.066-0.229 |
| f08 | 0.076 | 0.066-0.162 |

The floor of 0.066 is half of a flat 4.7 px stroke. The largest values come from steep transition and trough
columns, where the vertical extent of the stroke is 10-18 px.

## Honest reliability assessment
- **Calibration**: very solid. There are 8-19 points per axis, the fits are linear with residuals ≤ 0.36 px,
  and ticks and gridlines agree to within 0.03 px. The calibration contributes ≤ 0.01 µmol in y and ≤ 0.01 h
  in x.
- **Flat and gently sloping sections**: the centroid of a 4.7 px anti-aliased stroke is repeatable to a few
  tenths of a pixel (≈ 0.01 µmol). The reported half-thickness uncertainty (≈ 0.066) is deliberately
  conservative; the true centre-finding error there is probably 3-5 times smaller.
- **Steep transitions** (|slope| up to ~3 px/px):
  - The reported value is the vertical centre of the stroke in that column, as specified. It is very sensitive
    to x: an x error of 0.3 px moves y by up to ~1 px (0.03 µmol).
  - A scorer whose x mapping differs by a fraction of a pixel will see differences of that size. The widened
    uncertainty (E/2 grows with slope) covers this.
- **Noisy troughs**:
  - The underlying data has many more vertices than the 15-min grid (vertex spacing ≈ 6 px, which looks like
    10-min data), so many sample positions fall on short zig-zag segments, peaks or V's.
  - At a sharp vertex, the column centre of the thick stroke lies inside the vertex, by up to roughly half the
    stroke's vertical extent, relative to the polyline vertex itself.
  - The reference describes the drawn stroke, not the hidden data vertices, and cannot do better.
- **Visibility decisions**: the visible/hidden split near dashed lines is a judgement call. The rule (accept
  ≤ ~1 px of lost thickness when one edge is clean) is documented above and was checked by eye at every
  position. I expect another careful expert to differ on perhaps 3-6 positions per panel (the borderline list
  above), but not on the values of the clearly visible picks.
- **Overall**: I consider the visible values reliable to about ±0.03 µmol on flat parts and about ±0.1 µmol on
  the steepest parts. The `uncertainty_umol` column bounds these generously.
- **Scope**: the reference is of the drawn figure only. Per the provenance note, no independent data exist to
  validate it against the authors' raw numbers.
