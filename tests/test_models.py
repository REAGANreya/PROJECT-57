import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from project57.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_model_table
from project57.models import (BASE_SETTINGS, FEATURE_COLUMNS, MODEL_FILE, MODEL_NAMES, RANDOM_STATE, fit_and_predict, load_model,
                              make_model, save_model)
from helpers import make_food

SMALL = {"random_forest": {"n_estimators": 5}, "gradient_boosting": {"n_estimators": 5}, "xgboost": {"n_estimators": 5}}


def training_table():
    rng = np.random.default_rng(1)
    prices = {("Maize", "Retail"): list(1000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60)))),
              ("Beans", "Retail"): list(2000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60))))}
    food = make_food(prices)
    food["commodity_id"] = food["commodity"].map({"Maize": 1, "Beans": 2})
    return build_model_table(food, horizons=[1, 6])


def test_five_candidates_fit_and_predict():
    table = training_table()
    assert MODEL_NAMES == ["linear_regression", "decision_tree", "random_forest", "gradient_boosting", "xgboost"]
    predictions, seconds = fit_and_predict(table, table, settings=SMALL)
    for name in MODEL_NAMES:
        assert predictions[f"pred_{name}"].notna().all() and (predictions[f"pred_{name}"] > 0).all()
        assert name in seconds


def test_ridge_is_not_a_candidate_and_settings_are_valid():
    assert "ridge" not in MODEL_NAMES
    for name in MODEL_NAMES:
        make_model(name)                                     # raises if a setting does not exist


def test_preprocessing_is_learned_from_training_rows_only():
    table = training_table()
    train, other = table.iloc[:60], table.iloc[60:]
    pipeline = make_model("linear_regression").fit(train[FEATURE_COLUMNS], train["target_log_change"])
    imputer = pipeline.named_steps["prepare"].named_transformers_["numbers"].named_steps["fill_missing"]
    column = NUMERIC_FEATURES.index("log_price_now")
    assert np.isclose(imputer.statistics_[column], train["log_price_now"].median())
    assert not np.isclose(imputer.statistics_[column], other["log_price_now"].median())


def test_unseen_market_does_not_crash():
    table = training_table()
    pipeline = make_model("linear_regression").fit(table[FEATURE_COLUMNS], table["target_log_change"])
    new_rows = table.head(5).copy()
    new_rows["market"] = "A market never seen in training"
    assert len(pipeline.predict(new_rows[FEATURE_COLUMNS])) == 5


def test_commodities_get_separate_columns():
    table = training_table()
    pipeline = make_model("linear_regression").fit(table[FEATURE_COLUMNS], table["target_log_change"])
    names = pipeline.named_steps["prepare"].get_feature_names_out()
    assert any("commodity_Maize" in n for n in names) and any("commodity_Beans" in n for n in names)
    assert set(CATEGORICAL_FEATURES) == {"commodity", "market", "pricetype"}
    assert not any("usd" in column.lower() for column in FEATURE_COLUMNS)


def test_model_can_be_saved_and_loaded(tmp_path):
    table = training_table()
    pipeline = make_model("linear_regression").fit(table[FEATURE_COLUMNS], table["target_log_change"])
    save_model(pipeline, tmp_path / "model.joblib")
    loaded = load_model(tmp_path / "model.joblib")
    assert np.allclose(pipeline.predict(table[FEATURE_COLUMNS]), loaded.predict(table[FEATURE_COLUMNS]))


def test_saved_model_is_the_selected_gradient_boosting_with_the_documented_settings():
    if not MODEL_FILE.exists():
        raise AssertionError("models/price_model.joblib is missing")
    pipeline = load_model()
    model = pipeline.named_steps["model"]
    assert isinstance(model, GradientBoostingRegressor)
    parameters = model.get_params()
    for name, value in BASE_SETTINGS["gradient_boosting"].items():
        assert parameters[name] == value, name
    assert parameters["random_state"] == RANDOM_STATE
    assert list(pipeline.named_steps["prepare"].feature_names_in_) == FEATURE_COLUMNS
