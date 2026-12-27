"""Public Math Tutor session wire shapes."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

StepText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)
]


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class SessionCreate(StrictBody):
    level: Literal["basic", "standard", "challenge"] = "standard"


class _Revisioned(StrictBody):
    expected_revision: int = Field(strict=True, ge=0)


class StepMessage(_Revisioned):
    type: Literal["step"]
    text: StepText


class HintMessage(_Revisioned):
    type: Literal["hint"]


class QuestionMessage(_Revisioned):
    type: Literal["question"]
    text: QuestionText


SessionMessage = Annotated[StepMessage | HintMessage | QuestionMessage, Field(discriminator="type")]


class FeedbackRead(BaseModel):
    code: str
    message: str
    degraded: bool


class SessionRead(BaseModel):
    id: UUID
    capability: Literal["math-tutor"] = "math-tutor"
    capability_version: Literal["0.1"] = "0.1"
    level: Literal["basic", "standard", "challenge"]
    initial_equation: str
    current_equation: str
    status: Literal["active", "solved"]
    revision: int
    hint_level: int
    remaining_messages: int
    expires_at: datetime
    last_feedback: FeedbackRead | None


class CreateResponse(BaseModel):
    session_token: str
    session: SessionRead


class SessionResponse(BaseModel):
    session: SessionRead
