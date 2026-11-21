from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.deps import DB, CurrentUser, TeacherUser, ensure_course_access, user_course_ids
from app.models import Announcement, AnnouncementState, Attachment, Enrollment, Role, User
from app.notify import notify
from app.schemas import AnnouncementIn, AnnouncementOut
from app.security import as_utc

router = APIRouter(prefix="/announcements", tags=["anuncios"])


def _visible_query(db: Session, user: User):
    ids = user_course_ids(db, user)
    return select(Announcement).where(or_(Announcement.course_id.is_(None), Announcement.course_id.in_(ids)))


def _state(db: Session, announcement_id: int, user_id: int) -> AnnouncementState:
    st = db.scalar(
        select(AnnouncementState).where(
            AnnouncementState.announcement_id == announcement_id, AnnouncementState.user_id == user_id
        )
    )
    if not st:
        st = AnnouncementState(announcement_id=announcement_id, user_id=user_id)
        db.add(st)
    return st


def _get_visible(db: Session, user: User, announcement_id: int) -> Announcement:
    ann = db.scalar(_visible_query(db, user).where(Announcement.id == announcement_id))
    if not ann:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Anuncio no encontrado")
    return ann


@router.get("", response_model=list[AnnouncementOut])
def list_announcements(
    user: CurrentUser,
    db: DB,
    filter: Literal["todos", "institucionales", "cursos", "no_leidos"] = "todos",  # noqa: A002
    course_id: int | None = None,
) -> list[AnnouncementOut]:
    q = _visible_query(db, user)
    if filter == "institucionales":
        q = q.where(Announcement.course_id.is_(None))
    elif filter == "cursos":
        q = q.where(Announcement.course_id.is_not(None))
    if course_id:
        q = q.where(Announcement.course_id == course_id)
    rows = db.scalars(q.order_by(Announcement.pinned.desc(), Announcement.created_at.desc()).limit(100)).all()
    states = {
        s.announcement_id: s for s in db.scalars(select(AnnouncementState).where(AnnouncementState.user_id == user.id))
    }
    out = []
    for a in rows:
        item = AnnouncementOut.model_validate(a)
        st = states.get(a.id)
        item.read = bool(st and st.read_at) or a.author_id == user.id
        item.saved = bool(st and st.saved)
        if filter == "no_leidos" and item.read:
            continue
        out.append(item)
    return out


@router.get("/events", response_model=list[AnnouncementOut])
def upcoming_events(user: CurrentUser, db: DB) -> list[Announcement]:
    now = datetime.now(UTC)
    rows = db.scalars(
        _visible_query(db, user).where(Announcement.event_at.is_not(None)).order_by(Announcement.event_at)
    ).all()
    return [a for a in rows if as_utc(a.event_at) >= now][:5]


@router.post("", response_model=AnnouncementOut, status_code=status.HTTP_201_CREATED)
def publish(data: AnnouncementIn, user: TeacherUser, db: DB) -> Announcement:
    if data.course_id is None and user.role != Role.admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo coordinación publica anuncios institucionales")
    if data.course_id is not None:
        ensure_course_access(db, user, data.course_id)
    if data.attachment_id:
        att = db.get(Attachment, data.attachment_id)
        if not att or att.owner_id != user.id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Adjunto inválido")

    ann = Announcement(author_id=user.id, **data.model_dump())
    db.add(ann)
    db.flush()

    if data.course_id is None:
        recipients = set(db.scalars(select(User.id).where(User.is_active)))
    else:
        recipients = set(db.scalars(select(Enrollment.user_id).where(Enrollment.course_id == data.course_id)))
    recipients.discard(user.id)
    notify(db, recipients, "anuncio", f"Nuevo anuncio: {ann.title}", "/anuncios")
    db.commit()
    db.refresh(ann)
    return ann


@router.post("/{announcement_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(announcement_id: int, user: CurrentUser, db: DB) -> None:
    _get_visible(db, user, announcement_id)
    _state(db, announcement_id, user.id).read_at = datetime.now(UTC)
    db.commit()


@router.post("/{announcement_id}/save", status_code=status.HTTP_204_NO_CONTENT)
def toggle_save(announcement_id: int, user: CurrentUser, db: DB) -> None:
    _get_visible(db, user, announcement_id)
    st = _state(db, announcement_id, user.id)
    st.saved = not st.saved
    db.commit()
