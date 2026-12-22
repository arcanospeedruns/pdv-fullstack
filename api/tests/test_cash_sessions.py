from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from actions import close_cash, create_product, get_cash, open_cash, sell
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError


def test_open_cash(client: TestClient) -> None:
    response = open_cash(client)

    assert response.status_code == 201
    cash_session = response.json()
    assert cash_session["opening_cents"] == 10000
    assert cash_session["expected_cents"] == 10000
    assert cash_session["sales_count"] == 0
    assert cash_session["counted_cents"] is None
    assert cash_session["difference_cents"] is None
    assert cash_session["closed_at"] is None
    assert get_cash(client, cash_session["id"]) == cash_session


def test_register_opens_once_until_closed(client: TestClient) -> None:
    first = open_cash(client).json()

    again = open_cash(client)
    other_register = open_cash(client, register_number=2)
    close_cash(client, first)
    after_closing = open_cash(client)

    assert again.status_code == 409
    assert again.json()["code"] == "CASH_SESSION_ALREADY_OPEN"
    assert other_register.status_code == 201
    assert after_closing.status_code == 201


def test_simultaneous_openings_open_one(client: TestClient) -> None:
    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(pool.map(lambda _: open_cash(client), range(5)))

    assert sorted(response.status_code for response in responses) == [201] + [409] * 4


def test_summary_and_closing(client: TestClient) -> None:
    product_id = create_product(client, price_cents=1000, stock=100)
    cash_id = open_cash(client).json()["id"]
    sell(client, cash_id, {product_id: 1}, 1000, [("CASH", 5000)])
    # Dois pagamentos e troco na mesma venda: o troco só pode contar uma vez.
    sell(client, cash_id, {product_id: 3}, 3000, [("SIMULATED_CARD", 1500), ("CASH", 2000)])
    sell(client, cash_id, {product_id: 2}, 2000, [("SIMULATED_PIX", 2000)])

    summary = get_cash(client, cash_id)
    response = close_cash(client, summary, counted_cents=12300)

    assert summary["sales_count"] == 3
    assert summary["cash_sales_cents"] == 1000 + 1500
    assert summary["simulated_card_sales_cents"] == 1500
    assert summary["simulated_pix_sales_cents"] == 2000
    assert summary["expected_cents"] == 12500
    assert response.status_code == 200
    closed = response.json()
    assert closed["expected_cents"] == 12500
    assert closed["counted_cents"] == 12300
    assert closed["difference_cents"] == -200
    assert closed["closed_at"] is not None
    assert get_cash(client, cash_id) == closed


def test_sale_after_summary_blocks_closing(client: TestClient) -> None:
    product_id = create_product(client)
    summary = open_cash(client).json()
    sell(client, summary["id"], {product_id: 1}, 650)

    response = close_cash(client, summary)

    assert response.status_code == 409
    assert response.json()["code"] == "VERSION_CONFLICT"
    assert get_cash(client, summary["id"])["closed_at"] is None


def test_close_twice(client: TestClient) -> None:
    cash_session = open_cash(client).json()
    request_id = str(uuid4())
    closed = close_cash(client, cash_session, request_id=request_id)

    repeated = close_cash(client, cash_session, request_id=request_id)
    another = close_cash(client, closed.json())

    assert repeated.status_code == 200
    assert repeated.json() == closed.json()
    assert another.status_code == 409
    assert another.json()["code"] == "CASH_SESSION_CLOSED"


def test_missing_cash_session(client: TestClient) -> None:
    missing = open_cash(client).json() | {"id": 999}

    assert client.get("/cash-sessions/999").json()["code"] == "CASH_SESSION_NOT_FOUND"
    assert close_cash(client, missing).status_code == 404


@pytest.mark.parametrize(
    "changes", [{"opening_cents": -1}, {"opening_cents": 10.5}, {"register_number": 0}]
)
def test_invalid_opening(client: TestClient, changes: dict[str, object]) -> None:
    response = open_cash(client, **changes)

    assert response.status_code == 422
    assert response.json()["message"] == f"Campos inválidos: body.{next(iter(changes))}."


def test_list_finds_open_cash(client: TestClient) -> None:
    close_cash(client, open_cash(client).json())
    current = open_cash(client).json()
    open_cash(client, register_number=2)

    found = client.get("/cash-sessions", params={"register_number": 1, "open_only": True}).json()

    assert found == {"items": [current], "total": 1}
    assert client.get("/cash-sessions").json()["total"] == 3


def test_list_does_not_mix_summaries(client: TestClient) -> None:
    product_id = create_product(client)
    first = open_cash(client).json()["id"]
    second = open_cash(client, register_number=2).json()["id"]
    sell(client, first, {product_id: 1}, 650)
    sell(client, second, {product_id: 2}, 1300)

    items = client.get("/cash-sessions").json()["items"]

    assert [(item["id"], item["cash_sales_cents"]) for item in items] == [
        (second, 1300),
        (first, 650),
    ]


def test_database_refuses_incomplete_closing(client: TestClient, engine: Engine) -> None:
    open_cash(client)

    with pytest.raises(IntegrityError, match="closed_complete"), engine.begin() as connection:
        connection.execute(text("UPDATE cash_sessions SET closed_at = clock_timestamp()"))
