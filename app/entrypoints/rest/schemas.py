from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


def validate_password(value: str) -> str:
    if not value or len(value.encode()) > MAX_PASSWORD_BYTES:
        msg = "Password must be 1 to 72 bytes"
        raise ValueError(msg)
    return value


MAX_PASSWORD_BYTES = 72
Password = Annotated[str, AfterValidator(validate_password)]


class LoginRequest(BaseModel):
    """Request model for user login."""

    username: str = Field(min_length=1, max_length=100)
    password: Password


class AppRoleLoginRequest(BaseModel):
    """Request model for AppRole login."""

    role_id: str
    secret_id: str


class TokenResponse(BaseModel):
    """Response model for a successful login."""

    access_token: str
    token_type: Literal["bearer"] = Field(default="bearer")
    expires_in: int


class UnsealRequest(BaseModel):
    """Request model for unsealing the vault."""

    key: str


class InitResponse(BaseModel):
    """Response model for vault initialization."""

    keys: list[str]
    root_token: str


class PolicyRule(BaseModel):
    """A single policy rule: a path pattern and its capabilities."""

    path: str
    capabilities: list[str]


class PolicyCreateRequest(BaseModel):
    """Request model for creating a policy."""

    name: str = Field(min_length=1, max_length=100)
    rules: list[PolicyRule]


class PolicyResponse(BaseModel):
    """Response model for a policy."""

    name: str = Field(min_length=1, max_length=100)
    rules: list[PolicyRule]


class AppRoleCreateRequest(BaseModel):
    """Request model for creating an AppRole."""

    name: str = Field(min_length=1, max_length=100)
    token_ttl: int = Field(
        default=1800, gt=0, le=2147483647, description="Token TTL in seconds"
    )
    policies: list[str] = Field(default_factory=list)


class AppRoleCreateResponse(BaseModel):
    """Response model for AppRole creation (secret_id returned once)."""

    name: str = Field(min_length=1, max_length=100)
    role_id: str
    secret_id: str
    token_ttl: int
    policies: list[str]


class AppRoleResponse(BaseModel):
    """Response model for an AppRole (no secret_id)."""

    name: str = Field(min_length=1, max_length=100)
    role_id: str
    token_ttl: int
    policies: list[str]


class UserCreateRequest(BaseModel):
    """Request model for admin user creation."""

    username: str = Field(min_length=1, max_length=100)
    password: Password
    is_admin: bool = False
    policies: list[str] = Field(default_factory=list)


class UserUpdateRequest(BaseModel):
    """Request model for updating a user."""

    is_admin: bool | None = None
    is_active: bool | None = None
    policies: list[str] | None = None


class UserResponse(BaseModel):
    """Response model for a user."""

    id: int
    username: str = Field(min_length=1, max_length=100)
    is_active: bool
    is_admin: bool
    policies: list[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SecretWriteRequest(BaseModel):
    """Request model for writing a secret."""

    data: dict[str, object]
    ttl: int | None = Field(
        default=None, gt=0, le=2147483647, description="Time-to-live in seconds"
    )


class SecretMetadata(BaseModel):
    """Metadata for a secret read."""

    path: str
    version: int
    created_at: datetime | None = None
    deleted: bool = False


class SecretReadResponse(BaseModel):
    """Response model for reading a secret."""

    data: dict[str, object]
    metadata: SecretMetadata


class SecretWriteResponse(BaseModel):
    """Response model for writing a secret."""

    path: str
    version: int
    created_at: datetime | None = None


class SecretListResponse(BaseModel):
    """Response model for listing secret keys."""

    keys: list[str]


class SecretVersionInfo(BaseModel):
    """Metadata for a single secret version."""

    version: int
    created_at: datetime | None = None
    deleted_at: datetime | None = None
    is_current: bool = False


class SecretVersionsResponse(BaseModel):
    """Response model for listing secret versions."""

    path: str
    current_version: int
    is_deleted: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None
    versions: list[SecretVersionInfo]


class SecretEntry(BaseModel):
    """A secret in a list of secrets (metadata only, no values)."""

    path: str
    current_version: int
    is_deleted: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SecretEntriesResponse(BaseModel):
    """Response model for listing secrets with metadata."""

    items: list[SecretEntry]


class PolicyUpdateRequest(BaseModel):
    """Request model for updating a policy."""

    rules: list[PolicyRule]


class AuditLogResponse(BaseModel):
    """Response model for an audit log entry."""

    id: int
    user_id: int | None = None
    actor_name: str | None = None
    app_role_id: int | None = None
    action: str
    path: str | None = None
    ip_address: str | None = None
    status_code: int | None = None
    timestamp: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
