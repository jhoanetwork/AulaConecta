"""Endpoints del componente de IA: AulaBot (chatbot) y asistente de consultas académicas."""

from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai import engine, entities, llm
from app.config import get_settings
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
    # Intención del turno anterior, para entender preguntas de seguimiento («¿y de matemáticas?»).
    context_intent: str | None = Field(default=None, max_length=30)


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
DAYS_ES = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def _fmt(dt: datetime) -> str:
    local = as_utc(dt).astimezone(BOGOTA)
    return f"{DAYS_ES[local.weekday()]} {local.strftime('%d/%m %H:%M')}"


def _scope(ent: entities.Entities) -> str:
    parts = []
    if ent.course_names:
        parts.append("de " + " y ".join(ent.course_names))
    if ent.period:
        parts.append("para " + ent.period.label)
    return (" " + " ".join(parts)) if parts else ""


def _in_scope(ent: entities.Entities, course_id: int | None, when: datetime | None) -> bool:
    if ent.course_ids and course_id not in ent.course_ids:
        return False
    return not (ent.period and when and not ent.period.contains(as_utc(when)))


def _reply_entregas(db: Session, user: User, ent: entities.Entities) -> dict:
    ids = user_course_ids(db, user)
    now = datetime.now(UTC)
    rows = db.scalars(select(Assignment).where(Assignment.course_id.in_(ids)).order_by(Assignment.due_at)).all()
    done = {
        s.assignment_id
        for s in db.scalars(select(Submission).where(Submission.student_id == user.id))
        if s.status in (SubmissionStatus.entregada, SubmissionStatus.calificada)
    }
    pending = [
        a for a in rows if as_utc(a.due_at) >= now and a.id not in done and _in_scope(ent, a.course_id, a.due_at)
    ]
    scope = _scope(ent)
    if not pending:
        return {"reply": f"No tienes entregas pendientes{scope}. ¡Vas al día! 🎉", "items": []}
    first = pending[0]
    return {
        "reply": f"Tienes {len(pending)} entrega(s) pendiente(s){scope}. La más cercana es «{first.title}» "
        f"({first.course.name}), vence el {_fmt(first.due_at)}.",
        "items": [_item(a.title, f"{a.course.name} · vence {_fmt(a.due_at)}", "/") for a in pending[:5]],
    }


def _reply_tutorias(db: Session, user: User, ent: entities.Entities) -> dict:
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
    rows = [
        b
        for b in rows
        if as_utc(b.ends_at) >= now
        and _in_scope(ent, b.course_id, b.starts_at)
        and (not ent.teacher_ids or b.teacher_id in ent.teacher_ids)
    ]
    who = f" con {ent.teacher_names[0]}" if ent.teacher_names else ""
    if not rows:
        reply = f"No tienes tutorías próximas{who}{_scope(ent)}."
        if user.role == Role.estudiante:
            reply += " Puedes reservar una: eliges curso, fecha y horario disponible del docente."
        return {"reply": reply, "items": [_item("Reservar tutoría", "Ver horarios disponibles", "/tutorias")]}
    b = rows[0]
    return {
        "reply": f"Tienes {len(rows)} tutoría(s) próxima(s){who}{_scope(ent)}. La siguiente es de {b.course.name} "
        f"el {_fmt(b.starts_at)} ({b.status.value}).",
        "items": [
            _item(
                f"Tutoría de {x.course.name}",
                f"{_fmt(x.starts_at)} · {x.teacher.full_name} · {x.status.value}",
                "/tutorias",
            )
            for x in rows[:4]
        ],
    }


def _reply_anuncios(db: Session, user: User, ent: entities.Entities) -> dict:
    ids = user_course_ids(db, user)
    q = select(Announcement).where(or_(Announcement.course_id.is_(None), Announcement.course_id.in_(ids)))
    if ent.course_ids:
        q = q.where(Announcement.course_id.in_(ent.course_ids))
    rows = db.scalars(q.order_by(Announcement.created_at.desc()).limit(10)).all()
    if ent.period:
        rows = [a for a in rows if a.event_at and ent.period.contains(as_utc(a.event_at))] or rows
    rows = rows[:4]
    if not rows:
        return {"reply": f"No hay anuncios{_scope(ent)} por ahora.", "items": []}
    return {
        "reply": f"Estos son los anuncios más recientes{_scope(ent)}. El último: «{rows[0].title}».",
        "items": [
            _item(
                a.title,
                (a.course.name if a.course else "Institucional")
                + (f" · evento {_fmt(a.event_at)}" if a.event_at else ""),
                "/anuncios",
            )
            for a in rows
        ],
    }


def _reply_mensajes(db: Session, user: User, ent: entities.Entities) -> dict:
    unread = 0
    for m in db.scalars(select(ConversationMember).where(ConversationMember.user_id == user.id)):
        q = select(func.count(Message.id)).where(
            Message.conversation_id == m.conversation_id, Message.sender_id != user.id
        )
        if m.last_read_at:
            q = q.where(Message.created_at > m.last_read_at)
        unread += db.scalar(q) or 0
    text = f"Tienes {unread} mensaje(s) sin leer." if unread else "No tienes mensajes sin leer."
    if ent.teacher_names:
        return {
            "reply": f"{text} Para escribirle a {ent.teacher_names[0]}, abre Mensajería y busca su nombre (o usa +).",
            "items": [_item(f"Escribir a {ent.teacher_names[0]}", "Mensajería", "/mensajeria")],
        }
    return {
        "reply": f"{text} Desde Mensajería puedes escribirle a tus docentes o a tu grupo.",
        "items": [_item("Ir a Mensajería", "Conversaciones 1:1 y por curso", "/mensajeria")],
    }


def _reply_progreso(db: Session, user: User, ent: entities.Entities) -> dict:
    if user.role != Role.estudiante:
        return {
            "reply": "El rendimiento de tus cursos (entregas y participación) está en tu panel de inicio.",
            "items": [_item("Ver panel", "Entregas y participación", "/")],
        }
    q = select(Course.id, Course.name, Enrollment.progress).join(Course).where(Enrollment.user_id == user.id)
    rows = [r for r in db.execute(q).all() if not ent.course_ids or r[0] in ent.course_ids]
    grades = [
        g
        for (g,) in db.execute(
            select(Submission.grade).where(Submission.student_id == user.id, Submission.grade.is_not(None))
        )
    ]
    avg = f" Tu promedio general es {sum(grades) / len(grades):.1f}." if grades else ""
    if ent.course_ids and rows:
        _, name, prog = rows[0]
        msg = f"En {name} llevas {prog}% de avance.{avg}"
        if prog < 50:
            msg += " Vas por debajo de la mitad: una tutoría te puede ayudar a ponerte al día."
    else:
        low = [n for _, n, p in rows if p < 50]
        msg = f"Así vas en tus cursos.{avg}" + (f" Ojo con {', '.join(low)}: vas por debajo del 50 %." if low else "")
    return {"reply": msg, "items": [_item(n, f"Progreso {p}%", "/cursos") for _, n, p in rows]}


def _reply_docentes(db: Session, user: User, ent: entities.Entities) -> dict:
    courses = db.scalars(select(Course).where(Course.id.in_(user_course_ids(db, user))).order_by(Course.name)).all()
    if ent.course_ids:
        courses = [c for c in courses if c.id in ent.course_ids]
    if not courses:
        return {"reply": "No encontré ese curso entre los tuyos.", "items": []}
    if len(courses) == 1:
        c = courses[0]
        reply = f"{c.name} lo dicta {c.teacher.full_name}. Puedes escribirle por Mensajería o pedirle una tutoría."
    else:
        reply = "Estos son tus docentes: " + "; ".join(f"{c.name}: {c.teacher.full_name}" for c in courses) + "."
    return {"reply": reply, "items": [_item(c.teacher.full_name, c.name, "/mensajeria") for c in courses]}


def _reply_horario(db: Session, user: User, ent: entities.Entities) -> dict:
    if not ent.period:
        ent.period = entities.extract_period("esta semana")
    ent_items: list[tuple[datetime, dict]] = []
    for part in (
        _reply_tutorias(db, user, ent),
        _reply_entregas(db, user, ent) if user.role == Role.estudiante else None,
    ):
        if part:
            for it in part["items"]:
                if it["title"] != "Reservar tutoría":
                    ent_items.append((datetime.min, it))
    ids = user_course_ids(db, user)
    for a in db.scalars(
        select(Announcement).where(
            Announcement.event_at.is_not(None), or_(Announcement.course_id.is_(None), Announcement.course_id.in_(ids))
        )
    ):
        if ent.period.contains(as_utc(a.event_at)):
            ent_items.append((datetime.min, _item(a.title, f"Evento · {_fmt(a.event_at)}", "/anuncios")))
    items = [it for _, it in ent_items]
    if not items:
        return {"reply": f"No tienes actividades programadas{_scope(ent)}. 🙌", "items": []}
    return {"reply": f"Esto es lo que tienes{_scope(ent)} (tutorías, entregas y eventos):", "items": items[:6]}


def _reply_mis_consultas(db: Session, user: User, ent: entities.Entities) -> dict:
    if user.role == Role.estudiante:
        q = select(Consultation).where(Consultation.student_id == user.id)
    else:
        q = select(Consultation).where(
            Consultation.course_id.in_(user_course_ids(db, user)), Consultation.status != ConsultationStatus.resuelta
        )
    if ent.course_ids:
        q = q.where(Consultation.course_id.in_(ent.course_ids))
    rows = db.scalars(q.order_by(Consultation.updated_at.desc()).limit(6)).all()
    if not rows:
        return {
            "reply": f"No tienes consultas{_scope(ent)}.",
            "items": [_item("Crear consulta", "Consultas académicas", "/consultas?nueva=1")],
        }
    abiertas = [c for c in rows if c.status != ConsultationStatus.resuelta]
    con_resp = [c for c in rows if c.replies]
    if user.role == Role.estudiante:
        reply = f"Tienes {len(abiertas)} consulta(s) abierta(s){_scope(ent)}; {len(con_resp)} ya tiene(n) respuesta del docente."
    else:
        urgentes = sum(1 for c in rows if c.ai_urgency == "alta")
        reply = f"Tienes {len(rows)} consulta(s) por atender{_scope(ent)}, {urgentes} con urgencia alta según la IA."
    return {
        "reply": reply,
        "items": [
            _item(
                c.title,
                f"{c.course.name} · {c.status.value.replace('_', ' ')} · {len(c.replies)} resp.",
                f"/consultas?id={c.id}",
            )
            for c in rows
        ],
    }


def _reply_crear_consulta(db: Session, user: User, ent: entities.Entities) -> dict:
    curso = f" de {ent.course_names[0]}" if ent.course_names else ""
    return {
        "reply": f"¡Claro! Crea una consulta{curso}: escribe tu duda y yo te sugiero la asignatura, estimo la urgencia "
        "y te muestro si ya fue respondida. Tu docente recibe una notificación.",
        "items": [_item("Crear consulta", "Consultas académicas", "/consultas?nueva=1")],
    }


STUDY_TIPS = (
    "Algunas estrategias que funcionan: 1) Técnica Pomodoro: 25 min de estudio y 5 de descanso. "
    "2) Practica con ejercicios, no solo releas. 3) Explícale el tema a alguien (o a mí 😉). "
    "4) Divide las entregas grandes en pasos con fecha. 5) Si algo no te queda claro, pide una tutoría a tiempo."
)

STATIC_REPLIES = {
    "saludo": "¡Hola! Soy AulaBot 🤖. Puedo decirte tus entregas, tutorías, anuncios, docentes y agenda, o ayudarte con una duda académica.",
    "ayuda": (
        "Puedo ayudarte con: 📅 entregas (ej. «¿qué tengo para mañana?»), 🗓️ tu agenda, 🎓 tutorías, 📢 anuncios, "
        "👩‍🏫 tus docentes, 💬 mensajes, 📈 tu progreso y ❓ dudas académicas."
    ),
    "despedida": "¡Con gusto! Aquí estaré si necesitas algo más. 👋",
    "estudio": STUDY_TIPS,
    "sobre_bot": (
        "Soy el asistente con IA de AulaConecta. Entiendo tu mensaje con un modelo de lenguaje propio (TF-IDF + "
        "regresión logística) que corre dentro de la plataforma y consulto solo información que tú ya puedes ver. "
        "Para explicar conceptos puedo apoyarme en un modelo generativo. No guardo el texto de tus mensajes. "
        "Puedo equivocarme: confirma lo importante con tu docente."
    ),
}
SUGGESTIONS = [
    "¿Qué tengo para esta semana?",
    "¿Quiénes son mis profesores?",
    "¿Cómo voy en mis cursos?",
    "Explícame la regla de la cadena",
]

DATA_INTENTS = {"entregas", "tutorias", "anuncios", "mensajes", "progreso", "docentes", "horario", "mis_consultas"}

# Reglas de respaldo cuando el modelo duda: palabras inequívocas -> intención.
KEYWORD_RULES = [
    ({"consulta", "consultas", "respondieron", "contesto"}, "mis_consultas"),
    ({"profe", "profesor", "profesora", "docente", "docentes", "dicta", "profesores"}, "docentes"),
    ({"entregar", "entrega", "entregas", "pendiente", "pendientes", "vence", "tarea", "tareas", "taller"}, "entregas"),
    ({"tutoria", "tutorias", "asesoria", "refuerzo"}, "tutorias"),
    ({"anuncio", "anuncios", "aviso", "avisos", "evento", "eventos", "novedad"}, "anuncios"),
    ({"nota", "notas", "promedio", "progreso", "voy", "rendimiento"}, "progreso"),
    ({"horario", "agenda", "calendario", "programado"}, "horario"),
    ({"mensaje", "mensajes", "chat", "escribirle"}, "mensajes"),
]


def _rule_intent(message: str) -> str | None:
    words = set(engine.normalize(message).split())
    for keys, intent in KEYWORD_RULES:
        if words & keys:
            return intent
    return None


def _reply_duda(db: Session, user: User, message: str, ent: entities.Entities) -> dict:
    similar = _similar(db, user, message)
    sources = [_item(s["title"], f"{s['subtitle']} · similitud {round(s['score'] * 100)}%", s["link"]) for s in similar]
    generated = llm.explain(message, similar, user.id)
    if generated:
        _log(db, user, "llm", generated.model, None)
        return {
            "reply": generated.text,
            "items": sources,
            "generated_by": "Claude (Anthropic)",
        }
    if similar:
        best = similar[0]
        return {
            "reply": f"Encontré algo parecido que ya fue respondido: «{best['title']}». {best['answer']}",
            "items": sources,
        }
    info = classify_consultation(db, user, message) if user.role == Role.estudiante else None
    reply = "No encontré una respuesta previa para eso."
    if info:
        reply += (
            f" Parece una duda de {info['course']['name']} (urgencia {info['urgency']['label']}). "
            "Te ayudo a enviarla como consulta a tu docente."
        )
    return {
        "reply": reply,
        "items": [_item("Crear consulta", "Tu docente recibirá una notificación", "/consultas?nueva=1")],
    }


def _entities_for(db: Session, user: User, message: str) -> entities.Entities:
    courses = db.scalars(select(Course).where(Course.id.in_(user_course_ids(db, user)))).all()
    teachers = {c.teacher_id: c.teacher.full_name for c in courses}
    return entities.extract(message, [(c.id, c.name) for c in courses], list(teachers.items()))


@router.post("/chat")
def chat(data: ChatIn, user: CurrentUser, db: DB) -> dict:
    pred = engine.intent_model().predict(data.message)
    ent = _entities_for(db, user, data.message)
    intent, how = pred.label, "modelo"

    if pred.confidence < LOW_CONFIDENCE:
        rule = _rule_intent(data.message)
        if rule:
            intent, how = rule, "reglas"
        elif data.context_intent in DATA_INTENTS and (ent.course_ids or ent.period or ent.teacher_ids):
            # Seguimiento: «¿y de matemáticas?» después de preguntar por entregas.
            intent, how = data.context_intent, "contexto"
        else:
            intent, how = "duda_academica", "respaldo"

    handlers = {
        "entregas": _reply_entregas,
        "tutorias": _reply_tutorias,
        "anuncios": _reply_anuncios,
        "mensajes": _reply_mensajes,
        "progreso": _reply_progreso,
        "docentes": _reply_docentes,
        "horario": _reply_horario,
        "crear_consulta": _reply_crear_consulta,
        "mis_consultas": _reply_mis_consultas,
    }
    if intent == "duda_academica":
        body = _reply_duda(db, user, data.message, ent)
    elif intent in handlers:
        body = handlers[intent](db, user, ent)
    else:
        body = {"reply": STATIC_REPLIES[intent], "items": []}
    _log(db, user, "chat", intent, pred.confidence)
    return {
        "intent": intent,
        "confidence": pred.confidence,
        "method": how,
        "keywords": pred.keywords,
        "entities": ent.as_dict(),
        "generated_by": None,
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
        "algoritmo": "TF-IDF (palabras 1-2 + caracteres 3-5) + Regresión logística; similitud coseno para recomendaciones; extracción de entidades (curso, fecha, docente)",
        "datos_externos": llm.is_enabled(),
        "generativo": {
            "habilitado": llm.is_enabled(),
            "modelo": get_settings().llm_model if llm.is_enabled() else None,
        },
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
        "respuestas_generativas": events.get("llm", 0),
        "respuestas_utiles": events.get("respuesta_util", 0),
        "respuestas_no_utiles": events.get("respuesta_no_util", 0),
        "urgencia_consultas": urgency,
        "consultas_urgentes_abiertas": open_urgent or 0,
    }
