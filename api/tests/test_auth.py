from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from actions import PASSWORD, create_first_manager, create_user, login
from conftest import BASE_URL
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import PostgresDsn
from sqlalchemy import Engine, text

from pdv_api.app import create_app
from pdv_api.auth import SESSION_COOKIE
from pdv_api.config.env import Env


def run_sql(engine: Engine, statement: str) -> None:
    with engine.begin() as connection:
        connection.execute(text(statement))


def test_first_manager_then_login(anonymous: TestClient) -> None:
    before = anonymous.get("/auth/setup").json()

    created = create_first_manager(anonymous)
    logged = login(anonymous, "gerente")

    assert before == {"needs_setup": True}
    assert created.status_code == 201
    assert created.json()["role"] == "MANAGER"
    assert SESSION_COOKIE not in created.cookies
    assert logged.status_code == 200
    assert anonymous.get("/auth/me").json() == created.json()
    assert anonymous.get("/auth/setup").json() == {"needs_setup": False}


def test_setup_works_once(anonymous: TestClient) -> None:
    def create(number: int) -> int:
        return create_first_manager(anonymous, username=f"gerente{number}").status_code

    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(create, range(4)))

    assert sorted(statuses) == [201, 409, 409, 409]
    assert create_first_manager(anonymous).json()["code"] == "SETUP_ALREADY_DONE"


def test_token_is_only_in_a_protected_cookie(client: TestClient, engine: Engine) -> None:
    response = login(client, "gerente")

    cookie = response.headers["set-cookie"]
    token = response.cookies[SESSION_COOKIE]
    assert "HttpOnly" in cookie
    assert "Secure" in cookie
    assert "SameSite=strict" in cookie
    assert token not in response.text
    with engine.connect() as connection:
        stored = connection.execute(text("SELECT token_hash FROM user_sessions")).scalars().all()
    assert token not in stored


@pytest.mark.parametrize(
    ("username", "password"),
    [("gerente", "senha-errada"), ("ninguem", PASSWORD), ("formato inválido!", PASSWORD)],
)
def test_wrong_login_does_not_say_what_is_wrong(
    client: TestClient, username: str, password: str
) -> None:
    response = login(client, username, password)

    assert response.status_code == 401
    assert response.json() == {
        "code": "INVALID_CREDENTIALS",
        "message": "Usuário ou senha incorretos.",
    }


def test_username_ignores_case(client: TestClient) -> None:
    assert login(client, " GERENTE ").status_code == 200


@pytest.mark.parametrize("username", ["gerente", "ninguem"])
def test_too_many_attempts(client: TestClient, engine: Engine, username: str) -> None:
    """Vale também para quem não existe: bloquear só os reais diria quais são."""
    with ThreadPoolExecutor(max_workers=7) as pool:
        codes = list(pool.map(lambda _: login(client, username, "errada").json()["code"], range(7)))

    blocked = login(client, username)
    run_sql(engine, "UPDATE login_attempts SET window_started_at = now() - interval '6 minutes'")
    after_waiting = login(client, username)

    assert codes.count("INVALID_CREDENTIALS") == 5
    assert codes.count("TOO_MANY_ATTEMPTS") == 2
    assert blocked.status_code == 429
    assert after_waiting.status_code == (200 if username == "gerente" else 401)


def test_success_resets_attempts(client: TestClient) -> None:
    for _ in range(3):
        for _ in range(4):
            login(client, "gerente", "errada")
        assert login(client, "gerente").status_code == 200


def test_logout_ends_the_session(client: TestClient) -> None:
    token = client.cookies[SESSION_COOKIE]

    response = client.post("/auth/logout")

    assert response.status_code == 200
    assert SESSION_COOKIE not in client.cookies
    client.cookies.set(SESSION_COOKIE, token)  # quem copiou o cookie antes também perde o acesso
    assert client.get("/auth/me").json()["code"] == "NOT_AUTHENTICATED"
    assert client.post("/auth/logout").status_code == 200


def test_session_expires(client: TestClient, engine: Engine) -> None:
    run_sql(engine, "UPDATE user_sessions SET expires_at = now()")

    assert client.get("/auth/me").status_code == 401


def test_new_login_replaces_the_old_session(client: TestClient) -> None:
    old_token = client.cookies[SESSION_COOKIE]

    login(client, "gerente")
    client.cookies.clear()
    client.cookies.set(SESSION_COOKIE, old_token)

    assert client.get("/auth/me").status_code == 401


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
        {"Origin": "https://outro-site.example"},
        {"Origin": "https://testserver:8443"},
        {"Origin": "null"},
        # O Sec-Fetch-Site manda: um Origin que bate não desfaz a recusa.
        {"Sec-Fetch-Site": "cross-site", "Origin": BASE_URL},
    ],
)
def test_write_from_another_site_is_refused(client: TestClient, headers: dict[str, str]) -> None:
    response = client.post("/auth/logout", headers=headers)

    assert response.status_code == 403
    assert response.json()["code"] == "CROSS_ORIGIN_REQUEST"
    assert client.get("/auth/me", headers=headers).status_code == 200  # ler não muda nada


@pytest.mark.parametrize(
    "headers",
    [
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": BASE_URL},
        # Atrás de um proxy que troca o Host, como o do Codespaces.
        {"Sec-Fetch-Site": "same-origin", "Origin": "https://endereco-publico.example"},
        {},
    ],
)
def test_write_from_the_screen_is_accepted(client: TestClient, headers: dict[str, str]) -> None:
    assert client.post("/auth/logout", headers=headers).status_code == 200


def test_other_origins_cannot_read(client: TestClient) -> None:
    """Sem nenhum header de CORS, o navegador não entrega a resposta para outro site."""
    response = client.get("/auth/me", headers={"Origin": "https://outro-site.example"})

    assert not [name for name in response.headers if name.startswith("access-control-")]
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


def test_cookie_without_https(database_url: PostgresDsn, engine: Engine) -> None:
    env = Env(database_url=database_url, cookie_secure=False)
    with TestClient(create_app(env), base_url="http://192.168.0.10:8080") as client:
        create_first_manager(client)
        login(client, "gerente")

        assert client.get("/auth/me").status_code == 200


# Permissões. As listas são escritas à mão, e os testes percorrem todas as rotas do contrato:
# uma rota nova sem dono faz um teste falhar.

PUBLIC = {
    "getHealthLive",
    "getHealthReady",
    "login",
    "logout",
    "getSetup",
    "createFirstManager",
}
CASHIER = {
    "getCurrentUser",
    "listProducts",
    "getProduct",
    "openCashSession",
    "listCashSessions",
    "getCashSession",
    "closeCashSession",
    "createSale",
}
MANAGER_ONLY = {
    "createProduct",
    "updateProduct",
    "createStockMovement",
    "listStockMovements",
    "listSales",
    "getSale",
    "getDailyReport",
    "createUser",
    "listUsers",
    "updateUser",
}


def operations(app: FastAPI) -> Iterator[tuple[str, str, str]]:
    for path, methods in app.openapi()["paths"].items():
        for method, operation in methods.items():
            url = path
            for parameter in operation.get("parameters", []):
                url = url.replace("{" + parameter["name"] + "}", "1")
            yield operation["operationId"], method, url


def refused(app: FastAPI, client: TestClient, code: str) -> set[str]:
    return {
        operation_id
        for operation_id, method, url in operations(app)
        # Sem o logout, que derrubaria a sessão no meio do teste. Ele é público.
        if operation_id != "logout" and client.request(method, url).json().get("code") == code
    }


def test_every_operation_has_an_owner(app: FastAPI) -> None:
    assert {operation_id for operation_id, _, _ in operations(app)} == (
        PUBLIC | CASHIER | MANAGER_ONLY
    )


def test_private_operations_need_login(app: FastAPI, anonymous: TestClient) -> None:
    assert refused(app, anonymous, "NOT_AUTHENTICATED") == CASHIER | MANAGER_ONLY


def test_cashier_cannot_do_what_is_for_the_manager(app: FastAPI, cashier: TestClient) -> None:
    assert refused(app, cashier, "PERMISSION_DENIED") == MANAGER_ONLY


def test_manager_can_do_everything(app: FastAPI, client: TestClient) -> None:
    assert refused(app, client, "PERMISSION_DENIED") == set()
    assert refused(app, client, "NOT_AUTHENTICATED") == set()


def test_deactivated_user_cannot_enter(client: TestClient, cashier: TestClient) -> None:
    ana = cashier.get("/auth/me").json()
    body = {"expected_version": 1, "name": "Ana", "role": "CASHIER", "active": False}
    request_id = "7c1f7a58-5f0a-4c0e-9a55-0d6f2f1f7a11"
    client.put(f"/users/{ana['id']}", json=body | {"request_id": request_id})

    assert cashier.get("/auth/me").status_code == 401
    assert login(cashier, "ana").json()["code"] == "INVALID_CREDENTIALS"


def test_role_change_is_immediate(client: TestClient, cashier: TestClient) -> None:
    ana = cashier.get("/auth/me").json()
    assert cashier.get("/reports/daily").status_code == 403

    body = {"expected_version": 1, "name": "Ana", "role": "MANAGER", "active": True}
    request_id = "7c1f7a58-5f0a-4c0e-9a55-0d6f2f1f7a12"
    client.put(f"/users/{ana['id']}", json=body | {"request_id": request_id})

    assert cashier.get("/reports/daily").status_code == 200


def test_password_is_not_stored_or_logged(
    client: TestClient, engine: Engine, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("DEBUG")
    create_user(client, "bia", password="segredo-da-bia")
    login(client, "bia", "segredo-da-bia")

    with engine.connect() as connection:
        rows = [
            str(row)
            for table in ("users", "processed_requests", "user_sessions", "login_attempts")
            for row in connection.execute(text(f"SELECT * FROM {table}"))
        ]
    assert "$argon2id$" in str(rows)
    assert "segredo-da-bia" not in str(rows)
    assert "segredo-da-bia" not in caplog.text
