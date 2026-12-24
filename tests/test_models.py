import numpy as np

from project57.features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_model_table
from project57.models import FEATURE_COLUMNS, make_models
from .conftest import make_food


def training_table():
    rng = np.random.default_rng(1)
    prices = {("Maize", "Retail"): list(1000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60)))),
              ("Beans", "Retail"): list(2000 * np.exp(np.cumsum(rng.normal(0, 0.03, 60))))}
    food = make_food(prices)
    food["commodity_id"] = food["commodity"].map({"Maize": 1, "Beans": 2})
    return build_model_table(food, horizons=[1, 6])


def test_four_pipelines_fit_and_predict():
    table = training_table()
    models = make_models()
    assert set(models) == {"ridge", "random_forest", "extra_trees", "hist_gradient_boosting"}
    for name, pipeline in models.items():
        pipeline.set_params(**({"model__n_estimators": 5} if name in ("random_forest", "extra_trees") else {}))
        pipeline.fit(table[FEATURE_COLUMNS], table["target_log_change"])
        predictions = pipeline.predict(table[FEATURE_COLUMNS])
        assert predictions.shape == (len(table),) and np.isfinite(predictions).all()


def test_preprocessing_is_learned_from_training_rows_only():
    table = training_table()
    train, other = table.iloc[:60], table.iloc[60:]
    pipeline = make_models()["ridge"].fit(train[FEATURE_COLUMNS], train["target_log_change"])
    imputer = pipeline.named_steps["prepare"].named_transformers_["numbers"].named_steps["fill_missing"]
    column = NUMERIC_FEATURES.index("log_price_now")
    assert np.isclose(imputer.statistics_[column], train["log_price_now"].median())
    assert not np.isclose(imputer.statistics_[column], other["log_price_now"].median())


def test_unseen_market_does_not_crash():
    table = training_table()
    pipeline = make_models()["ridge"].fit(table[FEATURE_COLUMNS], table["target_log_change"])
    new_rows = table.head(5).copy()
    new_rows["market"] = "A market never seen in training"
    assert len(pipeline.predict(new_rows[FEATURE_COLUMNS])) == 5


def test_commodities_get_separate_columns():
    table = training_table()
    pipeline = make_models()["ridge"].fit(table[FEATURE_COLUMNS], table["target_log_change"])
    names = pipeline.named_steps["prepare"].get_feature_names_out()
    assert any("commodity_Maize" in n for n in names) and any("commodity_Beans" in n for n in names)
    assert set(CATEGORICAL_FEATURES) == {"commodity", "market", "pricetype"}
