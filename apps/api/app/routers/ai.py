"""Endpoints del componente de IA: AulaBot (chatbot) y asistente de consultas académicas."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import engine
from app.deps import DB, CurrentUser, TeacherUser, user_course_ids
from app.models import (
    AIEvent,
    Announcement,
    Assignment,
    BookingStatus,
    Consultation,
    ConsultationStatus,
    ConversationMember,
    Course,
    Enrollment,
    Message,
    Role,
    Submission,
    SubmissionStatus,
    TutoringBooking,
    User,
)
from app.security import as_utc

router = APIRouter(prefix="/ai", tags=["inteligencia artificial"])

MIN_CHARS = 10
LOW_CONFIDENCE = 0.35


# --------------------------------- Esquemas ----------------------------------
class AssistIn(BaseModel):
    text: str = Field(max_length=4000)


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class FeedbackIn(BaseModel):
    kind: Literal["sugerencia_util", "respuesta_util", "respuesta_no_util"]
    label: str | None = Field(default=None, max_length=60)


# --------------------------------- Utilidades --------------------------------
def _log(db: Session, user: User, kind: str, label: str | None = None, confidence: float | None = None) -> None:
    db.add(AIEvent(role=user.role.value, kind=kind, label=label, confidence=confidence))
    db.commit()


def _course_model_for(db: Session):
    """Modelo de curso entrenado con el dataset base + consultas reales (se reentrena al crecer)."""
    rows = db.execute(
        select(Consultation.title, Consultation.body, Course.name).join(Course, Course.id == Consultation.course_id)
    ).all()
    extra = tuple(sorted((f"{t}. {b}", c) for t, b, c in rows))
    return engine.course_model(extra)


def _knowledge_base(db: Session, user: User) -> list[engine.Document]:
    """Documentos que el usuario puede ver: consultas con respuesta y anuncios de sus cursos."""
    ids = user_course_ids(db, user)
    docs: list[engine.Document] = []
    q = select(Consultation).where(Consultation.course_id.in_(ids))
    if user.role == Role.estudiante:
        q = q.where(or_(Consultation.is_public, Consultation.student_id == user.id))
    consults = db.scalars(q).all()
    for c in consults:
        if not c.replies:
            continue
        answer = " ".join(r.body for r in c.replies)
        docs.append(
            engine.Document(
                kind="consulta",
                id=c.id,
                title=c.title,
                text=f"{c.title}. {c.body}. {answer}",
                meta={
                    "subtitle": f"{c.course.name} · {c.status.value.replace('_', ' ')}",
                    "answer": c.replies[-1].body[:280],
                    "link": f"/consultas?id={c.id}",
                },
            )
        )
    anns = db.scalars(
        select(Announcement).where(or_(Announcement.course_id.is_(None), Announcement.course_id.in_(ids)))
    ).all()
    for a in anns:
        docs.append(
            engine.Document(
                kind="anuncio",
                id=a.id,
                title=a.title,
                text=f"{a.title}. {a.body}",
                meta={
                    "subtitle": a.course.name if a.course else "Institucional",
                    "answer": a.body[:280],
                    "link": "/anuncios",
                },
            )
        )
    return docs


def _similar(db: Session, user: User, text: str, top: int = 3) -> list[dict]:
    return [
        {
            "kind": d.kind,
            "id": d.id,
            "title": d.title,
            "subtitle": d.meta["subtitle"],
            "answer": d.meta["answer"],
            "link": d.meta["link"],
            "score": score,
        }
        for d, score in engine.most_similar(text, _knowledge_base(db, user), top=top)
    ]


def classify_consultation(db: Session, user: User, text: str) -> dict:
    """Curso sugerido + urgencia para el texto de una consulta."""
    courses = {c.name: c for c in db.scalars(select(Course).where(Course.id.in_(user_course_ids(db, user))))}
    course_pred = _course_model_for(db).predict(text, allowed=set(courses) or None)
    urgency, signals, method = engine.predict_urgency(text)
    course = courses.get(course_pred.label)
    return {
        "course": {
            "id": course.id if course else None,
            "name": course_pred.label,
            "confidence": course_pred.confidence,
            "keywords": course_pred.keywords,
            "alternatives": [{"name": n, "confidence": c} for n, c in course_pred.alternatives],
        },
        "urgency": {
            "label": urgency.label,
            "confidence": urgency.confidence,
            "signals": signals,
            "method": method,
        },
    }


# ------------------------------- Asistente -----------------------------------
@router.post("/consultation-assist")
def consultation_assist(data: AssistIn, user: CurrentUser, db: DB) -> dict:
    """Mientras el estudiante escribe su duda: curso sugerido, urgencia y consultas parecidas ya resueltas."""
    if len(engine.normalize(data.text)) < MIN_CHARS:
        return {"ready": False}
    result = classify_consultation(db, user, data.text)
    result["similar"] = _similar(db, user, data.text)
    result["ready"] = True
    _log(db, user, "asistente", result["course"]["name"], result["course"]["confidence"])
    return result


# --------------------------------- AulaBot -----------------------------------
def _item(title: str, subtitle: str, link: str) -> dict:
    return {"title": title, "subtitle": subtitle, "link": link}


BOGOTA = timezone(timedelta(hours=-5))


def _fmt(dt: datetime) -> str:
    return as_utc(dt).astimezone(BOGOTA).strftime("%d/%m %H:%M")


def _reply_entregas(db: Session, user: User) -> dict:
    ids = user_course_ids(db, user)
    now = datetime.now(UTC)
    rows = db.scalars(select(Assignment).where(Assignment.course_id.in_(ids)).order_by(Assignment.due_at)).all()
    upcoming = [a for a in rows if as_utc(a.due_at) >= now][:5]
    done = {
        s.assignment_id
        for s in db.scalars(select(Submission).where(Submission.student_id == user.id))
        if s.status in (SubmissionStatus.entregada, SubmissionStatus.calificada)
    }
    pending = [a for a in upcoming if a.id not in done]
    if not pending:
        return {"reply": "¡Estás al día! No tienes entregas pendientes próximas. 🎉", "items": []}
    return {
        "reply": f"Tienes {len(pending)} entrega(s) próximas. La más cercana es «{pending[0].title}».",
        "items": [_item(a.title, f"{a.course.name} · vence {_fmt(a.due_at)}", "/") for a in pending],
    }


def _reply_tutorias(db: Session, user: User) -> dict:
    col = TutoringBooking.student_id if user.role == Role.estudiante else TutoringBooking.teacher_id
    now = datetime.now(UTC)
    rows = db.scalars(
        select(TutoringBooking)
        .where(
            col == user.id,
            TutoringBooking.status.in_([BookingStatus.aceptada, BookingStatus.solicitada, BookingStatus.reprogramada]),
        )
        .order_by(TutoringBooking.starts_at)
    ).all()
    rows = [b for b in rows if as_utc(b.ends_at) >= now]
    if not rows:
        return {
            "reply": "No tienes tutorías próximas. Puedes reservar una eligiendo curso, fecha y horario.",
            "items": [_item("Reservar tutoría", "Ver horarios disponibles", "/tutorias")],
        }
    return {
        "reply": f"Tienes {len(rows)} tutoría(s) próximas.",
        "items": [
            _item(f"Tutoría de {b.course.name}", f"{_fmt(b.starts_at)} · {b.status.value}", "/tutorias")
            for b in rows[:4]
        ],
    }


def _reply_anuncios(db: Session, user: User) -> dict:
    ids = user_course_ids(db, user)
    rows = db.scalars(
        select(Announcement)
        .where(or_(Announcement.course_id.is_(None), Announcement.course_id.in_(ids)))
        .order_by(Announcement.created_at.desc())
        .limit(4)
    ).all()
    return {
        "reply": "Estos son los anuncios más recientes de tu comunidad:",
        "items": [_item(a.title, a.course.name if a.course else "Institucional", "/anuncios") for a in rows],
    }


def _reply_mensajes(db: Session, user: User) -> dict:
    unread = 0
    for m in db.scalars(select(ConversationMember).where(ConversationMember.user_id == user.id)):
        q = select(func.count(Message.id)).where(
            Message.conversation_id == m.conversation_id, Message.sender_id != user.id
        )
        if m.last_read_at:
            q = q.where(Message.created_at > m.last_read_at)
        unread += db.scalar(q) or 0
    text = f"Tienes {unread} mensaje(s) sin leer." if unread else "No tienes mensajes sin leer."
    return {
        "reply": f"{text} Desde Mensajería puedes escribirle a tus docentes o a tu grupo.",
        "items": [_item("Ir a Mensajería", "Conversaciones 1:1 y por curso", "/mensajeria")],
    }


def _reply_progreso(db: Session, user: User) -> dict:
    if user.role != Role.estudiante:
        return {
            "reply": "El seguimiento por curso está en tu panel de inicio (rendimiento de tus cursos).",
            "items": [_item("Ver panel", "Entregas y participación", "/")],
        }
    rows = db.execute(select(Course.name, Enrollment.progress).join(Course).where(Enrollment.user_id == user.id)).all()
    grades = [
        g
        for (g,) in db.execute(
            select(Submission.grade).where(Submission.student_id == user.id, Submission.grade.is_not(None))
        )
    ]
    avg = f" Tu promedio actual es {sum(grades) / len(grades):.1f}." if grades else ""
    return {"reply": f"Así vas en tus cursos.{avg}", "items": [_item(n, f"Progreso {p}%", "/cursos") for n, p in rows]}


def _reply_duda(db: Session, user: User, message: str) -> dict:
    similar = _similar(db, user, message)
    if similar:
        best = similar[0]
        return {
            "reply": f"Encontré algo parecido que ya fue respondido: «{best['title']}». {best['answer']}",
            "items": [
                _item(s["title"], f"{s['subtitle']} · similitud {round(s['score'] * 100)}%", s["link"]) for s in similar
            ],
        }
    info = classify_consultation(db, user, message) if user.role == Role.estudiante else None
    reply = "No encontré una respuesta previa para eso."
    if info:
        reply += (
            f" Parece una duda de {info['course']['name']} "
            f"(urgencia {info['urgency']['label']}). Te ayudo a enviarla como consulta a tu docente."
        )
    return {
        "reply": reply,
        "items": [_item("Crear consulta", "Tu docente recibirá una notificación", "/consultas?nueva=1")],
    }


STATIC_REPLIES = {
    "saludo": "¡Hola! Soy AulaBot 🤖. Puedo decirte tus entregas, tutorías y anuncios, o buscar si tu duda ya fue respondida.",
    "ayuda": (
        "Puedo ayudarte con: 📅 entregas pendientes, 🎓 tutorías, 📢 anuncios, 💬 mensajes, 📈 tu progreso "
        "y ❓ dudas académicas (busco respuestas ya dadas por tus docentes)."
    ),
    "despedida": "¡Con gusto! Aquí estaré si necesitas algo más. 👋",
}
SUGGESTIONS = ["¿Qué entregas tengo?", "¿Cuándo es mi tutoría?", "¿Hay anuncios nuevos?", "¿Cómo voy en mis cursos?"]


@router.post("/chat")
def chat(data: ChatIn, user: CurrentUser, db: DB) -> dict:
    pred = engine.intent_model().predict(data.message)
    intent = pred.label if pred.confidence >= LOW_CONFIDENCE else "duda_academica"
    handlers = {
        "entregas": lambda: _reply_entregas(db, user),
        "tutorias": lambda: _reply_tutorias(db, user),
        "anuncios": lambda: _reply_anuncios(db, user),
        "mensajes": lambda: _reply_mensajes(db, user),
        "progreso": lambda: _reply_progreso(db, user),
        "duda_academica": lambda: _reply_duda(db, user, data.message),
    }
    body = handlers[intent]() if intent in handlers else {"reply": STATIC_REPLIES[intent], "items": []}
    _log(db, user, "chat", intent, pred.confidence)
    return {
        "intent": intent,
        "confidence": pred.confidence,
        "keywords": pred.keywords,
        **body,
        "suggestions": SUGGESTIONS,
    }


@router.post("/feedback", status_code=204)
def feedback(data: FeedbackIn, user: CurrentUser, db: DB) -> None:
    _log(db, user, data.kind, data.label)


# ------------------------------ Transparencia --------------------------------
def _model_card(m: engine.TextClassifier) -> dict:
    return {
        "nombre": m.name,
        "ejemplos": m.n_samples,
        "clases": m.labels,
        "precision_validacion_cruzada": round(m.accuracy, 3) if m.accuracy is not None else None,
        "vocabulario": m.vocabulary_size,
    }


@router.get("/model")
def model_info(user: CurrentUser, db: DB) -> dict:
    return {
        "algoritmo": "TF-IDF (palabras 1-2 + caracteres 3-5) + Regresión logística; similitud coseno para recomendaciones",
        "datos_externos": False,
        "modelos": [
            _model_card(_course_model_for(db)),
            _model_card(engine.urgency_model()),
            _model_card(engine.intent_model()),
        ],
    }


@router.get("/insights")
def insights(user: TeacherUser, db: DB) -> dict:
    events = dict(db.execute(select(AIEvent.kind, func.count()).group_by(AIEvent.kind)).all())
    intents = dict(
        db.execute(select(AIEvent.label, func.count()).where(AIEvent.kind == "chat").group_by(AIEvent.label)).all()
    )
    avg_conf = db.scalar(select(func.avg(AIEvent.confidence)).where(AIEvent.kind == "chat"))
    ids = user_course_ids(db, user)
    urgency = dict(
        db.execute(
            select(Consultation.ai_urgency, func.count())
            .where(Consultation.course_id.in_(ids), Consultation.ai_urgency.is_not(None))
            .group_by(Consultation.ai_urgency)
        ).all()
    )
    open_urgent = db.scalar(
        select(func.count(Consultation.id)).where(
            Consultation.course_id.in_(ids),
            Consultation.ai_urgency == "alta",
            Consultation.status != ConsultationStatus.resuelta,
        )
    )
    assists = events.get("asistente", 0)
    resolved_by_ai = events.get("sugerencia_util", 0)
    return {
        "conversaciones_aulabot": events.get("chat", 0),
        "intenciones": intents,
        "confianza_promedio": round(float(avg_conf), 3) if avg_conf is not None else None,
        "asistencias_consulta": assists,
        "dudas_resueltas_por_sugerencia": resolved_by_ai,
        "tasa_autoservicio": round(resolved_by_ai / assists, 3) if assists else None,
        "respuestas_utiles": events.get("respuesta_util", 0),
        "respuestas_no_utiles": events.get("respuesta_no_util", 0),
        "urgencia_consultas": urgency,
        "consultas_urgentes_abiertas": open_urgent or 0,
    }
