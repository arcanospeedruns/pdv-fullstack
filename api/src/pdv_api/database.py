from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine

from pdv_api.config.env import Env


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
