import numpy as np
import pandas as pd
import pytest

from app.classification.families import family
from app.classification.model import fit_classifier
from app.evaluation.metrics import multiclass_metrics
from tests.fixtures import dirty, make_frame, to_csv
from tests.test_ingestion import data_dir, login, upload  # noqa: F401


def frame(n=3000, seed=0):
    df = make_frame(n, seed=seed).drop(columns="timestamp")
    df["is_attack"] = (df["label"] != "BENIGN").astype(int)
    return df


@pytest.mark.parametrize("label,fam", [
    ("BENIGN", "Benign"), ("DDoS", "DoS/DDoS"), ("DoS Hulk", "DoS/DDoS"), ("DoS slowloris", "DoS/DDoS"),
    ("FTP-Patator", "Brute force"), ("Web Attack - Brute Force", "Web attack"), ("PortScan", "Port scan"),
    ("Bot", "Botnet"), ("FTP-BruteForce", "Brute force"), ("SSH-Bruteforce", "Brute force"), ("DoS attacks-Hulk", "DoS/DDoS"), ("Benign", "Benign"), ("Infiltration", "Infiltration"), ("Heartbleed", "Heartbleed"), ("Mystery", "Mystery")])
def test_families(label, fam):
    assert family(label) == fam


def test_multiclass_metrics_by_hand():
    m = multiclass_metrics(["a", "a", "b", "b", "b"], ["a", "b", "b", "b", "a"], ["a", "b", "c"])
    assert m["per_class"]["a"]["recall"] == 0.5 and m["per_class"]["b"]["precision"] == pytest.approx(2 / 3)
    assert m["per_class"]["c"]["support"] == 0 and m["macro_f1"] == pytest.approx((0.5 + 2 / 3) / 2)  # empty class excluded
    assert np.array(m["confusion_matrix"]).sum() == 5


def test_validation_is_the_later_20_percent_of_each_category_and_never_overlaps_fitting():
    df = frame()
    fam = df["label"].map(family)
    clf, params, valid = fit_classifier(df, holdout=True)
    for f in fam.unique():
        pos = df.index[fam == f]
        assert list(valid.index[valid["family"] == f]) == list(pos[int(len(pos) * 0.8):])
    assert params["fit_period_rows"] + params["validation_rows"] == len(df)
    assert set(clf.classes) == {"Benign", "DoS/DDoS", "Port scan"}
    full, p2, none = fit_classifier(df, holdout=False)  # the saved model uses everything and has nothing held out
    assert p2["fit_period_rows"] == len(df) and len(none) == 0


def test_classifier_learns_the_fixture_and_explains_with_real_features():
    train, test = frame(4000, 0), frame(2000, 1)
    clf, _, _ = fit_classifier(train, holdout=False)
    proba, pred = clf.predict(test)
    assert (pred == test["label"].map(family).to_numpy()).mean() > 0.6 and np.allclose(proba.sum(axis=1), 1)
    why = clf.explain(test.head(5))
    assert len(why) == 5 and all(len(w) == 3 and w[0]["effect"] >= w[1]["effect"] for w in why)


def test_single_category_training_is_refused():
    with pytest.raises(ValueError):
        fit_classifier(frame(300).assign(label="BENIGN"), holdout=True)


@pytest.fixture()
def trained(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, dirty(make_frame(4000)), "cic2017")
    did = upload(client, h, p).json()["id"]
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    assert client.post(f"/api/v1/datasets/{did}/classifier/train", headers=h).status_code == 202
    return client, h, did


def test_train_endpoint_and_metrics_are_consistent(trained):
    client, h, did = trained
    rec = client.get(f"/api/v1/datasets/{did}/classifier", headers=h).json()
    assert rec["status"] == "ready", rec["error"]
    t = rec["metrics"]["test"]
    ds = client.get(f"/api/v1/datasets/{did}", headers=h).json()
    assert t["rows"] == ds["summary"]["test"]["rows"]
    assert sum(c["support"] for c in t["per_class"].values()) == t["rows"]
    assert sum(sum(r) for r in t["confusion_matrix"]) == t["rows"]
    assert sum(sum(v.values()) for v in t["predicted_as"].values()) == t["rows"]
    assert rec["metrics"]["validation"]["rows"] == rec["params"]["validation_rows"]
    assert client.get("/api/v1/status").json()["counts"]["models"] == 1


def test_predictions_endpoint(trained):
    client, h, did = trained
    r = client.get(f"/api/v1/datasets/{did}/classifier/predictions?limit=4", headers=h).json()
    assert len(r) == 4 and all(0 <= x["confidence"] <= 1 and len(x["top_features"]) == 3 for x in r)
    assert [x["confidence"] for x in r] == sorted((x["confidence"] for x in r), reverse=True)
    pa = client.get(f"/api/v1/datasets/{did}/classifier/predictions?label=BENIGN&limit=3", headers=h).json()
    assert all(x["true_label"] == "BENIGN" for x in pa)


def test_roles_and_readiness(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(300), "cic2017")
    did = upload(client, h, p).json()["id"]
    assert client.post(f"/api/v1/datasets/{did}/classifier/train", headers=h).status_code == 409
    assert client.post(f"/api/v1/datasets/{did}/classifier/train", headers=login(client, "viewer")).status_code == 403
