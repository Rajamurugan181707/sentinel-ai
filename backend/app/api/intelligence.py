from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api import jobs
from app.api.security import current_user
from app.classification import service as cls_service
from app.database.models import User
from app.database.session import get_db
from app.intelligence import engine

router = APIRouter(prefix="/datasets/{dataset_id}/intelligence", tags=["intelligence"])


def _optional(db: Session, dataset_id: int, kind: str):
    try:
        return jobs.latest(db, dataset_id, kind, ready_only=True)
    except HTTPException:
        return None


def _need_a_signal(db: Session, dataset_id: int):
    cls, det = _optional(db, dataset_id, "classification"), _optional(db, dataset_id, "detection")
    if cls is None and det is None:
        raise HTTPException(409, "Train the classifier or the anomaly detector first")
    return cls, det


@router.get("/summary")
def summary(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    _need_a_signal(db, dataset_id)
    fc = _optional(db, dataset_id, "forecasting")
    return engine.summary(dataset_id, fc.metrics if fc else None)


@router.get("/events")
def events(
    dataset_id: int,
    min_severity: str = Query("medium", pattern="^(medium|high|critical)$"),
    limit: int = Query(25, ge=1, le=100),
    _: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    cls, det = _need_a_signal(db, dataset_id)
    clf = cls_service.load(dataset_id)[0] if cls else None
    return engine.events(dataset_id, min_severity, limit, det.metrics.get("threshold") if det else None, clf)
