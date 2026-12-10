"""Wire format of a research task."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

TITLE_MAX_LENGTH = 255


def _required_text(value: str, field: str) -> str:
    """Return the value without its surrounding spaces, refusing a blank one."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field} must not be blank")
    return cleaned


class ResearchCreate(BaseModel):
    """The body of a create request.

    The values are stripped before anything else happens, so that a title of spaces is a
    blank title and a padded title is stored as the title the client meant.
    """

    title: str
    task: str

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = _required_text(value, "title")
        if len(cleaned) > TITLE_MAX_LENGTH:
            raise ValueError(f"title must be at most {TITLE_MAX_LENGTH} characters")
        return cleaned

    @field_validator("task")
    @classmethod
    def _clean_task(cls, value: str) -> str:
        return _required_text(value, "task")


class ResearchRead(BaseModel):
    """One research record as a client sees it."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    task: str
    status: str
    created_at: datetime
    updated_at: datetime


class ResearchList(BaseModel):
    """One page of research records with the bounds that produced it."""

    items: list[ResearchRead]
    total: int
    limit: int
    offset: int
