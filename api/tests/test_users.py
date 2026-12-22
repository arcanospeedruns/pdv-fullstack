from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from actions import (
    close_cash,
    create_product,
    create_user,
    get_cash,
    login,
    open_cash,
    sell,
)
from fastapi.testclient import TestClient
from httpx2 import Response


def update(client: TestClient, user: dict[str, Any], **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "expected_version": user["version"],
        "name": user["name"],
        "role": user["role"],
        "active": user["active"],
    }
    return client.put(f"/users/{user['id']}", json=body | changes)


def test_create_and_list(client: TestClient) -> None:
    created = create_user(client, "ana")

    assert created.status_code == 201
    assert "password" not in created.text
    listed = client.get("/users").json()
    assert listed["total"] == 2
    assert [user["username"] for user in listed["items"]] == ["ana", "gerente"]


def test_username_is_unique(client: TestClient) -> None:
    create_user(client, "ana")

    response = create_user(client, "ana")

    assert response.status_code == 409
    assert response.json()["code"] == "USERNAME_TAKEN"


@pytest.mark.parametrize(
    "changes",
    [{"username": "Ana"}, {"username": "a"}, {"password": "curta"}, {"role": "DONO"}],
)
def test_invalid_user(client: TestClient, changes: dict[str, object]) -> None:
    response = create_user(client, "ana", **changes)

    assert response.status_code == 422
    assert response.json()["message"] == f"Campos inválidos: body.{next(iter(changes))}."


def test_new_password_ends_open_sessions(client: TestClient, cashier: TestClient) -> None:
    ana = cashier.get("/auth/me").json()

    renamed = update(client, ana, name="Ana Souza").json()
    still_logged = cashier.get("/auth/me").status_code
    update(client, renamed, new_password="outra-senha")

    assert renamed["name"] == "Ana Souza"
    assert still_logged == 200
    assert cashier.get("/auth/me").status_code == 401
    assert login(cashier, "ana").status_code == 401
    assert login(cashier, "ana", "outra-senha").status_code == 200


def test_update_errors(client: TestClient) -> None:
    ana = create_user(client, "ana").json()
    update(client, ana, name="Ana Souza")

    assert update(client, ana, name="Outra").json()["code"] == "VERSION_CONFLICT"
    assert update(client, ana | {"id": 999}).json()["code"] == "USER_NOT_FOUND"


@pytest.mark.parametrize("changes", [{"active": False}, {"role": "CASHIER"}])
def test_last_manager_stays(client: TestClient, changes: dict[str, object]) -> None:
    manager = client.get("/auth/me").json()

    response = update(client, manager, **changes)

    assert response.status_code == 409
    assert response.json()["code"] == "LAST_MANAGER"


def test_two_managers_cannot_demote_each_other(client: TestClient) -> None:
    managers = [client.get("/auth/me").json(), create_user(client, "bia", role="MANAGER").json()]

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda user: update(client, user, role="CASHIER"), managers))

    # O segundo pode parar na regra ou já na permissão, se deixou de ser gerente antes.
    assert sorted(response.status_code for response in responses)[0] == 200
    assert sorted(response.status_code for response in responses)[1] in {403, 409}


def test_records_who_did_it(client: TestClient, cashier: TestClient) -> None:
    product_id = create_product(client)
    opened = open_cash(cashier).json()
    sale = sell(cashier, opened["id"], {product_id: 1}, 650).json()
    closed = close_cash(client, get_cash(client, opened["id"])).json()

    movements = client.get(f"/products/{product_id}/stock-movements").json()["items"]

    assert (opened["opened_by_name"], opened["closed_by_name"]) == ("Ana", None)
    assert (closed["opened_by_name"], closed["closed_by_name"]) == ("Ana", "Gerente")
    assert sale["created_by_name"] == "Ana"
    assert client.get("/sales").json()["items"] == [sale]
    assert [movement["created_by_name"] for movement in movements] == ["Ana", "Gerente"]
