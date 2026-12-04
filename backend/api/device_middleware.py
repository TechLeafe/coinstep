"""Reads the X-Device-Id header and makes it available to the wallet code
for the duration of the request (see Backend.security.device_context).

Plain ASGI middleware (not BaseHTTPMiddleware) so the context variable is
seen by sync endpoints running in the thread pool.
"""

import json

from Backend.security.device_context import (
    DEVICE_HEADER,
    is_valid_device_id,
    reset_device_id,
    set_device_id,
)

_HEADER_BYTES = DEVICE_HEADER.encode("latin-1")


class DeviceIdMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        raw = None
        for name, value in scope.get("headers", []):
            if name.lower() == _HEADER_BYTES:
                raw = value.decode("latin-1").strip()
                break

        if raw is not None and raw != "" and not is_valid_device_id(raw):
            await _send_bad_request(send, "Invalid device id")
            return

        # No header (older app): wallets stay in the shared folder.
        token = set_device_id(raw or None)
        try:
            await self.app(scope, receive, send)
        finally:
            reset_device_id(token)


async def _send_bad_request(send, message):
    body = json.dumps({"detail": message}).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": 400,
        "headers": [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode("latin-1")),
        ],
    })
    await send({"type": "http.response.body", "body": body})
