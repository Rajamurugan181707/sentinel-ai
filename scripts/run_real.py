import json, secrets, sys, time
sys.stdout.reconfigure(encoding="utf-8")
import httpx

B = "http://127.0.0.1:8000/api/v1"
pw, email = secrets.token_urlsafe(18), "owner@example.com"
c = httpx.Client(timeout=None)
c.post(B + "/auth/bootstrap", json={"email": email, "password": pw})
h = {"Authorization": "Bearer " + c.post(B + "/auth/login", data={"username": email, "password": pw}).json()["access_token"]}
with open(sys.argv[1], "rb") as f:
    r = c.post(B + "/datasets", headers=h, data={"name": "CIC-IDS2017 (all days)"}, files={"file": ("cicids2017_combined.csv", f, "text/csv")})
d = r.json(); print("upload", r.status_code, d.get("status"), d.get("missing_required"), flush=True)
t0 = time.time(); c.post(f"{B}/datasets/{d['id']}/preprocess", headers=h)
while (ds := c.get(f"{B}/datasets/{d['id']}", headers=h).json())["status"] == "processing": time.sleep(5)
print("preprocess", ds["status"], ds["error"], f"{time.time()-t0:.0f}s", flush=True)
s = ds["summary"]
print({k: v for k, v in s.items() if k.startswith(("rows", "dropped", "split"))}, "\ntrain", s["train"]["rows"], s["train"]["labels"], "\ntest", s["test"]["rows"], s["test"]["labels"], "\nonly in test", s["labels_only_in_test"], flush=True)
t0 = time.time(); c.post(f"{B}/datasets/{d['id']}/detector/train", headers=h)
while (r := c.get(f"{B}/datasets/{d['id']}/detector", headers=h).json())["status"] == "training": time.sleep(3)
m = r["metrics"]; print("detector", r["status"], r["error"], f"{time.time()-t0:.0f}s")
print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items() if k not in ("by_label", "labels_only_in_test")})
print("by label", {k: (v["flows"], round(v["flagged_rate"], 3)) for k, v in m["by_label"].items()})
print("params", {k: v for k, v in r["params"].items() if k != "features"})
