"""Proposes rule changes from contract clauses. Proposals only: nothing is applied here, and
an AI never activates a rule. Tolerance proposals wait for a tolerance clause extractor."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol


class ClauseLike(Protocol):
    @property
    def kind(self) -> str: ...

    @property
    def value(self) -> str: ...


@dataclass(frozen=True)
class RuleProposal:
    rule: Literal["PAYMENT_TERM_DAYS"]
    current: int | None
    proposed: int
    reason: str


def propose_rule_changes(
    current_payment_days: int | None, clauses: Sequence[ClauseLike]
) -> list[RuleProposal]:
    proposals: list[RuleProposal] = []
    for clause in clauses:
        raw = clause.value.strip()
        if clause.kind != "PAYMENT_TERM_DAYS" or not (raw.isascii() and raw.isdigit()):
            continue
        days = int(raw)
        if days == current_payment_days or any(p.proposed == days for p in proposals):
            continue
        proposals.append(
            RuleProposal(
                rule="PAYMENT_TERM_DAYS",
                current=current_payment_days,
                proposed=days,
                reason=f"Contract specifies {days} payment term days.",
            )
        )
    return proposals
