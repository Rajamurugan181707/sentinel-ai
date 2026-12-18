from datetime import UTC, datetime, timedelta

import pytest
from pydantic import SecretStr
from sqlalchemy import func, select

from app import mailer
from app.api import auth as auth_module
from app.config import settings
from app.database.models import LoginCode, User

PW = "correct-horse-battery"


@pytest.fixture()
def mail(monkeypatch):
    """Email sign-in switched on, with every 'sent' code captured instead of mailed."""
    monkeypatch.setattr(settings, "email_dev_log", True)
    auth_module._code_requests.clear()
    sent = []
    monkeypatch.setattr(auth_module, "send_code", lambda to, code: sent.append((to, code)))
    return sent


def start(client, email="reader@example.com"):
    return client.post("/api/v1/auth/email/start", json={"email": email})


def verify(client, code, email="reader@example.com"):
    return client.post("/api/v1/auth/email/verify", json={"email": email, "code": code})


def test_off_until_a_mail_server_or_dev_log_is_set(client):
    assert start(client).status_code == 503 and verify(client, "123456").status_code == 503
    assert client.get("/api/v1/status").json()["email_login"] is False


def test_a_valid_email_gets_in_as_a_read_only_viewer(client, mail):
    assert client.get("/api/v1/status").json()["email_login"] is True
    r = start(client)
    assert r.status_code == 202 and mail[0][0] == "reader@example.com" and len(mail[0][1]) == 6
    tok = verify(client, mail[0][1]).json()["access_token"]
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["email"] == "reader@example.com" and me["role"] == "viewer"
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/v1/datasets", headers=h).status_code == 200  # can look
    assert client.post("/api/v1/datasets", headers=h, data={"name": "x"}, files={"file": ("x.csv", b"a,b\n1,2\n")}).status_code == 403
    assert client.post("/api/v1/datasets/1/analyst/ask", headers=h, json={"question": "hi"}).status_code == 403  # no AI spend either


def test_same_person_again_is_the_same_account_and_has_no_password(client, mail, db):
    start(client)
    verify(client, mail[-1][1])
    start(client, "READER@example.com")  # case does not matter
    verify(client, mail[-1][1], "READER@example.com")
    assert db.scalar(select(func.count()).select_from(User)) == 1
    assert client.post("/api/v1/auth/login", data={"username": "reader@example.com", "password": PW}).status_code == 401


def test_an_existing_account_signs_in_as_itself_and_the_answer_does_not_reveal_it(client, mail):
    client.post("/api/v1/auth/bootstrap", json={"email": "boss@example.com", "password": PW})
    a, b = start(client, "boss@example.com"), start(client, "stranger@example.com")
    assert a.status_code == b.status_code == 202 and a.json() == b.json()
    tok = verify(client, mail[0][1], "boss@example.com").json()["access_token"]
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()["role"] == "admin"


def test_only_a_hash_of_the_code_is_stored(client, mail, db):
    start(client)
    row = db.scalars(select(LoginCode)).one()
    assert row.code_hash != mail[0][1] and len(row.code_hash) == 64 and mail[0][1] not in row.code_hash


def test_codes_work_once_and_only_a_few_guesses_are_allowed(client, mail):
    start(client)
    code = mail[0][1]
    assert verify(client, code).status_code == 200
    assert verify(client, code).status_code == 401  # spent
    start(client)
    good = mail[-1][1]
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(settings.code_attempts):
        assert verify(client, wrong).status_code == 401
    assert verify(client, good).status_code == 401  # guessing locked this code even for the right answer


def test_codes_expire(client, mail, db):
    start(client)
    row = db.scalars(select(LoginCode)).one()
    row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    db.commit()
    assert verify(client, mail[0][1]).status_code == 401


def test_requests_are_limited_per_email_and_per_address(client, mail, monkeypatch):
    for _ in range(settings.codes_per_hour_per_email):
        assert start(client).status_code == 202
    assert start(client).status_code == 429  # email bombing stops here
    monkeypatch.setattr(settings, "codes_per_hour_per_ip", 2)
    auth_module._code_requests.clear()
    assert start(client, "a@example.com").status_code == 202 and start(client, "b@example.com").status_code == 202
    assert start(client, "c@example.com").status_code == 429


@pytest.mark.parametrize("bad", ["not-an-email", "a@b", "a@b.com\nBcc: victim@example.com", "", "x" * 250 + "@example.com"])
def test_bad_addresses_are_rejected(client, mail, bad):
    assert start(client, bad).status_code == 422 and mail == []


def test_a_failed_send_leaves_no_code_behind(client, mail, db, monkeypatch):
    def broken(to, code):
        raise OSError("mail server down")

    monkeypatch.setattr(auth_module, "send_code", broken)
    assert start(client).status_code == 502
    assert db.scalar(select(func.count()).select_from(LoginCode)) == 0


def test_the_mail_is_built_and_sent_over_tls(monkeypatch):
    log = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=None, context=None):
            log.append(("connect", host, port, type(self).__name__))

        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self, context=None): log.append(("starttls",))
        def login(self, u, p): log.append(("login", u, p))
        def send_message(self, m): log.append(("message", m["To"], m["Subject"], m.get_content()))

    class FakeSSL(FakeSMTP):
        pass

    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSSL)
    monkeypatch.setattr(settings, "smtp_host", "mail.example.com")
    monkeypatch.setattr(settings, "smtp_user", "bot@example.com")
    monkeypatch.setattr(settings, "smtp_password", SecretStr("app-password"))
    mailer.send_code("reader@example.com", "123456")
    kinds = [x[0] for x in log]
    assert kinds == ["connect", "starttls", "login", "message"] and log[0][3] == "FakeSMTP"
    assert log[3][1] == "reader@example.com" and "123456" in log[3][3] and "SENTINEL" in log[3][2]
    log.clear()
    monkeypatch.setattr(settings, "smtp_port", 465)
    mailer.send_code("reader@example.com", "654321")
    assert log[0][3] == "FakeSSL" and "starttls" not in [x[0] for x in log]  # port 465 is TLS from the start


def test_mail_goes_over_https_when_a_brevo_key_is_set(monkeypatch):
    import json

    sent = []

    class Reply:
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(req, timeout=None):
        sent.append((req.full_url, req.get_header("Api-key"), json.loads(req.data)))
        return Reply()

    monkeypatch.setattr(mailer.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(settings, "brevo_api_key", SecretStr("brevo-key"))
    monkeypatch.setattr(settings, "smtp_from", "sender@example.com")
    assert mailer.email_ready()
    mailer.send_code("reader@example.com", "123456")
    url, key, body = sent[0]
    assert url == "https://api.brevo.com/v3/smtp/email" and key == "brevo-key"
    assert body["to"] == [{"email": "reader@example.com"}] and body["sender"]["email"] == "sender@example.com" and "123456" in body["textContent"]
    monkeypatch.setattr(settings, "smtp_from", None)
    with pytest.raises(OSError):
        mailer.send_code("reader@example.com", "123456")  # no verified sender: fails loudly, and the caller deletes the code
