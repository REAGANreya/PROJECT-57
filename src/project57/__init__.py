"""Project 57: agricultural commodity price estimation and forecasting for Uganda (WFP food prices).

* data.py        load the CSV, check it, keep food commodities, flag suspicious prices
* anomalies.py   review flagged prices and build the "without suspected errors" data versions
* features.py    turn monthly price series into a table of features and targets
* evaluation.py  chronological split, baselines, metrics
* models.py      scikit-learn pipelines for the candidate models, save/load with joblib
* forecast.py    estimates and forecasts up to six months after a request date
* trends.py      filters and summaries used by the dashboard (dashboard/app.py)
"""

__version__ = "0.3.0"
