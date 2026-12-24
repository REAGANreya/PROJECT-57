# Notebooks

Run in order. Each notebook reads the repository's data and project modules (`src/project57`), has Markdown explanations, and ends with findings. Outputs are stored in the files, so they can be read on GitHub without running anything.

| Notebook | Content |
|---|---|
| `01_exploratory_data_analysis.ipynb` | Structure, coverage, commodities, geography, retail vs wholesale, price distributions and flagged records, trends, seasonality, missing months, series density |
| `02_data_preparation_and_feature_engineering.ipynb` | Preparation checks, forecasting cases, the 54 features, target definition, leakage checks, as-of-origin protocol |
| `03_baseline_analysis.ipynb` | Naive and seasonal baselines by horizon, commodity and staleness; interpolation baselines on hidden months |
| `04_machine_learning_experiments.ipynb` | Candidate models, training protocol, what the models use, ablations of feature groups and target |
| `05_model_evaluation_and_comparison.ipynb` | Model comparison against baselines by horizon, commodity, market, data density; evidence gaps; recommendation |

**Execute** (standard library only, from the repository root):

```bash
export PYTHONPATH=src
python -m project57.nbexec notebooks/01_exploratory_data_analysis.ipynb   # rewrites the outputs in place
```

`project57.nbexec` is a small stand-in for `jupyter nbconvert --execute` that was needed because Jupyter is not installed in the build environment. The notebooks use only standard Python and `display()`, so they also open in Jupyter if it is installed (`pip install jupyter`). Charts are dependency-free SVG from `project57.reporting`.

Notebook 04 loads cached results from `reports/ml/` (about 11 minutes to recompute with `python -m project57 ml-experiment --out reports/ml --force`). The automated tests re-execute every notebook and check that the stored outputs are reproduced.

**`Untitled1.ipynb`** (repository root) is the earlier exploratory notebook. It is kept unchanged; notebook 01 covers the same questions and corrects its known problems (file-wide date gaps, mixed Retail and Wholesale series), so it is not duplicated here.
