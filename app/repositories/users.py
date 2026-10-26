from typing import TYPE_CHECKING

from sqlalchemy import select

from app.repositories.entities.tables import User

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession


class UsersRepository:
    def __init__(self, session: AsyncSession) -> None:
        """Создаем сессию."""
        self._session = session

    async def add_user(
        self,
        name: str,
        password_hash: str,
        is_admin: bool = False,
        policies: list[str] | None = None,
    ) -> User:
        """Создание пользователя в БД."""
        existing = await self._session.execute(
            select(User).where(User.username == name)
        )
        if existing.scalar_one_or_none():
            msg = f"User '{name}' already exists"
            raise ValueError(msg)

        user = User(
            username=name,
            password_hash=password_hash,
            is_active=True,
            is_admin=is_admin,
            policies=policies or [],
        )
        self._session.add(user)
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def get_user_by_username(self, username: str) -> User | None:
        """Получение пользователя по имени."""
        result = await self._session.execute(
            select(User).where(User.username == username)
        )
        return result.scalar_one_or_none()

    async def list_users(self) -> list[User]:
        """Получение всех пользователей."""
        result = await self._session.execute(select(User).order_by(User.username))
        return list(result.scalars().all())

    async def update_user(
        self,
        user: User,
        is_admin: bool | None = None,
        is_active: bool | None = None,
        policies: list[str] | None = None,
    ) -> User:
        """Обновление полей пользователя."""
        if is_admin is not None:
            user.is_admin = is_admin
        if is_active is not None:
            user.is_active = is_active
        if policies is not None:
            user.policies = policies
        await self._session.commit()
        await self._session.refresh(user)
        return user

    async def delete_user(self, user: User) -> None:
        """Удаление пользователя."""
        await self._session.delete(user)
        await self._session.commit()
