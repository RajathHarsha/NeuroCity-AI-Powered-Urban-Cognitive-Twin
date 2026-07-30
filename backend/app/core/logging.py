import time
import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from loguru import logger


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # CRITICAL FIX: Skip WebSocket connections entirely
        if request.scope.get("type") == "websocket":
            return await call_next(request)

        request.state.request_id = str(uuid.uuid4())[:8]
        start = time.time()

        logger.info(
            f"→ {request.method} {request.url.path} "
            f"| id={request.state.request_id}"
        )

        response = await call_next(request)

        duration = (time.time() - start) * 1000
        logger.info(
            f"← {request.method} {request.url.path} "
            f"| {response.status_code} | {duration:.1f}ms "
            f"| id={request.state.request_id}"
        )

        return response