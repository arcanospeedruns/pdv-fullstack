import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from pdv_api.errors import ERROR_STATUS, ErrorCode


def test_every_error_code_has_a_status() -> None:
    assert set(ERROR_STATUS) == set(ErrorCode)


def test_log_has_request_id_and_no_query_string(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="pdv_api.request")

    response = client.get("/health/live?token=segredo")

    assert response.headers["X-Request-ID"] in caplog.text
    assert "status=200 code=OK" in caplog.text
    assert "segredo" not in caplog.text


def test_unexpected_error_hides_details_from_client(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    app = client.app
    assert isinstance(app, FastAPI)

    @app.get("/quebra")
    def broken() -> None:
        raise RuntimeError("detalhe interno")

    response = client.get("/quebra")

    assert response.status_code == 500
    assert response.json() == {"code": "INTERNAL_ERROR", "message": "Erro interno."}
    assert response.headers["X-Request-ID"] in caplog.text
    assert "detalhe interno" in caplog.text
