"""Wire format of the demo session API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

USERNAME_MAX_LENGTH = 64
SECRET_MAX_LENGTH = 512

DemoTesterState = Literal["active", "suspended"]


class DemoSessionRequest(BaseModel):
    """The strict sign-in body of one tester."""

    model_config = ConfigDict(extra="forbid", strict=True)

    username: str
    secret: str

    @field_validator("username")
    @classmethod
    def _clean_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("username must not be blank")
        if len(cleaned) > USERNAME_MAX_LENGTH:
            raise ValueError(f"username must be at most {USERNAME_MAX_LENGTH} characters")
        return cleaned

    @field_validator("secret")
    @classmethod
    def _check_secret(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("secret must not be blank")
        if len(value) > SECRET_MAX_LENGTH:
            raise ValueError(f"secret must be at most {SECRET_MAX_LENGTH} characters")
        return value


class DemoSessionResponse(BaseModel):
    """The signed-in tester returned by the sign-in route."""

    username: str
    status: DemoTesterState


class DemoSessionState(BaseModel):
    """The current tester state returned by the session probe."""

    username: str
    status: DemoTesterState
    notice: str | None = None


class DemoSuspendedNotice(BaseModel):
    """Fixed notice from a protected demo product route."""

    status: Literal["suspended"] = "suspended"
    notice: Literal["Demo access is suspended"] = "Demo access is suspended"
