import logging

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from pdv_api.database import DatabaseEngine
from pdv_api.errors import AppError, ErrorCode, ErrorResponse
from pdv_api.routes.health.schemas import HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])


@router.get(
    "/live",
    operation_id="getHealthLive",
    summary="Processo de pé",
    description="Responde 200 se o processo está rodando. Não consulta o banco.",
)
async def get_health_live() -> HealthResponse:
    return HealthResponse()


# `def` e não `async def`: a consulta bloqueia, e o FastAPI roda rotas `def` numa thread separada.
@router.get(
    "/ready",
    operation_id="getHealthReady",
    summary="Pronta para receber requisições",
    description="Responde 200 só se o banco responder a uma consulta. Senão, 503.",
    responses={503: {"model": ErrorResponse, "description": "Banco indisponível"}},
)
def get_health_ready(engine: DatabaseEngine) -> HealthResponse:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError as error:
        logger.warning("banco indisponível: %s", type(error).__name__)
        raise AppError(ErrorCode.DATABASE_UNAVAILABLE, "Banco de dados indisponível.") from error
    return HealthResponse()
