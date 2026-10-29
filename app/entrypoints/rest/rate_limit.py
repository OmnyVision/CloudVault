import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status


class RateLimiter:
    """Simple in-memory sliding-window rate limiter keyed by client IP."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def __call__(self, request: Request) -> None:
        key = request.client.host if request.client else "unknown"
        now = time.monotonic()
        dq = self._hits[key]
        while dq and dq[0] <= now - self._window_seconds:
            dq.popleft()
        if len(dq) >= self._max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests",
            )
        dq.append(now)


login_limiter = RateLimiter(max_requests=10, window_seconds=60)
unseal_limiter = RateLimiter(max_requests=5, window_seconds=60)
