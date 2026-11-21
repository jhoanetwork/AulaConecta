import re
import uuid

from fastapi import APIRouter, HTTPException, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.deps import DB, CurrentUser, user_course_ids
from app.models import Announcement, Attachment, Consultation, ConversationMember, Message, Role, User
from app.schemas import AttachmentOut
from app.storage import get_storage

router = APIRouter(prefix="/files", tags=["adjuntos"])

_SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")


@router.post("", response_model=AttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload(file: UploadFile, user: CurrentUser, db: DB) -> Attachment:
    settings = get_settings()
    if file.content_type not in settings.allowed_mime_types:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Tipo de archivo no permitido")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Máximo {settings.max_upload_mb} MB")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Archivo vacío")

    filename = _SAFE_NAME.sub("_", file.filename or "archivo")[:200] or "archivo"
    blob_path = f"{user.id}/{uuid.uuid4().hex}/{filename}"
    get_storage().upload(blob_path, data, file.content_type)

    att = Attachment(
        owner_id=user.id,
        filename=filename,
        content_type=file.content_type,
        size_bytes=len(data),
        blob_path=blob_path,
    )
    db.add(att)
    db.commit()
    db.refresh(att)
    return att


def _can_download(db: Session, user: User, att: Attachment) -> bool:
    if att.owner_id == user.id or user.role == Role.admin:
        return True
    my_convs = select(ConversationMember.conversation_id).where(ConversationMember.user_id == user.id)
    if db.scalar(select(Message.id).where(Message.attachment_id == att.id, Message.conversation_id.in_(my_convs))):
        return True
    courses = user_course_ids(db, user)
    if db.scalar(
        select(Announcement.id).where(
            Announcement.attachment_id == att.id,
            or_(Announcement.course_id.is_(None), Announcement.course_id.in_(courses)),
        )
    ):
        return True
    consult = db.scalar(select(Consultation).where(Consultation.attachment_id == att.id))
    return bool(consult and consult.course_id in courses and (user.role == Role.docente or consult.is_public))


@router.get("/{attachment_id}")
def download(attachment_id: int, user: CurrentUser, db: DB) -> StreamingResponse:
    att = db.get(Attachment, attachment_id)
    if not att or not _can_download(db, user, att):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    return StreamingResponse(
        get_storage().download(att.blob_path),
        media_type=att.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{att.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
