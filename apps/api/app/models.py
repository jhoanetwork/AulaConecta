import enum
from datetime import UTC, datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC)


def _enum(e: type[enum.Enum], name: str) -> Enum:
    # native_enum=False -> VARCHAR + CHECK: portable entre PostgreSQL y SQLite (tests).
    return Enum(e, name=name, native_enum=False, values_callable=lambda x: [m.value for m in x], length=20)


class Role(str, enum.Enum):
    estudiante = "estudiante"
    docente = "docente"
    admin = "admin"


class ConsultationStatus(str, enum.Enum):
    abierta = "abierta"
    en_revision = "en_revision"
    resuelta = "resuelta"


class BookingStatus(str, enum.Enum):
    solicitada = "solicitada"
    aceptada = "aceptada"
    reprogramada = "reprogramada"
    rechazada = "rechazada"
    cancelada = "cancelada"


class Modality(str, enum.Enum):
    en_linea = "en_linea"
    presencial = "presencial"


class SubmissionStatus(str, enum.Enum):
    pendiente = "pendiente"
    en_progreso = "en_progreso"
    entregada = "entregada"
    calificada = "calificada"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(150))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(_enum(Role, "role"), default=Role.estudiante)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Course(TimestampMixin, Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    code: Mapped[str] = mapped_column(String(30), unique=True)
    icon: Mapped[str] = mapped_column(String(30), default="book")
    color: Mapped[str] = mapped_column(String(20), default="indigo")
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    teacher: Mapped[User] = relationship()


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("user_id", "course_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    progress: Mapped[int] = mapped_column(Integer, default=0)

    course: Mapped[Course] = relationship()
    user: Mapped[User] = relationship()


class Attachment(TimestampMixin, Base):
    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    blob_path: Mapped[str] = mapped_column(String(400), unique=True)


class Conversation(TimestampMixin, Base):
    __tablename__ = "conversations"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str | None] = mapped_column(String(150))
    is_group: Mapped[bool] = mapped_column(Boolean, default=False)
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))

    members: Mapped[list["ConversationMember"]] = relationship(back_populates="conversation")


class ConversationMember(Base):
    __tablename__ = "conversation_members"
    __table_args__ = (UniqueConstraint("conversation_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    conversation: Mapped[Conversation] = relationship(back_populates="members")
    user: Mapped[User] = relationship()


class Message(TimestampMixin, Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id", ondelete="CASCADE"), index=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text, default="")
    attachment_id: Mapped[int | None] = mapped_column(ForeignKey("attachments.id"))

    sender: Mapped[User] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class Announcement(TimestampMixin, Base):
    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))  # None = institucional
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    important: Mapped[bool] = mapped_column(Boolean, default=False)
    pinned: Mapped[bool] = mapped_column(Boolean, default=False)
    event_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attachment_id: Mapped[int | None] = mapped_column(ForeignKey("attachments.id"))

    author: Mapped[User] = relationship()
    course: Mapped[Course | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class AnnouncementState(Base):
    __tablename__ = "announcement_states"
    __table_args__ = (UniqueConstraint("announcement_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    announcement_id: Mapped[int] = mapped_column(ForeignKey("announcements.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    saved: Mapped[bool] = mapped_column(Boolean, default=False)


class Consultation(TimestampMixin, Base):
    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    teacher_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[ConsultationStatus] = mapped_column(
        _enum(ConsultationStatus, "consultation_status"), default=ConsultationStatus.abierta
    )
    is_public: Mapped[bool] = mapped_column(Boolean, default=True)
    attachment_id: Mapped[int | None] = mapped_column(ForeignKey("attachments.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    # Resultado del componente de IA al crear la consulta (para priorizar la bandeja del docente).
    ai_urgency: Mapped[str | None] = mapped_column(String(10))
    ai_urgency_confidence: Mapped[float | None] = mapped_column()

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    teacher: Mapped[User | None] = relationship(foreign_keys=[teacher_id])
    course: Mapped[Course] = relationship()
    attachment: Mapped[Attachment | None] = relationship()
    replies: Mapped[list["ConsultationReply"]] = relationship(
        back_populates="consultation", order_by="ConsultationReply.created_at"
    )

    @property
    def code(self) -> str:
        return f"AC-{self.id:03d}"


class ConsultationReply(TimestampMixin, Base):
    __tablename__ = "consultation_replies"

    id: Mapped[int] = mapped_column(primary_key=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey("consultations.id", ondelete="CASCADE"), index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)

    consultation: Mapped[Consultation] = relationship(back_populates="replies")
    author: Mapped[User] = relationship()


class TutoringSlot(TimestampMixin, Base):
    """Disponibilidad publicada por el docente."""

    __tablename__ = "tutoring_slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_booked: Mapped[bool] = mapped_column(Boolean, default=False)

    teacher: Mapped[User] = relationship()


class TutoringBooking(TimestampMixin, Base):
    __tablename__ = "tutoring_bookings"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    slot_id: Mapped[int | None] = mapped_column(ForeignKey("tutoring_slots.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    proposed_starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    modality: Mapped[Modality] = mapped_column(_enum(Modality, "modality"), default=Modality.en_linea)
    reason: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[BookingStatus] = mapped_column(
        _enum(BookingStatus, "booking_status"), default=BookingStatus.solicitada
    )

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    teacher: Mapped[User] = relationship(foreign_keys=[teacher_id])
    course: Mapped[Course] = relationship()


class Assignment(TimestampMixin, Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    course: Mapped[Course] = relationship()


class Submission(Base):
    __tablename__ = "submissions"
    __table_args__ = (UniqueConstraint("assignment_id", "student_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[SubmissionStatus] = mapped_column(
        _enum(SubmissionStatus, "submission_status"), default=SubmissionStatus.pendiente
    )
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    grade: Mapped[float | None] = mapped_column()

    assignment: Mapped[Assignment] = relationship()
    student: Mapped[User] = relationship()


class Notification(TimestampMixin, Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(200))
    link: Mapped[str] = mapped_column(String(200), default="/")
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AIEvent(TimestampMixin, Base):
    """Uso del componente de IA. No guarda el texto escrito por el usuario (minimización de datos)."""

    __tablename__ = "ai_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(20))
    kind: Mapped[str] = mapped_column(String(30), index=True)  # chat | asistente | sugerencia_util | ...
    label: Mapped[str | None] = mapped_column(String(60))
    confidence: Mapped[float | None] = mapped_column()
