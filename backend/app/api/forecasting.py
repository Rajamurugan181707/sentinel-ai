from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from app.api import jobs
from app.api.schemas import DetectorOut
from app.api.security import current_user, require_role
from app.database.models import User
from app.database.session import get_db
from app.forecasting import service

router = APIRouter(prefix="/datasets/{dataset_id}/forecast", tags=["forecasting"])


@router.post("/run", response_model=DetectorOut, status_code=202)
def run(dataset_id: int, tasks: BackgroundTasks, user: User = Depends(require_role("admin", "analyst")), db: Session = Depends(get_db)):
    return jobs.start(db, dataset_id, "forecasting", service.run, tasks, user)


@router.get("", response_model=DetectorOut)
def result(dataset_id: int, _: User = Depends(current_user), db: Session = Depends(get_db)):
    return jobs.latest(db, dataset_id, "forecasting")
