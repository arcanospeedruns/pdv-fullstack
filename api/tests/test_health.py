from fastapi.testclient import TestClient


def test_live(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_when_database_answers(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_fails_when_database_is_down(client_without_database: TestClient) -> None:
    response = client_without_database.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {
        "code": "DATABASE_UNAVAILABLE",
        "message": "Banco de dados indisponível.",
    }


def test_live_does_not_depend_on_database(client_without_database: TestClient) -> None:
    assert client_without_database.get("/health/live").status_code == 200
