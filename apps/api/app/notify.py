from sqlalchemy.orm import Session

from app.models import Notification


def notify(db: Session, user_ids: list[int] | set[int], kind: str, title: str, link: str = "/") -> None:
    """Crea notificaciones in-app (la campana). El commit lo hace quien llama."""
    for uid in set(user_ids):
        db.add(Notification(user_id=uid, kind=kind, title=title[:200], link=link))
