"""Contract-driven rule change proposals: a payment-term difference becomes a proposal only."""

from payproof.domain.rule_proposals import RuleProposal, propose_rule_changes
from payproof.extraction.contract_clauses import ClauseCandidate


def _clause(kind: str, value: str) -> ClauseCandidate:
    return ClauseCandidate(kind=kind, value=value, page=1, quote=value)  # type: ignore[arg-type]


def test_payment_term_difference_is_proposed() -> None:
    proposals = propose_rule_changes(30, [_clause("PAYMENT_TERM_DAYS", "45")])
    assert proposals == [
        RuleProposal(
            rule="PAYMENT_TERM_DAYS",
            current=30,
            proposed=45,
            reason="Contract specifies 45 payment term days.",
        )
    ]


def test_agreement_and_leading_zeros_propose_nothing() -> None:
    assert propose_rule_changes(30, [_clause("PAYMENT_TERM_DAYS", "030")]) == []


def test_no_contract_clause_proposes_nothing() -> None:
    assert propose_rule_changes(30, []) == []
    assert propose_rule_changes(30, [_clause("PRICE", "1000.00")]) == []
