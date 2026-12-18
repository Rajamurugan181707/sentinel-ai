import numpy as np
import pandas as pd

from app.cache import cached
from app.forecasting import model as fm
from app.forecasting.series import build_series
from app.preprocessing.pipeline import processed_dir

HORIZON = 6
_MAX_POINTS = 400


def load_signals(dataset_id: int) -> dict:
    """The held-out period with whatever model outputs exist. Both are scored out of sample.
    Callers must treat the frames as read-only: they are shared between requests."""
    d = processed_dir(dataset_id)
    files = [d / "test.csv.gz", d / "test_predictions.csv.gz", d / "test_scores.csv.gz"]
    return cached(("signals", str(d)), files, lambda: _load(d))


def _load(d) -> dict:
    test = pd.read_csv(d / "test.csv.gz")
    pred = pd.read_csv(d / "test_predictions.csv.gz") if (d / "test_predictions.csv.gz").exists() else None
    scores = pd.read_csv(d / "test_scores.csv.gz") if (d / "test_scores.csv.gz").exists() else None
    return {"test": test, "pred": pred, "scores": scores}


def _thin(x: list, n: int = _MAX_POINTS) -> list:
    step = max(1, len(x) // n)
    return x[::step]


def run(dataset_id: int, horizon: int = HORIZON) -> tuple[dict, dict, str]:
    sig = load_signals(dataset_id)
    test, pred, scores = sig["test"], sig["pred"], sig["scores"]
    if "timestamp" not in test.columns:
        raise ValueError("Forecasting needs flow timestamps; this dataset has none, so there is no time axis")
    if pred is None and scores is None:
        raise ValueError("Train the classifier or the anomaly detector first; forecasting reads their outputs")
    suspicious = (pred["pred"] != "Benign").to_numpy() if pred is not None else scores["flagged"].to_numpy()
    anomalous = scores["flagged"].to_numpy() if scores is not None else None
    s = build_series(pd.to_datetime(test["timestamp"]), suspicious, anomalous)
    y, flows, step = s["rate"].to_numpy(), s["flows"].to_numpy(), s.attrs["step"]

    bt = fm.backtest(y, flows, horizon)
    mae = bt["mae"]
    use_model = mae["model"] < mae["persistence"]
    cal = fm.interval_calibration(bt["truth"], bt["pred"] if use_model else bt["naive"])
    point = fm.forecast_next(y, flows, horizon, use_model)
    thr = fm.level_thresholds(y)
    flag = fm.emerging(y)
    end = s["ts"].iloc[-1] + pd.Timedelta(step) * horizon
    lo, hi = max(0.0, point + cal["lower"]), min(1.0, point + cal["upper"])

    limits = [
        f"The forecast looks {horizon} windows ({horizon} x {step}) past the last window of this dataset, not at live traffic.",
        f"It rests on {len(y)} windows from one capture period; patterns outside that period are not represented.",
        "Inputs are model outputs, so attack types the classifier and detector miss are also missing from the series.",
        f"The {int(cal['nominal'] * 100)}% band covered {cal['held_out_coverage']:.0%} of held-out backtest points.",
    ]
    if not use_model:
        limits.append("The learned model did not beat the naive 'same as now' forecast in the backtest, so the naive forecast is served.")
    else:
        limits.append("The model was chosen over the naive forecast using the same backtest, so its skill is slightly optimistic.")
    if np.ptp(y) == 0:
        limits.append("The suspicious rate never changed, so there is nothing to forecast.")

    params = {"horizon_windows": horizon, "window": step, "windows": len(y), "served": "model" if use_model else "persistence",
              "signals": [n for n, v in (("classifier", pred), ("detector", scores)) if v is not None]}
    metrics = {
        "backtest_mae": mae, "interval": cal, "thresholds": thr,
        "current": {"rate": float(y[-1]), "level": fm.level(float(y[-1]), thr), "emerging": bool(flag[-1])},
        "forecast": {"rate": point, "lower": lo, "upper": hi, "level": fm.level(point, thr), "for": str(end)},
        "series": _thin([{"t": str(t), "rate": float(r), "flows": int(f), "emerging": bool(e)}
                         for t, r, f, e in zip(s["ts"], y, flows, flag)]),
        "backtest": _thin([{"t": str(s["ts"].iloc[i + horizon]), "actual": float(a), "predicted": float(p)}
                           for i, a, p in zip(bt["at"], bt["truth"], bt["pred"] if use_model else bt["naive"])]),
        "emerging_windows": int(flag.sum()), "limitations": limits,
    }
    return params, metrics, ""
