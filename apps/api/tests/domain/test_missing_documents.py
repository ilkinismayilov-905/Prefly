"""What a proposed package lacks (B-39b): customer and responsible are needed to create it;
order and delivery note only for approval, and only when the customer's rules require them."""

from payproof.domain.requirements import Needed, RuleNeeds, Stage, missing


def test_customer_and_responsible_are_needed_to_create() -> None:
    need = missing(customer=False, responsible=False, order=False, delivery=False, rules=None)
    assert need == [(Needed.CUSTOMER, Stage.CREATE), (Needed.RESPONSIBLE, Stage.CREATE)]


def test_order_and_note_are_needed_for_approval_only_when_the_rules_say_so() -> None:
    rules = RuleNeeds(require_po=True, require_delivery=True)
    need = missing(customer=True, responsible=True, order=False, delivery=False, rules=rules)
    assert need == [(Needed.ORDER, Stage.APPROVAL), (Needed.DELIVERY_NOTE, Stage.APPROVAL)]
    loose = RuleNeeds(require_po=False, require_delivery=False)
    assert missing(customer=True, responsible=True, order=False, delivery=False, rules=loose) == []
    assert missing(customer=True, responsible=True, order=True, delivery=True, rules=rules) == []
