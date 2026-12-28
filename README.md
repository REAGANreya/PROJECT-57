# Project 57: Uganda food price model and trend dashboard

Project 57 uses the WFP Uganda food price data to (1) train and evaluate a machine-learning model that estimates and forecasts monthly food prices, and (2) run a local dashboard that shows recorded price trends.

## Objectives

1. A trained, evaluated model that estimates the price (UGX per unit) of a food commodity in a market, for Retail or Wholesale, for a chosen month, up to six months after the day the request is made.
2. A simple local Streamlit dashboard to explore recorded price trends by district, market, commodity category, commodity, price type and date range.

Not included: deployment, hosting, authentication, payments, live data, automatic updates, external datasets.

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
dashboard/app.py    the Streamlit dashboard
src/project57/      small shared modules used by the notebooks and the dashboard
tests/              automated tests
docs/               DATA_DICTIONARY.md and MODEL_DOCUMENTATION.md
```

## Run locally

```bash
pip install -r requirements.txt
pip install -e .

# notebooks, in order (each reads what the previous one wrote)
jupyter nbconvert --to notebook --execute --inplace notebooks/0*.ipynb     # or open them in Jupyter Lab

# dashboard
streamlit run dashboard/app.py

# tests
pytest -q
```

The notebooks in the repository are already executed, so their outputs can be read without running anything.

## Machine learning workflow

1. **Clean** (notebook 02): keep food commodities, flag suspicious prices, review each flagged record. No price is changed or deleted.
2. **Features** (notebooks 02/`features.py`): each row asks "it is month X, what will this series cost h months later?". Features use only records from month X or earlier: current price, recent changes, rolling averages, the same calendar month in earlier years, target calendar month, commodity, market, price type, location. `usdprice` is not used. The target is the log change of the UGX price, converted back to UGX.
3. **Models** (notebook 03): four baselines (last price, drift, seasonal naive, same-month mean) and five models (Linear Regression, Decision Tree, Random Forest, Gradient Boosting, XGBoost). All models use the same features, the same chronological split and fixed settings (no tuning).
4. **Evaluation and selection** (notebook 04): fixed rule, then one check on the test period, then the final model is saved.
5. **Request dates** (`forecast.py`): a request made in month M covers target months up to M + 6 (February 2027: up to August 2027). For each target month the model starts from the latest recorded month before it; the record of the target month is never used.

## Evaluation approach

- Chronological split, no random splitting: training targets up to July 2024, validation July 2024 to July 2025, test July 2025 to July 2026 (kept for one final check).
- MAE and RMSE in UGX per unit, and R². Results by horizon and by commodity, compared with simple baselines, with a bootstrap over series for the comparison with the best baseline.
- The effect of suspicious prices is measured by re-running the models with them removed.
- Results and the selected model are in notebook 04 and [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md).

## Limitations

See [docs/MODEL_DOCUMENTATION.md](docs/MODEL_DOCUMENTATION.md) for the full list with numbers. In short: monthly data only; horizons above 12 months cannot be validated; Wholesale and some commodities have few records; prices are nominal UGX; the model uses no weather, transport or other external data; the dashboard shows recorded prices and no model output.
