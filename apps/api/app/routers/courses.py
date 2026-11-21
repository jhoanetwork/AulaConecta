from datetime import UTC, datetime

from fastapi import APIRouter
from sqlalchemy import func, select

from app.deps import DB, CurrentUser, user_course_ids
from app.models import (
    Assignment,
    BookingStatus,
    Consultation,
    ConsultationStatus,
    Course,
    Enrollment,
    Role,
    Submission,
    SubmissionStatus,
    TutoringBooking,
    User,
)
from app.schemas import AssignmentOut, CourseOut, UserBrief
from app.security import as_utc

router = APIRouter(tags=["cursos"])


def _courses_for(db: DB, user: User) -> list[CourseOut]:
    ids = user_course_ids(db, user)
    courses = db.scalars(select(Course).where(Course.id.in_(ids)).order_by(Course.name)).all()
    progress: dict[int, int] = {}
    if user.role == Role.estudiante:
        progress = dict(
            db.execute(select(Enrollment.course_id, Enrollment.progress).where(Enrollment.user_id == user.id)).all()
        )
    out = []
    for c in courses:
        item = CourseOut.model_validate(c)
        item.progress = progress.get(c.id)
        out.append(item)
    return out


@router.get("/courses", response_model=list[CourseOut])
def my_courses(user: CurrentUser, db: DB) -> list[CourseOut]:
    return _courses_for(db, user)


@router.get("/contacts", response_model=list[UserBrief])
def contacts(user: CurrentUser, db: DB) -> list[User]:
    """Personas con las que el usuario comparte algún curso (para iniciar conversaciones o tutorías)."""
    ids = user_course_ids(db, user)
    teacher_ids = set(db.scalars(select(Course.teacher_id).where(Course.id.in_(ids))))
    student_ids = set(db.scalars(select(Enrollment.user_id).where(Enrollment.course_id.in_(ids))))
    people = (teacher_ids | student_ids) - {user.id}
    return list(db.scalars(select(User).where(User.id.in_(people)).order_by(User.full_name)))


@router.get("/assignments", response_model=list[AssignmentOut])
def upcoming_assignments(user: CurrentUser, db: DB) -> list[AssignmentOut]:
    ids = user_course_ids(db, user)
    rows = db.scalars(
        select(Assignment).where(Assignment.course_id.in_(ids)).order_by(Assignment.due_at).limit(20)
    ).all()
    status_by_assignment: dict[int, SubmissionStatus] = {}
    if user.role == Role.estudiante:
        status_by_assignment = dict(
            db.execute(
                select(Submission.assignment_id, Submission.status).where(Submission.student_id == user.id)
            ).all()
        )
    return [
        AssignmentOut(
            id=a.id,
            title=a.title,
            course=a.course.name,
            due_at=a.due_at,
            status=status_by_assignment.get(a.id, SubmissionStatus.pendiente) if user.role == Role.estudiante else None,
        )
        for a in rows
    ]


@router.get("/dashboard")
def dashboard(user: CurrentUser, db: DB) -> dict:
    now = datetime.now(UTC)
    ids = user_course_ids(db, user)

    bookings_q = select(TutoringBooking).where(
        TutoringBooking.status.in_([BookingStatus.aceptada, BookingStatus.solicitada, BookingStatus.reprogramada])
    )
    if user.role == Role.estudiante:
        bookings_q = bookings_q.where(TutoringBooking.student_id == user.id)
    else:
        bookings_q = bookings_q.where(TutoringBooking.teacher_id == user.id)
    upcoming = [b for b in db.scalars(bookings_q.order_by(TutoringBooking.starts_at)).all() if as_utc(b.ends_at) >= now]
    agenda = [
        {
            "id": b.id,
            "title": f"Tutoría: {b.course.name}",
            "subtitle": b.student.full_name if user.role != Role.estudiante else b.teacher.full_name,
            "starts_at": as_utc(b.starts_at),
            "ends_at": as_utc(b.ends_at),
            "modality": b.modality.value,
            "status": b.status.value,
        }
        for b in upcoming[:5]
    ]
    next_tutoring = next((as_utc(b.starts_at) for b in upcoming if b.status == BookingStatus.aceptada), None)

    if user.role == Role.estudiante:
        subs = db.execute(
            select(Assignment.id, Submission.status, Submission.grade)
            .outerjoin(
                Submission,
                (Submission.assignment_id == Assignment.id) & (Submission.student_id == user.id),
            )
            .where(Assignment.course_id.in_(ids))
        ).all()
        pending = sum(1 for _, st, _ in subs if st in (None, SubmissionStatus.pendiente, SubmissionStatus.en_progreso))
        grades = [g for _, _, g in subs if g is not None]
        return {
            "role": user.role.value,
            "stats": {
                "cursos_activos": len(ids),
                "tareas_pendientes": pending,
                "promedio_general": round(sum(grades) / len(grades), 1) if grades else None,
                "proxima_tutoria": next_tutoring,
            },
            "agenda": agenda,
        }

    students = db.scalar(select(func.count(func.distinct(Enrollment.user_id))).where(Enrollment.course_id.in_(ids)))
    to_grade = db.scalar(
        select(func.count(Submission.id))
        .join(Assignment)
        .where(Assignment.course_id.in_(ids), Submission.status == SubmissionStatus.entregada)
    )
    open_consultations = db.scalar(
        select(func.count(Consultation.id)).where(
            Consultation.course_id.in_(ids), Consultation.status != ConsultationStatus.resuelta
        )
    )

    performance = []
    for course in db.scalars(select(Course).where(Course.id.in_(ids)).order_by(Course.name)):
        enrolled = db.scalar(select(func.count(Enrollment.id)).where(Enrollment.course_id == course.id)) or 0
        n_assign = db.scalar(select(func.count(Assignment.id)).where(Assignment.course_id == course.id)) or 0
        delivered = (
            db.scalar(
                select(func.count(Submission.id))
                .join(Assignment)
                .where(
                    Assignment.course_id == course.id,
                    Submission.status.in_([SubmissionStatus.entregada, SubmissionStatus.calificada]),
                )
            )
            or 0
        )
        participants = (
            db.scalar(
                select(func.count(func.distinct(Consultation.student_id))).where(Consultation.course_id == course.id)
            )
            or 0
        )
        expected = enrolled * n_assign
        performance.append(
            {
                "course": course.name,
                "entregas": round(100 * delivered / expected) if expected else 0,
                "participacion": round(100 * participants / enrolled) if enrolled else 0,
            }
        )

    return {
        "role": user.role.value,
        "stats": {
            "cursos_a_cargo": len(ids),
            "estudiantes": students or 0,
            "por_calificar": to_grade or 0,
            "consultas_abiertas": open_consultations or 0,
        },
        "performance": performance,
        "agenda": agenda,
    }


@router.get("/submissions/to-review")
def submissions_to_review(user: CurrentUser, db: DB) -> list[dict]:
    if user.role == Role.estudiante:
        return []
    ids = user_course_ids(db, user)
    rows = db.scalars(
        select(Submission)
        .join(Assignment)
        .where(Assignment.course_id.in_(ids), Submission.status == SubmissionStatus.entregada)
        .order_by(Submission.submitted_at.desc())
        .limit(10)
    ).all()
    return [
        {
            "id": s.id,
            "student": s.student.full_name,
            "assignment": s.assignment.title,
            "course": s.assignment.course.name,
            "submitted_at": as_utc(s.submitted_at),
        }
        for s in rows
    ]
