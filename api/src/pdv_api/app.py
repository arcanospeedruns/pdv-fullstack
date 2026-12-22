from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from pdv_api.auth import get_current_user, require_manager
from pdv_api.config.env import Env
from pdv_api.cross_origin import register_cross_origin_protection
from pdv_api.database import create_database_engine
from pdv_api.errors import ErrorCode, error_responses, register_error_handlers
from pdv_api.request_log import register_request_log
from pdv_api.routes.auth.router import router as auth_router
from pdv_api.routes.cash_sessions.router import router as cash_sessions_router
from pdv_api.routes.health.router import router as health_router
from pdv_api.routes.products.router import router as products_router
from pdv_api.routes.reports.router import router as reports_router
from pdv_api.routes.sales.router import router as sales_router
from pdv_api.routes.users.router import router as users_router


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
    app.state.cookie_secure = env.cookie_secure

    register_error_handlers(app)
    # O último registrado roda primeiro: o log vê também o que a proteção recusou.
    register_cross_origin_protection(app)
    register_request_log(app)

    # Sem login: saúde, entrar e sair. O resto exige, e um teste percorre todas as rotas.
    app.include_router(health_router)
    app.include_router(auth_router)
    logged_in = [Depends(get_current_user)]
    manager = [Depends(require_manager)]
    not_authenticated = error_responses(ErrorCode.NOT_AUTHENTICATED)
    app.include_router(products_router, dependencies=logged_in, responses=not_authenticated)
    app.include_router(cash_sessions_router, dependencies=logged_in, responses=not_authenticated)
    app.include_router(sales_router, dependencies=logged_in, responses=not_authenticated)
    app.include_router(reports_router, dependencies=manager, responses=not_authenticated)
    app.include_router(users_router, dependencies=manager, responses=not_authenticated)
    return app
