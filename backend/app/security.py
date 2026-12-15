import time
import uuid
from datetime import UTC, datetime, timedelta
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import User

_hasher = PasswordHash.recommended()
_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


@lru_cache
def _dummy_hash() -> str:
    return hash_password(uuid.uuid4().hex)


def verify_password(password: str, password_hash: str | None) -> bool:
    # Mesmo sem usuário o hash é calculado: o tempo de resposta não revela
    # quais e-mails existem.
    return _hasher.verify(password, password_hash or _dummy_hash()) and password_hash is not None


def create_token(user: User) -> str:
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(hours=settings.jwt_hours)
    return jwt.encode({"sub": str(user.id), "exp": expires}, settings.jwt_secret, "HS256")


def current_user(token: str = Depends(_oauth2), db: Session = Depends(get_db)) -> User:
    error = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Sessão inválida ou expirada.", {"WWW-Authenticate": "Bearer"}
    )
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise error from None
    # O papel vem do banco, não do token: rebaixar um admin tem efeito imediato.
    user = db.get(User, user_id)
    if user is None:
        raise error
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Ação restrita a administradores.")
    return user


class LoginThrottle:
    """Bloqueia um e-mail após falhas seguidas. Em memória: vale para um processo."""

    def __init__(self, limit: int = 5, window_seconds: int = 300):
        self.limit, self.window = limit, window_seconds
        self._failures: dict[str, list[float]] = {}

    def blocked(self, email: str) -> bool:
        cutoff = time.monotonic() - self.window
        recent = [t for t in self._failures.get(email, []) if t > cutoff]
        if recent:
            self._failures[email] = recent
        else:
            self._failures.pop(email, None)
        return len(recent) >= self.limit

    def fail(self, email: str) -> None:
        self._failures.setdefault(email, []).append(time.monotonic())

    def reset(self, email: str) -> None:
        self._failures.pop(email, None)


login_throttle = LoginThrottle()
