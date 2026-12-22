"""Chamado pelo Alembic. Usa a mesma DATABASE_URL e os mesmos modelos da API."""

from alembic import context

from pdv_api.config.env import Env
from pdv_api.database import create_database_engine
from pdv_api.models import Base

if context.is_offline_mode():
    raise SystemExit("O modo --sql não é usado neste projeto.")

engine = create_database_engine(Env())
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
