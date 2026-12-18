"""Shared plumbing for jobs that train or compute something in the background and keep a ModelRecord."""
import logging
from collections.abc import Callable

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.audit import audit
from app.database.models import Dataset, ModelRecord, User

log = logging.getLogger("sentinel.jobs")


def public_error(e: Exception) -> str:
    """Our own ValueErrors are written for users. Anything else may hold file paths or internals, so it stays in the log."""
    return str(e)[:255] if isinstance(e, ValueError) else "Failed unexpectedly; see the server log"


def latest(db: Session, dataset_id: int, kind: str, ready_only: bool = False) -> ModelRecord:
    q = select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == kind)
    if ready_only:
        q = q.where(ModelRecord.status == "ready")
    rec = db.scalars(q.order_by(ModelRecord.id.desc())).first()
    if rec is None:
        raise HTTPException(404, f"No {kind} result exists for this dataset yet")
    return rec


def _run(bind, record_id: int, fn: Callable[[int], tuple[dict, dict, str]]) -> None:
    with Session(bind=bind) as db:
        rec = db.get(ModelRecord, record_id)
        try:
            rec.params, rec.metrics, rec.artifact_path = fn(rec.dataset_id)
            rec.status, rec.error = "ready", None
        except Exception as e:  # background boundary: keep the failure visible instead of losing it
            log.exception("%s failed for dataset %s", rec.kind, rec.dataset_id)
            rec.status, rec.error = "failed", public_error(e)
        db.commit()


def start(db: Session, dataset_id: int, kind: str, fn, tasks: BackgroundTasks, user: User) -> ModelRecord:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    if ds.status != "ready":
        raise HTTPException(409, f"Dataset is {ds.status}; preprocess it first")
    if db.scalars(select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == kind,
                                            ModelRecord.status == "training")).first():
        raise HTTPException(409, "Already running")
    rec = ModelRecord(kind=kind, dataset_id=dataset_id, status="training")
    db.add(rec)
    db.commit()
    audit(db, f"{kind}.run", user.id, f"dataset {dataset_id}")
    tasks.add_task(_run, db.get_bind(), rec.id, fn)
    return rec
