import textwrap
from zoneinfo import ZoneInfo

from pdv_receipts.events import PaymentMethod, SaleFinished

# Colunas de uma bobina de 58 mm costumam ser 32. Aqui é 40, para ler bem na tela.
WIDTH = 40
LINE = "-" * WIDTH

PAYMENT_LABELS = {
    PaymentMethod.CASH: "Dinheiro",
    PaymentMethod.SIMULATED_CARD: "Cartão (simulado)",
    PaymentMethod.SIMULATED_PIX: "Pix (simulado)",
}


def render_receipt(sale: SaleFinished, timezone: ZoneInfo) -> str:
    """Monta o texto do recibo, em colunas de largura fixa."""
    lines = [
        "PDV FULL STACK".center(WIDTH).rstrip(),
        "RECIBO SIMULADO".center(WIDTH).rstrip(),
        "NÃO É DOCUMENTO FISCAL".center(WIDTH).rstrip(),
        LINE,
        _columns(f"Venda {sale.sale_id}", f"Caixa {sale.register_number}"),
        sale.occurred_at.astimezone(timezone).strftime("%d/%m/%Y %H:%M"),
        LINE,
    ]
    for item in sale.items:
        lines += textwrap.wrap(item.product_name, WIDTH)
        lines.append(
            _columns(
                f"  {item.quantity} x {format_money(item.unit_price_cents)}",
                format_money(item.total_cents),
            )
        )
    lines += [LINE, _columns("TOTAL", format_money(sale.total_cents))]
    lines += [
        _columns(PAYMENT_LABELS[payment.method], format_money(payment.amount_cents))
        for payment in sale.payments
    ]
    lines.append(_columns("Troco", format_money(sale.change_cents)))
    return "\n".join(lines)


def format_money(cents: int) -> str:
    reais = f"{cents // 100:,}".replace(",", ".")
    return f"R$ {reais},{cents % 100:02d}"


def _columns(left: str, right: str) -> str:
    return left + right.rjust(WIDTH - len(left))
