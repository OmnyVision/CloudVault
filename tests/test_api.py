import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.entities.tables import AuditLog, Policy, Secret, User


class TestHealth:
    """Health check endpoint tests."""

    async def test_health(self, client: AsyncClient) -> None:
        """GET /api/v1/health returns 200 healthy."""
        response = await client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"


class TestAuth:
    """Authentication endpoint tests."""

    async def test_login_success(
        self,
        client: AsyncClient,
        test_user: User,
    ) -> None:
        """POST /api/v1/auth/login with valid credentials returns JWT."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "testpass"},
        )
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_invalid_credentials(
        self,
        client: AsyncClient,
        test_user: User,
    ) -> None:
        """POST /api/v1/auth/login with invalid credentials returns 401."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "testuser", "password": "wrongpass"},
        )
        assert response.status_code == 401

    async def test_login_nonexistent_user(self, client: AsyncClient) -> None:
        """POST /api/v1/auth/login with unknown user returns 401."""
        response = await client.post(
            "/api/v1/auth/login",
            json={"username": "nobody", "password": "pass"},
        )
        assert response.status_code == 401

    async def test_logout(self, client: AsyncClient) -> None:
        """POST /api/v1/auth/logout returns success message."""
        response = await client.post("/api/v1/auth/logout")
        assert response.status_code == 200
        assert response.json()["detail"] == "Successfully logged out"


class TestSecrets:
    """Secret management endpoint tests."""

    async def test_create_secret_success(
        self,
        client: AsyncClient,
        auth_token: str,
        test_policy: Policy,
    ) -> None:
        """POST /api/v1/secrets/{path} with auth creates a secret."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        response = await client.post(
            "/api/v1/secrets/prod/db/password",
            json={"path": "prod/db/password", "data": {"password": "secret123"}},
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["path"] == "prod/db/password"
        assert "***" in data["data"]["password"]

    async def test_get_secret_without_auth(self, client: AsyncClient) -> None:
        """GET /api/v1/secrets/{path} without auth returns 401."""
        response = await client.get("/api/v1/secrets/prod/db/password")
        assert response.status_code == 401

    async def test_get_secret_not_found(
        self,
        client: AsyncClient,
        auth_token: str,
        test_policy: Policy,
    ) -> None:
        """GET /api/v1/secrets/{path} for non-existent secret returns 404."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        response = await client.get(
            "/api/v1/secrets/nonexistent/path",
            headers=headers,
        )
        assert response.status_code == 404

    async def test_list_secrets(
        self,
        client: AsyncClient,
        auth_token: str,
        test_policy: Policy,
    ) -> None:
        """GET /api/v1/secrets returns list of secrets."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        # Create a secret first
        await client.post(
            "/api/v1/secrets/prod/api/key",
            json={"path": "prod/api/key", "data": {"key": "abc123"}},
            headers=headers,
        )
        response = await client.get("/api/v1/secrets?prefix=prod/", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) >= 1

    async def test_delete_secret(
        self,
        client: AsyncClient,
        auth_token: str,
        test_policy: Policy,
    ) -> None:
        """DELETE /api/v1/secrets/{path} removes a secret."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        # Create then delete
        await client.post(
            "/api/v1/secrets/temp/secret",
            json={"path": "temp/secret", "data": {"value": "x"}},
            headers=headers,
        )
        response = await client.delete("/api/v1/secrets/temp/secret", headers=headers)
        assert response.status_code == 204


class TestPolicies:
    """Policy management endpoint tests."""

    async def test_create_policy(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        """POST /api/v1/policies creates a policy."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        response = await client.post(
            "/api/v1/policies",
            json={"path": "prod/*", "permissions": "read,write"},
            headers=headers,
        )
        assert response.status_code == 201
        data = response.json()
        assert data["path"] == "prod/*"
        assert data["permissions"] == "read,write"

    async def test_list_policies(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        """GET /api/v1/policies returns user's policies."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        await client.post(
            "/api/v1/policies",
            json={"path": "test/*", "permissions": "read"},
            headers=headers,
        )
        response = await client.get("/api/v1/policies", headers=headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1

    async def test_delete_policy(
        self,
        client: AsyncClient,
        auth_token: str,
    ) -> None:
        """DELETE /api/v1/policies/{id} removes a policy."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        create_resp = await client.post(
            "/api/v1/policies",
            json={"path": "delete-me/*", "permissions": "read"},
            headers=headers,
        )
        policy_id = create_resp.json()["id"]
        response = await client.delete(f"/api/v1/policies/{policy_id}", headers=headers)
        assert response.status_code == 204


class TestAudit:
    """Audit logging tests."""

    async def test_audit_log_created(
        self,
        client: AsyncClient,
        auth_token: str,
        test_policy: Policy,
        db_session: AsyncSession,
    ) -> None:
        """Actions are recorded in the audit log."""
        headers = {"Authorization": f"Bearer {auth_token}"}
        await client.post(
            "/api/v1/secrets/audit/test",
            json={"path": "audit/test", "data": {"x": "y"}},
            headers=headers,
        )

        # Check audit log in DB
        from sqlalchemy import select
        result = await db_session.execute(
            select(AuditLog).where(AuditLog.path == "audit/test"),
        )
        logs = result.scalars().all()
        assert len(logs) >= 1
        assert logs[0].action in ("secret_create", "secret_update")
