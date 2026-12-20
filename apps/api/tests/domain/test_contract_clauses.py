from payproof.extraction.contract_clauses import ClauseCandidate, extract_clauses


def test_extract_price_clause() -> None:
    result = extract_clauses(["price: 1234.50\n", "total amount: 1,200.00"])
    assert result == [
        ClauseCandidate(kind="PRICE", value="1234.50", page=1, quote="price: 1234.50"),
        ClauseCandidate(kind="PRICE", value="1200.00", page=2, quote="total amount: 1,200.00"),
    ]


def test_extract_currency_clause() -> None:
    result = extract_clauses(["currency: AZN"])
    assert result == [
        ClauseCandidate(kind="CURRENCY", value="AZN", page=1, quote="currency: AZN"),
    ]


def test_extract_payment_term_days_clause() -> None:
    result = extract_clauses(["payment terms: 30 days\nnet 45"])
    assert result == [
        ClauseCandidate(
            kind="PAYMENT_TERM_DAYS",
            value="30",
            page=1,
            quote="payment terms: 30 days",
        ),
        ClauseCandidate(kind="PAYMENT_TERM_DAYS", value="45", page=1, quote="net 45"),
    ]


def test_extract_delivery_clause() -> None:
    long_place = "EXW Baku " + ("Warehouse " * 25)
    line = f"delivery: {long_place}".strip()
    result = extract_clauses(["", line])
    assert result == [
        ClauseCandidate(kind="DELIVERY", value=long_place.strip(), page=2, quote=line[:200]),
    ]


def test_unrelated_line_returns_empty() -> None:
    assert extract_clauses(["General provisions and governing law apply."]) == []
