from collections.abc import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.pool import NullPool

from app.business_logic.auth import AuthService
from app.business_logic.database import DatabaseClient, database_client
from app.entrypoints.rest.app import create_app
from app.entrypoints.rest.dependencies import get_db
from app.repositories.entities.tables import AuditLog, Policy, Secret, SecretVersion, User


@pytest_asyncio.fixture(loop_scope="session")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an async database session for tests using NullPool."""
    client = DatabaseClient(poolclass=NullPool)
    async for session in client.get_session():
        try:
            yield session
        finally:
            await session.rollback()
    await client.close()


@pytest_asyncio.fixture(loop_scope="session")
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Provide an async HTTP client for the FastAPI app."""
    app = create_app()

    # Override get_db to use NullPool for test isolation
    test_db_client = DatabaseClient(poolclass=NullPool)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async for session in test_db_client.get_session():
            yield session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    await test_db_client.close()
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(loop_scope="session")
async def test_user(db_session: AsyncSession) -> AsyncGenerator[User, None]:
    """Create a test user and yield it."""
    auth_service = AuthService(db_session)

    # Check if user already exists (from previous failed cleanup)
    result = await db_session.execute(
        select(User).where(User.username == "testuser"),
    )
    existing = result.scalar_one_or_none()
    if existing:
        await db_session.delete(existing)
        await db_session.commit()

    user = User(
        username="testuser",
        password_hash=auth_service.hash_password("testpass"),
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    yield user

    # Cleanup
    await db_session.execute(delete(User).where(User.id == user.id))
    await db_session.commit()


@pytest_asyncio.fixture(loop_scope="session")
async def auth_token(client: AsyncClient, test_user: User) -> str:
    """Get an auth token for the test user."""
    response = await client.post(
        "/api/v1/auth/login",
        json={"username": "testuser", "password": "testpass"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


@pytest_asyncio.fixture(loop_scope="session")
async def test_policy(
    db_session: AsyncSession,
    test_user: User,
) -> AsyncGenerator[Policy, None]:
    """Create a wildcard policy for the test user."""
    policy = Policy(
        user_id=test_user.id,
        path="*",
        permissions="read,write,delete",
    )
    db_session.add(policy)
    await db_session.commit()
    await db_session.refresh(policy)

    yield policy

    await db_session.execute(delete(Policy).where(Policy.id == policy.id))
    await db_session.commit()


@pytest_asyncio.fixture(loop_scope="session", autouse=True)
async def cleanup_db() -> AsyncGenerator[None, None]:
    """Clean up all test data before and after the session."""
    await database_client.close()
    async for session in database_client.get_session():
        await session.execute(delete(AuditLog))
        await session.execute(delete(SecretVersion))
        await session.execute(delete(Secret))
        await session.execute(delete(Policy))
        await session.execute(delete(User).where(User.username == "testuser"))
        await session.commit()
    yield
    await database_client.close()
