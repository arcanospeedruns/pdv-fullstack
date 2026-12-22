from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from pdv_api.config.env import Env
from pdv_api.database import create_database_engine
from pdv_api.errors import register_error_handlers
from pdv_api.request_log import register_request_log
from pdv_api.routes.cash_sessions.router import router as cash_sessions_router
from pdv_api.routes.health.router import router as health_router
from pdv_api.routes.products.router import router as products_router
from pdv_api.routes.reports.router import router as reports_router
from pdv_api.routes.sales.router import router as sales_router


def create_app(env: Env) -> FastAPI:
    """Monta a aplicação. Aqui não entra regra de negócio."""
    engine = create_database_engine(env)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        yield
        engine.dispose()

    app = FastAPI(title="PDV API", version="0.1.0", lifespan=lifespan)
    app.state.engine = engine
    app.state.store_timezone = env.store_timezone

    register_error_handlers(app)
    register_request_log(app)
    app.include_router(health_router)
    app.include_router(products_router)
    app.include_router(cash_sessions_router)
    app.include_router(sales_router)
    app.include_router(reports_router)
    return app
