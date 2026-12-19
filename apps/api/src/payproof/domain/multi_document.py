"""Several orders and delivery notes of one package as the one order / one delivery note the
rules read (S-37, B-37c ③). Pure: no I/O. A single-order package with one note comes
back unchanged.

Merging is conservative, so a disagreement can only turn a rule UNKNOWN or FAIL, never PASS:
- buyer: the first one other than the invoice's (R-003 names it), else the invoice's;
- currency: mixed orders keep only those in a currency other than the invoice's (R-004
  stops with UNKNOWN, price and quantity rules cascade);
- a product on several orders adds its quantities; differing units or prices leave the unit
  unread, so R-004 is UNKNOWN until a person resolves the split;
- a note that cites any linked order counts as citing the primary one; an unread PO, buyer
  or quantity on any note stays unread on the merged note.
"""

import uuid
from collections.abc import Sequence
from decimal import Decimal

from payproof.domain.enums import Currency
from payproof.domain.snapshot import Delivery, DeliveryLine, Order, OrderLine


def _buyer(ids: Sequence[uuid.UUID], invoice_buyer: uuid.UUID) -> uuid.UUID:
    return next((i for i in ids if i != invoice_buyer), invoice_buyer)


def merge_orders(
    orders: Sequence[Order], invoice_currency: Currency, invoice_buyer: uuid.UUID
) -> Order | None:
    if len(orders) <= 1:
        return orders[0] if orders else None
    currency = orders[0].currency
    if len({o.currency for o in orders}) > 1:
        currency = next(o.currency for o in orders if o.currency != invoice_currency)
    kept = [o for o in orders if o.currency == currency]
    by_code: dict[str, list[OrderLine]] = {}
    for o in kept:
        for line in o.lines:
            by_code.setdefault(line.code, []).append(line)
    lines = []
    for code, same in by_code.items():
        agree = len({li.unit for li in same}) == 1 and len({li.unit_price for li in same}) == 1
        qty = sum((li.qty for li in same), Decimal(0))
        lines.append(OrderLine(code, qty, same[0].unit if agree else None, same[0].unit_price))
    buyer = _buyer([o.customer_id for o in kept], invoice_buyer)
    return Order(orders[0].po, buyer, currency, tuple(lines))


def merge_deliveries(
    notes: Sequence[Delivery], order_pos: Sequence[str], invoice_buyer: uuid.UUID
) -> Delivery | None:
    """`order_pos`: PO numbers of the linked orders, the primary first."""
    if not notes:
        return None
    primary = order_pos[0] if order_pos else None
    refs = [n.po_ref for n in notes]
    po_ref: str | None = None
    if all(r is not None for r in refs):
        po_ref = next((r for r in refs if r not in order_pos), primary)
    buyers = [n.customer_id for n in notes]
    buyer = None if None in buyers else _buyer([b for b in buyers if b], invoice_buyer)
    qty: dict[str, Decimal | None] = {}
    for n in notes:
        for line in n.lines:
            known = qty.get(line.code, Decimal(0))
            qty[line.code] = None if known is None or line.qty is None else known + line.qty
    signed = [n.signed for n in notes]
    merged_signed = False if False in signed else (None if None in signed else True)
    numbers = [n.no for n in notes if n.no]
    return Delivery(
        ", ".join(numbers) or None,
        po_ref,
        buyer,
        tuple(DeliveryLine(code, q) for code, q in qty.items()),
        merged_signed,
    )
