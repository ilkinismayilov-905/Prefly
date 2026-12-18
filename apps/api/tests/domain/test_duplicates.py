import uuid
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from payproof.domain.duplicates import Identity, Match, Reason, classify

CUST = uuid.UUID(int=1)
OTHER_CUST = uuid.UUID(int=2)
PKG_NEW = uuid.UUID(int=100)
PKG_A = uuid.UUID(int=101)
PKG_B = uuid.UUID(int=102)


def ident(**kw: object) -> Identity:
    base = Identity(
        customer_id=CUST,
        seller_voen="1234567890",
        buyer_voen="0987654321",
        number="INV-001",
        issued_on=date(2026, 3, 1),
        total=Decimal("1500.00"),
        currency="AZN",
        sha256="a" * 64,
        package_id=PKG_A,
        version_no=1,
    )
    return replace(base, **kw)  # type: ignore[arg-type]


def new(**kw: object) -> Identity:
    defaults: dict[str, object] = {"package_id": PKG_NEW, "sha256": "b" * 64, "number": "X-9"}
    defaults.update(kw)
    return ident(**defaults)


# --- classify: exact conflict --------------------------------------------------


def test_no_candidates_is_none() -> None:
    verdict = classify(new(), [])
    assert verdict.kind == "none"
    assert verdict.matches == ()


def test_identical_sha_in_other_package_is_exact_conflict() -> None:
    verdict = classify(new(sha256="a" * 64, total=None, seller_voen=None), [ident()])
    assert verdict.kind == "exact_conflict"
    assert verdict.matches == (Match(PKG_A, 1, (Reason.SAME_FILE,)),)


def test_same_number_same_customer_is_exact_conflict() -> None:
    verdict = classify(new(number="INV-001", total=None, seller_voen=None), [ident()])
    assert verdict.kind == "exact_conflict"
    assert verdict.matches[0].reasons == (Reason.SAME_NUMBER_AND_CUSTOMER,)


def test_same_number_different_format_is_exact_with_format_reason() -> None:
    verdict = classify(new(number="inv 0001", total=None, seller_voen=None), [ident()])
    assert verdict.kind == "exact_conflict"
    assert verdict.matches[0].reasons == (
        Reason.SAME_NUMBER_AND_CUSTOMER,
        Reason.SAME_NUMBER_FORMAT_ONLY,
    )


def test_exact_conflict_lists_supporting_reasons() -> None:
    verdict = classify(new(number="INV-001", sha256="a" * 64), [ident()])
    assert verdict.matches[0].reasons == (
        Reason.SAME_FILE,
        Reason.SAME_NUMBER_AND_CUSTOMER,
        Reason.SAME_PARTIES,
        Reason.SAME_AMOUNT_AND_DATE,
    )


def test_other_customer_never_matches() -> None:
    other = ident(customer_id=OTHER_CUST)
    verdict = classify(new(number="INV-001", sha256="a" * 64), [other])
    assert verdict.kind == "none"
    assert verdict.matches == ()


# --- classify: same package ----------------------------------------------------


def test_same_package_new_file_higher_version_is_new_version() -> None:
    verdict = classify(ident(sha256="c" * 64, version_no=2), [ident()])
    assert verdict.kind == "new_version"
    assert verdict.matches == (Match(PKG_A, 1, (Reason.SAME_PACKAGE_NEW_VERSION,)),)


def test_same_package_same_file_is_idempotent_not_conflict() -> None:
    verdict = classify(ident(version_no=2), [ident()])
    assert verdict.kind == "none"


def test_same_package_lower_or_missing_version_is_not_new_version() -> None:
    assert classify(ident(sha256="c" * 64, version_no=1), [ident(version_no=2)]).kind == "none"
    assert classify(ident(sha256="c" * 64, version_no=None), [ident()]).kind == "none"


def test_same_package_never_conflicts_with_itself_on_number() -> None:
    verdict = classify(ident(sha256="c" * 64, version_no=2), [ident()])
    assert all(Reason.SAME_NUMBER_AND_CUSTOMER not in m.reasons for m in verdict.matches)


# --- classify: similarity ------------------------------------------------------


def test_parties_amount_and_date_is_possible_similarity() -> None:
    verdict = classify(new(), [ident()])
    assert verdict.kind == "possible_similarity"
    assert verdict.matches[0].reasons == (Reason.SAME_PARTIES, Reason.SAME_AMOUNT_AND_DATE)


def test_amount_only_is_not_enough() -> None:
    candidate = ident(seller_voen=None, buyer_voen=None, issued_on=date(2026, 1, 1))
    assert classify(new(), [candidate]).kind == "none"


def test_parties_and_amount_without_date_is_not_enough() -> None:
    assert classify(new(), [ident(issued_on=date(2026, 1, 1))]).kind == "none"


def test_azn_and_usd_with_same_amount_never_match() -> None:
    assert classify(new(currency="USD"), [ident()]).kind == "none"


def test_missing_fields_never_match() -> None:
    empty = new(
        seller_voen=None,
        buyer_voen=None,
        number=None,
        issued_on=None,
        total=None,
        currency=None,
        sha256=None,
    )
    assert classify(empty, [replace(empty, package_id=PKG_A)]).kind == "none"


def test_decimal_scale_does_not_matter() -> None:
    verdict = classify(new(total=Decimal("1500.0")), [ident(total=Decimal("1500"))])
    assert verdict.kind == "possible_similarity"


def test_decimal_sum_is_exact_not_float() -> None:
    total = Decimal("0.1") + Decimal("0.2")
    verdict = classify(new(total=total), [ident(total=Decimal("0.30"))])
    assert verdict.kind == "possible_similarity"


def test_currency_case_is_normalised() -> None:
    assert classify(new(currency="azn"), [ident()]).kind == "possible_similarity"


# --- precedence and ordering ---------------------------------------------------


def test_exact_conflict_outranks_similarity_and_comes_first() -> None:
    similar = ident(package_id=PKG_A, number="OTHER")
    exact = ident(package_id=PKG_B, number="X-9", total=None)
    verdict = classify(new(), [similar, exact])
    assert verdict.kind == "exact_conflict"
    assert [m.package_id for m in verdict.matches] == [PKG_B, PKG_A]


def test_ordering_is_deterministic() -> None:
    candidates = [
        ident(package_id=PKG_B, version_no=2, number="X-9"),
        ident(package_id=PKG_A, version_no=3, number="X-9"),
        ident(package_id=PKG_A, version_no=1, number="X-9"),
    ]
    first = classify(new(), candidates)
    second = classify(new(), list(reversed(candidates)))
    assert first == second
    assert [(m.package_id, m.version_no) for m in first.matches] == [
        (PKG_A, 1),
        (PKG_A, 3),
        (PKG_B, 2),
    ]


def test_identity_rejects_float_total() -> None:
    with pytest.raises(TypeError):
        ident(total=1500.0)
