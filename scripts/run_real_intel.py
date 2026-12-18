import json, secrets, sys, time
import httpx
sys.stdout.reconfigure(encoding="utf-8"); sys.path.insert(0, "backend")
from app.api.security import hash_password
from app.database.models import User
from app.database.session import SessionLocal
pw, email = secrets.token_urlsafe(18), f"run-{secrets.token_hex(3)}@example.com"
with SessionLocal() as db:
    db.add(User(email=email, password_hash=hash_password(pw), role="admin")); db.commit()
B = "http://127.0.0.1:8000/api/v1"; c = httpx.Client(timeout=None)
h = {"Authorization": "Bearer " + c.post(B + "/auth/login", data={"username": email, "password": pw}).json()["access_token"]}
did = c.get(B + "/datasets", headers=h).json()[0]["id"]
print("forecast run", c.post(f"{B}/datasets/{did}/forecast/run", headers=h).status_code)
while (r := c.get(f"{B}/datasets/{did}/forecast", headers=h).json())["status"] == "training": time.sleep(2)
print("forecast:", r["status"], "|", r["error"])
s = c.get(f"{B}/datasets/{did}/intelligence/summary", headers=h).json(); print("summary", json.dumps({k: v for k, v in s.items() if k != "forecast"}))
for e in c.get(f"{B}/datasets/{did}/intelligence/events?min_severity=critical&limit=3", headers=h).json():
    print(e["severity"], e["category"], "| true:", e["dataset_label"]); [print("   -", x) for x in e["reasons"]]; print("   drivers:", [(d["feature"], round(d["effect"], 2)) for d in e["drivers"]])
ev = c.get(f"{B}/datasets/{did}/intelligence/events?min_severity=medium&limit=100", headers=h).json()
from collections import Counter; print("top-100 medium+ events by true label:", Counter(e["dataset_label"] for e in ev))
