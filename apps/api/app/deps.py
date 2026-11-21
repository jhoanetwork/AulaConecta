from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Course, Enrollment, Role, User
from app.security import decode_access_token

DB = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DB) -> User:
    token = request.cookies.get(get_settings().cookie_name)
    if not token:
        auth = request.headers.get("Authorization", "")
        token = auth.removeprefix("Bearer ").strip() or None
    if not token:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No autenticado")
    try:
        payload = decode_access_token(token)
    except jwt.PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión inválida o expirada") from exc
    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario no válido")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "No tienes permiso para esta acción")
        return user

    return checker


TeacherUser = Annotated[User, Depends(require_role(Role.docente, Role.admin))]
StudentUser = Annotated[User, Depends(require_role(Role.estudiante))]


def user_course_ids(db: Session, user: User) -> set[int]:
    """Cursos visibles para el usuario: inscritos (estudiante) o a cargo (docente)."""
    if user.role == Role.admin:
        return set(db.scalars(select(Course.id)))
    if user.role == Role.docente:
        return set(db.scalars(select(Course.id).where(Course.teacher_id == user.id)))
    return set(db.scalars(select(Enrollment.course_id).where(Enrollment.user_id == user.id)))


def ensure_course_access(db: Session, user: User, course_id: int) -> Course:
    course = db.get(Course, course_id)
    if not course or course_id not in user_course_ids(db, user):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Curso no encontrado")
    return course
