from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User
from app.schemas import Token, UserIn, UserOut
from app.security import (
    create_token,
    current_user,
    hash_password,
    login_throttle,
    require_admin,
    verify_password,
)

router = APIRouter(tags=["Autenticação"])


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    email = form.username.strip().lower()
    if login_throttle.blocked(email):
        raise HTTPException(429, "Muitas tentativas. Aguarde alguns minutos.")
    user = db.scalar(select(User).where(User.email == email))
    if not verify_password(form.password, user.password_hash if user else None):
        login_throttle.fail(email)
        raise HTTPException(401, "E-mail ou senha incorretos.")
    login_throttle.reset(email)
    return Token(access_token=create_token(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> User:
    return user


@router.post(
    "/users", response_model=UserOut, status_code=201, dependencies=[Depends(require_admin)]
)
def create_user(data: UserIn, db: Session = Depends(get_db)) -> User:
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "Já existe um usuário com este e-mail.")
    user = User(
        name=data.name, email=email, password_hash=hash_password(data.password), role=data.role
    )
    db.add(user)
    db.commit()
    return user
