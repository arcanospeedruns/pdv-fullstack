import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from actions import close_cash, create_product, get_cash, open_cash, sell, stock_of
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def cash_id(client: TestClient) -> int:
    created: int = open_cash(client).json()["id"]
    return created


def update_product(client: TestClient, product_id: int, **changes: object) -> None:
    product = client.get(f"/products/{product_id}").json()
    body = {key: product[key] for key in ("code", "name", "price_cents", "active")}
    body |= {"request_id": str(uuid4()), "expected_version": product["version"]}
    assert client.put(f"/products/{product_id}", json=body | changes).status_code == 200


def assert_nothing_was_saved(client: TestClient, cash_id: int, product_id: int) -> None:
    assert client.get("/sales").json()["total"] == 0
    assert stock_of(client, product_id) == 10
    assert get_cash(client, cash_id)["version"] == 1


def wait_for_blocked_query(engine: Engine) -> None:
    """Espera até outra conexão ficar parada numa trava, para o teste não depender de sorte."""
    blocked = text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'")
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        with engine.connect() as connection:
            if connection.scalar(blocked):
                return
        time.sleep(0.02)
    raise AssertionError("nenhuma consulta ficou esperando a trava")


def test_sale_with_change(client: TestClient, cash_id: int) -> None:
    coffee = create_product(client, "CAFE", price_cents=650)
    juice = create_product(client, "SUCO", price_cents=900)

    response = sell(client, cash_id, {juice: 1, coffee: 2}, 2200, [("CASH", 5000)])

    assert response.status_code == 201
    sale = response.json()
    assert sale["total_cents"] == 2200
    assert sale["change_cents"] == 2800
    assert sale["payments"] == [{"method": "CASH", "amount_cents": 5000}]
    assert sale["items"] == [
        {
            "product_id": juice,
            "product_name": "Produto SUCO",
            "unit_price_cents": 900,
            "quantity": 1,
            "total_cents": 900,
        },
        {
            "product_id": coffee,
            "product_name": "Produto CAFE",
            "unit_price_cents": 650,
            "quantity": 2,
            "total_cents": 1300,
        },
    ]
    assert client.get(f"/sales/{sale['id']}").json() == sale
    assert stock_of(client, coffee) == 8
    movement = client.get(f"/products/{coffee}/stock-movements").json()["items"][0]
    assert (movement["quantity_change"], movement["sale_id"]) == (-2, sale["id"])


def test_split_payment(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client, price_cents=1000)

    response = sell(
        client,
        cash_id,
        {product_id: 3},
        3000,
        [("SIMULATED_CARD", 1000), ("SIMULATED_PIX", 1000), ("CASH", 2000)],
    )

    assert response.status_code == 201
    assert response.json()["change_cents"] == 1000


@pytest.mark.parametrize(
    ("payments", "code"),
    [
        ([("CASH", 649)], "PAYMENT_INSUFFICIENT"),
        ([("SIMULATED_CARD", 651)], "CHANGE_EXCEEDS_CASH"),
        ([("SIMULATED_PIX", 700), ("CASH", 10)], "CHANGE_EXCEEDS_CASH"),
    ],
)
def test_wrong_payment(
    client: TestClient, cash_id: int, payments: list[tuple[str, int]], code: str
) -> None:
    product_id = create_product(client)

    response = sell(client, cash_id, {product_id: 1}, 650, payments)

    assert response.status_code == 422
    assert response.json()["code"] == code
    assert_nothing_was_saved(client, cash_id, product_id)


def test_price_changed_before_sale(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    update_product(client, product_id, price_cents=700)

    response = sell(client, cash_id, {product_id: 1}, 650, [("CASH", 1000)])

    assert response.status_code == 409
    assert response.json()["code"] == "SALE_TOTAL_CHANGED"
    assert_nothing_was_saved(client, cash_id, product_id)


def test_old_sale_keeps_name_and_price(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    sale = sell(client, cash_id, {product_id: 1}, 650).json()

    update_product(client, product_id, name="Outro nome", price_cents=999)

    assert client.get(f"/sales/{sale['id']}").json() == sale


def test_one_item_without_stock_cancels_everything(client: TestClient, cash_id: int) -> None:
    available = create_product(client, "A", price_cents=100)
    missing = create_product(client, "B", price_cents=100, stock=1)

    response = sell(client, cash_id, {available: 1, missing: 2}, 300)

    assert response.status_code == 409
    assert response.json()["code"] == "INSUFFICIENT_STOCK"
    assert "Produto B" in response.json()["message"]
    assert_nothing_was_saved(client, cash_id, available)


def test_inactive_and_missing_product(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    update_product(client, product_id, active=False)

    assert sell(client, cash_id, {product_id: 1}, 650).json()["code"] == "PRODUCT_INACTIVE"
    assert sell(client, cash_id, {999: 1}, 650).json()["code"] == "PRODUCT_NOT_FOUND"


def test_sale_needs_open_cash(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    close_cash(client, get_cash(client, cash_id))

    closed = sell(client, cash_id, {product_id: 1}, 650)
    missing = sell(client, 999, {product_id: 1}, 650)

    assert closed.status_code == 409
    assert closed.json()["code"] == "CASH_SESSION_CLOSED"
    assert missing.status_code == 404
    assert missing.json()["code"] == "CASH_SESSION_NOT_FOUND"


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"items": []}, "items"),
        ({"items": [{"product_id": 1, "quantity": 0}]}, "items.0.quantity"),
        ({"items": [{"product_id": 1, "quantity": 1}] * 2}, "items"),
        ({"items": [{"product_id": 1, "quantity": 1, "price": 1}]}, "items.0.price"),
        ({"payments": []}, "payments"),
        ({"payments": [{"method": "CARD", "amount_cents": 650}]}, "payments.0.method"),
        ({"payments": [{"method": "CASH", "amount_cents": 6.5}]}, "payments.0.amount_cents"),
    ],
)
def test_invalid_sale(
    client: TestClient, cash_id: int, changes: dict[str, object], field: str
) -> None:
    body = {
        "request_id": str(uuid4()),
        "cash_session_id": cash_id,
        "expected_total_cents": 650,
        "items": [{"product_id": 1, "quantity": 1}],
        "payments": [{"method": "CASH", "amount_cents": 650}],
    }

    response = client.post("/sales", json=body | changes)

    assert response.status_code == 422
    assert response.json()["message"] == f"Campos inválidos: body.{field}."


def test_missing_sale(client: TestClient) -> None:
    response = client.get("/sales/999")

    assert response.status_code == 404
    assert response.json()["code"] == "SALE_NOT_FOUND"


def test_list_sales_of_one_cash(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    other_cash = open_cash(client, register_number=2).json()["id"]
    first = sell(client, cash_id, {product_id: 1}, 650).json()
    second = sell(client, cash_id, {product_id: 2}, 1300).json()
    sell(client, other_cash, {product_id: 1}, 650)

    page = client.get("/sales", params={"cash_session_id": cash_id}).json()

    assert page == {"items": [second, first], "total": 2}
    assert client.get("/sales").json()["total"] == 3


def test_simultaneous_repeats_sell_once(client: TestClient, cash_id: int) -> None:
    product_id = create_product(client)
    request_id = str(uuid4())

    with ThreadPoolExecutor(max_workers=5) as pool:
        responses = list(
            pool.map(
                lambda _: sell(client, cash_id, {product_id: 1}, 650, request_id=request_id),
                range(5),
            )
        )

    assert {response.status_code for response in responses} == {201}
    assert len({response.json()["id"] for response in responses}) == 1
    assert stock_of(client, product_id) == 9


def test_two_registers_never_oversell(client: TestClient, cash_id: int) -> None:
    other_cash = open_cash(client, register_number=2).json()["id"]
    product_id = create_product(client, stock=5)

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(
            pool.map(
                lambda cash: sell(client, cash, {product_id: 1}, 650), [cash_id, other_cash] * 5
            )
        )

    assert sorted(response.status_code for response in responses) == [201] * 5 + [409] * 5
    assert stock_of(client, product_id) == 0


def test_opposite_item_order_does_not_deadlock(client: TestClient, cash_id: int) -> None:
    other_cash = open_cash(client, register_number=2).json()["id"]
    a = create_product(client, "A", price_cents=100, stock=100)
    b = create_product(client, "B", price_cents=100, stock=100)
    carts = [(cash_id, {a: 1, b: 1}), (other_cash, {b: 1, a: 1})] * 20

    with ThreadPoolExecutor(max_workers=8) as pool:
        responses = list(pool.map(lambda cart: sell(client, cart[0], cart[1], 200), carts))

    assert {response.status_code for response in responses} == {201}
    assert (stock_of(client, a), stock_of(client, b)) == (60, 60)


def test_sale_waits_for_closing_in_progress(
    client: TestClient, cash_id: int, engine: Engine
) -> None:
    """Venda no meio do fechamento espera e é recusada, em vez de ficar fora da conta."""
    product_id = create_product(client)

    with ThreadPoolExecutor(max_workers=1) as pool:
        with engine.begin() as closing:
            closing.execute(text("SELECT id FROM cash_sessions FOR UPDATE"))
            sale = pool.submit(sell, client, cash_id, {product_id: 1}, 650)
            wait_for_blocked_query(engine)
            closing.execute(
                text(
                    "UPDATE cash_sessions SET closed_at = clock_timestamp(),"
                    " expected_cents = 10000, counted_cents = 10000"
                )
            )
        response = sale.result()

    assert response.status_code == 409
    assert response.json()["code"] == "CASH_SESSION_CLOSED"
    assert_nothing_was_saved(client, cash_id, product_id)


def test_database_refuses_wrong_item_total(
    client: TestClient, cash_id: int, engine: Engine
) -> None:
    sell(client, cash_id, {create_product(client): 1}, 650)

    with (
        pytest.raises(IntegrityError, match="total_matches_quantity"),
        engine.begin() as connection,
    ):
        connection.execute(text("UPDATE sale_items SET total_cents = 1"))
