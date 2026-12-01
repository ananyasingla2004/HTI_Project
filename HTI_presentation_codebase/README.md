# Endterm presentation: analysis and deck generation

Everything used to produce the endterm results, figures and slides. All outputs can be regenerated from the
exported study data.

## Contents

| Path | What it is |
|---|---|
| `scenarios.py` | Frozen study stimuli and the scoring rule. The analysis imports it to score answers and loss-cap violations |
| `data/data_collected/` | Exported study data: `sessions.csv`, `trials.csv`, `workload.csv` |
| `analysis/analysis.py` | Full analysis: preprocessing, pre-registered paired contrasts with Holm correction, bootstrap CIs, reliance (switch) measures, logistic models with participant-clustered SEs, exploratory factors, and all figures |
| `analysis/output/results.json` | Every number reported in the slides |
| `analysis/output/*.csv` | Tables: results by condition, TLX subscales, error type and experience breakdowns, model coefficients |
| `analysis/output/figures/` | Figures with titles (for reports) |
| `analysis/output/figures/deck/` | The same figures without titles (the slide title carries the message) |
| `project_overview.html` / `.png` | One-page visual summary of the project (tall poster) |
| `project_slide.html` / `.png` | 16:9 protocol slide (used as slide 4) |
| `presentation/render_visuals.sh` | Renders the two HTML visuals to PNG with headless Chrome |
| `presentation/build_deck.py` | Builds `HTI_Endterm.pptx`: 10 slides, 4 backups and speaker notes, numbers read from `results.json` |
| `presentation/HTI_Endterm.pptx` | The generated deck |
| `presentation/HTI_Endterm_preview.pdf` | PDF export of the deck from PowerPoint |
| `presentation/SLIDE_CONTENT.md` | Slide-by-slide content, rubric mapping, Q&A preparation and the full speaker script |

## Requirements

- Python 3.10+ with `numpy`, `pandas`, `scipy`, `matplotlib`, `Pillow`, `python-pptx` (`pip install -r requirements.txt`)
- Google Chrome, only for `render_visuals.sh`

## Regenerate everything

Run from the project root, in this order:

```bash
pip install -r requirements.txt
```
```bash
python3 analysis/analysis.py
```
```bash
bash presentation/render_visuals.sh
```
```bash
python3 presentation/build_deck.py
```

1. `analysis.py` reads the CSVs and writes `analysis/output/` (results, tables, figures).
2. `render_visuals.sh` re-renders the protocol slide and the overview poster from their HTML.
3. `build_deck.py` assembles the deck from the figures, `project_slide.png` and `results.json`.

`build_deck.py` overwrites `HTI_Endterm.pptx`, so make manual edits in PowerPoint only after the final build, or
put them into the script.

## Analysis notes

- Analysis set: the 46 completed sessions. The 1 aborted session is excluded and reported.
- The participant is the unit of analysis. Trials are averaged per participant before paired tests.
- **Primary:** Raw NASA-TLX, C − B; paired t-test, 95% CI, d_z, bootstrap CI.
- **Secondary family (Holm-corrected):** accuracy C − B, TLX B − A, accuracy B − A.
- **Reliance:**
  - beneficial uptake = initially wrong and advice right → final matches the advice;
  - harmful switch = initially right and advice wrong → final matches the advice.
  Pooled rates use participant-cluster bootstrap CIs.
- **Models:** logistic regression by Newton–Raphson with cluster-robust (sandwich) SEs. No statsmodels needed.
- The random seed is fixed (`20261201`), so bootstrap intervals are reproducible.
