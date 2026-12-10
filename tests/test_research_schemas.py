"""Tests of the research wire format."""

import uuid
from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.models.research import Research
from app.schemas.research import ResearchCreate, ResearchList, ResearchRead


def test_the_body_is_trimmed():
    body = ResearchCreate(title="  History of Prague  ", task="  Research it  ")

    assert body.title == "History of Prague"
    assert body.task == "Research it"


def test_a_blank_title_is_rejected():
    with pytest.raises(ValidationError):
        ResearchCreate(title="   ", task="Research the history of Prague")


def test_a_blank_task_is_rejected():
    with pytest.raises(ValidationError):
        ResearchCreate(title="History of Prague", task="\t\n")


def test_a_missing_task_is_rejected():
    with pytest.raises(ValidationError):
        ResearchCreate(title="History of Prague")


def test_a_title_longer_than_255_characters_is_rejected():
    with pytest.raises(ValidationError):
        ResearchCreate(title="a" * 256, task="Research the history of Prague")


def test_a_title_of_255_characters_is_accepted():
    body = ResearchCreate(title="a" * 255, task="Research the history of Prague")

    assert len(body.title) == 255


def test_a_record_is_built_from_the_stored_object():
    research = Research(title="History of Prague", task="Research it")
    research.id = uuid.uuid4()
    research.status = "created"
    research.created_at = datetime.now(UTC)
    research.updated_at = research.created_at

    read = ResearchRead.model_validate(research)

    assert read.id == research.id
    assert read.status == "created"
    assert read.created_at == research.created_at


def test_a_page_carries_the_records_and_its_bounds():
    page = ResearchList(items=[], total=0, limit=20, offset=0)

    assert page.items == []
    assert (page.total, page.limit, page.offset) == (0, 20, 0)
