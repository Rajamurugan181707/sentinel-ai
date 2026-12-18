# SENTINEL AI

Intelligent network attack forecasting and threat intelligence (SIH26153, AI-based network attack forecasting from network traffic data).

It reads flow-based traffic datasets (CICIDS2017, CSE-CIC-IDS2018), learns normal behaviour, classifies threats, forecasts short-term suspicious activity, and explains its results. Every number on screen comes from the backend; where something has not been run, the page says so.

## What it does

| Module | What it is |
|---|---|
| Ingestion and preprocessing | CSV upload with type, size and content checks; column mapping for both datasets; cleaning; duplicate removal; time-based train/test split |
| Anomaly detection | Isolation Forest trained on benign flows only; threshold set on held-out benign flows |
| Threat classification | Random Forest over threat categories, with per-prediction feature explanations |
| Attack forecasting | Suspicious-rate series per time window, gradient-boosted forecast, walk-forward backtest against naive baselines, honest limitations |
| Threat intelligence | Combines the above into severities, each with written reasons |
| AI security analyst | Claude or Gemini answering only through read-only tools over the results above |
| Dashboard | React, TypeScript, Tailwind, Recharts |

**Live demo (read-only, recorded results): https://sentinel-ai-demo-three.vercel.app**

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). A guided walkthrough and the measured results: [docs/DEMO.md](docs/DEMO.md).

## Run it

Needs Python 3.11+, Node 20.19+, and PostgreSQL 16 (`docker compose up -d db`, or a local install).

```powershell
copy backend\.env.example backend\.env      # then edit it
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd frontend; npm install; cd ..
scripts\start.ps1                           # backend on :8000, frontend on :5173
```

Open http://127.0.0.1:5173 and choose "First time? Set up the administrator" (works once, so do it right after installing). Then upload a dataset on the Dataset management page, clean and split it, and train the models.

The AI analyst needs `SENTINEL_ANTHROPIC_API_KEY` (Claude) or `SENTINEL_GEMINI_API_KEY` (Gemini) in `backend/.env`. Without one the page says the analyst is not configured. Either way, the model sees only the results of seven read-only tools, which include a few example flows, so those leave your machine for the provider you choose.

## Check it

```powershell
cd backend; ..\.venv\Scripts\python -m pytest         # 113 tests
cd ..\frontend; npm run build                         # type check and build
.venv\Scripts\python scripts\smoke.py                 # against a running backend
```

## Datasets

The datasets are not in this repository. Get them from the Canadian Institute for Cybersecurity (University of New Brunswick) and cite their papers when you use them:

- CICIDS2017: Sharafaldin, Habibi Lashkari, Ghorbani, "Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization", ICISSP 2018.
- CSE-CIC-IDS2018: the same group, with the Communications Security Establishment.

`scripts/prepare_days.py` joins day files in time order into one upload. The CICIDS2017 "MachineLearningCSV" release has no timestamps, so its split follows file order and forecasting is refused for it.

## Signing in with an email

Anyone can sign in with their own email address: they type it, receive a 6-digit code, and enter it. A new address gets a read-only viewer account (they can look at everything, not upload, train or use the AI). The person must be able to read that inbox, so a typed-in address that is not theirs gets them nothing. Administrators and analysts can use the same code, or their password.

It needs a mail server. Put these in `backend/.env`: `SENTINEL_SMTP_HOST`, `SENTINEL_SMTP_PORT`, `SENTINEL_SMTP_USER`, `SENTINEL_SMTP_PASSWORD` and `SENTINEL_SMTP_FROM`. With Gmail: host `smtp.gmail.com`, port 587, your address as the user, and an app password (Google account, Security, 2-step verification, App passwords). For local testing without a mail server set `SENTINEL_EMAIL_DEV_LOG=true` and read the code in the backend's log. Without either, the option stays hidden.

Limits: 3 codes an hour per address, 20 an hour per connection, 5 tries per code, codes expire in 10 minutes and work once, and only a keyed hash of a code is stored. The server keeps the email addresses of people who sign in, so treat them as personal data. For anyone but you to reach it, the full app has to be hosted (see docs/DEPLOY.md); the free demo link has no sign-in.

## Security notes

- Passwords: Argon2, 12 characters minimum. Tokens: signed, 60 minutes, role read from the database on every request.
- Failed sign-ins are rate limited per address and email; unknown emails cost the same as wrong passwords; only well-formed emails reach the audit log.
- Uploads are stored under random names and are never executed or unpickled. Only the app's own trained models are loaded.
- API docs are off unless `SENTINEL_DOCS_ENABLED=true`. Responses carry no-store and nosniff headers.
- Background failures show users a generic message unless the error was written for them; details stay in the server log.
- Known limits: the sign-in token lives in session storage (a script injected into the page could read it; the app renders no raw HTML); rate limiters are per process; the first-administrator setup is open until used; all signed-in users see all datasets; serve it over HTTPS in any real deployment.

## License

MIT, see [LICENSE](LICENSE). The datasets have their own terms; see the University of New Brunswick pages above.

## Putting it online

See [docs/DEPLOY.md](docs/DEPLOY.md): one container, a host blueprint, a data bundle for the results, and what it costs. The container was built and tested locally as a fresh server; it has not run on a host yet.
