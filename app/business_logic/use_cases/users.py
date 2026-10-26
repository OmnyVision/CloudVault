from app.business_logic.services.users import UsersService


class UsersUseCase:
    def __init__(self, service: UsersService):
        self._service = service

    async def execute(self, username: str, password: str) -> dict:
        """Выполнение создания пользователя"""
        return await self._service.create_user(name=username, password=password)
