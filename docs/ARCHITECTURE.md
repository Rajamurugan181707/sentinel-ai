# SENTINEL AI architecture

Problem statement: SIH26153, AI-based network attack forecasting from network traffic data.

## Principle

Nothing on screen is invented. Every number comes from the backend, and every backend number comes from real data or a trained model. Until a module is built, the API reports it as `not_implemented` and the UI says so.

## Layout

```
sentinel-ai/
  backend/               Python, FastAPI
    app/
      ingestion/         CSV upload, validation, schema mapping (Phase 3)
      preprocessing/     cleaning, feature extraction, time-based split (Phase 3)
      detection/         Isolation Forest, trained on benign flows only (Phase 4)
      classification/    Random Forest / XGBoost, labelled threat classes (Phase 5)
      forecasting/       time-window aggregation, short-term threat level (Phase 6)
      intelligence/      combines scores into explainable assessments (Phase 6 to 7)
      evaluation/        metrics: precision, recall, F1, ROC-AUC, confusion matrix (Phase 4 to 5)
      database/          SQLAlchemy models, sessions (Phase 2)
      api/               FastAPI routers and schemas
    tests/
  frontend/              React, TypeScript, Tailwind, Recharts, Lucide
  docs/
  docker-compose.yml     PostgreSQL for local development
```

## Data flow

```
CSV upload -> ingestion (validate, map columns) -> preprocessing (clean, split by time)
   -> detection (anomaly score) + classification (category, probability)
   -> forecasting (suspicious flows per time window -> short-term level)
   -> intelligence (explainable assessment) -> API -> dashboard + AI analyst
```

Anomaly detection says a flow looks unusual. Forecasting says what the suspicious-activity level is likely to be in the next windows. They are separate modules and separate screens.

## API contract (Phase 1)

| Endpoint | Purpose |
|---|---|
| `GET /api/v1/health` | process is up |
| `GET /api/v1/status` | version, per-module readiness, measured counts (`null` until measured) |

Later phases add `/auth`, `/datasets`, `/models`, `/detections`, `/forecasts`, `/analyst`, and a `/ws` stream.

## Phases

1. Architecture and frontend foundation (this phase)
2. Backend APIs and database
3. Dataset ingestion and preprocessing
4. Anomaly detection
5. Threat classification
6. Forecasting
7. AI security analyst
8. Dashboard integration
9. Testing and demonstration

## Security rules that apply from the start

- Uploaded files are parsed as data and never executed.
- Allowed upload types and maximum size are set in `app/config.py`.
- Secrets come from environment variables, never from the repository (`.env` is git-ignored).
- Authentication and role-based access arrive in Phase 2.
- Only authorised datasets and traffic are used. No scanning or exploitation features.
