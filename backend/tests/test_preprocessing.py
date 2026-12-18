import numpy as np
import pandas as pd
import pytest

from app.preprocessing.clean import clean, parse_timestamps
from app.preprocessing.split import time_split
from tests.fixtures import dirty, make_frame, to_csv
from tests.test_ingestion import data_dir, login, upload  # noqa: F401


def test_clean_accounts_for_every_row_and_removes_bad_values():
    raw = dirty(make_frame(600))
    raw["timestamp"] = parse_timestamps(raw["timestamp"])
    df, rep = clean(raw.copy())
    dropped = rep["dropped_missing_or_infinite"] + rep["dropped_negative_counts"] + rep["dropped_duplicates"]
    assert rep["rows_final"] == 605 - dropped and len(raw) == 605
    assert rep["dropped_missing_or_infinite"] == 3 and rep["dropped_negative_counts"] == 1 and rep["dropped_duplicates"] == 5
    num = df.select_dtypes("number")
    assert np.isfinite(num.to_numpy()).all()
    assert (df["is_attack"] == (df["label"] != "BENIGN")).all()


def test_timestamp_formats_pick_the_best_parse():
    us = pd.Series(["07/13/2017 08:00:00", "07/13/2017 09:00:00"])  # 13 can only be a day in d/m, a month never
    assert parse_timestamps(us).notna().all() and parse_timestamps(us).iloc[0].month == 7


def test_split_is_strictly_in_time_with_no_shared_timestamp():
    df = make_frame(1000)
    df["timestamp"] = parse_timestamps(df["timestamp"])
    df.loc[690:710, "timestamp"] = df.loc[700, "timestamp"]  # a tie that straddles the 70% cut
    df["is_attack"] = 0
    train, test, basis = time_split(df.sample(frac=1, random_state=1))  # shuffled input must not matter
    assert basis == "timestamp" and len(train) + len(test) == 1000
    assert train["timestamp"].max() < test["timestamp"].min()


def test_split_without_timestamps_says_so():
    train, test, basis = time_split(make_frame(100).drop(columns="timestamp"))
    assert basis == "file_order" and len(train) == 70 and len(test) == 30


@pytest.fixture()
def ready(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, dirty(make_frame(1000)), "cic2017")
    ds = upload(client, h, p).json()
    r = client.post(f"/api/v1/datasets/{ds['id']}/preprocess", headers=h)
    assert r.status_code == 202
    return client, h, ds["id"]


def test_pipeline_end_to_end_and_no_leakage(ready):
    client, h, did = ready
    ds = client.get(f"/api/v1/datasets/{did}", headers=h).json()  # background task has finished under TestClient
    assert ds["status"] == "ready", ds["error"]
    s = ds["summary"]
    assert ds["rows"] == s["rows_final"] == s["train"]["rows"] + s["test"]["rows"]
    assert s["rows_read"] - s["dropped_missing_or_infinite"] - s["dropped_negative_counts"] - s["dropped_duplicates"] == s["rows_final"]
    assert s["split_basis"] == "timestamp"

    from app.preprocessing.pipeline import processed_dir

    tr = pd.read_csv(processed_dir(did) / "train.csv.gz", parse_dates=["timestamp"])
    te = pd.read_csv(processed_dir(did) / "test.csv.gz", parse_dates=["timestamp"])
    assert tr["timestamp"].max() < te["timestamp"].min()
    cols = [c for c in tr.columns if c != "timestamp"]
    assert len(pd.merge(tr[cols], te[cols], how="inner")) == 0  # no identical flow on both sides
    assert sum(s["train"]["labels"].values()) == len(tr)


def test_stats_match_a_recomputation(ready):
    client, h, did = ready
    st = client.get(f"/api/v1/datasets/{did}/stats", headers=h).json()
    from app.preprocessing.pipeline import processed_dir

    both = pd.concat([pd.read_csv(processed_dir(did) / f"{n}.csv.gz") for n in ("train", "test")])
    assert st["flows"] == len(both)
    assert st["packets"]["forward"] == int(both["fwd_pkts"].sum())
    assert st["attack_flows"] == int(both["is_attack"].sum())
    assert sum(t["flows"] for t in st["timeline"]) == len(both)


def test_stats_refused_until_ready(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(), "cic2017")
    did = upload(client, h, p).json()["id"]
    assert client.get(f"/api/v1/datasets/{did}/stats", headers=h).status_code == 409


def test_missing_required_blocks_preprocessing_until_mapped(client, tmp_path):
    h = login(client)
    p = tmp_path / "odd.csv"
    from tests.fixtures import LAYOUTS

    make_frame(300).rename(columns={**LAYOUTS["cic2017"], "label": "attack_type"}).to_csv(p, index=False)
    ds = upload(client, h, p).json()
    assert ds["status"] == "needs_mapping" and "label" in ds["missing_required"]
    assert client.post(f"/api/v1/datasets/{ds['id']}/preprocess", headers=h).status_code == 422
    cols = client.get(f"/api/v1/datasets/{ds['id']}/schema", headers=h).json()["mapping"]
    r = client.post(f"/api/v1/datasets/{ds['id']}/mapping", headers=h, json={"mapping": {**cols, "attack_type": "label"}})
    assert r.json()["missing_required"] == []
    assert client.post(f"/api/v1/datasets/{ds['id']}/preprocess", headers=h).status_code == 202
