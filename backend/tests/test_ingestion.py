import pytest

from app.ingestion.schema import detect_mapping, missing_required, validate_mapping
from tests.fixtures import LAYOUTS, make_frame, to_csv

PW = "correct-horse-battery"


@pytest.fixture(autouse=True)
def data_dir(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "data_dir", str(tmp_path / "data"))
    return tmp_path


def login(client, role="admin", email=None):
    email = email or f"{role}@example.com"
    if role == "admin":
        client.post("/api/v1/auth/bootstrap", json={"email": email, "password": PW})
        tok = client.post("/api/v1/auth/login", data={"username": email, "password": PW}).json()["access_token"]
        return {"Authorization": f"Bearer {tok}"}
    admin = login(client, "admin")
    client.post("/api/v1/auth/users", headers=admin, json={"email": email, "password": PW, "role": role})
    tok = client.post("/api/v1/auth/login", data={"username": email, "password": PW}).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def upload(client, headers, path, name="d", filename="d.csv"):
    with open(path, "rb") as f:
        return client.post("/api/v1/datasets", headers=headers, data={"name": name}, files={"file": (filename, f, "text/csv")})


@pytest.mark.parametrize("layout", ["cic2017", "cse2018"])
def test_both_real_layouts_map_completely(layout):
    cols = list(LAYOUTS[layout].values())
    mapping = detect_mapping(cols)
    assert set(mapping.values()) == set(LAYOUTS[layout])
    assert missing_required(mapping) == []


def test_missing_required_columns_are_reported():
    assert "label" in missing_required(detect_mapping(["Flow Duration", "Foo"]))


def test_override_must_name_real_columns():
    with pytest.raises(ValueError):
        validate_mapping({"nope": "label"}, ["a"])
    with pytest.raises(ValueError):
        validate_mapping({"a": "not_a_feature"}, ["a"])


def test_upload_maps_columns_and_stores_under_a_random_name(client, tmp_path):
    h = login(client)
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(), "cic2017")
    r = upload(client, h, p, filename="../../evil name.csv")
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "uploaded" and body["missing_required"] == []
    assert body["filename"] == "evil name.csv"
    from app.ingestion.storage import data_root

    names = [f.name for f in data_root().iterdir()]
    assert len(names) == 1 and len(names[0]) == 36 and names[0].endswith(".csv")  # random hex, not the user's name


def test_upload_rejects_wrong_type_binary_and_oversize(client, tmp_path, monkeypatch):
    h = login(client)
    exe = tmp_path / "a.exe"
    exe.write_bytes(b"MZ\x00\x00")
    assert upload(client, h, exe, filename="a.exe").status_code == 400
    fake = tmp_path / "b.csv"
    fake.write_bytes(b"MZ\x90\x00\x03\x00\x00\x00,\n" * 10)
    assert upload(client, h, fake, filename="b.csv").status_code == 400
    big = tmp_path / "c.csv"
    to_csv(big, make_frame(), "cic2017")
    from app.config import settings

    monkeypatch.setattr(settings, "upload_max_mb", 0)
    assert upload(client, h, big, filename="c.csv").status_code == 413
    from app.ingestion.storage import data_root

    assert list(data_root().iterdir()) == []  # nothing left behind after rejections


def test_viewer_cannot_upload_and_anonymous_is_rejected(client, tmp_path):
    p = tmp_path / "x.csv"
    to_csv(p, make_frame(), "cic2017")
    assert upload(client, {}, p).status_code == 401
    viewer = login(client, "viewer")
    assert upload(client, viewer, p).status_code == 403
