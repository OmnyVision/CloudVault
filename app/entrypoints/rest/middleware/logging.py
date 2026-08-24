import logging
import time

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware to log all incoming requests and their responses."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        client_ip = request.client.host if request.client else None

        logger.info(
            "Request started: %s %s from %s",
            request.method,
            request.url.path,
            client_ip,
        )

        response = await call_next(request)
        duration = time.time() - start_time

        logger.info(
            "Request completed: %s %s - status=%s duration=%.3fs",
            request.method,
            request.url.path,
            response.status_code,
            duration,
        )

        response.headers["X-Process-Time"] = str(duration)
        return response
