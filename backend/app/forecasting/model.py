"""Short-term forecast of the suspicious-activity rate, backtested forward in time against naive baselines."""
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

LAGS = 6
FOLDS = 5


def features(y: np.ndarray, flows: np.ndarray) -> pd.DataFrame:
    """Row t uses only values at or before t."""
    s = pd.Series(y)
    f = {f"lag{k}": s.shift(k) for k in range(LAGS)}
    f["mean6"], f["mean24"] = s.rolling(6).mean(), s.rolling(24, min_periods=6).mean()
    f["std6"] = s.rolling(6).std()
    f["ewma"] = s.ewm(alpha=0.3).mean()
    f["diff"] = s.diff()
    f["log_flows"] = np.log1p(pd.Series(flows))
    return pd.DataFrame(f)


def _fit(x: pd.DataFrame, target: np.ndarray) -> HistGradientBoostingRegressor:
    return HistGradientBoostingRegressor(loss="absolute_error", max_iter=150, learning_rate=0.08, max_depth=3, random_state=0).fit(x, target)


def backtest(y: np.ndarray, flows: np.ndarray, horizon: int) -> dict:
    """Walk-forward: for each block of origins, train only on rows whose target was already known before the block."""
    x = features(y, flows)
    n = len(y)
    origins = np.arange(24, n - horizon)  # first 24 rows lack full history
    start = int(len(origins) * 0.5)
    blocks = np.array_split(origins[start:], FOLDS)
    truth, pred, naive, ewma, at = [], [], [], [], []
    for blk in blocks:
        known = origins[origins + horizon < blk[0]]  # target index < first origin of the block
        model = _fit(x.loc[known], y[known + horizon])
        pred.append(model.predict(x.loc[blk]))
        truth.append(y[blk + horizon])
        naive.append(y[blk])
        ewma.append(x["ewma"].to_numpy()[blk])
        at.append(blk)
    truth, pred, naive, ewma, at = map(np.concatenate, (truth, pred, naive, ewma, at))
    pred = np.clip(pred, 0, 1)
    mae = lambda p: float(np.mean(np.abs(truth - p)))
    base = float(np.mean(np.abs(truth - truth.mean())))
    res = {"model": mae(pred), "persistence": mae(naive), "ewma": mae(ewma), "series_mean": base}
    res["skill_vs_persistence"] = 1 - res["model"] / res["persistence"] if res["persistence"] else None
    res["origins"] = int(len(truth))
    return {"mae": res, "truth": truth, "pred": pred, "naive": naive, "at": at}


def interval_calibration(truth: np.ndarray, pred: np.ndarray, lo: float = 0.1, hi: float = 0.9) -> dict:
    """Calibrate the band on the first 60% of backtest errors, then count how often the rest fall inside it."""
    err, cut = truth - pred, int(len(truth) * 0.6)
    q_lo, q_hi = np.quantile(err[:cut], [lo, hi])
    inside = (err[cut:] >= q_lo) & (err[cut:] <= q_hi)
    full_lo, full_hi = np.quantile(err, [lo, hi])
    return {"lower": float(full_lo), "upper": float(full_hi), "nominal": hi - lo, "held_out_coverage": float(inside.mean())}


def forecast_next(y: np.ndarray, flows: np.ndarray, horizon: int, use_model: bool) -> float:
    """Predicts the rate `horizon` windows after the last observed one."""
    if not use_model:
        return float(y[-1])
    x = features(y, flows)
    ok = np.arange(24, len(y) - horizon)
    model = _fit(x.loc[ok], y[ok + horizon])
    return float(np.clip(model.predict(x.iloc[[-1]])[0], 0, 1))


def level_thresholds(y: np.ndarray) -> dict:
    """Levels come from the first half of the history, so 'high' means high compared with what was normal then."""
    base = y[: len(y) // 2]
    elevated, high = (float(v) for v in np.quantile(base, [0.9, 0.99]))
    return {"elevated": elevated, "high": max(high, elevated), "critical": float(max(base.max(), high))}


def level(value: float, t: dict) -> str:
    return "critical" if value >= t["critical"] and value > t["high"] else "high" if value >= t["high"] and value > t["elevated"] else "elevated" if value >= t["elevated"] and value > 0 else "low"


def emerging(y: np.ndarray) -> np.ndarray:
    """True where the last 3 windows sit 2+ standard deviations above the previous 24 and the rate is rising."""
    s = pd.Series(y)
    base_mean, base_std = s.shift(3).rolling(24, min_periods=12).mean(), s.shift(3).rolling(24, min_periods=12).std()
    recent = s.rolling(3).mean()
    return ((recent - base_mean) > 2 * base_std.clip(lower=1e-6)).fillna(False).to_numpy() & (s.diff(3) > 0).to_numpy()
