"""Candidate models as scikit-learn pipelines, and a fair way to choose their settings.

Each pipeline = preprocessing + model. Preprocessing (filling missing values, scaling, one-hot encoding)
is learned from the training rows only, when `fit` is called on the training data.
"""

import time
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor

from .evaluation import chronological_split, to_ugx
from .features import CATEGORICAL_FEATURES, NUMERIC_FEATURES

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES
RANDOM_STATE = 57

# Starting settings of every candidate (sensible defaults).
BASE_SETTINGS = {
    "linear_regression": {},
    "ridge": {"alpha": 1.0},
    "decision_tree": {"max_depth": 6, "min_samples_leaf": 50},
    "random_forest": {"n_estimators": 100, "max_depth": 12, "min_samples_leaf": 20, "max_features": 0.33, "n_jobs": -1},
    "gradient_boosting": {"n_estimators": 100, "learning_rate": 0.08, "max_depth": 3, "subsample": 0.7, "min_samples_leaf": 40},
}
MODEL_NAMES = list(BASE_SETTINGS)

# The one setting that is tuned for each model (on a chronological split inside the training data).
# The values are spread out so that the best one can lie inside the list (notebook 03 warns when it does not).
SETTINGS_TO_TUNE = {
    "ridge": ("alpha", [1, 100, 10_000, 1_000_000, 100_000_000, 10_000_000_000]),
    "decision_tree": ("max_depth", [2, 3, 5, 8, 12]),
    "random_forest": ("max_depth", [6, 10, 14, 20]),
    "gradient_boosting": ("max_depth", [2, 3, 5, 7, 10]),
}


def make_preprocessing(scale_numbers=False):
    """Numbers: fill gaps with the training median (and add a 'was missing' indicator); optionally standardise.
    Categories (commodity, market, price type): one-hot encoding. Each commodity gets its own column,
    so Maize and Maize (white) stay separate."""
    number_steps = [("fill_missing", SimpleImputer(strategy="median", add_indicator=True))]
    if scale_numbers:
        number_steps.append(("scale", StandardScaler()))
    return ColumnTransformer([
        ("numbers", Pipeline(number_steps), NUMERIC_FEATURES),
        ("categories", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
    ])


def make_model(name, **settings):
    """One candidate as a pipeline. `settings` replace the starting settings of that model."""
    settings = {**BASE_SETTINGS[name], **settings}
    if name == "linear_regression":
        return Pipeline([("prepare", make_preprocessing(scale_numbers=True)), ("model", LinearRegression())])
    if name == "ridge":
        return Pipeline([("prepare", make_preprocessing(scale_numbers=True)), ("model", Ridge(**settings))])
    if name == "decision_tree":
        model = DecisionTreeRegressor(random_state=RANDOM_STATE, **settings)
    elif name == "random_forest":
        model = RandomForestRegressor(random_state=RANDOM_STATE, **settings)
    elif name == "gradient_boosting":
        model = GradientBoostingRegressor(random_state=RANDOM_STATE, **settings)
    else:
        raise ValueError(f"unknown model: {name}")
    return Pipeline([("prepare", make_preprocessing()), ("model", model)])


def choose_settings(train, train_end, months_held_out=6):
    """Choose the tuned setting of each model WITHOUT looking at the validation period.

    The training rows are split by time: models are fitted on rows with targets up to `months_held_out`
    months before `train_end` and checked on the later rows. Returns (chosen settings, table of all scores).
    """
    inner_train, inner_check = chronological_split(train, train_end - months_held_out, train_end)
    scores, chosen = [], {}
    for name, (setting, values) in SETTINGS_TO_TUNE.items():
        for value in values:
            pipeline = make_model(name, **{setting: value}).fit(inner_train[FEATURE_COLUMNS], inner_train["target_log_change"])
            predicted = to_ugx(inner_check["price_now"], pipeline.predict(inner_check[FEATURE_COLUMNS]))
            scores.append({"model": name, "setting": setting, "value": value,
                           "MAE": mean_absolute_error(inner_check["target_price"], predicted)})
    scores = pd.DataFrame(scores)
    for name, (setting, _) in SETTINGS_TO_TUNE.items():
        part = scores[scores["model"] == name]
        chosen[name] = {setting: part.loc[part["MAE"].idxmin(), "value"].item()}
    return chosen, scores


def fit_and_predict(train, evaluation, settings=None, model_names=None):
    """Fit the candidates on the training rows and predict the evaluation rows.

    The models learn the log change from the current price; `to_ugx` turns each prediction into a price
    in UGX per unit. Returns (evaluation rows with one `pred_<model>` column per model, fit seconds)."""
    settings = settings or {}
    evaluation = evaluation.copy()
    seconds = {}
    for name in model_names or MODEL_NAMES:
        started = time.time()
        pipeline = make_model(name, **settings.get(name, {}))
        pipeline.fit(train[FEATURE_COLUMNS], train["target_log_change"])
        evaluation[f"pred_{name}"] = to_ugx(evaluation["price_now"], pipeline.predict(evaluation[FEATURE_COLUMNS]))
        seconds[name] = round(time.time() - started, 1)
    return evaluation, seconds


MODEL_FILE = Path(__file__).resolve().parents[2] / "models" / "price_model.joblib"


def save_model(pipeline, path=MODEL_FILE, compress=3):
    """Save a fitted pipeline (preprocessing + model) with joblib."""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, path, compress=compress)


def load_model(path=MODEL_FILE):
    """Load a pipeline saved with save_model."""
    return joblib.load(path)
