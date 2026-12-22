from typing import Annotated

from fastapi import APIRouter, Path
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from pdv_api.database import DatabaseEngine, flush_unique
from pdv_api.errors import AppError, ErrorCode, error_responses
from pdv_api.idempotency import run_once
from pdv_api.models import USERNAME_CONSTRAINT, User, UserRole, UserSession
from pdv_api.passwords import hash_password
from pdv_api.routes.common import MAX_INTEGER, Limit, Offset
from pdv_api.routes.users.schemas import (
    CreateUserRequest,
    UpdateUserRequest,
    UserListResponse,
    UserResponse,
)

# Só para o gerente: a permissão é exigida no app.py, para o router inteiro.
router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "",
    status_code=201,
    operation_id="createUser",
    summary="Cadastrar pessoa",
    description="Cria um operador de caixa ou um gerente, já ativo.",
    responses=error_responses(
        ErrorCode.USERNAME_TAKEN,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.PERMISSION_DENIED,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def create_user(body: CreateUserRequest, engine: DatabaseEngine) -> UserResponse:
    def write(session: Session) -> UserResponse:
        user = User(
            username=body.username,
            name=body.name,
            role=body.role,
            password_hash=hash_password(body.password.get_secret_value()),
            active=True,
        )
        session.add(user)
        flush_unique(
            session,
            USERNAME_CONSTRAINT,
            AppError(ErrorCode.USERNAME_TAKEN, "Já existe alguém com este usuário."),
        )
        return UserResponse.model_validate(user)

    return run_once(engine, "createUser", body, UserResponse, write)


@router.get(
    "",
    operation_id="listUsers",
    summary="Listar equipe",
    description="Em ordem alfabética, com quem está desativado.",
    responses=error_responses(
        ErrorCode.PERMISSION_DENIED, ErrorCode.VALIDATION_ERROR, ErrorCode.DATABASE_UNAVAILABLE
    ),
)
def list_users(engine: DatabaseEngine, limit: Limit = 50, offset: Offset = 0) -> UserListResponse:
    with Session(engine) as session:
        total = session.scalar(select(func.count()).select_from(User)) or 0
        users = session.scalars(
            select(User).order_by(func.lower(User.name), User.id).limit(limit).offset(offset)
        )
        items = [UserResponse.model_validate(user) for user in users]
    return UserListResponse(items=items, total=total)


@router.put(
    "/{user_id}",
    operation_id="updateUser",
    summary="Alterar pessoa",
    description=(
        "Muda nome, perfil, acesso e, se vier `new_password`, a senha. Desativar ou trocar a "
        "senha derruba as sessões abertas da pessoa. Sempre sobra um gerente ativo."
    ),
    responses=error_responses(
        ErrorCode.USER_NOT_FOUND,
        ErrorCode.VERSION_CONFLICT,
        ErrorCode.LAST_MANAGER,
        ErrorCode.CROSS_ORIGIN_REQUEST,
        ErrorCode.PERMISSION_DENIED,
        ErrorCode.REQUEST_ID_REUSED,
        ErrorCode.VALIDATION_ERROR,
        ErrorCode.DATABASE_UNAVAILABLE,
    ),
)
def update_user(
    user_id: Annotated[int, Path(ge=1, le=MAX_INTEGER)],
    body: UpdateUserRequest,
    engine: DatabaseEngine,
) -> UserResponse:
    def write(session: Session) -> UserResponse:
        # Trava todos os gerentes ativos, sempre na mesma ordem: dois gerentes rebaixando um ao
        # outro entram em fila, e o segundo vê que sobraria nenhum.
        # key_share: sem isso, a trava seguraria também as vendas, que apontam para o usuário.
        managers = session.scalars(
            select(User)
            .where(User.role == UserRole.MANAGER, User.active)
            .order_by(User.id)
            .with_for_update(key_share=True)
        ).all()
        user = session.get(
            User, user_id, with_for_update={"key_share": True}, populate_existing=True
        )
        if user is None:
            raise AppError(ErrorCode.USER_NOT_FOUND, "Pessoa não encontrada.")
        if user.version != body.expected_version:
            raise AppError(
                ErrorCode.VERSION_CONFLICT,
                "O cadastro foi alterado por outra pessoa. Recarregue e tente de novo.",
            )
        stays_manager = body.active and body.role == UserRole.MANAGER
        if not stays_manager and [manager.id for manager in managers] == [user.id]:
            raise AppError(ErrorCode.LAST_MANAGER, "Precisa sobrar um gerente ativo.")

        user.name = body.name
        user.role = body.role
        user.active = body.active
        user.version += 1
        if body.new_password is not None:
            user.password_hash = hash_password(body.new_password.get_secret_value())
        if body.new_password is not None or not body.active:
            session.execute(delete(UserSession).where(UserSession.user_id == user.id))
        session.flush()
        return UserResponse.model_validate(user)

    return run_once(engine, f"updateUser:{user_id}", body, UserResponse, write)
