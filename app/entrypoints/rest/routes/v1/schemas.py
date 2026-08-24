from datetime import datetime

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    """Request model for user login."""

    username: str
    password: str


class LoginResponse(BaseModel):
    """Response model for successful login."""

    access_token: str
    token_type: str = "bearer"


class SecretCreateRequest(BaseModel):
    """Request model for creating or updating a secret."""

    path: str
    data: dict
    ttl: int | None = Field(default=None, description="Time-to-live in seconds")


class SecretResponse(BaseModel):
    """Response model for a secret."""

    path: str
    data: dict
    created_at: datetime | None = None
    updated_at: datetime | None = None
    version: int = 0

    @classmethod
    def mask_data(cls, data: dict) -> dict:
        """Mask sensitive values."""
        masked = {}
        for key, value in data.items():
            if isinstance(value, str) and len(value) > 4:
                masked[key] = value[:2] + "***" + value[-2:]
            else:
                masked[key] = "***"
        return masked


class SecretListItem(BaseModel):
    """Item in the secret list response."""

    path: str
    created_at: datetime
    updated_at: datetime


class SecretListResponse(BaseModel):
    """Response model for listing secrets."""

    items: list[SecretListItem]
    total: int
    limit: int
    offset: int


class PolicyCreateRequest(BaseModel):
    """Request model for creating a policy."""

    path: str
    permissions: str = Field(default="read", description="Comma-separated: read,write,delete,*")


class PolicyResponse(BaseModel):
    """Response model for a policy."""

    id: int
    path: str
    permissions: str


class ErrorResponse(BaseModel):
    """Standard error response."""

    detail: str
    status_code: int


class HealthResponse(BaseModel):
    """Health check response."""

    status: str = "healthy"
