"""Project 57: agricultural commodity price estimation and forecasting for Uganda.

Four small modules, used by the notebooks:

* data.py       load the CSV, check it, keep food commodities, flag suspicious prices
* features.py   turn monthly price series into a table of features and targets
* models.py     scikit-learn pipelines for the candidate models
* evaluation.py chronological split, baselines, metrics

The daily-estimation method is not implemented: it awaits the project owner's approval.
"""

__version__ = "0.2.0"
