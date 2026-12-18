"""Black-box check of a running backend: signs in and calls every read endpoint for every ready dataset.
Usage: python scripts/smoke.py [base_url]    Credentials: SENTINEL_DEMO_EMAIL / SENTINEL_DEMO_PASSWORD (env or backend/.env)
Exit code 1 if anything answers 5xx or an unexpected status."""
import os, sys, time
from pathlib import Path
import httpx

base = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000") + "/api/v1"
env = {}
for line in (Path(__file__).resolve().parent.parent / "backend" / ".env").read_text().splitlines() if (Path(__file__).resolve().parent.parent / "backend" / ".env").exists() else []:
    if "=" in line and not line.startswith("#"):
        k, v = line.split("=", 1); env[k] = v
email = os.environ.get("SENTINEL_DEMO_EMAIL") or env.get("SENTINEL_DEMO_EMAIL")
pw = os.environ.get("SENTINEL_DEMO_PASSWORD") or env.get("SENTINEL_DEMO_PASSWORD")
if not (email and pw):
    sys.exit("No demo credentials: set SENTINEL_DEMO_EMAIL and SENTINEL_DEMO_PASSWORD")

c = httpx.Client(timeout=120)
bad = 0
def check(name, path, ok=(200,), allow=()):
    global bad
    t = time.time(); r = c.get(base + path); ms = (time.time() - t) * 1000
    good = r.status_code in ok or r.status_code in allow
    note = "" if r.status_code in ok else ("  (expected: nothing run yet)" if good else f"  <-- {r.text[:120]}")
    bad += not good
    print(f"{'ok  ' if good else 'FAIL'} {r.status_code} {ms:6.0f} ms  {name}{note}")
    return r

print("anonymous requests must be refused:")
for p in ("/datasets", "/auth/me"):
    r = c.get(base + p); bad += r.status_code != 401; print(f"{'ok  ' if r.status_code == 401 else 'FAIL'} {r.status_code}  {p}")
r = c.post(base + "/auth/login", data={"username": email, "password": pw})
if r.status_code != 200: sys.exit(f"sign-in failed ({r.status_code})")
c.headers["Authorization"] = "Bearer " + r.json()["access_token"]
print("\nsigned in")
check("status", "/status")
for ds in check("datasets", "/datasets").json():
    if ds["status"] != "ready": print(f"skip {ds['name']} ({ds['status']})"); continue
    d = f"/datasets/{ds['id']}"; print(f"\n{ds['name']}")
    for name, path, allow in [("traffic stats", "/stats", ()), ("detector", "/detector", (404,)), ("detector scores", "/detector/scores", (404,)),
                              ("top anomalies", "/detector/anomalies?limit=5", (404,)), ("classifier", "/classifier", (404,)),
                              ("predictions", "/classifier/predictions?limit=5", (404,)), ("forecast", "/forecast", (404,)),
                              ("intelligence summary", "/intelligence/summary", (409,)), ("events", "/intelligence/events?min_severity=high&limit=5", (409,)),
                              ("analyst status", "/analyst/status", ())]:
        check(name, d + path, allow=allow)
print("\nFAILED" if bad else "\nall checks passed")
sys.exit(1 if bad else 0)
