from typing import Any

import pytest

from payproof.domain.reminder_drafts import ReminderDraft
from payproof.services.reminder_delivery import (
    DELIVERY_DISABLED_MESSAGE,
    DeliveryDisabledError,
    DisabledReminderSender,
    deliver_draft,
)


class FakeReminderSender:
    def __init__(self) -> None:
        self.sent_drafts: list[ReminderDraft] = []

    async def send(self, draft: ReminderDraft) -> None:
        self.sent_drafts.append(draft)


def _make_draft() -> ReminderDraft:
    return ReminderDraft(
        receivable_id="rec-001",
        status="DRAFT",
        subject="Overdue payment reminder",
        body="Please settle your overdue balance.",
    )


@pytest.mark.asyncio
async def test_deliver_draft_disabled_by_default() -> None:
    sender = FakeReminderSender()
    draft = _make_draft()

    with pytest.raises(DeliveryDisabledError, match=DELIVERY_DISABLED_MESSAGE):
        await deliver_draft(sender, draft)

    assert sender.sent_drafts == []


@pytest.mark.asyncio
async def test_disabled_reminder_sender_raises() -> None:
    sender = DisabledReminderSender()
    draft = _make_draft()

    with pytest.raises(DeliveryDisabledError, match=DELIVERY_DISABLED_MESSAGE):
        await sender.send(draft)


@pytest.mark.asyncio
async def test_deliver_draft_enabled_true_calls_sender_once() -> None:
    sender = FakeReminderSender()
    draft = _make_draft()

    await deliver_draft(sender, draft, enabled=True)

    assert len(sender.sent_drafts) == 1
    assert sender.sent_drafts[0] is draft


@pytest.mark.asyncio
async def test_deliver_draft_rejects_truthy_non_true_enabled() -> None:
    sender = FakeReminderSender()
    draft = _make_draft()
    truthy_enabled: Any = 1

    with pytest.raises(DeliveryDisabledError, match=DELIVERY_DISABLED_MESSAGE):
        await deliver_draft(sender, draft, enabled=truthy_enabled)

    assert sender.sent_drafts == []
