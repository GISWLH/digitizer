# Preflight and anchor suggestions

`preflight` decides, before any calibration, whether an image is worth
digitizing as a one-dimensional series. `suggest-anchors` proposes axis anchors.
Both are proposals for a reviewer; neither produces data.

## Preflight

Pixel features (on the image or `--plot-bounds`, downscaled to 1200 px):
paper colour, ink and colour-fill fractions, long straight lines (axes,
gridlines), connected pieces (markers, long curves, filled blobs), separate ink
runs per column (a series has about one per curve, a cloud many), polylines
that bend while keeping one run per column, and long ascending diagonals (1:1 or
regression lines). OCR text, when given, removes labels from the data ink and
adds meaning: aligned year or date labels and axis titles such as "Time (day)"
(a time axis), fit statistics and observed/estimated roles (model versus
observation), latitude/longitude labels (a map), running text and table
captions.

Verdicts are asymmetric. A wrong `reject` loses data; a wrong `manual` costs a
look. So a scatter is rejected only when the cloud geometry, model-versus-
observation evidence and the absence of a time axis agree; geometry alone gives
`manual`. Without OCR nothing is rejected. `confidence` is a rule margin, not
a probability.

### Measured on the evapo literature set (Nov 2026)

248 images: 145 crops behind accepted digitized CSVs, the 98 images of the
`pending_extraction` papers (labelled by eye from contact sheets, one
reviewer), and the evidence pages of the 1.1 field report. Apple Vision OCR.

| Label | n | reject | manual | digitize |
|---|---|---|---|---|
| Line plots (accepted + pending) | 169 | 0 | 58 | 111 |
| Scatter / model-vs-observation | 28 | 15 | 13 | 0 |
| Maps, contours, heatmaps | 24 | 11 | 13 | 0 |
| Diagrams, photos, covers | 14 | 3 | 11 | 0 |
| Text, tables, equations | 6 | 6 | 0 | 0 |

The thresholds were tuned on this set, so these are development numbers, not a
held-out estimate. Most of the 98 "pending" images were not scatter plots: a
quarter were genuine line plots, also preserved. Feature extraction takes about
0.1 s per image; Vision OCR about 0.5 s. Without OCR every verdict on the same
set is `manual` or `digitize`.

Known limits: dense daily dots and dense scatter clouds have the same geometry,
and a monthly model comparison with an R² legend looks like a regression plot;
both fall to `manual`. Box plots have no dedicated detector yet. A full page
with several panels is judged as one image; crop the panel first.

## Anchor suggestions

Labels around the plot box give values and positions: y labels by their
vertical centre, upright x labels by their centre, slanted x labels by the end
nearest the axis. A row of labels returned as one OCR item is split. Positions
snap to tick marks hanging off a drawn axis line, or to gridlines, within a
reach that depends on the label (tight for upright labels, about one character
height for slanted ones); a mark that disagrees with the consensus is undone.
A consensus line fit in pixels flags misread labels.

Measured against reviewed calibrations: on a 4600 px annual figure, y anchors
within 2.2 px and x anchors within 4 px for 11 of 12 years (the 2015 end label
12 px). On an Excel daily axis with 45° labels and no tick marks, x anchors are
1–6.5 px (under one day) from the vertex grid; the y axis, where four labels
were read, fits with R² 0.9996. Slanted labels without tick marks keep a
font-dependent offset of up to about one character height: for daily series
whose period is stated, calibrating from the curve's end vertices is more exact.
