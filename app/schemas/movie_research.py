"""Wire format of the movie research search."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

TITLE_MAX_LENGTH = 255
YEAR_MIN = 1000
YEAR_MAX = 9999


class MovieResearchRequest(BaseModel):
    """The body of a movie search request.

    Only the title-search mode is published: unsupported fields are refused and the
    optional year is a strict integer within the supported range.
    """

    model_config = ConfigDict(extra="forbid", strict=True)

    title: str
    year: int | None = Field(default=None, ge=YEAR_MIN, le=YEAR_MAX)

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title must not be blank")
        if len(cleaned) > TITLE_MAX_LENGTH:
            raise ValueError(f"title must be at most {TITLE_MAX_LENGTH} characters")
        return cleaned


class MovieSummaryRead(BaseModel):
    """One movie candidate as a client sees it."""

    model_config = ConfigDict(from_attributes=True)

    movie_id: int = Field(gt=0)
    title: str
    release_date: str | None = None
    overview: str | None = None


class MovieResearchResponse(BaseModel):
    """The ordered movie candidates; an empty list when nothing matches."""

    items: list[MovieSummaryRead]
