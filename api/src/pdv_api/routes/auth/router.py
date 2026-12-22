from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import Engine, case, delete, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from pdv_api.auth import (
    SESSION_COOKIE,
    SESSION_DURATION,
    CurrentUser,
    SessionToken,
    create_user_session,
    delete_user_session,
)
from pdv_api.database import DatabaseEngine
from pdv_api.errors import AppError, ErrorCode, error_responses
from pdv_api.idempotency import run_once
from pdv_api.models import LoginAttempts, User, UserRole, UserSession
from pdv_api.passwords import hash_password, verify_password
from pdv_api.routes.auth.schemas import (
    LoginRequest,
    LogoutResponse,
    SetupRequest,
    SetupResponse,
)
from pdv_api.routes.users.schemas import UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])

MAX_ATTEMPTS = 5
ATTEMPTS_WINDOW = timedelta(minutes=5)


def get_cookie_secure(request: Request) -> bool:
    secure: bool = request.app.state.cookie_secure
    return secure


CookieSecure = Annotated[bool, Depends(get_cookie_secure)]


@router.post(
    "/login",
    operation_id="login",
    summary="Entrar",
    description=(
        "Confere usuário e senha e cria a sessão, num cookie HttpOnly. O token não vem no corpo. "
        "Depois de 5 tentativas em 5 minutos, o usuário espera a janela acabar."
    ),
    responses=error_responses(
        ErrorCode.INVALID_CREDENTIALS,
        ErrorCode.TOO_MANY_ATTEMPTS,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def login(
    body: LoginRequest,
    response: Response,
    engine: DatabaseEngine,
    old_token: SessionToken,
    cookie_secure: CookieSecure,
) -> UserResponse:
    _count_attempt(engine, body.username)

    with Session(engine) as session:
        user = session.scalar(select(User).where(User.username == body.username))
    # Fora da sessão do banco: a conta do hash é lenta de propósito e prenderia uma conexão.
    is_valid = verify_password(
        None if user is None else user.password_hash, body.password.get_secret_value()
    )
    # A mesma resposta para usuário que não existe, senha errada e pessoa desativada.
    if user is None or not is_valid or not user.active:
        raise AppError(ErrorCode.INVALID_CREDENTIALS, "Usuário ou senha incorretos.")

    with Session(engine) as session, session.begin():
        if old_token is not None:
            delete_user_session(session, old_token)
        # Aproveita para limpar também o que já venceu, de todo mundo.
        now = func.clock_timestamp()
        session.execute(
            delete(LoginAttempts).where(
                or_(
                    LoginAttempts.username == body.username,
                    LoginAttempts.window_started_at <= now - ATTEMPTS_WINDOW,
                )
            )
        )
        session.execute(delete(UserSession).where(UserSession.expires_at <= now))
        token = create_user_session(session, user)

    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,  # o JavaScript da página não lê
        secure=cookie_secure,  # só em HTTPS ou localhost
        samesite="strict",  # não vai junto num pedido que nasceu em outro site
    )
    return UserResponse.model_validate(user)


@router.post(
    "/logout",
    operation_id="logout",
    summary="Sair",
    description="Apaga a sessão no banco e o cookie. Sem sessão, responde igual.",
    responses=error_responses(ErrorCode.CROSS_ORIGIN_REQUEST, ErrorCode.DATABASE_UNAVAILABLE),
)
def logout(
    response: Response, engine: DatabaseEngine, token: SessionToken, cookie_secure: CookieSecure
) -> LogoutResponse:
    if token is not None:
        with Session(engine) as session, session.begin():
            delete_user_session(session, token)
    response.delete_cookie(SESSION_COOKIE, httponly=True, secure=cookie_secure, samesite="strict")
    return LogoutResponse()


@router.get(
    "/me",
    operation_id="getCurrentUser",
    summary="Quem está logado",
    description="A tela usa para saber se precisa de login e o que mostrar.",
    responses=error_responses(ErrorCode.NOT_AUTHENTICATED, ErrorCode.DATABASE_UNAVAILABLE),
)
def get_me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)


@router.get(
    "/setup",
    operation_id="getSetup",
    summary="Falta criar o primeiro gerente?",
    description="Só diz se o banco ainda não tem ninguém cadastrado.",
    responses=error_responses(ErrorCode.DATABASE_UNAVAILABLE),
)
def get_setup(engine: DatabaseEngine) -> SetupResponse:
    with Session(engine) as session:
        return SetupResponse(needs_setup=_has_no_users(session))


@router.post(
    "/setup",
    status_code=201,
    operation_id="createFirstManager",
    summary="Criar o primeiro gerente",
    description="Só funciona enquanto não há ninguém cadastrado. Não faz o login.",
    responses=error_responses(
        ErrorCode.SETUP_ALREADY_DONE,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def create_first_manager(body: SetupRequest, engine: DatabaseEngine) -> UserResponse:
    def write(session: Session) -> UserResponse:
        # Trava a tabela contra outras escritas: dois pedidos juntos não criam dois gerentes.
        session.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        if not _has_no_users(session):
            raise AppError(ErrorCode.SETUP_ALREADY_DONE, "O primeiro gerente já foi criado.")
        user = User(
            username=body.username,
            name=body.name,
            role=UserRole.MANAGER,
            password_hash=hash_password(body.password.get_secret_value()),
            active=True,
        )
        session.add(user)
        session.flush()
        return UserResponse.model_validate(user)

    return run_once(engine, "createFirstManager", body, UserResponse, write)


def _has_no_users(session: Session) -> bool:
    return session.scalar(select(User.id).limit(1)) is None


def _count_attempt(engine: Engine, username: str) -> None:
    """Conta antes de conferir a senha, numa instrução só.

    Contar depois deixaria passar várias tentativas simultâneas. Conta também usuário que não
    existe: bloquear só os reais diria quais são.
    """
    now = func.clock_timestamp()
    expired = LoginAttempts.window_started_at <= now - ATTEMPTS_WINDOW
    with Session(engine) as session, session.begin():
        attempts = session.scalar(
            insert(LoginAttempts)
            .values(username=username, attempts=1)
            .on_conflict_do_update(
                index_elements=[LoginAttempts.username],
                set_={
                    "attempts": case((expired, 1), else_=LoginAttempts.attempts + 1),
                    "window_started_at": case(
                        (expired, now), else_=LoginAttempts.window_started_at
                    ),
                },
            )
            .returning(LoginAttempts.attempts)
        )
    if attempts is not None and attempts > MAX_ATTEMPTS:
        raise AppError(
            ErrorCode.TOO_MANY_ATTEMPTS, "Muitas tentativas. Espere alguns minutos e tente de novo."
        )
