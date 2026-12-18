"""Trains the classifier on the dataset already in the database, through the API, as a throwaway admin."""
import secrets, sys, time
import httpx
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "backend")
from app.api.security import hash_password
from app.database.models import User
from app.database.session import SessionLocal

pw, email = secrets.token_urlsafe(18), f"run-{secrets.token_hex(3)}@example.com"
with SessionLocal() as db:
    db.add(User(email=email, password_hash=hash_password(pw), role="admin")); db.commit()
B = "http://127.0.0.1:8000/api/v1"; c = httpx.Client(timeout=None)
h = {"Authorization": "Bearer " + c.post(B + "/auth/login", data={"username": email, "password": pw}).json()["access_token"]}
did = c.get(B + "/datasets", headers=h).json()[0]["id"]
c.post(f"{B}/datasets/{did}/detector/train", headers=h)  # the detector record was cleared too
while c.get(f"{B}/datasets/{did}/detector", headers=h).json()["status"] == "training": time.sleep(3)
t0 = time.time(); print("train", c.post(f"{B}/datasets/{did}/classifier/train", headers=h).status_code, flush=True)
while (r := c.get(f"{B}/datasets/{did}/classifier", headers=h).json())["status"] == "training": time.sleep(5)
print(r["status"], r["error"], f"{time.time()-t0:.0f}s")
print("fit rows", r["params"]["fit_rows_per_class"])
for part in ("validation", "test"):
    m = r["metrics"][part]; ab = m["attack_vs_benign"]
    print(f"\n== {part}: {m['rows']} flows  accuracy {m['accuracy']:.4f}  macro-F1 {m['macro_f1']:.4f}")
    print("   attack-vs-benign:", {k: (round(v, 4) if isinstance(v, float) else v) for k, v in ab.items() if k != "test_rows"})
    for k, v in m["per_class"].items():
        if v["support"]: print(f"   {k:14s} support {v['support']:7d}  P {v['precision']:.3f}  R {v['recall']:.3f}  F1 {v['f1']:.3f}")
print("\nunseen in training:", r["metrics"]["test"]["unseen_in_training"])
print("test: true label -> predicted as"); [print("  ", k, v) for k, v in r["metrics"]["test"]["predicted_as"].items()]
print("top features:", [(f["feature"], round(f["importance"], 3)) for f in r["metrics"]["feature_importance"][:6]])
p = c.get(f"{B}/datasets/{did}/classifier/predictions?limit=1", headers=h).json()[0]
print("sample:", p["true_label"], "->", p["predicted"], round(p["confidence"], 3), [(f["feature"], round(f["effect"], 3)) for f in p["top_features"]])
