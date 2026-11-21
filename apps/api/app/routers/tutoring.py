from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.deps import DB, CurrentUser, StudentUser, TeacherUser, ensure_course_access
from app.models import BookingStatus, Role, TutoringBooking, TutoringSlot
from app.notify import notify
from app.schemas import BookingIn, BookingOut, DecisionIn, RespondIn, SlotIn, SlotOut
from app.security import as_utc

router = APIRouter(prefix="/tutoring", tags=["tutorias"])


@router.get("/slots", response_model=list[SlotOut])
def available_slots(user: CurrentUser, db: DB, teacher_id: int, day: date | None = None) -> list[TutoringSlot]:
    now = datetime.now(UTC)
    q = select(TutoringSlot).where(TutoringSlot.teacher_id == teacher_id, ~TutoringSlot.is_booked)
    if day:
        start = datetime(day.year, day.month, day.day, tzinfo=UTC)
        q = q.where(TutoringSlot.starts_at >= start, TutoringSlot.starts_at < start + timedelta(days=1))
    return [s for s in db.scalars(q.order_by(TutoringSlot.starts_at)) if as_utc(s.starts_at) > now]


@router.post("/slots", response_model=SlotOut, status_code=status.HTTP_201_CREATED)
def publish_slot(data: SlotIn, user: TeacherUser, db: DB) -> TutoringSlot:
    if as_utc(data.ends_at) <= as_utc(data.starts_at):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "La hora final debe ser posterior a la inicial")
    slot = TutoringSlot(teacher_id=user.id, starts_at=data.starts_at, ends_at=data.ends_at)
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return slot


@router.get("/bookings", response_model=list[BookingOut])
def my_bookings(user: CurrentUser, db: DB) -> list[TutoringBooking]:
    q = select(TutoringBooking)
    if user.role == Role.estudiante:
        q = q.where(TutoringBooking.student_id == user.id)
    elif user.role == Role.docente:
        q = q.where(TutoringBooking.teacher_id == user.id)
    return list(db.scalars(q.order_by(TutoringBooking.starts_at)))


@router.post("/bookings", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def request_booking(data: BookingIn, user: StudentUser, db: DB) -> TutoringBooking:
    course = ensure_course_access(db, user, data.course_id)
    slot = db.get(TutoringSlot, data.slot_id)
    if not slot or slot.is_booked or slot.teacher_id != course.teacher_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese horario ya no está disponible")
    slot.is_booked = True
    booking = TutoringBooking(
        student_id=user.id,
        teacher_id=slot.teacher_id,
        course_id=course.id,
        slot_id=slot.id,
        starts_at=slot.starts_at,
        ends_at=slot.ends_at,
        modality=data.modality,
        reason=data.reason.strip(),
    )
    db.add(booking)
    notify(db, [slot.teacher_id], "tutoria", f"{user.full_name} solicitó una tutoría de {course.name}", "/tutorias")
    db.commit()
    db.refresh(booking)
    return booking


def _get_booking(db: DB, booking_id: int) -> TutoringBooking:
    booking = db.get(TutoringBooking, booking_id)
    if not booking:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutoría no encontrada")
    return booking


@router.post("/bookings/{booking_id}/decision", response_model=BookingOut)
def teacher_decision(booking_id: int, data: DecisionIn, user: TeacherUser, db: DB) -> TutoringBooking:
    booking = _get_booking(db, booking_id)
    if booking.teacher_id != user.id and user.role != Role.admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutoría no encontrada")
    if booking.status not in (BookingStatus.solicitada, BookingStatus.reprogramada):
        raise HTTPException(status.HTTP_409_CONFLICT, "La tutoría ya fue gestionada")

    slot = db.get(TutoringSlot, booking.slot_id) if booking.slot_id else None
    if data.action == "aceptar":
        booking.status = BookingStatus.aceptada
        msg = "aceptó tu tutoría"
    elif data.action == "rechazar":
        booking.status = BookingStatus.rechazada
        if slot:
            slot.is_booked = False
        msg = "rechazó tu solicitud de tutoría"
    else:
        if not data.proposed_starts_at:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Indica el nuevo horario propuesto")
        booking.status = BookingStatus.reprogramada
        booking.proposed_starts_at = data.proposed_starts_at
        msg = "propuso otro horario para tu tutoría"
    notify(db, [booking.student_id], "tutoria", f"{user.full_name} {msg}", "/tutorias")
    db.commit()
    db.refresh(booking)
    return booking


@router.post("/bookings/{booking_id}/respond", response_model=BookingOut)
def student_respond(booking_id: int, data: RespondIn, user: StudentUser, db: DB) -> TutoringBooking:
    booking = _get_booking(db, booking_id)
    if booking.student_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tutoría no encontrada")
    if booking.status != BookingStatus.reprogramada or not booking.proposed_starts_at:
        raise HTTPException(status.HTTP_409_CONFLICT, "No hay una propuesta pendiente")

    duration = as_utc(booking.ends_at) - as_utc(booking.starts_at)
    if data.accept:
        booking.starts_at = booking.proposed_starts_at
        booking.ends_at = as_utc(booking.proposed_starts_at) + duration
        booking.status = BookingStatus.aceptada
        msg = "aceptó el nuevo horario"
    else:
        booking.status = BookingStatus.cancelada
        msg = "no aceptó el nuevo horario"
    if booking.slot_id and (slot := db.get(TutoringSlot, booking.slot_id)):
        slot.is_booked = False  # el horario original queda libre
    booking.proposed_starts_at = None
    notify(db, [booking.teacher_id], "tutoria", f"{user.full_name} {msg}", "/tutorias")
    db.commit()
    db.refresh(booking)
    return booking
