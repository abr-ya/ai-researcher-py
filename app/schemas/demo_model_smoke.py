"""Wire shapes of the fixed technical demo model interaction."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class EmptySmokeRequest(BaseModel):
    """The browser cannot choose a prompt, model or record owner."""

    model_config = ConfigDict(extra="forbid", strict=True)


class SmokeUsage(BaseModel):
    input_tokens: int | None
    output_tokens: int | None


class SmokeInteraction(BaseModel):
    id: UUID
    question_id: str
    outcome: Literal["reserved", "succeeded", "failed"]
    answer: str | None
    usage: SmokeUsage
    started_at: datetime
    completed_at: datetime | None
    duration_ms: int | None


class SmokeActionResponse(BaseModel):
    interaction: SmokeInteraction


class FixedQuestion(BaseModel):
    id: str
    text: str


class SmokeUsageTotals(BaseModel):
    attempts: int
    input_tokens: int | None
    output_tokens: int | None
    unknown_usage: int


class SmokeHistoryResponse(BaseModel):
    fixed_question: FixedQuestion
    items: list[SmokeInteraction]
    total: int
    usage_totals: SmokeUsageTotals
