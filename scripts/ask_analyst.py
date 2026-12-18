"""Asks the AI analyst one question through the running API. Usage: python scripts/ask_analyst.py "question" [dataset_id]
Credentials: SENTINEL_DEMO_EMAIL / SENTINEL_DEMO_PASSWORD (env or backend/.env)."""
import os, sys
from pathlib import Path
import httpx

sys.stdout.reconfigure(encoding="utf-8")
env_file = Path(__file__).resolve().parent.parent / "backend" / ".env"
env = dict(l.split("=", 1) for l in env_file.read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#")) if env_file.exists() else {}
email = os.environ.get("SENTINEL_DEMO_EMAIL") or env.get("SENTINEL_DEMO_EMAIL")
pw = os.environ.get("SENTINEL_DEMO_PASSWORD") or env.get("SENTINEL_DEMO_PASSWORD")
base = "http://127.0.0.1:8000/api/v1"
c = httpx.Client(timeout=180)
c.headers["Authorization"] = "Bearer " + c.post(base + "/auth/login", data={"username": email, "password": pw}).json()["access_token"]
ds = sys.argv[2] if len(sys.argv) > 2 else c.get(base + "/datasets").json()[0]["id"]
print("status:", c.get(f"{base}/datasets/{ds}/analyst/status").json())
r = c.post(f"{base}/datasets/{ds}/analyst/ask", json={"question": sys.argv[1]})
if r.status_code != 200:
    sys.exit(f"{r.status_code}: {r.text}")
j = r.json()
print("\n" + j["answer"])
print("\ntools used:", [(s["tool"], s["input"]) for s in j["sources"]], "| model:", j["model"], "| tokens:", j["tokens"])
