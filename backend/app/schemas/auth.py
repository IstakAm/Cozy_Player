
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from datetime import datetime


class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(
        min_length=1,
        max_length=128,
    )

class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthenticatedUser(BaseModel):
    id: UUID


class AuthTokenResult(BaseModel):
    access_token: SecretStr
    refresh_token: SecretStr
    refresh_expires_at: datetime