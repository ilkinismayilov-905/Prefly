"""Safe-by-default overdue reminder delivery interface; stdlib only, no I/O."""

from typing import Protocol, runtime_checkable

from payproof.domain.reminder_drafts import ReminderDraft

DELIVERY_DISABLED_MESSAGE = "external reminder delivery is disabled"


class DeliveryDisabledError(RuntimeError):
    """Raised when external reminder delivery is attempted while disabled."""


@runtime_checkable
class ReminderSender(Protocol):
    """Delivery adapter contract for sending overdue payment reminder drafts."""

    async def send(self, draft: ReminderDraft) -> None:
        """Deliver a prepared reminder draft."""
        ...


class DisabledReminderSender:
    """Default sender that always refuses external reminder delivery."""

    async def send(self, draft: ReminderDraft) -> None:
        raise DeliveryDisabledError(DELIVERY_DISABLED_MESSAGE)


async def deliver_draft(
    sender: ReminderSender,
    draft: ReminderDraft,
    enabled: bool = False,
) -> None:
    """Deliver a reminder draft only when delivery is explicitly enabled."""
    if enabled is not True:
        raise DeliveryDisabledError(DELIVERY_DISABLED_MESSAGE)
    await sender.send(draft)
