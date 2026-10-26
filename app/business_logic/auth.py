import hmac
from datetime import datetime, timedelta, UTC

import bcrypt
from jose import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.business_logic.audit import AuditService
from app.business_logic.seal import hash_sha256
from app.config.config import app_config
from app.models.identity import Identity
from app.repositories.entities.tables import AppRole, User


class AuthService:
    """Authentication service for userpass, AppRole and JWT verification."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit_service = AuditService(session)

    async def login(self, username: str, password: str) -> tuple[str, int]:
        """Verify userpass credentials and return a JWT access token."""
        result = await self._session.execute(
            select(User).where(User.username == username),
        )
        user = result.scalar_one_or_none()

        if not user or not self.verify_password(password, user.password_hash):
            await self._audit_service.log(
                None, "login_failed", "/auth/login", status_code=401
            )
            msg = "Invalid username or password"
            raise ValueError(msg)

        if not user.is_active:
            await self._audit_service.log(
                Identity(kind="user", subject=f"user:{user.id}", user_id=user.id),
                "login_failed",
                "/auth/login",
                status_code=401,
            )
            msg = "User is inactive"
            raise ValueError(msg)

        ttl = app_config.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        token = self.create_token(
            subject=f"user:{user.id}",
            kind="user",
            policies=user.policies or [],
            is_admin=bool(user.is_admin),
            ttl_seconds=ttl,
            user_id=user.id,
        )
        await self._audit_service.log(
            Identity(kind="user", subject=f"user:{user.id}", user_id=user.id),
            "login",
            "/auth/login",
            status_code=200,
        )
        return token, ttl

    async def approle_login(self, role_id: str, secret_id: str) -> tuple[str, int]:
        """Verify AppRole credentials and return a JWT access token."""
        result = await self._session.execute(
            select(AppRole).where(AppRole.role_id == role_id),
        )
        role = result.scalar_one_or_none()

        if not role or not hmac.compare_digest(
            role.secret_id_hash, hash_sha256(secret_id)
        ):
            await self._audit_service.log(
                None, "approle_login_failed", "/auth/approle/login", status_code=401
            )
            msg = "Invalid role_id or secret_id"
            raise ValueError(msg)

        token = self.create_token(
            subject=f"approle:{role.id}",
            kind="approle",
            policies=role.policies or [],
            is_admin=False,
            ttl_seconds=role.token_ttl,
            app_role_id=role.id,
        )
        await self._audit_service.log(
            Identity(kind="approle", subject=f"approle:{role.id}", app_role_id=role.id),
            "approle_login",
            "/auth/approle/login",
            status_code=200,
        )
        return token, role.token_ttl

    @staticmethod
    def create_token(
        subject: str,
        kind: str,
        policies: list[str],
        is_admin: bool,
        ttl_seconds: int,
        user_id: int | None = None,
        app_role_id: int | None = None,
    ) -> str:
        """Create a JWT access token with identity claims."""
        expire = datetime.now(UTC) + timedelta(seconds=ttl_seconds)
        payload: dict = {
            "sub": subject,
            "kind": kind,
            "policies": policies,
            "is_admin": is_admin,
            "exp": expire,
        }
        if user_id is not None:
            payload["uid"] = user_id
        if app_role_id is not None:
            payload["aid"] = app_role_id
        return jwt.encode(
            payload,
            app_config.SECRET_KEY or "",
            algorithm=app_config.ALGORITHM or "HS256",
        )

    @staticmethod
    def verify_token(token: str) -> Identity:
        """Validate a JWT and return the associated identity (stateless)."""
        payload = jwt.decode(
            token,
            app_config.SECRET_KEY or "",
            algorithms=[app_config.ALGORITHM or "HS256"],
        )
        subject = payload.get("sub")
        if subject is None:
            msg = "Invalid token: missing subject"
            raise ValueError(msg)
        return Identity(
            subject=subject,
            kind=payload.get("kind") or "user",
            policies=payload.get("policies") or [],
            is_admin=bool(payload.get("is_admin")),
            user_id=payload.get("uid"),
            app_role_id=payload.get("aid"),
        )

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a plain text password using bcrypt."""
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()

    @staticmethod
    def verify_password(password: str, hashed: str) -> bool:
        """Verify a plain text password against a hash."""
        return bcrypt.checkpw(password.encode(), hashed.encode())
