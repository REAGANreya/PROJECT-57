"""Candidate models as scikit-learn pipelines.

Each pipeline = preprocessing + model. Preprocessing (filling missing values, one-hot encoding) is
learned from the training rows only, when `fit` is called on the training data.
"""

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .features import CATEGORICAL_FEATURES, NUMERIC_FEATURES

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES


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


def make_models(random_state=57, ridge_alpha=1.0):
    """The candidate models. Settings are sensible defaults, not tuned."""
    return {
        "ridge": Pipeline([
            ("prepare", make_preprocessing(scale_numbers=True)),
            ("model", Ridge(alpha=ridge_alpha)),
        ]),
        "random_forest": Pipeline([
            ("prepare", make_preprocessing()),
            ("model", RandomForestRegressor(n_estimators=100, max_depth=12, min_samples_leaf=20,
                                            max_features=0.33, n_jobs=-1, random_state=random_state)),
        ]),
        "extra_trees": Pipeline([
            ("prepare", make_preprocessing()),
            ("model", ExtraTreesRegressor(n_estimators=100, max_depth=14, min_samples_leaf=15,
                                          max_features=0.5, n_jobs=-1, random_state=random_state)),
        ]),
        "hist_gradient_boosting": Pipeline([
            ("prepare", make_preprocessing()),
            ("model", HistGradientBoostingRegressor(learning_rate=0.06, max_iter=300, max_depth=6,
                                                    min_samples_leaf=40, random_state=random_state)),
        ]),
    }
