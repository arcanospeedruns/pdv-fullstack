import logging
import time
from collections.abc import Awaitable, Callable
from uuid import uuid4

from fastapi import FastAPI, Request, Response

from pdv_receipts.errors import ErrorCode, error_response

logger = logging.getLogger("pdv_receipts.request")


def register_request_log(app: FastAPI) -> None:
    @app.middleware("http")
    async def log_request(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Uma linha por requisição, sem body, headers nem query string."""
        request_id = str(uuid4())
        request.state.result_code = None
        started_at = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            # Erro que ninguém previu: o detalhe fica no log, o cliente recebe só o código.
            logger.exception("erro inesperado request_id=%s", request_id)
            response = error_response(request, ErrorCode.INTERNAL_ERROR, "Erro interno.")

        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_id=%s method=%s path=%s status=%d code=%s duration_ms=%.1f",
            request_id,
            request.method,
            # repr escapa quebras de linha, para ninguém forjar linhas de log pela URL.
            repr(request.url.path),
            response.status_code,
            request.state.result_code or "OK",
            (time.perf_counter() - started_at) * 1000,
        )
        return response
