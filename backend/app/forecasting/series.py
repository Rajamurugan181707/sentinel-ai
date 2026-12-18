import numpy as np
import pandas as pd

MIN_WINDOWS = 60
_STEPS = ["10s", "30s", "1min", "5min", "15min", "1h", "6h"]


def pick_step(span: pd.Timedelta) -> str:
    """The largest window that still leaves at least 200 windows, so each window holds as much traffic as possible."""
    for step in reversed(_STEPS):
        if span / pd.Timedelta(step) >= 200:
            return step
    return _STEPS[0]


def build_series(ts: pd.Series, suspicious: np.ndarray, anomalous: np.ndarray | None, step: str | None = None) -> pd.DataFrame:
    """Per window: flows, suspicious flows and the suspicious rate. 'suspicious' is whatever the models flagged."""
    df = pd.DataFrame({"ts": pd.to_datetime(ts).to_numpy(), "sus": np.asarray(suspicious, dtype=float)})
    if anomalous is not None:
        df["anom"] = np.asarray(anomalous, dtype=float)
    step = step or pick_step(df["ts"].max() - df["ts"].min())
    g = df.set_index("ts").resample(step)
    out = pd.DataFrame({"flows": g["sus"].size(), "suspicious": g["sus"].sum()})
    if anomalous is not None:
        out["anomalous"] = g["anom"].sum()
    out["rate"] = (out["suspicious"] / out["flows"]).fillna(0.0)
    out = out.reset_index()
    if len(out) < MIN_WINDOWS:
        raise ValueError(f"Only {len(out)} time windows; at least {MIN_WINDOWS} are needed to forecast")
    out.attrs["step"] = step
    return out
