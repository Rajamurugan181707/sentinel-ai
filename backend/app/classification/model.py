"""Random Forest threat classifier. It only ever names categories it was trained on."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from app.classification.families import family
from app.ingestion.schema import FEATURES

PER_CLASS_CAP = 60_000  # keeps training fast and stops the biggest class drowning the small ones
BENIGN = "Benign"


def feature_columns(columns) -> list[str]:
    return [c for c in FEATURES if c in columns]


@dataclass
class Classifier:
    model: RandomForestClassifier
    features: list[str]
    baseline: np.ndarray  # benign median of each feature, used to explain predictions

    @property
    def classes(self) -> list[str]:
        return list(self.model.classes_)

    def predict(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Returns (class probabilities, shape rows x classes)."""
        proba = self.model.predict_proba(df[self.features].to_numpy(dtype=np.float32))
        return proba, np.array(self.classes)[proba.argmax(axis=1)]

    def explain(self, df: pd.DataFrame, top: int = 3) -> list[list[dict]]:
        """Occlusion: set one feature at a time to its benign median and see how much the predicted class loses."""
        x = df[self.features].to_numpy(dtype=np.float32)
        proba, pred = self.predict(df)
        cls = np.array(self.classes)
        col = np.array([np.flatnonzero(cls == p)[0] for p in pred])
        n, k = x.shape
        occluded = np.repeat(x, k, axis=0)
        occluded[np.arange(n * k), np.tile(np.arange(k), n)] = np.tile(self.baseline, n)
        p2 = self.model.predict_proba(occluded).reshape(n, k, -1)
        out = []
        for i in range(n):
            drop = proba[i, col[i]] - p2[i, :, col[i]]
            idx = np.argsort(-drop)[:top]
            out.append([{"feature": self.features[j], "value": float(x[i, j]), "benign_median": float(self.baseline[j]),
                         "effect": float(drop[j])} for j in idx])
        return out


def balanced_sample(df: pd.DataFrame, cap: int = PER_CLASS_CAP, seed: int = 0) -> pd.DataFrame:
    return pd.concat([g.sample(min(len(g), cap), random_state=seed) for _, g in df.groupby("family")])


def fit_classifier(train: pd.DataFrame, holdout: bool, seed: int = 42) -> tuple[Classifier, dict, pd.DataFrame]:
    """holdout=True fits on the earlier 80% of each category and returns the later 20% for validation.
    Each attack type happens on one day in this kind of data, so a split by time over everything would
    leave whole categories out of training; splitting inside each category keeps every one represented.
    holdout=False fits on the whole training period (the model that is saved and tested on later days)."""
    train = train.assign(family=train["label"].map(family))
    if train["family"].nunique() < 2:
        raise ValueError("The training period needs at least two categories, such as Benign and one attack")
    fit_idx, valid_idx = [], []
    for _, g in train.groupby("family"):
        cut = int(len(g) * 0.8) if holdout and len(g) >= 5 else len(g)
        fit_idx += list(g.index[:cut])
        valid_idx += list(g.index[cut:])
    fit_part, valid = train.loc[fit_idx], train.loc[valid_idx]
    sample = balanced_sample(fit_part)
    feats = feature_columns(train.columns)
    rf = RandomForestClassifier(n_estimators=150, min_samples_leaf=2, class_weight="balanced_subsample",
                                n_jobs=-1, random_state=seed)
    rf.fit(sample[feats].to_numpy(dtype=np.float32), sample["family"])
    benign = fit_part[fit_part["family"] == BENIGN]
    baseline = (benign if len(benign) else fit_part)[feats].median().to_numpy(dtype=np.float32)
    params = {"n_estimators": 150, "min_samples_leaf": 2, "class_weight": "balanced_subsample", "features": feats,
              "fit_rows_per_class": {k: int(v) for k, v in sample["family"].value_counts().items()},
              "fit_period_rows": len(fit_part), "validation_rows": len(valid)}
    return Classifier(rf, feats, baseline), params, valid
