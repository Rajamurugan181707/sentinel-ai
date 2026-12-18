import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.jobs import public_error
from app.api.schemas import DetectorOut
from app.api.security import current_user, require_role
from app.classification import service
from app.database.audit import audit
from app.database.models import Dataset, ModelRecord, User
from app.database.session import get_db

router = APIRouter(prefix="/datasets/{dataset_id}/classifier", tags=["classification"])
writer = require_role("admin", "analyst")
log = logging.getLogger("sentinel.classification")


def _latest(db: Session, dataset_id: int, ready_only: bool = False) -> ModelRecord:
    q = select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == "classification")
    if ready_only:
        q = q.where(ModelRecord.status == "ready")
    rec = db.scalars(q.order_by(ModelRecord.id.desc())).first()
    if rec is None:
        raise HTTPException(404, "No classifier has been trained for this dataset")
    return rec


def _run(bind, record_id: int) -> None:
    with Session(bind=bind) as db:
        rec = db.get(ModelRecord, record_id)
        try:
            rec.params, rec.metrics, rec.artifact_path = service.train_and_evaluate(rec.dataset_id)
            rec.status, rec.error = "ready", None
        except Exception as e:  # background boundary: keep the failure visible instead of losing it
            log.exception("classifier training failed for dataset %s", rec.dataset_id)
            rec.status, rec.error = "failed", public_error(e)
        db.commit()


@router.post("/train", response_model=DetectorOut, status_code=202)
def train(dataset_id: int, tasks: BackgroundTasks, user: User = Depends(writer), db: Session = Depends(get_db)):
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    if ds.status != "ready":
        raise HTTPException(409, f"Dataset is {ds.status}; preprocess it first")
    if db.scalars(select(ModelRecord).where(ModelRecord.dataset_id == dataset_id, ModelRecord.kind == "classification",
                                            ModelRecord.status == "training")).first():
        raise HTTPException(409, "Training is already running")
    rec = ModelRecord(kind="classification", dataset_id=dataset_id, status="training")
    db.add(rec)
    db.commit()
    audit(db, "classifier.train", user.id, f"dataset {dataset_id}")
    tasks.add_task(_run, db.get_bind(), rec.id)
    return rec


@router.get("", response_model=DetectorOut)
def status(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return _latest(db, dataset_id)


@router.get("/predictions")
def predictions(
    dataset_id: int,
    label: str | None = Query(None, description="only flows whose true label is this"),
    limit: int = Query(20, ge=1, le=200),
    _: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Most confident predictions first, each with its class probabilities and the features that drove it."""
    _latest(db, dataset_id, ready_only=True)
    clf, test, pred = service.load(dataset_id)
    mask = (test["label"] == label) if label else (pred["pred"] != "Benign")
    idx = pred.loc[mask, "confidence"].nlargest(limit).index
    rows = test.loc[idx]
    proba, _ = clf.predict(rows)
    why = clf.explain(rows)
    out = []
    for (i, r), p, w in zip(rows.iterrows(), proba, why):
        top = p.argsort()[::-1][:3]
        out.append({"row": int(i), "true_label": r["label"], "predicted": pred["pred"][i],
                    "confidence": float(pred["confidence"][i]),
                    "probabilities": {clf.classes[j]: float(p[j]) for j in top}, "top_features": w})
    return out
