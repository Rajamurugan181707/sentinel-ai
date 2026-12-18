"""Isolation Forest trained on benign flows only. The alert threshold is set on held-out benign flows."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import RobustScaler

from app.ingestion.schema import FEATURES

# Ports and protocol numbers are identifiers, not behaviour; ordering them numerically means nothing.
_IDENTIFIERS = {"dst_port", "protocol"}
MIN_BENIGN = 200


def model_features(columns) -> list[str]:
    return [c for c in FEATURES if c in columns and c not in _IDENTIFIERS]


def signed_log(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))  # tames heavy tails but keeps -1 sentinels distinct


@dataclass
class Detector:
    model: IsolationForest
    scaler: RobustScaler
    features: list[str]
    threshold: float

    def _z(self, df: pd.DataFrame) -> np.ndarray:
        return self.scaler.transform(signed_log(df[self.features].to_numpy(dtype=float)))

    def score(self, df: pd.DataFrame) -> np.ndarray:
        """Higher means more unusual."""
        return -self.model.score_samples(self._z(df))

    def explain(self, df: pd.DataFrame, top: int = 3) -> list[list[dict]]:
        """Per flow, the features furthest from the benign median, in robust standard units."""
        z = self._z(df)
        out = []
        for row, raw in zip(z, df[self.features].to_numpy(dtype=float)):
            idx = np.argsort(-np.abs(row))[:top]
            out.append([{"feature": self.features[i], "value": float(raw[i]), "deviation": float(row[i])} for i in idx])
        return out


def fit_detector(train: pd.DataFrame, target_fpr: float, max_fit_rows: int = 200_000, seed: int = 42) -> tuple[Detector, dict]:
    benign = train[train["is_attack"] == 0]
    if len(benign) < MIN_BENIGN:
        raise ValueError(f"Only {len(benign)} benign training flows; at least {MIN_BENIGN} are needed")
    feats = model_features(train.columns)
    cut = int(len(benign) * 0.8)  # the later 20% of benign training traffic sets the threshold
    fit, val = benign.iloc[:cut], benign.iloc[cut:]
    if len(fit) > max_fit_rows:
        fit = fit.sample(max_fit_rows, random_state=seed)

    x = signed_log(fit[feats].to_numpy(dtype=float))
    scaler = RobustScaler().fit(x)
    forest = IsolationForest(n_estimators=200, random_state=seed, n_jobs=-1).fit(scaler.transform(x))
    det = Detector(forest, scaler, feats, threshold=0.0)
    det.threshold = float(np.quantile(det.score(val), 1 - target_fpr))
    return det, {"fit_rows": len(fit), "threshold_rows": len(val), "features": feats, "target_fpr": target_fpr,
                 "n_estimators": 200, "trained_on": "benign flows only"}
