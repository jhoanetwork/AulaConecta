from typing import Literal

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai.engine import predict_urgency
from app.deps import DB, CurrentUser, StudentUser, ensure_course_access, user_course_ids
from app.models import Attachment, Consultation, ConsultationReply, ConsultationStatus, Role, User
from app.notify import notify
from app.schemas import ConsultationDetail, ConsultationIn, ConsultationOut, ReplyIn, ReplyOut, StatusIn

router = APIRouter(prefix="/consultations", tags=["consultas"])


def _can_view(db: Session, user: User, c: Consultation) -> bool:
    if user.role == Role.admin or c.student_id == user.id:
        return True
    if c.course_id not in user_course_ids(db, user):
        return False
    # Docentes del curso ven todas; compañeros solo las públicas.
    return user.role == Role.docente or c.is_public


def _get(db: Session, user: User, consultation_id: int) -> Consultation:
    c = db.get(Consultation, consultation_id)
    if not c or not _can_view(db, user, c):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Consulta no encontrada")
    return c


def _with_count(db: Session, rows: list[Consultation]) -> list[ConsultationOut]:
    counts = dict(
        db.execute(
            select(ConsultationReply.consultation_id, func.count(ConsultationReply.id))
            .where(ConsultationReply.consultation_id.in_([c.id for c in rows]))
            .group_by(ConsultationReply.consultation_id)
        ).all()
    )
    out = []
    for c in rows:
        item = ConsultationOut.model_validate(c)
        item.reply_count = counts.get(c.id, 0)
        out.append(item)
    return out


@router.get("", response_model=list[ConsultationOut])
def list_consultations(
    user: CurrentUser,
    db: DB,
    scope: Literal["mias", "comunidad"] = "mias",
    course_id: int | None = None,
    q: str | None = None,
) -> list[ConsultationOut]:
    ids = user_course_ids(db, user)
    query = select(Consultation)
    if scope == "mias":
        if user.role == Role.estudiante:
            query = query.where(Consultation.student_id == user.id)
        else:
            query = query.where(Consultation.course_id.in_(ids))
    else:
        query = query.where(Consultation.course_id.in_(ids), Consultation.is_public)
    if course_id:
        query = query.where(Consultation.course_id == course_id)
    if q:
        like = f"%{q.strip()[:100]}%"
        query = query.where(or_(Consultation.title.ilike(like), Consultation.body.ilike(like)))
    rows = db.scalars(query.order_by(Consultation.updated_at.desc()).limit(100)).all()
    return _with_count(db, list(rows))


@router.get("/summary")
def summary(user: CurrentUser, db: DB) -> dict:
    if user.role == Role.estudiante:
        cond = Consultation.student_id == user.id
    else:
        cond = Consultation.course_id.in_(user_course_ids(db, user))
    rows = dict(db.execute(select(Consultation.status, func.count()).where(cond).group_by(Consultation.status)).all())
    total = sum(rows.values())
    resolved = rows.get(ConsultationStatus.resuelta, 0)
    return {"todas": total, "abiertas": total - resolved, "resueltas": resolved}


@router.post("", response_model=ConsultationOut, status_code=status.HTTP_201_CREATED)
def create_consultation(data: ConsultationIn, user: StudentUser, db: DB) -> ConsultationOut:
    course = ensure_course_access(db, user, data.course_id)
    if data.attachment_id:
        att = db.get(Attachment, data.attachment_id)
        if not att or att.owner_id != user.id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Adjunto inválido")
    c = Consultation(student_id=user.id, teacher_id=course.teacher_id, **data.model_dump())
    # Componente de IA: urgencia estimada para priorizar la bandeja del docente.
    urgency, _, _ = predict_urgency(f"{data.title}. {data.body}")
    c.ai_urgency, c.ai_urgency_confidence = urgency.label, urgency.confidence
    db.add(c)
    db.flush()
    prefix = "🔴 Urgente · " if urgency.label == "alta" else ""
    notify(
        db,
        [course.teacher_id],
        "consulta",
        f"{prefix}Nueva consulta en {course.name}: {c.title}",
        f"/consultas?id={c.id}",
    )
    db.commit()
    db.refresh(c)
    return _with_count(db, [c])[0]


@router.get("/{consultation_id}", response_model=ConsultationDetail)
def get_consultation(consultation_id: int, user: CurrentUser, db: DB) -> Consultation:
    return _get(db, user, consultation_id)


@router.post("/{consultation_id}/replies", response_model=ReplyOut, status_code=status.HTTP_201_CREATED)
def reply(consultation_id: int, data: ReplyIn, user: CurrentUser, db: DB) -> ConsultationReply:
    c = _get(db, user, consultation_id)
    r = ConsultationReply(consultation_id=c.id, author_id=user.id, body=data.body.strip())
    db.add(r)
    if user.role in (Role.docente, Role.admin):
        if c.status == ConsultationStatus.abierta:
            c.status = ConsultationStatus.en_revision
        notify(db, [c.student_id], "respuesta", f"{user.full_name} respondió tu consulta", f"/consultas?id={c.id}")
    elif c.teacher_id and c.teacher_id != user.id:
        notify(db, [c.teacher_id], "respuesta", f"Nuevo comentario en «{c.title}»", f"/consultas?id={c.id}")
    db.commit()
    db.refresh(r)
    return r


@router.patch("/{consultation_id}/status", response_model=ConsultationOut)
def change_status(consultation_id: int, data: StatusIn, user: CurrentUser, db: DB) -> ConsultationOut:
    c = _get(db, user, consultation_id)
    is_owner = c.student_id == user.id
    is_staff = user.role in (Role.docente, Role.admin)
    if not (is_owner or is_staff):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "No puedes cambiar el estado de esta consulta")
    c.status = data.status
    if is_staff:
        notify(db, [c.student_id], "consulta", f"Tu consulta quedó «{data.status.value}»", f"/consultas?id={c.id}")
    db.commit()
    db.refresh(c)
    return _with_count(db, [c])[0]
