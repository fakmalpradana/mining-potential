# Mining potential: ML mineral potential mapping from Tellus data

**EARTH 5014 Machine Learning Applications to Earth System Problems (2026–27), Option D**
Team: Hyatma, Gavin, Lanbai, Akmal (coordinator)

We map gold prospectivity in Northern Ireland from the Tellus airborne geophysics and soil geochemistry surveys, using a streamlined machine-learning workflow. Presentation given on **4 December 2026**; report (1,200 ± 20% words + notebook appendix) due **17 December 2026**.

## Project summary

Can Tellus geochemistry and geophysics, with lithology, separate ground near known gold from distal ground in areas the model has never seen, and which geological signals carry it?

Each soil site is labelled by its distance to the nearest of 62 known gold occurrences (GSNI, to 2000): within 1 km is positive (84 sites), beyond 5 km is background (5,616 sites), and the 1–5 km ring (733 sites) is left out because glacial transport smeared the soil signal. A random forest and a logistic regression are compared on 10 km spatial blocks (5 folds), so every score is on unseen ground.

### Research questions

1. **RQ1** How well does a non-linear random forest rank held-out ground compared with a linear logistic regression?
2. **RQ2** Which layers drive the prediction of gold prospectivity?

### Main results

| Result | Value |
| --- | --- |
| PR-AUC, mean of 5 spatial folds | RF 0.35 vs LR 0.16 (random 0.015) |
| Final RF (18 features), out-of-fold | ROC-AUC 0.92, PR-AUC 0.22 |
| Known gold sites in the top 10% of ranked sites | 75% (63 of 84), precision 11% |
| Top drivers (permutation importance) | gravity, rock class, magnetics (TMI), K, conductivity |

At this survey scale the model recognises the host terrane (Dalradian metamorphic rocks in the north-west), not the veins and faults that control the gold. The map is a screening layer for follow-up sampling, not a drill-target list.

### Exploratory analyses

- **Rock type from geophysics** (Gavin): a random forest classifies bedrock from the airborne data on 20 km spatial blocks.
- **Soil geochemistry** (Lanbai): k-means and PCA on surface and deep soil pathfinder elements.
- **Soil arsenic regression** (Akmal, first pass): random vs spatial cross-validation, ablations and a hidden-deposit test.

### Data

| Dataset | Use |
| --- | --- |
| Tellus airborne geophysics (magnetics, radiometrics, EM) | Features |
| Tellus rural soil geochemistry (aqua regia, near-total, fire assay) | Features and exploratory analysis |
| GSNI mineral occurrences (to 2000) | Gold labels |
| GSNI 1:250k bedrock geology and faults | Rock class, distance to faults |
| OSNI 50 m DTM | Elevation and slope |
| EIGEN-6C4 global gravity model (ICGEM) | Regional Bouguer gravity |

Download instructions: [`data/raw/README.md`](data/raw/README.md).

### Notebooks

| Notebook | Content |
| --- | --- |
| `notebooks/akmal_gold_prospectivity.ipynb` | Gold labels, LR vs RF, feature pruning, prospectivity map, confusion matrix |
| `notebooks/akmal_decision.ipynb` | Spatial blocks and folds, soil arsenic models, ablations, hidden-deposit test |
| `notebooks/akmal.ipynb` | Working notebook for the core model |
| `notebooks/gavin_01_geophysical_features.ipynb` | Geophysical rasters to 250 m features |
| `notebooks/gavin_02_bedrock_classification.ipynb` | Bedrock classification from geophysics |
| `notebooks/lanbai-Copy1.ipynb`, `notebooks/lanbai-Copy1 (1).ipynb` | Soil geochemistry, k-means and PCA |
| `main-combine.ipynb` | All team notebooks combined in the order of the presentation |
| `main.ipynb` | Report appendix, assembled at the end |

## Team and responsibilities

| Member | Role | Main outputs |
| --- | --- | --- |
| Hyatma | Data provider and science lead | Raw data, GIS layers, sense check, Figure 4, introduction and discussion |
| Gavin | Geophysics processing | Feature tables, rock classification, Figures 1–2 |
| Lanbai | Geochemistry and exploratory analysis | Clean geochemistry, EDA, element loop, Figure 5 |
| Akmal | Model and validation owner, coordinator | Spatial blocks, `models.py`, core model, potential map, Figure 3, `main.ipynb` |

The full plan, task board and deadlines are in [`docs/Option_D_Work_Plan.docx`](docs/Option_D_Work_Plan.docx). Each member has a personal guide in `docs/Guide_<Name>.pdf` with a to-do checklist, step-by-step instructions and an output checklist. The overall flowchart is [`docs/Option_D_Flowchart.png`](docs/Option_D_Flowchart.png).

## Repository structure

```
mining-potential/
├── data/
│   ├── raw/                raw downloads (on Drive, git-ignored)
│   └── processed/          hand-over files; large rasters and tables stay on Drive
├── src/
│   ├── models.py           shared model functions
│   └── check_contract.py   checks a hand-over file against the data contract
├── scripts/                scripts that build the geochemistry and GIS layers
├── notebooks/              analysis notebooks (see the table above)
├── main-combine.ipynb      team notebooks combined in presentation order
├── main.ipynb              report appendix
├── figures/                report figures; figures/slides holds presentation figures
├── report/                 report sections, one file per member
├── docs/                   work plan, personal guides, flowchart, notes
└── tests/                  unit tests run by CI
```

## Getting started

```bash
git clone https://github.com/fakmalpradana/mining-potential.git
cd mining-potential
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q                          # should pass before you start
git checkout -b <your-name>        # hyatma, gavin, lanbai or akmal
```

Then copy the data you need from the shared Drive into `data/raw/` and `data/processed/`, open `notebooks/<your-name>.ipynb`, and follow your guide.

## Working together

1. **One branch per member.** Work on `hyatma`, `gavin`, `lanbai` or `akmal`, never directly on `main`.
2. **Open a pull request to `main`** when a step is done. Akmal reviews and merges after CI passes.
3. **Large data stays on the Drive.** `.tif`, `.gpkg` and `.parquet` are git-ignored; small `.csv` results are committed.
4. **Check every hand-over file** before you report it:
   ```bash
   python src/check_contract.py data/processed/<file>
   ```
5. **Notebook outputs may be committed**, so results stay visible for the report appendix.
6. **Report in the team chat** with `[DONE #<task number>] <file> → <recipient>` and update the task board. Blocked? Tell Akmal at least one day before the deadline.

### Using the shared model functions

```python
from src.models import FEATURES, FEATURES_FULL, fit_evaluate, predict_grid, to_raster

out = fit_evaluate(df, target="as_log", features=FEATURES_FULL, model="rf", task="reg")
out["scores"]       # fold, rmse, r2
out["oof"]          # sample_id, y_true, y_pred
out["importance"]   # feature, importance_mean, importance_std

grid_pred = predict_grid(df, "as_log", FEATURES_FULL, grid_df, model="rf")   # cell_id, y_pred
to_raster(grid_pred, "y_pred", "data/processed/potential_as_band1.tif")
```

`df` must contain the feature columns, the target and a `fold` column (from `sample_folds.parquet` or `grid_folds.parquet`). Models: `lr` (linear or logistic regression), `dt` (decision tree) and `rf` (random forest) for both `task="reg"` and `task="clf"`; k-means through `fit_kmeans` and `kmeans_ari`.

## Continuous integration

Every push and pull request runs [`.github/workflows/ci.yml`](.github/workflows/ci.yml):

| Step | What it checks |
| --- | --- |
| Lint | `ruff check src tests` |
| Notebooks | every `.ipynb` is valid JSON |
| Unit tests | the locked `models.py` interface and the contract checker still behave as agreed |
| Data contract | every committed hand-over file in `data/processed/` matches Section 9 |

A red CI means the change would break someone else's work: fix it before merging.

## Data licence

Tellus and GSNI geology data © Geological Survey of Northern Ireland, used under the UK Open Government Licence. Gravity computed from EIGEN-6C4 (Förste et al., 2014) via the ICGEM Calculation Service, GFZ Potsdam.
