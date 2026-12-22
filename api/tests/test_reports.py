from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from actions import create_product, open_cash, sell
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


def move_sale(engine: Engine, sale_id: int, created_at: str) -> None:
    """Muda a hora da venda por fora da API, para testar os limites do dia."""
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE sales SET created_at = :created_at WHERE id = :id"),
            {"created_at": created_at, "id": sale_id},
        )


def test_report_adds_up_the_day(client: TestClient) -> None:
    coffee = create_product(client, "CAFE", price_cents=1000, stock=100)
    cake = create_product(client, "BOLO", price_cents=2500, stock=100)
    first = open_cash(client).json()["id"]
    second = open_cash(client, register_number=2).json()["id"]
    # Dois pagamentos e troco na mesma venda: total, troco e itens contam uma vez só.
    sell(client, first, {coffee: 2, cake: 1}, 4500, [("SIMULATED_CARD", 2000), ("CASH", 3000)])
    sell(client, second, {coffee: 1}, 1000, [("SIMULATED_PIX", 1000)])

    response = client.get("/reports/daily")

    assert response.status_code == 200
    report = response.json()
    # As horas têm teste próprio: aqui dependeriam da hora em que o teste roda.
    assert sum(hour["total_cents"] for hour in report.pop("hours")) == 5500
    assert report == {
        "date": datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat(),
        "sales_count": 2,
        "total_cents": 5500,
        "cash_sales_cents": 2500,
        "simulated_card_sales_cents": 2000,
        "simulated_pix_sales_cents": 1000,
        "top_products": [
            {
                "product_id": coffee,
                "product_name": "Produto CAFE",
                "quantity": 3,
                "total_cents": 3000,
            },
            {
                "product_id": cake,
                "product_name": "Produto BOLO",
                "quantity": 1,
                "total_cents": 2500,
            },
        ],
    }


@pytest.mark.parametrize(
    ("created_at", "day"),
    [
        ("2026-03-10 02:59:59.999+00", "2026-03-09"),  # 23:59 em São Paulo
        ("2026-03-10 03:00:00+00", "2026-03-10"),  # meia-noite em São Paulo
    ],
)
def test_day_follows_the_store_timezone(
    client: TestClient, engine: Engine, created_at: str, day: str
) -> None:
    product_id = create_product(client)
    sale = sell(client, open_cash(client).json()["id"], {product_id: 1}, 650).json()
    move_sale(engine, sale["id"], created_at)

    counts = {
        date: client.get("/reports/daily", params={"date": date}).json()["sales_count"]
        for date in ("2026-03-09", "2026-03-10")
    }

    assert counts == {"2026-03-09": 0, "2026-03-10": 0} | {day: 1}


def test_hours_follow_the_store_timezone(client: TestClient, engine: Engine) -> None:
    product_id = create_product(client)
    cash_id = open_cash(client).json()["id"]
    for created_at, quantity in [
        ("2026-03-10 13:59:59+00", 1),
        ("2026-03-10 13:00:00+00", 2),
        ("2026-03-11 01:30:00+00", 1),
    ]:
        sale = sell(client, cash_id, {product_id: quantity}, 650 * quantity).json()
        move_sale(engine, sale["id"], created_at)

    report = client.get("/reports/daily", params={"date": "2026-03-10"}).json()

    assert report["hours"] == [
        {"hour": 10, "sales_count": 2, "total_cents": 1950},
        {"hour": 22, "sales_count": 1, "total_cents": 650},
    ]


def test_day_without_sales(client: TestClient) -> None:
    report = client.get("/reports/daily", params={"date": "2026-01-01"}).json()

    assert report["date"] == "2026-01-01"
    assert report["sales_count"] == 0
    assert report["total_cents"] == 0
    assert report["cash_sales_cents"] == 0
    assert report["hours"] == []
    assert report["top_products"] == []


@pytest.mark.parametrize("day", ["ontem", "2026-02-30", "9999-12-31", "0001-01-01"])
def test_invalid_date(client: TestClient, day: str) -> None:
    response = client.get("/reports/daily", params={"date": day})

    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
