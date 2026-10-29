import hmac
from collections.abc import AsyncGenerator

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.approle import AppRoleService
from app.business_logic.audit import AuditService
from app.business_logic.auth import AuthService
from app.business_logic.policies import PolicyService
from app.business_logic.seal import SealService, hash_sha256, seal_state
from app.business_logic.secrets import SecretService
from app.business_logic.services.users import UsersService
from app.models.identity import Identity
from app.repositories.app_roles import AppRoleRepository
from app.repositories.audit import AuditRepository
from app.repositories.database import database_client
from app.repositories.policies import PolicyRepository
from app.repositories.secrets import SecretRepository
from app.repositories.system_state import SystemStateRepository
from app.repositories.users import UsersRepository

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession]:
    """Yield an async database session."""
    async for session in database_client.get_session():
        yield session


async def get_current_identity(
    token: str | None = Depends(oauth2_scheme),
) -> Identity:
    """Resolve the current identity from a JWT or root token."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if seal_state.root_token_hash and hmac.compare_digest(
        hash_sha256(token),
        seal_state.root_token_hash,
    ):
        return Identity(subject="root", kind="root", policies=["root"], is_admin=True)

    try:
        return AuthService.verify_token(token)
    except JWTError, ValueError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None


async def require_admin(
    identity: Identity = Depends(get_current_identity),
) -> Identity:
    """Require an admin identity."""
    if not identity.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return identity


def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    """Dependency to get an AuditService instance."""
    return AuditService(AuditRepository(db))


def get_policy_service(db: AsyncSession = Depends(get_db)) -> PolicyService:
    """Dependency to get a PolicyService instance."""
    return PolicyService(PolicyRepository(db))


def get_secret_service(db: AsyncSession = Depends(get_db)) -> SecretService:
    """Dependency to get a SecretService instance."""
    return SecretService(
        SecretRepository(db),
        PolicyService(PolicyRepository(db)),
        AuditService(AuditRepository(db)),
    )


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    """Dependency to get an AuthService instance."""
    return AuthService(
        UsersRepository(db),
        AppRoleRepository(db),
        AuditService(AuditRepository(db)),
    )


def get_approle_service(db: AsyncSession = Depends(get_db)) -> AppRoleService:
    """Dependency to get an AppRoleService instance."""
    return AppRoleService(AppRoleRepository(db))


def get_seal_service(db: AsyncSession = Depends(get_db)) -> SealService:
    """Dependency to get a SealService instance."""
    return SealService(SystemStateRepository(db))


def get_users_service(db: AsyncSession = Depends(get_db)) -> UsersService:
    """Dependency to get a UsersService instance."""
    return UsersService(UsersRepository(db))
