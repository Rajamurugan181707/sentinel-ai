from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api import analyst, auth, classification, datasets, detection, forecasting, intelligence
from app.analyst.agent import analyst_configured
from app.config import settings
from app.mailer import email_ready
from app.database.models import Dataset, ModelRecord, User
from app.database.session import get_db

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(datasets.router)
router.include_router(detection.router)
router.include_router(classification.router)
router.include_router(forecasting.router)
router.include_router(intelligence.router)
router.include_router(analyst.router)

# Readiness is declared here and flipped to "ready" only when the module really works.
MODULES = [
    {"key": "ingestion", "label": "Dataset ingestion", "phase": 3, "status": "ready"},
    {"key": "preprocessing", "label": "Preprocessing", "phase": 3, "status": "ready"},
    {"key": "detection", "label": "Anomaly detection", "phase": 4, "status": "ready"},
    {"key": "classification", "label": "Threat classification", "phase": 5, "status": "ready"},
    {"key": "forecasting", "label": "Attack forecasting", "phase": 6, "status": "ready"},
    {"key": "intelligence", "label": "Threat intelligence", "phase": 6, "status": "ready"},
    {"key": "analyst", "label": "AI security analyst", "phase": 7, "status": "not_configured"},
]


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/status")
def status(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
        counts = {
            "datasets": db.scalar(select(func.count()).select_from(Dataset)),
            "flows": db.scalar(select(func.coalesce(func.sum(Dataset.rows), 0))),
            "models": db.scalar(select(func.count()).select_from(ModelRecord).where(ModelRecord.status == "ready")),
            "anomalies": None,  # measured once detection exists (Phase 4)
        }
        database = "ready"
    except SQLAlchemyError:
        counts = {"datasets": None, "flows": None, "models": None, "anomalies": None}
        database = "unavailable"
    modules = [{"key": "database", "label": "Database", "phase": 2, "status": database}]
    modules += [{"status": "not_implemented", **m} for m in MODULES]
    for m in modules:
        if m["key"] == "analyst" and analyst_configured():
            m["status"] = "ready"
    try:  # the sign-in page shows its first-time setup link only while that setup can still work
        setup_open = settings.bootstrap_enabled and not db.scalar(select(func.count()).select_from(User))
    except SQLAlchemyError:
        setup_open = False
    return {"name": settings.app_name, "version": settings.version, "modules": modules, "counts": counts, "setup_open": bool(setup_open), "email_login": email_ready()}
