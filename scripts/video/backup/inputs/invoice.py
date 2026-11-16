"""Invoice totals for the billing service."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass
class Line:
    sku: str
    quantity: int
    amount: Decimal  # total amount charged for the line


def unit_price(line: Line) -> Decimal:
    """Price of one unit, shown on the invoice."""
    return (line.amount / line.quantity).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def apply_discount(total: Decimal, percent: Decimal) -> Decimal:
    return (total * (Decimal(100) - percent) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def invoice_lines(lines: list[Line]) -> list[dict]:
    rows = []
    for line in lines:
        rows.append({
            "sku": line.sku,
            "quantity": line.quantity,
            "unit_price": str(unit_price(line)),
            "amount": str(line.amount),
        })
    return rows


def invoice_total(lines: list[Line], discount_percent: Decimal = Decimal(0)) -> Decimal:
    total = sum((line.amount for line in lines), Decimal(0))
    return apply_discount(total, discount_percent)
