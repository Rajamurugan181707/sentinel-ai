def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok"}


def test_status_counts_come_from_the_database(client, db):
    from app.database.models import Dataset

    body = client.get("/api/v1/status").json()
    assert body["counts"] == {"datasets": 0, "flows": 0, "models": 0, "anomalies": None}
    assert next(m for m in body["modules"] if m["key"] == "database")["status"] == "ready"
    db.add_all([Dataset(name="a", filename="a.csv", rows=100), Dataset(name="b", filename="b.csv", rows=250)])
    db.commit()
    counts = client.get("/api/v1/status").json()["counts"]
    assert counts["datasets"] == 2 and counts["flows"] == 350


def test_analyst_is_not_reported_ready_without_credentials(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    mods = {m["key"]: m["status"] for m in client.get("/api/v1/status").json()["modules"]}
    assert mods["analyst"] == "not_configured"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-real")
    assert {m["key"]: m["status"] for m in client.get("/api/v1/status").json()["modules"]}["analyst"] == "ready"
