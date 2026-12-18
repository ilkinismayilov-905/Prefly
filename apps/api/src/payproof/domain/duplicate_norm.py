"""Pure normalisers for duplicate identity (B-35a): invoice number, VÖEN, currency, amount.

The raw value is never discarded by callers; these only build comparison keys.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_SEPARATORS = re.compile(r"[\s\-/._#]+")
_LABEL = re.compile(r"^(?:№|(?:no|n)(?=[\s\-/._#:]*[0-9]))[\s\-/._#:]*")
_RUNS = re.compile(r"[0-9]+|[^\W\d_]+|.", re.UNICODE)


def _cls(run: str) -> str:
    if run[0] in "0123456789":
        return "d"
    return "a" if run[0].isalpha() else "o"


def normalize_number(raw: str | None) -> str | None:
    """Comparison key for a document number; the caller keeps the raw value.

    Rules, in order (false-positive risk in brackets):
    1. strip + casefold ("INV" == "inv") [low: case is never meaningful in invoice numbers].
    2. a leading label is dropped: "№" always; "no"/"n" only when followed (after optional
       separators or ":") by a digit — "No. 12", "N12" -> "12", but "NOV-12" keeps "nov"
       [medium: a real series "N" + digits collides with the plain number].
    3. whitespace and - / . _ # are separators; other symbols ("+", ",") are kept literally
       [none: they only prevent matches].
    4. a separator between two runs of the same class (digit|digit, letter|letter) becomes
       "|", so "1-22" != "12-2"; between letter and digit it is dropped, so
       "INV-001" == "INV001" [low].
    5. leading zeros of each digit run are dropped ("00123" -> "123", "000" -> "0")
       [medium: "INV-01" == "INV-1"].
    Empty after normalisation -> None (never matches).
    """
    if raw is None:
        return None
    text = _LABEL.sub("", raw.strip().casefold())
    out: list[str] = []
    prev = ""
    for token in _SEPARATORS.split(text):
        if not token:
            continue
        runs = _RUNS.findall(token)
        if prev and prev == _cls(runs[0]) and prev != "o":
            out.append("|")
        for run in runs:
            out.append((run.lstrip("0") or "0") if _cls(run) == "d" else run)
        prev = _cls(runs[-1])
    return "".join(out) or None


def normalize_voen(raw: str | None) -> str | None:
    """Digits only; a VÖEN is exactly 10 digits, anything else -> None (never matches)."""
    if raw is None:
        return None
    digits = "".join(ch for ch in raw if ch in "0123456789")
    return digits if len(digits) == 10 else None


def normalize_currency(raw: str | None) -> str | None:
    """Upper-case ISO-4217 alpha code (3 ASCII letters), else None."""
    if raw is None:
        return None
    code = raw.strip().upper()
    return code if re.fullmatch(r"[A-Z]{3}", code) else None


def amount_key(value: Decimal | None) -> Decimal | None:
    if value is None or not value.is_finite():
        return None
    try:
        return value.quantize(Decimal("0.01"), ROUND_HALF_UP)
    except InvalidOperation:
        return None
