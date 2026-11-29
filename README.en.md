<div align="center">

<img src="assets/brand/banner.svg" alt="Plotback — Figures in. Evidence out." width="100%">

### Read the numbers back out of scientific figures, and leave what you can't see empty.

[![CI](https://github.com/GISWLH/plotback/actions/workflows/test.yml/badge.svg)](https://github.com/GISWLH/plotback/actions)
[![Release](https://img.shields.io/github/v/release/GISWLH/plotback?color=0089de&label=release)](https://github.com/GISWLH/plotback/releases)
![Python](https://img.shields.io/badge/python-3.11%2B-142723)
![License](https://img.shields.io/badge/software-MIT-d9f99d)
[![Agent skill](https://img.shields.io/badge/agent%20skill-Claude%20Code%20%7C%20Codex-f54a8b)](SKILL.md)
[![Gallery](https://img.shields.io/badge/live-evidence%20gallery-0089de)](https://giswlh.github.io/plotback/)

[简体中文](README.md) · **English** · [日本語](README.ja.md)

[Gallery](https://giswlh.github.io/plotback/) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Scores](#every-score-including-the-failures) · [Agent skill](#use-it-from-your-ai-agent) · [Limits](#honest-limits)

</div>

<p align="center"><img src="assets/readme/hero.gif" alt="A real paper figure: the legend is masked, a scan line traces the measured NEE curve, and CSV rows fill in. Hidden hours show as empty rows." width="100%"></p>

<p align="center"><sub>Real run on Mayen et al. (2024), Fig. 5a (CC BY 4.0). Every blue sample and every CSV row comes from the published <a href="docs/cases/f05/data.csv">data.csv</a>.</sub></p>

A large share of published measurements exists only as curves in figures. Clicking points off them by hand is slow. Auto-tracers fill the gaps behind legends and crossing lines without telling you. **Plotback** extracts only the pixels it can see, records every gap, and ships each CSV with the evidence needed to check it. It runs as a CLI or as an AI-agent skill, and is built on [THU Digitizer](https://github.com/Rimagination/thu-digitizer).

<table>
<tr>
<td width="33%" valign="top">

**🎯 Legend-aware masks**<br>
Rectangles, polygons and per-series exclusions. They constrain both extraction and the residual check, so a legend swatch never becomes data.

</td>
<td width="33%" valign="top">

**🕳️ Hidden stays hidden**<br>
No interpolation, generative repair or reference values. A span hidden behind another line is an empty row, not a guess.

</td>
<td width="33%" valign="top">

**🧾 Evidence bundle**<br>
CSV, original, mask, overlay, rebuild from CSV, comparison, error estimates and SHA-256 provenance. Every number can be traced to a pixel.

</td>
</tr>
<tr>
<td valign="top">

**🌫️ Survives bad scans** <sup>v1.0</sup><br>
Paper + ink colour unmixing, rotation-aware frames and a per-day vertex fit. Held-out stress score: 28.3% → 87.1%.

</td>
<td valign="top">

**🤖 Agent-native**<br>
The repository root is a skill. Ask Claude Code or Codex to "digitize this figure" and get reviewed CSV plus evidence back.

</td>
<td valign="top">

**🎨 AI recolouring, audited**<br>
GPT image / Nano Banana can isolate one series. Measurements always come from the original pixels, never from the generated image.

</td>
</tr>
</table>

## Quick start

> Plotback was called *digitizer* until November 2026. The command, the Python package (`digitizer_core`) and the agent-skill name are still `digitizer` for now.

```bash
git clone https://github.com/GISWLH/plotback.git && cd plotback
python3 -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
python -m pip install -e '.[dev,pdf]'

digitizer extract --config benchmarks/flux/f05/config.json --out runs/demo
# runs/demo/ → data.csv, overlay.png, comparison.png, legend-overlay.png, report.json
```

The demo uses a bundled real figure and needs no API key. On your own figure:

```bash
digitizer render-pdf paper.pdf --page 4 --dpi 200 --out page4.png       # PDFs only
digitizer inspect page4.png --plot-bounds 80,30,950,650 --out figure.json
# review figure.json: axis anchors, target series, legend exclusions → "reviewed": true
digitizer extract --config figure.json --out runs/my-figure
```

`inspect` only proposes candidates (optional OCR: `pip install '.[ocr]'`, then `inspect --ocr`). A human or an agent confirms the axes, series and masks before extraction runs. This review step is deliberate. See [configuration](references/configuration.md).

## How it works

```mermaid
flowchart LR
    A["figure.png<br/>or PDF page"] --> B["inspect<br/>axis + legend candidates"]
    B --> C{"review<br/>anchors · series · masks"}
    C --> D["extract<br/>visible ink only"]
    D --> E[("data.csv<br/>gaps kept empty")]
    D --> F["overlay · rebuild<br/>comparison"]
    D --> G["report.json<br/>SHA-256 · errors"]
```

Every run writes this bundle. In the card below, the left panel is the paper figure. The right panel redraws `data.csv` over a faded copy of it, so registration errors are visible at a glance. Pink bands are spans that were left empty. The open circles are a blind expert's independent picks (see [how the raster panels were rated](#how-the-raster-panels-were-rated)).

<p align="center"><img src="docs/cases/f05/comparison.png" alt="Evidence card for f05: paper figure next to the CSV redrawn over a ghost of the original, with masked legend, empty spans and expert picks" width="100%"></p>

## Every score, including the failures

<p align="center"><img src="assets/readme/scoreboard.png" alt="Bar chart of every published score grouped by reference type, with a 90% threshold line" width="100%"></p>

| What was checked | Score | Against |
|---|---:|---|
| 11 frozen regression tasks (8 synthetic, 3 manuscript) | **98.20%** macro, 11/11 ≥ 90% | Frozen generating values |
| Nature Medicine heatmap, 578 cells + 94 saturated intervals | **98.79%** rounding-aware (84.60% raw) | Authors' supplementary workbook |
| Real FLUX cumulative NEE, two curves (f04) | **95.39%** | Independent PDF vector paths |
| Four raster-only salt-marsh panels (f05–f08) | **100%**, 284/284 (80–96% at a stricter ±0.25%) | Blind expert re-digitization · *new* |
| Dense daily FLUX panels (f01–f03), default config | 52–64% · challenge cases | Independent PDF vector paths |
| f02 / f03 with `vertex_step` (Stein, per day) | **95.9% / 92.9%** | Independent PDF vector paths |
| Stress test: 17 figure types × 13 degradations, held out | 28.3% → **87.1%** with v1.0 options | Synthetic truth |

Lines score the share of samples within 1% of the y-axis range. Missing samples count as misses. Scatter uses one-to-one F1. These are development benchmarks, not a guarantee for arbitrary figures. [Protocol](references/benchmark.md) · [FLUX protocol](references/flux-validation.md) · [Robustness study](references/robustness.md) · [Machine-readable results](benchmarks/results.json)

## Real papers, real failures

The FLUX set contains **8 panels and 12 curves from 2 papers**, including the ones that fail. These are digitization demonstrations, not new-station admissions. NEE, respiration and partitioned photosynthesis keep separate semantics.

<p align="center"><img src="docs/cases/f04/comparison.png" alt="Evidence card for f04: two cumulative NEE curves rebuilt from CSV at 95.39% against PDF vector paths" width="100%"></p>

| Case | Reference | Score | Data |
|---|---|---:|---|
| f01 · Peat grassland · daily NEE | PDF vector paths | 52.24% · challenge | [CSV](docs/cases/f01/data.csv) · [card](docs/cases/f01/comparison.png) |
| f02 · Peat grassland · respiration | PDF vector paths | 63.84% · challenge | [CSV](docs/cases/f02/data.csv) · [card](docs/cases/f02/comparison.png) |
| f03 · Peat grassland · gross photosynthesis | PDF vector paths | 53.87% · challenge | [CSV](docs/cases/f03/data.csv) · [card](docs/cases/f03/comparison.png) |
| f04 · Peat grassland · cumulative NEE | PDF vector paths | **95.39%** | [CSV](docs/cases/f04/data.csv) · [card](docs/cases/f04/comparison.png) |
| f05 · Salt-marsh measured NEE · winter | Blind expert | **100% · 64/64** | [CSV](docs/cases/f05/data.csv) · [card](docs/cases/f05/comparison.png) · [reference](benchmarks/flux/f05/expert_reference.csv) |
| f06 · Salt-marsh measured NEE · spring | Blind expert | **100% · 74/74** | [CSV](docs/cases/f06/data.csv) · [card](docs/cases/f06/comparison.png) · [reference](benchmarks/flux/f06/expert_reference.csv) |
| f07 · Salt-marsh measured NEE · summer | Blind expert | **100% · 75/75** | [CSV](docs/cases/f07/data.csv) · [card](docs/cases/f07/comparison.png) · [reference](benchmarks/flux/f07/expert_reference.csv) |
| f08 · Salt-marsh measured NEE · fall | Blind expert | **100% · 71/71** | [CSV](docs/cases/f08/data.csv) · [card](docs/cases/f08/comparison.png) · [reference](benchmarks/flux/f08/expert_reference.csv) |

The peat-grassland daily series include gap filling, and Reco/GEP are partitioned estimates. They are not labelled as directly measured observations.

### How the raster panels were rated

Mayen et al. (2024) publish Fig. 5 only as a raster, and the author data are available on request only, so f05–f08 and a02 were previously **unscored**. They are now scored against a **blind expert re-digitization**, the standard check when no source data exist:

1. **Blind.** An independent reviewer (a separate AI agent working as a digitization expert) never saw the extractor's configuration, CSV, overlays or scores. It worked only from the full paper figure.
2. **Independent calibration.** Axis maps were fitted from the figure's own tick marks and gridlines, separately for each panel (fit residuals ≤ 0.36 px; ticks and gridlines agree within 0.03 px).
3. **Fixed sample hours.** Each panel was sampled at 0.25 h, 0.50 h … 23.75 h. Every pick was verified on ≥ 4× zoomed crops with crosshairs. Positions where the blue line is covered by another line or the legend were marked *hidden* and left empty.
4. **Same rule as everywhere else.** A sample counts as a hit if the extractor's value lies within 1% of the y-axis range of the expert's value. If the extractor left an expert-visible sample empty, it is a miss. Expert-hidden samples are excluded.

| Panel | Expert-visible | Hits (±1%) | Median error | Max error | Within ±0.25% | Expert-hidden / extractor values there |
|---|---:|---:|---:|---:|---:|---:|
| f05 · winter | 64 | **64** | 0.015 | 0.054 | 95.3% | 31 / 23 |
| f06 · spring | 74 | **74** | 0.019 | 0.116 | 79.7% | 21 / 16 |
| f07 · summer | 75 | **75** | 0.012 | 0.085 | 96.0% | 20 / 12 |
| f08 · fall | 71 | **71** | 0.014 | 0.072 | 93.0% | 24 / 15 |

Errors are in µmol m⁻² s⁻¹. The ±1% tolerance is 0.16, and one pixel is 0.028. All 284 expert-visible samples agree, with a median gap of about half a pixel. A perfect score at ±1% is partly a ceiling effect, so the ±0.25% column (about 1 px) shows how close the two digitizations really are. The expert hid 96 positions where a dashed line covers part of the blue stroke. At 66 of them the extractor still reported a value. Each of those values sits on visible blue ink, never on the dashes, but partial cover may shift its centre, so these positions are not scored either way. a02, the AI-assisted route on the same panel, scores **96.88%**: it left 2 of 64 samples empty and got the other 62 right. Plain extraction got all 64.

This measures **agreement between two independent digitizations of the same raster**. It is not accuracy against author data, and it is reported separately from the PDF-vector scores. The reference, calibration and reviewer notes are in [`benchmarks/flux/expert/`](benchmarks/flux/expert/) and in each `benchmarks/flux/f0x/expert_reference.csv`. They are hash-pinned in `provenance.json`, and the reviewer's scripts in that folder regenerate them byte-for-byte.

## v1.0: survives blur, JPEG and skewed scans

Figures in the literature are blurred, JPEG-compressed, rendered at low DPI, colour-shifted in print or scanned at an angle. Four **opt-in** options lift the held-out stress score from **28.3% to 87.1%** (cases ≥ 90%: 72 → 344 of 442). The frozen regression score is unchanged at 98.20%.

| Option | What it does |
|---|---|
| `colour_model: "unmix"` | Models pixels as paper + α × ink. Snaps to the observed ink colour, and declared series compete by maximum likelihood. Black/grey axis ink never counts toward a coloured series. |
| `[x_px, y_px, value]` anchors | Rotation- and shear-aware frame calibration, without resampling the source |
| `audit_policy: "per_point"` | The scatter audit withholds only the doubtful point |
| `vertex_step` | Fits one value per declared sample (e.g. per day) by rendering the thick polyline. On f02/f03, Stein days within 1% rise from 52.7%/35.6% to **95.9%/92.9%**. Hidden days stay missing. |

[Protocol, per-case results and limitations](references/robustness.md) · [Configuration](references/configuration.md#degradation-robust-options-opt-in) · `make stress`

## AI-assisted fill-and-extract (optional)

**Mask legends and clutter → colour one target red → verify against original pixels → THU extraction → grid CSV.** The [paper-figure-csv-ai skill](skills/paper-figure-csv-ai/SKILL.md) ships versioned prompts, source/output hashes, reviewed registration and offline replay. The AI only supplies a selection. Every value is measured on the original.

<p align="center"><img src="docs/ai/a02/process.png" alt="Real FLUX: legend mask, AI colouring, source verification, grid and CSV reconstruction" width="100%"></p>

| Case | Model and target | AI-assisted | Direct THU | Process and data |
|---|---|---:|---:|---|
| a01 · Same-colour markers and fit | GPT · blue markers | **96.77% F1**, 15/16 | 96.77% | [Process](docs/ai/a01/process.png) · [CSV](docs/ai/a01/data.csv) |
| a02 · Real salt-marsh NEE (f05) | GPT · blue line apart from band and estimates | **96.88%, 62/64** (blind expert) | 100%, 64/64 | [Process](docs/ai/a02/process.png) · [Grid CSV](docs/ai/a02/grid.csv) |
| a03 · Real peat-grassland cumulative NEE | Nano Banana Pro · Stein blue line | **97.51%**, 391/401 | 97.51% | [Process](docs/ai/a03/process.png) · [CSV](docs/ai/a03/data.csv) |

One live generation per prompt (APIYI, 2026-10-13). This is neither a model ranking nor evidence that recolouring improves accuracy. In these cases it did not. The scores are excluded from the 11-case regression macro.

<details>
<summary><b>Prompt A/B, grid extraction and offline replay</b></summary>

<br>

The old instruction "make the target red and keep the rest unchanged" leaves the original red distractors in place. The new prompt specifies **one series, locked geometry, removal of legends and unrelated curves/bands/error bars, preserved calibration marks, and no invented hidden data**. In an A/B on identical input, the red-pixel fraction unsupported by the original target colour fell from **34.81% → 18.87%**. This is a cleanup diagnostic, **not accuracy**, and numeric columns fell from 788 to 759. [New prompt](docs/ai/a02/prompt.txt) · [Legacy prompt](docs/ai/a02/legacy-prompt.txt)

![Old versus new prompt, same input and model](docs/ai/a02/prompt-ab.png)

Line grids sample the nearest original column at fixed x positions and never interpolate across occlusions. The heatmap grid keeps labels, colour calibration and saturated intervals across **32 × 21 = 672** cells, read from the original colours.

![Real-paper heatmap: original, calibrated grid and cell extraction](docs/ai/grid/process.png)

```bash
python -m pip install -e '.[ai,dev,pdf]'
python scripts/validate_ai.py --require-90        # free offline replay of saved model outputs
digitizer grid --config benchmarks/flux/f05/config.json --columns 49 --out runs/line-grid
digitizer grid --config benchmarks/cases/p01/config.json --out runs/heatmap-grid
# ai-edit makes paid calls for new figures only when you run it explicitly
```

[Method, live calls and offline replay](references/ai-workflow.md) · [All AI results](benchmarks/ai/results.json)

</details>

## Use it from your AI agent

The repository root is the skill package ([`SKILL.md`](SKILL.md)); its skill name is still `digitizer`.

```bash
git clone https://github.com/GISWLH/plotback.git ~/.claude/skills/digitizer   # Claude Code
git clone https://github.com/GISWLH/plotback.git ~/.codex/skills/digitizer    # Codex
```

Then ask:

> Use $digitizer on this paper figure. Review axes, series and legend masks; export CSV and comparison images. Leave occluded data missing, distinguish measured from estimated quantities, and report no accuracy without an independent reference.

## Honest limits

| Input / chart | Support |
|---|---|
| PNG / JPEG / PDF panels | PDFs are rendered first; calibration is always reviewed |
| Lines / scatter | Visible-pixel tracing. Fully overlapping or hidden data cannot be recovered. |
| Bars / heatmaps | Inherited THU routes. Bars support only global rectangular exclusions; saturated heatmap ends remain intervals. |
| Automation | Human or agent visual review. Not an unsupervised zero-review extractor. |

`extraction_error` estimates pixel and calibration uncertainty, not measured accuracy. Dense, crossing daily series still have large errors, and they are published as [challenge cases](#real-papers-real-failures) rather than hidden.

## Contribute

The most valuable contribution is a real paper figure **with independent reference values**, especially dense crossings and same-colour series. [Submit a figure](https://github.com/GISWLH/plotback/issues/new?template=figure.yml) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md)

## Cite, sources and licenses

```bibtex
@software{plotback_2026,
  author  = {GISWLH},
  title   = {Plotback: legend-aware scientific figure digitization},
  version = {1.0.0},
  year    = {2026},
  url     = {https://github.com/GISWLH/plotback}
}
```

The software is MIT-licensed, and the core digitization engines come from THU Digitizer. Figure licenses are separate: Mayen et al. (2024) is CC BY 4.0, while the Veenendaal et al. (2007) figures and adapted evidence are **CC BY-NC-SA 2.5**, not MIT. Please cite both the software and the papers whose figures you use. [Figure provenance](benchmarks/SOURCES.md) · [THU attribution](THIRD_PARTY_NOTICES.md) · [CITATION.cff](CITATION.cff) · [Brand artwork](design/README.md)

<div align="center">

<a href="https://star-history.com/#GISWLH/plotback&Date"><img src="https://api.star-history.com/svg?repos=GISWLH/plotback&type=Date" alt="Star history" width="560"></a>

<sub>If Plotback saved you an afternoon of clicking points, a ⭐ helps other researchers find it.</sub>

</div>
