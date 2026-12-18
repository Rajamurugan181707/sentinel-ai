"""Combines classifier, detector and forecast outputs into severities that each come with their reasons."""
import numpy as np
import pandas as pd

from app.forecasting.service import load_signals

SEVERITIES = ["low", "medium", "high", "critical"]


def severity(p_attack: np.ndarray, flagged: np.ndarray) -> np.ndarray:
    """0 low, 1 medium, 2 high, 3 critical. The rules are deliberately plain so they can be read and challenged:
    critical = classifier at least 90% sure AND detector flags it; high = classifier at least 90% sure, or detector
    flags it and the classifier leans attack; medium = either one alone; low = neither."""
    sev = np.zeros(len(p_attack), dtype=int)
    sev[(p_attack >= 0.5) | flagged] = 1
    sev[(p_attack >= 0.9) | (flagged & (p_attack >= 0.5))] = 2
    sev[(p_attack >= 0.9) & flagged] = 3
    return sev


def _arrays(sig: dict) -> tuple[np.ndarray, np.ndarray]:
    n = len(sig["test"])
    p = sig["pred"]["p_attack"].to_numpy() if sig["pred"] is not None else np.zeros(n)
    f = sig["scores"]["flagged"].to_numpy() if sig["scores"] is not None else np.zeros(n, dtype=bool)
    return p, f


def summary(dataset_id: int, forecast: dict | None) -> dict:
    sig = load_signals(dataset_id)
    p, f = _arrays(sig)
    sev = severity(p, f)
    out = {
        "signals": {"classifier": sig["pred"] is not None, "detector": sig["scores"] is not None, "forecast": forecast is not None},
        "flows": len(sev),
        "by_severity": {SEVERITIES[i]: int((sev == i).sum()) for i in range(4)},
        "detector_only": int((f & (p < 0.5)).sum()),  # flagged as unusual but not recognised as a known attack
    }
    if sig["pred"] is not None:
        out["by_category"] = {str(k): int(v) for k, v in sig["pred"].loc[sev > 0, "pred"].value_counts().items()}
    if forecast:
        out["forecast"] = {"current": forecast["current"], "next": forecast["forecast"], "limitations": forecast["limitations"]}
    return out


def events(dataset_id: int, min_severity: str, limit: int, threshold: float | None, classifier=None) -> list[dict]:
    sig = load_signals(dataset_id)
    p, f = _arrays(sig)
    sev = severity(p, f)
    keep: list[int] = []
    for tier in (3, 2, 1):  # most severe tier first; inside a tier, rows spread evenly across the period
        if tier < SEVERITIES.index(min_severity) or len(keep) >= limit:
            break
        ids = np.flatnonzero(sev == tier)
        room = limit - len(keep)
        keep += (ids if len(ids) <= room else ids[np.linspace(0, len(ids) - 1, room).astype(int)]).tolist()
    if not keep:
        return []
    test, pred, scores = sig["test"], sig["pred"], sig["scores"]
    drivers = classifier.explain(test.iloc[keep]) if classifier is not None else [None] * len(keep)
    out = []
    for i, why in zip(keep, drivers):
        reasons = []
        if pred is not None:
            reasons.append(f"Classifier names it {pred['pred'][i]} with {pred['confidence'][i]:.0%} confidence "
                           f"({p[i]:.0%} chance it is an attack).")
        if scores is not None:
            side = "above" if f[i] else "below"
            reasons.append(f"Anomaly score {scores['score'][i]:.2f} is {side} the alert threshold"
                           + (f" of {threshold:.2f}." if threshold is not None else "."))
            if f[i] and p[i] < 0.5:
                reasons.append("The detector sees unusual behaviour that the classifier does not recognise as a known attack.")
        out.append({"row": int(i), "severity": SEVERITIES[sev[i]], "category": pred["pred"][i] if pred is not None else None,
                    "timestamp": test["timestamp"][i] if "timestamp" in test.columns else None,
                    "dataset_label": test["label"][i], "reasons": reasons, "drivers": why})
    return out
