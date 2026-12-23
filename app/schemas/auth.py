import re
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


def _validate_strong_password(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password cannot exceed 72 UTF-8 bytes.")
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        raise ValueError("Password must include at least one letter and one number.")
    return value


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=8,
        max_length=72,
    )
    name: str | None = Field(
        default=None,
        max_length=255,
    )
    invitation_token: str | None = Field(
        default=None,
        max_length=256,
    )

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=128,
    )
    scope: str = Field(
        default="student",
        pattern="^(student|admin)$",
    )
    mfa_code: str | None = Field(
        default=None,
        max_length=32,
    )


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=72)

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    name: str | None = None
    role: str = "student"
    account_status: str = "active"
    email_verified: bool = False
    mfa_enabled: bool = False

    model_config = {
        "from_attributes": True,
    }


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    csrf_token: str | None = None
    user: UserResponse | None = None
