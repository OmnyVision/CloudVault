from typing import Any

import httpx


class CloudVaultError(Exception):
    """Raised when the CloudVault API returns an error or is unreachable."""


class Client:
    """Thin HTTP client for the CloudVault REST API."""

    def __init__(self, addr: str, token: str | None = None) -> None:
        """Create a client for the given server address and optional token."""
        self.addr = addr.rstrip("/")
        self.token = token

    def _headers(self) -> dict[str, Any]:
        headers: dict[str, Any] = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def request(
        self,
        method: str,
        path: str,
        json: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[object] | None:
        """Perform a request and return parsed JSON (or None for 204)."""
        merged_headers = self._headers()
        if headers:
            merged_headers.update(headers)
        try:
            resp = httpx.request(
                method,
                f"{self.addr}{path}",
                headers=merged_headers,
                json=json,
                params=params,
            )
        except httpx.HTTPError, httpx.InvalidURL:
            msg = "Connection failed"
            raise CloudVaultError(msg) from None
        if not resp.is_success:
            msg = f"HTTP {resp.status_code}"
            raise CloudVaultError(msg)
        if resp.status_code == 204:
            return None
        try:
            return resp.json()
        except ValueError:
            msg = "Invalid API response"
            raise CloudVaultError(msg) from None
