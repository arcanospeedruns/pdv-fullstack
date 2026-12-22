from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response

from pdv_api.errors import ErrorCode, error_response

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def register_cross_origin_protection(app: FastAPI) -> None:
    """Proteção contra CSRF: outro site não consegue gravar usando o cookie de quem está logado."""

    @app.middleware("http")
    async def refuse_cross_origin_writes(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.method not in SAFE_METHODS and _is_cross_origin(request):
            return error_response(
                request, ErrorCode.CROSS_ORIGIN_REQUEST, "Requisição vinda de outro site."
            )
        response = await call_next(request)
        # Os dados dependem de quem está logado: nada fica guardado no navegador ou num proxy.
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


def _is_cross_origin(request: Request) -> bool:
    """O navegador diz de onde veio o pedido, e a página não consegue mudar estes headers."""
    site = request.headers.get("sec-fetch-site")
    if site is not None:
        return site not in {"same-origin", "none"}
    # O navegador só manda o Sec-Fetch-Site em HTTPS ou localhost. No resto, compara os endereços.
    origin = request.headers.get("origin")
    if origin is not None:
        return urlsplit(origin).netloc != request.headers.get("host")
    # Nenhum dos dois: não é navegador (curl, testes), então não há cookie de outra pessoa em jogo.
    return False
