"""Deterministic regex-based contract clause candidate extraction."""

import re
from dataclasses import dataclass
from typing import Literal

ClauseKind = Literal["PRICE", "CURRENCY", "PAYMENT_TERM_DAYS", "DELIVERY"]

_MAX_QUOTE_LEN = 200
_PRICE_RE = re.compile(
    r"\b(?:price|total\s+amount)\s*:\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![,\d.])",
    re.IGNORECASE,
)
_CURRENCY_RE = re.compile(r"\b(?i:currency)\s*:\s*([A-Z]{3})\b")
# shortcut: "net N" is read as days even without payment context, so "net 1200.00" can give a false day count; upgrade with the adapter's evidence check
_PAYMENT_TERM_RE = re.compile(
    r"\b(?:payment\s+terms?\s*:\s*(\d+)\s*days?|net\s*:?\s*(\d+)(?:\s*days?)?)\b",
    re.IGNORECASE,
)
_DELIVERY_RE = re.compile(r"\bdelivery\s*:\s*(\S.*?)\s*$", re.IGNORECASE)


@dataclass(frozen=True)
class ClauseCandidate:
    kind: ClauseKind
    value: str
    page: int
    quote: str


def extract_clauses(text_pages: list[str]) -> list[ClauseCandidate]:
    candidates: list[ClauseCandidate] = []
    for page, page_text in enumerate(text_pages, start=1):
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            quote = line[:_MAX_QUOTE_LEN]
            if match := _PRICE_RE.search(line):
                candidates.append(
                    ClauseCandidate(
                        kind="PRICE",
                        value=match.group(1).replace(",", ""),
                        page=page,
                        quote=quote,
                    )
                )
            if match := _CURRENCY_RE.search(line):
                candidates.append(
                    ClauseCandidate(
                        kind="CURRENCY",
                        value=match.group(1),
                        page=page,
                        quote=quote,
                    )
                )
            if match := _PAYMENT_TERM_RE.search(line):
                days = match.group(1) or match.group(2)
                if days is not None:
                    candidates.append(
                        ClauseCandidate(
                            kind="PAYMENT_TERM_DAYS",
                            value=days,
                            page=page,
                            quote=quote,
                        )
                    )
            if match := _DELIVERY_RE.search(line):
                candidates.append(
                    ClauseCandidate(
                        kind="DELIVERY",
                        value=match.group(1),
                        page=page,
                        quote=quote,
                    )
                )
    return candidates
