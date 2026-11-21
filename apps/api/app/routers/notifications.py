from datetime import UTC, datetime

from fastapi import APIRouter, status
from sqlalchemy import func, select, update

from app.deps import DB, CurrentUser
from app.models import Notification
from app.schemas import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notificaciones"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(user: CurrentUser, db: DB) -> list[Notification]:
    return list(
        db.scalars(
            select(Notification)
            .where(Notification.user_id == user.id)
            .order_by(Notification.created_at.desc())
            .limit(30)
        )
    )


@router.get("/unread-count")
def unread_count(user: CurrentUser, db: DB) -> dict:
    count = db.scalar(
        select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    )
    return {"count": count or 0}


@router.post("/read-all", status_code=status.HTTP_204_NO_CONTENT)
def read_all(user: CurrentUser, db: DB) -> None:
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    db.commit()
