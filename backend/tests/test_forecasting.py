import numpy as np
import pandas as pd
import pytest

from app.forecasting import model as fm
from app.forecasting.series import MIN_WINDOWS, build_series, pick_step
from app.intelligence.engine import severity
from tests.fixtures import make_frame, to_csv
from tests.test_ingestion import data_dir, login, upload  # noqa: F401


def ar_series(n=400, seed=0, phi=0.85):
    rng = np.random.default_rng(seed)
    y = np.zeros(n)
    for t in range(1, n):
        y[t] = np.clip((1 - phi) * 0.3 + phi * y[t - 1] + rng.normal(0, 0.03), 0, 1)
    return y, rng.integers(50, 150, n)


def test_features_at_t_ignore_the_future():
    y, flows = ar_series()
    a = fm.features(y, flows)
    y2 = y.copy()
    y2[300:] += 0.5
    b = fm.features(y2, flows)
    pd.testing.assert_frame_equal(a.iloc[:300], b.iloc[:300])


def test_backtest_never_uses_data_after_the_block_it_predicts():
    y, flows = ar_series()
    base = fm.backtest(y, flows, horizon=3)
    y2 = y.copy()
    y2[int(0.9 * len(y)):] = 1.0  # rewrite the final 10% of history
    alt = fm.backtest(y2, flows, horizon=3)
    early = base["at"] < int(0.8 * len(y))
    assert early.sum() > 20
    assert np.allclose(base["pred"][early], alt["pred"][alt["at"] < int(0.8 * len(y))])


def test_model_beats_series_mean_on_autocorrelated_data_and_reports_all_baselines():
    y, flows = ar_series(800, phi=0.98)  # slow-moving, so the recent past carries real information
    bt = fm.backtest(y, flows, horizon=3)
    m = bt["mae"]
    assert set(m) >= {"model", "persistence", "ewma", "series_mean", "skill_vs_persistence"}
    assert m["model"] < m["series_mean"]


def test_interval_coverage_is_measured_on_held_out_errors():
    y, flows = ar_series(800, seed=3)
    bt = fm.backtest(y, flows, horizon=3)
    cal = fm.interval_calibration(bt["truth"], bt["pred"])
    assert cal["lower"] < 0 < cal["upper"] and 0.55 < cal["held_out_coverage"] < 0.99


def test_levels_come_from_the_first_half_and_emerging_flags_a_ramp():
    y = np.concatenate([np.full(100, 0.05) + np.random.default_rng(1).normal(0, 0.005, 100), np.linspace(0.05, 0.6, 60)])
    thr = fm.level_thresholds(y)
    assert fm.level(0.0, thr) == "low" and fm.level(0.6, thr) == "critical"
    flags = fm.emerging(y)
    assert not flags[:100].any() and flags[100:].any()


def test_window_size_and_minimum_history():
    assert pick_step(pd.Timedelta("10h")) == "1min" and pick_step(pd.Timedelta("2h")) == "30s"
    ts = pd.Series(pd.date_range("2020-01-01", periods=10, freq="1min"))
    with pytest.raises(ValueError):
        build_series(ts, np.zeros(10), None, step="1min")
    ts = pd.Series(pd.date_range("2020-01-01", periods=MIN_WINDOWS * 2, freq="30s"))
    s = build_series(ts, np.arange(len(ts)) % 2 == 0, None, step="1min")
    assert len(s) == MIN_WINDOWS and (s["rate"] == 0.5).all() and s["flows"].sum() == len(ts)


def test_severity_rules():
    p = np.array([0.0, 0.6, 0.95, 0.95, 0.2, 0.7])
    f = np.array([False, False, False, True, True, True])
    assert severity(p, f).tolist() == [0, 1, 2, 3, 1, 2]


@pytest.fixture()
def pipeline(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(6000), "cic2017")
    did = upload(client, h, p).json()["id"]
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    client.post(f"/api/v1/datasets/{did}/detector/train", headers=h)
    client.post(f"/api/v1/datasets/{did}/classifier/train", headers=h)
    return client, h, did


def test_forecast_end_to_end(pipeline):
    client, h, did = pipeline
    assert client.post(f"/api/v1/datasets/{did}/forecast/run", headers=h).status_code == 202
    rec = client.get(f"/api/v1/datasets/{did}/forecast", headers=h).json()
    assert rec["status"] == "ready", rec["error"]
    m = rec["metrics"]
    assert 0 <= m["forecast"]["lower"] <= m["forecast"]["rate"] <= m["forecast"]["upper"] <= 1 or m["forecast"]["lower"] <= m["forecast"]["upper"]
    assert m["forecast"]["level"] in ("low", "elevated", "high", "critical") and m["limitations"]
    assert rec["params"]["signals"] == ["classifier", "detector"]


def test_intelligence_end_to_end(pipeline):
    client, h, did = pipeline
    client.post(f"/api/v1/datasets/{did}/forecast/run", headers=h)
    s = client.get(f"/api/v1/datasets/{did}/intelligence/summary", headers=h).json()
    ds = client.get(f"/api/v1/datasets/{did}", headers=h).json()
    assert sum(s["by_severity"].values()) == s["flows"] == ds["summary"]["test"]["rows"]
    assert s["signals"] == {"classifier": True, "detector": True, "forecast": True}
    ev = client.get(f"/api/v1/datasets/{did}/intelligence/events?min_severity=high&limit=5", headers=h).json()
    assert ev and all(e["severity"] in ("high", "critical") and e["reasons"] and e["drivers"] for e in ev)
    order = {"high": 2, "critical": 3}
    assert [order[e["severity"]] for e in ev] == sorted((order[e["severity"]] for e in ev), reverse=True)


def test_forecast_refuses_data_without_timestamps_and_intelligence_needs_a_model(client, tmp_path):
    h = login(client)
    p = tmp_path / "n.csv"
    from tests.fixtures import LAYOUTS

    make_frame(1500).drop(columns="timestamp").rename(columns=LAYOUTS["cic2017"]).to_csv(p, index=False)
    did = upload(client, h, p).json()["id"]
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    assert client.get(f"/api/v1/datasets/{did}/intelligence/summary", headers=h).status_code == 409
    client.post(f"/api/v1/datasets/{did}/detector/train", headers=h)
    client.post(f"/api/v1/datasets/{did}/forecast/run", headers=h)
    rec = client.get(f"/api/v1/datasets/{did}/forecast", headers=h).json()
    assert rec["status"] == "failed" and "timestamps" in rec["error"]
