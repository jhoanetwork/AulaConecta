"""Extracción de entidades para AulaBot: curso, fecha/período y docente mencionados en el mensaje."""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone

from app.ai.engine import normalize

BOGOTA = timezone(timedelta(hours=-5))

# Sinónimos que los estudiantes usan para cada asignatura (normalizados, sin tildes).
COURSE_ALIASES: dict[str, list[str]] = {
    "matematicas": ["mate", "mates", "calculo", "matematica", "matematicas", "derivadas", "integrales", "limites"],
    "programacion web": ["programacion", "web", "html", "css", "javascript", "js", "front", "frontend", "react"],
    "comunicacion escrita": ["escrita", "comunicacion", "redaccion", "ensayo", "apa", "escritura", "lectura"],
    "bases de datos": ["bd", "bases", "base de datos", "sql", "postgres", "basedatos"],
}

WEEKDAYS = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4, "sabado": 5, "domingo": 6}


@dataclass
class Period:
    label: str
    start: datetime
    end: datetime

    def contains(self, dt: datetime) -> bool:
        dt = dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        return self.start <= dt < self.end


@dataclass
class Entities:
    course_ids: list[int] = field(default_factory=list)
    course_names: list[str] = field(default_factory=list)
    teacher_ids: list[int] = field(default_factory=list)
    teacher_names: list[str] = field(default_factory=list)
    period: Period | None = None

    def as_dict(self) -> dict:
        return {
            "cursos": self.course_names,
            "docentes": self.teacher_names,
            "periodo": self.period.label if self.period else None,
        }


def _day_bounds(d: date) -> tuple[datetime, datetime]:
    start = datetime(d.year, d.month, d.day, tzinfo=BOGOTA)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


def extract_period(text: str, now: datetime | None = None) -> Period | None:
    norm = f" {normalize(text)} "
    today = (now or datetime.now(BOGOTA)).astimezone(BOGOTA).date()

    def day(label: str, d: date) -> Period:
        s, e = _day_bounds(d)
        return Period(label, s, e)

    if " pasado manana " in norm:
        return day("pasado mañana", today + timedelta(days=2))
    if " hoy " in norm or " esta noche " in norm:
        return day("hoy", today)
    if " manana " in norm and " esta manana " not in norm:
        return day("mañana", today + timedelta(days=1))
    if " proxima semana " in norm or " semana que viene " in norm:
        monday = today + timedelta(days=7 - today.weekday())
        s, _ = _day_bounds(monday)
        _, e = _day_bounds(monday + timedelta(days=6))
        return Period("la próxima semana", s, e)
    if " esta semana " in norm or " semana " in norm:
        s, _ = _day_bounds(today)
        _, e = _day_bounds(today + timedelta(days=6 - today.weekday()))
        return Period("esta semana", s, e)
    for name, idx in WEEKDAYS.items():
        if f" {name} " in norm:
            delta = (idx - today.weekday()) % 7
            pretty = name.replace("miercoles", "miércoles").replace("sabado", "sábado")
            return day(f"el {pretty}", today + timedelta(days=delta))
    return None


def _matches(token_text: str, candidates: list[str]) -> bool:
    words = token_text.split()
    for cand in candidates:
        if " " in cand:
            if f" {cand} " in f" {token_text} ":
                return True
            continue
        if cand in words or difflib.get_close_matches(cand, words, n=1, cutoff=0.86):
            return True
    return False


def extract_courses(text: str, courses: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """courses: [(id, nombre)] del usuario. Coincidencia por nombre, alias y errores de digitación."""
    norm = normalize(text)
    found: list[tuple[int, str]] = []
    for cid, name in courses:
        n = normalize(name)
        base = n.rstrip(" i").strip()  # "matematicas ii" -> "matematicas"
        aliases = [base, n] + next((v for k, v in COURSE_ALIASES.items() if k in n), [])
        generic = {"para", "datos", "comunicacion", "bases"}
        significant = [w for w in base.split() if len(w) > 3 and w not in generic]
        if _matches(norm, aliases + significant):
            found.append((cid, name))
    return found


def extract_teachers(text: str, teachers: list[tuple[int, str]]) -> list[tuple[int, str]]:
    norm = normalize(text)
    found = []
    for tid, name in teachers:
        parts = [p for p in normalize(name).split() if len(p) > 2]
        if parts and _matches(norm, parts):
            found.append((tid, name))
    return found


def extract(text: str, courses: list[tuple[int, str]], teachers: list[tuple[int, str]]) -> Entities:
    c = extract_courses(text, courses)
    t = extract_teachers(text, teachers)
    return Entities(
        course_ids=[i for i, _ in c],
        course_names=[n for _, n in c],
        teacher_ids=[i for i, _ in t],
        teacher_names=[n for _, n in t],
        period=extract_period(text),
    )
