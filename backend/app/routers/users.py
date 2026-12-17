"""HU-28: gestión de usuarios, roles y permisos (solo Administrador)."""
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..audit import record
from ..db import get_db
from ..models import ROLES, User
from ..schemas import CamelModel
from ..security import ApiError, hash_password, require_roles
from .auth import user_out

router = APIRouter(prefix="/api/users", tags=["Usuarios y roles"])
admin_only = require_roles("Administrador")

Role = Literal["Administrador", "Coordinador", "Analista", "Brigadista", "Operador de dron", "Ciudadano"]


class UserCreate(CamelModel):
    full_name: str = Field(min_length=3, max_length=120)
    email: EmailStr
    role: Role
    password: str = Field(min_length=8, max_length=72)


class UserUpdate(CamelModel):
    full_name: str | None = Field(default=None, min_length=3, max_length=120)
    role: Role | None = None
    is_active: bool | None = None


@router.get("/roles")
def roles(_: User = Depends(admin_only)):
    return {"items": list(ROLES)}


@router.get("")
def list_users(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    users = db.scalars(select(User).order_by(User.id)).all()
    return {"items": [user_out(u) for u in users]}


@router.post("", status_code=201)
def create_user(body: UserCreate, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(func.lower(User.email) == email)):
        raise ApiError(409, "Ya existe un usuario con ese correo.")
    user = User(full_name=body.full_name.strip(), email=email, role=body.role,
                password_hash=hash_password(body.password))
    db.add(user)
    db.flush()
    record(db, admin, "USER_CREATED", "user", user.id, {"email": email, "role": body.role}, request)
    db.commit()
    return {"item": user_out(user)}


@router.patch("/{user_id}")
def update_user(user_id: int, body: UserUpdate, request: Request,
                admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise ApiError(404, "Usuario no encontrado.")
    if user.id == admin.id and (body.is_active is False or (body.role and body.role != "Administrador")):
        raise ApiError(409, "No puede desactivarse ni quitarse el rol de Administrador a sí mismo.")
    changes = {}
    if body.full_name is not None and body.full_name != user.full_name:
        changes["fullName"] = [user.full_name, body.full_name]
        user.full_name = body.full_name
    if body.role is not None and body.role != user.role:
        changes["role"] = [user.role, body.role]
        user.role = body.role
    if body.is_active is not None and body.is_active != user.is_active:
        changes["isActive"] = [user.is_active, body.is_active]
        user.is_active = body.is_active
    if changes:
        record(db, admin, "USER_UPDATED", "user", user.id, changes, request)
    db.commit()
    return {"item": user_out(user)}
