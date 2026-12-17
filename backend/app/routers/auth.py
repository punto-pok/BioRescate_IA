"""HU-28 (inicio de sesión por rol) y HU-45 (cierre de sesión)."""
from fastapi import APIRouter, Depends, Request
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import record
from ..config import get_settings
from ..db import get_db
from ..models import User, UserSession, utcnow
from ..schemas import CamelModel, iso
from ..security import ApiError, create_token, get_current_user, open_session, verify_password

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


class LoginIn(CamelModel):
    email: str = Field(min_length=3, max_length=160)
    password: str = Field(min_length=1, max_length=200)


def user_out(user: User) -> dict:
    return {
        "id": user.id,
        "fullName": user.full_name,
        "email": user.email,
        "role": user.role,
        "isActive": user.is_active,
        "createdAt": iso(user.created_at),
        "lastLoginAt": iso(user.last_login_at),
    }


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(body.password, user.password_hash):
        record(db, None, "AUTH_LOGIN_FAILED", "user", None, {"email": email}, request)
        db.commit()
        raise ApiError(401, "Correo o contraseña incorrectos.", "INVALID_CREDENTIALS")
    if not user.is_active:
        raise ApiError(403, "La cuenta está desactivada. Contacte al administrador.", "USER_INACTIVE")

    session = open_session(db, user)
    user.last_login_at = utcnow()
    record(db, user, "AUTH_LOGIN", "user", user.id, {}, request)
    db.commit()
    return {
        "token": create_token(user, session.id),
        "user": user_out(user),
        "sessionIdleMinutes": get_settings().session_idle_minutes,
    }


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return {"user": user_out(user)}


@router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    session = db.get(UserSession, request.state.session_id)
    session.ended_at = utcnow()
    session.end_reason = "LOGOUT"
    record(db, user, "AUTH_LOGOUT", "session", session.id, {}, request)
    db.commit()
    return {"ok": True}
