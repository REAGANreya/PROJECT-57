# Project 57: Uganda food price model and trend dashboard

Project 57 uses the WFP Uganda food price data to (1) train and evaluate a machine-learning model that estimates and forecasts monthly food prices, and (2) provide a Streamlit app with two parts: a price estimate from the saved model and a historical price trend dashboard.

## Objectives

1. A trained, evaluated model that estimates the price (UGX per unit) of a food commodity in a market, for Retail or Wholesale, for a chosen month, when the series has enough history and the month is not too far after its last record.
2. A Streamlit app (`dashboard/app.py`) with a "Price estimate" tab (saved model) and a "Historical trends" tab (recorded prices by district, market, category, commodity, price type and date range).

Not included: authentication, payments, live data, automatic updates, external datasets.

## Dataset

`data/raw/wfp_food_prices_uga.csv`: 31,940 monthly price records (January 2006 to July 2026), 43 markets, UGX prices. Only the 16 food commodities are used (24,169 records); non-food items are excluded. Maize and Maize (white) are separate commodities. Retail and Wholesale are separate series. The file is never modified. See [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

The data has one price per month (always dated the 15th), so estimates are monthly. Daily prices are not produced.

## Technologies

Python, Jupyter, pandas, NumPy, Matplotlib, seaborn, scikit-learn, XGBoost, joblib, Streamlit, pytest.

## Structure

```
data/raw/           the original CSV (read only)
data/processed/     tables written by the notebooks (flagged-record review, validation predictions)
notebooks/          01 EDA, 02 cleaning and features, 03 baselines and models, 04 evaluation, selection and saving
models/             the saved model (price_model.joblib)
dashboard/app.py    the Streamlit app (price estimate and historical trends)
src/project57/      small shared modules used by the notebooks and the dashboard
tests/              automated tests
docs/               DATA_DICTIONARY.md and MODEL_DOCUMENTATION.md
```

## Run locally

```bash
pip install -r requirements.txt          # what the app needs
pip install -e ".[notebooks,dev]"        # adds Jupyter, seaborn and pytest for the notebooks and tests

# the app
streamlit run dashboard/app.py

# notebooks, in order (each reads what the previous one wrote)
jupyter nbconvert --to notebook --execute --inplace notebooks/0*.ipynb     # or open them in Jupyter Lab

# tests
pytest -q
```

The notebooks in the repository are already executed, so their outputs can be read without running anything.

## Machine learning workflow

1. **Clean** (notebook 02): keep food commodities, flag suspicious prices, review each flagged record. No price is changed or deleted.
2. **Features** (notebooks 02/`features.py`): each row asks "it is month X, what will this series cost h months later?". Features use only records from month X or earlier: current price, recent changes, rolling averages, the same calendar month in earlier years, target calendar month, commodity, market, price type, location. `usdprice` is not used. The target is the log change of the UGX price, converted back to UGX.
3. **Models** (notebook 03): four baselines (last price, drift, seasonal naive, same-month mean) and five models (Linear Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost). All models use the same features, the same chronological split and fixed settings; only Random Forest had a limited search (inside the training period).
4. **Evaluation and selection** (notebook 04): a rule fixed in advance selects the model, then one check on the test period, then the final model is saved. The selected model is **Gradient Boosting** (validation MAE 600.91 UGX against 602.50 for Random Forest; the two are effectively tied).
5. **Monthly estimates** (`forecast.py`): for a chosen month the model starts from the latest recorded month before it; the record of the chosen month is never used. A month is estimated only if the series has at least 12 earlier records and the month is at most 18 months after the latest earlier record. Otherwise the app explains why no estimate is given. Horizons beyond 12 months (and 7, 8, 10, 11) were not scored on held-out data and are labelled as such.

## Evaluation approach

- Chronological split, no random splitting: training targets up to July 2024, validation July 2024 to July 2025, test July 2025 to July 2026 (kept for one final check).
- MAE and RMSE in UGX per unit, and R². Results by horizon and by commodity, compared with simple baselines, with a bootstrap over series for the comparison with the best baseline.
- The effect of suspicious prices is measured by re-running the models with them removed.
- Results and the selected model are in notebook 04 and [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md).

## Limitations

See [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) for the full list with numbers. In short: monthly data only; horizons above 12 months cannot be validated; Wholesale and some commodities have few records; prices are nominal UGX; the model uses no weather, transport or other external data; the dashboard shows recorded prices and no model output.

## Hosting on Streamlit Community Cloud

The repository is ready for [Streamlit Community Cloud](https://share.streamlit.io): the entry point is `dashboard/app.py`, `requirements.txt` lists only what the app needs, and the saved model (`models/price_model.joblib`) and the data (`data/raw/`) are in the repository. The app adds `src/` to its import path, so no installation step is needed. The app has no secrets and needs none.

To publish it you need to sign in with your GitHub account (this cannot be done from the repository):

1. Go to https://share.streamlit.io and sign in with GitHub, allowing access to `REAGANreya/PROJECT-57`.
2. Choose **Create app**, then **Deploy a public app from GitHub**.
3. Repository `REAGANreya/PROJECT-57`, branch `cleanup/model-and-trend-dashboard` (or `main` after merging), main file path `dashboard/app.py`.
4. Under **Advanced settings** pick Python 3.12, then **Deploy**.
