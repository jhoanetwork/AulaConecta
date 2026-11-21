from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import BookingStatus, ConsultationStatus, Modality, Role, SubmissionStatus


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------------------------------- Auth -------------------------------------
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
    role: Role | None = None  # el selector Estudiante/Docente de la pantalla de login


class RegisterIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=3, max_length=150)
    password: str = Field(min_length=8, max_length=128)


class UserOut(ORM):
    id: int
    email: EmailStr
    full_name: str
    role: Role


class UserBrief(ORM):
    id: int
    full_name: str
    role: Role


# --------------------------------- Cursos ------------------------------------
class CourseOut(ORM):
    id: int
    name: str
    code: str
    icon: str
    color: str
    teacher: UserBrief
    progress: int | None = None


class AttachmentOut(ORM):
    id: int
    filename: str
    content_type: str
    size_bytes: int


# -------------------------------- Mensajería ---------------------------------
class ConversationCreate(BaseModel):
    user_id: int


class ConversationOut(BaseModel):
    id: int
    title: str
    is_group: bool
    subtitle: str | None = None
    other_user: UserBrief | None = None
    last_message: str | None = None
    last_message_at: datetime | None = None
    unread: int = 0


class MessageIn(BaseModel):
    body: str = Field(default="", max_length=4000)
    attachment_id: int | None = None


class MessageOut(ORM):
    id: int
    conversation_id: int
    sender: UserBrief
    body: str
    attachment: AttachmentOut | None
    created_at: datetime


# --------------------------------- Anuncios ----------------------------------
class AnnouncementIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=8000)
    course_id: int | None = None
    important: bool = False
    pinned: bool = False
    event_at: datetime | None = None
    attachment_id: int | None = None


class AnnouncementOut(ORM):
    id: int
    title: str
    body: str
    important: bool
    pinned: bool
    event_at: datetime | None
    created_at: datetime
    author: UserBrief
    course: CourseOut | None
    attachment: AttachmentOut | None
    read: bool = False
    saved: bool = False


# ---------------------------- Consultas académicas ---------------------------
class ConsultationIn(BaseModel):
    course_id: int
    title: str = Field(min_length=5, max_length=200)
    body: str = Field(min_length=5, max_length=8000)
    is_public: bool = True
    attachment_id: int | None = None


class ReplyIn(BaseModel):
    body: str = Field(min_length=1, max_length=8000)


class StatusIn(BaseModel):
    status: ConsultationStatus


class ReplyOut(ORM):
    id: int
    body: str
    created_at: datetime
    author: UserBrief


class ConsultationOut(ORM):
    id: int
    code: str
    title: str
    body: str
    status: ConsultationStatus
    is_public: bool
    created_at: datetime
    updated_at: datetime
    student: UserBrief
    teacher: UserBrief | None
    course: CourseOut
    attachment: AttachmentOut | None
    reply_count: int = 0


class ConsultationDetail(ConsultationOut):
    replies: list[ReplyOut] = []


# --------------------------------- Tutorías ----------------------------------
class SlotIn(BaseModel):
    starts_at: datetime
    ends_at: datetime


class SlotOut(ORM):
    id: int
    teacher_id: int
    starts_at: datetime
    ends_at: datetime
    is_booked: bool


class BookingIn(BaseModel):
    slot_id: int
    course_id: int
    modality: Modality = Modality.en_linea
    reason: str = Field(default="", max_length=2000)


class DecisionIn(BaseModel):
    action: str = Field(pattern="^(aceptar|rechazar|proponer)$")
    proposed_starts_at: datetime | None = None


class RespondIn(BaseModel):
    accept: bool


class BookingOut(ORM):
    id: int
    starts_at: datetime
    ends_at: datetime
    proposed_starts_at: datetime | None
    modality: Modality
    reason: str
    status: BookingStatus
    student: UserBrief
    teacher: UserBrief
    course: CourseOut


# ------------------------------ Tareas y panel -------------------------------
class AssignmentOut(BaseModel):
    id: int
    title: str
    course: str
    due_at: datetime
    status: SubmissionStatus | None = None


class NotificationOut(ORM):
    id: int
    kind: str
    title: str
    link: str
    read_at: datetime | None
    created_at: datetime
