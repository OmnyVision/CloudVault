from typing import TYPE_CHECKING

import bcrypt

if TYPE_CHECKING:
    from app.repositories.entities.tables import User
    from app.repositories.users import UsersRepository


class UsersService:
    def __init__(self, repository: UsersRepository) -> None:
        """Создаем приватный репозиторий."""
        self._repository = repository

    async def create_user(
        self,
        name: str,
        password: str,
        is_admin: bool = False,
        policies: list[str] | None = None,
    ) -> User:
        """Отвечает за создание юзера."""
        hashed_password = self.hash_password(password)
        return await self._repository.add_user(
            name, hashed_password, is_admin=is_admin, policies=policies
        )

    async def get_user(self, username: str) -> User | None:
        """Получение пользователя по имени."""
        return await self._repository.get_user_by_username(username)

    async def list_users(self) -> list[User]:
        """Получение всех пользователей."""
        return await self._repository.list_users()

    async def update_user(
        self,
        username: str,
        is_admin: bool | None = None,
        is_active: bool | None = None,
        policies: list[str] | None = None,
    ) -> User | None:
        """Обновление пользователя."""
        user = await self._repository.get_user_by_username(username)
        if not user:
            return None
        return await self._repository.update_user(user, is_admin, is_active, policies)

    async def delete_user(self, username: str) -> bool:
        """Удаление пользователя."""
        user = await self._repository.get_user_by_username(username)
        if not user:
            return False
        await self._repository.delete_user(user)
        return True

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a plain text password using bcrypt."""
        return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()
