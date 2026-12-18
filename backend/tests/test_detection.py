import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from app.detection.model import fit_detector, model_features, signed_log
from app.evaluation.metrics import binary_metrics
from tests.fixtures import dirty, make_frame, to_csv
from tests.test_ingestion import data_dir, login, upload  # noqa: F401


def frame(n=3000):
    df = make_frame(n)
    df["is_attack"] = (df["label"] != "BENIGN").astype(int)
    return df.drop(columns="timestamp")


def test_metrics_recompute_from_scores():
    y = np.array([0, 0, 0, 0, 1, 1, 1, 0])
    s = np.array([0.1, 0.2, 0.3, 0.9, 0.8, 0.7, 0.2, 0.1])
    m = binary_metrics(y, s, 0.5)
    assert m["confusion_matrix"] == {"tn": 4, "fp": 1, "fn": 1, "tp": 2}
    assert m["precision"] == pytest.approx(2 / 3) and m["recall"] == pytest.approx(2 / 3)
    assert m["false_positive_rate"] == pytest.approx(0.2) and m["roc_auc"] == pytest.approx(roc_auc_score(y, s))


def test_single_class_metrics_are_none_not_invented():
    m = binary_metrics(np.zeros(5), np.arange(5.0), 2.0)
    assert m["roc_auc"] is None and m["recall"] is None and m["precision"] is None


def test_identifiers_are_not_model_inputs():
    assert "dst_port" not in model_features(frame().columns) and "protocol" not in model_features(frame().columns)


def test_signed_log_keeps_sign():
    assert list(signed_log(np.array([-1.0, 0.0, 1.0]))) == [-np.log(2), 0.0, np.log(2)]


def test_detector_learns_benign_only_and_sets_threshold_on_held_out_benign():
    df = frame()
    det, params = fit_detector(df, target_fpr=0.05)
    benign = df[df["is_attack"] == 0]
    assert params["fit_rows"] == int(len(benign) * 0.8) and params["threshold_rows"] == len(benign) - params["fit_rows"]
    # the threshold must not depend on attacks: changing every attack row leaves it unchanged
    shifted = df.copy()
    shifted.loc[shifted["is_attack"] == 1, "bytes_per_s"] *= 1000
    det2, _ = fit_detector(shifted, target_fpr=0.05)
    assert det2.threshold == det.threshold


def test_scores_separate_attacks_and_false_positive_rate_tracks_target():
    train, test = frame(4000), frame(4000)
    test["bytes_per_s"] = np.where(test["is_attack"] == 1, test["bytes_per_s"] * 50, test["bytes_per_s"])
    det, _ = fit_detector(train, target_fpr=0.05)
    s = det.score(test)
    assert roc_auc_score(test["is_attack"], s) > 0.6
    fpr = (s[test["is_attack"] == 0] > det.threshold).mean()
    assert 0.0 < fpr < 0.15  # held-out benign flows, target 5%


def test_too_little_benign_data_is_refused():
    with pytest.raises(ValueError):
        fit_detector(frame(100).head(100).assign(is_attack=1), 0.01)


@pytest.fixture()
def trained(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, dirty(make_frame(3000)), "cic2017")
    did = upload(client, h, p).json()["id"]
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    r = client.post(f"/api/v1/datasets/{did}/detector/train", headers=h)
    assert r.status_code == 202
    return client, h, did


def test_train_endpoint_stores_measured_metrics(trained):
    client, h, did = trained
    rec = client.get(f"/api/v1/datasets/{did}/detector", headers=h).json()
    assert rec["status"] == "ready", rec["error"]
    m = rec["metrics"]
    assert sum(m["confusion_matrix"].values()) == m["test_rows"]
    assert m["by_label"]["BENIGN"]["flagged_rate"] == pytest.approx(m["false_positive_rate"])
    counts = client.get("/api/v1/status").json()["counts"]
    assert counts["models"] == 1


def test_scores_and_top_anomalies(trained):
    client, h, did = trained
    hist = client.get(f"/api/v1/datasets/{did}/detector/scores", headers=h).json()
    n = sum(hist["benign"]) + sum(hist["attack"])
    assert n == client.get(f"/api/v1/datasets/{did}/detector", headers=h).json()["metrics"]["test_rows"]
    top = client.get(f"/api/v1/datasets/{did}/detector/anomalies?limit=5", headers=h).json()
    assert len(top) == 5 and [t["score"] for t in top] == sorted((t["score"] for t in top), reverse=True)
    assert len(top[0]["top_features"]) == 3


def test_training_needs_a_ready_dataset_and_the_right_role(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(300), "cic2017")
    did = upload(client, h, p).json()["id"]
    assert client.post(f"/api/v1/datasets/{did}/detector/train", headers=h).status_code == 409
    viewer = login(client, "viewer")
    assert client.post(f"/api/v1/datasets/{did}/detector/train", headers=viewer).status_code == 403
    assert client.get(f"/api/v1/datasets/{did}/detector", headers=viewer).status_code == 404
