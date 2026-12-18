import pytest
from sqlalchemy import select

from app.api import auth as auth_module
from app.config import settings
from app.database.models import AuditLog
from tests.fixtures import make_frame, to_csv
from tests.test_ingestion import data_dir, login, upload  # noqa: F401

PW = "correct-horse-battery"


@pytest.fixture(autouse=True)
def fresh_limiter():
    auth_module._failures.clear()


def post_login(client, user, pw):
    return client.post("/api/v1/auth/login", data={"username": user, "password": pw})


def test_repeated_failed_sign_ins_are_locked_out_per_address_and_email(client):
    client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": PW})
    for _ in range(settings.login_failures_per_10min):
        assert post_login(client, "a@example.com", "wrong-password-1").status_code == 401
    assert post_login(client, "a@example.com", PW).status_code == 429  # even the right password waits
    assert post_login(client, "other@example.com", "wrong-password-1").status_code == 401  # another email is not locked


def test_success_clears_the_failure_count(client):
    client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": PW})
    for _ in range(settings.login_failures_per_10min - 1):
        post_login(client, "a@example.com", "wrong-password-1")
    assert post_login(client, "a@example.com", PW).status_code == 200
    assert post_login(client, "a@example.com", "wrong-password-1").status_code == 401  # counting restarted


def test_unknown_email_still_costs_a_password_check(client, monkeypatch):
    calls = []
    real = auth_module.verify_password
    monkeypatch.setattr(auth_module, "verify_password", lambda h, p: calls.append(h) or real(h, p))
    post_login(client, "nobody@example.com", "whatever-password")
    assert len(calls) == 1 and calls[0] == auth_module.DUMMY_HASH


def test_a_password_typed_into_the_email_box_is_not_logged(client, db):
    post_login(client, "hunter2-my-real-password", "x")
    post_login(client, "real@example.com", "x")
    details = [a.detail for a in db.scalars(select(AuditLog).where(AuditLog.action == "login.failed"))]
    assert details == ["[not an email]", "real@example.com"]


def test_docs_are_off_and_headers_are_set(client):
    assert client.get("/docs").status_code == 404 and client.get("/openapi.json").status_code == 404
    h = client.get("/api/v1/health").headers
    assert h["x-content-type-options"] == "nosniff" and h["cache-control"] == "no-store" and h["x-frame-options"] == "DENY"


def test_unexpected_failures_do_not_leak_internals_but_user_errors_do(client, tmp_path, monkeypatch):
    from app.api import classification, datasets
    from app.classification import service

    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(600), "cic2017")
    did = upload(client, h, p).json()["id"]

    def boom(*a, **k):
        raise RuntimeError(r"could not open C:\secret\place\file.csv")

    real = datasets.preprocess
    monkeypatch.setattr(datasets, "preprocess", boom)
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    ds = client.get(f"/api/v1/datasets/{did}", headers=h).json()
    assert ds["status"] == "failed" and "secret" not in ds["error"] and "server log" in ds["error"]

    monkeypatch.setattr(datasets, "preprocess", real)  # not monkeypatch.undo(): that would also undo the data-dir fixture
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    monkeypatch.setattr(service, "train_and_evaluate", lambda i: (_ for _ in ()).throw(ValueError("Needs at least two categories")))
    client.post(f"/api/v1/datasets/{did}/classifier/train", headers=h)
    assert client.get(f"/api/v1/datasets/{did}/classifier", headers=h).json()["error"] == "Needs at least two categories"
    assert classification  # imported for the patch target above


def test_tokens_expire_and_cannot_be_forged(client):
    import jwt

    client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": PW})
    forged = jwt.encode({"sub": "1", "exp": 9999999999}, "not-the-server-key", algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"}).status_code == 401
    expired = jwt.encode({"sub": "1", "exp": 1}, settings.secret_key, algorithm="HS256")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    none_alg = jwt.encode({"sub": "1"}, key="", algorithm="none")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {none_alg}"}).status_code == 401
