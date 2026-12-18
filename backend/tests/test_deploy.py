import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select

from app.api.auth import ensure_admin
from app.config import Settings, settings
from app.database.models import User

PW = "correct-horse-battery"


def test_database_url_gets_the_psycopg_driver():
    assert Settings(database_url="postgres://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"
    assert Settings(database_url="postgresql+psycopg://u:p@h/db").database_url == "postgresql+psycopg://u:p@h/db"


def test_admin_from_the_environment_is_created_once(db, monkeypatch):
    assert ensure_admin(db) is False  # nothing configured
    monkeypatch.setattr(settings, "admin_email", "root@example.com")
    monkeypatch.setattr(settings, "admin_password", SecretStr(PW))
    assert ensure_admin(db) is True
    user = db.scalars(select(User)).one()
    assert user.role == "admin" and user.password_hash != PW
    assert ensure_admin(db) is False  # a restart does not create or reset anything


def test_a_weak_environment_password_stops_startup(db, monkeypatch):
    monkeypatch.setattr(settings, "admin_email", "root@example.com")
    monkeypatch.setattr(settings, "admin_password", SecretStr("short"))
    with pytest.raises(RuntimeError):
        ensure_admin(db)


def test_bootstrap_can_be_switched_off(client, monkeypatch):
    monkeypatch.setattr(settings, "bootstrap_enabled", False)
    assert client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": PW}).status_code == 404


@pytest.fixture()
def site(tmp_path, monkeypatch, db):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>dashboard</html>")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path.parent / "secret.txt").write_text("outside the build folder")
    monkeypatch.setattr(settings, "static_dir", str(tmp_path))
    from app.database.session import get_db
    from app.main import create_app

    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_the_dashboard_is_served_with_a_content_security_policy(site):
    r = site.get("/models")  # a browser route: falls back to the app shell
    assert r.status_code == 200 and "dashboard" in r.text
    assert "default-src 'self'" in r.headers["content-security-policy"] and "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert site.get("/assets/app.js").text == "console.log(1)"


def test_api_stays_api_and_nothing_outside_the_build_is_served(site):
    assert site.get("/api/v1/health").json() == {"status": "ok"}
    assert site.get("/api/v1/nope").status_code == 404 and "dashboard" not in site.get("/api/v1/nope").text
    for p in ("../secret.txt", "..%2fsecret.txt", "%2e%2e/secret.txt"):
        assert "outside the build folder" not in site.get("/" + p).text
    assert site.get("/api/v1/health").headers["cache-control"] == "no-store"
    assert "cache-control" not in site.get("/assets/app.js").headers or site.get("/assets/app.js").headers["cache-control"] != "no-store"


# ---- data bundle ----

def _ready_dataset(client, tmp_path):
    from tests.fixtures import make_frame, to_csv
    from tests.test_ingestion import login, upload

    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(3000), "cic2017")
    did = upload(client, h, p).json()["id"]
    client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    client.post(f"/api/v1/datasets/{did}/detector/train", headers=h)
    client.post(f"/api/v1/datasets/{did}/classifier/train", headers=h)
    return h, did


def test_bundle_round_trip_restores_results_on_an_empty_server(client, db, tmp_path, monkeypatch):
    import shutil

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.bundle import export_bundle, import_bundle
    from app.database.models import Dataset, ModelRecord
    from app.database.session import Base
    from tests.test_ingestion import data_dir  # noqa: F401

    h, did = _ready_dataset(client, tmp_path)
    before = client.get(f"/api/v1/datasets/{did}/classifier", headers=h).json()["metrics"]["test"]["accuracy"]
    out = tmp_path / "bundle.zip"
    assert export_bundle(db, out) == {"datasets": 1, "models": 2}

    shutil.rmtree(tmp_path / "data")  # a brand-new server: empty database and no files
    fresh = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(fresh)
    with sessionmaker(bind=fresh, expire_on_commit=False)() as new_db:
        assert import_bundle(new_db, out) == {"datasets": 1, "models": 2}
        ds = new_db.get(Dataset, did)
        assert ds.status == "ready" and ds.rows > 0 and ds.stored_name == "" and ds.summary["split_basis"] == "timestamp"
        rec = new_db.scalars(select(ModelRecord).where(ModelRecord.kind == "classification")).one()
        assert rec.metrics["test"]["accuracy"] == before
        with pytest.raises(RuntimeError):
            import_bundle(new_db, out)  # a second import would mix two servers' results
    from app.preprocessing.pipeline import processed_dir

    assert (processed_dir(did) / "classifier.joblib").is_file() and (processed_dir(did) / "test.csv.gz").is_file()


def test_a_bundle_cannot_write_outside_the_data_folder(db, tmp_path, monkeypatch):
    import json
    import zipfile

    from app.bundle import import_bundle
    from tests.test_ingestion import data_dir  # noqa: F401

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("manifest.json", json.dumps({"datasets": [], "models": []}))
        z.writestr("../outside.txt", "x")
    with pytest.raises(RuntimeError):
        import_bundle(db, evil)
    assert not (tmp_path.parent / "outside.txt").exists()


def test_a_dataset_without_its_original_upload_cannot_be_reprocessed(client, db, tmp_path, monkeypatch):
    from app.database.models import Dataset
    from tests.test_ingestion import data_dir  # noqa: F401

    h, did = _ready_dataset(client, tmp_path)
    db.get(Dataset, did).stored_name = ""
    db.commit()
    r = client.post(f"/api/v1/datasets/{did}/preprocess", headers=h)
    assert r.status_code == 409 and "original upload" in r.json()["detail"]
    assert client.get(f"/api/v1/datasets/{did}", headers=h).json()["status"] == "ready"  # still usable


def test_traffic_statistics_are_saved_and_reused_until_the_data_changes(client, tmp_path, monkeypatch):
    from app import cache
    from app.preprocessing import stats

    h, did = _ready_dataset(client, tmp_path)
    runs = []
    real = stats._compute
    monkeypatch.setattr(stats, "_compute", lambda d: runs.append(1) or real(d))
    first = client.get(f"/api/v1/datasets/{did}/stats", headers=h).json()
    cache._store.clear()  # as after a restart: only the saved file remains
    assert client.get(f"/api/v1/datasets/{did}/stats", headers=h).json() == first and len(runs) == 1
    from app.preprocessing.pipeline import processed_dir

    with open(processed_dir(did) / "test.csv.gz", "ab") as f:  # the data changed, so the saved figures are stale
        f.write(b"\x00")
    cache._store.clear()
    try:
        client.get(f"/api/v1/datasets/{did}/stats", headers=h)
    except Exception:
        pass  # the appended byte makes the file unreadable; what matters is that it tried to recompute
    assert len(runs) == 2


def test_status_says_whether_first_time_setup_is_open(client, monkeypatch):
    assert client.get("/api/v1/status").json()["setup_open"] is True
    monkeypatch.setattr(settings, "bootstrap_enabled", False)
    assert client.get("/api/v1/status").json()["setup_open"] is False
    monkeypatch.setattr(settings, "bootstrap_enabled", True)
    client.post("/api/v1/auth/bootstrap", json={"email": "a@example.com", "password": PW})
    assert client.get("/api/v1/status").json()["setup_open"] is False  # closes by itself once an admin exists


def test_ensure_bundle_restores_files_a_restart_wiped_and_imports_into_an_empty_database(client, db, tmp_path, monkeypatch):
    import shutil

    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.bundle import ensure_bundle, export_bundle
    from app.database.session import Base
    from app.preprocessing.pipeline import processed_dir
    from tests.test_ingestion import data_dir  # noqa: F401

    h, did = _ready_dataset(client, tmp_path)
    out = tmp_path / "bundle.zip"
    export_bundle(db, out)
    assert ensure_bundle(db, tmp_path / "missing.zip") == {"skipped": "no bundle at that path"}
    assert ensure_bundle(db, out) == {"restored_files": 0}  # nothing is missing, nothing is touched

    shutil.rmtree(tmp_path / "data")  # the host restarted: the database is kept, the disk is not
    assert ensure_bundle(db, out)["restored_files"] > 0
    assert (processed_dir(did) / "classifier.joblib").is_file()
    assert client.get(f"/api/v1/datasets/{did}/classifier", headers=h).status_code == 200  # served again without re-importing

    shutil.rmtree(tmp_path / "data")
    fresh = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(fresh)
    with sessionmaker(bind=fresh, expire_on_commit=False)() as new_db:
        assert ensure_bundle(new_db, out) == {"imported": {"datasets": 1, "models": 2}}
