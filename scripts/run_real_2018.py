import json, secrets, sys, time
from collections import Counter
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
with open(sys.argv[1], "rb") as f:
    d = c.post(B + "/datasets", headers=h, data={"name": "CSE-CIC-IDS2018 (14-16 Feb)"}, files={"file": ("cicids2018_combined.csv", f, "text/csv")}).json()
did = d["id"]; print("dataset", did, d["status"], d["missing_required"], flush=True)
def wait(url, busy):
    while (r := c.get(url, headers=h).json())["status"] == busy: time.sleep(4)
    return r
c.post(f"{B}/datasets/{did}/preprocess", headers=h); ds = wait(f"{B}/datasets/{did}", "processing")
s = ds["summary"]; print("preprocess", ds["status"], ds["error"], {k: v for k, v in s.items() if k.startswith(("rows", "dropped", "split"))})
print(" train", s["train"]["rows"], s["train"]["time_range"], s["train"]["labels"]); print(" test ", s["test"]["rows"], s["test"]["time_range"], s["test"]["labels"], flush=True)
for kind, name in (("detector", "detector"), ("classifier", "classifier")):
    c.post(f"{B}/datasets/{did}/{kind}/train", headers=h); r = wait(f"{B}/datasets/{did}/{kind}", "training"); m = r["metrics"]
    print(f"\n{name}:", r["status"], r["error"])
    if name == "detector":
        print(" ", {k: round(v, 4) for k, v in m.items() if k in ("roc_auc", "recall", "precision", "false_positive_rate")}, {k: round(v["flagged_rate"], 3) for k, v in m["by_label"].items()})
    else:
        for part in ("validation", "test"):
            t = m[part]; print(f"  {part}: acc {t['accuracy']:.4f} macroF1 {t['macro_f1']:.4f} attack-vs-benign", {k: round(v, 4) for k, v in t["attack_vs_benign"].items() if k in ("recall", "precision", "false_positive_rate", "roc_auc")})
            print("    per class", {k: (v["support"], round(v["recall"], 3)) for k, v in t["per_class"].items() if v["support"]})
        print("  test true label -> predicted as", m["test"]["predicted_as"], "| unseen:", m["test"]["unseen_in_training"], flush=True)
c.post(f"{B}/datasets/{did}/forecast/run", headers=h); r = wait(f"{B}/datasets/{did}/forecast", "training")
print("\nforecast:", r["status"], r["error"])
if r["status"] == "ready":
    m = r["metrics"]; print(" params", r["params"]); print(" backtest MAE", {k: round(v, 4) for k, v in m["backtest_mae"].items() if isinstance(v, float)}, "origins", m["backtest_mae"]["origins"])
    print(" interval", {k: round(v, 3) for k, v in m["interval"].items()}); print(" thresholds", {k: round(v, 3) for k, v in m["thresholds"].items()})
    print(" current", m["current"], "\n next", m["forecast"], "\n emerging windows", m["emerging_windows"]); [print("  -", x) for x in m["limitations"]]
sm = c.get(f"{B}/datasets/{did}/intelligence/summary", headers=h).json(); print("\nintelligence", json.dumps({k: v for k, v in sm.items() if k != "forecast"}))
ev = c.get(f"{B}/datasets/{did}/intelligence/events?min_severity=high&limit=100", headers=h).json()
print("top-100 high+ by true label:", dict(Counter(e["dataset_label"] for e in ev)))
if ev: e = ev[0]; print(e["severity"], e["category"], "| true", e["dataset_label"], "|", e["timestamp"]); [print("   -", x) for x in e["reasons"]]; print("   drivers", [(d["feature"], round(d["effect"], 2)) for d in e["drivers"]])
