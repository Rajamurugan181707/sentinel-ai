import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.jobs import public_error
from app.api.schemas import DetectorOut
from app.api.security import current_user, require_role
from app.database.audit import audit
from app.database.models import Dataset, ModelRecord, User
from app.database.session import get_db
from app.detection import service

router = APIRouter(prefix="/datasets/{dataset_id}/detector", tags=["detection"])
writer = require_role("admin", "analyst")
log = logging.getLogger("sentinel.detection")


def _latest(db: Session, dataset_id: int, ready_only: bool = False) -> ModelRecord:
    q = select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == "detection")
    if ready_only:
        q = q.where(ModelRecord.status == "ready")
    rec = db.scalars(q.order_by(ModelRecord.id.desc())).first()
    if rec is None:
        raise HTTPException(404, "No detector has been trained for this dataset")
    return rec


def _run(bind, record_id: int) -> None:
    with Session(bind=bind) as db:
        rec = db.get(ModelRecord, record_id)
        try:
            rec.params, rec.metrics, rec.artifact_path = service.train_and_evaluate(rec.dataset_id)
            rec.status, rec.error = "ready", None
        except Exception as e:  # background boundary: keep the failure visible instead of losing it
            log.exception("detector training failed for dataset %s", rec.dataset_id)
            rec.status, rec.error = "failed", public_error(e)
        db.commit()


@router.post("/train", response_model=DetectorOut, status_code=202)
def train(dataset_id: int, tasks: BackgroundTasks, user: User = Depends(writer), db: Session = Depends(get_db)):
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    if ds.status != "ready":
        raise HTTPException(409, f"Dataset is {ds.status}; preprocess it first")
    running = db.scalars(select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.status == "training")).first()
    if running:
        raise HTTPException(409, "Training is already running")
    rec = ModelRecord(kind="detection", dataset_id=dataset_id, status="training")
    db.add(rec)
    db.commit()
    audit(db, "detector.train", user.id, f"dataset {dataset_id}")
    tasks.add_task(_run, db.get_bind(), rec.id)
    return rec


@router.get("", response_model=DetectorOut)
def status(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return _latest(db, dataset_id)


@router.get("/scores")
def scores(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    _latest(db, dataset_id, ready_only=True)
    _, test, sc = service.load(dataset_id)
    return service.score_histogram(test, sc)


@router.get("/anomalies")
def anomalies(dataset_id: int, limit: int = Query(25, ge=1, le=200), _: User = Depends(current_user), db: Session = Depends(get_db)):
    _latest(db, dataset_id, ready_only=True)
    det, test, sc = service.load(dataset_id)
    top = sc["score"].nlargest(limit).index
    rows, why = test.loc[top], det.explain(test.loc[top])
    return [
        {"row": int(i), "score": float(sc["score"][i]), "flagged": bool(sc["flagged"][i]), "label": r["label"],
         "timestamp": r.get("timestamp"), "dst_port": None if r.get("dst_port") != r.get("dst_port") else int(r["dst_port"]),
         "top_features": w}
        for (i, r), w in zip(rows.iterrows(), why)
    ]
