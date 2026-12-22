from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def product_id(client: TestClient) -> int:
    body = {"request_id": str(uuid4()), "code": "CAFE", "name": "Café", "price_cents": 650}
    created: int = client.post("/products", json=body).json()["id"]
    return created


def move(client: TestClient, product_id: int, quantity: object, **changes: object) -> Response:
    body = {"request_id": str(uuid4()), "quantity_change": quantity, "reason": "Teste"}
    return client.post(f"/products/{product_id}/stock-movements", json=body | changes)


def stock_of(client: TestClient, product_id: int) -> int:
    stock: int = client.get(f"/products/{product_id}").json()["stock_quantity"]
    return stock


def history_of(client: TestClient, product_id: int) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = client.get(f"/products/{product_id}/stock-movements").json()[
        "items"
    ]
    return items


def test_balance_and_history_agree(client: TestClient, product_id: int) -> None:
    assert move(client, product_id, 10, reason="Compra").status_code == 201
    response = move(client, product_id, -3, reason="Quebra")

    assert response.status_code == 201
    assert response.json()["stock_after"] == 7
    assert stock_of(client, product_id) == 7
    history = history_of(client, product_id)
    assert [(item["quantity_change"], item["reason"]) for item in history] == [
        (-3, "Quebra"),
        (10, "Compra"),
    ]
    assert history[0] == response.json()


def test_stock_never_goes_negative(client: TestClient, product_id: int) -> None:
    move(client, product_id, 2)

    response = move(client, product_id, -3)

    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_STOCK"
    assert stock_of(client, product_id) == 2
    assert len(history_of(client, product_id)) == 1


def test_database_refuses_negative_stock_without_the_api(
    client: TestClient, product_id: int, engine: Engine
) -> None:
    with pytest.raises(IntegrityError, match="stock_not_negative"), engine.begin() as connection:
        connection.execute(text("UPDATE products SET stock_quantity = -1"))


@pytest.mark.parametrize("quantity", [0, 1.5, "10", 1_000_001])
def test_invalid_quantity(client: TestClient, product_id: int, quantity: object) -> None:
    response = move(client, product_id, quantity)

    assert response.status_code == 422
    assert response.json()["message"] == "Campos inválidos: body.quantity_change."


def test_reason_is_required(client: TestClient, product_id: int) -> None:
    assert move(client, product_id, 1, reason="  ").status_code == 422


def test_missing_product(client: TestClient) -> None:
    assert move(client, 999, 1).status_code == 404
    assert client.get("/products/999/stock-movements").status_code == 404


def test_same_request_id_on_another_product(client: TestClient, product_id: int) -> None:
    body = {"request_id": str(uuid4()), "code": "CHA", "name": "Chá", "price_cents": 500}
    other_id = client.post("/products", json=body).json()["id"]
    request_id = str(uuid4())
    move(client, product_id, 5, request_id=request_id)

    response = move(client, other_id, 5, request_id=request_id)

    assert response.status_code == 409
    assert response.json()["code"] == "REQUEST_ID_REUSED"


def test_stock_movement_does_not_change_version(client: TestClient, product_id: int) -> None:
    move(client, product_id, 5)

    assert client.get(f"/products/{product_id}").json()["version"] == 1


def test_simultaneous_withdrawals_never_oversell(client: TestClient, product_id: int) -> None:
    move(client, product_id, 5)

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(lambda _: move(client, product_id, -1), range(10)))

    assert sorted(response.status_code for response in responses) == [201] * 5 + [409] * 5
    assert stock_of(client, product_id) == 0
    assert sum(item["quantity_change"] for item in history_of(client, product_id)) == 0


def test_simultaneous_repeats_move_stock_once(client: TestClient, product_id: int) -> None:
    request_id = str(uuid4())

    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(
            pool.map(lambda _: move(client, product_id, 5, request_id=request_id), range(5))
        )

    assert {response.status_code for response in responses} == {201}
    assert len({response.json()["id"] for response in responses}) == 1
    assert stock_of(client, product_id) == 5


def test_repeat_of_request_saved_before_sale_id_existed(
    client: TestClient, product_id: int, engine: Engine
) -> None:
    request_id = str(uuid4())
    first = move(client, product_id, 5, request_id=request_id)
    with engine.begin() as connection:
        connection.execute(text("UPDATE processed_requests SET response = response - 'sale_id'"))

    repeated = move(client, product_id, 5, request_id=request_id)

    assert repeated.status_code == 201
    assert repeated.json() == first.json()
