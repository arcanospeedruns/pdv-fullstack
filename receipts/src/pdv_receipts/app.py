from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.concurrency import run_in_threadpool

from pdv_receipts.consumer import ReceiptConsumer
from pdv_receipts.env import Env
from pdv_receipts.errors import register_error_handlers
from pdv_receipts.request_log import register_request_log
from pdv_receipts.routes import router
from pdv_receipts.store import ReceiptStore


def create_app(env: Env) -> FastAPI:
    """Monta o serviço: as rotas e, na partida, a thread que lê a fila."""
    store = ReceiptStore(env.database_path)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        store.migrate()
        consumer = ReceiptConsumer(str(env.rabbitmq_url), store, env.store_timezone)
        consumer.start()
        yield
        await run_in_threadpool(consumer.stop)

    app = FastAPI(title="PDV Recibos", version="0.1.0", lifespan=lifespan)
    app.state.store = store

    register_error_handlers(app)
    register_request_log(app)
    app.include_router(router)
    return app
