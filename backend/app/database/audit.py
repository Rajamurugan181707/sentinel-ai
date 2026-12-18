import logging

from sqlalchemy.orm import Session

from app.database.models import AuditLog

log = logging.getLogger("sentinel.audit")


def audit(db: Session, action: str, user_id: int | None = None, detail: str = "") -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:255]))
    db.commit()
    log.info("%s user=%s %s", action, user_id, detail)
