"""HU-28 (roles y JWT), HU-37 (contraseñas con hash bcrypt) y HU-45 (cierre de sesión por inactividad)."""
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .audit import record
from .config import get_settings
from .db import get_db
from .models import User, UserSession, utcnow

TOUCH_EVERY_SECONDS = 30


class ApiError(HTTPException):
    """Error con mensaje en español y código opcional para el frontend."""

    def __init__(self, status: int, message: str, code: str | None = None):
        super().__init__(status_code=status, detail={"error": message, "code": code})


def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User, session_id: str) -> str:
    s = get_settings()
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "sid": session_id,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=s.jwt_expires_minutes),
    }
    return jwt.encode(payload, s.jwt_secret, algorithm="HS256")


def open_session(db: Session, user: User) -> UserSession:
    session = UserSession(id=str(uuid.uuid4()), user_id=user.id)
    db.add(session)
    return session


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError(401, "Debe iniciar sesión.", "AUTH_REQUIRED")
    try:
        payload = jwt.decode(header[7:], get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "La sesión expiró. Inicie sesión de nuevo.", "SESSION_EXPIRED")
    except jwt.InvalidTokenError:
        raise ApiError(401, "Token inválido.", "AUTH_REQUIRED")

    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise ApiError(401, "El usuario no existe o está desactivado.", "AUTH_REQUIRED")

    session = db.get(UserSession, payload.get("sid"))
    if not session or session.ended_at:
        raise ApiError(401, "La sesión fue cerrada. Inicie sesión de nuevo.", "SESSION_ENDED")

    now = utcnow()
    idle = timedelta(minutes=get_settings().session_idle_minutes)
    if now - _as_utc(session.last_activity_at) > idle:
        session.ended_at = now
        session.end_reason = "INACTIVIDAD"
        record(db, user, "AUTH_SESSION_TIMEOUT", "session", session.id,
               {"idleMinutes": get_settings().session_idle_minutes}, request)
        db.commit()
        raise ApiError(401, "La sesión se cerró por inactividad.", "SESSION_IDLE_TIMEOUT")

    # HU-45: las consultas automáticas de la interfaz (X-Background: 1) no cuentan como actividad del usuario
    background = request.headers.get("X-Background") == "1"
    if not background and (now - _as_utc(session.last_activity_at)).total_seconds() >= TOUCH_EVERY_SECONDS:
        session.last_activity_at = now
        db.commit()

    request.state.session_id = session.id
    return user


def require_roles(*roles: str):
    """Dependencia: deja pasar solo a los roles indicados (403 si no)."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ApiError(403, "Su rol no tiene permiso para esta acción.", "FORBIDDEN")
        return user

    return checker


ALL_ROLES = ("Administrador", "Coordinador", "Analista", "Brigadista", "Rescatista", "Ciudadano")
STAFF = ("Administrador", "Coordinador", "Analista", "Brigadista", "Rescatista")
COMMAND = ("Administrador", "Coordinador")
