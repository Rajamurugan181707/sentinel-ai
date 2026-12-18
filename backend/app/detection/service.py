import joblib
import numpy as np
import pandas as pd

from app.detection.model import Detector, fit_detector
from app.evaluation.metrics import binary_metrics, detection_by_label
from app.preprocessing.pipeline import processed_dir


def train_and_evaluate(dataset_id: int, target_fpr: float = 0.01) -> tuple[dict, dict, str]:
    """Returns (params, metrics, artifact filename). The test split is touched only after fitting is finished."""
    d = processed_dir(dataset_id)
    train = pd.read_csv(d / "train.csv.gz")
    test = pd.read_csv(d / "test.csv.gz")
    det, params = fit_detector(train, target_fpr)

    scores = det.score(test)
    flagged = scores > det.threshold
    metrics = binary_metrics(test["is_attack"].to_numpy(), scores, det.threshold)
    metrics["threshold"] = det.threshold
    metrics["by_label"] = detection_by_label(test["label"].to_numpy(), flagged)
    metrics["labels_only_in_test"] = sorted(set(test["label"]) - set(train["label"]))

    joblib.dump(det, d / "detector.joblib")  # loaded only by this app, from a path it built itself
    pd.DataFrame({"score": scores, "flagged": flagged}).to_csv(d / "test_scores.csv.gz", index=False)
    return params, metrics, "detector.joblib"


def load(dataset_id: int) -> tuple[Detector, pd.DataFrame, pd.DataFrame]:
    d = processed_dir(dataset_id)
    test = pd.read_csv(d / "test.csv.gz")
    return joblib.load(d / "detector.joblib"), test, pd.read_csv(d / "test_scores.csv.gz")


def score_histogram(test: pd.DataFrame, scores: pd.DataFrame, bins: int = 30) -> dict:
    edges = np.linspace(scores["score"].min(), scores["score"].max(), bins + 1)
    benign = np.histogram(scores["score"][test["is_attack"] == 0], edges)[0]
    attack = np.histogram(scores["score"][test["is_attack"] == 1], edges)[0]
    return {"edges": edges.tolist(), "benign": benign.tolist(), "attack": attack.tolist()}
