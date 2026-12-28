"""Candidate models as scikit-learn pipelines. Every model uses fixed, conventional settings (no tuning).

Each pipeline = preprocessing + model. Preprocessing (filling missing values, scaling, one-hot encoding)
is learned from the training rows only, when `fit` is called on the training data.
"""

import time
from pathlib import Path

import joblib
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeRegressor
from xgboost import XGBRegressor

from .evaluation import to_ugx
from .features import CATEGORICAL_FEATURES, NUMERIC_FEATURES

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES
RANDOM_STATE = 57

# Fixed settings of every candidate. Random Forest depth and leaf size come from the limited search in notebook 03;
# the other models keep conventional defaults.
BASE_SETTINGS = {
    "linear_regression": {},
    "decision_tree": {"max_depth": 6, "min_samples_leaf": 50},
    "random_forest": {"n_estimators": 100, "max_depth": 16, "min_samples_leaf": 10, "max_features": 0.33, "n_jobs": -1},
    "gradient_boosting": {"n_estimators": 100, "learning_rate": 0.08, "max_depth": 3, "subsample": 0.7, "min_samples_leaf": 40},
    "xgboost": {"n_estimators": 100, "learning_rate": 0.08, "max_depth": 4, "subsample": 0.7, "min_child_weight": 20, "n_jobs": -1},
}
MODEL_NAMES = list(BASE_SETTINGS)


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
    if name == "decision_tree":
        model = DecisionTreeRegressor(random_state=RANDOM_STATE, **settings)
    elif name == "random_forest":
        model = RandomForestRegressor(random_state=RANDOM_STATE, **settings)
    elif name == "gradient_boosting":
        model = GradientBoostingRegressor(random_state=RANDOM_STATE, **settings)
    elif name == "xgboost":
        model = XGBRegressor(random_state=RANDOM_STATE, **settings)
    else:
        raise ValueError(f"unknown model: {name}")
    return Pipeline([("prepare", make_preprocessing()), ("model", model)])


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
