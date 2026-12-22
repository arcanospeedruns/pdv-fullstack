"""Quem está logado e o que pode fazer."""

import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import APIKeyCookie
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from pdv_api.database import DatabaseEngine
from pdv_api.errors import AppError, ErrorCode
from pdv_api.models import User, UserRole, UserSession

SESSION_COOKIE = "pdv_session"
# Cobre um turno. Depois disso, é preciso entrar de novo.
SESSION_DURATION = timedelta(hours=12)

SessionToken = Annotated[
    str | None,
    Security(
        APIKeyCookie(
            name=SESSION_COOKIE,
            auto_error=False,
            description="Cookie HttpOnly, criado pelo login.",
        )
    ),
]


def create_user_session(session: Session, user: User) -> str:
    """Cria a sessão e devolve o token, que só o navegador guarda."""
    token = secrets.token_urlsafe(32)
    session.add(
        UserSession(
            token_hash=_hash_token(token),
            user_id=user.id,
            expires_at=func.clock_timestamp() + SESSION_DURATION,
        )
    )
    return token


def delete_user_session(session: Session, token: str) -> None:
    session.execute(delete(UserSession).where(UserSession.token_hash == _hash_token(token)))


def get_current_user(token: SessionToken, engine: DatabaseEngine) -> User:
    """Consulta o banco a cada requisição: desativar alguém ou mudar o perfil vale na hora."""
    if token is not None:
        with Session(engine, expire_on_commit=False) as session:
            user = session.scalar(
                select(User)
                .join(UserSession, UserSession.user_id == User.id)
                .where(
                    UserSession.token_hash == _hash_token(token),
                    UserSession.expires_at > func.clock_timestamp(),
                    User.active,
                )
            )
        if user is not None:
            return user
    raise AppError(ErrorCode.NOT_AUTHENTICATED, "Entre para continuar.")


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_manager(user: CurrentUser) -> User:
    if user.role != UserRole.MANAGER:
        raise AppError(ErrorCode.PERMISSION_DENIED, "Só o gerente pode fazer isto.")
    return user


CurrentManager = Annotated[User, Depends(require_manager)]


def _hash_token(token: str) -> str:
    # SHA-256 basta: o token já é aleatório e longo, não dá para adivinhar como uma senha.
    # Com o hash, quem ler a tabela não consegue entrar no lugar de ninguém.
    return hashlib.sha256(token.encode()).hexdigest()
