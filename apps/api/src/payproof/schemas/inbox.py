"""HTTP shape of the inbound mail review queue (openapi: InboxReviewList, InboxReprocess*)."""

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict


class InboxReviewItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    provider: str
    received_at: dt.datetime
    status: Literal["NEEDS_REVIEW", "FAILED"]


class InboxReviewList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[InboxReviewItem]


class InboxReprocessAccepted(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    status: Literal["RECEIVED"]
