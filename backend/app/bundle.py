"""Packs datasets, their model records and the processed files into one zip, so a new server starts with the same results.
    python -m app.bundle export bundle.zip      (on the machine that has the results)
    python -m app.bundle import bundle.zip      (on the new server, once, while it has no datasets)
    python -m app.bundle ensure bundle.zip      (at every start, where the disk is wiped by a restart)
Raw uploads, users and the audit log are not included."""
import json
import re
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.database.models import Dataset, ModelRecord
from app.ingestion.storage import data_root

_DATASET_COLS = ["id", "name", "filename", "rows", "status", "column_map", "summary", "error", "created_at"]
_MODEL_COLS = ["id", "kind", "dataset_id", "status", "params", "metrics", "artifact_path", "error", "created_at"]
_MEMBER = re.compile(r"^dataset_(\d+)/([A-Za-z0-9_.-]+)$")


def _row(obj, cols):
    return {c: (getattr(obj, c).isoformat() if isinstance(getattr(obj, c), datetime) else getattr(obj, c)) for c in cols}


def _extract(z: zipfile.ZipFile, name: str) -> None:
    folder, fname = name.split("/")
    target = data_root() / folder
    target.mkdir(parents=True, exist_ok=True)
    with z.open(name) as src, open(target / fname, "wb") as dst:
        shutil.copyfileobj(src, dst)


def ensure_bundle(db: Session, path: Path) -> dict:
    """For hosts whose disk does not survive a restart: import into an empty database, otherwise put back any dataset files that are missing."""
    if not path.exists():
        return {"skipped": "no bundle at that path"}
    if not db.scalar(select(func.count()).select_from(Dataset)):
        return {"imported": import_bundle(db, path)}
    ids = set(db.scalars(select(Dataset.id)))
    restored = 0
    with zipfile.ZipFile(path) as z:
        for name in z.namelist():
            m = _MEMBER.match(name)
            if m and int(m[1]) in ids and not (data_root() / name).exists():
                _extract(z, name)
                restored += 1
    return {"restored_files": restored}


def export_bundle(db: Session, out: Path) -> dict:
    datasets = db.scalars(select(Dataset).where(Dataset.status == "ready").order_by(Dataset.id)).all()
    ids = {d.id for d in datasets}
    models = [m for m in db.scalars(select(ModelRecord).where(ModelRecord.status == "ready").order_by(ModelRecord.id)) if m.dataset_id in ids]
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:  # the files are already compressed
        z.writestr("manifest.json", json.dumps({"datasets": [_row(d, _DATASET_COLS) for d in datasets], "models": [_row(m, _MODEL_COLS) for m in models]}))
        for d in datasets:
            folder = data_root() / f"dataset_{d.id}"
            for f in sorted(folder.glob("*")):
                z.write(f, f"dataset_{d.id}/{f.name}")
    return {"datasets": len(datasets), "models": len(models)}


def import_bundle(db: Session, path: Path) -> dict:
    if db.scalar(select(func.count()).select_from(Dataset)):
        raise RuntimeError("This server already has datasets; import into an empty one")
    with zipfile.ZipFile(path) as z:
        manifest = json.loads(z.read("manifest.json"))
        for name in z.namelist():
            if name != "manifest.json" and not _MEMBER.match(name):
                raise RuntimeError(f"Unexpected file in the bundle: {name!r}")  # nothing outside dataset_N/ is ever written
        for d in manifest["datasets"]:
            db.add(Dataset(**{**d, "created_at": datetime.fromisoformat(d["created_at"]), "stored_name": ""}))
        db.flush()
        for m in manifest["models"]:
            db.add(ModelRecord(**{**m, "created_at": datetime.fromisoformat(m["created_at"])}))
        for name in z.namelist():
            if name != "manifest.json":
                _extract(z, name)
    if db.get_bind().dialect.name == "postgresql":  # explicit ids were used, so move the counters past them
        for table in ("datasets", "models"):
            db.execute(text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), COALESCE((SELECT MAX(id) FROM {table}), 1))"))
    db.commit()
    return {"datasets": len(manifest["datasets"]), "models": len(manifest["models"])}


if __name__ == "__main__":
    from app.database.session import Base, SessionLocal, engine

    if len(sys.argv) != 3 or sys.argv[1] not in ("export", "import", "ensure"):
        sys.exit(__doc__)
    Base.metadata.create_all(engine)  # a brand-new database has no tables yet
    with SessionLocal() as session:
        run = {"export": export_bundle, "import": import_bundle, "ensure": ensure_bundle}[sys.argv[1]]
        print(run(session, Path(sys.argv[2])))
