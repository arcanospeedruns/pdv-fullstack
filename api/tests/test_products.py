from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response

from pdv_api.auth import SESSION_COOKIE


def create(client: TestClient, **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "code": "7891000100103",
        "name": "Café espresso",
        "price_cents": 650,
    }
    return client.post("/products", json=body | changes)


def update(client: TestClient, product: dict[str, Any], **changes: object) -> Response:
    body = {
        "request_id": str(uuid4()),
        "expected_version": product["version"],
        "code": product["code"],
        "name": product["name"],
        "price_cents": product["price_cents"],
        "active": product["active"],
    }
    return client.put(f"/products/{product['id']}", json=body | changes)


def test_create_and_read_product(client: TestClient) -> None:
    created = create(client, name="  Café espresso ")

    assert created.status_code == 201
    product = created.json()
    assert product["name"] == "Café espresso"
    assert product["price_cents"] == 650
    assert product["active"] is True
    assert product["stock_quantity"] == 0
    assert product["version"] == 1
    assert product["created_at"].endswith("Z")
    assert client.get(f"/products/{product['id']}").json() == product


def test_missing_product(client: TestClient) -> None:
    response = client.get("/products/999")

    assert response.status_code == 404
    assert response.json()["code"] == "PRODUCT_NOT_FOUND"


def test_code_is_unique(client: TestClient) -> None:
    create(client)

    response = create(client, name="Outro")

    assert response.status_code == 409
    assert response.json()["code"] == "PRODUCT_CODE_TAKEN"


@pytest.mark.parametrize(
    "changes",
    [
        {"price_cents": 0},
        {"price_cents": 6.5},
        {"price_cents": "650"},
        {"code": "com espaço"},
        {"name": "   "},
        {"name": "nulo\x00"},
        {"request_id": "não é uuid"},
        {"stock_quantity": 10},
    ],
)
def test_invalid_product_is_rejected(client: TestClient, changes: dict[str, Any]) -> None:
    response = create(client, **changes)

    assert response.status_code == 422
    assert response.json() == {
        "code": "VALIDATION_ERROR",
        "message": f"Campos inválidos: body.{next(iter(changes))}.",
    }
    assert client.get("/products").json()["total"] == 0


def test_repeated_request_creates_one_product(client: TestClient) -> None:
    request_id = str(uuid4())

    first = create(client, request_id=request_id)
    second = create(client, request_id=request_id)

    assert second.status_code == 201
    assert second.json() == first.json()
    assert client.get("/products").json()["total"] == 1


def test_request_id_cannot_be_reused_with_other_data(client: TestClient) -> None:
    request_id = str(uuid4())
    create(client, request_id=request_id)

    response = create(client, request_id=request_id, price_cents=700)

    assert response.status_code == 409
    assert response.json()["code"] == "REQUEST_ID_REUSED"


def test_failed_request_can_be_retried_with_same_id(client: TestClient) -> None:
    request_id = str(uuid4())
    product = create(client).json()
    assert create(client, request_id=request_id, name="Novo").status_code == 409

    update(client, product, code="ANTIGO")

    assert create(client, request_id=request_id, name="Novo").status_code == 201


def test_update_product(client: TestClient) -> None:
    product = create(client).json()

    response = update(client, product, price_cents=700, active=False)

    assert response.status_code == 200
    updated = response.json()
    assert updated["price_cents"] == 700
    assert updated["active"] is False
    assert updated["version"] == 2
    assert updated["updated_at"] > product["updated_at"]
    assert client.get(f"/products/{product['id']}").json() == updated


def test_update_with_old_version_does_not_overwrite(client: TestClient) -> None:
    product = create(client).json()
    update(client, product, price_cents=700)

    response = update(client, product, price_cents=800)

    assert response.status_code == 409
    assert response.json()["code"] == "VERSION_CONFLICT"
    assert client.get(f"/products/{product['id']}").json()["price_cents"] == 700


def test_update_to_code_of_another_product(client: TestClient) -> None:
    create(client, code="A")
    product = create(client, code="B").json()

    response = update(client, product, code="A")

    assert response.status_code == 409
    assert response.json()["code"] == "PRODUCT_CODE_TAKEN"


def test_update_missing_product(client: TestClient) -> None:
    product = create(client).json()

    assert update(client, product | {"id": 999}).status_code == 404


def test_search(client: TestClient) -> None:
    create(client, code="CAFE-1", name="Café espresso")
    create(client, code="SUCO-1", name="Suco 100% laranja")
    create(client, code="AGUA-1", name="água")

    def names(**params: str | int) -> list[str]:
        response = client.get("/products", params=params)
        return [item["name"] for item in response.json()["items"]]

    assert names(search="ESPRESSO") == ["Café espresso"]
    assert names(search="suco-1") == ["Suco 100% laranja"]
    assert names(search="%") == ["Suco 100% laranja"]
    assert names(search="nada") == []
    assert len(names()) == 3


def test_list_hides_inactive_and_paginates(client: TestClient) -> None:
    for code in ("A", "B", "C"):
        create(client, code=code, name=f"Produto {code}")
    inactive = create(client, code="D", name="Produto D").json()
    update(client, inactive, active=False)

    page = client.get("/products", params={"limit": 2, "offset": 2}).json()
    everything = client.get("/products", params={"include_inactive": True}).json()

    assert page["total"] == 3
    assert [item["code"] for item in page["items"]] == ["C"]
    assert everything["total"] == 4


def test_database_down(client_without_database: TestClient) -> None:
    client_without_database.cookies.set(SESSION_COOKIE, "qualquer")

    response = client_without_database.get("/products")

    assert response.status_code == 503
    assert response.json()["code"] == "DATABASE_UNAVAILABLE"
