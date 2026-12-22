from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import Depends, Request
from pydantic import AmqpDsn, Field, PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(BaseSettings):
    """Variáveis de ambiente. Se faltar algo ou vier inválido, a API não sobe."""

    # hide_input_in_errors: sem isso, um DATABASE_URL inválido apareceria no log com a senha.
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    database_url: PostgresDsn
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    # O cookie de login só viaja em HTTPS ou em localhost. Desligar só para testar por HTTP em outro
    # endereço, como o IP da máquina na rede.
    cookie_secure: bool = True
    # Define quando o dia da loja começa e termina, no relatório. O banco continua em UTC.
    store_timezone: ZoneInfo = ZoneInfo("America/Sao_Paulo")


class PublisherEnv(Env):
    """O que o publicador precisa a mais. A API não fala com a fila, então não pede esta URL."""

    rabbitmq_url: AmqpDsn


def get_store_timezone(request: Request) -> ZoneInfo:
    timezone: ZoneInfo = request.app.state.store_timezone
    return timezone


StoreTimezone = Annotated[ZoneInfo, Depends(get_store_timezone)]
