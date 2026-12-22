from typing import Any
from zoneinfo import ZoneInfo

from pdv_receipts.events import SaleFinished
from pdv_receipts.receipt import WIDTH, format_money, render_receipt

SAO_PAULO = ZoneInfo("America/Sao_Paulo")


def test_receipt_of_the_contract_event(event: dict[str, Any]) -> None:
    text = render_receipt(SaleFinished.model_validate(event), SAO_PAULO)

    assert text.splitlines() == [
        "             PDV FULL STACK",
        "            RECIBO SIMULADO",
        "         NÃO É DOCUMENTO FISCAL",
        "----------------------------------------",
        "Venda 1                          Caixa 1",
        "22/12/2026 09:00",
        "----------------------------------------",
        "Produto CAFE",
        "  2 x R$ 6,50                   R$ 13,00",
        "Produto SUCO",
        "  1 x R$ 12,00                  R$ 12,00",
        "----------------------------------------",
        "TOTAL                           R$ 25,00",
        "Cartão (simulado)               R$ 12,00",
        "Dinheiro                        R$ 20,00",
        "Troco                            R$ 7,00",
    ]


def test_long_name_wraps_inside_the_width(event: dict[str, Any]) -> None:
    event["items"][0]["product_name"] = "Pão de queijo recheado " * 5

    text = render_receipt(SaleFinished.model_validate(event), SAO_PAULO)

    assert max(len(line) for line in text.splitlines()) == WIDTH


def test_new_field_in_the_event_is_ignored(event: dict[str, Any]) -> None:
    SaleFinished.model_validate(event | {"campo_novo": 1})


def test_format_money() -> None:
    assert format_money(5) == "R$ 0,05"
    assert format_money(123_456_789) == "R$ 1.234.567,89"
