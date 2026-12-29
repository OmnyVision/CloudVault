import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Simple in-memory sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        """Configure the sliding window."""
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._next_cleanup = 0.0
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def reset(self) -> None:
        """Clear window state between independent application instances."""
        self._hits.clear()

    async def __call__(self, request: Request) -> None:
        """Enforce the per-client window."""
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        if now >= self._next_cleanup:
            self._hits = defaultdict(
                deque,
                {
                    host: hits
                    for host, hits in self._hits.items()
                    if hits and hits[-1] > now - self._window_seconds
                },
            )
            self._next_cleanup = now + self._window_seconds
        dq = self._hits[key]
        while dq and dq[0] <= now - self._window_seconds:
            _ = dq.popleft()
        if len(dq) >= self._max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
            )
        dq.append(now)


login_limiter = RateLimiter(max_requests=10, window_seconds=60)
unseal_limiter = RateLimiter(max_requests=5, window_seconds=60)
