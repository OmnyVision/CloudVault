import logging
import time
from typing import TYPE_CHECKING, override

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

if TYPE_CHECKING:
    from fastapi import Request, Response

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all incoming requests and their responses."""

    @override
    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        """Record timing without sensitive URLs."""
        start_time = time.time()
        client_ip = request.client.host if request.client else None

        logger.info(
            "Request started: %s from %s",
            request.method,
            client_ip,
        )

        response = await call_next(request)
        duration = time.time() - start_time

        logger.info(
            "Request completed: %s - status=%s duration=%.3fs",
            request.method,
            response.status_code,
            duration,
        )

        response.headers["X-Process-Time"] = str(duration)
        return response
