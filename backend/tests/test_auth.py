from sqlalchemy import select

from app.database.models import AuditLog

PW = "correct-horse-battery"


def bootstrap(client, email="admin@example.com"):
    return client.post("/api/v1/auth/bootstrap", json={"email": email, "password": PW})


def token(client, email="admin@example.com", pw=PW):
    r = client.post("/api/v1/auth/login", data={"username": email, "password": pw})
    return r


def auth(client, email="admin@example.com"):
    return {"Authorization": f"Bearer {token(client, email).json()['access_token']}"}


def test_bootstrap_once_and_first_user_is_admin(client):
    r = bootstrap(client)
    assert r.status_code == 201 and r.json()["role"] == "admin" and "password" not in r.text
    assert bootstrap(client, "other@example.com").status_code == 409


def test_short_password_rejected(client):
    r = client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": "short"})
    assert r.status_code == 422


def test_login_and_me(client):
    bootstrap(client)
    assert client.get("/api/v1/auth/me", headers=auth(client)).json()["email"] == "admin@example.com"


def test_wrong_password_and_unknown_email_look_the_same_and_are_audited(client, db):
    bootstrap(client)
    a = token(client, pw="wrong-password-123")
    b = token(client, email="nobody@example.com")
    assert a.status_code == b.status_code == 401 and a.json() == b.json()
    assert len(db.scalars(select(AuditLog).where(AuditLog.action == "login.failed")).all()) == 2


def test_protected_routes_need_a_valid_token(client):
    assert client.get("/api/v1/datasets").status_code == 401
    assert client.get("/api/v1/datasets", headers={"Authorization": "Bearer junk"}).status_code == 401


def test_only_admin_creates_users_and_roles_apply(client):
    bootstrap(client)
    admin = auth(client)
    r = client.post("/api/v1/auth/users", headers=admin, json={"email": "v@example.com", "password": PW, "role": "viewer"})
    assert r.status_code == 201
    viewer = auth(client, "v@example.com")
    assert client.get("/api/v1/datasets", headers=viewer).status_code == 200
    r = client.post("/api/v1/auth/users", headers=viewer, json={"email": "x@example.com", "password": PW})
    assert r.status_code == 403
    dup = client.post("/api/v1/auth/users", headers=admin, json={"email": "V@example.com", "password": PW})
    assert dup.status_code == 409  # emails are case-insensitive


def test_dataset_lookup(client, db):
    from app.database.models import Dataset

    bootstrap(client)
    db.add(Dataset(name="cic", filename="cic.csv", rows=5))
    db.commit()
    h = auth(client)
    assert client.get("/api/v1/datasets/1", headers=h).json()["name"] == "cic"
    assert client.get("/api/v1/datasets/99", headers=h).status_code == 404
