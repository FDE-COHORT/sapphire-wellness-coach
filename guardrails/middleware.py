"""
PII Detection Middleware — Built-in FastAPI/Starlette Middleware
Scans incoming request bodies for PII and logs the types detected.
This middleware NEVER modifies or blocks requests — it is a passive observer only.
"""

import logging
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.types import ASGIApp

from .pii_patterns import scan_for_pii

logger = logging.getLogger(__name__)

_MONITORED_PATH = "/api/wellness-coach/chat"


class PIIDetectionMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware that inspects POST requests to the chat endpoint for PII.

    Behaviour:
    - Reads the raw request body (bytes)
    - Scans the decoded body string for PII using regex patterns
    - Logs detected PII *type names* only (never the actual values)
    - Reconstructs the request so downstream handlers can read the body normally
    - Never modifies response or blocks requests
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.method == "POST" and _MONITORED_PATH in str(request.url):
            # Read the body; this consumes the ASGI receive channel
            body_bytes: bytes = await request.body()
            body_str = body_bytes.decode("utf-8", errors="ignore")

            pii_types = scan_for_pii(body_str)
            if pii_types:
                logger.warning(
                    "[PIIMiddleware] PII type(s) detected in request to %s: %s",
                    _MONITORED_PATH,
                    pii_types,
                )
            else:
                logger.debug("[PIIMiddleware] No PII detected in request body.")

            # Rebuild the receive channel so the body can be re-read by FastAPI/Pydantic
            async def _receive():
                return {"type": "http.request", "body": body_bytes, "more_body": False}

            request = Request(request.scope, receive=_receive)

        return await call_next(request)
