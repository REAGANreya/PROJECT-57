import numpy as np
import pandas as pd

from project57.evaluation import (add_baseline_predictions, chronological_split, error_scores, scores_table,
                                  skill_vs_best_baseline, to_ugx)
from project57.features import build_model_table
from helpers import make_food


def small_table():
    food = make_food({("Maize", "Retail"): [100.0 + i for i in range(48)]})
    return build_model_table(food, horizons=[1, 6])


def test_split_is_chronological_and_leak_free():
    table = small_table()
    train_end = pd.Period("2022-12", "M")
    train, evaluation = chronological_split(table, train_end, pd.Period("2023-12", "M"))
    assert (train["target_month"] <= train_end).all()                 # no training label after the cutoff
    assert (evaluation["origin"] >= train_end).all()                  # evaluation starts at the cutoff
    assert (evaluation["target_month"] <= pd.Period("2023-12", "M")).all()
    assert train.index.intersection(evaluation.index).empty           # no row is in both
    assert train["target_month"].max() < evaluation["target_month"].max()


def test_baselines():
    full = small_table()
    table = add_baseline_predictions(full, full)
    assert (table["pred_naive_last"] == table["price_now"]).all()
    # price at month i is 100 + i, so the same month one year before the target is (target price - 12)
    horizon_one = table[table["horizon"] == 1].dropna(subset=["pred_seasonal_naive"])
    assert np.allclose(horizon_one["pred_seasonal_naive"], horizon_one["target_price"] - 12)


def test_drift_baseline_uses_training_rows_only():
    table = small_table()
    train = table[table["horizon"] == 1].head(10)
    other = table.tail(5)
    result = add_baseline_predictions(other, train)
    average = train["target_log_change"].mean()
    one = result[result["horizon"] == 1]
    assert np.allclose(one["pred_naive_drift"], one["price_now"] * np.exp(average))


def test_error_scores_known_values():
    scores = error_scores([10.0, 20.0, 30.0], [12.0, 18.0, 33.0])
    assert np.isclose(scores["MAE"], 7 / 3)
    assert np.isclose(scores["RMSE"], np.sqrt(17 / 3))
    assert np.isclose(scores["R2"], 1 - 17 / 200)


def test_to_ugx_converts_log_change_back_to_price():
    assert np.isclose(to_ugx(1000.0, np.log(1.2)), 1200.0)
    assert to_ugx(1000.0, 99.0) == 1000.0 * np.exp(2.5)               # absurd outputs are limited


def test_scores_table_and_skill():
    rng = np.random.default_rng(0)
    n = 600
    actual = 1000 + rng.normal(0, 100, n)
    df = pd.DataFrame({
        "market_id": np.arange(n) % 20, "commodity_id": 1, "pricetype": "Retail", "horizon": 1 + np.arange(n) % 2,
        "target_price": actual,
        "pred_naive_last": actual + rng.normal(0, 150, n), "pred_seasonal_naive": actual + rng.normal(0, 200, n),
        "pred_same_month_mean": actual + rng.normal(0, 200, n),
        "pred_naive_drift": actual + rng.normal(0, 160, n), "pred_good_model": actual + rng.normal(0, 50, n),
    })
    table = scores_table(df, ["pred_naive_last", "pred_good_model"], by="horizon")
    assert set(table["group"]) == {1, 2} and {"MAE", "RMSE", "R2"} <= set(table.columns)
    skill = skill_vs_best_baseline(df, ["pred_good_model"], n_boot=100)
    assert skill.loc[0, "mae_ratio"] < 1 and skill.loc[0, "verdict"] == "better"
