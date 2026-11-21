from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.deps import DB, CurrentUser, user_course_ids
from app.models import Attachment, Conversation, ConversationMember, Course, Enrollment, Message, User
from app.notify import notify
from app.schemas import ConversationCreate, ConversationOut, MessageIn, MessageOut, UserBrief
from app.security import as_utc

router = APIRouter(prefix="/conversations", tags=["mensajeria"])


def _membership(db: Session, conversation_id: int, user: User) -> ConversationMember:
    member = db.scalar(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id, ConversationMember.user_id == user.id
        )
    )
    if not member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Conversación no encontrada")
    return member


def _shares_course(db: Session, a: User, b: User) -> bool:
    return bool(user_course_ids(db, a) & user_course_ids(db, b))


def ensure_course_group(db: Session, course: Course) -> Conversation:
    """Grupo del curso: docente + estudiantes inscritos (se sincroniza al listar)."""
    conv = db.scalar(select(Conversation).where(Conversation.course_id == course.id, Conversation.is_group))
    if not conv:
        conv = Conversation(title=f"Grupo · {course.name}", is_group=True, course_id=course.id)
        db.add(conv)
        db.flush()
    wanted = {course.teacher_id} | set(db.scalars(select(Enrollment.user_id).where(Enrollment.course_id == course.id)))
    existing = set(db.scalars(select(ConversationMember.user_id).where(ConversationMember.conversation_id == conv.id)))
    for uid in wanted - existing:
        db.add(ConversationMember(conversation_id=conv.id, user_id=uid))
    return conv


@router.get("", response_model=list[ConversationOut])
def list_conversations(user: CurrentUser, db: DB) -> list[ConversationOut]:
    for course in db.scalars(select(Course).where(Course.id.in_(user_course_ids(db, user)))):
        ensure_course_group(db, course)
    db.commit()

    members = db.scalars(select(ConversationMember).where(ConversationMember.user_id == user.id)).all()
    out: list[ConversationOut] = []
    for m in members:
        conv = m.conversation
        last = db.scalar(
            select(Message).where(Message.conversation_id == conv.id).order_by(Message.created_at.desc()).limit(1)
        )
        unread_q = select(func.count(Message.id)).where(
            Message.conversation_id == conv.id, Message.sender_id != user.id
        )
        if m.last_read_at:
            unread_q = unread_q.where(Message.created_at > m.last_read_at)
        other = None
        title = conv.title or ""
        subtitle = None
        if not conv.is_group:
            other_member = next((x for x in conv.members if x.user_id != user.id), None)
            if other_member:
                other = UserBrief.model_validate(other_member.user)
                title = other_member.user.full_name
                subtitle = other_member.user.role.value.capitalize()
        preview = None
        if last:
            preview = last.body or (f"📎 {last.attachment.filename}" if last.attachment else "")
            if conv.is_group:
                preview = f"{last.sender.full_name.split()[0]}: {preview}"
        out.append(
            ConversationOut(
                id=conv.id,
                title=title,
                is_group=conv.is_group,
                subtitle=subtitle,
                other_user=other,
                last_message=preview,
                last_message_at=last.created_at if last else None,
                unread=db.scalar(unread_q) or 0,
            )
        )
    # Conversaciones con actividad reciente primero; grupos sin mensajes al final.
    out.sort(key=lambda c: as_utc(c.last_message_at) or datetime.min.replace(tzinfo=UTC), reverse=True)
    return out


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
def start_conversation(data: ConversationCreate, user: CurrentUser, db: DB) -> ConversationOut:
    other = db.get(User, data.user_id)
    if not other or other.id == user.id or not _shares_course(db, user, other):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Contacto no disponible")

    mine = select(ConversationMember.conversation_id).where(ConversationMember.user_id == user.id)
    theirs = select(ConversationMember.conversation_id).where(ConversationMember.user_id == other.id)
    conv = db.scalar(
        select(Conversation).where(Conversation.id.in_(mine), Conversation.id.in_(theirs), ~Conversation.is_group)
    )
    if not conv:
        conv = Conversation(is_group=False)
        db.add(conv)
        db.flush()
        db.add_all(
            [
                ConversationMember(conversation_id=conv.id, user_id=user.id),
                ConversationMember(conversation_id=conv.id, user_id=other.id),
            ]
        )
        db.commit()
    return ConversationOut(
        id=conv.id,
        title=other.full_name,
        is_group=False,
        subtitle=other.role.value.capitalize(),
        other_user=UserBrief.model_validate(other),
    )


@router.get("/{conversation_id}/messages", response_model=list[MessageOut])
def get_messages(conversation_id: int, user: CurrentUser, db: DB, limit: int = 100) -> list[Message]:
    member = _membership(db, conversation_id, user)
    member.last_read_at = datetime.now(UTC)
    db.commit()
    rows = db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(min(limit, 200))
    ).all()
    return list(reversed(rows))


@router.post("/{conversation_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
def send_message(conversation_id: int, data: MessageIn, user: CurrentUser, db: DB) -> Message:
    member = _membership(db, conversation_id, user)
    if not data.body.strip() and not data.attachment_id:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "El mensaje está vacío")
    if data.attachment_id:
        att = db.get(Attachment, data.attachment_id)
        if not att or att.owner_id != user.id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Adjunto inválido")

    msg = Message(
        conversation_id=conversation_id,
        sender_id=user.id,
        body=data.body.strip(),
        attachment_id=data.attachment_id,
    )
    db.add(msg)
    member.last_read_at = datetime.now(UTC)
    others = [m.user_id for m in member.conversation.members if m.user_id != user.id]
    notify(db, others, "mensaje", f"Nuevo mensaje de {user.full_name}", f"/mensajeria?c={conversation_id}")
    db.commit()
    db.refresh(msg)
    return msg
