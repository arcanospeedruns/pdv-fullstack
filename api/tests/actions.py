"""Chamadas à API que mais de um arquivo de teste usa."""

from typing import Any
from uuid import uuid4

from fastapi.testclient import TestClient
from httpx2 import Response

# Só para os testes.
PASSWORD = "senha-de-teste"


def create_first_manager(client: TestClient, **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "username": "gerente",
        "name": "Gerente",
        "password": PASSWORD,
    }
    return client.post("/auth/setup", json=body | changes)


def create_user(client: TestClient, username: str, /, **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "username": username,
        "name": username.title(),
        "role": "CASHIER",
        "password": PASSWORD,
    }
    return client.post("/users", json=body | changes)


def login(client: TestClient, username: str, password: str = PASSWORD) -> Response:
    return client.post("/auth/login", json={"username": username, "password": password})


def create_product(
    client: TestClient, code: str = "CAFE", *, price_cents: int = 650, stock: int = 10
) -> int:
    body = {
        "request_id": str(uuid4()),
        "code": code,
        "name": f"Produto {code}",
        "price_cents": price_cents,
    }
    product_id: int = client.post("/products", json=body).json()["id"]
    if stock:
        movement = {"request_id": str(uuid4()), "quantity_change": stock, "reason": "Compra"}
        client.post(f"/products/{product_id}/stock-movements", json=movement)
    return product_id


def stock_of(client: TestClient, product_id: int) -> int:
    stock: int = client.get(f"/products/{product_id}").json()["stock_quantity"]
    return stock


def open_cash(client: TestClient, **changes: object) -> Response:
    body = {"request_id": str(uuid4()), "register_number": 1, "opening_cents": 10000}
    return client.post("/cash-sessions", json=body | changes)


def close_cash(client: TestClient, cash_session: dict[str, Any], **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "expected_version": cash_session["version"],
        "counted_cents": cash_session["expected_cents"],
    }
    return client.post(f"/cash-sessions/{cash_session['id']}/close", json=body | changes)


def get_cash(client: TestClient, cash_session_id: int) -> dict[str, Any]:
    cash_session: dict[str, Any] = client.get(f"/cash-sessions/{cash_session_id}").json()
    return cash_session


def sell(
    client: TestClient,
    cash_session_id: int,
    items: dict[int, int],
    total_cents: int,
    payments: list[tuple[str, int]] | None = None,
    *,
    request_id: str | None = None,
) -> Response:
    """`items` liga produto a quantidade. Sem `payments`, paga o total exato em dinheiro."""
    body = {
        "request_id": request_id or str(uuid4()),
        "cash_session_id": cash_session_id,
        "expected_total_cents": total_cents,
        "items": [{"product_id": key, "quantity": value} for key, value in items.items()],
        "payments": [
            {"method": method, "amount_cents": amount}
            for method, amount in payments or [("CASH", total_cents)]
        ],
    }
    return client.post("/sales", json=body)
