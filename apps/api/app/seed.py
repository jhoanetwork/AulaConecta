"""Datos de demostración parecidos a los mockups.

Uso:  python -m app.seed            (no hace nada si ya hay usuarios)
      SEED_PASSWORD=... python -m app.seed   (obligatorio fuera de local)
"""

import os
from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models import (
    Announcement,
    Assignment,
    BookingStatus,
    Consultation,
    ConsultationReply,
    ConsultationStatus,
    Conversation,
    ConversationMember,
    Course,
    Enrollment,
    Message,
    Role,
    Submission,
    SubmissionStatus,
    TutoringBooking,
    TutoringSlot,
    User,
)
from app.security import hash_password

BOGOTA = timezone(timedelta(hours=-5))


def at(days: int, hour: int, minute: int = 0) -> datetime:
    base = datetime.now(BOGOTA).replace(hour=hour, minute=minute, second=0, microsecond=0)
    return (base + timedelta(days=days)).astimezone(UTC)


def run() -> None:
    settings = get_settings()
    password = os.environ.get("SEED_PASSWORD")
    if not password:
        if settings.is_production_like:
            raise SystemExit("Define SEED_PASSWORD para sembrar datos fuera de local.")
        password = "AulaConecta2026!"
    pwd = hash_password(password)

    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            ensure_ai_demo(db)
            db.commit()
            print("La base ya tiene usuarios; solo se completó la base de conocimiento de IA.")
            return

        def user(email: str, name: str, role: Role) -> User:
            u = User(email=email, full_name=name, password_hash=pwd, role=role)
            db.add(u)
            return u

        admin = user("coordinacion@aulaconecta.edu.co", "Coordinación Académica", Role.admin)
        ana = user("ana.torres@aulaconecta.edu.co", "Ana Torres", Role.docente)
        carlos = user("carlos.mendoza@aulaconecta.edu.co", "Carlos Mendoza", Role.docente)
        miguel = user("miguel.rojas@aulaconecta.edu.co", "Miguel Rojas", Role.docente)
        valentina = user("valentina.lopez@aulaconecta.edu.co", "Valentina López", Role.estudiante)
        daniel = user("daniel.ruiz@aulaconecta.edu.co", "Daniel Ruiz", Role.estudiante)
        camila = user("camila.perez@aulaconecta.edu.co", "Camila Pérez", Role.estudiante)
        db.flush()

        mate = Course(name="Matemáticas II", code="MAT-201", icon="calc", color="indigo", teacher_id=carlos.id)
        web = Course(name="Programación web", code="PRG-210", icon="code", color="green", teacher_id=ana.id)
        escrita = Course(name="Comunicación escrita", code="COM-105", icon="pen", color="violet", teacher_id=miguel.id)
        bd = Course(name="Bases de datos", code="BDD-220", icon="db", color="sky", teacher_id=ana.id)
        db.add_all([mate, web, escrita, bd])
        db.flush()

        for student, progress in ((valentina, (68, 82, 45)), (daniel, (55, 70, 60)), (camila, (80, 90, 72))):
            for course, p in zip((mate, web, escrita), progress, strict=True):
                db.add(Enrollment(user_id=student.id, course_id=course.id, progress=p))
        for student in (daniel, camila, valentina):
            db.add(Enrollment(user_id=student.id, course_id=bd.id, progress=40))

        a1 = Assignment(course_id=mate.id, title="Ejercicios de derivadas", due_at=at(1, 23, 59))
        a2 = Assignment(course_id=web.id, title="Proyecto del sitio web", due_at=at(3, 23, 59))
        a3 = Assignment(course_id=escrita.id, title="Ensayo argumentativo", due_at=at(4, 23, 59))
        a4 = Assignment(course_id=web.id, title="Trabajo práctico 2", due_at=at(-1, 23, 59))
        a5 = Assignment(course_id=bd.id, title="Consulta SQL", due_at=at(-1, 23, 59))
        db.add_all([a1, a2, a3, a4, a5])
        db.flush()
        db.add_all(
            [
                Submission(assignment_id=a1.id, student_id=valentina.id, status=SubmissionStatus.en_progreso),
                Submission(
                    assignment_id=a4.id,
                    student_id=valentina.id,
                    status=SubmissionStatus.entregada,
                    submitted_at=at(0, 8, 24),
                ),
                Submission(
                    assignment_id=a5.id,
                    student_id=daniel.id,
                    status=SubmissionStatus.entregada,
                    submitted_at=at(-1, 21, 17),
                ),
                Submission(
                    assignment_id=a4.id,
                    student_id=camila.id,
                    status=SubmissionStatus.calificada,
                    grade=4.6,
                    submitted_at=at(-2, 19, 3),
                ),
            ]
        )
        # Notas previas para el promedio de Valentina
        prev = Assignment(course_id=mate.id, title="Taller de límites", due_at=at(-10, 23, 59))
        db.add(prev)
        db.flush()
        db.add(
            Submission(assignment_id=prev.id, student_id=valentina.id, status=SubmissionStatus.calificada, grade=4.5)
        )

        # Mensajería: conversación de Valentina con Ana
        conv = Conversation(is_group=False)
        db.add(conv)
        db.flush()
        db.add_all(
            [
                ConversationMember(conversation_id=conv.id, user_id=valentina.id),
                ConversationMember(conversation_id=conv.id, user_id=ana.id),
            ]
        )
        for minutes, sender, body in (
            (24, ana, "Hola, Valentina. ¿Cómo vas con el proyecto final?"),
            (26, valentina, "¡Hola, profe! Ya tengo la estructura. Me gustaría revisar el formulario de registro."),
            (27, ana, "Claro, revisamos tu proyecto en la tutoría de las 14:00."),
            (28, valentina, "¡Perfecto! Nos vemos esta tarde."),
        ):
            db.add(Message(conversation_id=conv.id, sender_id=sender.id, body=body, created_at=at(0, 10, minutes)))

        # Anuncios
        db.add_all(
            [
                Announcement(
                    author_id=admin.id,
                    title="Semana de innovación y tecnología",
                    body="Talleres, charlas y proyectos para conectar ideas. ¡Te esperamos!",
                    pinned=True,
                    event_at=at(7, 9),
                    created_at=at(0, 7),
                ),
                Announcement(
                    author_id=ana.id,
                    course_id=web.id,
                    title="Nueva fecha para la entrega del proyecto final",
                    body="La entrega del proyecto final se extiende una semana. Aprovecha el plazo adicional "
                    "para incorporar los ajustes del feedback de la última clase.",
                    important=True,
                    created_at=at(0, 9),
                ),
                Announcement(
                    author_id=carlos.id,
                    course_id=mate.id,
                    title="Material de repaso disponible",
                    body="Ya está disponible el material de repaso para el segundo parcial: ejercicios resueltos, "
                    "problemas propuestos y una guía breve de los temas clave.",
                    created_at=at(-1, 17, 30),
                ),
                Announcement(
                    author_id=miguel.id,
                    course_id=escrita.id,
                    title="Taller de escritura",
                    body="Taller práctico de escritura académica en la biblioteca.",
                    event_at=at(3, 15),
                    created_at=at(-1, 12),
                ),
                Announcement(
                    author_id=admin.id,
                    title="Cierre de inscripciones",
                    body="Último día para inscribir asignaturas del próximo periodo.",
                    event_at=at(11, 23, 59),
                    created_at=at(-2, 8),
                ),
            ]
        )

        # Consultas académicas
        c1 = Consultation(
            student_id=valentina.id,
            course_id=web.id,
            teacher_id=ana.id,
            title="¿Cómo validar un formulario con JavaScript?",
            body="¿Cómo puedo comprobar que el correo institucional sea válido antes de enviar el formulario?",
            status=ConsultationStatus.en_revision,
            created_at=at(0, 10, 15),
        )
        c2 = Consultation(
            student_id=valentina.id,
            course_id=mate.id,
            teacher_id=carlos.id,
            title="Duda sobre la regla de la cadena",
            body="No entiendo cuándo aplicar la regla de la cadena en funciones compuestas con raíces.",
            status=ConsultationStatus.resuelta,
            created_at=at(0, 5),
        )
        c3 = Consultation(
            student_id=valentina.id,
            course_id=escrita.id,
            teacher_id=miguel.id,
            title="Formato del ensayo final",
            body="¿El ensayo final debe ir en normas APA 7 o puede ser otro formato?",
            created_at=at(-1, 23),
        )
        c4 = Consultation(
            student_id=daniel.id,
            course_id=bd.id,
            teacher_id=ana.id,
            title="¿Podrías aclarar cómo se evalúa la parte de la base de datos?",
            body="Quiero saber qué peso tiene el modelo entidad-relación en la nota.",
            created_at=at(0, 8),
        )
        db.add_all([c1, c2, c3, c4])
        db.flush()
        db.add_all(
            [
                ConsultationReply(
                    consultation_id=c1.id,
                    author_id=ana.id,
                    body="Puedes escuchar el evento submit y validar cada campo antes de enviar los datos. "
                    "Revisaremos tu ejemplo en la tutoría.",
                    created_at=at(0, 11, 2),
                ),
                ConsultationReply(
                    consultation_id=c2.id,
                    author_id=carlos.id,
                    body="Aplícala siempre que tengas una función dentro de otra: deriva la externa y multiplica "
                    "por la derivada de la interna.",
                    created_at=at(0, 6),
                ),
            ]
        )

        db.flush()
        ensure_ai_demo(db)

        # Tutorías: disponibilidad + una reserva aceptada hoy
        for day in range(0, 5):
            for hour in (9, 11, 15):
                db.add(TutoringSlot(teacher_id=ana.id, starts_at=at(day, hour), ends_at=at(day, hour + 1)))
            db.add(TutoringSlot(teacher_id=carlos.id, starts_at=at(day, 10), ends_at=at(day, 11)))
        booked = TutoringSlot(teacher_id=ana.id, starts_at=at(0, 14), ends_at=at(0, 15), is_booked=True)
        db.add(booked)
        db.flush()
        db.add(
            TutoringBooking(
                student_id=valentina.id,
                teacher_id=ana.id,
                course_id=web.id,
                slot_id=booked.id,
                starts_at=booked.starts_at,
                ends_at=booked.ends_at,
                reason="Revisión del proyecto web",
                status=BookingStatus.aceptada,
            )
        )
        db.commit()
        print("Datos de demostración creados. Usuarios: valentina.lopez@…, ana.torres@…, coordinacion@…")


def ensure_ai_demo(db) -> None:
    """Base de conocimiento para AulaBot y urgencia estimada por IA.

    Es idempotente: sirve tanto en una base nueva como en una ya sembrada (despliegues anteriores).
    """
    from app.ai.engine import predict_urgency

    users = {u.email.split("@")[0]: u for u in db.scalars(select(User))}
    courses = {c.code: c for c in db.scalars(select(Course))}
    needed = ["daniel.ruiz", "camila.perez", "valentina.lopez", "ana.torres", "carlos.mendoza", "miguel.rojas"]
    if all(k in users for k in needed) and all(k in courses for k in ("PRG-210", "MAT-201", "COM-105", "BDD-220")):
        daniel, camila, valentina = users["daniel.ruiz"], users["camila.perez"], users["valentina.lopez"]
        ana, carlos, miguel = users["ana.torres"], users["carlos.mendoza"], users["miguel.rojas"]
        web, mate, escrita, bd = courses["PRG-210"], courses["MAT-201"], courses["COM-105"], courses["BDD-220"]
        # Más consultas resueltas y públicas: base de conocimiento para AulaBot y las recomendaciones.
        resolved = [
            (
                daniel,
                web,
                ana,
                "Error de CORS al consumir la API",
                "Cuando llamo al backend desde el frontend me sale bloqueado por CORS.",
                "El servidor debe enviar el encabezado Access-Control-Allow-Origin con el dominio del frontend. "
                "En FastAPI se configura con CORSMiddleware; en producción conviene servir front y API en el mismo dominio.",
            ),
            (
                camila,
                mate,
                carlos,
                "¿Cómo calculo la recta tangente a una curva?",
                "No sé qué hacer después de derivar la función.",
                "Evalúa la derivada en el punto para obtener la pendiente m y usa y - y0 = m (x - x0).",
            ),
            (
                camila,
                escrita,
                miguel,
                "¿Cómo cito una página web en APA 7?",
                "Tengo que citar un artículo de internet en el ensayo.",
                "Autor (año, día mes). Título del artículo. Nombre del sitio. URL. Si no hay autor, empieza por el título.",
            ),
            (
                daniel,
                bd,
                ana,
                "¿Cuál es la diferencia entre llave primaria y llave foránea?",
                "En el modelo entidad relación no sé cuál usar en la tabla de matrículas.",
                "La llave primaria identifica cada fila de su tabla; la foránea referencia la primaria de otra tabla. "
                "En matrículas tendrás dos foráneas: estudiante_id y curso_id.",
            ),
            (
                valentina,
                web,
                ana,
                "¿Cómo hago una petición fetch con async await?",
                "Quiero traer los datos del servidor sin usar then.",
                "Declara la función como async y usa const res = await fetch(url); const datos = await res.json(); "
                "envuélvelo en try/catch para manejar errores.",
            ),
        ]
        existing = set(db.scalars(select(Consultation.title)))
        for student, course, teacher, title, body, answer in resolved:
            if title in existing:
                continue
            c = Consultation(
                student_id=student.id,
                course_id=course.id,
                teacher_id=teacher.id,
                title=title,
                body=body,
                status=ConsultationStatus.resuelta,
                created_at=at(-3, 10),
            )
            db.add(c)
            db.flush()
            db.add(ConsultationReply(consultation_id=c.id, author_id=teacher.id, body=answer, created_at=at(-3, 12)))

    # Urgencia estimada por el componente de IA para las consultas que aún no la tienen.
    db.flush()
    for c in db.scalars(select(Consultation).where(Consultation.ai_urgency.is_(None))):
        pred, _, _ = predict_urgency(f"{c.title}. {c.body}")
        c.ai_urgency, c.ai_urgency_confidence = pred.label, pred.confidence


if __name__ == "__main__":
    run()
