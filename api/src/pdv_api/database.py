from typing import Annotated

from fastapi import Depends, Request
from psycopg.errors import UniqueViolation
from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from pdv_api.config.env import Env
from pdv_api.errors import AppError


def create_database_engine(env: Env) -> Engine:
    """Cria o pool. A primeira conexão só é aberta quando alguém usa o banco."""
    return create_engine(
        str(env.database_url),
        # Testa a conexão antes de usar: se o banco reiniciou, o pool se recupera sozinho.
        pool_pre_ping=True,
        # timezone=UTC: as datas saem do banco em UTC, seja qual for a configuração do servidor.
        connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"},
    )


def get_engine(request: Request) -> Engine:
    engine: Engine = request.app.state.engine
    return engine


DatabaseEngine = Annotated[Engine, Depends(get_engine)]


def flush_unique(session: Session, constraint_name: str, error: AppError) -> None:
    """Grava e troca a violação de unicidade pelo erro esperado.

    Consultar antes não basta: outra transação pode gravar entre a consulta e a escrita.
    """
    try:
        session.flush()
    except IntegrityError as cause:
        if (
            isinstance(cause.orig, UniqueViolation)
            and cause.orig.diag.constraint_name == constraint_name
        ):
            raise error from cause
        raise
