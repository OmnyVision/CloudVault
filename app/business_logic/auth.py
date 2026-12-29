import hmac
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import bcrypt
from jose import jwt

from app.business_logic.seal import hash_sha256
from app.config.config import app_config
from app.models.identity import Identity

if TYPE_CHECKING:
    from app.business_logic.audit import AuditService
    from app.repositories.app_roles import AppRoleRepository
    from app.repositories.users import UsersRepository

JWT_ALGORITHM = "HS256"


class AuthService:
    """Authentication service for userpass, AppRole and JWT verification."""

    def __init__(
        self,
        users_repo: UsersRepository,
        approle_repo: AppRoleRepository,
        audit_service: AuditService,
    ) -> None:
        """Bind service dependencies."""
        self._users_repo = users_repo
        self._approle_repo = approle_repo
        self._audit_service = audit_service

    async def login(self, username: str, password: str) -> tuple[str, int]:
        """Verify userpass credentials and return a JWT access token."""
        user = await self._users_repo.get_user_by_username(username)

        if not user or not self.verify_password(password, user.password_hash):
            await self._audit_service.log(
                None, "login_failed", "/auth/login", status_code=401
            )
            msg = "Invalid username or password"
            raise ValueError(msg)

        if not user.is_active:
            await self._audit_service.log(
                Identity(
                    kind="user",
                    actor_name=user.username,
                    subject=f"user:{user.id}",
                    user_id=user.id,
                ),
                "login_failed",
                "/auth/login",
                status_code=401,
            )
            msg = "User is inactive"
            raise ValueError(msg)

        ttl = app_config.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        token = self.create_token(
            Identity(
                subject=f"user:{user.id}",
                kind="user",
                policies=user.policies or [],
                is_admin=bool(user.is_admin),
                user_id=user.id,
            ),
            ttl,
        )
        await self._audit_service.log(
            Identity(
                kind="user",
                actor_name=user.username,
                subject=f"user:{user.id}",
                user_id=user.id,
            ),
            "login",
            "/auth/login",
            status_code=200,
        )
        return token, ttl

    async def approle_login(self, role_id: str, secret_id: str) -> tuple[str, int]:
        """Verify AppRole credentials and return a JWT access token."""
        role = await self._approle_repo.get_by_role_id(role_id)

        if not role or not hmac.compare_digest(
            role.secret_id_hash, hash_sha256(secret_id)
        ):
            await self._audit_service.log(
                None, "approle_login_failed", "/auth/approle/login", status_code=401
            )
            msg = "Invalid role_id or secret_id"
            raise ValueError(msg)

        token = self.create_token(
            Identity(
                subject=f"approle:{role.id}",
                kind="approle",
                policies=role.policies or [],
                is_admin=False,
                app_role_id=role.id,
            ),
            role.token_ttl,
        )
        await self._audit_service.log(
            Identity(
                kind="approle",
                actor_name=role.name,
                subject=f"approle:{role.id}",
                app_role_id=role.id,
            ),
            "approle_login",
            "/auth/approle/login",
            status_code=200,
        )
        return token, role.token_ttl

    @staticmethod
    def create_token(identity: Identity, ttl_seconds: int) -> str:
        """Create a JWT access token with identity claims."""
        expire = datetime.now(UTC) + timedelta(seconds=ttl_seconds)
        payload: dict[str, Any] = {
            "sub": identity.subject,
            "kind": identity.kind,
            "policies": identity.policies,
            "is_admin": identity.is_admin,
            "exp": expire,
        }
        if identity.user_id is not None:
            payload["uid"] = identity.user_id
        if identity.app_role_id is not None:
            payload["aid"] = identity.app_role_id
        return jwt.encode(
            payload,
            app_config.SECRET_KEY,
            algorithm=JWT_ALGORITHM,
        )

    @staticmethod
    def verify_token(token: str) -> Identity:
        """Validate a JWT and return the associated identity (stateless)."""
        payload = jwt.decode(
            token,
            app_config.SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require_exp": True},
        )
        subject = payload.get("sub")
        if (
            not isinstance(subject, str)
            or payload["exp"] <= datetime.now(UTC).timestamp()
        ):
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
