from pathlib import Path
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import AmqpDsn, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(BaseSettings):
    """Variáveis de ambiente. Se faltar algo ou vier inválido, o serviço não sobe."""

    # hide_input_in_errors: sem isso, uma RABBITMQ_URL inválida apareceria no log com a senha.
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    rabbitmq_url: AmqpDsn
    database_path: Path
    host: str = "127.0.0.1"
    port: int = Field(default=8001, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # Fuso da data impressa no recibo. O evento e o banco usam UTC.
    store_timezone: ZoneInfo = ZoneInfo("America/Sao_Paulo")
