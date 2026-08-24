from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.config import app_config
from app.repositories.entities.tables import User


class AuthService:
    """Authentication service for user login and JWT verification."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._secret_key = app_config.SECRET_KEY or ""
        self._algorithm = app_config.ALGORITHM or "HS256"
        self._access_token_expire_minutes = 60

    async def login(self, username: str, password: str) -> str:
        """Verify credentials and return a JWT access token."""
        result = await self._session.execute(
            select(User).where(User.username == username),
        )
        user = result.scalar_one_or_none()

        if not user or not self.verify_password(password, user.password_hash):
            msg = "Invalid username or password"
            raise ValueError(msg)

        if not user.is_active:
            msg = "User is inactive"
            raise ValueError(msg)

        return self._create_access_token(user.id)

    async def verify_token(self, token: str) -> User:
        """Validate a JWT and return the associated user."""
        payload = jwt.decode(token, self._secret_key, algorithms=[self._algorithm])
        user_id = payload.get("sub")
        if user_id is None:
            msg = "Invalid token: missing subject"
            raise ValueError(msg)

        result = await self._session.execute(
            select(User).where(User.id == int(user_id)),
        )
        user = result.scalar_one_or_none()
        if not user:
            msg = "User not found"
            raise ValueError(msg)

        return user

    def _create_access_token(self, user_id: int) -> str:
        """Create a JWT access token for a user."""
        expire = datetime.now(timezone.utc) + timedelta(minutes=self._access_token_expire_minutes)
        payload = {"sub": str(user_id), "exp": expire}
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a plain text password using bcrypt."""
        pw_bytes = password.encode()
        hashed = bcrypt.hashpw(pw_bytes, bcrypt.gensalt(rounds=12))
        return hashed.decode()

    @staticmethod
    def verify_password(password: str, hashed: str) -> bool:
        """Verify a plain text password against a hash."""
        pw_bytes = password.encode()
        hash_bytes = hashed.encode()
        return bcrypt.checkpw(pw_bytes, hash_bytes)
