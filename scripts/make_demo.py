"""Records what the dashboard reads from a running backend into static files for the read-only demo.
Usage: python scripts/make_demo.py   (backend on :8000; credentials SENTINEL_DEMO_EMAIL / SENTINEL_DEMO_PASSWORD in env or backend/.env)
Writes frontend/demo-data/*.json. The AI analyst answers are real ones, asked now and saved."""
import json, os, re, sys, time
from datetime import date
from pathlib import Path

import httpx

sys.stdout.reconfigure(encoding="utf-8")
root = Path(__file__).resolve().parent.parent
out = root / "frontend" / "demo-data"
env_file = root / "backend" / ".env"
env = dict(l.split("=", 1) for l in env_file.read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#")) if env_file.exists() else {}
email = os.environ.get("SENTINEL_DEMO_EMAIL") or env["SENTINEL_DEMO_EMAIL"]
pw = os.environ.get("SENTINEL_DEMO_PASSWORD") or env["SENTINEL_DEMO_PASSWORD"]
base = "http://127.0.0.1:8000/api/v1"
slug = lambda p: re.sub(r"[^A-Za-z0-9]+", "_", p).strip("_")  # the frontend uses the same rule

c = httpx.Client(timeout=300)
c.headers["Authorization"] = "Bearer " + c.post(base + "/auth/login", data={"username": email, "password": pw}).json()["access_token"]
for f in out.glob("*.json"):
    f.unlink()
saved = 0


def record(path, body=None):
    global saved
    r = c.get(base + path)
    if r.status_code != 200:
        print(f"skip {r.status_code} {path}")
        return None
    (out / f"{slug(path)}.json").write_text(json.dumps(r.json()), encoding="utf-8")
    saved += 1
    return r.json()


record("/status")
datasets = record("/datasets")
questions = ["Summarise what happened in this dataset.", "Why were the top events rated high severity?",
             "How reliable is the forecast, and what are its limits?", "What should I investigate first?"]
answers = {}
for ds in datasets:
    if ds["status"] != "ready":
        continue
    d = f"/datasets/{ds['id']}"
    for p in ("/stats", "/detector", "/detector/scores", "/detector/anomalies?limit=15", "/classifier", "/classifier/predictions?limit=15",
              "/forecast", "/intelligence/summary", "/intelligence/events?min_severity=high&limit=8"):
        record(d + p)
    for sev in ("medium", "high", "critical"):
        record(f"{d}/intelligence/events?min_severity={sev}&limit=12")
    for label in ds["summary"]["test"]["labels"]:
        record(f"{d}/classifier/predictions?limit=15&label={label}")
    answers[ds["id"]] = []
    for q in questions:
        for attempt in range(3):  # the model service is sometimes busy
            r = c.post(f"{base}{d}/analyst/ask", json={"question": q})
            if r.status_code == 200:
                j = r.json()
                answers[ds["id"]].append({"question": q, "answer": j["answer"], "tools": sorted({s["tool"] for s in j["sources"]}), "model": j["model"]})
                print(f"answer ok  dataset {ds['id']}: {q[:40]}")
                break
            print(f"answer {r.status_code}, retrying")
            time.sleep(8)
(out / "analyst_answers.json").write_text(json.dumps({"recorded": date.today().isoformat(), "answers": answers}), encoding="utf-8")
size = sum(f.stat().st_size for f in out.glob("*.json"))
print(f"saved {saved} responses + {sum(len(v) for v in answers.values())} analyst answers, {size/1e6:.1f} MB")
