import logging
import os

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.jobs import public_error
from app.api.schemas import DatasetOut, MappingIn, SchemaOut, UploadOut
from app.api.security import current_user, require_role
from app.database.audit import audit
from app.database.models import Dataset, User
from app.database.session import get_db
from app.ingestion.schema import detect_mapping, missing_required, validate_mapping
from app.ingestion.storage import data_root, read_header, save_upload
from app.preprocessing.pipeline import preprocess
from app.preprocessing.stats import traffic_stats

router = APIRouter(prefix="/datasets", tags=["datasets"])
writer = require_role("admin", "analyst")
log = logging.getLogger("sentinel.datasets")


def _get(db: Session, dataset_id: int) -> Dataset:
    ds = db.get(Dataset, dataset_id)
    if ds is None:
        raise HTTPException(404, "Dataset not found")
    return ds


@router.get("", response_model=list[DatasetOut])
def list_datasets(_: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(Dataset).order_by(Dataset.id.desc())).all()


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return _get(db, dataset_id)


@router.post("", response_model=UploadOut, status_code=201)
def upload(
    name: str = Form(min_length=1, max_length=120),
    file: UploadFile = File(...),
    user: User = Depends(writer),
    db: Session = Depends(get_db),
):
    shown = os.path.basename(file.filename or "")[:255]
    stored, size = save_upload(shown, file.file)
    try:
        columns = read_header(stored)
    except HTTPException:
        (data_root() / stored).unlink(missing_ok=True)
        raise
    mapping = detect_mapping(columns)
    missing = missing_required(mapping)
    ds = Dataset(name=name, filename=shown, stored_name=stored, column_map=mapping, created_by=user.id,
                 status="needs_mapping" if missing else "uploaded")
    db.add(ds)
    db.commit()
    audit(db, "dataset.upload", user.id, f"{shown} {size} bytes")
    return {**DatasetOut.model_validate(ds).model_dump(), "mapping": mapping, "missing_required": missing}


@router.get("/{dataset_id}/schema", response_model=SchemaOut)
def schema(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    ds = _get(db, dataset_id)
    mapping = ds.column_map or {}
    return {"columns": read_header(ds.stored_name), "mapping": mapping, "missing_required": missing_required(mapping)}


@router.post("/{dataset_id}/mapping", response_model=SchemaOut)
def set_mapping(dataset_id: int, body: MappingIn, user: User = Depends(writer), db: Session = Depends(get_db)):
    ds = _get(db, dataset_id)
    if ds.status == "processing":
        raise HTTPException(409, "Dataset is being processed")
    columns = read_header(ds.stored_name)
    try:
        validate_mapping(body.mapping, columns)
    except ValueError as e:
        raise HTTPException(422, str(e))
    missing = missing_required(body.mapping)
    ds.column_map, ds.status = body.mapping, ("needs_mapping" if missing else "uploaded")
    db.commit()
    audit(db, "dataset.mapping", user.id, f"dataset {ds.id}")
    return {"columns": columns, "mapping": body.mapping, "missing_required": missing}


def _run_preprocess(bind, dataset_id: int) -> None:
    with Session(bind=bind) as db:
        ds = db.get(Dataset, dataset_id)
        try:
            summary = preprocess(ds.id, ds.stored_name, ds.column_map)
            ds.summary, ds.rows, ds.status, ds.error = summary, summary["rows_final"], "ready", None
        except Exception as e:  # background boundary: record the failure instead of losing it
            log.exception("preprocessing failed for dataset %s", dataset_id)
            ds.status, ds.error = "failed", public_error(e)
        db.commit()


@router.post("/{dataset_id}/preprocess", response_model=DatasetOut, status_code=202)
def start_preprocess(dataset_id: int, tasks: BackgroundTasks, user: User = Depends(writer), db: Session = Depends(get_db)):
    ds = _get(db, dataset_id)
    if ds.status == "processing":
        raise HTTPException(409, "Already processing")
    if missing_required(ds.column_map or {}):
        raise HTTPException(422, "Map the required columns first")
    if not (data_root() / ds.stored_name).is_file():
        raise HTTPException(409, "The original upload is not on this server, so this dataset cannot be processed again")
    ds.status, ds.error = "processing", None
    db.commit()
    audit(db, "dataset.preprocess", user.id, f"dataset {ds.id}")
    tasks.add_task(_run_preprocess, db.get_bind(), ds.id)
    return ds


@router.get("/{dataset_id}/stats")
def stats(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    ds = _get(db, dataset_id)
    if ds.status != "ready":
        raise HTTPException(409, f"Dataset is {ds.status}, not ready")
    return traffic_stats(ds.id)
