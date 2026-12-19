"""Identifiers an intake file names (B-39b): invoice number, PO number, date and VÖENs, read
deterministically from the file name and text layer. They support grouping and customer
proposals only — the package's own extraction still reads the stored document."""

import datetime as dt
import re
from dataclasses import dataclass

from payproof.domain.classification import fold

_START = r"(?<![^\W\d_])"  # not preceded by a letter
_INVOICE_NO = re.compile(r"(?:faktura|invoice)\s*(?:№|no\.?|#)\s*:?\s*([a-z0-9][a-z0-9/-]*)")
_INV = re.compile(rf"{_START}(inv-?\d+)")
_PO = re.compile(rf"{_START}(po-\d{{3,}})")
_DATE = re.compile(r"(?<!\d)(?:(\d{2})\.(\d{2})\.(\d{4})|(\d{4})-(\d{2})-(\d{2}))(?!\d)")
_VOEN = re.compile(r"(?<!\d)(\d{10})(?!\d)")


@dataclass(frozen=True)
class Identifiers:
    invoice_number: str | None
    po_number: str | None
    issued_on: dt.date | None
    voens: tuple[str, ...]


def _date(text: str) -> dt.date | None:
    for m in _DATE.finditer(text):
        d, mo, y = (m.group(1), m.group(2), m.group(3)) if m.group(1) else m.group(6, 5, 4)
        try:
            return dt.date(int(y), int(mo), int(d))
        except ValueError:
            continue
    return None


def identifiers(name: str, text: str | None) -> Identifiers:
    both = fold(f"{name}\n{text or ''}")
    inv = _INVOICE_NO.search(fold(text or "")) or _INV.search(both)
    po = _PO.search(both)
    return Identifiers(
        invoice_number=inv.group(1).upper() if inv else None,
        po_number=po.group(1).upper() if po else None,
        issued_on=_date(text or ""),
        voens=tuple(dict.fromkeys(_VOEN.findall(text or ""))),
    )
