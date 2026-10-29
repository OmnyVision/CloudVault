import httpx


class CloudVaultError(Exception):
    """Raised when the CloudVault API returns an error or is unreachable."""


class Client:
    """Thin HTTP client for the CloudVault REST API."""

    def __init__(self, addr: str, token: str | None = None) -> None:
        """Create a client for the given server address and optional token."""
        self.addr = addr.rstrip("/")
        self.token = token

    def _headers(self) -> dict:
        headers: dict = {}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def request(
        self,
        method: str,
        path: str,
        json: dict | None = None,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> dict | list | None:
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
        except httpx.HTTPError as exc:
            raise CloudVaultError(f"Connection error: {exc}") from exc

        if resp.status_code >= 400:
            detail = "unknown error"
            try:
                body = resp.json()
                detail = (
                    body.get("detail", resp.text)
                    if isinstance(body, dict)
                    else resp.text
                )
            except ValueError, AttributeError:
                detail = resp.text
            msg = f"HTTP {resp.status_code}: {detail}"
            raise CloudVaultError(msg)

        if resp.status_code == 204:
            return None
        return resp.json()
